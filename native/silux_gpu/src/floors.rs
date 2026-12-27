//! What there is under one's feet: the ground, a balcony, a flight of stairs or a spiral one.
//! One goes up or down a step at a time, never off an edge nor through what is lower than
//! one's head: with that, a railing needs nobody to say it is there.

use std::f32::consts::TAU;

use glam::Vec2;

/// The highest step one takes, up or down, and how much room somebody needs over their feet.
const STEP: f32 = 0.36;
const TALL: f32 = 1.80;
/// How near an edge one gets: where its railing is.
const EDGE: f32 = 0.24;
/// How many numbers each floor has in the file.
pub const FLOOR: usize = 8;

/// Something to stand on.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Floor {
    /// Between those two corners, that high.
    Flat { low: Vec2, high: Vec2, up: f32 },
    /// Stairs between those corners: along x or along y, from how high to how high.
    Flight {
        low: Vec2,
        high: Vec2,
        along: usize,
        from: f32,
        to: f32,
    },
    /// Round a post: from how far to how far from it, where its first step is as an angle,
    /// how much of the way round it goes, to the left if it is over nought, and how high.
    Spiral {
        at: Vec2,
        near: f32,
        far: f32,
        begins: f32,
        goes: f32,
        rises: f32,
    },
}

impl Floor {
    /// Out of the file: which of them, and its numbers.
    pub fn read(v: &[f32; FLOOR]) -> Option<Self> {
        let (low, high) = (Vec2::new(v[1], v[2]), Vec2::new(v[3], v[4]));
        match v[0] as u32 {
            0 => Some(Self::Flat {
                low,
                high,
                up: v[5],
            }),
            1 | 2 => Some(Self::Flight {
                low,
                high,
                along: v[0] as usize - 1,
                from: v[5],
                to: v[6],
            }),
            3 => Some(Self::Spiral {
                at: low,
                near: v[3],
                far: v[4],
                begins: v[5],
                goes: v[6],
                rises: v[7],
            }),
            _ => None,
        }
    }

    /// How high it is there, if it gets there: a spiral can go over itself.
    fn heights(&self, there: Vec2) -> impl Iterator<Item = f32> {
        let inside = |low: Vec2, high: Vec2| there.cmpge(low).all() && there.cmple(high).all();
        let (mut first, mut each, mut many) = (0.0, 0.0, 0);
        match *self {
            Self::Flat { low, high, up } if inside(low, high) => (first, many) = (up, 1),
            Self::Flight {
                low,
                high,
                along,
                from,
                to,
            } if inside(low, high) => {
                let share = (there - low) / (high - low).max(Vec2::splat(1e-4));
                (first, many) = (from + (to - from) * share[along], 1);
            }
            Self::Spiral {
                at,
                near,
                far,
                begins,
                goes,
                rises,
            } => {
                let off = there - at;
                if (near..=far).contains(&off.length()) {
                    // How far round it is from the first step, the way it goes.
                    let round = (off.y.atan2(off.x) - begins) * goes.signum();
                    let round = round.rem_euclid(TAU);
                    let all = goes.abs();
                    (first, each) = (rises * round / all, rises * TAU / all);
                    many = ((all - round) / TAU + 1.0).floor().max(0.0) as usize;
                }
            }
            _ => {}
        }
        (0..many).map(move |turn| first + each * turn as f32)
    }
}

/// How high the feet of somebody whose feet are at `foot` would be there; nothing, if they
/// can't be: there is no floor a step away, or it is lower than their head.
fn stands(floors: &[Floor], there: Vec2, foot: f32) -> Option<f32> {
    let all = || floors.iter().flat_map(|floor| floor.heights(there));
    // The ground is everywhere.
    let under = all().chain([0.0]).filter(|up| *up <= foot + STEP);
    let up = under.fold(f32::NEG_INFINITY, f32::max);
    let falls = up < foot - STEP;
    let bumps = all().any(|over| over > up + STEP && over < up + TALL);
    (up.is_finite() && !falls && !bumps).then_some(up)
}

/// How high a foot would be there, for whoever comes from about that high: as they were, if
/// there is nowhere to put it.
pub fn under(floors: &[Floor], there: Vec2, foot: f32) -> f32 {
    stands(floors, there, foot).unwrap_or(foot)
}

/// The same for one who takes up some room: with floor to every side as far as a railing.
pub fn stood(floors: &[Floor], there: Vec2, foot: f32) -> Option<f32> {
    let up = stands(floors, there, foot)?;
    if floors.is_empty() {
        return Some(up);
    }
    let sides = [Vec2::X, Vec2::NEG_X, Vec2::Y, Vec2::NEG_Y];
    let mut round = sides.iter().map(|way| there + *way * EDGE);
    round
        .all(|side| stands(floors, side, up).is_some())
        .then_some(up)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A balcony along a wall with a flight of stairs up to it, and a spiral one that comes
    /// down from its other end.
    fn balcony() -> Vec<Floor> {
        vec![
            Floor::Flat {
                low: Vec2::new(0.0, 0.0),
                high: Vec2::new(10.0, 1.6),
                up: 4.3,
            },
            Floor::Flight {
                low: Vec2::new(-7.0, 0.0),
                high: Vec2::new(0.0, 1.6),
                along: 0,
                from: 0.0,
                to: 4.3,
            },
            Floor::Spiral {
                at: Vec2::new(10.0, 2.9),
                near: 0.10,
                far: 1.30,
                begins: -TAU / 4.0 - TAU * 1.25,
                goes: TAU * 1.25,
                rises: 4.3,
            },
        ]
    }

    /// Walks from one place to another as somebody would, and says how high it ends.
    fn walks(floors: &[Floor], way: &[[f32; 2]], foot: f32) -> (Vec2, f32) {
        let (mut at, mut foot) = (Vec2::from_array(way[0]), foot);
        for next in &way[1..] {
            let to = Vec2::from_array(*next);
            for _ in 0..4000 {
                let left = to - at;
                if left.length() < 0.03 {
                    break;
                }
                let step = at + left.normalize() * 0.02;
                let Some(up) = stood(floors, step, foot) else {
                    break;
                };
                (at, foot) = (step, up);
            }
        }
        (at, foot)
    }

    #[test]
    fn one_goes_up_the_stairs_and_along_the_balcony() {
        let floors = balcony();
        let (at, foot) = walks(&floors, &[[-8.0, 0.8], [5.0, 0.8]], 0.0);
        assert!(at.x > 4.9 && (foot - 4.3).abs() < 1e-3, "{at} {foot}");
        // And under it, with one's feet on the ground.
        let (at, foot) = walks(&floors, &[[5.0, 3.0], [5.0, 0.5]], 0.0);
        assert!(at.y < 0.6 && foot == 0.0, "{at} {foot}");
    }

    /// Nobody falls: neither off the balcony nor off the side of the stairs.
    #[test]
    fn the_railing_holds() {
        let floors = balcony();
        let (at, foot) = walks(&floors, &[[5.0, 0.8], [5.0, 5.0]], 4.3);
        assert!(at.y < 1.6 - EDGE + 0.03 && foot == 4.3, "{at} {foot}");
        let (at, foot) = walks(&floors, &[[-3.0, 0.8], [-3.0, 5.0]], 4.3 * 4.0 / 7.0);
        assert!(at.y < 1.6 && foot > 2.0, "{at} {foot}");
    }

    /// Nor goes through the stairs from under them: where they are lower than one's head one
    /// stops, and where they are higher one goes by.
    #[test]
    fn one_does_not_go_through_the_stairs() {
        let floors = balcony();
        let (at, foot) = walks(&floors, &[[-5.0, 4.0], [-5.0, 0.8]], 0.0);
        assert!(at.y > 1.6 && foot == 0.0, "{at} {foot}");
        let (at, foot) = walks(&floors, &[[-1.0, 4.0], [-1.0, 0.8]], 0.0);
        assert!(at.y < 0.9 && foot == 0.0, "{at} {foot}");
    }

    /// Down the spiral, round its post, to the ground: each step lower than the one before.
    #[test]
    fn the_spiral_goes_down_to_the_ground() {
        let floors = balcony();
        let (middle, radius) = (Vec2::new(10.0, 2.9), 0.80);
        let mut foot = 4.3;
        let turns = 1.25 * TAU;
        for k in 1..=400 {
            let gone = turns * k as f32 / 400.0;
            let there = middle + radius * Vec2::from_angle(-TAU / 4.0 - gone);
            let up = stands(&floors, there, foot).expect("there is a step");
            assert!(up <= foot + 1e-3 && foot - up < 0.05, "{k}: {foot} to {up}");
            foot = up;
        }
        assert!(foot.abs() < 0.02, "{foot}");
        // It passes over its first steps, and one doesn't change from one turn to the other.
        let over = floors[2].heights(middle + radius * Vec2::from_angle(-TAU / 4.0 - 0.3));
        assert_eq!(over.count(), 2);
    }

    #[test]
    fn each_kind_is_read_as_it_is_written() {
        let read = |v: [f32; FLOOR]| Floor::read(&v);
        let flat = read([0.0, 1.0, 2.0, 3.0, 4.0, 4.3, 0.0, 0.0]);
        assert_eq!(
            flat,
            Some(Floor::Flat {
                low: Vec2::new(1.0, 2.0),
                high: Vec2::new(3.0, 4.0),
                up: 4.3
            })
        );
        let along = |v| match read(v) {
            Some(Floor::Flight { along, .. }) => Some(along),
            _ => None,
        };
        assert_eq!(along([1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 1.0, 0.0]), Some(0));
        assert_eq!(along([2.0, 0.0, 0.0, 1.0, 1.0, 0.0, 1.0, 0.0]), Some(1));
        assert_eq!(read([9.0; FLOOR]), None);
    }

    /// With none it is as before: all of it is ground.
    #[test]
    fn without_floors_there_is_only_the_ground() {
        assert_eq!(stood(&[], Vec2::new(3.0, 90.0), 0.0), Some(0.0));
    }
}
