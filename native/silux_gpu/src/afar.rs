//! Less detail in what a test only sees from far, for the lightest level: corners that,
//! from wherever the guard goes by, fall in the same point of the screen are made one, and
//! the triangles that are left with no size aren't there any more. What is seen from near
//! keeps all it has. Whoever walks free gets as near as they like to anything, so only a
//! test does it.

use std::collections::HashMap;
use std::hash::{BuildHasherDefault, Hasher};

use glam::Vec3;

use crate::gpu::Error;
use crate::scene::{Shape, CORNER};

/// How much of a point of the screen what is joined can be apart: under one, no edge moves
/// as much as a point.
const SHARE: f32 = 0.99;
/// Metres from one place of the round to the next one that is looked from, and the least
/// anything is counted as far.
const STEP: f32 = 0.35;
const NEAREST: f32 = 0.30;

/// The numbers of a place in the space, mixed: the ones the library has are made for what
/// comes from strangers, and take four times as long.
#[derive(Default)]
struct Mixed(u64);

impl Hasher for Mixed {
    fn finish(&self) -> u64 {
        self.0
    }

    fn write(&mut self, bytes: &[u8]) {
        for byte in bytes {
            self.write_u64(u64::from(*byte));
        }
    }

    fn write_u64(&mut self, value: u64) {
        self.0 = (self.0.rotate_left(5) ^ value).wrapping_mul(0x517c_c1b7_2722_0a95);
    }

    fn write_i32(&mut self, value: i32) {
        self.write_u64(u64::from(value as u32));
    }

    fn write_u32(&mut self, value: u32) {
        self.write_u64(u64::from(value));
    }
}

/// What two corners have to share to be made one: how big their cell is, as a power of two,
/// and which one it is; more or less which way they look; their colour, roughly; and how much
/// light falls on them.
type Cell = (i32, [i32; 3], u32, u32, [u32; 2]);

/// From where the round looks, and how much of a radian a point of its screen is.
pub struct Looks {
    pub from: Vec<Vec3>,
    pub point: f32,
}

impl Looks {
    /// Out of all of its pictures: where each looks from, and through which lens, in
    /// millimetres. `wide`, how many points across it has.
    pub fn of(pictures: impl Iterator<Item = (Vec3, f32)>, wide: u32) -> Self {
        let (mut from, mut lens): (Vec<Vec3>, f32) = (Vec::new(), 1.0);
        for (at, longest) in pictures {
            lens = lens.max(longest);
            if from.last().is_none_or(|last| last.distance(at) > STEP) {
                from.push(at);
            }
        }
        Self {
            from,
            point: 36.0 / lens / wide.max(1) as f32,
        }
    }

    /// How big what isn't told apart there is, as a power of two.
    fn cell(&self, at: Vec3) -> i32 {
        let near = self.from.iter().map(|from| from.distance_squared(at));
        let far = near.fold(f32::INFINITY, f32::min).sqrt() - STEP;
        (far.max(NEAREST) * self.point * SHARE).log2().floor() as i32
    }
}

fn number(corner: &[u8], from: usize) -> Option<u32> {
    let four = corner.get(from..from + 4)?;
    Some(u32::from_le_bytes(four.try_into().ok()?))
}

/// How bright the light that is always there and the one that comes on are at a corner, in steps
/// of half an octave: under a thousandth, all is as dark. In the shade of an edge and out of it,
/// a hair apart, one of them can't be the other: it would darken the whole of a triangle.
fn light_of(corner: &[u8]) -> Option<[u32; 2]> {
    // The bits of a half go up as it does, with 1024 of them to each octave.
    let still = corner.get(32..38)?.as_chunks::<2>().0.iter();
    let still = still.map(|two| u32::from(u16::from_le_bytes(*two) & 0x7fff));
    // Three numbers of nine bits, and what to raise two to for all of them: `shared_light`.
    let shared = number(corner, 20)?;
    let most = [0, 9, 18].map(|by| shared >> by & 511).into_iter().max()?;
    let top = most.checked_ilog2().unwrap_or(0);
    let half = (most << 1 >> top) & 1;
    let later = (top + (shared >> 27)) * 2 + half;
    Some([still.max()?.max(5 << 10) >> 9, later.max(14 * 2)])
}

fn place_of(corner: &[u8]) -> Option<Vec3> {
    let along = |k: usize| number(corner, k * 4).map(f32::from_bits);
    Some(Vec3::new(along(0)?, along(1)?, along(2)?))
}

/// How big the cell of each corner is. Each has to be told how far it is from all of the round,
/// and there are over twenty million: that is most of what this takes, and for every thread.
fn sizes(all: &[[u8; CORNER as usize]], looks: &Looks) -> Vec<i32> {
    let threads = std::thread::available_parallelism().map_or(1, usize::from);
    let each = all.len().div_ceil(threads).max(1);
    let mut sizes = vec![0; all.len()];
    std::thread::scope(|scope| {
        for (some, sizes) in all.chunks(each).zip(sizes.chunks_mut(each)) {
            scope.spawn(move || {
                for (corner, size) in some.iter().zip(sizes) {
                    *size = place_of(corner).map_or(0, |at| looks.cell(at));
                }
            });
        }
    });
    sizes
}

fn cell_of(corner: &[u8], size: i32) -> Option<Cell> {
    let place = (place_of(corner)? / (size as f32).exp2()).floor();
    // Three numbers of sixteen bits: five steps to each, from one side to the other.
    let way = corner.get(12..18)?.as_chunks::<2>().0.iter();
    let way = way.fold(0, |all, two| {
        let step = f32::from(i16::from_le_bytes(*two)) / 32767.0 * 2.0;
        all * 8 + (step.round() + 2.0) as u32
    });
    // Two bits of each of its colours, and two of how rough it is.
    let colour = number(corner, 24)? & 0x00c0_c0c0 | (number(corner, 28)? >> 6 & 0x0300_0000);
    let light = light_of(corner)?;
    Some((size, place.as_ivec3().to_array(), way, colour, light))
}

/// Leaves only the detail that is seen: `points`, forty bytes to a corner, and `order`,
/// which of them each triangle is of. The shapes end up with their own again.
pub fn coarser(
    shapes: &mut [Shape],
    points: &mut Vec<u8>,
    order: &mut Vec<u32>,
    looks: &Looks,
) -> Result<(), Error> {
    const LACKS: &str = "a shape has corners it lacks";
    let all = points.as_chunks::<{ CORNER as usize }>().0;
    let sizes = sizes(all, looks);
    let (mut kept, mut left) = (Vec::with_capacity(points.len()), Vec::new());
    left.reserve(order.len());
    // Which of the corners that are kept each one is, once it is known, and nought before.
    let mut new = vec![0u32; all.len()];
    let mut cells: HashMap<Cell, u32, BuildHasherDefault<Mixed>> = HashMap::default();
    for shape in shapes {
        let (first, count) = (shape.first as usize, shape.count as usize);
        let own = order.get(first..first + count).ok_or(LACKS)?;
        shape.first = left.len() as u32;
        cells.clear();
        let joins = shape.can_be_coarser();
        let begins = kept.len() as u32 / CORNER;
        for three in own.as_chunks::<3>().0 {
            let mut now = [0; 3];
            for (which, now) in three.iter().zip(&mut now) {
                let known = new.get_mut(*which as usize).ok_or(LACKS)?;
                // Of another shape, it is another corner here.
                if *known <= begins {
                    let corner = all.get(*which as usize).ok_or(LACKS)?;
                    let size = *sizes.get(*which as usize).ok_or(LACKS)?;
                    let next = kept.len() as u32 / CORNER + 1;
                    let same = if joins {
                        *cells
                            .entry(cell_of(corner, size).ok_or(LACKS)?)
                            .or_insert(next)
                    } else {
                        next
                    };
                    if same == next {
                        kept.extend_from_slice(corner);
                    }
                    *known = same;
                }
                *now = *known - 1;
            }
            let [a, b, c] = now;
            if !joins || (a != b && b != c && a != c) {
                left.extend(now);
            }
        }
        shape.count = left.len() as u32 - shape.first;
    }
    kept.shrink_to_fit();
    (*points, *order) = (kept, left);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::bounds::Bounds;
    use crate::scene::Told;
    use bytemuck::Zeroable;

    fn corner(at: Vec3, up: bool) -> Vec<u8> {
        let mut made: Vec<u8> = at.to_array().iter().flat_map(|v| v.to_le_bytes()).collect();
        let way: [i16; 4] = if up {
            [0, 0, 32767, 0]
        } else {
            [32767, 0, 0, 0]
        };
        made.extend(way.iter().flat_map(|v| v.to_le_bytes()));
        made.extend([0; 4]);
        made.extend([200, 100, 50, 255, 10, 10, 10, 128]);
        made.extend([0; 8]);
        made
    }

    /// A square metre of floor by there, in so many squares a side.
    fn floor(at: Vec3, side: u32, points: &mut Vec<u8>, order: &mut Vec<u32>) -> Shape {
        let (base, first) = (points.len() as u32 / CORNER, order.len() as u32);
        for n in 0..(side + 1) * (side + 1) {
            let (x, y) = (n % (side + 1), n / (side + 1));
            let aside = Vec3::new(x as f32, y as f32, 0.0) / side as f32;
            points.extend(corner(at + aside, true));
        }
        for n in 0..side * side {
            let a = base + n / side * (side + 1) + n % side;
            order.extend([a, a + 1, a + side + 2, a, a + side + 2, a + side + 1]);
        }
        Shape {
            first,
            count: order.len() as u32 - first,
            told: Told {
                kind: 1,
                flags: 1024,
                ..Told::zeroed()
            },
            bounds: Bounds::EMPTY,
            switch: 0,
            moves: None,
        }
    }

    fn area(shape: &Shape, points: &[u8], order: &[u32]) -> f32 {
        let at = |which: u32| {
            let corner = &points[(which * CORNER) as usize..];
            let along = |k: usize| f32::from_bits(number(corner, k * 4).unwrap());
            Vec3::new(along(0), along(1), along(2))
        };
        let own = &order[shape.first as usize..(shape.first + shape.count) as usize];
        own.as_chunks::<3>()
            .0
            .iter()
            .map(|[a, b, c]| (at(*b) - at(*a)).cross(at(*c) - at(*a)).length() / 2.0)
            .sum()
    }

    /// The same floor, thinner than anybody can tell: by one's feet it stays as it is, and
    /// far away there is much less of it and it takes up the same.
    #[test]
    fn only_what_is_far_loses_detail() {
        let (mut points, mut order) = (Vec::new(), Vec::new());
        let looks = Looks::of(
            [(Vec3::ZERO, 26.0), (Vec3::X * 0.1, 40.0)].into_iter(),
            1920,
        );
        assert_eq!(looks.from.len(), 1);
        let near = floor(Vec3::new(0.2, 0.2, 0.0), 500, &mut points, &mut order);
        let far = floor(Vec3::new(20.0, 0.0, 0.0), 500, &mut points, &mut order);
        let mut shapes = [near, far];
        coarser(&mut shapes, &mut points, &mut order, &looks).unwrap();
        assert_eq!(shapes[0].count, 500 * 500 * 6);
        assert!(shapes[1].count < 500 * 500 * 6 / 2, "{}", shapes[1].count);
        for shape in &shapes {
            let much = area(shape, &points, &order);
            assert!((much - 1.0).abs() < 0.02, "{much}");
        }
        // None is left that no triangle has.
        let mut used: Vec<u32> = order.clone();
        used.sort_unstable();
        used.dedup();
        assert_eq!(used.len(), points.len() / CORNER as usize);
    }

    /// A corner in the shade and another out of it, a hair apart, stay two, of either light; and
    /// with hardly any more, they are one.
    #[test]
    fn the_shade_of_an_edge_does_not_get_out_of_it() {
        let looks = Looks::of([(Vec3::X * 90.0, 26.0)].into_iter(), 1920);
        let lit = |still: u16, later: u32| {
            let mut made = corner(Vec3::splat(0.0001), true);
            made[32..34].copy_from_slice(&still.to_le_bytes());
            made[20..24].copy_from_slice(&later.to_le_bytes());
            cell_of(&made, looks.cell(Vec3::ZERO)).unwrap()
        };
        // Halves: 0.02, 0.021 and 0.2. And 300 / 1024, 310 / 1024 and 40 / 1024.
        assert_ne!(lit(0x251f, 0), lit(0x3266, 0));
        assert_eq!(lit(0x251f, 0), lit(0x2560, 0));
        let later = |much: u32| lit(0x3266, much << 9 | 14 << 27);
        assert_ne!(later(300), later(40));
        assert_eq!(later(300), later(310));
        // So little that nobody sees it is as dark as none.
        assert_eq!(lit(0, 0), lit(0x1000, 1 | 14 << 27));
    }

    /// The two sides of an edge look different ways, and stay two; and what two shapes
    /// share is of each.
    #[test]
    fn what_is_not_the_same_is_not_joined() {
        let looks = Looks::of([(Vec3::X * 90.0, 26.0)].into_iter(), 1920);
        let (one, other) = (corner(Vec3::ZERO, true), corner(Vec3::ZERO, false));
        let size = looks.cell(Vec3::ZERO);
        assert_ne!(cell_of(&one, size), cell_of(&other, size));
        let beside = corner(Vec3::splat(0.0001), true);
        assert_eq!(cell_of(&one, size), cell_of(&beside, size));
        let (mut points, mut order) = (Vec::new(), Vec::new());
        let shape = floor(Vec3::ZERO, 1, &mut points, &mut order);
        let again = Shape {
            first: 0,
            ..floor(Vec3::ZERO, 1, &mut points.clone(), &mut order.clone())
        };
        let mut shapes = [shape, again];
        coarser(&mut shapes, &mut points, &mut order, &looks).unwrap();
        assert_eq!((order.len(), points.len()), (12, 8 * CORNER as usize));
        assert_eq!(shapes.map(|shape| shape.first), [0, 6]);
    }
}
