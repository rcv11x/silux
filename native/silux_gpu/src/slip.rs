//! The strip of paper the watchman's clock prints when the round is over, on the
//! guard's desk: its shape, where it lies and where it is looked at from. What it says
//! is written by `panel.rs`.
//!
//! It isn't in the museum's file: it takes the light of what it lies on, corner by
//! corner, out of what Blender worked out for the desk.

use bytemuck::Zeroable;
use glam::{Vec2, Vec3, Vec4};

use crate::bounds::Bounds;
use crate::ending::half;
use crate::museum::Museum;
use crate::scene::{Shape, Shot, Told, CORNER};

/// Points across and down of its page, and how many of the first are the paper: the
/// rest is the shadow it throws on its right.
pub const PAGE: (usize, usize) = (704, 2816);
pub const PAPER: usize = 640;
/// Metres.
const WIDE: f32 = 0.066;
const LONG: f32 = 0.290;
const SHADE: f32 = 0.017;
/// Where the clock leaves it, from the middle of the desk's top (`desk.py`), and how
/// far it is turned.
const START: Vec2 = Vec2::new(-0.118, -0.005);
const TURN: f32 = -0.052;
/// The middle of the desk from the eye of who sits at it, as the round begins; and
/// how high its top is.
const DESK: Vec2 = Vec2::new(0.0, 0.980);
const TOP: f32 = 0.7507;
/// What tells the shaders that its corners say where they are on their sheet, and not
/// how much of the museum's other light they get: see `case.vert`.
pub const SHEETED: u32 = 2_097_152;
const MUSEUM: u32 = 1024;
const WORN: u32 = 512;

/// Where the middle of the desk's top is.
pub fn desk(museum: &Museum, like: &Shot) -> Vec3 {
    desk_of(museum.round_at(0.0, like).0.at)
}

/// The same, by from where the round begins to look.
fn desk_of(eye: Vec3) -> Vec3 {
    (eye.truncate() + DESK).extend(TOP)
}

/// Who reads it: how far from the middle of the desk, and through which lens.
const READS: Vec3 = Vec3::new(0.030, -0.520, 0.455);
const LENS: f32 = 40.0;

/// From where it is read, by from where the round begins to look: what is on the desk is seen
/// from as near as anything (`afar.rs`).
pub fn looked_from(eye: Vec3) -> (Vec3, f32) {
    (desk_of(eye) + READS, LENS)
}

/// How high the page of the crossword is, that is under its right side from where it leaves the
/// clock on.
const CROSSWORD: f32 = 0.0086;

/// How high it lies, from the clock to its end: over the crossword, a little wavy, and
/// its end looks up.
fn height(t: f32) -> f32 {
    let up = (t / 0.06).clamp(0.0, 1.0);
    let curl = ((t - 0.80) / 0.20).max(0.0).powf(1.7);
    let over = CROSSWORD + 0.0008;
    over * up * up * (3.0 - 2.0 * up) + 0.0014 + 0.0004 * (t * 19.0).sin() + 0.019 * curl
}

fn place(across: f32, t: f32, out: f32) -> Vec3 {
    let at = Vec2::from_angle(TURN).rotate(Vec2::new(across, -LONG * t)) + START;
    at.extend(height(t) + out)
}

/// Where the desk's light is known: each corner of what lies on it, looking up, and
/// how much of it falls there, as the file has it.
pub struct Lit(Vec<(Vec2, [u8; 8])>);

impl Lit {
    /// Out of all the corners there are, forty bytes each.
    pub fn of(points: &[u8], desk: Vec3) -> Self {
        let mut found = Vec::new();
        for corner in points.as_chunks::<{ CORNER as usize }>().0 {
            let [x, y, z] = [0, 4, 8].map(|k| {
                let four = [corner[k], corner[k + 1], corner[k + 2], corner[k + 3]];
                f32::from_le_bytes(four)
            });
            let off = Vec3::new(x, y, z) - desk;
            let up = i16::from_le_bytes([corner[16], corner[17]]);
            let near = off.x.abs() < 0.45 && off.y.abs() < 0.40 && (-0.002..0.014).contains(&off.z);
            if near && f32::from(up) > 0.93 * 32767.0 {
                let mut still = [0; 8];
                still.copy_from_slice(&corner[32..40]);
                found.push((off.truncate(), still));
            }
        }
        Self(found)
    }

    /// What falls round there on what is well lit. The nearest of them may be under a key or a
    /// letter, that throw no shade on a paper that lies over them: it would be a black stain.
    fn at(&self, at: Vec2) -> [u8; 8] {
        /// How far round, in metres, and which share of what there is there, the darkest, is
        /// left out.
        const ROUND: f32 = 0.030;
        const SHADED: f32 = 0.60;
        let away = |one: &&(Vec2, [u8; 8])| one.0.distance_squared(at);
        let near = self.0.iter().filter(|one| away(one) < ROUND * ROUND);
        let mut all: Vec<_> = near.map(|(_, still)| told(still)).collect();
        if all.is_empty() {
            let nearest = self.0.iter().min_by(|a, b| away(a).total_cmp(&away(b)));
            return nearest.map_or([0; 8], |(_, still)| *still);
        }
        all.sort_by(|a, b| {
            let bright = |light: &Vec4| light.truncate().element_sum();
            bright(a).total_cmp(&bright(b))
        });
        let lit = &all[(all.len() as f32 * SHADED) as usize..];
        let sum: Vec4 = lit.iter().sum();
        let mean = sum / lit.len().max(1) as f32;
        let mut still = [0; 8];
        for (two, value) in still.as_chunks_mut::<2>().0.iter_mut().zip(mean.to_array()) {
            *two = half(value).to_le_bytes();
        }
        still
    }
}

/// The four halves of what falls on a corner, as numbers.
fn told(still: &[u8; 8]) -> Vec4 {
    let whole = |two: [u8; 2]| {
        let bits = u16::from_le_bytes(two);
        let (power, rest) = (i32::from(bits >> 10 & 31), f32::from(bits & 1023) / 1024.0);
        match power {
            0 => rest * 2f32.powi(-14),
            _ => (1.0 + rest) * 2f32.powi(power - 15),
        }
    };
    let [red, green, blue, moon] = still.as_chunks::<2>().0 else {
        return Vec4::ZERO;
    };
    Vec4::new(whole(*red), whole(*green), whole(*blue), whole(*moon))
}

/// Its corners, the order they go in and its two shapes: the paper, and the shadow
/// it throws, that goes first in the file. `first`, how many corners and how many
/// places in the order there are already. They don't show until the test is over.
pub fn made(
    lit: &Lit,
    desk: Vec3,
    first: (u32, u32),
    sheet: u32,
) -> (Vec<u8>, Vec<u32>, [Shape; 2]) {
    const ROWS: usize = 72;
    let (mut corners, mut order) = (Vec::new(), Vec::new());
    let page = PAGE.0 as f32;
    let paper = PAPER as f32 / page;
    // Across: where on the desk and where on the page, from one side to the other.
    let shade: Vec<_> = (0..=6)
        .map(|k| {
            let share = k as f32 / 6.0;
            let across = WIDE / 2.0 - 0.002 + SHADE * share;
            (across, (PAPER as f32 + 4.0 + share * 56.0) / page, -0.0008)
        })
        .collect();
    let sheeted: Vec<_> = (0..=8)
        .map(|k| {
            let share = k as f32 / 8.0;
            (
                (share - 0.5) * WIDE,
                (0.5 / page).max(share * paper - 0.5 / page),
                0.0,
            )
        })
        .collect();
    let mut add = |row: &[(f32, f32, f32)], flags: u32| {
        let base = first.0 + (corners.len() / CORNER as usize) as u32;
        let begins = order.len() as u32;
        let mut bounds = Bounds::EMPTY;
        for down in 0..=ROWS {
            let t = down as f32 / ROWS as f32;
            for (across, on, out) in row {
                let at = place(*across, t, *out);
                let along = place(*across, t + 0.004, *out) - place(*across, t - 0.004, *out);
                let aside = Vec2::from_angle(TURN).extend(0.0);
                let normal = along.cross(aside).normalize_or(Vec3::Z);
                let normal = if normal.z < 0.0 { -normal } else { normal };
                bounds = bounds.with(at + desk);
                (at + desk)
                    .to_array()
                    .iter()
                    .for_each(|v| corners.extend(v.to_le_bytes()));
                let snorm = normal.to_array().map(|v| (v * 32767.0) as i16);
                snorm
                    .iter()
                    .chain(&[0])
                    .for_each(|v| corners.extend(v.to_le_bytes()));
                let unorm = [*on, t].map(|v| (v.clamp(0.0, 1.0) * 65535.0) as u16);
                unorm.iter().for_each(|v| corners.extend(v.to_le_bytes()));
                corners.extend([255, 255, 255, 255]);
                // Paper: it hardly shines, and not in one place.
                corners.extend([44, 44, 44, 222]);
                corners.extend(lit.at(at.truncate()));
            }
        }
        let wide = row.len() as u32;
        for down in 0..ROWS as u32 {
            for k in 0..wide - 1 {
                let a = base + down * wide + k;
                order.extend([a, a + wide, a + wide + 1, a, a + wide + 1, a + 1]);
            }
        }
        Shape {
            first: first.1 + begins,
            count: order.len() as u32 - begins,
            told: Told {
                sheet,
                // Only its colour is painted.
                maps: 2,
                kind: 0,
                flags: MUSEUM | SHEETED | flags,
                silver: [1.0, 0.0],
                ..Told::zeroed()
            },
            bounds,
            switch: 0,
            moves: None,
        }
    };
    let shapes = [add(&shade, WORN), add(&sheeted, 0)];
    (corners, order, shapes)
}

/// Whoever sits down again to read it: the strip on the left, and room on the right
/// for all the rest. `gone`, seconds since the end.
pub fn view(museum: &Museum, like: &Shot, gone: f32) -> Shot {
    let mut shot = museum.round_at(0.0, like).0;
    let desk = desk(museum, like);
    // The head goes down a little, and stays breathing.
    let near = 1.0 - (-gone * 1.1).exp();
    let breath = (gone * 1.65).sin();
    shot.at = desk
        + READS
        + Vec3::new(
            0.0008 * (gone * 0.83).sin(),
            0.020 * near,
            0.0012 * breath - 0.035 * near,
        );
    shot.target = desk + Vec3::new(READS.x, -0.150, 0.0);
    (shot.focus, shot.lens, shot.roll) = (shot.target, LENS, 0.0);
    // The torch is on the desk, off: there is the lamp.
    (shot.torch_at, shot.torch_to) = (shot.at + Vec3::new(0.3, 0.0, 0.2), shot.target);
    shot.watts = 0.0;
    // Nothing of what happens in the round, but the radio is on.
    shot.time = (1.0 + gone).min(20.0);
    // Out of the dark: stops under what an eye there sees.
    shot.exposure -= 9.0 * (1.0 - (gone / 1.1).clamp(0.0, 1.0)).powi(2);
    shot
}

#[cfg(test)]
mod tests {
    use super::*;

    fn lit() -> Lit {
        Lit(vec![(Vec2::ZERO, [1; 8]), (Vec2::new(0.0, -0.3), [2; 8])])
    }

    #[test]
    fn it_lies_on_the_desk_and_takes_its_light() {
        let desk = Vec3::new(1.0, 2.0, TOP);
        let (corners, order, [shade, paper]) = made(&lit(), desk, (100, 30), 4);
        let many = (corners.len() / CORNER as usize) as u32;
        assert!(order.iter().all(|n| (100..100 + many).contains(n)));
        assert_eq!((shade.first, paper.first), (30, 30 + shade.count));
        assert_eq!(order.len() as u32, shade.count + paper.count);
        // Over the leather, and not over the edge of the desk.
        for shape in [&shade, &paper] {
            let (low, high) = (shape.bounds.low - desk, shape.bounds.high - desk);
            assert!(low.z > 0.0 && high.z < 0.035 && low.y > -0.37 && high.y < 0.01);
        }
        assert_eq!(corners[32..40], [1; 8]);
        assert_eq!(corners[corners.len() - 8..], [2; 8]);
    }

    /// What is dark under a key or a letter doesn't stain it, and it never goes into the page
    /// that is under it.
    #[test]
    fn it_has_no_stains_and_lies_over_the_crossword() {
        let one = |light: f32| {
            let two = half(light).to_le_bytes();
            [two[0], two[1], two[0], two[1], two[0], two[1], 0, 0]
        };
        let all = (0..900).map(|n| {
            let at = Vec2::new((n % 30) as f32, (n / 30) as f32) * 0.004 - 0.06;
            (at, one(if n % 3 == 0 { 0.001 } else { 0.5 }))
        });
        let lit = Lit(all.collect());
        for n in 0..40 {
            let there = Vec2::new(n as f32 * 0.002 - 0.04, 0.01);
            let light = told(&lit.at(there));
            assert!((light.x - 0.5).abs() < 0.01, "{light} at {there}");
        }
        // The clock is over its first twentieth.
        for n in 1..=20 {
            let t = 0.05 * n as f32;
            assert!(height(t) > CROSSWORD + 0.0005, "{t}: {}", height(t));
        }
    }

    /// Whatever the triangles, they all look up: seen from under it isn't there.
    #[test]
    fn its_triangles_look_up() {
        let (corners, order, _) = made(&lit(), Vec3::ZERO, (0, 0), 4);
        let at = |n: u32| {
            let start = n as usize * CORNER as usize;
            let v = [0, 4, 8].map(|k| {
                let four = corners[start + k..][..4].try_into().expect("four bytes");
                f32::from_le_bytes(four)
            });
            Vec3::from_array(v)
        };
        for three in order.as_chunks::<3>().0 {
            let [a, b, c] = three.map(at);
            assert!((b - a).cross(c - a).z > 0.0);
        }
    }
}
