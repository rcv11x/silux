//! What is drawn: the file `tools/museum/pack_engine.py` writes, read and sent
//! to the card.

use std::fs::File;
use std::io::{BufReader, ErrorKind, Read};
use std::ops::Range;
use std::path::{Path, PathBuf};

use ash::vk;
use glam::Vec3;

use crate::afar::{self, Looks};
use crate::apart::{self, Apart, Ground, Many};
use crate::blocks::{self, Blocks, Group, Kinds};
use crate::bounds::Bounds;
use crate::debris;
use crate::ending::{self, Pile};
use crate::gait::Stands;
use crate::gpu::{Error, Gpu};
use crate::guard;
use crate::memory::{taken, Buffer, Image, Like, Memory};
use crate::mirrors::MOST;
use crate::mishaps;
use crate::museum::{self, Museum, Spin, FINISHES};
use crate::parts::Parts;
use crate::slip;
use crate::tour::Tour;
use crate::visit::Card;

const MAGIC: &[u8; 16] = b"SILUX CASE 2\0\0\0\0";
/// Bytes to each corner, and how many of them, the first ones, say where it is.
pub const CORNER: u32 = 40;
pub const POINT: u32 = 12;

/// A lens closed as much as this has everything sharp, near and far, as an eye that goes
/// from one thing to the next: only a film's blurs what is behind.
pub const SHARP: f32 = 1e6;

/// One of the pictures of reference: its camera and its torch.
#[derive(Clone, Copy, Debug)]
pub struct Shot {
    pub at: Vec3,
    pub target: Vec3,
    pub lens: f32,
    pub torch_at: Vec3,
    pub torch_to: Vec3,
    pub watts: f32,
    /// Degrees across and softness, of the spot and of what spills round it.
    pub spot: (f32, f32),
    pub spill: (f32, f32),
    pub share: f32,
    pub exposure: f32,
    /// What is sharp, and how much the lens is closed.
    pub focus: Vec3,
    pub stop: f32,
    /// How thick the haze is, by the metre.
    pub air: f32,
    /// The moment of the round, in seconds: where what moves is.
    pub time: f32,
    /// How much the head leans to the right, in radians.
    pub roll: f32,
    /// How much of the day has come, from nought to one: only at the end (`ending.rs`).
    pub dawn: f32,
    /// Whether it is somebody who walks free who looks: the S turns to them.
    pub free: bool,
    /// Whether it is how the round ends what is seen: the last case bursts, or is about to.
    pub ends: bool,
    /// How whoever looks stands: the mirrors show him.
    pub stands: Stands,
}

impl Shot {
    fn read(values: &[f32; 28]) -> Self {
        let v = |k: usize| Vec3::new(values[k], values[k + 1], values[k + 2]);
        Self {
            stands: Stands::at_rest(v(0), v(3) - v(0)),
            at: v(0),
            target: v(3),
            lens: values[6],
            focus: v(7),
            stop: values[10],
            air: values[24],
            torch_at: v(11),
            torch_to: v(14),
            watts: values[17],
            spot: (values[18], values[19]),
            share: values[20],
            spill: (values[21], values[22]),
            exposure: values[23],
            time: 80.0,
            roll: 0.0,
            dawn: 0.0,
            free: false,
            ends: false,
        }
    }

    #[cfg(test)]
    pub fn nowhere() -> Self {
        Self::read(&[1.0; 28])
    }

    pub fn between(&self, other: &Self, share: f32) -> Self {
        let mix = |a: f32, b: f32| a + (b - a) * share;
        Self {
            at: self.at.lerp(other.at, share),
            target: self.target.lerp(other.target, share),
            lens: mix(self.lens, other.lens),
            torch_at: self.torch_at.lerp(other.torch_at, share),
            torch_to: self.torch_to.lerp(other.torch_to, share),
            watts: mix(self.watts, other.watts),
            spot: (
                mix(self.spot.0, other.spot.0),
                mix(self.spot.1, other.spot.1),
            ),
            spill: (
                mix(self.spill.0, other.spill.0),
                mix(self.spill.1, other.spill.1),
            ),
            share: mix(self.share, other.share),
            exposure: mix(self.exposure, other.exposure),
            focus: self.focus.lerp(other.focus, share),
            stop: mix(self.stop, other.stop),
            air: mix(self.air, other.air),
            time: mix(self.time, other.time),
            roll: mix(self.roll, other.roll),
            dawn: mix(self.dawn, other.dawn),
            free: other.free,
            ends: other.ends,
            stands: self.stands.between(&other.stands, share),
        }
    }

    /// Whoever looks stands so, with the torch in his hand, by his hip: its light comes from
    /// there.
    pub fn held(&mut self, stands: Stands) {
        self.stands = stands;
        self.torch_at = stands.holds(self.at, self.torch_to);
    }
}

/// What the programs are told of each shape, as `common.glsl` has it.
#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
pub struct Told {
    pub sheet: u32,
    pub maps: u32,
    pub kind: u32,
    pub flags: u32,
    pub silver: [f32; 2],
    /// From the way its normals are painted to the scene, by columns.
    pub turn: [[f32; 3]; 3],
}

pub struct Shape {
    pub first: u32,
    pub count: u32,
    pub told: Told,
    pub bounds: Bounds,
    /// Which of the museum's lights that are switched on it has, and how it
    /// goes round.
    pub switch: u32,
    pub moves: Option<Moving>,
}

/// How something moves: round and round, with its place among what does; along a
/// track of its own, or in many little pieces with a track each, from the first and
/// as many as they are.
#[derive(Clone, Copy)]
pub enum Moving {
    Spin(Spin, usize),
    Track(usize),
    Flock(usize, usize),
}

/// What tells the shaders that each corner says which piece it is of: see
/// `common.glsl`.
const FLOCK: u32 = 524_288;
/// No piece of a flock is bigger than this, from its middle, in metres.
const PIECE: f32 = 0.25;

impl Moving {
    /// Out of the file: how, and the eight numbers that go with it.
    fn read(how: u32, told: &[f32; 8]) -> Option<Self> {
        match how {
            1 => Some(Self::Spin(Spin::read(told), 0)),
            2 => Some(Self::Track(told[0] as usize)),
            3 => Some(Self::Flock(told[0] as usize, told[1] as usize)),
            _ => None,
        }
    }

    /// Which of the places `moves.rs` works out is its own.
    pub fn slot(&self) -> Option<usize> {
        match *self {
            Self::Spin(_, slot) | Self::Track(slot) => Some(slot),
            Self::Flock(..) => None,
        }
    }

    /// The box that has it wherever it goes.
    fn reach(&self, still: Bounds, museum: Option<&Museum>) -> Bounds {
        let Some(museum) = museum else {
            return still;
        };
        match *self {
            Self::Spin(spin, _) => still.round(spin.pivot),
            Self::Track(n) => {
                let places = museum.tracks.every(n);
                places.fold(still, |found, place| {
                    let corners = (0..8).map(|k| {
                        let pick = |bit: usize| (k >> bit & 1) as f32;
                        still.low + (still.high - still.low) * Vec3::new(pick(0), pick(1), pick(2))
                    });
                    corners.fold(found, |found, at| found.with(place.transform_point3(at)))
                })
            }
            Self::Flock(first, many) => (first..first + many).fold(still, |found, n| {
                museum
                    .tracks
                    .middles(n)
                    .fold(found, |found, at| found.with(at - PIECE).with(at + PIECE))
            }),
        }
    }
}

impl Shape {
    /// The museum's, and not the first case's.
    pub fn of_the_museum(&self) -> bool {
        self.is(1024)
    }

    /// Whether it is there at all, with the last case whole or broken: see `ending.rs`.
    /// Before the end, nobody knows yet: nothing, and what it brings isn't there.
    pub fn is_there(&self, broken: Option<bool>) -> bool {
        match self.switch {
            ending::WHOLE => broken != Some(true),
            ending::CRACKS => broken == Some(false),
            ending::PIECES => broken == Some(true),
            _ => true,
        }
    }

    /// The water of the courtyard.
    pub fn water(&self) -> bool {
        self.is(8192)
    }

    /// In little pieces, each on its own way.
    pub fn flock(&self) -> bool {
        self.is(FLOCK)
    }

    /// The text of a case, that isn't seen in its glass.
    pub fn card(&self) -> bool {
        self.is(8_388_608)
    }

    /// The paper of the teletype: see `teletype.rs`.
    fn page(&self) -> bool {
        self.is(1_073_741_824)
    }

    /// Whether its corners say nothing but where it is and how it looks, and it stays where
    /// it is: some of them can go. See `afar.rs`.
    pub fn can_be_coarser(&self) -> bool {
        let says_more = self.is(32768) || self.typed() || self.page() || self.water();
        self.told.kind == 1 && self.moves.is_none() && !says_more
    }

    fn is(&self, flag: u32) -> bool {
        self.told.flags & flag != 0
    }

    /// How many of its corners show, so many seconds into the round: all of
    /// them, but for what writes itself, a letter after another, and for the
    /// cursor, that waits for the last one and then comes and goes.
    pub fn shown(&self, now: f32) -> u32 {
        if !self.typed() {
            return self.count;
        }
        let [[rate, starts, again], [each, letters, _], _] = self.told.turn;
        let written = ((now - starts).rem_euclid(again) * rate).floor();
        if self.told.maps == 1 {
            ((written.min(letters) * each) as u32).min(self.count)
        } else if written > letters && (now * 0.6).fract() < 0.6 {
            self.count
        } else {
            0
        }
    }

    /// What writes itself, and its cursor: see `shown`.
    pub fn typed(&self) -> bool {
        self.is(4096) && self.told.maps != 0
    }

    pub fn glass(&self) -> bool {
        self.told.kind == 2
    }

    /// An S of solid amber glass: see `amber.glsl`.
    pub fn amber(&self) -> bool {
        self.told.kind == 3
    }

    /// Printed on something, and gone where it is worn.
    pub fn worn(&self) -> bool {
        self.is(512)
    }

    /// What hides all that is behind it.
    pub fn solid(&self) -> bool {
        !self.glass() && !self.worn()
    }

    /// The outside of a valve with a mirror in its top.
    pub fn silvered(&self) -> bool {
        self.glass() && self.is(2) && !self.is(4)
    }

    /// A leaf of mica.
    pub fn leaf(&self) -> bool {
        self.is(8)
    }

    /// A pane of a case, or the door of a cabinet.
    pub fn flat(&self) -> bool {
        self.is(16 | 32)
    }

    /// The glass of a valve, or any other that is blown.
    pub fn blown(&self) -> bool {
        self.clear() && !self.flat()
    }

    /// What may send the room back as a pane does: the panes, and what is blown but the valves,
    /// that has flat glass too. `glass.frag` tells which of its points are.
    pub fn like_a_pane(&self) -> bool {
        self.clear() && !self.is(2)
    }

    /// Neither the room nor the panes of a case.
    pub fn in_the_case(&self) -> bool {
        !self.is(16 | 32 | 128)
    }

    /// Glass that is drawn as such. The inner skins of the valves can wait:
    /// their outside is enough.
    pub fn clear(&self) -> bool {
        self.glass() && !self.is(4) && !self.leaf()
    }
}

pub struct Scene {
    pub shots: Vec<Shot>,
    /// Where to look from for what polished things see round them.
    pub mirrors: Vec<Vec3>,
    /// How many of them, the last ones, only see the room.
    pub far: usize,
    pub shapes: Vec<Shape>,
    /// The big ones of them, cut: see `parts.rs`.
    pub parts: Parts,
    /// Where each corner is, and what else it carries.
    pub points: Buffer,
    pub corners: Buffer,
    pub order: Buffer,
    pub tones: Image,
    /// Four to a sheet; the ones that aren't painted yet are missing.
    pub sheets: Vec<Option<Image>>,
    pub triangles: u32,
    /// How many corners there are.
    pub used: u32,
    /// Where whoever makes the round is, if there is a museum to make it in.
    pub guard: Option<PathBuf>,
    /// The museum round it, if it is there.
    pub museum: Option<Museum>,
    /// What its floors, walls and ceilings repeat, two sheets to each.
    pub finishes: Vec<Image>,
    /// The strip of paper of a test, that isn't among the shapes until it is over:
    /// see `slip.rs`.
    pub slip: Vec<Shape>,
    /// The rooms that share their place on the card, if any do.
    pub blocks: Option<Blocks>,
}

/// Where a corner is.
fn place(which: [u8; 4], points: &[u8]) -> Option<Vec3> {
    let at = u32::from_le_bytes(which) as usize * CORNER as usize;
    let point = points.get(at..at + 12)?.as_chunks::<4>().0;
    let along = |n: usize| point.get(n).copied().map(f32::from_le_bytes);
    Some(Vec3::new(along(0)?, along(1)?, along(2)?))
}

/// The box a shape is in, out of every corner of its triangles. Nothing, if the
/// file says they are where they can't be.
fn bounds(shape: &Shape, points: &[u8], order: &[u8]) -> Option<Bounds> {
    let (first, count) = (shape.first as usize * 4, shape.count as usize * 4);
    let mut found = Bounds::EMPTY;
    for which in order.get(first..first + count)?.as_chunks::<4>().0 {
        found = found.with(place(*which, points)?);
    }
    Some(found)
}

/// The cards of the museum's cases, to be read from near. All those of a room go together,
/// plates and letters: a plate's triangles are big, and each plate is far from the next.
fn cards(table: &[Shape], points: &[u8], order: &[u8]) -> Vec<Card> {
    /// Square metres of the smallest triangle of a plate, that is more than any of a letter.
    const PLATE: f32 = 1e-4;
    let all = table.iter().filter(|shape| shape.card());
    let all = all.filter_map(|shape| {
        let (first, count) = (shape.first as usize * 4, shape.count as usize * 4);
        order.get(first..first + count)
    });
    let threes: Vec<[Vec3; 3]> = all
        .flat_map(|order| order.as_chunks::<12>().0)
        .filter_map(|three| {
            let [a, b, c] = std::array::from_fn(|k| three.as_chunks::<4>().0[k]);
            Some([place(a, points)?, place(b, points)?, place(c, points)?])
        })
        .collect();
    let middle = |three: &[Vec3; 3]| (three[0] + three[1] + three[2]) / 3.0;
    let is_plate = |three: &[Vec3; 3]| {
        let [a, b, c] = *three;
        (b - a).cross(c - a).length() / 2.0 > PLATE
    };
    let mut found: Vec<(Vec3, Vec<Vec3>, Vec<Vec3>)> = Vec::new();
    for three in threes.iter().filter(|three| is_plate(three)) {
        let at = middle(three);
        match found
            .iter_mut()
            .find(|(first, ..)| first.distance(at) < 0.6)
        {
            Some((_, corners, _)) => corners.extend(three),
            None => found.push((at, three.to_vec(), Vec::new())),
        }
    }
    for three in threes.iter().filter(|three| !is_plate(three)) {
        let at = middle(three);
        if let Some(near) = found
            .iter_mut()
            .find(|(first, ..)| first.distance(at) < 0.6)
        {
            near.2.push(at);
        }
    }
    let found = found.iter();
    found
        .filter_map(|(_, corners, letters)| Card::of(corners, letters))
        .collect()
}

/// Leaves out of a shape what isn't within the case. The room it was lit in had
/// another one, and the panes of both are the same shape.
fn only_the_case(shape: &mut Shape, points: &[u8], order: &mut [u8]) -> Option<()> {
    let (first, count) = (shape.first as usize * 4, shape.count as usize * 4);
    let all = order.get_mut(first..first + count)?;
    let within = |which: &[u8; 4]| {
        place(*which, points).is_some_and(|at| at.x.abs() < 0.5 && at.y.abs() < 0.4)
    };
    let mut kept = Vec::with_capacity(count);
    for triangle in all.as_chunks::<12>().0 {
        if triangle.as_chunks::<4>().0.iter().all(within) {
            kept.extend_from_slice(triangle);
        }
    }
    all.get_mut(..kept.len())?.copy_from_slice(&kept);
    shape.count = kept.len() as u32 / 4;
    Some(())
}

/// Tells the shapes of one of the case's sheets which of its maps there are. The
/// museum's have sheets of their own, and say something else there.
fn painted_on(table: &mut [Shape], sheet: u32, maps: u32) {
    let of_the_case = table.iter_mut().filter(|shape| !shape.of_the_museum());
    for shape in of_the_case.filter(|shape| shape.told.sheet == sheet) {
        shape.told.maps = maps;
    }
}

/// What a museum's file adds to a case's: its shapes, their corners and the
/// order they go in, and where to look from for its reflections.
struct Rooms {
    museum: Museum,
    mirrors: Vec<Vec3>,
    shapes: Vec<Shape>,
    points: Vec<u8>,
    order: Vec<u32>,
    finishes: Vec<Image>,
}

impl Rooms {
    fn read(gpu: &Gpu, memory: &mut Memory, path: &Path, drop: u32) -> Result<Self, Error> {
        let mut from = Reader::open(path, drop)?;
        if from.bytes(16)? != museum::MAGIC {
            return Err(format!("{} isn't a museum this version knows", path.display()).into());
        }
        let [corners, used, shapes, mirrors, frames, solid, walls, finishes] =
            from.some::<8>()?.map(|n| n as usize);
        let more = from.some::<4>()?.map(|n| n as usize);
        // The last is the moon, and the sky counts on it.
        if finishes != FINISHES {
            return Err(format!("{finishes} finishes, and not {FINISHES}").into());
        }
        let next = |many| from.numbers(many);
        let (museum, mirrors) = Museum::read(next, (frames, solid, walls), mirrors, more)
            .ok_or("the museum's file ends too soon")?;
        let table = from.shapes(shapes, museum.tracks.len())?;
        let points = from.bytes(corners * CORNER as usize)?;
        let order = from.order(used)?;
        let mut painted = Vec::new();
        for n in 0..finishes * 2 {
            let format = if n % 2 == 0 {
                vk::Format::R8G8B8A8_SRGB
            } else {
                vk::Format::R8G8B8A8_UNORM
            };
            let made = from.sheet(gpu, memory, "a finish", format, u32::MAX)?;
            painted.push(made.ok_or("one of the museum's finishes is missing")?);
        }
        Ok(Self {
            museum,
            mirrors,
            shapes: table,
            points,
            order,
            finishes: painted,
        })
    }

    /// With a room that isn't in the round, and without the door that shuts it: see
    /// `apart.rs`.
    fn joined(&mut self, path: &Path) -> Result<(), Error> {
        let mut from = Reader::open(path, 0)?;
        if from.bytes(16)? != apart::MAGIC {
            return Err(format!("{} isn't a room this version knows", path.display()).into());
        }
        let many = Many::read(from.some::<8>()?);
        let ground = Ground::read(|many| from.numbers(many), many)
            .ok_or("the file of a room ends too soon")?;
        // It has no tracks of its own.
        let shapes = from.shapes(many.shapes, 0)?;
        for shape in self.shapes.iter_mut().filter(|shape| shape.moves.is_none()) {
            let gone = |three: &[Vec3; 3]| ground.ways.iter().any(|way| way.touches(three));
            leave_out(shape, &self.points, &mut self.order, gone)?;
        }
        self.shapes.retain(|shape| shape.count > 0);
        let corners = self.points.len() as u32 / CORNER;
        let used = self.order.len() as u32;
        self.points
            .extend(from.bytes(many.corners * CORNER as usize)?);
        let order = from.order(many.used)?;
        self.order
            .extend(order.iter().map(|corner| corner + corners));
        self.shapes.extend(shapes.into_iter().map(|mut shape| {
            shape.first += used;
            shape
        }));
        let called = path.file_stem().and_then(|name| name.to_str());
        let part = called.and_then(museum::part_called);
        self.museum.joined(ground, part);
        Ok(())
    }

    /// How many triangles' corners it has, and how many corners.
    fn so_far(&self) -> (u32, u32) {
        (self.order.len() as u32, self.points.len() as u32 / CORNER)
    }

    /// Takes away what was put there last, from when there was so much: its shapes went one after
    /// another, and so did their corners and their triangles.
    fn set_aside(&mut self, (first, corner): (u32, u32)) -> Aside {
        let from = self.shapes.iter().position(|shape| shape.first >= first);
        let mut shapes = self.shapes.split_off(from.unwrap_or(self.shapes.len()));
        let mut order = self.order.split_off(first as usize);
        let points = self.points.split_off(corner as usize * CORNER as usize);
        shapes.iter_mut().for_each(|shape| shape.first -= first);
        order.iter_mut().for_each(|one| *one -= corner);
        Aside {
            shapes,
            points,
            order,
        }
    }
}

/// Leaves out of a shape the triangles `gone` says.
fn leave_out(
    shape: &mut Shape,
    points: &[u8],
    order: &mut [u32],
    gone: impl Fn(&[Vec3; 3]) -> bool,
) -> Result<(), Error> {
    let (first, count) = (shape.first as usize, shape.count as usize);
    let all = order
        .get_mut(first..first + count)
        .ok_or("a shape has corners it lacks")?;
    let mut kept = 0;
    for n in 0..count / 3 {
        let three = [all[n * 3], all[n * 3 + 1], all[n * 3 + 2]];
        let [a, b, c] = three.map(|which| place(which.to_le_bytes(), points));
        let (Some(a), Some(b), Some(c)) = (a, b, c) else {
            return Err("a shape has corners it lacks".into());
        };
        if !gone(&[a, b, c]) {
            all[kept..kept + 3].copy_from_slice(&three);
            kept += 3;
        }
    }
    shape.count = kept as u32;
    Ok(())
}

/// A square picture of four bytes to a point, `side` points wide, made half as
/// big: each point, the middle of four.
fn half_as_big(data: &[u8], side: usize, format: vk::Format) -> Vec<u8> {
    // How many bits each channel has, from the lowest.
    let bits: [u32; 4] = if format == vk::Format::A2B10G10R10_UNORM_PACK32 {
        [10, 10, 10, 2]
    } else {
        [8; 4]
    };
    let points = data.as_chunks::<4>().0;
    let point = |x: usize, y: usize| {
        let found = points.get(y * side + x).copied();
        u32::from_le_bytes(found.unwrap_or_default())
    };
    let half = side / 2;
    let mut made = Vec::with_capacity(half * half * 4);
    for y in 0..half {
        for x in 0..half {
            let (x, y) = (x * 2, y * 2);
            let four = [(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)].map(|(x, y)| point(x, y));
            let (mut whole, mut at) = (0, 0);
            for many in bits {
                let sum: u32 = four.iter().map(|p| p >> at & ((1 << many) - 1)).sum();
                whole |= ((sum + 2) / 4) << at;
                at += many;
            }
            made.extend_from_slice(&whole.to_le_bytes());
        }
    }
    made
}

/// The file, how many of the biggest sizes of each sheet stay in it, and where it is.
struct Reader(BufReader<File>, u32, PathBuf);

impl Reader {
    fn open(path: &Path, drop: u32) -> Result<Self, Error> {
        let file = File::open(path).map_err(|wrong| format!("{}: {wrong}", path.display()))?;
        let file = BufReader::with_capacity(1 << 20, file);
        Ok(Self(file, drop, path.to_owned()))
    }

    fn fill(&mut self, raw: &mut [u8]) -> Result<(), Error> {
        self.0.read_exact(raw).map_err(|wrong| {
            let file = self.2.display();
            // A download that was cut short, and what the system says of it tells nobody.
            match wrong.kind() {
                ErrorKind::UnexpectedEof => format!("{file} isn't whole: download it again"),
                _ => format!("{file}: {wrong}"),
            }
        })?;
        Ok(())
    }

    fn some<const N: usize>(&mut self) -> Result<[u32; N], Error> {
        let mut raw = [0u32; N];
        self.fill(bytemuck::cast_slice_mut(&mut raw))?;
        Ok(raw)
    }

    /// So many numbers, or nothing if there aren't as many left.
    fn numbers(&mut self, many: usize) -> Option<Vec<f32>> {
        let raw = self.bytes(many * 4).ok()?;
        let all = raw.as_chunks::<4>().0.iter();
        Some(all.map(|four| f32::from_le_bytes(*four)).collect())
    }

    /// Which corners the triangles are of, one after another.
    fn order(&mut self, many: usize) -> Result<Vec<u32>, Error> {
        let raw = self.bytes(many * 4)?;
        let all = raw.as_chunks::<4>().0.iter();
        Ok(all.map(|four| u32::from_le_bytes(*four)).collect())
    }

    /// The museum's shapes, or those of a room of its own, with as many tracks as there are.
    fn shapes(&mut self, many: usize, tracks: usize) -> Result<Vec<Shape>, Error> {
        let mut table = Vec::new();
        for _ in 0..many {
            let [first, count, kind, mut flags, switch, how, mut sheet, maps] = self.some::<8>()?;
            let moves = Moving::read(how, &self.some::<8>()?.map(f32::from_bits));
            let finish = self.some::<9>()?.map(f32::from_bits);
            if sheet as usize >= FINISHES {
                return Err("a shape has a finish that isn't there".into());
            }
            let asks = match moves {
                Some(Moving::Track(n)) => n + 1,
                Some(Moving::Flock(first, many)) => {
                    // It has no finish: its place says where its tracks begin.
                    (flags, sheet) = (flags | FLOCK, first as u32);
                    first + many
                }
                _ => 0,
            };
            if asks > tracks {
                return Err("a shape goes along a track that isn't there".into());
            }
            table.push(Shape {
                first,
                count,
                told: Told {
                    sheet,
                    maps,
                    kind,
                    flags,
                    // In glass, how cloudy it is.
                    silver: [if kind == 2 { finish[0] } else { 1.0 }, 0.0],
                    turn: bytemuck::cast(finish),
                },
                bounds: Bounds::EMPTY,
                switch,
                moves,
            });
        }
        Ok(table)
    }

    /// A picture, as `blocks.py` keeps it, or nothing if it isn't there: how big
    /// it is, whether it is as it came, in blocks or, light, with an exponent for
    /// all its channels, and its points. As it came there is only its first
    /// level, and the card makes up to `most` of them.
    fn sheet(
        &mut self,
        gpu: &Gpu,
        memory: &mut Memory,
        name: &str,
        format: vk::Format,
        most: u32,
    ) -> Result<Option<Image>, Error> {
        let [side, kept] = self.some::<2>()?;
        if side == 0 {
            return Ok(None);
        }
        let format = match (kept, format) {
            (0, format) => format,
            (1, vk::Format::R8G8B8A8_SRGB) => vk::Format::BC7_SRGB_BLOCK,
            (1, _) => vk::Format::BC7_UNORM_BLOCK,
            (2, _) => vk::Format::E5B9G9R9_UFLOAT_PACK32,
            _ => return Err(format!("{name} is kept in a way that isn't known").into()),
        };
        let mut like = Like::flat(format, side, side, vk::ImageUsageFlags::empty());
        like.levels = (side.ilog2() + 1).min(most);
        let levels = if kept == 0 { 1 } else { like.levels };
        let mut data = self.bytes(taken(format, side, levels))?;
        if kept == 0 {
            for _ in 0..self.1.min(side.ilog2()) {
                data = half_as_big(&data, like.size.width as usize, format);
                (like.size.width, like.size.height) = (like.size.width / 2, like.size.height / 2);
            }
            like.levels = like.levels.min(like.size.width.ilog2() + 1);
            return Ok(Some(memory.painted(gpu, name, like, &data)?));
        }
        // The smaller sizes are there already: the biggest can stay out.
        let out = self.1.min(like.levels - 1);
        like.levels -= out;
        (like.size.width, like.size.height) = (side >> out, side >> out);
        let data = data
            .get(taken(format, side, out)..)
            .ok_or("a sheet is short")?;
        Ok(Some(memory.laid(gpu, name, like, data)?))
    }

    fn bytes(&mut self, size: usize) -> Result<Vec<u8>, Error> {
        let mut raw = vec![0; size];
        self.fill(&mut raw)?;
        Ok(raw)
    }
}

/// What a scene is loaded for.
#[derive(Clone, Copy, Default)]
pub struct How<'a> {
    /// How many of the biggest sizes of each sheet to do without.
    pub drop: u32,
    /// For a test, that ends with its strip of paper.
    pub tested: bool,
    /// For the prototype of the end, and not for the round.
    pub ending: bool,
    /// With which of the rooms the round doesn't go into.
    pub apart: Apart,
    /// Without what can't be told apart from the round in a picture of so many points
    /// across: see `afar.rs`.
    pub coarser: Option<u32>,
    /// And from another way through it, if it isn't the round that is gone: see `tour.rs`.
    pub way: Option<&'a Path>,
    /// With the rooms that are never seen together in the same place of the card: see
    /// `blocks.rs`.
    pub blocks: bool,
}

/// What there is of a group of rooms before it is put with the rest: its corners and triangles
/// from the first of its own.
struct Aside {
    shapes: Vec<Shape>,
    points: Vec<u8>,
    order: Vec<u32>,
}

/// Where a group is among all of the scene: its shapes, its corners and its triangles.
struct Among {
    shapes: Range<usize>,
    corners: Range<usize>,
    order: Range<usize>,
}

impl Scene {
    /// The display case and, with `rooms`, the museum it is in.
    pub fn load(
        gpu: &Gpu,
        memory: &mut Memory,
        path: &Path,
        rooms: Option<&Path>,
        how: How,
    ) -> Result<Self, Error> {
        let How {
            drop,
            tested,
            ending,
            apart,
            coarser,
            way,
            blocks,
        } = how;
        // Another way through it may have the end after it.
        let ends = ending || way.map(Tour::has_an_end).transpose()?.unwrap_or_default();
        let mut from = Reader::open(path, drop)?;
        let beside = rooms.map(|rooms| apart::beside(rooms, apart));
        let guard = rooms.map(|rooms| rooms.with_file_name(guard::FILE));
        let mut rooms = rooms
            .map(|path| Rooms::read(gpu, memory, path, drop))
            .transpose()?;
        let mut asides = Vec::new();
        for (rooms, mut path) in rooms.iter_mut().zip(beside) {
            if blocks {
                path.sort_by_key(|path| blocks::group_of(path));
            }
            // How much there was before the first room of each group.
            let mut begins = [None; 2];
            for path in &path {
                let group = usize::from(blocks::group_of(path)).checked_sub(1);
                if let Some(begins) = group.and_then(|n| begins.get_mut(n)) {
                    begins.get_or_insert(rooms.so_far());
                }
                rooms.joined(path)?;
            }
            if let (true, [Some(one), Some(other)]) = (blocks, begins) {
                let other = rooms.set_aside(other);
                asides = vec![rooms.set_aside(one), other];
            }
        }
        if let (Some(rooms), Some(wide)) = (&mut rooms, coarser) {
            let looks = match way {
                Some(way) => {
                    // What comes out of a test is read at the guard's desk, wherever it began.
                    let first = rooms.museum.looks().next().filter(|_| tested);
                    let desk = first.map(|(eye, _)| slip::looked_from(eye));
                    Looks::of(Tour::looks(way)?.into_iter().chain(desk), wide)
                }
                None => Looks::of(rooms.museum.looks(), wide),
            };
            afar::coarser(
                &mut rooms.shapes,
                &mut rooms.points,
                &mut rooms.order,
                &looks,
            )?;
            for aside in &mut asides {
                let (points, order) = (&mut aside.points, &mut aside.order);
                afar::coarser(&mut aside.shapes, points, order, &looks)?;
            }
        }
        let mut finishes = Vec::new();
        if from.bytes(16)? != MAGIC {
            return Err(format!("{} isn't a display case", path.display()).into());
        }
        let [corners, used, shapes, sheets, tones, shots, whole, mut far] = from.some::<8>()?;
        let mut views = Vec::new();
        for _ in 0..shots {
            views.push(Shot::read(&from.some::<28>()?.map(f32::from_bits)));
        }
        let places = whole.saturating_add(far);
        if places as usize > MOST {
            return Err(format!("{places} mirrors, and {MOST} is all there is room for").into());
        }
        let mut mirrors = Vec::new();
        for _ in 0..places {
            mirrors.push(Vec3::from_array(from.some::<3>()?.map(f32::from_bits)));
        }
        let mut table = Vec::new();
        for _ in 0..shapes {
            let [first, count, kind, sheet, flags, low, high, _] = from.some::<8>()?;
            let silver = [f32::from_bits(low), f32::from_bits(high)];
            let rows = from.some::<9>()?.map(f32::from_bits);
            let turn = std::array::from_fn(|column| {
                std::array::from_fn(|row| rows.get(row * 3 + column).copied().unwrap_or(0.0))
            });
            table.push(Shape {
                first,
                count,
                told: Told {
                    sheet,
                    maps: 0,
                    kind,
                    flags,
                    silver,
                    turn,
                },
                bounds: Bounds::EMPTY,
                switch: 0,
                moves: None,
            });
        }
        let mut points = from.bytes(corners as usize * CORNER as usize)?;
        let mut data = from.bytes(used as usize * 4)?;
        let mut museum = rooms.map(|mut rooms| {
            // The room the case was lit in, with its cabinets' doors, gives way
            // to the museum's.
            table.retain(|shape| shape.told.flags & (16 | 128) == 0);
            for shape in table.iter_mut().filter(|shape| shape.told.flags & 32 != 0) {
                only_the_case(shape, &points, &mut data);
            }
            mirrors.truncate(whole as usize);
            far = rooms.mirrors.len() as u32;
            mirrors.append(&mut rooms.mirrors);
            for mut shape in rooms.shapes {
                shape.first += used;
                table.push(shape);
            }
            points.append(&mut rooms.points);
            let moved = rooms.order.iter().map(|corner| corner + corners);
            data.extend(moved.flat_map(u32::to_le_bytes));
            finishes = rooms.finishes;
            rooms.museum
        });
        if mirrors.len() > MOST {
            return Err(format!("only {MOST} mirrors have room").into());
        }
        if let Some(museum) = &mut museum {
            // The water of the fountain always falls. What goes wrong along the round has
            // nothing to do where only the end is seen, that has its own.
            if ends {
                ending::mark(&mut table, &points, &mut data);
            }
            let first = (points.len() as u32 / CORNER, data.len() as u32 / 4);
            let (mut pile, slots) = (Pile::on(first), museum.tracks.len());
            let (shapes, mut flights) = debris::fountain(&mut pile, slots, &museum.fountain);
            table.extend(shapes);
            if !ending {
                let swings = museum.lamps.first().map(crate::lamps::Lamp::hangs);
                // In a museum of before the teletype typed, that cabinet was still shut.
                let open = table.iter().any(Shape::page);
                let slots = slots + flights.len();
                let (shapes, more) = mishaps::made(&mut pile, slots, swings, open);
                table.extend(shapes);
                flights.extend(more);
            }
            if ends {
                let (shapes, more) = ending::made(&mut pile, slots + flights.len());
                table.extend(shapes);
                flights.extend(more);
            }
            museum.tracks.flights = flights;
            (museum.ending, museum.ends) = (ending, ends);
            // Now that all the floors there are, are there.
            museum.walk();
            let (corners, order) = pile.done();
            points.extend(corners);
            data.extend(order.into_iter().flat_map(u32::to_le_bytes));
        }
        let used = data.len() as u32 / 4;
        let mut slip = Vec::new();
        if let (Some(museum), Some(any), true) = (&museum, views.first(), tested) {
            let desk = slip::desk(museum, any);
            let first = (points.len() as u32 / CORNER, used);
            let lit = slip::Lit::of(&points, desk);
            let (corners, order, shapes) = slip::made(&lit, desk, first, sheets);
            points.extend(corners);
            data.extend(order.into_iter().flat_map(u32::to_le_bytes));
            slip.extend(shapes);
        }
        // The groups that share their place go after all the rest: of what is before them, nothing
        // has to know that there are any.
        let mut among = Vec::new();
        for mut aside in asides {
            let (corner, first) = (points.len() / CORNER as usize, data.len() / 4);
            let shape = table.len();
            points.append(&mut aside.points);
            let moved = aside.order.iter().map(|one| one + corner as u32);
            data.extend(moved.flat_map(u32::to_le_bytes));
            table.extend(aside.shapes.into_iter().map(|mut shape| {
                shape.first += first as u32;
                shape
            }));
            among.push(Among {
                shapes: shape..table.len(),
                corners: corner..points.len() / CORNER as usize,
                order: first..data.len() / 4,
            });
        }
        if let Some(museum) = museum.as_mut().filter(|_| !tested) {
            museum.cards = cards(&table, &points, &data);
        }
        let used = data.len() as u32 / 4;
        let usage = vk::BufferUsageFlags::VERTEX_BUFFER;
        let (mut where_at, mut others) = (Vec::new(), Vec::new());
        for corner in points.as_chunks::<{ CORNER as usize }>().0 {
            let (point, other) = corner.split_at(POINT as usize);
            where_at.extend_from_slice(point);
            others.extend_from_slice(other);
        }
        // What goes round has its place after everything that has a track.
        let mut slot = museum.as_ref().map_or(0, |museum| museum.tracks.len());
        for shape in &mut table {
            if let Some(Moving::Spin(_, place)) = &mut shape.moves {
                *place = slot;
                slot += 1;
            }
            if shape.flock() {
                // Which of its corners is the first: see `standing.glsl`.
                let first = data.get(shape.first as usize * 4..).unwrap_or_default();
                let first = first
                    .first_chunk()
                    .map_or(0, |four| u32::from_le_bytes(*four));
                (shape.told.turn[0][0], shape.told.turn[0][2]) = in_two(first);
            }
            shape.bounds = bounds(shape, &points, &data).ok_or("a shape has corners it lacks")?;
            if let Some(moves) = &shape.moves {
                shape.bounds = moves.reach(shape.bounds, museum.as_ref());
            }
        }
        let mut parts = Parts::made(&table, &points, &mut data, gpu.rays.is_some());
        let waiting = match among.as_slice() {
            [one, other] => {
                let all = [&mut where_at, &mut others, &mut data];
                Some(in_one_place((one, other), &mut table, &mut parts, all))
            }
            _ => None,
        };
        let corners = memory.filled(gpu, "corners", &others, usage)?;
        std::mem::drop(others);
        let at = memory.filled(gpu, "points", &where_at, usage)?;
        let many = where_at.len() as u32 / POINT;
        let order = memory.filled(gpu, "order", &data, vk::BufferUsageFlags::INDEX_BUFFER)?;
        let shared = match (waiting, among.first()) {
            (Some(waiting), Some(one)) => {
                let (corner, first) = (one.corners.start as u64, one.order.start as u64);
                let mut made = Vec::new();
                for ([a, b, c], among) in waiting.iter().zip(&among) {
                    let kind = |to: &Buffer, at, data| Kinds {
                        to: to.handle,
                        at,
                        data,
                    };
                    let kinds = [
                        kind(&at, corner * u64::from(POINT), a),
                        kind(&corners, corner * u64::from(CORNER - POINT), b),
                        kind(&order, first * 4, c),
                    ];
                    made.push(Group::new(gpu, memory, among.shapes.clone(), kinds)?);
                }
                let made = <[Group; 2]>::try_from(made).map_err(|_| "two groups and no more")?;
                Some(Blocks::new(made))
            }
            _ => None,
        };
        let data = from.bytes((tones as usize).pow(3) * 8)?;
        let mut like = Like::flat(
            vk::Format::R16G16B16A16_UNORM,
            tones,
            tones,
            vk::ImageUsageFlags::empty(),
        );
        like.size.depth = tones;
        let tones = memory.painted(gpu, "tones", like, &data)?;
        let mut painted = Vec::new();
        for sheet in 0..sheets {
            let mut maps = 0;
            // What is beside a thing in its sheet has nothing to do with it: any
            // smaller, one's light would get into another.
            let kinds = [
                (vk::Format::E5B9G9R9_UFLOAT_PACK32, 3),
                (vk::Format::R8G8B8A8_SRGB, 4),
                (vk::Format::R8G8B8A8_SRGB, 4),
                (vk::Format::A2B10G10R10_UNORM_PACK32, 4),
            ];
            for (n, (format, levels)) in kinds.into_iter().enumerate() {
                let made = from.sheet(gpu, memory, "sheet", format, levels)?;
                maps |= u32::from(made.is_some()) << n;
                painted.push(made);
            }
            painted_on(&mut table, sheet, maps);
        }
        Ok(Self {
            shots: views,
            mirrors,
            far: far as usize,
            shapes: table,
            parts,
            points: at,
            corners,
            order,
            tones,
            sheets: painted,
            triangles: used / 3,
            used: many,
            guard,
            museum,
            finishes,
            slip,
            blocks: shared,
        })
    }

    /// Draws all there is of what `is` says, and `before` each, what it is told: for what is
    /// drawn once, while nobody is looking. The rooms that wait for their place are drawn from
    /// where they wait, that is slower, and not brought for it.
    pub fn draw_all(
        &self,
        gpu: &Gpu,
        commands: vk::CommandBuffer,
        is: impl Fn(&Shape) -> bool,
        before: impl Fn(&Shape),
    ) {
        let device = &gpu.device;
        let kind = vk::IndexType::UINT32;
        let waiting = self.blocks.as_ref().and_then(Blocks::waiting);
        let own = [self.points.handle, self.corners.handle];
        let there = (own, [0, 0], (self.order.handle, 0), (0, 0));
        let waits = waiting.map(|w| {
            let [points, corners, order] = w.at;
            (
                [w.all; 2],
                [points, corners],
                (w.all, order),
                (w.first, w.corner as i32),
            )
        });
        for (from, is_there) in [(Some(there), true), (waits, false)] {
            let Some((corners, at, order, (first, corner))) = from else {
                continue;
            };
            // SAFETY: the caller is recording, inside a pass that waits for all of this, and
            // each shape is whole where it is drawn from.
            unsafe {
                device.cmd_bind_vertex_buffers(commands, 0, &corners, &at);
                device.cmd_bind_index_buffer(commands, order.0, order.1, kind);
            }
            let some = (0..).zip(&self.shapes);
            for (_, shape) in some.filter(|(n, shape)| self.is_there(*n) == is_there && is(shape)) {
                before(shape);
                let begins = shape.first - first;
                // SAFETY: as above.
                unsafe { device.cmd_draw_indexed(commands, shape.count, 1, begins, -corner, 0) };
            }
        }
    }

    /// Whether the `n`th of its shapes can be drawn now: see `blocks.rs`.
    pub fn is_there(&self, n: usize) -> bool {
        self.blocks.as_ref().is_none_or(|blocks| blocks.is_there(n))
    }

    /// What rays meet of each group is known apart, and so is what is seen from each: nought,
    /// what is always there.
    pub fn group_of(&self, n: usize) -> u8 {
        self.blocks.as_ref().map_or(0, |blocks| blocks.of(n))
    }

    pub fn close(self, gpu: &Gpu, memory: &mut Memory) -> Result<(), Error> {
        memory.forget_buffer(gpu, self.points)?;
        memory.forget_buffer(gpu, self.corners)?;
        memory.forget_buffer(gpu, self.order)?;
        if let Some(blocks) = self.blocks {
            blocks.close(gpu, memory)?;
        }
        memory.forget_image(gpu, self.tones)?;
        for sheet in self.sheets.into_iter().flatten().chain(self.finishes) {
            memory.forget_image(gpu, sheet)?;
        }
        Ok(())
    }
}

/// Puts two groups of rooms in the same place, that is as big as the biggest of them: where each
/// corner is, what else it carries and the triangles they make. The first is left there, and
/// both are given back as they go in it. Before them everything stays as it was, and after them
/// there is only the order with less detail of all the shapes: see `parts.rs`.
fn in_one_place(
    (one, other): (&Among, &Among),
    table: &mut [Shape],
    parts: &mut Parts,
    [where_at, others, data]: [&mut Vec<u8>; 3],
) -> [[Vec<u8>; 3]; 2] {
    let corners = (other.corners.start - one.corners.start) as u32;
    let first = (other.order.start - one.order.start) as u32;
    let from = other.order.start * 4;
    for four in data
        .get_mut(from..)
        .unwrap_or_default()
        .as_chunks_mut::<4>()
        .0
    {
        let corner = u32::from_le_bytes(*four);
        if corner >= other.corners.start as u32 {
            *four = (corner - corners).to_le_bytes();
        }
    }
    let own = table.get_mut(other.shapes.clone()).unwrap_or_default();
    own.iter_mut().for_each(|shape| shape.first -= first);
    let coarse = data.split_off(other.order.end * 4);
    let shared = |all: &mut Vec<u8>, (a, b): (&Range<usize>, &Range<usize>), each: usize| {
        let second = all.split_off(b.start * each);
        let first = all.split_off(a.start * each);
        all.extend_from_slice(&first);
        all.resize((a.start + a.len().max(b.len())) * each, 0);
        [first, second]
    };
    let (both, point) = ((&one.corners, &other.corners), POINT as usize);
    let [a, d] = shared(where_at, both, point);
    let [b, e] = shared(others, both, CORNER as usize - point);
    let [c, f] = shared(data, (&one.order, &other.order), 4);
    parts.moved(other.order.end as u32, data.len() as u32 / 4);
    data.extend(coarse);
    [[a, b, c], [d, e, f]]
}

/// A corner's number, for a program that is told of it as it is of a length: what is over so
/// many whole blocks, and how many blocks. Past sixteen million, one of these numbers by itself
/// skips every other corner, and each piece of what flies would take one from the next.
fn in_two(corner: u32) -> (f32, f32) {
    // As `piece` has it in `standing.glsl`.
    const BLOCK: u32 = 65536;
    ((corner % BLOCK) as f32, (corner / BLOCK) as f32)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A file that ends before its time says which one it is, and what to do.
    #[test]
    fn a_file_that_was_cut_short_says_so() {
        let path = std::env::temp_dir().join(format!("silux-short-{}.bin", std::process::id()));
        std::fs::write(&path, [7u8; 10]).unwrap();
        let mut from = Reader::open(&path, 0).unwrap();
        assert_eq!(from.some::<2>().unwrap(), [0x0707_0707; 2]);
        let wrong = from.some::<1>().unwrap_err().to_string();
        assert_eq!(
            wrong,
            format!("{} isn't whole: download it again", path.display())
        );
        assert!(from.bytes(1 << 10).is_err() && from.numbers(9).is_none());
        std::fs::remove_file(&path).unwrap();
    }

    /// With twenty million corners, that the museum has, and with as many as there can be.
    #[test]
    fn each_corner_is_told_apart_from_the_next() {
        for corner in [0, 1, 65535, 65536, (1 << 24) + 1, 19_371_691, u32::MAX] {
            let (over, blocks) = in_two(corner);
            assert_eq!(blocks as u32 * 65536 + over as u32, corner);
        }
        assert_ne!(in_two((1 << 24) + 1), in_two(1 << 24));
    }

    /// Four points become their middle, each channel by itself: in ten bits, one
    /// that spilled into the next would turn a normal round.
    #[test]
    fn half_as_big_is_the_middle_of_each_four() {
        let eight = [
            [0, 10, 255, 4],
            [2, 30, 255, 8],
            [4, 50, 255, 0],
            [6, 70, 255, 4],
        ]
        .concat();
        let made = half_as_big(&eight, 2, vk::Format::R8G8B8A8_UNORM);
        assert_eq!(made, [3, 40, 255, 4]);
        let ten = |r: u32, g: u32, b: u32| (r | g << 10 | b << 20 | 3 << 30).to_le_bytes();
        let four = [
            ten(1023, 0, 512),
            ten(1023, 4, 512),
            ten(1023, 8, 512),
            ten(1023, 0, 512),
        ];
        let made = half_as_big(&four.concat(), 2, vk::Format::A2B10G10R10_UNORM_PACK32);
        assert_eq!(made, ten(1023, 3, 512));
    }

    /// A lamp of the museum has the number of the case's first sheet, and none
    /// of its maps: with them it took itself for a message, and went out.
    #[test]
    fn the_museums_lamps_stay_lit() {
        let made = |flags| Shape {
            first: 0,
            count: 6,
            told: Told {
                flags,
                ..bytemuck::Zeroable::zeroed()
            },
            bounds: Bounds::EMPTY,
            switch: 0,
            moves: None,
        };
        let mut table = [made(0), made(1024 | 4096)];
        painted_on(&mut table, 0, 15);
        assert_eq!(table.each_ref().map(|shape| shape.told.maps), [15, 0]);
        assert_eq!(table[1].shown(1.0), 6);
    }

    /// Ten letters of six corners, two a second from the fifth second on, and
    /// again every twenty.
    #[test]
    fn a_message_writes_itself_and_the_cursor_waits_for_it() {
        let made = |maps| Shape {
            first: 0,
            count: 60,
            told: Told {
                maps,
                flags: 4096,
                turn: [[2.0, 5.0, 20.0], [6.0, 10.0, 0.0], [0.0; 3]],
                ..bytemuck::Zeroable::zeroed()
            },
            bounds: Bounds::EMPTY,
            switch: 0,
            moves: None,
        };
        let shown = |maps, now| made(maps).shown(now);
        assert_eq!(
            [5.0, 5.6, 8.0, 24.0].map(|now| shown(1, now)),
            [0, 6, 36, 60]
        );
        // The one before is still there until it begins again.
        assert_eq!(shown(1, 4.9), 60);
        assert_eq!([6.0, 9.0].map(|now| shown(2, now)), [0, 0]);
        assert_eq!([20.2, 21.5].map(|now| shown(2, now)), [60, 0]);
        assert_eq!(shown(0, 5.0), 60);
    }

    /// The panes of the case and those of the other one in its room, two
    /// metres away, as `pack_engine.py` gives them: one shape for them all.
    #[test]
    fn the_other_case_goes_with_its_room() {
        let corner = |x: f32, y: f32| {
            let mut all = [0u8; CORNER as usize];
            all[..4].copy_from_slice(&x.to_le_bytes());
            all[4..8].copy_from_slice(&y.to_le_bytes());
            all
        };
        let points: Vec<u8> = [(-0.4, 0.3), (0.4, 0.3), (0.4, -0.3), (2.0, 0.3)]
            .into_iter()
            .flat_map(|(x, y)| corner(x, y))
            .collect();
        let whole = [0u32, 1, 3, 0, 1, 2, 3, 3, 3];
        let mut order: Vec<u8> = whole.iter().flat_map(|n| n.to_le_bytes()).collect();
        let mut shape = Shape {
            first: 0,
            count: 9,
            told: bytemuck::Zeroable::zeroed(),
            bounds: Bounds::EMPTY,
            switch: 0,
            moves: None,
        };
        only_the_case(&mut shape, &points, &mut order).expect("its corners are there");
        assert_eq!(shape.count, 3);
        assert_eq!(order[..12], [0u32, 1, 2].map(u32::to_le_bytes).concat());
        // As a door goes: only what is whole where it was, and nothing of the shape after.
        let mut order = [0, 1, 3, 0, 1, 2, 3, 3, 3, 3, 3, 3];
        shape.count = 9;
        let far = |three: &[Vec3; 3]| three.iter().all(|at| at.x > 1.0);
        leave_out(&mut shape, &points, &mut order, far).unwrap();
        assert_eq!((shape.count, &order[..6]), (6, &[0, 1, 3, 0, 1, 2][..]));
        assert_eq!(order[9..], [3, 3, 3]);
        leave_out(&mut shape, &points, &mut order, |_| true).unwrap();
        assert_eq!(shape.count, 0);
        shape.count = 90;
        assert!(leave_out(&mut shape, &points, &mut order, |_| true).is_err());
    }
}
