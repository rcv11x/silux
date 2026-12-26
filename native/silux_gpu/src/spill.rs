//! A tape that gets out of its cabinet: the brake of one of its reels fails, the other goes
//! on, and it comes down by the open door in loops and piles up on the floor, on its edge.
//! Every round, the same loops.
//!
//! It is made of short straight bits, one after another. Where each is depends only on how
//! much tape has come out: still on the reel, on its way down, or in the pile.

use std::f32::consts::TAU;
use std::sync::LazyLock;

use glam::{Mat3, Mat4, Quat, Vec2, Vec3};

use crate::debris::Heap;
use crate::ending::{Flight, How, Look};

/// When it begins, and how long it takes to all come out.
pub const FROM: f32 = 53.6;
const LASTS: f32 = 3.6;
/// The rim of the reel it leaves (`great_tapes.py`, the cabinet that is wide open), and the
/// middle of the pile, on the floor before it.
const REEL: Vec3 = Vec3::new(7.605, 26.405, 1.505);
const PILE: Vec2 = Vec2::new(7.50, 26.06);
/// How long each bit is and how wide the tape, in metres; how much hangs from the reel to the
/// floor, and how many bits there are in the pile when it is over.
const EACH: f32 = 0.0125;
const WIDE: f32 = 0.0127;
const HANGS: f32 = 1.66;
const PILED: usize = 620;

fn eased(share: f32) -> f32 {
    let share = share.clamp(0.0, 1.0);
    share * share * (3.0 - 2.0 * share)
}

/// How many metres are out.
fn out(moment: f32) -> f32 {
    (PILED as f32 * EACH + HANGS) * eased((moment - FROM) / LASTS)
}

/// Where a bit lies: its middle, which way it goes along the floor, and how much it leans.
#[derive(Clone, Copy)]
struct Lies {
    at: Vec3,
    way: f32,
    leans: f32,
}

/// The pile, from the first bit that got to the floor to the last: loops as big as a hand,
/// one over another, never far from the middle.
static LOOPS: LazyLock<Vec<Lies>> = LazyLock::new(|| {
    let (mut at, mut way) = (PILE + Vec2::new(0.09, 0.02), 0.4f32);
    (0..PILED)
        .map(|k| {
            let s = k as f32 * EACH;
            // How tight it turns: it winds and unwinds as it falls, and now and then changes
            // its mind.
            let turns = 10.5 + 5.5 * (s * 2.3).sin() + 3.0 * (s * 5.9 + 1.0).sin();
            let turns = if (s * 0.83 + 0.4).sin() > 0.72 {
                -turns
            } else {
                turns
            };
            // What goes too far comes back.
            let home = PILE - at;
            let far = home.length();
            let aside = Vec2::from_angle(way).perp_dot(home / far.max(1e-3));
            let turns = turns + (24.0 * aside - turns) * eased((far - 0.11) / 0.10);
            way += turns * EACH;
            at += Vec2::from_angle(way) * EACH;
            let share = k as f32 / PILED as f32;
            let high = 0.075 * share * (-(far / 0.13).powi(2)).exp();
            let up = WIDE / 2.0 + high + 0.0035 * (0.5 + 0.5 * (s * 9.1).sin()) * share;
            Lies {
                at: at.extend(up),
                way,
                leans: 0.42 * (s * 3.7).sin() * (0.3 + 0.7 * share),
            }
        })
        .collect()
});

/// Where the pile is after that many bits, in between two of them too.
fn lies(bits: f32) -> Lies {
    let bits = bits.clamp(0.0, (PILED - 1) as f32);
    let (one, share) = (bits as usize, bits.fract());
    let (a, b) = (LOOPS[one], LOOPS[(one + 1).min(PILED - 1)]);
    Lies {
        at: a.at.lerp(b.at, share),
        way: a.way + (b.way - a.way) * share,
        leans: a.leans + (b.leans - a.leans) * share,
    }
}

/// On its way down, `share` of it: from over the reel, out by the door and to where the last
/// bit has got to on the floor. It swings while it runs.
fn falls(share: f32, floor: Vec3, moment: f32) -> Vec3 {
    let runs = eased((moment - FROM) / 0.4) * (1.0 - eased((moment - FROM - LASTS + 0.7) / 1.6));
    let four = [
        REEL,
        REEL + Vec3::new(0.055, -0.14, 0.10),
        floor.lerp(REEL, 0.35).with_z(0.85) + Vec3::new(0.02, -0.06, 0.0),
        floor,
    ];
    let left = 1.0 - share;
    let on = four[0] * (left * left * left)
        + four[1] * (3.0 * left * left * share)
        + four[2] * (3.0 * left * share * share)
        + four[3] * (share * share * share);
    let swings = (4.0 * left * share) * runs;
    on + Vec3::new(
        0.030 * (moment * 9.0 - share * 5.0).sin(),
        0.018 * (moment * 7.3 - share * 4.0 + 1.0).sin(),
        0.0,
    ) * swings
}

/// From how it is made to how it is then, for the `n`th bit out: at first it isn't there.
pub fn at(n: usize, moment: f32) -> Mat4 {
    let gone = out(moment) - n as f32 * EACH;
    if gone <= 0.0 {
        // On the reel, as small as nothing.
        return Mat4::from_scale_rotation_translation(Vec3::ZERO, Quat::IDENTITY, REEL);
    }
    let landed = gone - HANGS;
    let last = (out(moment) - HANGS) / EACH;
    let on_the_floor = |bits: f32| {
        let there = lies(bits);
        let along = Vec2::from_angle(there.way).extend(0.0);
        let aside = Vec3::Z.cross(along);
        let up = Vec3::Z * there.leans.cos() + aside * there.leans.sin();
        (
            there.at,
            Quat::from_mat3(&Mat3::from_cols(along, up.cross(along), up)),
        )
    };
    let in_the_air = |share: f32| {
        let (floor, _) = on_the_floor(last);
        let place = |share: f32| falls(share.clamp(0.0, 1.0), floor, moment);
        let along = (place(share + 0.01) - place(share - 0.01)).normalize_or(Vec3::NEG_Z);
        // As it leaves the reel its width goes from front to back.
        let wide = Vec3::Y.reject_from(along).normalize_or(Vec3::X);
        (
            place(share),
            Quat::from_mat3(&Mat3::from_cols(along, wide.cross(along), wide)),
        )
    };
    let (place, turned) = if landed <= 0.0 {
        in_the_air(gone / HANGS)
    } else {
        // It lies down in the first hand's breadth.
        let (place, lying) = on_the_floor(n as f32);
        let (_, hung) = in_the_air(1.0);
        (place, hung.slerp(lying, eased(landed / 0.09)))
    };
    Mat4::from_rotation_translation(turned, place)
}

/// All of its bits, as one shape.
pub fn made(heap: &mut Heap) {
    let many = PILED + (HANGS / EACH) as usize;
    let (slot, from) = heap.open();
    let look = Look {
        diffuse: [66, 48, 36],
        shine: [58, 54, 50, 70],
        still: Vec3::new(0.020, 0.020, 0.019),
    };
    let (long, wide) = (EACH * 0.56, WIDE / 2.0);
    for n in 0..many {
        heap.flights.push(Flight::new(Vec3::ZERO, How::Tape(n)));
        // A little hollow along it, for it not to shine all at once.
        let bow = 0.0006 * (n as f32 * TAU / 9.0).sin();
        let corner = |a: f32, b: f32| Vec3::new(a * long, bow * b, b * wide);
        let four = [
            corner(-1.0, -1.0),
            corner(1.0, -1.0),
            corner(1.0, 1.0),
            corner(-1.0, 1.0),
        ];
        heap.pile.flat([four[0], four[1], four[2]], look);
        heap.pile.flat([four[0], four[2], four[3]], look);
    }
    let shape = heap.pile.shape(from, (1, 0, 0), Some((slot, 6)));
    heap.shapes.push(shape);
}

/// Everywhere it may be, for the box that has it.
pub fn reaches() -> [Vec3; 2] {
    [
        PILE.extend(0.0) - Vec3::new(0.45, 0.45, 0.05),
        REEL + Vec3::new(0.25, 0.10, 0.20),
    ]
}

#[cfg(test)]
mod tests {
    use super::*;

    fn middle(n: usize, moment: f32) -> Vec3 {
        at(n, moment).transform_point3(Vec3::ZERO)
    }

    /// A bit is always beside the one before, on the way down and in the pile: it is a tape,
    /// and not confetti.
    #[test]
    fn it_is_all_in_one_piece() {
        for step in 0..=60 {
            let moment = FROM + (LASTS + 1.0) * step as f32 / 60.0;
            let there = (out(moment) / EACH).ceil() as usize;
            let many = there.min(PILED + (HANGS / EACH) as usize);
            for n in 1..many {
                let apart = middle(n, moment).distance(middle(n - 1, moment));
                assert!(apart < 2.1 * EACH, "{n} is {apart} away at {moment}");
            }
        }
    }

    /// It piles up before the cabinet: neither under the floor nor all over the room.
    #[test]
    fn it_stays_by_its_cabinet() {
        for n in 0..PILED {
            let lies = middle(n, FROM + LASTS + 5.0);
            assert!(lies.z >= WIDE * 0.4 && lies.z < 0.12, "{lies}");
            assert!(lies.truncate().distance(PILE) < 0.30, "{lies}");
        }
        let [low, high] = reaches();
        for moment in [FROM + 0.5, FROM + 2.0, FROM + 9.0] {
            for n in (0..PILED).step_by(7) {
                let here = middle(n, moment);
                let seen = at(n, moment).x_axis.length() > 0.0;
                assert!(
                    !seen || (here.cmpge(low).all() && here.cmple(high).all()),
                    "{here}"
                );
            }
        }
    }

    /// Before it begins there is nothing, and once it is over nothing moves.
    #[test]
    fn it_happens_once() {
        assert_eq!(at(0, FROM - 0.1).x_axis.length(), 0.0);
        let still = FROM + LASTS + 2.0;
        for n in [0, 300, PILED + 40] {
            assert!(at(n, still).abs_diff_eq(at(n, still + 30.0), 1e-4));
        }
        assert!(at(PILED + 40, still).x_axis.length() > 0.9);
    }
}
