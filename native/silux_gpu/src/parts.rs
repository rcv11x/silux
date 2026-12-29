//! Big shapes, in parts. One of the museum's is all the wood of a room, or its whole floor, and
//! as soon as a corner of it is in the picture all of it was drawn: twice from the eye, twice
//! more from the torch. Here each is cut in little ones, near things together, and what is out
//! of the picture isn't drawn. What is seen is the same.
//!
//! Where rays find the shades, the torch's map only says where there is light in the haze, and
//! for that there is a second order of the same corners, with no more detail than a pea has.

use std::collections::{HashMap, HashSet};
use std::ops::{Deref, Range};
use std::sync::Mutex;

use glam::{Mat4, Vec3, Vec4};

use crate::bounds::Bounds;
use crate::draw::NEAREST;
use crate::scene::{Shape, CORNER};
use crate::walls::{hidden, Wall};

/// Triangles to a part, and parts that are looked at together before one by one.
const EACH: usize = 128;
const TOGETHER: usize = 16;
/// Metres to a side of all that has a place of its own, from its middle, and how many times
/// it is halved to get to the blocks that what rays meet is made in: a metre each.
const WIDE: f32 = 128.0;
const HALVED: u32 = 7;
/// Metres to a side of what is made one corner in the order with less detail.
const PEA: f32 = 0.005;

/// A box by its middle: it is faster to tell on which side of something it is.
#[derive(Clone, Copy, Debug)]
struct Middle {
    at: Vec3,
    half: Vec3,
}

impl From<Bounds> for Middle {
    fn from(bounds: Bounds) -> Self {
        Self {
            at: (bounds.low + bounds.high) * 0.5,
            half: (bounds.high - bounds.low) * 0.5,
        }
    }
}

/// What is seen through something, by its four sides and what is behind it.
struct Sides([(Vec3, Vec3, f32); 5]);

impl Sides {
    /// With as much to spare as `Bounds::is_seen`.
    fn of(through: &Mat4) -> Self {
        let far = through.row(3);
        let (x, y) = (through.row(0), through.row(1));
        let ahead = far - Vec4::W * NEAREST;
        let sides = [x, -x, y, -y].map(|side| far * 1.01 - side);
        let [a, b, c, d] = sides;
        Self([a, b, c, d, ahead].map(|side| {
            let way = side.truncate();
            (way, way.abs(), side.w)
        }))
    }

    fn sees(&self, thing: &Middle) -> bool {
        let sides = &self.0;
        sides
            .iter()
            .all(|(way, wide, off)| way.dot(thing.at) + wide.dot(thing.half) + off >= 0.0)
    }
}

/// Some corners that go one after another: from which one, and how many.
type Run = (u32, u32);

/// The parts of a shape: a box for every `EACH` of its triangles, and one for every
/// `TOGETHER` of those.
struct Cut {
    each: Vec<Middle>,
    together: Vec<Bounds>,
    /// How many of its corners are in each block, one after another.
    blocks: Vec<(u32, u32)>,
    /// Of each of those in `together`, from where and how many there are in the order with less
    /// detail: nothing, if it hardly has less.
    coarse: Vec<Option<Run>>,
}

/// Those of every shape, in their order: nothing for what is small, or moves.
#[derive(Default)]
pub struct Parts(Vec<Option<Cut>>);

/// A shape as it is seen from somewhere: which of its corners, from the first and how many, or
/// all of them.
pub struct Shown<'a> {
    shape: &'a Shape,
    runs: Option<Vec<Run>>,
    /// The box all of that is in.
    pub within: Bounds,
}

impl Deref for Shown<'_> {
    type Target = Shape;

    fn deref(&self) -> &Shape {
        self.shape
    }
}

impl Shown<'_> {
    /// What there is to draw of it at that moment of the round.
    pub fn runs(&self, now: f32) -> impl Iterator<Item = Run> + '_ {
        let whole = match self.runs {
            Some(_) => None,
            None => Some((self.shape.first, self.shape.shown(now))),
        };
        self.runs.iter().flatten().copied().chain(whole)
    }
}

/// What to look through, and from where: see `walls::hidden`.
pub struct Look<'a> {
    pub through: &'a Mat4,
    pub walls: &'a [Wall],
    pub from: Vec3,
    pub over: Option<f32>,
    /// How much of what is seen a metre away can be somewhere else, in metres: nought, for
    /// everything to be as it is.
    pub loose: f32,
}

impl Parts {
    /// Cuts them, and puts the triangles of each in an order where those that are near go
    /// together. `order` is four bytes to each corner; with `coarse`, the one with less detail
    /// goes after it.
    pub fn made(shapes: &[Shape], points: &[u8], order: &mut Vec<u8>, coarse: bool) -> Self {
        let mut found: Vec<Option<(Cut, Vec<u8>)>> = shapes.iter().map(|_| None).collect();
        // The triangles of each, apart from those of the rest.
        let mut big: Vec<usize> = (0..shapes.len())
            .filter(|n| shapes.get(*n).is_some_and(can_be_cut))
            .collect();
        big.sort_by_key(|n| shapes.get(*n).map(|shape| shape.first));
        let (mut left, mut gone) = (order.as_mut_slice(), 0);
        let mut work = Vec::new();
        for n in big {
            let Some(shape) = shapes.get(n) else {
                continue;
            };
            let (first, long) = (shape.first as usize * 4, shape.count as usize * 4);
            // Two that share their corners: neither can be put in another order.
            let Some(rest) = first
                .checked_sub(gone)
                .and_then(|n| left.split_at_mut_checked(n))
            else {
                left = &mut [];
                continue;
            };
            let Some((own, rest)) = rest.1.split_at_mut_checked(long) else {
                left = &mut [];
                continue;
            };
            work.push((n, shape, own));
            (left, gone) = (rest, first + long);
        }
        // The biggest first, for all the threads to end at once.
        work.sort_by_key(|(_, shape, _)| shape.count);
        let (work, done) = (Mutex::new(work), Mutex::new(&mut found));
        let threads = std::thread::available_parallelism().map_or(1, |n| n.get().min(8));
        std::thread::scope(|scope| {
            for _ in 0..threads {
                scope.spawn(|| loop {
                    let next = work.lock().ok().and_then(|mut work| work.pop());
                    let Some((n, shape, own)) = next else {
                        break;
                    };
                    let sorts = shape.solid() && shape.can_be_coarser();
                    let cut = cut(own, points, (sorts, sorts && coarse));
                    if let Ok(mut done) = done.lock() {
                        if let Some(place) = done.get_mut(n) {
                            *place = cut;
                        }
                    }
                });
            }
        });
        // Until now, from the first of its own.
        let placed = found.into_iter().map(|cut| {
            let (mut cut, more) = cut?;
            let base = order.len() as u32 / 4;
            cut.coarse
                .iter_mut()
                .flatten()
                .for_each(|(first, _)| *first += base);
            order.extend(more);
            Some(cut)
        });
        Self(placed.collect())
    }

    /// The order with less detail, that began in one place, begins in another.
    pub fn moved(&mut self, from: u32, to: u32) {
        let cuts = self.0.iter_mut().flatten();
        for (first, _) in cuts.flat_map(|cut| cut.coarse.iter_mut().flatten()) {
            *first = *first - from + to;
        }
    }

    /// Which blocks of the museum the `n`th shape is in, and how many of its corners in each,
    /// one after another from its first: the same for every shape that is there.
    pub fn blocks(&self, n: usize, shape: &Shape) -> Vec<(u32, u32)> {
        match self.0.get(n).and_then(Option::as_ref) {
            Some(cut) => cut.blocks.clone(),
            None => vec![(block(code(&shape.bounds)), shape.count)],
        }
    }

    /// What of the `n`th shape is seen: nothing, if none of it is.
    pub fn seen<'a>(&self, n: usize, shape: &'a Shape, look: &Look) -> Option<Shown<'a>> {
        let Some(cut) = self.0.get(n).and_then(Option::as_ref) else {
            return Some(Shown {
                shape,
                runs: None,
                within: shape.bounds,
            });
        };
        let mut all = Bounds::EMPTY;
        let sides = Sides::of(look.through);
        let (mut runs, mut coarse) = (Vec::new(), Vec::new());
        let joined = |runs: &mut Vec<Run>, first: u32, count: u32| match runs.last_mut() {
            Some((from, many)) if *from + *many == first => *many += count,
            _ => runs.push((first, count)),
        };
        for (group, bounds) in cut.together.iter().enumerate() {
            if !sides.sees(&Middle::from(*bounds))
                || hidden(look.walls, look.from, look.over, bounds)
            {
                continue;
            }
            let away = look.from.distance(look.from.clamp(bounds.low, bounds.high));
            if let Some((first, count)) = cut.coarse.get(group).copied().flatten() {
                if away * look.loose >= PEA {
                    all = all.with(bounds.low).with(bounds.high);
                    joined(&mut coarse, first, count);
                    continue;
                }
            }
            let within = group * TOGETHER..((group + 1) * TOGETHER).min(cut.each.len());
            for (k, part) in within.clone().zip(cut.each.get(within).unwrap_or_default()) {
                if !sides.sees(part) {
                    continue;
                }
                let own = corners(k, shape.count);
                all = all.with(part.at - part.half).with(part.at + part.half);
                joined(&mut runs, shape.first + own.start, own.end - own.start);
            }
        }
        runs.append(&mut coarse);
        (!runs.is_empty()).then_some(Shown {
            shape,
            runs: Some(runs),
            within: all,
        })
    }
}

/// Whether it stays where it is, all of it, and there is enough of it.
fn can_be_cut(shape: &Shape) -> bool {
    let all = shape.moves.is_none() && !shape.flock() && !shape.typed();
    all && shape.count as usize >= EACH * 3 * 2
}

/// Which of the corners of a shape are of its `k`th part.
fn corners(k: usize, count: u32) -> Range<u32> {
    let from = (k * EACH * 3) as u32;
    from..(from + EACH as u32 * 3).min(count)
}

fn place(which: &[u8; 4], points: &[u8]) -> Option<Vec3> {
    let at = u32::from_le_bytes(*which) as usize * CORNER as usize;
    let three = points.get(at..at + 12)?.as_chunks::<4>().0;
    let along = |n: usize| three.get(n).copied().map(f32::from_le_bytes);
    Some(Vec3::new(along(0)?, along(1)?, along(2)?))
}

fn box_of(triangle: &[u8; 12], points: &[u8]) -> Option<Bounds> {
    let mut found = Bounds::EMPTY;
    for which in triangle.as_chunks::<4>().0 {
        found = found.with(place(which, points)?);
    }
    Some(found)
}

/// Sixteen bits with two more between each and the next.
fn apart(n: u32) -> u64 {
    let mut n = u64::from(n & 0xffff);
    for (by, keep) in [
        (16, 0x001f_0000_ff00_00ff),
        (8, 0x100f_00f0_0f00_f00f),
        (4, 0x10c3_0c30_c30c_30c3),
        (2, 0x1249_2492_4924_9249),
    ] {
        n = (n | n << by) & keep;
    }
    n
}

/// Where the middle of something is, as one number: what is near has numbers that are near
/// (Morton, 1966), and the first bits say which block it is in.
fn code(thing: &Bounds) -> u64 {
    let at = ((thing.low + thing.high) * 0.5 / WIDE + 0.5) * 65536.0;
    let at = at.clamp(Vec3::ZERO, Vec3::splat(65535.0)).as_uvec3();
    let [x, y, z] = at.to_array().map(apart);
    x | y << 1 | z << 2
}

fn block(code: u64) -> u32 {
    (code >> (3 * (16 - HALVED))) as u32
}

/// The same triangles with less detail, by groups as big as those in `together`: each corner is
/// the first one there was in its cell, and what is left with no size isn't there.
fn coarser(all: &[[u8; 12]], points: &[u8]) -> Option<(Vec<Option<Run>>, Vec<u8>)> {
    let mut cells: HashMap<[i32; 3], [u8; 4]> = HashMap::new();
    let (mut found, mut order) = (Vec::new(), Vec::new());
    let mut there: HashSet<[[u8; 4]; 3]> = HashSet::new();
    for some in all.chunks(EACH * TOGETHER) {
        let first = order.len();
        there.clear();
        for one in some {
            let mut now = [[0; 4]; 3];
            for (now, which) in now.iter_mut().zip(one.as_chunks::<4>().0) {
                let cell = (place(which, points)? / PEA).floor().as_ivec3().to_array();
                *now = *cells.entry(cell).or_insert(*which);
            }
            let [a, b, c] = now;
            let mut same = now;
            same.sort_unstable();
            if a != b && b != c && a != c && there.insert(same) {
                order.extend(now.as_flattened());
            }
        }
        if order.len() - first > some.len() * 12 * 3 / 4 {
            order.truncate(first);
            found.push(None);
        } else {
            found.push(Some((first as u32 / 4, (order.len() - first) as u32 / 4)));
        }
    }
    Some((found, order))
}

/// The parts of one, by its triangles, and its order with less detail: `sorts` says that they
/// can go in any order, and `coarse`, whether it is wanted. Nothing, if it has corners that
/// aren't there.
fn cut(own: &mut [u8], points: &[u8], (sorts, coarse): (bool, bool)) -> Option<(Cut, Vec<u8>)> {
    let all = own.as_chunks_mut::<12>().0;
    let mut blocks: Vec<(u32, u32)> = Vec::new();
    if sorts {
        let places: Option<Vec<(u64, u32)>> = (0..)
            .zip(all.iter())
            .map(|(n, one)| Some((code(&box_of(one, points)?), n)))
            .collect();
        let mut places = places?;
        places.sort_unstable();
        let sorted: Vec<[u8; 12]> = places
            .iter()
            .filter_map(|(_, n)| all.get(*n as usize).copied())
            .collect();
        all.copy_from_slice(&sorted);
        for (code, _) in &places {
            match blocks.last_mut() {
                Some((last, many)) if *last == block(*code) => *many += 3,
                _ => blocks.push((block(*code), 3)),
            }
        }
    } else {
        let whole = all.iter().try_fold(Bounds::EMPTY, |all, one| {
            let one = box_of(one, points)?;
            Some(all.with(one.low).with(one.high))
        });
        blocks.push((block(code(&whole?)), all.len() as u32 * 3));
    }
    let mut each = Vec::with_capacity(all.len() / EACH + 1);
    for some in all.chunks(EACH) {
        let mut found = Bounds::EMPTY;
        for one in some {
            let one = box_of(one, points)?;
            found = found.with(one.low).with(one.high);
        }
        each.push(found);
    }
    let together = each.chunks(TOGETHER).map(|some| {
        some.iter()
            .fold(Bounds::EMPTY, |all, one| all.with(one.low).with(one.high))
    });
    let (coarse, more) = if coarse {
        coarser(all, points)?
    } else {
        Default::default()
    };
    let cut = Cut {
        together: together.collect(),
        each: each.into_iter().map(Middle::from).collect(),
        blocks,
        coarse,
    };
    Some((cut, more))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::draw::from_a_lamp;
    use crate::scene::Told;
    use bytemuck::Zeroable;

    /// So many little triangles by chance in a box of twenty metres.
    fn scattered(many: usize) -> (Vec<Shape>, Vec<u8>, Vec<u8>) {
        let mut seed = 7u32;
        let mut chance = || {
            seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            (seed >> 8) as f32 / 16_777_216.0
        };
        let (mut points, mut order) = (Vec::new(), Vec::new());
        for n in 0..many as u32 {
            let at = Vec3::new(chance(), chance(), chance()) * 20.0 - 10.0;
            for k in 0..3 {
                let corner = at + Vec3::new(chance(), chance(), chance()) * 0.05;
                points.extend(corner.to_array().iter().flat_map(|v| v.to_le_bytes()));
                points.extend([0; CORNER as usize - 12]);
                order.extend((n * 3 + k).to_le_bytes());
            }
        }
        (vec![shape(many)], points, order)
    }

    fn shape(many: usize) -> Shape {
        Shape {
            first: 0,
            count: many as u32 * 3,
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

    fn view() -> Mat4 {
        from_a_lamp(60.0, Vec3::new(1.0, 2.0, 0.5), Vec3::X * 9.0)
    }

    fn look(through: &Mat4) -> Look<'_> {
        Look {
            through,
            walls: &[],
            from: Vec3::ZERO,
            over: None,
            loose: 0.0,
        }
    }

    /// Cut or not, all that is in the picture is drawn, and once; and much less than all.
    #[test]
    fn nothing_that_is_seen_is_left_out() {
        let (shapes, points, mut order) = scattered(20_000);
        let before = order.clone();
        let parts = Parts::made(&shapes, &points, &mut order, false);
        let [was, is] = [before, order.clone()].map(|all| {
            let mut all = all.as_chunks::<12>().0.to_vec();
            all.sort_unstable();
            all
        });
        assert_eq!(was, is);
        let through = view();
        let shown = parts.seen(0, &shapes[0], &look(&through)).unwrap();
        let mut drawn = vec![0; 20_000];
        for (first, many) in shown.runs(0.0) {
            assert!(first % 3 == 0 && many % 3 == 0 && many > 0);
            for n in first / 3..(first + many) / 3 {
                drawn[n as usize] += 1;
            }
        }
        for (one, times) in order.as_chunks::<12>().0.iter().zip(&drawn) {
            let own = box_of(one, &points).unwrap();
            assert!(*times == 1 || (*times == 0 && !own.is_seen(&through)));
            let all = shown.within;
            let inside = all.low.cmple(own.low).all() && all.high.cmpge(own.high).all();
            assert!(*times == 0 || inside);
        }
        let much = drawn.iter().sum::<i32>();
        assert!((1000..9000).contains(&much), "{much}");
    }

    /// Each block has what is in it and nothing else, and there is all of it in some.
    #[test]
    fn blocks_have_all_there_is() {
        let (shapes, points, mut order) = scattered(5000);
        let parts = Parts::made(&shapes, &points, &mut order, false);
        let blocks = parts.blocks(0, &shapes[0]);
        let mut left = order.as_chunks::<12>().0.iter();
        for (which, corners) in &blocks {
            for one in left.by_ref().take(*corners as usize / 3) {
                assert_eq!(block(code(&box_of(one, &points).unwrap())), *which);
            }
        }
        assert!(left.next().is_none() && blocks.len() > 3000);
        let mut each: Vec<_> = blocks.iter().map(|(which, _)| which).collect();
        each.dedup();
        assert_eq!(each.len(), blocks.len());
    }

    /// A floor of squares of a millimetre: by one's feet it is as it was, and from far there is
    /// much less of it, that takes up the same.
    #[test]
    fn what_is_far_has_less_detail_only_where_it_is_told() {
        const SIDE: u32 = 300;
        let (mut points, mut order) = (Vec::new(), Vec::new());
        for n in 0..(SIDE + 1) * (SIDE + 1) {
            let (x, y) = (n % (SIDE + 1), n / (SIDE + 1));
            let at = Vec3::new(x as f32, y as f32, 0.0) * 0.001 + Vec3::new(4.0, 0.0, 0.0);
            points.extend(at.to_array().iter().flat_map(|v| v.to_le_bytes()));
            points.extend([0; CORNER as usize - 12]);
        }
        for n in 0..SIDE * SIDE {
            let a = n / SIDE * (SIDE + 1) + n % SIDE;
            let two = [a, a + 1, a + SIDE + 2, a, a + SIDE + 2, a + SIDE + 1];
            order.extend(two.iter().flat_map(|which| which.to_le_bytes()));
        }
        let shapes = [shape((SIDE * SIDE * 2) as usize)];
        let parts = Parts::made(&shapes, &points, &mut order, true);
        let through = from_a_lamp(60.0, Vec3::new(2.0, 0.1, 1.0), Vec3::new(4.1, 0.1, 0.0));
        let area = |loose: f32| -> (u32, f32) {
            let look = Look {
                loose,
                ..look(&through)
            };
            let shown = parts.seen(0, &shapes[0], &look).unwrap();
            shown
                .runs(0.0)
                .fold((0, 0.0), |(many, area), (first, count)| {
                    let own = &order[first as usize * 4..(first + count) as usize * 4];
                    let own = own.as_chunks::<12>().0.iter().map(|three| {
                        let [a, b, c] =
                            std::array::from_fn(|k| place(&three.as_chunks::<4>().0[k], &points));
                        let (a, b, c) = (a.unwrap(), b.unwrap(), c.unwrap());
                        (b - a).cross(c - a).z / 2.0
                    });
                    (many + count / 3, area + own.sum::<f32>())
                })
        };
        let (whole, all) = area(0.0);
        assert_eq!(whole, SIDE * SIDE * 2);
        assert_eq!(area(0.001).0, whole);
        let (less, same) = area(0.01);
        assert!(less < whole / 15, "{less} of {whole}");
        assert!((same / all - 1.0).abs() < 0.03, "{same} and {all}");
    }

    /// What is all behind is not drawn at all, and what is small or moves is drawn whole.
    #[test]
    fn what_is_small_is_not_cut() {
        let (shapes, points, mut order) = scattered(3 * EACH);
        let parts = Parts::made(&shapes, &points, &mut order, false);
        let away = view() * Mat4::from_translation(Vec3::X * -90.0);
        assert!(parts.seen(0, &shapes[0], &look(&away)).is_none());
        let (shapes, points, mut order) = scattered(EACH);
        let parts = Parts::made(&shapes, &points, &mut order, false);
        let shown = parts.seen(0, &shapes[0], &look(&away)).unwrap();
        assert_eq!(shown.runs(0.0).collect::<Vec<_>>(), [(0, EACH as u32 * 3)]);
    }

    #[test]
    fn the_bits_of_a_number_go_apart() {
        assert_eq!(apart(0b1011), 0b001_000_001_001);
        assert_eq!(apart(0xffff).count_ones(), 16);
        assert_eq!(apart(0xffff) & (apart(0xffff) << 1), 0);
        assert_eq!(apart(0xffff) & (apart(0xffff) << 2), 0);
    }
}
