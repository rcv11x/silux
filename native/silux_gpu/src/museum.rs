//! The museum round the first display case: the file `pack_museum.py` writes,
//! the guard's round through it and where one can walk.

use glam::{Mat4, Quat, Vec2, Vec3, Vec4};

use crate::apart::{self, Flat, Ground};
use crate::ending;
use crate::floors::{self, Floor};
use crate::gait::{Paces, Stands};
use crate::lamps::{Lamp, Sparks, LAMP, MANY};
use crate::moves::{Tracks, POSE, TRACK};
use crate::scene::{Shot, SHARP};
use crate::visit::{Card, DIMS};
use crate::walls::{self, Wall};

pub const MAGIC: &[u8; 16] = b"SILUX ROOMS 6\0\0\0";
/// As many finishes as `frame.glsl` has room for, with two sheets each. The last
/// is the moon: see `sky.frag`.
pub const FINISHES: usize = 12;

/// How a scene's file ends, and before what: which one it is and its version.
const SCENE: &[u8] = b"SILUX SCENE ";
const FOOT: usize = 64;

/// Which scene was drawn, for its results never to be mixed with another's: the museum
/// is only the first of those there may be.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Which {
    pub name: String,
    pub version: String,
}

impl Which {
    /// The one in that file, if it says so.
    pub fn of(path: &std::path::Path) -> Option<Self> {
        use std::io::{Read, Seek, SeekFrom};
        let mut file = std::fs::File::open(path).ok()?;
        file.seek(SeekFrom::End(-(FOOT as i64))).ok()?;
        let mut foot = [0u8; FOOT];
        file.read_exact(&mut foot).ok()?;
        let told = std::str::from_utf8(foot.strip_prefix(SCENE)?).ok()?;
        let (name, version) = told.trim_end_matches('\0').split_once(' ')?;
        // Files are called by it, so nothing that means something in a path.
        let plain = |letter: char| letter.is_ascii_alphanumeric() || letter == '-';
        let fits = !name.is_empty() && name.chars().all(plain) && !version.is_empty();
        fits.then(|| Self {
            name: name.to_owned(),
            version: version.to_owned(),
        })
    }
}

/// What a part of the round is called.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Room {
    /// In the file of a test and, of a room that goes apart, in the name of its own.
    pub key: &'static str,
    /// On the screen, as one goes in; in the table; where there is little room for it; and in
    /// the middle of a sentence.
    pub said: &'static str,
    pub name: &'static str,
    pub short: &'static str,
    pub there: &'static str,
}

const fn room(key: &'static str, names: [&'static str; 4]) -> Room {
    let [said, name, short, there] = names;
    Room {
        key,
        said,
        name,
        short,
        there,
    }
}

/// All the parts a round may have: first the museum's own, in the order its file has them,
/// and then those that go apart (`apart.rs`). A room that is added only needs its line here.
#[rustfmt::skip]
pub const ROOMS: [Room; 10] = [
    room("desk", ["MESA DEL VIGILANTE", "Mesa del vigilante", "MESA", "la mesa"]),
    room("valves", ["LAS VÁLVULAS", "Las válvulas", "VÁLVULAS", "las válvulas"]),
    room("tapes", ["LAS CINTAS", "Las cintas", "CINTAS", "las cintas"]),
    room("courtyard", ["EL PATIO", "El patio", "PATIO", "el patio"]),
    room("baths", ["LOS BAÑOS", "Los baños", "BAÑOS", "los baños"]),
    room("hall", ["LA ENTRADA", "La entrada", "ENTRADA", "la entrada"]),
    room("servers", ["LOS SERVIDORES", "Los servidores", "SERVIDORES", "los servidores"]),
    room("stairs", ["LA ESCALERA", "La escalera", "ESCALERA", "la escalera"]),
    room("gallery", ["EL BALCÓN", "El balcón", "BALCÓN", "el balcón"]),
    room("end", ["EL FINAL", "El final", "FINAL", "el final"]),
];
/// How many of them are the museum's own, and which one is what.
pub const OWN: usize = 4;
const COURTYARD: usize = 3;
const GALLERY: usize = 8;
pub const END: usize = 9;

/// How a round is shared among its parts: which one, and from when to when.
pub type Stretches = Vec<(usize, f32, f32)>;

/// Which part it is that has that name in its file.
pub fn part_called(key: &str) -> Option<usize> {
    ROOMS.iter().position(|room| room.key == key)
}
/// Which of the switched lights the courtyard's lanterns are.
const LANTERNS: u32 = 3;
/// The clouds that go over the moon in each round: how much of it each hides, when it
/// begins to, when it is over it, when it begins to go and when it has gone.
const CLOUDS: [(f32, [f32; 4]); 3] = [
    (0.80, [20.0, 24.5, 28.5, 33.5]),
    (0.72, [43.0, 47.0, 51.0, 55.5]),
    (0.82, [76.0, 80.5, 86.0, 91.5]),
];
/// How bright each is seen by whoever walks free, as an eye gets used to it:
/// what the round sees them at, on average (`tools/museum/exposures.json`).
const BRIGHT: [f32; 4] = [2.2, 2.1, 2.4, 1.8];

/// What the torch gives, in watts, for what is that far. Up close as much light gets to a
/// thing however near it is, or what one leans over to look at would be burnt white; far
/// away less and less gets there, as with any torch.
fn torch(far: f32) -> f32 {
    let far = far / 2.6;
    let much = if far < 1.0 {
        far * far
    } else {
        far.powf(1.3).min(6.0)
    };
    150.0 * much
}

/// What goes round: through where, along which axis, how many radians a second
/// and since which moment of the round.
#[derive(Clone, Copy)]
pub struct Spin {
    pub pivot: Vec3,
    pub axis: Vec3,
    pub speed: f32,
    pub start: f32,
}

impl Spin {
    pub fn read(v: &[f32; 8]) -> Self {
        Self {
            pivot: Vec3::new(v[0], v[1], v[2]),
            axis: Vec3::new(v[3], v[4], v[5]).normalize_or(Vec3::Z),
            speed: v[6],
            start: v[7],
        }
    }

    /// For how long it has turned: it takes a second to get going.
    fn gone(&self, moment: f32) -> f32 {
        let gone = (moment - self.start).max(0.0);
        let first = gone.min(1.0);
        gone - first + first * first / 2.0
    }

    /// From how it was when it was taken out of Blender to how it is.
    pub fn turned(&self, taken: f32, moment: f32) -> Mat4 {
        let angle = (self.speed * (self.gone(moment) - self.gone(taken))) % std::f32::consts::TAU;
        Mat4::from_translation(self.pivot)
            * Mat4::from_quat(Quat::from_axis_angle(self.axis, angle))
            * Mat4::from_translation(-self.pivot)
    }
}

/// A rectangle of the floor.
#[derive(Clone, Copy)]
struct Box2 {
    low: Vec2,
    high: Vec2,
}

impl Box2 {
    fn of([left, bottom, right, top]: Flat) -> Self {
        Self {
            low: Vec2::new(left, bottom),
            high: Vec2::new(right, top),
        }
    }

    fn away(&self, at: Vec2) -> f32 {
        (self.low - at).max(at - self.high).max(Vec2::ZERO).length()
    }

    /// How far along `way` it is entered from outside, if it is.
    fn met(&self, from: Vec2, way: Vec2) -> Option<f32> {
        let way = Vec2::select(way.abs().cmplt(Vec2::splat(1e-6)), Vec2::splat(1e-6), way);
        let (a, b) = ((self.low - from) / way, (self.high - from) / way);
        let (enter, leave) = (a.min(b).max_element(), a.max(b).min_element());
        (enter > 0.0 && enter < leave).then_some(enter)
    }
}

/// Threads of water, all alike, that leave from round the fountain: how many, how far round
/// the first is (as a share of what there is between two), how far from the middle and how
/// high they leave, how fast outwards and up, how high what they fall on is, and how thick.
#[derive(Clone, Copy, Debug)]
pub struct Threads {
    pub many: usize,
    pub first: f32,
    pub far: f32,
    pub high: f32,
    pub out: f32,
    pub up: f32,
    pub falls_on: f32,
    pub thick: f32,
}

impl Threads {
    const NUMBERS: usize = 8;

    fn read(v: &[f32]) -> Self {
        Self {
            many: v[0] as usize,
            first: v[1],
            far: v[2],
            high: v[3],
            out: v[4],
            up: v[5],
            falls_on: v[6],
            thick: v[7],
        }
    }

    /// How long the water takes to fall, and how far from the middle it does.
    pub fn lands(&self) -> (f32, f32) {
        let drop = 2.0 * ending::G * (self.high - self.falls_on).max(0.0);
        let long = (self.up + (self.up * self.up + drop).sqrt()) / ending::G;
        (long, self.far + self.out * long)
    }
}

/// The fountain of the courtyard (`plan.py`): its middle, from how far to how far its water
/// goes round it, and how high the water is. And the threads that fall into its bowl and,
/// the last ones, into the pool.
#[derive(Clone, Copy, Debug)]
pub struct Fountain {
    pub middle: Vec2,
    pub from: f32,
    pub to: f32,
    pub level: f32,
    pub threads: [Threads; 2],
}

impl Fountain {
    const NUMBERS: usize = 5 + 2 * Threads::NUMBERS;

    fn read(v: &[f32]) -> Self {
        let threads = &v[5..];
        Self {
            middle: Vec2::new(v[0], v[1]),
            from: v[2],
            to: v[3],
            level: v[4],
            threads: std::array::from_fn(|n| Threads::read(&threads[n * Threads::NUMBERS..])),
        }
    }

    /// As the programs of the card are told it: its middle, how far its water goes and how
    /// high it is; and from how far, where its threads fall, how many and where the first.
    pub fn told(&self) -> [Vec4; 2] {
        let last = &self.threads[1];
        [
            self.middle.extend(self.to).extend(self.level),
            Vec4::new(self.from, last.lands().1, last.many as f32, last.first),
        ]
    }
}

pub struct Museum {
    pub moon_way: Vec3,
    pub moon_light: Vec3,
    /// The moment of the round everything was taken out of Blender at.
    pub taken: f32,
    fps: f32,
    /// From when to when each switched light comes on.
    switches: [[f32; 2]; 3],
    rooms: [Box2; 4],
    pub fountain: Fountain,
    round: Vec<[f32; TOLD]>,
    solid: Vec<Box2>,
    /// What hides one room from another.
    pub walls: Vec<Wall>,
    /// The ways of what moves, and the lamps that change.
    pub tracks: Tracks,
    pub lamps: Vec<Lamp>,
    pub sparks: Sparks,
    /// Where a drop falls on the water, when for the first time and how often.
    pub drip: Vec4,
    /// Whether it isn't the round what is seen, but only how it ends; and whether what the end
    /// needs is there, for a way that has it after it (`tour.rs`).
    pub ending: bool,
    pub ends: bool,
    /// The cards of its cases, for whoever wants to read one: see `visit.rs`.
    pub cards: Vec<Card>,
    /// What there is over the ground to stand on, and the rooms that aren't in the round with
    /// how bright each is seen: none of it for a test. See `apart.rs`.
    floors: Vec<Floor>,
    apart: Vec<Apart>,
    /// How the guard stands all along the round: see `gait.rs`.
    paces: Option<Paces>,
}

/// Where one of the rooms that aren't in the round is, how bright it is seen and which.
#[derive(Clone, Copy)]
struct Apart {
    within: Box2,
    bright: f32,
    which: u32,
    /// Which part of the round, if it has a name in `ROOMS`.
    part: Option<usize>,
}

/// How many numbers each picture of the round has: `museum_to_engine.py` says
/// which.
const TOLD: usize = 17;

/// Half as wide as somebody is.
const WIDE: f32 = 0.27;
pub const EYES: f32 = 1.62;
/// With one's feet over this, what stands on the ground is no longer in the way.
const UPSTAIRS: f32 = 2.6;

impl Museum {
    /// Out of the numbers of the file, one after another; `next` gives as many
    /// as it is asked for. `walls`, how many numbers they have.
    pub fn read(
        mut next: impl FnMut(usize) -> Option<Vec<f32>>,
        (frames, solid, walls): (usize, usize, usize),
        mirrors: usize,
        [tracks, poses, lamps, sparks]: [usize; 4],
    ) -> Option<(Self, Vec<Vec3>)> {
        let head = next(8)?;
        let switches = next(6)?;
        let rooms = next(16)?;
        let fountain = Fountain::read(&next(Fountain::NUMBERS)?);
        let vec3 = |v: &[f32]| Vec3::new(v[0], v[1], v[2]);
        let box2 = |v: &[f32]| Box2 {
            low: Vec2::new(v[0], v[1]),
            high: Vec2::new(v[2], v[3]),
        };
        let mirrors = next(mirrors * 3)?.chunks(3).map(vec3).collect();
        let round = next(frames * TOLD)?;
        let solid = next(solid * 4)?;
        let walls = walls::read(&next(walls)?)?;
        let tracks = next(tracks * TRACK)?;
        let tracks = Tracks::read(&tracks, &next(poses * POSE)?)?;
        let lamps = next(lamps.min(MANY) * LAMP)?;
        let drip = next(4)?;
        let made = Self {
            sparks: Sparks::read(&next(sparks * 2)?)?,
            drip: Vec4::from_slice(&drip),
            ending: false,
            ends: false,
            // They are looked for once all of it is there: see `scene.rs`.
            cards: Vec::new(),
            paces: None,
            floors: Vec::new(),
            apart: Vec::new(),
            tracks,
            lamps: lamps.as_chunks::<LAMP>().0.iter().map(Lamp::read).collect(),
            moon_way: -vec3(&head).normalize_or(Vec3::NEG_Z),
            moon_light: vec3(&head[3..]),
            taken: head[6],
            fps: head[7].max(1.0),
            switches: std::array::from_fn(|n| [switches[n * 2], switches[n * 2 + 1]]),
            rooms: std::array::from_fn(|n| box2(&rooms[n * 4..])),
            fountain,
            round: round.as_chunks::<TOLD>().0.to_vec(),
            solid: solid.chunks(4).map(box2).collect(),
            walls,
        };
        (!made.round.is_empty()).then_some((made, mirrors))
    }

    /// Two corners of the courtyard's water and how high it is, and of all the floor there is.
    pub fn ground(&self) -> [(Vec2, Vec2, f32); 2] {
        let low = self.rooms.iter().map(|room| room.low);
        let high = self.rooms.iter().map(|room| room.high);
        let floor = (
            low.fold(Vec2::INFINITY, Vec2::min),
            high.fold(Vec2::NEG_INFINITY, Vec2::max),
            0.0,
        );
        let Fountain {
            middle, to, level, ..
        } = self.fountain;
        [(middle - to, middle + to, level), floor]
    }

    /// How long the round lasts, and what comes between one and the next.
    pub fn lasts(&self) -> f32 {
        if self.ending {
            return ending::LONG;
        }
        (self.round.len() - 1) as f32 / self.fps
    }

    /// From where each picture of the round looks, and through which lens.
    pub fn looks(&self) -> impl Iterator<Item = (Vec3, f32)> + '_ {
        let told = self.round.iter();
        told.map(|v| (Vec3::new(v[0], v[1], v[2]), v[6]))
    }

    pub fn rests(&self) -> f32 {
        // The end begins where it ends: there is nothing to wait for.
        if self.ending {
            0.0
        } else {
            2.0
        }
    }

    /// The rooms of the round, one after another: which one, and from when to when.
    pub fn stretches(&self) -> Stretches {
        if self.ending {
            return vec![(END, 0.0, ending::LONG)];
        }
        let mut found = Stretches::new();
        for (n, picture) in self.round.iter().enumerate() {
            let (room, now) = (picture[15] as usize, n as f32 / self.fps);
            match found.last_mut() {
                Some((last, _, to)) if *last == room => *to = now,
                _ => found.push((room, now, now)),
            }
        }
        found
    }

    /// How much each switched light is on, by its number; the first is what is
    /// always as it is. `ends`, whether it is the end.
    pub fn level(&self, switch: u32, moment: f32, ends: bool) -> f32 {
        let Some([from, to]) = self.switches.get((switch as usize).wrapping_sub(1)) else {
            return 1.0;
        };
        if ends && switch == LANTERNS {
            return ending::lanterns(moment);
        }
        let share = ((moment - from) / (to - from)).clamp(0.0, 1.0);
        share * share * (3.0 - 2.0 * share)
    }

    /// How much of the moon the clouds hide: they go over it in the round as the great
    /// machine comes on, among the tapes, and as one walks round the courtyard. What it
    /// gives once it has bounced goes with it: see `clouded` in `common.glsl`.
    pub fn veil(moment: f32) -> f32 {
        let hides = |(much, [comes, over, goes, gone]): (f32, [f32; 4])| {
            let eased = |from: f32, to: f32| {
                let share = ((moment - from) / (to - from)).clamp(0.0, 1.0);
                share * share * (3.0 - 2.0 * share)
            };
            much * (eased(comes, over) - eased(goes, gone))
        };
        CLOUDS.into_iter().map(hides).sum()
    }

    /// When a switched light comes on: from then on, each valve and each lamp
    /// of it has its own pace, as `case.vert` says.
    pub fn begins(&self, switch: usize) -> f32 {
        self.switches.get(switch - 1).map_or(0.0, |[from, _]| *from)
    }

    /// What is seen at a moment of the round, and in which room.
    pub fn at(&self, moment: f32, like: &Shot) -> (Shot, usize) {
        if self.ending {
            return (ending::view(self, moment, like, false), END);
        }
        self.round_at(moment, like)
    }

    pub fn round_at(&self, moment: f32, like: &Shot) -> (Shot, usize) {
        let place = (moment * self.fps).clamp(0.0, (self.round.len() - 1) as f32);
        let (n, share) = (place as usize, place.fract());
        let one = &self.round[n];
        let other = self.round.get(n + 1).unwrap_or(one);
        let v: [f32; TOLD] = std::array::from_fn(|k| one[k] + (other[k] - one[k]) * share);
        let vec3 = |k: usize| Vec3::new(v[k], v[k + 1], v[k + 2]);
        let mut shot = *like;
        (shot.at, shot.target, shot.lens) = (vec3(0), vec3(3), v[6]);
        (shot.torch_to, shot.watts) = (vec3(10), v[13]);
        (shot.exposure, shot.roll) = (v[14], v[16]);
        (shot.free, shot.ends) = (false, false);
        // Where the file has the torch is from before there was a hand to hold it.
        let stands = self.paces.as_ref().and_then(|paces| paces.at(moment));
        shot.held(stands.unwrap_or_else(|| Stands::at_rest(shot.at, shot.target - shot.at)));
        self.carried(&mut shot);
        shot.time = moment;
        (shot, one[15] as usize)
    }

    /// Works out how the guard walks all along the round: only once, when all of it is there.
    pub fn walk(&mut self) {
        let last = (self.round.len() - 1) as f32;
        let seen = |moment: f32| {
            let place = (moment * self.fps).clamp(0.0, last);
            let one = &self.round[place as usize];
            let other = self.round.get(place as usize + 1).unwrap_or(one);
            let vec3 = |k: usize| {
                let of = |v: &[f32; TOLD]| Vec3::new(v[k], v[k + 1], v[k + 2]);
                of(one).lerp(of(other), place.fract())
            };
            (vec3(0), vec3(3) - vec3(0))
        };
        let ground = |at: Vec2, foot: f32| self.ground_at(at, foot);
        self.paces = Some(Paces::of(last / self.fps + 1.0, &seen, &ground));
    }

    /// How high the floor is there, for whoever comes from about that high.
    pub fn ground_at(&self, at: Vec2, foot: f32) -> f32 {
        floors::under(&self.floors, at, foot)
    }

    /// What doesn't change along it: the torch's spot, the lens and the haze.
    fn carried(&self, shot: &mut Shot) {
        (shot.spot, shot.spill, shot.share) = ((21.0, 0.16), (66.0, 0.30), 0.09);
        (shot.focus, shot.stop, shot.air) = (shot.target, SHARP, 0.010);
    }

    /// Two corners of each room.
    pub fn corners(&self) -> [Vec4; 4] {
        self.rooms
            .map(|r| Vec4::new(r.low.x, r.low.y, r.high.x, r.high.y))
    }

    pub fn room(&self, at: Vec3) -> usize {
        let away = |n: usize| self.rooms[n].away(at.truncate());
        (0..self.rooms.len())
            .min_by(|a, b| away(*a).total_cmp(&away(*b)))
            .unwrap_or_default()
    }

    /// With a room that was apart: what it has is in the way, and the door to it isn't.
    /// `part`, which of `ROOMS` it is.
    pub fn joined(&mut self, ground: Ground, part: Option<usize>) {
        for wall in &mut self.walls {
            let ways = ground.ways.iter();
            ways.for_each(|way| wall.opened(way.low, way.high));
        }
        for door in ground.ways.iter().filter_map(|way| way.flat()) {
            let whole = std::mem::take(&mut self.solid);
            let told = |thing: &Box2| [thing.low.x, thing.low.y, thing.high.x, thing.high.y];
            let left = whole
                .iter()
                .flat_map(|thing| apart::without(told(thing), door));
            self.solid = left.map(Box2::of).collect();
        }
        self.solid.extend(ground.solid.into_iter().map(Box2::of));
        self.floors.extend(ground.floors);
        self.apart.push(Apart {
            within: Box2::of(ground.within),
            bright: ground.bright,
            which: ground.which,
            part,
        });
    }

    /// Whether somebody with their feet that high can stand there. The fountain has its
    /// parapet, that is one more thing one bumps into; and over all of them there are only
    /// the floors, that end where their railings are.
    fn is_free(&self, at: Vec2, foot: f32) -> bool {
        foot > UPSTAIRS || !self.solid.iter().any(|thing| thing.away(at) < WIDE)
    }

    fn apart(&self, at: Vec3) -> Option<&Apart> {
        let mut rooms = self.apart.iter();
        rooms.find(|room| room.within.away(at.truncate()) <= 0.0)
    }

    /// How bright it is seen there.
    fn bright(&self, at: Vec3) -> f32 {
        let apart = self.apart(at);
        apart.map_or_else(|| BRIGHT[self.room(at)], |room| room.bright)
    }

    /// Which of the rooms that go apart that is, or nought.
    pub fn which(&self, at: Vec3) -> u32 {
        self.apart(at).map_or(0, |room| room.which)
    }

    /// Which part of the round whoever has their eyes there is in, of `ROOMS`.
    pub fn part(&self, eyes: Vec3) -> usize {
        if let Some(part) = self.apart(eyes).and_then(|room| room.part) {
            return part;
        }
        let own = self.room(eyes).min(OWN - 1);
        // The balcony is over the courtyard, and has nothing of its own round it.
        if own == COURTYARD && eyes.z - EYES > UPSTAIRS {
            GALLERY
        } else {
            own
        }
    }

    /// Whether one can lean as far as there: over a case, but not into a wall nor into
    /// what is taller than somebody.
    pub fn leans_to(&self, at: Vec2) -> bool {
        let tall = |thing: &&Box2| (thing.high - thing.low).max_element() > 2.2;
        !self
            .solid
            .iter()
            .filter(tall)
            .any(|thing| thing.away(at) < 0.12)
    }

    /// Where one gets to, and how high one's feet are there: along what is in the way, not
    /// through it, and up and down the stairs.
    pub fn walked(&self, from: Vec2, foot: f32, step: Vec2) -> (Vec2, f32) {
        let (mut at, mut foot) = (from, foot);
        // No wall is thinner than this, whatever the pictures a second.
        let parts = (step.length() / 0.05).ceil().max(1.0);
        for _ in 0..parts as usize {
            for part in [Vec2::new(step.x, 0.0), Vec2::new(0.0, step.y)] {
                let next = at + part / parts;
                let Some(up) = floors::stood(&self.floors, next, foot) else {
                    continue;
                };
                if self.is_free(next, up) || !self.is_free(at, foot) {
                    (at, foot) = (next, up);
                }
            }
        }
        (at, foot)
    }

    /// All the places one can walk to from there, about that far `apart`: where, how high one's
    /// feet are and whether one can come back. To check that nobody goes through anything nor
    /// gets stuck.
    pub fn reached(&self, from: Vec2, apart: f32) -> Vec<(Vec2, f32, bool)> {
        let key = |at: Vec2, foot: f32| {
            let on = (at / apart).round();
            (on.x as i32, on.y as i32, (foot / 0.30).round() as i32)
        };
        let mut found = std::collections::HashMap::from([(key(from, 0.0), 0)]);
        let mut all = vec![(from, 0.0, false)];
        let mut comes_from: Vec<Vec<usize>> = vec![Vec::new()];
        let mut n = 0;
        while let Some((at, foot, _)) = all.get(n).copied() {
            for turn in 0..8 {
                let way = Vec2::from_angle(turn as f32 * std::f32::consts::FRAC_PI_4);
                let (there, up) = self.walked(at, foot, way * apart * 1.05);
                let which = *found.entry(key(there, up)).or_insert_with(|| {
                    all.push((there, up, false));
                    comes_from.push(Vec::new());
                    all.len() - 1
                });
                if which != n {
                    comes_from[which].push(n);
                }
            }
            n += 1;
        }
        // Backwards from the start: whoever isn't found can't come back.
        let mut left = vec![0];
        all[0].2 = true;
        while let Some(which) = left.pop() {
            for before in std::mem::take(&mut comes_from[which]) {
                if !all[before].2 {
                    all[before].2 = true;
                    left.push(before);
                }
            }
        }
        all
    }

    /// How far what is looked at is, more or less: things as tall as somebody,
    /// the floor or the ceiling.
    fn looked_at(&self, from: Vec3, way: Vec3) -> f32 {
        let flat = way.truncate();
        let long = flat.length().max(1e-4);
        let things = self.solid.iter().filter_map(|thing| {
            let far = thing.met(from.truncate(), flat / long)? / long;
            // Over the things that don't reach the ceiling one sees further.
            let tall = thing.high - thing.low;
            let top = if tall.max_element() > 2.2 { 9.0 } else { 1.4 };
            (from.z + way.z * far < top).then_some(far)
        });
        let far = things.fold(16.0, f32::min);
        let floor = if way.z < -1e-3 { -from.z / way.z } else { 16.0 };
        let roof = if way.z > 1e-3 {
            // From the balcony, the glass over the courtyard is as far as from the floor.
            (4.4f32.max(from.z + 2.8) - from.z) / way.z
        } else {
            16.0
        };
        far.min(floor).min(roof).clamp(0.3, 16.0)
    }

    /// What somebody at `at` looking that way sees, with the torch in the hand,
    /// that points where `hand` says: `before`, how far what they looked at was
    /// and how bright they saw; `measured`, how far it is now, if the picture says it.
    pub fn seen_from(
        &self,
        at: Vec3,
        (way, hand): (Vec3, Vec3),
        like: &Shot,
        (before, measured): ((f32, f32), Option<f32>),
        since: f32,
    ) -> Shot {
        let calm = 1.0 - (-since * 4.0).exp();
        let measured = measured.filter(|far| far.is_finite() && *far > 0.0);
        let there = measured.map_or_else(|| self.looked_at(at, way), |far| far.clamp(0.2, 16.0));
        let far = before.0 + (there - before.0) * calm;
        let mut shot = *like;
        (shot.at, shot.target, shot.lens) = (at, at + way * far, 26.0);
        shot.torch_to = at + hand * far;
        shot.held(Stands::at_rest(at, way));
        shot.watts = torch(far);
        // Near the first case there is more light than anywhere.
        let near = 1.0 - ((at.truncate().length() - 1.0) / 2.0).clamp(0.0, 1.0);
        let bright = self.bright(at);
        let bright = bright + (1.4 - bright) * near;
        shot.exposure = before.1 + (bright - before.1) * (1.0 - (-since * 1.5).exp());
        shot.free = true;
        self.carried(&mut shot);
        shot
    }

    /// What whoever walks free sees from a place, looking at another and once the eyes are
    /// used to it; `lit`, with the torch on.
    pub fn stood(&self, view: &Shot, lit: bool) -> Shot {
        let away = view.target - view.at;
        let way = away.normalize_or(Vec3::Y);
        let measured = Some(away.length());
        let mut seen = self.seen_from(view.at, (way, way), view, ((1.0, 0.0), measured), 1e3);
        (seen.lens, seen.target) = (view.lens, view.target);
        if !lit {
            seen.watts = 0.0;
            seen.exposure -= DIMS;
        }
        seen
    }

    /// From the scene to the moon's shadow map, all of the museum in it.
    pub fn seen_by_the_moon(&self) -> Mat4 {
        let ahead = -self.moon_way;
        let right = ahead.cross(Vec3::Z).normalize_or(Vec3::X);
        let up = right.cross(ahead);
        let (mut low, mut high) = (Vec3::INFINITY, Vec3::NEG_INFINITY);
        for room in &self.rooms {
            for n in 0..8 {
                let pick = |bit: usize, a: f32, b: f32| if n >> bit & 1 == 1 { b } else { a };
                let corner = Vec3::new(
                    pick(0, room.low.x - 0.3, room.high.x + 0.3),
                    pick(1, room.low.y - 0.3, room.high.y + 0.3),
                    pick(2, -0.4, 8.4),
                );
                let seen = Vec3::new(right.dot(corner), up.dot(corner), ahead.dot(corner));
                (low, high) = (low.min(seen), high.max(seen));
            }
        }
        let size = high - low;
        // Nearest is one and furthest nought, as everywhere else.
        let rows = [
            (right * (2.0 / size.x)).extend(-(low.x + high.x) / size.x),
            (up * (-2.0 / size.y)).extend((low.y + high.y) / size.y),
            (ahead / -size.z).extend(high.z / size.z),
            Vec4::W,
        ];
        Mat4::from_cols(rows[0], rows[1], rows[2], rows[3]).transpose()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn small() -> Museum {
        let room = Box2 {
            low: Vec2::ZERO,
            high: Vec2::splat(10.0),
        };
        let wall = |low, high| Box2 { low, high };
        Museum {
            moon_way: Vec3::new(-0.7, -0.3, 0.6).normalize(),
            moon_light: Vec3::ONE,
            taken: 80.0,
            fps: 30.0,
            switches: [[25.0, 29.0], [61.0, 62.0], [-2.0, -1.0]],
            rooms: [room; 4],
            fountain: Fountain::read(&[
                7.5, 7.5, 0.5, 1.5, 0.24, 10.0, 0.0, 0.68, 1.16, 1.0, 0.30, 0.756, 0.0085, 16.0,
                0.5, 0.9, 0.81, 1.05, 0.05, 0.24, 0.0105,
            ]),
            round: vec![[0.0; TOLD]; 31],
            solid: vec![wall(Vec2::new(4.0, 0.0), Vec2::new(4.2, 10.0))],
            walls: Vec::new(),
            tracks: Tracks::default(),
            lamps: Vec::new(),
            sparks: Sparks::read(&[]).unwrap(),
            drip: Vec4::ZERO,
            cards: Vec::new(),
            floors: Vec::new(),
            apart: Vec::new(),
            paces: None,
            ending: false,
            ends: false,
        }
    }

    /// The one it says at its end, or none: a file of before didn't.
    #[test]
    fn a_scene_says_which_one_it_is() {
        let path = std::env::temp_dir().join(format!("silux-scene-{}", std::process::id()));
        let told = |foot: &[u8]| {
            let mut all = vec![7u8; 100];
            all.extend(foot);
            all.resize(100 + FOOT, 0);
            std::fs::write(&path, all).unwrap();
            Which::of(&path)
        };
        let found = told(b"SILUX SCENE museum 0.1").unwrap();
        assert_eq!((&*found.name, &*found.version), ("museum", "0.1"));
        for wrong in [
            &b"something else"[..],
            b"SILUX SCENE ../up 1",
            b"SILUX SCENE museum",
        ] {
            assert_eq!(told(wrong), None);
        }
        std::fs::remove_file(&path).unwrap();
        assert_eq!(Which::of(&path), None);
    }

    /// How much light gets to what one looks at: the same from a hand's breadth away as
    /// from two metres and a half, and never more than that.
    #[test]
    fn the_torch_burns_nothing_up_close() {
        let gets_there = |far: f32| torch(far) / (far * far);
        let usual = gets_there(2.6);
        for n in 1..160 {
            let far = n as f32 * 0.1;
            let much = gets_there(far) / usual;
            assert!(much < 1.001 && (far > 2.6 || much > 0.999), "{far}: {much}");
            // And no jump where it goes from one sum to the other.
            assert!(torch(far + 0.01) / torch(far) < 1.25);
        }
    }

    #[test]
    fn nobody_goes_through_a_wall() {
        let museum = small();
        let from = Vec2::new(3.0, 5.0);
        // However long the step, and sliding along it.
        let (at, foot) = museum.walked(from, 0.0, Vec2::new(5.0, 1.0));
        assert!(at.x < 4.0 - WIDE + 0.06 && at.y > 5.9 && foot == 0.0);
    }

    /// A room past the wall, with a door in it and a gallery one gets to by some stairs.
    fn another_room() -> Ground {
        let ways = [3.9, 4.4, 0.0, 4.3, 5.6, 2.2];
        let floors = [
            [1.0, 6.0, 2.0, 12.0, 4.0, 0.0, 3.0, 0.0],
            [0.0, 12.0, 0.0, 14.0, 10.0, 3.0, 0.0, 0.0],
        ];
        let mut told = vec![4.2, 0.0, 14.0, 10.0, 2.9, 1.0, 0.0, 0.0];
        told.extend([13.0, 5.0, 14.0, 6.0]);
        told.extend(floors.concat());
        told.extend(ways);
        let mut left = told.into_iter();
        let next = move |many| Some(left.by_ref().take(many).collect());
        let many = apart::Many::read([0, 0, 0, 1, 2, 1, 0, 0]);
        Ground::read(next, many).unwrap()
    }

    #[test]
    fn a_room_that_was_apart_is_gone_into_by_its_door() {
        let mut museum = small();
        let east = Vec2::new(4.0, 0.0);
        let (at, _) = museum.walked(Vec2::new(2.0, 5.0), 0.0, east);
        assert!(at.x < 4.0);
        assert_eq!(museum.bright(Vec3::new(8.0, 5.0, EYES)), BRIGHT[0]);
        museum.joined(another_room(), part_called("hall"));
        let part = |x| ROOMS[museum.part(Vec3::new(x, 5.0, EYES))].key;
        assert_eq!((part(2.0), part(8.0)), ("desk", "hall"));
        let (at, _) = museum.walked(Vec2::new(2.0, 5.0), 0.0, east);
        assert!(at.x > 5.9, "{at}");
        assert_eq!(museum.bright(Vec3::new(8.0, 5.0, EYES)), 2.9);
        let which = |x| museum.which(Vec3::new(x, 5.0, EYES));
        assert_eq!((which(2.0), which(8.0)), (0, 1));
        // Beside the door the wall is still there.
        let (at, _) = museum.walked(Vec2::new(2.0, 8.0), 0.0, east);
        assert!(at.x < 4.0, "{at}");
    }

    /// Up the stairs to the gallery and over what is in the way on the ground; and not off it.
    #[test]
    fn upstairs_the_things_of_the_ground_are_not_in_the_way() {
        let mut museum = small();
        museum.joined(another_room(), None);
        let (at, foot) = museum.walked(Vec2::new(5.5, 3.0), 0.0, Vec2::new(7.4, 0.0));
        assert!((foot - 3.0).abs() < 1e-3 && at.x > 12.8, "{at} {foot}");
        let (at, foot) = museum.walked(at, foot, Vec2::new(0.6, 3.0));
        assert!(at.y > 5.9 && foot == 3.0, "{at} {foot}");
        let (at, foot) = museum.walked(at, foot, Vec2::new(-5.0, 0.0));
        assert!(at.x > 12.1 && foot == 3.0, "{at} {foot}");
    }

    /// The numbers of the fountain go where they should, and its water falls in it.
    #[test]
    fn the_water_of_the_fountain_falls_in_its_pool() {
        let fountain = small().fountain;
        let [bowl, pool] = fountain.threads;
        assert_eq!((bowl.many, pool.many), (10, 16));
        assert!(bowl.falls_on > pool.falls_on && pool.falls_on == fountain.level);
        for threads in fountain.threads {
            let (long, far) = threads.lands();
            let high = threads.high + threads.up * long - ending::G / 2.0 * long * long;
            assert!((high - threads.falls_on).abs() < 1e-4);
            assert!((far - threads.far - threads.out * long).abs() < 1e-5);
        }
        let [middle, round] = fountain.told();
        assert_eq!((middle.z, middle.w, round.x), (1.5, 0.24, 0.5));
        assert!(round.x < round.y && round.y < middle.z);
    }

    #[test]
    fn what_turns_comes_back_and_nothing_moves_before_its_time() {
        let spin = Spin::read(&[1.0, 2.0, 3.0, 0.0, 0.0, 1.0, 2.0, 50.0]);
        let point = Vec3::new(2.0, 2.0, 3.0);
        assert!(
            spin.turned(80.0, 80.0)
                .transform_point3(point)
                .distance(point)
                < 1e-4
        );
        let still = spin.turned(80.0, 10.0);
        let later = spin.turned(80.0, 49.0);
        assert!(still.abs_diff_eq(later, 1e-4));
        let level = |switch, moment| small().level(switch, moment, false);
        assert!((level(1, 24.0), level(1, 30.0)) == (0.0, 1.0));
        assert!(level(0, 0.0) == 1.0);
    }

    /// Every room that goes apart has its names, for a result to tell them all.
    #[test]
    fn every_room_has_its_names() {
        for key in apart::ON_THE_WAY {
            assert!(part_called(key).is_some_and(|part| part >= OWN), "{key}");
        }
        for (n, room) in ROOMS.iter().enumerate() {
            assert_eq!(part_called(room.key), Some(n));
            assert_eq!(room.said.to_lowercase(), room.name.to_lowercase());
        }
    }

    #[test]
    fn a_cloud_goes_over_the_moon_and_away() {
        assert!(Museum::veil(0.0) == 0.0 && Museum::veil(120.0) == 0.0);
        for (much, [comes, over, goes, gone]) in CLOUDS {
            assert!((Museum::veil((over + goes) / 2.0) - much).abs() < 1e-4 && much < 1.0);
            // Between one and the next all of the moon is seen.
            assert!(Museum::veil(comes).abs() < 1e-4 && Museum::veil(gone).abs() < 1e-4);
        }
        // Slowly: nobody takes it for a lamp that fails.
        let quick = (0..1200).map(|n| {
            let now = n as f32 / 10.0;
            (Museum::veil(now + 0.1) - Museum::veil(now)).abs()
        });
        assert!(quick.fold(0.0, f32::max) < 0.035);
    }

    #[test]
    fn the_moon_sees_all_of_it() {
        let museum = small();
        let through = museum.seen_by_the_moon();
        for corner in [Vec3::new(0.0, 0.0, 0.0), Vec3::new(10.0, 10.0, 8.0)] {
            let seen = through.project_point3(corner);
            assert!(seen.x.abs() <= 1.0 && seen.y.abs() <= 1.0);
            assert!((0.0..=1.0).contains(&seen.z));
        }
        // What is nearer to it has more.
        let near = through.project_point3(museum.moon_way * 2.0).z;
        assert!(near > through.project_point3(Vec3::ZERO).z);
    }
}
