//! A moth round the lamp that swings among the valves. It is as long as a finger, but so
//! near the bulb that its shade is as big as whoever walks under it. Now and then it sits
//! on the rim to get warm, and takes off again. Every round, the same way.
//!
//! It goes with the lamp: what is worked out here is where it is round it.

use std::f32::consts::{PI, TAU};

use glam::{Mat4, Quat, Vec2, Vec3};

use crate::debris::Heap;
use crate::ending::{Flight, How, Look};

/// How long it flies before it sits, how long it is until it takes off, and how long it
/// takes to do either, in seconds.
const FLIES: f32 = 8.5;
const SITS: f32 = 3.2;
const LANDS: f32 = 0.55;
/// Its wings, from the body out, in metres, and how many times a second it beats them:
/// slower than a real one, that at sixty pictures a second would only seem to tremble.
const WING: f32 = 0.036;
const BEATS: f32 = 6.5;
/// Where it sits, from the bulb: on the outside of the shade, by its rim.
const RIM: Vec3 = Vec3::new(0.170, 0.105, -0.022);

/// Which of its parts one of them is.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Part {
    Body,
    Left,
    Right,
}

fn eased(share: f32) -> f32 {
    let share = share.clamp(0.0, 1.0);
    share * share * (3.0 - 2.0 * share)
}

/// How much it is sitting, from nought to one.
fn sits(moment: f32) -> f32 {
    let now = moment.rem_euclid(FLIES + SITS);
    eased((now - FLIES + LANDS) / LANDS) - eased((now - FLIES - SITS + LANDS) / LANDS)
}

/// Where it is from the bulb: round and round under it, never the same way twice.
pub fn place(moment: f32) -> Vec3 {
    let t = moment;
    let angle = 3.1 * t + 0.9 * (0.83 * t).sin() + 0.35 * (2.9 * t).sin();
    let far = 0.130 + 0.055 * (1.31 * t + 1.0).sin() + 0.025 * (3.7 * t).sin();
    let up = -0.225 + 0.065 * (1.9 * t).sin() + 0.030 * (4.3 * t + 2.0).sin();
    let flies = (Vec2::from_angle(angle) * far).extend(up);
    flies.lerp(RIM, sits(t))
}

/// From how it is made to how it is then, round the bulb.
pub fn at(part: Part, moment: f32) -> Mat4 {
    let here = place(moment);
    let ahead = place(moment + 0.03) - place(moment - 0.03);
    let still = sits(moment);
    // It looks where it goes, nose up; sitting, to the bulb, along the slope of the shade.
    let flies = Quat::from_rotation_z(ahead.y.atan2(ahead.x)) * Quat::from_rotation_y(-0.45);
    let leans = ahead
        .truncate()
        .perp_dot(place(moment + 0.09).truncate() - here.truncate());
    let flies = flies * Quat::from_rotation_x((leans * 260.0).clamp(-0.6, 0.6));
    let up = Vec3::new(RIM.x, RIM.y, 0.16).normalize();
    let to_it = (-RIM.with_z(0.0)).reject_from(up).normalize_or(Vec3::X);
    let sitting = Quat::from_mat3(&glam::Mat3::from_cols(to_it, up.cross(to_it), up));
    let turned = flies.slerp(sitting, still);
    let beats = 0.42 + 1.05 * (TAU * BEATS * moment).sin();
    // At rest they are half open, and it stretches them a little.
    let folded = 0.30 + 0.12 * (moment * 1.7).sin();
    let raised = beats + (folded - beats) * still;
    let wing = match part {
        Part::Body => Quat::IDENTITY,
        Part::Left => Quat::from_rotation_x(raised),
        Part::Right => Quat::from_rotation_x(-raised),
    };
    Mat4::from_rotation_translation(turned * wing, here)
}

/// The colours of a wing: brown in bands, paler by its rim, with an eye on it.
fn painted(out: f32, back: f32) -> [f32; 3] {
    let eye = Vec2::new((out - 0.56) * 1.3, back - 0.40).length();
    if eye < 0.075 {
        return [22.0, 18.0, 18.0];
    }
    if eye < 0.125 {
        return [206.0, 160.0, 84.0];
    }
    let waves = (out * 21.0 + (back * 9.0).sin() * 1.6).sin();
    let rim = eased((out - 0.86) / 0.10);
    let dark = 0.72 + 0.28 * waves + 0.45 * rim;
    [142.0 * dark, 104.0 * dark, 66.0 * dark]
}

/// A wing: from the body out, and from its front edge back, as a sheet that is a little
/// hollow. The one behind goes in the same.
fn wing(side: f32) -> impl Fn(f32, f32) -> Vec3 {
    move |out, back| {
        // Its front edge is nearly straight; the one behind goes in where the two meet.
        let front = 0.011 - 0.010 * out * out;
        let long = 0.031 * (1.0 - 0.38 * out) * (1.0 - out.powi(6)).max(0.0).sqrt();
        let meets = 1.0 - 0.20 * (-((out - 0.62) / 0.10).powi(2)).exp();
        let hollow = 0.0035 * (out * PI).sin() * (1.0 - 0.6 * back);
        Vec3::new(
            front - long * meets * back,
            side * (0.003 + WING * out),
            hollow,
        )
    }
}

/// Its body and its wings, a shape each, round `bulb`; `rides`, what moves the lamp.
pub fn made(heap: &mut Heap, bulb: Vec3, rides: Option<usize>) {
    let still = Vec3::new(0.030, 0.023, 0.015);
    let shine = [22, 22, 22, 236];
    for part in [Part::Body, Part::Left, Part::Right] {
        let (slot, from) = heap.open();
        let flight = Flight::new(bulb, How::Moth(part));
        heap.flights.push(flight.riding(rides));
        match part {
            Part::Body => body(heap, bulb, still),
            Part::Left | Part::Right => {
                // Half a millimetre each: it can be looked at from as near as one wants.
                const OUT: usize = 72;
                const BACK: usize = 60;
                let place = wing(if part == Part::Left { 1.0 } else { -1.0 });
                heap.pile.cloth((OUT + 1, BACK + 1), |i, j| {
                    let (out, back) = (i as f32 / OUT as f32, j as f32 / BACK as f32);
                    let on = place(out, back);
                    let across = place(out + 0.01, back) - place(out - 0.01, back);
                    let along = place(out, back + 0.01) - place(out, back - 0.01);
                    let normal = across.cross(along).normalize_or(Vec3::Z);
                    let look = Look {
                        diffuse: painted(out, back).map(|c| c.min(255.0) as u8),
                        shine,
                        still,
                    };
                    (bulb + on, normal * normal.z.signum(), look)
                });
                let each = (OUT + 1) * (BACK + 1);
                heap.shapes.push(heap.pile.cloths(from, slot, each, 1));
                continue;
            }
        }
        let each = heap.pile.here() - from;
        let shape = heap.pile.shape(from, (1, 0, 0), Some((slot, each)));
        heap.shapes.push(shape);
    }
}

/// Fat and with fur, thinner behind, and two feelers.
fn body(heap: &mut Heap, bulb: Vec3, still: Vec3) {
    const ALONG: usize = 10;
    const ROUND: usize = 8;
    let on = |i: usize, j: usize| {
        let share = i as f32 / ALONG as f32;
        let thick = 0.0050 * (share * PI).sin().max(0.0).powf(0.6) * (1.0 - 0.45 * share);
        let round = Vec2::from_angle(j as f32 * TAU / ROUND as f32) * thick;
        bulb + Vec3::new(0.014 - 0.031 * share, round.x, round.y)
    };
    for i in 0..ALONG {
        // In rings, as they are behind.
        let tone = if i % 2 == 0 { 1.0 } else { 0.72 };
        let look = Look {
            diffuse: [118.0, 88.0, 58.0].map(|c: f32| (c * tone) as u8),
            shine: [14, 14, 14, 250],
            still,
        };
        for j in 0..ROUND {
            let four = [on(i, j), on(i + 1, j), on(i + 1, j + 1), on(i, j + 1)];
            heap.pile.flat([four[0], four[1], four[2]], look);
            heap.pile.flat([four[0], four[2], four[3]], look);
        }
    }
    let look = Look {
        diffuse: [96, 72, 48],
        shine: [14, 14, 14, 250],
        still,
    };
    for side in [-1.0, 1.0] {
        // Bent out and forwards, as two hairs.
        let hair = |k: usize| {
            let share = k as f32 / 5.0;
            let out = side * (0.0015 + 0.011 * share.powf(1.4));
            bulb + Vec3::new(0.013 + 0.012 * share, out, 0.002 + 0.005 * share)
        };
        for k in 0..5 {
            let wide = Vec3::new(0.0, 0.0, 0.0007 * (1.0 - k as f32 / 6.0));
            let (a, b) = (hair(k), hair(k + 1));
            heap.pile.flat([a - wide, b - wide, b + wide], look);
            heap.pile.flat([a - wide, b + wide, a + wide], look);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn each() -> impl Iterator<Item = f32> {
        (0..112 * 60).map(|n| n as f32 / 60.0)
    }

    /// It never goes through the bulb nor out of its light, but to sit; and it goes as a
    /// moth does: no faster than somebody walks.
    #[test]
    fn it_goes_round_the_bulb() {
        let mut sat = 0;
        for now in each() {
            let here = place(now);
            assert!(here.length() > 0.07, "{here} at {now}");
            assert!(here.length() < 0.42, "{here} at {now}");
            let fast = place(now + 1.0 / 60.0).distance(here) * 60.0;
            assert!(fast < 1.8, "{fast} m/s at {now}");
            sat += usize::from(sits(now) > 0.99);
        }
        // Sitting, about a fifth of the time.
        assert!((900..2000).contains(&sat), "{sat}");
    }

    /// The same moment is the same place, and nothing of it jumps from a picture to the next.
    #[test]
    fn nothing_of_it_jumps() {
        let tip = Vec3::new(0.0, WING, 0.0);
        for part in [Part::Body, Part::Left, Part::Right] {
            for now in each() {
                let [one, next] =
                    [now, now + 1.0 / 60.0].map(|when| at(part, when).transform_point3(tip));
                assert_eq!(one, at(part, now).transform_point3(tip));
                assert!(
                    one.is_finite() && one.distance(next) < 0.075,
                    "{part:?} at {now}"
                );
            }
        }
    }

    /// Its two wings are one the other in a mirror, and thinner at their ends.
    #[test]
    fn it_is_the_same_on_both_sides() {
        let (left, right) = (wing(1.0), wing(-1.0));
        for k in 0..=20 {
            let (out, back) = (k as f32 / 20.0, (k * 7 % 21) as f32 / 20.0);
            assert_eq!(
                left(out, back) * Vec3::new(1.0, -1.0, 1.0),
                right(out, back)
            );
        }
        assert!(left(1.0, 1.0).distance(left(1.0, 0.0)) < 1e-4);
        assert!(left(0.3, 1.0).distance(left(0.3, 0.0)) > 0.02);
    }
}
