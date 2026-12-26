//! The end, as a prototype that isn't in the round: `--ending` opens it by itself. What
//! is in the last case gets too hot, sparks run along its cable, the glass bursts, time
//! almost stops and then it goes back until nothing has happened.
//!
//! All there is in the engine is where it is because of the moment of the round. So here
//! it is the moment that slows down, stops and goes back, and the splinters, the drops,
//! the sparks and the paper do it with it: each flies by a sum of its own, worked out
//! again for every picture, the same every time.

use std::f32::consts::{FRAC_PI_2, FRAC_PI_4, PI, TAU};

use bytemuck::Zeroable;
use glam::{Mat4, Quat, Vec2, Vec3};

use crate::bounds::Bounds;
use crate::debris::{self, Heap};
use crate::lamps::Told as Lamp;
use crate::museum::Museum;
use crate::scene::{Moving, Shape, Shot, Told, CORNER};

/// How long it takes, and which moment of the round it breaks at: everything is on by
/// then.
pub const LONG: f32 = 22.5;
pub const BREAKS: f32 = 104.0;
/// Seconds of the prototype: when it breaks, when time turns back, and how long it takes
/// to be whole again and to be as at the beginning.
pub const BROKEN: f32 = 7.5;
pub const TURNS: f32 = 6.2;
const MENDED: f32 = 2.2;
const RESTS: f32 = 4.6;
/// How much of its pace time keeps when it almost stops.
const SLOW: f32 = 0.03;
pub const G: f32 = 9.81;

/// The last case (`plan.py`): its middle on the floor, half as wide as it is, from where
/// to where its glass goes, and how it is turned.
pub const CASE: Vec2 = Vec2::new(12.6, 8.0);
pub const HALF: f32 = 0.60;
pub const LOW: f32 = 0.84;
pub const HIGH: f32 = 2.04;
pub const TURN: f32 = FRAC_PI_4;
/// The middle of the S.
pub const HEART: Vec3 = Vec3::new(12.6, 8.0, 1.46);
/// The island it stands on, and the water round it.
pub const ISLAND: f32 = 3.35;
pub const WATER: f32 = -0.16;
/// Where the cable with the sparks goes (`grey_museum.py`).
const CABLE: [Vec3; 8] = [
    Vec3::new(10.8, 15.8, 2.30),
    Vec3::new(10.8, 15.6, 0.60),
    Vec3::new(10.9, 14.6, 0.05),
    Vec3::new(11.2, 12.6, 0.05),
    Vec3::new(12.2, 11.0, 0.04),
    Vec3::new(13.2, 9.9, 0.04),
    Vec3::new(13.35, 9.0, 0.05),
    Vec3::new(13.28, 8.68, 0.84),
];
/// For how long they run along it.
pub const RUN: f32 = 3.2;

/// Marks of a shape's `switch` that aren't one of the museum's lights: only there while
/// the case is whole, only once it is broken, and what gets hot.
pub const WHOLE: u32 = 16;
pub const PIECES: u32 = 17;
pub const HOT: u32 = 18;
/// Of a shape's flags: see `common.glsl`.
const MUSEUM: u32 = 1024;
const GLOWS: u32 = 4096;
const FLOCK: u32 = 524_288;

fn eased(share: f32) -> f32 {
    let share = share.clamp(0.0, 1.0);
    share * share * (3.0 - 2.0 * share)
}

/// Seconds since it broke, `now` seconds into the prototype; before that, under nought.
/// It begins and ends standing still at the same moment, so it can go round and round.
pub fn since(now: f32) -> f32 {
    let (start, now) = (0.5 - BROKEN, now.clamp(0.0, LONG));
    if now < 1.0 {
        return start + now * now / 2.0;
    }
    let gone = now - BROKEN;
    // The blow, at its real pace; then it brakes, and then it hardly moves.
    let braked = |gone: f32| {
        let share = ((gone - 0.06) / 0.20).clamp(0.0, 1.0);
        0.06 + 0.20 * (share - (1.0 - SLOW) * share * share / 2.0)
    };
    if gone < 0.06 {
        return gone;
    }
    let crawled = |gone: f32| braked(gone) + SLOW * (gone - 0.26).max(0.0);
    if gone < TURNS {
        return crawled(gone);
    }
    let (most, back) = (crawled(TURNS), gone - TURNS);
    if back < MENDED {
        return most * (1.0 - (back / MENDED).powf(2.2));
    }
    // From the pace it comes back with to standing still where it began.
    let share = ((back - MENDED) / RESTS).min(1.0);
    let pace = -most * 2.2 / MENDED * RESTS;
    let (two, three) = (share * share, share * share * share);
    pace * (three - 2.0 * two + share) + start * (3.0 * two - 2.0 * three)
}

/// Whether the glass is in pieces at that moment of the round.
pub fn is_broken(moment: f32) -> bool {
    moment > BREAKS
}

/// How much the lanterns give: they falter, and are left almost out.
pub fn lanterns(moment: f32) -> f32 {
    let gone = moment - BREAKS;
    let falls = eased((gone + 6.2) / 5.6);
    let falters = 0.13 * (gone * 5.1).sin() * eased((gone + 6.5) / 2.0) * eased(-gone / 1.5);
    (1.0 + 0.35 * eased((gone + 6.8) / 1.5) - 1.19 * falls + falters).max(0.05)
}

/// How bright the S is, for one that is as always.
pub fn heat(moment: f32) -> f32 {
    let gone = moment - BREAKS;
    1.0 + 1.6 * eased((gone + 6.0) / 3.0) + 7.4 * eased((gone + 2.6) / 2.4)
}

/// Where the sparks are along the cable, from nought to one, while they run.
fn along(gone: f32) -> Option<Vec3> {
    let share = (gone + RUN) / RUN;
    (0.0..1.0).contains(&share).then(|| on_the_cable(share))
}

pub fn on_the_cable(share: f32) -> Vec3 {
    let steps = CABLE.windows(2).map(|two| two[0].distance(two[1]));
    let mut left = share.clamp(0.0, 1.0) * steps.sum::<f32>();
    for two in CABLE.windows(2) {
        let long = two[0].distance(two[1]);
        if left <= long {
            return two[0].lerp(two[1], left / long);
        }
        left -= long;
    }
    CABLE[CABLE.len() - 1]
}

/// The two lamps it takes over: what the sparks light on their way, and what the S does
/// once it is too hot. In the places of the one that throws sparks and the one that
/// swings, which can't be seen from there.
pub fn lamps(moment: f32, lamps: &mut [Lamp]) {
    let gone = moment - BREAKS;
    let down = |at: Vec3| at - Vec3::Z + Vec3::X * 0.01;
    if let Some(lamp) = lamps.get_mut(2) {
        // It comes and goes little and slowly: what flickers are the sparks, that are small.
        let strong = eased((gone + RUN) / 0.4) * eased(-gone / 0.25);
        let strong = strong * (1.0 + 0.18 * (gone * 9.0).sin());
        let at = along(gone).unwrap_or(CABLE[0]) + Vec3::Z * 0.30;
        let light = Vec3::new(1.0, 0.62, 0.28) * 1.5 * strong;
        *lamp = Lamp::made((at, down(at)), light, (150.0, 0.8, 4.0));
    }
    if let Some(lamp) = lamps.get_mut(0) {
        let much = heat(moment) - 1.0;
        let white = eased((much - 2.0) / 5.0);
        let light = Vec3::new(1.0, 0.42, 0.12).lerp(Vec3::new(1.0, 0.86, 0.68), white);
        let at = HEART + Vec3::Z * 0.42;
        *lamp = Lamp::made((at, down(at)), light * much * 0.9, (156.0, 0.9, 9.0));
    }
}

/// Numbers by chance, always the same ones.
pub struct Chance(u32);

impl Chance {
    pub fn new(first: u32) -> Self {
        Self(first)
    }

    pub fn next(&mut self) -> f32 {
        // Marsaglia's xorshift.
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 17;
        self.0 ^= self.0 << 5;
        (self.0 >> 8) as f32 / (1 << 24) as f32
    }

    pub fn from(&mut self, low: f32, high: f32) -> f32 {
        low + (high - low) * self.next()
    }

    pub fn way(&mut self) -> Vec3 {
        let (z, angle) = (self.from(-1.0, 1.0), self.from(0.0, TAU));
        let flat = (1.0 - z * z).sqrt();
        Vec3::new(flat * angle.cos(), flat * angle.sin(), z)
    }
}

/// How one little thing flies, by the moment of the round.
#[derive(Clone, Copy, Debug)]
pub struct Flight {
    pivot: Vec3,
    how: How,
}

#[derive(Clone, Copy, Debug)]
pub enum How {
    /// Thrown when the glass breaks, and turning.
    Thrown { way: Vec3, axis: Vec3, spin: f32 },
    /// Only there for a while from when it is born: a spark, that bounces and goes out.
    Spark {
        born: f32,
        way: Vec3,
        floor: f32,
        life: f32,
    },
    /// A drop of a thread of water, one after another, from where it leaves until it
    /// gets to the water.
    Drip {
        born: f32,
        way: Vec3,
        every: f32,
        lasts: f32,
    },
    /// Let go of at that moment: it falls turning over, bounces and stays there.
    Dropped {
        born: f32,
        way: Vec3,
        axis: Vec3,
        spin: f32,
        floor: f32,
    },
    /// The same, again and again: what splashes where water falls.
    Splash { born: f32, way: Vec3, every: f32 },
    /// Lying on the floor until the air takes it round the S.
    Blown {
        from: f32,
        far: f32,
        angle: f32,
        high: f32,
        pace: f32,
        axis: Vec3,
        spin: f32,
    },
    /// A pane on its hinges, that the air moves a little.
    Hinged { axis: Vec3, open: f32 },
}

/// How much air there is, and all that has gone by until then.
fn wind(gone: f32) -> (f32, f32) {
    let (low, high, from, long) = (0.10, 1.0, -5.5, 5.0);
    let share = (gone - from) / long;
    // The sum of `eased`, by hand.
    let sum = |s: f32| match s {
        s if s <= 0.0 => 0.0,
        s if s >= 1.0 => 0.5 + (s - 1.0),
        s => s * s * s - s * s * s * s / 2.0,
    };
    let now = low + (high - low) * eased(share);
    (now, low * gone + (high - low) * long * sum(share))
}

/// How far something thrown that way is, once that long has gone by.
pub fn fallen(way: Vec3, gone: f32) -> Vec3 {
    way * gone - Vec3::Z * (G / 2.0 * gone * gone)
}

/// Where something that bounces on the floor is, and how it goes: three times, lower each
/// one, and the rest along the floor.
fn bounced(from: Vec3, way: Vec3, floor: f32, gone: f32) -> (Vec3, Vec3) {
    let (mut from, mut way, mut left) = (from, way, gone);
    for _ in 0..3 {
        let drop = (from.z - floor).max(0.0);
        let lands = (way.z + (way.z * way.z + 2.0 * G * drop).max(0.0).sqrt()) / G;
        if left <= lands {
            return (from + fallen(way, left), way - Vec3::Z * G * left);
        }
        from = (from + fallen(way, lands)).with_z(floor);
        way = (way.with_z(0.0) * 0.62).with_z(0.34 * (G * lands - way.z));
        left -= lands;
    }
    // It rolls and stops.
    let flat = way.with_z(0.0);
    (from + flat * (1.0 - (-left * 5.0).exp()) / 5.0, flat)
}

impl Flight {
    pub fn at(&self, moment: f32) -> Mat4 {
        let gone = moment - BREAKS;
        let gone_there = |to: Vec3, turned: Quat, size: f32| {
            Mat4::from_scale_rotation_translation(Vec3::splat(size), turned, to)
                * Mat4::from_translation(-self.pivot)
        };
        match self.how {
            How::Thrown { way, axis, spin } => {
                let gone = gone.max(0.0);
                // The air holds it back a little.
                let moved = fallen(way * (1.0 - 0.3 * gone), gone);
                gone_there(
                    self.pivot + moved,
                    Quat::from_axis_angle(axis, spin * gone),
                    1.0,
                )
            }
            How::Spark {
                born,
                way,
                floor,
                life,
            } => {
                let gone = gone - born;
                if !(0.0..life).contains(&gone) {
                    return gone_there(self.pivot, Quat::IDENTITY, 0.0);
                }
                let (at, now) = bounced(self.pivot, way, floor, gone);
                let turned = Quat::from_rotation_arc(Vec3::Z, now.normalize_or(Vec3::Z));
                // As it cools it burns down: how small it is says how red (`case.vert`).
                let left = 1.0 - gone / life;
                gone_there(at, turned, left.powf(0.7))
            }
            How::Drip {
                born,
                way,
                every,
                lasts,
            } => {
                let gone = (gone - born).rem_euclid(every);
                // A drop trembles as it falls, more round or more long.
                let size = if gone < lasts { 1.0 } else { 0.0 };
                gone_there(self.pivot + fallen(way, gone), Quat::IDENTITY, size)
            }
            How::Dropped {
                born,
                way,
                axis,
                spin,
                floor,
            } => {
                let gone = gone - born;
                if gone < 0.0 {
                    return gone_there(self.pivot, Quat::IDENTITY, 0.0);
                }
                let (at, _) = bounced(self.pivot, way, floor, gone);
                // It stops turning as it stops, and lies flat.
                let rests = eased((gone - 0.9) / 0.5);
                let turned = Quat::from_axis_angle(axis, spin * gone.min(1.4));
                let about = Quat::from_rotation_z(spin * 1.7);
                gone_there(at, turned.slerp(about, rests), 1.0)
            }
            How::Splash { born, way, every } => {
                let gone = (gone - born).rem_euclid(every);
                let lasts = 2.0 * way.z / G;
                let size = if gone < lasts { 1.0 } else { 0.0 };
                gone_there(self.pivot + fallen(way, gone), Quat::IDENTITY, size)
            }
            How::Blown {
                from,
                far,
                angle,
                high,
                pace,
                axis,
                spin,
            } => {
                let (_, by) = wind(gone);
                let taken = eased((gone - from) / 2.6);
                let round = by - wind(from).1;
                let round = if gone > from { round } else { 0.0 };
                let angle = angle + round * pace;
                let out = far * (1.0 + 0.16 * (round * 1.3 + angle).sin() * taken);
                let up = high * taken * (0.75 + 0.25 * (round * 1.9 + far * 5.0).sin());
                let at = CASE + Vec2::from_angle(angle) * out;
                let turned = Quat::from_axis_angle(axis, spin * round * taken);
                gone_there(at.extend(self.pivot.z + up), turned, 1.0)
            }
            How::Hinged { axis, open } => {
                let (now, by) = wind(gone);
                let sways = 0.05 * now * ((by * 2.3).sin() + 0.4 * (by * 5.1 + 1.0).sin());
                let turned = Quat::from_axis_angle(axis, open + sways);
                gone_there(self.pivot, turned, 1.0)
            }
        }
    }

    pub fn new(pivot: Vec3, how: How) -> Self {
        Self { pivot, how }
    }

    /// Where its middle is, that long since it broke.
    pub fn when(&self, gone: f32) -> Vec3 {
        self.at(BREAKS + gone).transform_point3(self.pivot)
    }

    /// Some of the places it is at, for the box that has it wherever it goes.
    pub fn middles(&self) -> impl Iterator<Item = Vec3> + '_ {
        // What isn't of the end has a moment of its own.
        let (from, long) = match self.how {
            How::Spark { born, life, .. } if born < since(0.0) => (born, life),
            How::Dropped { born, .. } => (born, 2.0),
            _ => (0.0, 0.0),
        };
        (0..=60).map(move |k| {
            let share = k as f32 / 60.0;
            let moment = if long > 0.0 {
                BREAKS + from + share * long
            } else {
                BREAKS + since(share * LONG)
            };
            // Where it isn't seen it is as small as nothing.
            self.at(moment).transform_point3(self.pivot)
        })
    }
}

/// How far round the pieces one has gone, from nought to one, and how far back.
fn goes_round(now: f32) -> (f32, f32) {
    let turns = eased((now - BROKEN - 0.15) / (TURNS - 0.4));
    let leaves = eased((now - BROKEN - TURNS - MENDED * 0.6) / (RESTS + 0.6));
    (turns, leaves)
}

/// Which way one stands from the S, as an angle on the plan.
fn stands_at(now: f32) -> f32 {
    let (turns, leaves) = goes_round(now);
    -FRAC_PI_4 + (FRAC_PI_2 * turns) * (1.0 - leaves)
}

/// Where the eyes are: nearer and nearer, then a quarter round the pieces, and back.
pub fn stands(now: f32) -> Vec3 {
    let (turns, leaves) = goes_round(now);
    let comes = eased(now / (BROKEN + 0.4));
    let near = 3.35 - 0.95 * comes - 0.35 * turns;
    let far = near + (3.35 - near) * leaves;
    let breath = 0.004 * (now * 1.65).sin();
    let high = 1.62 - 0.14 * turns * (1.0 - leaves) + breath;
    (CASE + Vec2::from_angle(stands_at(now)) * far).extend(high)
}

/// How far the S has to turn for it to look at whoever stands there, from how it is while
/// one waits for it to break: in the round it looks at the guard (`grey_museum.py`), but
/// here time crawls and one goes round it all the same.
pub fn s_turns(eye: Vec3) -> f32 {
    (eye.truncate() - CASE).to_angle() + FRAC_PI_4
}

/// What one sees from there.
pub fn view(museum: &Museum, now: f32, like: &Shot) -> Shot {
    let now = now.rem_euclid(LONG);
    let gone = since(now);
    let mut shot = museum.round_at(BREAKS + gone, like).0;
    shot.time = BREAKS + gone;
    let (turns, leaves) = goes_round(now);
    let round = Vec2::from_angle(stands_at(now));
    shot.at = stands(now);
    // A little aside from the S, for it not to be always right in the middle.
    let aside = round.perp() * 0.10 * (turns * PI).sin();
    shot.target = HEART + aside.extend(0.02);
    (shot.focus, shot.lens, shot.roll) = (shot.target, 30.0, 0.0);
    shot.stop = 8.0 - 2.5 * turns * (1.0 - leaves);
    let left = Vec3::Z.cross(shot.target - shot.at).normalize_or(Vec3::X);
    shot.torch_at = shot.at + left * 0.26 - Vec3::Z * 0.24;
    shot.torch_to = HEART + Vec3::Z * 0.10;
    shot.watts = 95.0 * (1.0 - 0.35 * turns * (1.0 - leaves));
    // The eye gets used to what the S gives.
    shot.exposure -= 0.55 * eased((heat(shot.time) - 1.5) / 6.0);
    shot
}

/// Half as many bits, for what the light of a corner is kept in.
fn half(value: f32) -> u16 {
    let bits = value.max(0.0).to_bits();
    let power = (bits >> 23) as i32 - 127 + 15;
    match power {
        ..=0 => 0,
        1..=30 => ((power as u32) << 10 | (bits >> 13 & 1023)) as u16,
        _ => 0x7bff,
    }
}

/// How a corner is, but for where.
#[derive(Clone, Copy)]
pub struct Look {
    pub diffuse: [u8; 3],
    /// What it sends back seen straight on, and how rough it is.
    pub shine: [u8; 4],
    pub still: Vec3,
}

/// Corners and the order they go in, on top of the ones there are.
pub struct Pile {
    corners: Vec<u8>,
    pub order: Vec<u32>,
    first: (u32, u32),
}

impl Pile {
    /// On top of so many corners and places in the order.
    pub fn on(first: (u32, u32)) -> Self {
        Self {
            corners: Vec::new(),
            order: Vec::new(),
            first,
        }
    }

    /// What there is in it: its corners and the order they go in.
    pub fn done(self) -> (Vec<u8>, Vec<u32>) {
        (self.corners, self.order)
    }
}

impl Pile {
    pub fn many(&self) -> u32 {
        self.first.0 + (self.corners.len() / CORNER as usize) as u32
    }

    pub fn corner(&mut self, at: Vec3, normal: Vec3, place: [f32; 2], look: Look) {
        let out = &mut self.corners;
        at.to_array()
            .iter()
            .for_each(|v| out.extend(v.to_le_bytes()));
        let snorm = normal.to_array().map(|v| (v * 32767.0) as i16);
        snorm
            .iter()
            .chain(&[0])
            .for_each(|v| out.extend(v.to_le_bytes()));
        let unorm = place.map(|v| (v.clamp(0.0, 1.0) * 65535.0 + 0.5) as u16);
        unorm.iter().for_each(|v| out.extend(v.to_le_bytes()));
        let [r, g, b] = look.diffuse;
        out.extend([r, g, b, 255]);
        out.extend(look.shine);
        let still = look.still.extend(1.0).to_array().map(half);
        still.iter().for_each(|v| out.extend(v.to_le_bytes()));
    }

    /// One more corner, that is the next one in the order too.
    pub fn push(&mut self, at: Vec3, normal: Vec3, look: Look) {
        self.order.push(self.many());
        self.corner(at, normal, [0.0; 2], look);
    }

    fn triangle(&mut self, three: [Vec3; 3], normals: [Vec3; 3], look: Look) {
        for (at, normal) in three.into_iter().zip(normals) {
            self.order.push(self.many());
            self.corner(at, normal, [0.0; 2], look);
        }
    }

    /// Flat, whichever way it is seen from.
    pub fn flat(&mut self, three: [Vec3; 3], look: Look) {
        let normal = (three[1] - three[0]).cross(three[2] - three[0]);
        self.triangle(three, [normal.normalize_or(Vec3::Z); 3], look);
    }

    /// What has been put since `from` as a shape: in pieces of `each` corners, with a
    /// flight each from the `slot`th on.
    pub fn shape(&self, from: u32, how: (u32, u32, u32), flock: Option<(usize, u32)>) -> Shape {
        let (kind, flags, switch) = how;
        let count = self.first.1 + self.order.len() as u32 - from;
        let mut told = Told {
            kind,
            flags: flags | MUSEUM,
            silver: [if kind == 2 { 0.02 } else { 1.0 }, 0.0],
            ..Told::zeroed()
        };
        let moves = flock.map(|(slot, each)| {
            (told.flags, told.sheet) = (told.flags | FLOCK, slot as u32);
            told.turn[0] = [0.0, each as f32, 0.0];
            Moving::Flock(slot, (count / each) as usize)
        });
        Shape {
            first: from,
            count,
            told,
            bounds: Bounds::EMPTY,
            switch,
            moves,
        }
    }

    pub fn here(&self) -> u32 {
        self.first.1 + self.order.len() as u32
    }
}

/// What a flat piece with corners is once it is cut by where the pane ends.
fn cut(piece: Vec<Vec2>, half: Vec2) -> Vec<Vec2> {
    let sides = [
        (Vec2::X, half.x),
        (Vec2::NEG_X, half.x),
        (Vec2::Y, half.y),
        (Vec2::NEG_Y, half.y),
    ];
    sides.into_iter().fold(piece, |piece, (way, most)| {
        let mut kept = Vec::new();
        for (n, a) in piece.iter().enumerate() {
            let b = piece[(n + 1) % piece.len()];
            let (one, other) = (most - way.dot(*a), most - way.dot(b));
            if one >= 0.0 {
                kept.push(*a);
            }
            if one * other < 0.0 {
                kept.push(a.lerp(b, one / (one - other)));
            }
        }
        kept
    })
}

/// How a pane as big as that breaks: long knives from where it is hit, smaller the
/// nearer they are.
pub fn broken(half: Vec2, hit: Vec2, chance: &mut Chance) -> Vec<Vec<Vec2>> {
    const RINGS: [f32; 8] = [0.0, 0.055, 0.13, 0.23, 0.36, 0.54, 0.78, 1.25];
    let spokes = 17;
    let mut angles: Vec<f32> = (0..spokes)
        .map(|k| (k as f32 + chance.from(-0.36, 0.36)) / spokes as f32 * TAU)
        .collect();
    angles.sort_by(f32::total_cmp);
    // Each ring isn't round: it breaks where it wants along each spoke.
    let rings: Vec<Vec<Vec2>> = RINGS
        .iter()
        .map(|far| {
            let each = angles.iter();
            each.map(|angle| {
                let off = angle + chance.from(-0.05, 0.05);
                hit + Vec2::from_angle(off) * far * chance.from(0.80, 1.22)
            })
            .collect()
        })
        .collect();
    let mut found = Vec::new();
    for two in rings.windows(2) {
        for k in 0..spokes {
            let next = (k + 1) % spokes;
            let whole = [two[0][k], two[1][k], two[1][next], two[0][next]];
            // Some go on in one piece, and some are split along again, into knives.
            let parts = if chance.next() < 0.55 {
                let (a, b) = (chance.from(0.3, 0.7), chance.from(0.3, 0.7));
                let (low, high) = (whole[0].lerp(whole[3], a), whole[1].lerp(whole[2], b));
                vec![
                    vec![whole[0], whole[1], high, low],
                    vec![low, high, whole[2], whole[3]],
                ]
            } else {
                vec![whole.to_vec()]
            };
            for part in parts {
                let mut part = cut(part, half);
                part.dedup_by(|a, b| a.distance(*b) < 1e-4);
                if part.len() >= 3 && area(&part) > 2e-5 {
                    found.push(part);
                }
            }
        }
    }
    found
}

pub fn area(piece: &[Vec2]) -> f32 {
    let all = piece.iter().enumerate();
    let twice: f32 = all
        .map(|(n, a)| a.perp_dot(piece[(n + 1) % piece.len()]))
        .sum();
    twice.abs() / 2.0
}

/// All it adds: corners, the order they go in, shapes and flights. `slots`, how many of
/// these there are already; `first`, how many corners and places in the order.
pub struct Made {
    pub corners: Vec<u8>,
    pub order: Vec<u32>,
    pub shapes: Vec<Shape>,
    pub flights: Vec<Flight>,
}

pub fn made(first: (u32, u32), slots: usize) -> Made {
    let mut pile = Pile {
        corners: Vec::new(),
        order: Vec::new(),
        first,
    };
    let (mut shapes, mut flights) = (Vec::new(), Vec::new());
    let mut chance = Chance(74_589);
    let mut heap = Heap {
        pile: &mut pile,
        shapes: &mut shapes,
        flights: &mut flights,
        slots,
        chance: &mut chance,
    };
    for each in [
        debris::splinters,
        debris::dust,
        debris::sparks,
        debris::papers,
        debris::water,
    ] {
        each(&mut heap);
    }
    window(&mut pile, &mut shapes, &mut flights, slots);
    Made {
        corners: pile.corners,
        order: pile.order,
        shapes,
        flights,
    }
}

/// A leaf of the glass wall that somebody left open: four bars and its pane, on hinges.
/// The wall is as it was behind it: this only says how it would be.
fn window(pile: &mut Pile, shapes: &mut Vec<Shape>, flights: &mut Vec<Flight>, slots: usize) {
    const WIDE: f32 = 1.10;
    const TALL: f32 = 1.50;
    // By the wall on the left, seen past the S from where it begins.
    let hinge = Vec3::new(4.78, 12.2, 1.95);
    let how = How::Hinged {
        axis: Vec3::Z,
        open: 0.62,
    };
    let slot = slots + flights.len();
    flights.push(Flight { pivot: hinge, how });
    let iron = Look {
        diffuse: [44, 48, 50],
        shine: [66, 66, 66, 130],
        still: Vec3::new(0.012, 0.016, 0.024),
    };
    let pane = Look {
        diffuse: [255; 3],
        shine: [56, 56, 56, 6],
        still: Vec3::splat(0.0004),
    };
    let from = pile.here();
    let four = [(0.0, -1.0), (-WIDE, -1.0), (-WIDE, 1.0), (0.0, 1.0)];
    let [a, b, c, d] = four.map(|(y, z)| hinge + Vec3::new(0.0, y, z * TALL / 2.0));
    for (three, way) in [
        ([a, b, c], -1.0),
        ([a, c, d], -1.0),
        ([a, c, b], 1.0),
        ([a, d, c], 1.0),
    ] {
        pile.triangle(three, [Vec3::X * way; 3], pane);
    }
    shapes.push(pile.shape(from, (2, 0, 0), Some((slot, 12))));
    let from = pile.here();
    for (y, z, wide, tall) in [
        (0.0, 0.0, 0.05, TALL),
        (-WIDE, 0.0, 0.05, TALL),
        (-WIDE / 2.0, -TALL / 2.0, WIDE, 0.05),
        (-WIDE / 2.0, TALL / 2.0, WIDE, 0.05),
    ] {
        let middle = hinge + Vec3::new(0.0, y, z);
        let size = Vec3::new(0.04, wide, tall) / 2.0;
        for axis in 0..3 {
            for way in [-1.0, 1.0] {
                let mut normal = Vec3::ZERO;
                normal[axis] = way;
                let (one, other) = ((axis + 1) % 3, (axis + 2) % 3);
                let corner = |a: f32, b: f32| {
                    let mut at = normal * size;
                    (at[one], at[other]) = (a * size[one], b * size[other]);
                    middle + at
                };
                let four = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)];
                let [a, b, c, d] = four.map(|(a, b)| corner(a, b));
                pile.triangle([a, b, c], [normal; 3], iron);
                pile.triangle([a, c, d], [normal; 3], iron);
            }
        }
    }
    let each = pile.here() - from;
    shapes.push(pile.shape(from, (1, 0, 0), Some((slot, each))));
}

/// Marks what is the last case's own among the shapes there are: the S, that gets hot,
/// and its panes, that go in a shape of their own for them to be taken away. They come
/// with all the other panes of the courtyard, so their triangles are put last.
pub fn mark(shapes: &mut Vec<Shape>, points: &[u8], order: &mut [u8]) {
    let place = |which: &[u8; 4]| {
        let start = u32::from_le_bytes(*which) as usize * CORNER as usize;
        let point = points.get(start..start + 12)?.as_chunks::<4>().0;
        let along = |k: usize| point.get(k).copied().map(f32::from_le_bytes);
        Some(Vec3::new(along(0)?, along(1)?, along(2)?))
    };
    let turn = Vec2::from_angle(-TURN);
    let of_the_case = |at: Vec3| {
        let own = turn.rotate(at.truncate() - CASE).abs();
        own.max_element() < HALF + 0.03 && (LOW - 0.03..HIGH + 0.03).contains(&at.z)
    };
    let mut panes = Vec::new();
    for shape in shapes.iter_mut().filter(|shape| shape.of_the_museum()) {
        let span = shape.first as usize * 4..(shape.first + shape.count) as usize * 4;
        let Some(all) = order.get_mut(span) else {
            continue;
        };
        let within = |which: &[u8; 4]| place(which).is_some_and(of_the_case);
        if shape.told.flags & GLOWS != 0 {
            if all.as_chunks::<4>().0.iter().all(within) {
                shape.switch = HOT;
            }
            continue;
        }
        // The valve's own glass is blown; the panes are flat.
        if !shape.glass() || !shape.flat() {
            continue;
        }
        let (mut out, mut own) = (Vec::new(), Vec::new());
        for triangle in all.as_chunks::<12>().0 {
            let inside = triangle.as_chunks::<4>().0.iter().all(within);
            (if inside { &mut own } else { &mut out }).extend_from_slice(triangle);
        }
        if own.is_empty() {
            continue;
        }
        let left = (out.len() / 4) as u32;
        out.extend_from_slice(&own);
        all.copy_from_slice(&out);
        panes.push(Shape {
            first: shape.first + left,
            count: shape.count - left,
            told: shape.told,
            bounds: Bounds::EMPTY,
            switch: WHOLE,
            moves: None,
        });
        shape.count = left;
    }
    shapes.append(&mut panes);
    // A shape with nothing left has no box, and nobody misses it.
    shapes.retain(|shape| shape.count > 0);
}

#[cfg(test)]
mod tests {
    use super::*;

    fn each() -> impl Iterator<Item = f32> {
        (0..=(LONG * 240.0) as usize).map(|k| k as f32 / 240.0)
    }

    /// Time never jumps: from one picture to the next it goes as far as a picture does,
    /// or less, or twice as far on its way back.
    #[test]
    fn time_stops_and_goes_back_without_a_jump() {
        let all: Vec<f32> = each().map(since).collect();
        assert!(all
            .windows(2)
            .all(|two| (two[1] - two[0]).abs() < 2.6 / 240.0));
        assert!((since(0.0) - since(LONG)).abs() < 1e-4);
        let most = all.iter().copied().fold(f32::MIN, f32::max);
        assert!((0.30..0.40).contains(&most), "{most}");
        // It breaks once, and it is whole once.
        let breaks = all
            .windows(2)
            .filter(|two| is_there(two[0]) != is_there(two[1]));
        assert_eq!(breaks.count(), 2);
        // Hardly moving, for five seconds.
        let slow = each().filter(|now| since(*now) > 0.16).count();
        assert!(slow as f32 / 240.0 > 5.0);
    }

    fn is_there(gone: f32) -> bool {
        is_broken(BREAKS + gone)
    }

    /// Whole, each piece is where the glass was, and together they are as big.
    #[test]
    fn the_pieces_are_the_panes() {
        let mut chance = Chance(7);
        let half = Vec2::new(0.6, 0.6);
        let pieces = broken(half, Vec2::new(0.1, -0.05), &mut chance);
        let all: f32 = pieces.iter().map(|piece| area(piece)).sum();
        assert!((all / (4.0 * half.x * half.y) - 1.0).abs() < 0.06, "{all}");
        assert!(pieces.len() > 80 && pieces.iter().all(|piece| piece.len() <= debris::MOST));
        let made = made((0, 0), 0);
        for flight in &made.flights {
            if let How::Thrown { .. } = flight.how {
                let still = flight.at(BREAKS).transform_point3(flight.pivot + Vec3::X);
                assert!(still.distance(flight.pivot + Vec3::X) < 1e-4);
            }
        }
    }

    /// Nothing gets to the floor while time crawls, and nothing big comes at whoever
    /// looks.
    #[test]
    fn no_splinter_lands_nor_hits_the_eye() {
        let made = made((0, 0), 0);
        let last = BREAKS + since(BROKEN + TURNS);
        for flight in &made.flights {
            let How::Thrown { spin, .. } = flight.how else {
                continue;
            };
            if spin == 0.0 {
                continue;
            }
            let at = flight.at(last).transform_point3(flight.pivot);
            assert!(at.z > 0.15, "{at}");
            for k in 0..=60 {
                let now = BROKEN + (LONG - BROKEN) * k as f32 / 60.0;
                let at = flight.when(since(now));
                assert!(stands(now).distance(at) > 0.22, "{at} at {now}");
            }
        }
    }

    /// What isn't seen is gone, and what is born again does it in the same place.
    #[test]
    fn sparks_die_and_splashes_begin_again() {
        let spark = Flight {
            pivot: Vec3::new(1.0, 2.0, 0.05),
            how: How::Spark {
                born: -2.0,
                way: Vec3::new(0.5, 0.0, 2.0),
                floor: 0.004,
                life: 0.85,
            },
        };
        let size = |gone: f32| spark.at(BREAKS + gone).x_axis.length();
        assert_eq!((size(-2.1), size(-1.0)), (0.0, 0.0));
        // Whole as it is born, and smaller as it cools.
        assert!(size(-1.999) > 0.99);
        assert!(size(-1.9) > size(-1.6) && size(-1.6) > size(-1.2) && size(-1.2) > 0.0);
        let high = |k: usize| {
            let placed = spark.at(BREAKS - 2.0 + k as f32 / 100.0);
            placed.transform_point3(spark.pivot).z
        };
        assert!((0..85).map(high).fold(f32::MAX, f32::min) >= 0.004 - 1e-3);
        let splash = Flight {
            pivot: Vec3::ZERO,
            how: How::Splash {
                born: 0.1,
                way: Vec3::new(0.2, 0.0, 1.0),
                every: 0.5,
            },
        };
        assert!(splash
            .at(BREAKS + 0.2)
            .abs_diff_eq(splash.at(BREAKS - 0.8), 1e-3));
    }

    #[test]
    fn the_air_only_grows() {
        let all: Vec<_> = (-700..40).map(|k| wind(k as f32 / 100.0)).collect();
        assert!(all
            .windows(2)
            .all(|two| two[1].1 > two[0].1 && two[1].0 >= two[0].0));
        // And what has gone by is the sum of what there is.
        let sum: f32 = all.iter().map(|(now, _)| now / 100.0).sum();
        assert!((sum - (all[all.len() - 1].1 - all[0].1)).abs() < 0.02);
    }

    /// Lanterns and S come back to what they were, never go out at once, and what the
    /// corners of a light are kept in is right.
    #[test]
    fn no_light_jumps() {
        for what in [lanterns, heat] {
            let all: Vec<f32> = each().map(|now| what(BREAKS + since(now))).collect();
            assert!((all[0] - 1.0).abs() < 0.02 && (all[all.len() - 1] - 1.0).abs() < 0.02);
            assert!(all.windows(2).all(|two| (two[1] - two[0]).abs() < 0.05));
        }
        assert_eq!(
            [0.0, 1.0, 0.5, 65504.0].map(half),
            [0, 0x3c00, 0x3800, 0x7bff]
        );
    }
}
