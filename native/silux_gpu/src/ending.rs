//! The end, as a prototype that isn't in the round: `--ending` opens it by itself. The S
//! holds its breath, climbs and goes white; there is lightning inside its glass, its case
//! cracks and bursts, and time almost stops. Then it goes back until nothing has happened,
//! and the day breaks.
//!
//! All there is in the engine is where it is because of the moment of the round. So here
//! it is the moment that slows down, stops and goes back, and the splinters, the drops,
//! the sparks and the paper do it with it: each flies by a sum of its own, worked out
//! again for every picture, the same every time. Only the day goes on.

use std::f32::consts::{FRAC_PI_4, PI, TAU};

use bytemuck::Zeroable;
use glam::{Mat4, Quat, Vec2, Vec3, Vec4};

use crate::bounds::Bounds;
use crate::debris::{self, Heap};
use crate::gait::Stands;
use crate::lamps::Told as Lamp;
use crate::museum::Museum;
use crate::scene::{Moving, Shape, Shot, Told, CORNER};
use crate::shatter;

/// How long it takes, and which moment of the round it breaks at: everything is on by
/// then.
pub const LONG: f32 = 28.5;
pub const BREAKS: f32 = 104.0;
/// Seconds of the prototype: when it breaks, when time turns back, when it is whole again
/// and when the day begins to break, once the S is as always.
pub const BROKEN: f32 = 8.5;
pub const TURNS: f32 = 15.1;
pub const MENDED: f32 = 17.9;
const DAWN: f32 = 21.6;
/// How time goes: at some seconds of the prototype, how long it is since it broke and at
/// which pace that goes, for one that is as always. It slows down as the glass cracks,
/// for that to be seen; the pieces leave slowly, and hardly move; and then, all back.
const PACE: [(f32, f32, f32); 10] = [
    (0.0, -7.0, 0.0),
    (1.0, -6.5, 1.0),
    (7.0, -0.5, 1.0),
    (BROKEN, 0.0, 0.24),
    (10.5, 0.29, 0.03),
    (14.6, 0.413, 0.03),
    (TURNS, 0.4205, 0.0),
    (MENDED, 0.0, -0.30),
    (19.4, -0.5, -0.45),
    (23.2, -7.0, 0.0),
];
pub const G: f32 = 9.81;

/// The last case (`plan.py`): its middle on the floor, half as wide as it is, from where
/// to where its glass goes, and how it is turned.
pub const CASE: Vec2 = Vec2::new(12.6, 8.0);
pub const HALF: f32 = 0.70;
pub const LOW: f32 = 1.535;
pub const HIGH: f32 = 3.335;
pub const TURN: f32 = FRAC_PI_4;
/// The middle of the S.
pub const HEART: Vec3 = Vec3::new(12.6, 8.0, 2.423);
/// The fountain it stands on: how far its parapet gets from the middle, and how high its
/// water is.
pub const RIM: f32 = 3.62;
pub const WATER: f32 = 0.24;
/// The cable the sparks run along: from the rail of the balcony to its terminal, under the
/// case, and how much it hangs in the middle. `cables.py` checks that it is the one there is.
const CABLE: [Vec3; 2] = [
    Vec3::new(19.40, 9.570, 5.42),
    Vec3::new(13.477, 8.202, 1.385),
];
const HANGS: f32 = 1.05;
/// For how long they run along it.
pub const RUN: f32 = 3.2;
/// Which way one stands from the S while one waits for it to break, on the plan, and when
/// in the round one is there and still: the S looks at whoever stands there.
const WAITS: f32 = -70.0 / 180.0 * PI;
/// And how far round it one goes while time crawls: to where neither a post of the case nor any
/// of the cables is before the S, for the last picture to be of it. Any further, one ends up
/// among them (`cables.py`).
const GOES_ROUND: f32 = 42.0 / 180.0 * PI;
/// How far from the S its walls are, more or less.
const COURTYARD: f32 = 9.0;
pub const STILL: f32 = BREAKS - 6.0;

/// Marks of a shape's `switch` that aren't one of the museum's lights: only there while
/// the case is whole, only once it is broken, what gets hot, and the cracks.
pub const WHOLE: u32 = 16;
pub const PIECES: u32 = 17;
pub const HOT: u32 = 18;
pub const CRACKS: u32 = 19;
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
    let next = PACE.iter().position(|(when, ..)| now < *when);
    let next = next.unwrap_or(PACE.len());
    let (Some(one), Some(other)) = (
        next.checked_sub(1).and_then(|n| PACE.get(n)),
        PACE.get(next),
    ) else {
        // It is over, or it hasn't begun.
        return PACE[0].1;
    };
    // From one to the other, with the pace of each at its end.
    let long = other.0 - one.0;
    let share = (now - one.0) / long;
    let (two, three) = (share * share, share * share * share);
    one.1 * (2.0 * three - 3.0 * two + 1.0)
        + one.2 * long * (three - 2.0 * two + share)
        + other.1 * (3.0 * two - 2.0 * three)
        + other.2 * long * (three - two)
}

/// The same after a round, whose time doesn't stop for it: until the glass cracks, it goes on
/// as it was.
fn since_then(now: f32) -> f32 {
    let ((_, from, _), (when, to, _)) = (PACE[0], PACE[2]);
    let share = now / when;
    if share >= 1.0 {
        return since(now);
    }
    let (two, three) = (share * share, share * share * share);
    // At its own pace at both ends, and hardly any slower between them.
    let bend = (three - 2.0 * two + share) + (three - two);
    from * (2.0 * three - 3.0 * two + 1.0) + to * (3.0 * two - 2.0 * three) + bend * when
}

/// Whether the glass is in pieces at that moment of the round.
pub fn is_broken(moment: f32) -> bool {
    moment > BREAKS
}

/// How the cracks go: one, and then nothing for a while; after it by jerks, each sooner than
/// the last; and all there are, right before it breaks. When each jerk is, in seconds of the
/// round, and how far the cracks are once it is over.
const JERKS: [(f32, f32); 7] = [
    (-1.75, 0.13),
    (-1.08, 0.27),
    (-0.80, 0.35),
    (-0.58, 0.52),
    (-0.38, 0.62),
    (-0.25, 0.85),
    (-0.075, 1.0),
];
/// And how long one takes: glass doesn't tear, it snaps.
const JERK: f32 = 0.055;

/// How far the cracks have gone over the glass, from nought to one.
pub fn cracked(moment: f32) -> f32 {
    let gone = moment - BREAKS;
    let mut from = 0.0;
    JERKS.iter().fold(0.0, |far, (when, to)| {
        let share = ((gone - when) / JERK.min(-when)).clamp(0.0, 1.0);
        // At its fastest as it starts, and then it dies out.
        let far = far + (to - from) * (1.0 - (1.0 - share).powi(3));
        from = *to;
        far
    })
}

/// How much is left of all the light there was before the S lights the room: against it, the
/// eye hardly sees the rest, and what the S doesn't reach is dark.
pub fn rest(moment: f32) -> f32 {
    let gone = moment - BREAKS;
    1.0 - 0.80 * eased((gone + 4.2) / 3.6) * (1.0 - 0.30 * spent(gone))
}

/// How much of the day has come, `now` seconds into the prototype.
pub fn dawn(now: f32) -> f32 {
    eased((now - DAWN) / 4.2)
}

/// How much of the picture there is: it begins and ends in the dark, for the day not to
/// turn into night at once.
fn shutter(now: f32) -> f32 {
    eased(now / 0.7) * eased((LONG - now) / 0.7)
}

/// How long ago the case broke, for the water and the cloth to say it: nought before, and in
/// the round, where there is no `rest`.
pub fn broke(moment: f32, rest: f32) -> f32 {
    if rest > 0.0 {
        (moment - BREAKS).max(0.0)
    } else {
        0.0
    }
}

/// How much the lanterns give: they falter, and are left low; and when the blow gets to
/// them, almost out.
pub fn lanterns(moment: f32) -> f32 {
    let gone = moment - BREAKS;
    let falls = eased((gone + 6.2) / 4.2);
    let falters = 0.13 * (gone * 5.1).sin() * eased((gone + 6.5) / 2.0) * eased(-gone / 1.5);
    let blown = 0.17 * eased((gone - 0.05) / 0.12);
    (1.0 + 0.20 * eased((gone + 6.8) / 1.0) - 0.98 * falls + falters - blown).max(0.04)
}

/// How bright the S is, for one that is as always: first it is left almost out, as if it
/// took a breath; then it climbs, more and more; and once all is in the air it goes down.
pub fn heat(moment: f32) -> f32 {
    let gone = moment - BREAKS;
    let climbs = 1.0 - 0.62 * eased((gone + 6.7) / 1.3)
        + 0.9 * eased((gone + 5.0) / 2.0)
        + 1.8 * eased((gone + 3.2) / 1.5)
        + 6.4 * eased((gone + 1.8) / 1.7);
    climbs * (1.0 + 0.12 * eased(gone / 0.05)) * (1.0 - 0.78 * spent(gone))
}

/// How much of what it had it has given, since it broke: with all in the air it is nearly
/// as always again, and the room, dark.
fn spent(gone: f32) -> f32 {
    eased((gone - 0.05) / 0.24)
}

/// How white it is, from its orange.
pub fn white(moment: f32) -> f32 {
    let gone = moment - BREAKS;
    eased((gone + 2.7) / 2.3) * (1.0 - 0.80 * spent(gone))
}

/// What the S gives to all there is round it over what it always does, in watts per
/// steradian: hardly anything until it goes white, and then it lights the whole room.
pub fn floods(moment: f32) -> Vec3 {
    let gone = moment - BREAKS;
    // Enough to see all of the room, and not so much that nothing in it is dark.
    let much = 6.0 * eased((gone + 4.4) / 2.4) + 40.0 * eased((gone + 1.8) / 1.75);
    let much = much * (1.0 + 0.20 * eased(gone / 0.05)) * (1.0 - 0.66 * spent(gone));
    // As white as a lamp gets, and not as snow: any less yellow, and the walls would be grey.
    Vec3::new(1.0, 0.42, 0.12).lerp(Vec3::new(1.0, 0.79, 0.54), white(moment)) * much
}

/// What the wire of the S shows when nothing happens to it, as `logo.py` has it.
pub const ALWAYS: Vec3 = Vec3::new(7.0, 2.52, 0.56);

/// What the programs of the card are told of it: where the S is and how far the cracks have
/// gone, how it shows, and what it gives.
pub fn heart(moment: f32) -> [Vec4; 3] {
    let shows = ALWAYS.lerp(Vec3::new(7.0, 6.2, 5.3), white(moment));
    [
        HEART.extend(cracked(moment)),
        (shows * heat(moment)).extend(white(moment)),
        floods(moment).extend(rest(moment)),
    ]
}

/// The first light of the day: what comes in by the skylight, that is pink before it is
/// white, and how much of the day there is.
pub fn sky(dawn: f32) -> Vec4 {
    let light = Vec3::new(0.30, 0.17, 0.22).lerp(Vec3::new(0.62, 0.50, 0.52), dawn);
    (light * eased(dawn * 1.4)).extend(dawn)
}

/// Where the sparks are along the cable, from nought to one, while they run.
fn along(gone: f32) -> Option<Vec3> {
    let share = (gone + RUN) / RUN;
    (0.0..1.0).contains(&share).then(|| on_the_cable(share))
}

pub fn on_the_cable(share: f32) -> Vec3 {
    let share = share.clamp(0.0, 1.0);
    CABLE[0].lerp(CABLE[1], share) - Vec3::Z * (HANGS * 4.0 * share * (1.0 - share))
}

/// The lamps it takes over, that light other rooms: what the sparks light on their way; the
/// S, that is three of them, for it to get everywhere round it; and, once it is as always,
/// the sun in the place of one of them.
pub fn lamps(moment: f32, dawn: f32, lamps: &mut [Lamp]) {
    let gone = moment - BREAKS;
    let down = |at: Vec3| at - Vec3::Z + Vec3::X * 0.01;
    if let Some(lamp) = lamps.get_mut(2) {
        // It comes and goes little and slowly: what flickers are the sparks, that are small.
        let strong = eased((gone + RUN) / 0.4) * eased(-gone / 0.25);
        let strong = strong * (1.0 + 0.18 * (gone * 9.0).sin());
        let at = along(gone).unwrap_or(CABLE[0]) + Vec3::Z * 0.30;
        let light = Vec3::new(1.0, 0.62, 0.28) * 2.4 * strong;
        *lamp = Lamp::made((at, down(at)), light, (150.0, 0.8, 5.0));
    }
    for (k, n) in [0, 1, 3].into_iter().enumerate() {
        // Each gives what the next one stops giving: half and half, right between them.
        let way = Vec2::from_angle(k as f32 * TAU / 3.0 - FRAC_PI_4).extend(0.0);
        if let Some(lamp) = lamps.get_mut(n) {
            *lamp = Lamp::made((HEART, HEART + way), floods(moment), (160.0, 0.8, 22.0));
        }
    }
    if let (Some(lamp), true) = (lamps.get_mut(1), dawn > 0.0) {
        // Low, from behind whoever looks, and so far that all of it comes the same way.
        let at = HEART + SUN * FAR;
        let light = Vec3::new(1.0, 0.52, 0.24) * 3.4 * eased(dawn * 1.2 - 0.2) * FAR * FAR;
        *lamp = Lamp::made((at, HEART), light, (34.0, 0.02, 400.0));
    }
}

/// Towards the sun when it comes up, and how far the lamp that stands for it is.
pub const SUN: Vec3 = Vec3::new(0.815, -0.295, 0.50);
const FAR: f32 = 32.0;

/// Whether that is part of the S or of the valve it is in: right round what lights all the
/// rest, its shade would be as big as the room.
pub fn is_of_the_s(bounds: &Bounds) -> bool {
    // Not the board under it nor its legs: it is their shade that is seen on the stone.
    let far = (bounds.low - HEART).abs().max((bounds.high - HEART).abs());
    far.truncate().max_element() < 0.68 && far.z < 0.60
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
    /// The track of what it goes with, if it does with something.
    pub rides: Option<usize>,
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
    /// Once, so long after it broke, and until it is back at that height: what a piece of
    /// glass splashes.
    Flung { born: f32, way: Vec3, floor: f32 },
    /// Lightning: it grows out of its foot at once, stays for a while and goes back.
    Arc { born: f32, life: f32 },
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
    /// A moth round its pivot: see `moth.rs`.
    Moth(crate::moth::Part),
    /// A bit of the tape that gets out, the so many-th: see `spill.rs`.
    Tape(usize),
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
                let flown = |gone: f32| self.pivot + fallen(way * (1.0 - 0.3 * gone), gone);
                let (mut at, mut turned) = (flown(gone), spin * gone);
                if at.z < WATER && self.pivot.z > WATER {
                    // What falls on the fountain goes on through the water, much slower.
                    let (mut dry, mut wet) = (0.0, gone);
                    for _ in 0..16 {
                        let half = (dry + wet) / 2.0;
                        if flown(half).z > WATER {
                            dry = half;
                        } else {
                            wet = half;
                        }
                    }
                    if flown(wet).truncate().distance(CASE) < RIM {
                        let sinks = (at - flown(wet)) * 0.06;
                        (at, turned) = (flown(wet) + sinks, spin * (wet + (gone - wet) * 0.25));
                    }
                }
                gone_there(at, Quat::from_axis_angle(axis, turned), 1.0)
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
            How::Flung { born, way, floor } => {
                let gone = gone - born;
                let at = self.pivot + fallen(way, gone.max(0.0));
                let size = f32::from(u8::from(gone > 0.0 && at.z >= floor));
                // It grows as it leaves the water, and doesn't come out of nowhere.
                gone_there(at, Quat::IDENTITY, size * eased(gone / 0.02))
            }
            How::Arc { born, life } => {
                let gone = gone - born;
                let grown = eased(gone / 0.05) * eased((life - gone) / 0.05);
                gone_there(self.pivot, Quat::IDENTITY, grown)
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
            How::Moth(part) => {
                Mat4::from_translation(self.pivot)
                    * crate::moth::at(part, moment)
                    * Mat4::from_translation(-self.pivot)
            }
            How::Tape(n) => crate::spill::at(n, moment),
        }
    }

    pub fn new(pivot: Vec3, how: How) -> Self {
        Self {
            pivot,
            how,
            rides: None,
        }
    }

    pub fn riding(mut self, rides: Option<usize>) -> Self {
        self.rides = rides;
        self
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
            if let How::Tape(_) = self.how {
                return crate::spill::reaches()[k % 2];
            }
            // Where it isn't seen it is as small as nothing.
            let there = self.at(moment).transform_point3(self.pivot);
            // What takes it with it takes it no further than this, to each side.
            let aside = if self.rides.is_some() { 0.8 } else { 0.0 };
            there + Vec3::new(1.0, 0.4, 0.2) * aside * [-1.0, 0.0, 1.0][k % 3]
        })
    }
}

/// How far round the pieces one has gone, from nought to one: while they are in the air and
/// on their way back.
fn goes_round(now: f32) -> f32 {
    eased((now - BROKEN - 0.4) / (MENDED - BROKEN - 0.8))
}

/// Which way one stands from the S, as an angle on the plan.
fn stands_at(now: f32) -> f32 {
    WAITS + GOES_ROUND * goes_round(now)
}

/// How much one is in among the pieces, over the water: only while time crawls, and out of
/// there before they come home.
fn within(now: f32) -> f32 {
    eased((now - BROKEN - 0.7) / 2.4) * (1.0 - eased((now - TURNS + 1.0) / 2.6))
}

/// Where the eyes are: out of the fountain, nearer and nearer; with time still, in among the
/// pieces and round the S; and at last a step back, to see all of it by daylight.
pub fn stands(now: f32) -> Vec3 {
    let turns = goes_round(now);
    let comes = eased(now / (BROKEN + 0.4));
    let leaves = eased((now - MENDED - 0.6) / 6.5);
    let far = 4.85 - 0.45 * comes - 0.28 * turns + 0.75 * leaves - 1.45 * within(now);
    let breath = 0.004 * (now * 1.65).sin();
    let high = 1.62 - 0.10 * turns * (1.0 - leaves) + 0.52 * within(now) + breath;
    (CASE + Vec2::from_angle(stands_at(now)) * far).extend(high)
}

/// How far the S has to turn for it to look at whoever stands there, from how it is while
/// one waits for it to break: in the round it looks at the guard (`grey_museum.py`), but
/// here time crawls and one goes round it all the same.
pub fn s_turns(eye: Vec3) -> f32 {
    (eye.truncate() - CASE).to_angle() - WAITS
}

/// The same for whoever walks free, so many seconds after it had turned so far: it has its
/// weight, and goes after them. With nobody in the courtyard it looks at the door: `rests`,
/// how far that is, which each museum tells by how its S is when the round begins.
pub fn s_follows(eye: Vec3, rests: f32, turned: Option<f32>, seconds: f32) -> f32 {
    let near = eye.truncate().distance(CASE) < COURTYARD;
    let to = if near { s_turns(eye) } else { rests };
    let Some(turned) = turned else {
        return to;
    };
    // The short way round.
    let left = (to - turned + PI).rem_euclid(TAU) - PI;
    turned + left * (1.0 - (-seconds.max(0.0) * 1.4).exp())
}

/// The lens it is seen through.
pub const LENS: f32 = 31.0;

/// What one sees from there. `goes_on`, after the round and out of it: it doesn't come out of
/// the dark, and the museum's time has no stop to begin from.
pub fn view(museum: &Museum, now: f32, like: &Shot, goes_on: bool) -> Shot {
    let now = now.rem_euclid(LONG);
    let gone = if goes_on { since_then(now) } else { since(now) };
    let mut shot = museum.round_at(STILL, like).0;
    shot.ends = true;
    shot.time = BREAKS + gone;
    shot.dawn = dawn(now);
    let turns = goes_round(now);
    let round = Vec2::from_angle(stands_at(now));
    shot.at = stands(now);
    // A little aside from the S, for it not to be always right in the middle.
    let aside = round.perp() * 0.12 * (turns * PI).sin();
    shot.target = HEART + aside.extend(-0.10);
    (shot.focus, shot.lens, shot.roll) = (shot.target, LENS, 0.0);
    // At its foot, and not at its glass, that would only show the torch.
    shot.torch_to = HEART - Vec3::Z * 0.75;
    shot.held(Stands::at_rest(shot.at, shot.target - shot.at));
    let flooded = eased((heat(shot.time) - 1.5) / 6.0);
    shot.watts = 150.0 * (1.0 - 0.7 * flooded) * (1.0 - shot.dawn);
    // The eye gets used to what the S gives, and to the day.
    shot.exposure -= 0.70 * flooded + 0.75 * shot.dawn;
    let shutter = if goes_on {
        shutter(now.max(LONG / 2.0))
    } else {
        shutter(now)
    };
    shot.exposure += shutter.max(1e-3).log2();
    shot
}

/// Half as many bits, for what the light of a corner is kept in.
pub fn half(value: f32) -> u16 {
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
        // None of it is the moon's: see `clouded` in `common.glsl`.
        let still = look.still.extend(0.0).to_array().map(half);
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

    /// A cloth of so many rows with so many corners each, that its triangles share: with a
    /// colour to each, there are no squares. If each row goes its own way, it bends.
    pub fn cloth(
        &mut self,
        (rows, wide): (usize, usize),
        corner: impl Fn(usize, usize) -> (Vec3, Vec3, Look),
    ) {
        let first = self.many();
        for row in 0..rows {
            for k in 0..wide {
                let (at, normal, look) = corner(row, k);
                self.corner(at, normal, [0.0; 2], look);
            }
        }
        for row in 0..rows.saturating_sub(1) {
            for k in 0..wide.saturating_sub(1) {
                let one = first + (row * wide + k) as u32;
                let under = one + wide as u32;
                self.order
                    .extend([one, one + 1, under + 1, one, under + 1, under]);
            }
        }
    }

    /// The same as `shape`, of cloths: `each`, how many corners go together, and `many`,
    /// how many times.
    pub fn cloths(&self, from: u32, slot: usize, each: usize, many: usize) -> Shape {
        let mut shape = self.shape(from, (1, 0, 0), Some((slot, each as u32)));
        shape.moves = Some(Moving::Flock(slot, many));
        shape
    }

    pub fn here(&self) -> u32 {
        self.first.1 + self.order.len() as u32
    }
}

/// All it adds to the scene: its shapes and their flights. `slots`, how many of these there
/// are already.
pub fn made(pile: &mut Pile, slots: usize) -> (Vec<Shape>, Vec<Flight>) {
    let (mut shapes, mut flights) = (Vec::new(), Vec::new());
    let mut chance = Chance(74_589);
    let mut heap = Heap {
        pile,
        shapes: &mut shapes,
        flights: &mut flights,
        slots,
        chance: &mut chance,
        falls: Vec::new(),
    };
    for each in [
        shatter::splinters,
        debris::dust,
        debris::lightning,
        debris::sparks,
        debris::papers,
        debris::thrown,
    ] {
        each(&mut heap);
    }
    window(pile, &mut shapes, &mut flights, slots);
    (shapes, flights)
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
    flights.push(Flight::new(hinge, how));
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
        // The valve's own glass is blown, and breaks too; the panes are flat.
        if shape.glass() && !shape.flat() && all.as_chunks::<4>().0.iter().all(within) {
            shape.switch = WHOLE;
        }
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

    fn flights() -> Vec<Flight> {
        made(&mut Pile::on((0, 0)), 0).1
    }

    /// After a round its time doesn't stop, and by when the glass cracks it is the same.
    #[test]
    fn it_goes_on_from_the_round() {
        assert_eq!(since_then(0.0), since(0.0));
        assert!((since_then(6.999) - since(7.0)).abs() < 1e-2);
        for now in each().take_while(|now| *now < 7.0) {
            let pace = (since_then(now + 0.01) - since_then(now)) / 0.01;
            assert!((0.80..1.05).contains(&pace), "{now}: {pace}");
        }
    }

    /// Time never jumps: from one picture to the next it goes as far as a picture does,
    /// or less, or a little more than twice as far on its way back.
    #[test]
    fn time_stops_and_goes_back_without_a_jump() {
        let all: Vec<f32> = each().map(since).collect();
        assert!(all
            .windows(2)
            .all(|two| (two[1] - two[0]).abs() < 2.7 / 240.0));
        assert!((since(0.0) - since(LONG)).abs() < 1e-4);
        let most = all.iter().copied().fold(f32::MIN, f32::max);
        assert!((0.40..0.43).contains(&most), "{most}");
        // It breaks once, and it is whole once.
        let breaks = all
            .windows(2)
            .filter(|two| is_there(two[0]) != is_there(two[1]));
        assert_eq!(breaks.count(), 2);
        // Hardly moving, for five seconds.
        let slow = each().filter(|now| since(*now) > 0.25).count();
        assert!(slow as f32 / 240.0 > 5.0);
    }

    fn is_there(gone: f32) -> bool {
        is_broken(BREAKS + gone)
    }

    /// One sees it break: the cracks take a second to get everywhere, and all of them are
    /// there before anything parts; and the pieces, more than one to leave.
    #[test]
    fn it_cracks_and_then_it_breaks() {
        let long = |what: &dyn Fn(f32) -> bool| {
            let there = each()
                .take_while(|now| *now < TURNS)
                .filter(|now| what(*now));
            there.count() as f32 / 240.0
        };
        let cracks = |now: f32| cracked(BREAKS + since(now));
        assert!(long(&|now| cracks(now) > 0.02 && cracks(now) < 0.98) > 1.0);
        assert!(cracks(0.0) == 0.0 && cracks(BROKEN) == 1.0);
        assert!(long(&|now| (0.0..0.25).contains(&since(now)) && now > BROKEN) > 1.2);
    }

    /// The S holds its breath, then goes white and lights the room, and it is brightest as
    /// it breaks; time back where it was, it gives nothing more than always.
    #[test]
    fn the_s_reacts() {
        let hot = |gone: f32| heat(BREAKS + gone);
        assert!(
            hot(-7.0) > 0.99 && hot(-5.2) < 0.5 && hot(-1.8) > 1.2 && hot(0.0) > 5.0 * hot(-3.2)
        );
        assert!(hot(0.05) > hot(-0.1) && hot(0.05) > hot(0.4));
        assert!((white(BREAKS - 3.0), white(BREAKS)) == (0.0, 1.0));
        let gives = |gone: f32| floods(BREAKS + gone).x;
        // It gives most as it breaks; with all in the air, a third of it, and orange again.
        let still = since(TURNS);
        assert!(gives(-6.0) == 0.0 && gives(0.0) > 40.0);
        assert!((10.0..20.0).contains(&gives(still)) && white(BREAKS + still) < 0.25);
        assert!(dawn(TURNS) == 0.0 && dawn(LONG) == 1.0 && gives(since(DAWN)) == 0.0);
        assert!(shutter(0.0) == 0.0 && shutter(LONG) == 0.0 && shutter(BROKEN) == 1.0);
    }

    /// One only goes over the water while the glass is in the air, never as far as the case,
    /// and is out before it is whole; and the paper never gets before the S.
    #[test]
    fn nothing_is_between_the_eye_and_the_s() {
        for now in each().step_by(24) {
            let from = stands(now).truncate().distance(CASE);
            if (BROKEN + 0.7..MENDED - 1.0).contains(&now) {
                assert!(from > 2.5, "{from} at {now}");
            } else {
                assert!(from > RIM + 0.35, "{from} at {now}");
            }
        }
        // And with time still, right in among the pieces.
        assert!(stands(12.6).truncate().distance(CASE) < 3.0);
        for flight in flights() {
            let How::Blown { .. } = flight.how else {
                continue;
            };
            for now in each().step_by(48) {
                let (eye, at) = (stands(now), flight.when(since(now)));
                let (to_it, to_the_s) = (at - eye, HEART - eye);
                let aside = to_it.normalize().dot(to_the_s.normalize());
                assert!(
                    to_it.length() > to_the_s.length() || aside < 0.95,
                    "{at} at {now}"
                );
            }
        }
    }

    /// Before it breaks, and once time is back there, each piece is where the glass was.
    #[test]
    fn every_piece_comes_from_its_place() {
        for flight in flights() {
            if let How::Thrown { .. } = flight.how {
                let still = flight.at(BREAKS).transform_point3(flight.pivot + Vec3::X);
                assert!(still.distance(flight.pivot + Vec3::X) < 1e-4);
            }
        }
    }

    /// Nothing gets to the floor while time crawls: only a few pieces, to the water, clear of
    /// the bowl. Two go by right before one's eyes, and none touches them.
    #[test]
    fn some_glass_falls_on_the_water_and_none_hits_the_eye() {
        let last = BREAKS + since(TURNS);
        let (mut wet, mut close) = (0, 0);
        for flight in flights() {
            let How::Thrown { spin, .. } = flight.how else {
                continue;
            };
            if spin == 0.0 {
                continue;
            }
            let at = flight.at(last).transform_point3(flight.pivot);
            if at.z < 0.40 {
                let from = at.truncate().distance(CASE);
                assert!(from > 1.7 && from < RIM, "{at}");
                wet += 1;
            }
            let nearest = (0..=60).map(|k| {
                let now = BROKEN + (MENDED - BROKEN) * k as f32 / 60.0;
                stands(now).distance(flight.when(since(now)))
            });
            let nearest = nearest.fold(f32::MAX, f32::min);
            assert!(nearest > 0.20, "{nearest}");
            close += usize::from(nearest < 0.85);
        }
        assert!((6..=16).contains(&wet), "{wet}");
        assert!(close >= 2, "{close}");
    }

    /// What a piece splashes is there from when it falls, and until it is back in the water.
    #[test]
    fn a_splash_goes_up_and_comes_down_once() {
        let how = How::Flung {
            born: 0.2,
            way: Vec3::new(0.3, 0.0, 1.5),
            floor: WATER,
        };
        let drop = Flight::new(Vec3::new(1.0, 2.0, WATER), how);
        let size = |gone: f32| drop.at(BREAKS + gone).x_axis.length();
        assert_eq!((size(0.19), size(0.6)), (0.0, 0.0));
        assert!(size(0.25) > 0.99 && size(0.45) > 0.99);
    }

    /// Walking free, the S goes after whoever is there the short way round, never past them,
    /// and looks at the door when they leave.
    #[test]
    fn the_s_goes_after_whoever_walks() {
        let at = |degrees: f32| (CASE + Vec2::from_angle(degrees.to_radians()) * 4.0).extend(1.62);
        let same = |a: f32, b: f32| ((a - b + PI).rem_euclid(TAU) - PI).abs() < 1e-3;
        let door = 2.768;
        assert!(same(
            s_follows(at(30.0), door, None, 0.0),
            s_turns(at(30.0))
        ));
        // From one side of the turn's end to the other: it doesn't go all the way back.
        let mut turned = s_follows(at(170.0), door, None, 0.0);
        let begins = turned;
        for _ in 0..600 {
            let next = s_follows(at(-170.0), door, Some(turned), 1.0 / 60.0);
            assert!(
                (0.0..0.01).contains(&(next - turned)),
                "{next} after {turned}"
            );
            turned = next;
        }
        assert!(same(turned, s_turns(at(-170.0))) && (turned - begins - 0.349).abs() < 1e-2);
        let gone = Vec3::new(-3.0, -8.0, 1.62);
        assert!(same(s_follows(gone, door, None, 0.0), door));
    }

    /// With the S at its brightest there is hardly anything left of the light there was, and
    /// at both ends, all of it.
    #[test]
    fn only_the_s_lights_the_room() {
        assert!(rest(BREAKS - 7.0) == 1.0 && rest(BREAKS) < 0.25);
        assert!(rest(BREAKS + since(LONG)) == 1.0);
        let all: Vec<f32> = each().map(|now| rest(BREAKS + since(now))).collect();
        assert!(all
            .windows(2)
            .all(|two| (two[1] - two[0]).abs() < 2.0 / 240.0));
    }

    /// What isn't seen is gone, and what is born again does it in the same place.
    #[test]
    fn sparks_die_and_splashes_begin_again() {
        let how = How::Spark {
            born: -2.0,
            way: Vec3::new(0.5, 0.0, 2.0),
            floor: 0.004,
            life: 0.85,
        };
        let spark = Flight::new(Vec3::new(1.0, 2.0, 0.05), how);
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
        let how = How::Splash {
            born: 0.1,
            way: Vec3::new(0.2, 0.0, 1.0),
            every: 0.5,
        };
        let splash = Flight::new(Vec3::ZERO, how);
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
            let most = all.iter().copied().fold(0.0, f32::max);
            assert!(all
                .windows(2)
                .all(|two| (two[1] - two[0]).abs() < 0.02 * most));
        }
        // What lights the whole room goes up slowly, and once: that is no flash.
        let all: Vec<f32> = each().map(|now| floods(BREAKS + since(now)).x).collect();
        assert!(all
            .windows(2)
            .all(|two| (two[1] - two[0]).abs() < 0.02 * 24.0));
        // As it breaks, and as time goes back through there: in steps that can be told apart.
        let mut steps: Vec<i32> = all.iter().map(|much| (much * 5.0) as i32).collect();
        steps.dedup();
        let tops = steps
            .windows(3)
            .filter(|three| three[1] > three[0].max(three[2]));
        assert!(tops.count() <= 2);
        assert_eq!(
            [0.0, 1.0, 0.5, 65504.0].map(half),
            [0, 0x3c00, 0x3800, 0x7bff]
        );
    }
}
