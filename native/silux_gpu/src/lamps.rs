//! The lamps that aren't always the same: the one that swings, the tube that
//! doesn't quite come on, and what throws sparks. Their light can't be worked out
//! beforehand, so each has a map of what it reaches, as the torch does. How
//! strong each is at every moment is a sum, the same in every round.

use bytemuck::{Pod, Zeroable};
use glam::{Mat4, Vec3, Vec4};

use crate::bounds::Bounds;
use crate::moves::Tracks;

/// As many as `frame.glsl` has room for, and how many numbers each has in the
/// file.
pub const MANY: usize = 4;
pub const LAMP: usize = 16;

/// What each of them does.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Way {
    /// Always on, but for a moment: the machine pulls everything down as it
    /// starts.
    Pulled,
    /// Old: it tries, stays half on, holds for a while and falls back.
    Failing,
    /// Only while something throws sparks.
    Sparks,
    /// Always the same: what it lights is already worked out, and only what it
    /// shines on is missing.
    Shine,
}

pub struct Lamp {
    way: Way,
    /// What it goes with, if it moves.
    track: Option<usize>,
    at: Vec3,
    to: Vec3,
    /// By how much of a ball, for each channel.
    light: Vec3,
    /// How wide it opens, in degrees, how soft its edge is, and how far it gets.
    opens: f32,
    soft: f32,
    reach: f32,
}

/// The same as `Lamp` in `frame.glsl`.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
pub struct Told {
    /// From the scene to its map.
    pub through: Mat4,
    /// Where it is, and how far it gets.
    pub at: Vec4,
    /// Which way it looks, and the cosine of half of what it opens.
    way: Vec4,
    /// Its light now, and how soft its edge is.
    light: Vec4,
}

impl Told {
    /// One that isn't in the file: from where to where it looks, its light, and how wide
    /// it opens in degrees, how soft its edge is and how far it gets.
    pub fn made(
        (at, to): (Vec3, Vec3),
        light: Vec3,
        (opens, soft, reach): (f32, f32, f32),
    ) -> Self {
        Self {
            through: crate::draw::from_a_lamp(opens + 2.0, at, to),
            at: at.extend(reach),
            way: (to - at)
                .normalize_or(Vec3::NEG_Z)
                .extend((opens / 2.0).to_radians().cos()),
            light: light.extend(soft),
        }
    }

    pub fn is_on(&self) -> bool {
        self.light.truncate().max_element() > 0.0
    }

    /// Everywhere its light can get to.
    pub fn reaches(&self) -> Bounds {
        let (at, reach) = (self.at.truncate(), self.at.w);
        Bounds::EMPTY.with(at - reach).with(at + reach)
    }
}

fn eased(share: f32) -> f32 {
    let share = share.clamp(0.0, 1.0);
    share * share * (3.0 - 2.0 * share)
}

/// The old tube, in seconds from when it first tries: how bright, until when, and
/// it gets there in a tenth of a second or so. It is dead most of the time, comes
/// on in at most two tries together and never changes three times in a second.
const TRIES: [(f32, f32); 15] = [
    (0.0, 0.0),
    (2.1, 0.55),
    (2.5, 0.06),
    (4.3, 0.42),
    (4.8, 0.10),
    (5.9, 0.85),
    (9.6, 0.70),
    (10.1, 0.92),
    (13.0, 0.30),
    (13.6, 0.0),
    (17.4, 0.50),
    (17.9, 0.05),
    (20.2, 0.80),
    (24.6, 0.35),
    (25.3, 0.0),
];
/// Until it does all of it again.
const TRIED: f32 = 31.0;
const CHANGES: f32 = 0.11;

pub fn failing(since: f32) -> f32 {
    let now = since.rem_euclid(TRIED);
    let mut level = 0.0;
    for (from, bright) in TRIES {
        if now < from {
            break;
        }
        level += (bright - level) * eased((now - from) / CHANGES);
    }
    level
}

/// When something throws sparks, in seconds of the round, and how strong each time
/// is: `moves.py` says.
pub struct Sparks(Vec<[f32; 2]>);

/// How long each lights what is beside it, and how long its embers are seen.
const FLASH: f32 = 0.16;
const EMBER: f32 = 0.50;
/// No two of them come closer together than this: any more, and it would be a
/// light that flickers too fast.
const APART: f32 = 1.0;

impl Sparks {
    /// Nothing, if two of them are too close together.
    pub fn read(told: &[f32]) -> Option<Self> {
        let all = told.as_chunks::<2>().0.to_vec();
        let apart = all.windows(2).all(|two| two[1][0] - two[0][0] >= APART);
        apart.then_some(Self(all))
    }

    /// What is left of the last one, that dies out in about `lasts`.
    fn left(&self, moment: f32, lasts: f32) -> f32 {
        let each = self.0.iter().map(|[from, strong]| {
            let gone = moment - from;
            // From here on nobody could tell it from the dark, and off it costs
            // nothing.
            if !(0.0..lasts * 5.0).contains(&gone) {
                0.0
            } else {
                strong * eased(gone / 0.03) * (-gone / lasts).exp()
            }
        });
        each.fold(0.0, f32::max)
    }
}

/// When the machine starts it takes most of what there is, for a moment.
fn pulled(since: f32) -> f32 {
    1.0 - 0.70 * eased(since / 0.5) * (1.0 - eased((since - 1.2) / 2.5))
}

impl Lamp {
    pub fn read(v: &[f32; LAMP]) -> Self {
        let vec3 = |k: usize| Vec3::new(v[k], v[k + 1], v[k + 2]);
        Self {
            way: match v[0] as u32 {
                0 => Way::Pulled,
                1 => Way::Failing,
                2 => Way::Sparks,
                _ => Way::Shine,
            },
            track: (v[1] >= 0.0).then_some(v[1] as usize),
            at: vec3(2),
            to: vec3(5),
            light: vec3(8),
            opens: v[11],
            soft: v[12],
            reach: v[13],
        }
    }

    /// Where it is while nothing moves it, and what does.
    pub fn hangs(&self) -> (Vec3, Option<usize>) {
        (self.at, self.track)
    }

    /// How strong what gives it looks, from nought to one. `started`, when the
    /// machine did. Embers are seen for longer than what they light.
    pub fn strong(&self, sparks: &Sparks, moment: f32, started: f32) -> f32 {
        match self.way {
            Way::Pulled => pulled(moment - started),
            Way::Failing => failing(moment),
            Way::Sparks => sparks.left(moment, EMBER),
            Way::Shine => 1.0,
        }
    }

    pub fn told(&self, tracks: &Tracks, sparks: &Sparks, moment: f32, started: f32) -> Told {
        let strong = if self.way == Way::Sparks {
            sparks.left(moment, FLASH)
        } else {
            self.strong(sparks, moment, started)
        };
        let placed = self
            .track
            .map_or(Mat4::IDENTITY, |track| tracks.at(track, moment));
        let (at, to) = (
            placed.transform_point3(self.at),
            placed.transform_point3(self.to),
        );
        let half = (self.opens / 2.0).to_radians().cos();
        let soft = if self.way == Way::Shine {
            -self.soft
        } else {
            self.soft
        };
        Told {
            through: crate::draw::from_a_lamp(self.opens + 2.0, at, to),
            at: at.extend(self.reach),
            way: (to - at).normalize_or(Vec3::NEG_Z).extend(half),
            light: (self.light * strong).extend(soft),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// How many times each of them goes from bright to dark or back in the worst
    /// second, out of what it is sixty times a second.
    fn worst(strong: impl Fn(f32) -> f32) -> usize {
        let every: Vec<f32> = (0..7350).map(|n| strong(n as f32 / 60.0)).collect();
        let (mut turns, mut last, mut rising) = (Vec::new(), every[0], None);
        for (n, now) in every.iter().enumerate() {
            // A change is a tenth of all it can be: less isn't seen as one.
            if (now - last).abs() > 0.10 {
                if rising != Some(*now > last) {
                    turns.push(n);
                }
                (rising, last) = (Some(*now > last), *now);
            } else if rising.is_some_and(|up| up == (*now > last)) {
                last = *now;
            }
        }
        let within = |from: usize| {
            turns
                .iter()
                .filter(|n| (from..from + 60).contains(*n))
                .count()
        };
        turns.iter().map(|n| within(*n)).max().unwrap_or(0)
    }

    #[test]
    fn nothing_flickers_faster_than_an_eye_can_take() {
        // Three times on and off in a second is six changes.
        let sparks = Sparks::read(&[10.0, 1.0, 11.0, 1.0, 12.0, 1.0, 13.0, 1.0]).unwrap();
        for (name, found) in [
            ("tube", worst(failing)),
            ("sparks", worst(|t| sparks.left(t, FLASH))),
            ("embers", worst(|t| sparks.left(t, EMBER))),
            ("pulled", worst(|t| pulled(t - 25.2))),
        ] {
            assert!(found <= 4, "{name}: {found}");
        }
    }

    #[test]
    fn the_old_tube_tries_holds_and_falls_back() {
        assert!(failing(1.0) == 0.0);
        assert!(failing(8.0) > 0.7);
        assert!(failing(15.0) == 0.0);
        assert!((failing(8.0) - failing(8.0 + TRIED * 2.0)).abs() < 1e-4);
    }

    #[test]
    fn sparks_go_out_and_never_come_too_close_together() {
        let sparks = Sparks::read(&[29.2, 0.6, 50.4, 0.8]).unwrap();
        assert!(sparks.left(29.25, FLASH) > 0.3 && sparks.left(40.0, FLASH) == 0.0);
        assert!(sparks.left(30.0, EMBER) > sparks.left(30.0, FLASH));
        assert!(Sparks::read(&[10.0, 1.0, 10.3, 1.0]).is_none());
    }

    #[test]
    fn the_machine_pulls_the_lamp_down_and_lets_it_go() {
        assert!(pulled(-1.0) == 1.0 && pulled(0.8) < 0.4 && pulled(4.0) == 1.0);
    }
}
