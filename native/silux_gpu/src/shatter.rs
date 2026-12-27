//! How the glass of the last case breaks: one blow, on the pane before whoever looks, and
//! from it cracks that branch and run, faster and faster, over that pane, then over the ones
//! beside it, the bell round the S and the one behind. The pieces that fly are the ones those
//! cracks draw, all of them and no other: a few big ones, many that aren't, and dust.
//!
//! Each flies by a sum of its own (`ending.rs`), so when time goes back every one of them
//! fits in its place. A few fall on the water, and two go by right before one's eyes.

use std::f32::consts::{FRAC_PI_2, PI, TAU};

use glam::{Vec2, Vec3};

use crate::debris::{Heap, CRACK, SPLINTER};
use crate::ending::{
    fallen, since, stands, Chance, Flight, How, Look, Pile, BROKEN, CASE, CRACKS, G, HALF, HEART,
    HIGH, LOW, MENDED, PIECES, TURN, TURNS, WATER,
};
use crate::slip::SHEETED;

/// As many corners as the biggest piece can have.
pub const MOST: usize = 14;
/// How thick the glass of the case and that of the bell are, in metres.
const THICK: (f32, f32) = (0.0060, 0.0036);
/// `glass.frag` counts how far from its edge each point of a piece is in these.
const GROUND: f32 = 0.030;
/// Where a crack that leaves the blow may turn a little, in metres from it.
const TURNS_AT: [f32; 15] = [
    0.0, 0.045, 0.10, 0.17, 0.26, 0.37, 0.50, 0.66, 0.85, 1.08, 1.36, 1.70, 2.10, 2.60, 3.20,
];
/// The bell (`last_valve.py`): where it stands, how wide it is, how high it is straight and
/// how tall its round top.
const BELL: (f32, f32, f32, f32) = (1.739 + 0.125, 0.3744, 0.883, 0.3444);

/// What is left of a pane: its pieces, each as its corners in order; and the cracks between
/// them, each from one place to another, with when it gets to both, from nought to one.
pub struct Broken {
    pub pieces: Vec<Vec<Vec2>>,
    pub cracks: Vec<[(Vec2, f32); 2]>,
}

/// Where a crack is that far from the blow, out of the places it turns at.
fn along(crack: &[Vec2], far: f32) -> Vec2 {
    let next = TURNS_AT.iter().position(|turn| far < *turn);
    let next = next.unwrap_or(TURNS_AT.len() - 1).max(1);
    let (low, high) = (TURNS_AT[next - 1], TURNS_AT[next]);
    let share = ((far - low) / (high - low)).clamp(0.0, 1.0);
    crack[next - 1].lerp(crack[next], share)
}

/// From one distance to another along it, both of them and where it turns in between.
fn stretch(crack: &[Vec2], low: f32, high: f32) -> Vec<Vec2> {
    let turns = TURNS_AT.iter().zip(crack);
    let between = turns.filter(|(far, _)| (low + 1e-3..high - 1e-3).contains(*far));
    let mut found = vec![along(crack, low)];
    found.extend(between.map(|(_, at)| *at));
    found.push(along(crack, high));
    found
}

/// How a pane as big as that breaks from where it is hit, between those two moments.
pub fn broken(half: Vec2, hit: Vec2, (from, to): (f32, f32), chance: &mut Chance) -> Broken {
    let count = 11 + (chance.next() * 4.0) as usize;
    let gap = TAU / count as f32;
    // The ones that leave the blow, each a little aside from where it was going.
    let spokes: Vec<Vec<Vec2>> = (0..count)
        .map(|k| {
            let angle = (k as f32 + chance.from(-0.34, 0.34)) * gap;
            let mut off = 0.0f32;
            let turns = TURNS_AT.iter();
            turns
                .map(|far| {
                    off = (off + chance.from(-0.11, 0.11) * gap).clamp(-0.15 * gap, 0.15 * gap);
                    hit + Vec2::from_angle(angle + off) * far
                })
                .collect()
        })
        .collect();
    let corners = [(1.0, 1.0), (1.0, -1.0), (-1.0, 1.0), (-1.0, -1.0)];
    let corners = corners.map(|(x, y)| (Vec2::new(x, y) * half).distance(hit));
    let reach = corners.into_iter().fold(0.0, f32::max);
    let long = to - from;
    let when = |far: f32| from + long * (far / reach).min(1.0) * 0.86;
    let mut found = Broken {
        pieces: Vec::new(),
        cracks: Vec::new(),
    };
    for spoke in &spokes {
        for (n, two) in spoke.windows(2).enumerate() {
            let ends = [(two[0], when(TURNS_AT[n])), (two[1], when(TURNS_AT[n + 1]))];
            found.cracks.extend(inside(ends, half));
        }
    }
    for k in 0..count {
        let (one, other) = (&spokes[k], &spokes[(k + 1) % count]);
        // Between two of them it gives way too, across: where it wants, and in no ring. Some
        // stretches hold, and leave a long knife.
        let (mut a, mut b) = (chance.from(0.030, 0.10), 0.0);
        b += a * chance.from(0.8, 1.25);
        let mut before: Option<(f32, f32, (Vec2, f32))> = None;
        loop {
            let (left, right) = (along(one, a), along(other, b));
            let out = ((left + right) / 2.0 - hit).normalize_or(Vec2::X);
            let bulge = left.distance(right) * chance.from(-0.14, 0.14);
            let middle = left.lerp(right, chance.from(0.35, 0.65)) + out * bulge;
            // Once the two have gone by, and not at once.
            let late = |far: f32, more: f32| (when(far) + more * long).min(to);
            let (starts, ends) = (late(a, 0.035), late(b, 0.14));
            let half_way = (starts + ends) / 2.0;
            for ends in [
                [(left, starts), (middle, half_way)],
                [(middle, half_way), (right, ends)],
            ] {
                found.cracks.extend(inside(ends, half));
            }
            let (low_a, low_b) = before.map_or((0.0, 0.0), |(a, b, _)| (a, b));
            let (up, mut down) = (stretch(one, low_a, a), stretch(other, low_b, b));
            down.reverse();
            let cells = match before {
                Some((.., last)) if left.distance(right) > 0.05 && chance.next() < 0.5 => {
                    // One more, along: from the middle of the last one to that of this one.
                    found.cracks.extend(inside([last, (middle, ends)], half));
                    vec![
                        [up, vec![middle, last.0]].concat(),
                        [vec![last.0, middle], down].concat(),
                    ]
                }
                Some((.., last)) => vec![[up, vec![middle], down, vec![last.0]].concat()],
                None => vec![[up, vec![middle], down].concat()],
            };
            for cell in cells {
                let mut cell = cut(cell, half);
                cell.dedup_by(|a, b| a.distance(*b) < 1e-4);
                if cell.len() > 1 && cell[0].distance(cell[cell.len() - 1]) < 1e-4 {
                    cell.pop();
                }
                if cell.len() >= 3 && area(&cell) > 2e-5 {
                    found.pieces.push(simpler(cell));
                }
            }
            if a.min(b) > reach * 1.35 {
                break;
            }
            before = Some((a, b, (middle, half_way)));
            let grows = if chance.next() < 0.22 {
                chance.from(2.4, 3.4)
            } else {
                chance.from(1.35, 2.0)
            };
            a = a * grows * chance.from(0.92, 1.08) + 0.012;
            b = b * grows * chance.from(0.92, 1.08) + 0.012;
        }
    }
    found
}

/// With no more corners than a piece can have: the ones that say least go first.
fn simpler(mut piece: Vec<Vec2>) -> Vec<Vec2> {
    while piece.len() > MOST {
        let many = piece.len();
        let says = |n: usize| {
            let (a, b, c) = (
                piece[(n + many - 1) % many],
                piece[n],
                piece[(n + 1) % many],
            );
            (b - a).perp_dot(c - a).abs()
        };
        let least = (0..many).min_by(|a, b| says(*a).total_cmp(&says(*b)));
        piece.remove(least.unwrap_or_default());
    }
    piece
}

/// The part of a crack that is within the pane, if there is any.
fn inside(ends: [(Vec2, f32); 2], half: Vec2) -> Option<[(Vec2, f32); 2]> {
    let [(a, one), (b, other)] = ends;
    let (mut low, mut high) = (0.0f32, 1.0f32);
    for (from, way, most) in [(a.x, b.x - a.x, half.x), (a.y, b.y - a.y, half.y)] {
        if way.abs() < 1e-7 {
            if from.abs() > most {
                return None;
            }
            continue;
        }
        let (enters, leaves) = ((-most - from) / way, (most - from) / way);
        low = low.max(enters.min(leaves));
        high = high.min(enters.max(leaves));
    }
    let at = |share: f32| (a.lerp(b, share), one + (other - one) * share);
    (high - low > 1e-3).then(|| [at(low), at(high)])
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

pub fn area(piece: &[Vec2]) -> f32 {
    let all = piece.iter().enumerate();
    let twice: f32 = all
        .map(|(n, a)| a.perp_dot(piece[(n + 1) % piece.len()]))
        .sum();
    twice.abs() / 2.0
}

/// Where a place of a skin of glass is in the scene, and which way the glass looks there.
type Place = Box<dyn Fn(Vec2) -> (Vec3, Vec3)>;

/// One of the skins that break: half its size, where it is hit, between which moments it
/// cracks, how thick it is, and where each place of it is.
struct Skin {
    half: Vec2,
    hit: Vec2,
    when: (f32, f32),
    thick: f32,
    place: Place,
}

/// The five panes and the bell. The blow is on the pane that looks at `toward`; the others
/// crack from where the first one hands it on to them.
fn skins(toward: Vec2, chance: &mut Chance) -> Vec<Skin> {
    let turn = Vec2::from_angle(TURN);
    let (middle, tall) = ((LOW + HIGH) / 2.0, (HIGH - LOW) / 2.0);
    let outs = [0, 1, 2, 3].map(|k| turn.rotate(Vec2::from_angle(k as f32 * FRAC_PI_2)));
    let faces = |k: &usize| outs[*k].dot(toward);
    let front = (0..4).max_by(|a, b| faces(a).total_cmp(&faces(b)));
    let front = front.unwrap_or_default();
    let blow = Vec2::new(0.19, 0.08);
    let mut found = Vec::new();
    for (k, out) in outs.into_iter().enumerate() {
        let (hit, when) = match (k + 4 - front) % 4 {
            0 => (blow, (0.0, 0.66)),
            1 => (Vec2::new(-HALF, blow.y + 0.10), (0.28, 0.86)),
            3 => (Vec2::new(HALF, blow.y - 0.16), (0.34, 0.90)),
            _ => (Vec2::new(chance.from(-0.3, 0.3), tall), (0.56, 1.0)),
        };
        let place = move |p: Vec2| {
            let at = CASE + out * HALF + out.perp() * p.x;
            (at.extend(middle + p.y), out.extend(0.0))
        };
        found.push(Skin {
            half: Vec2::new(HALF, tall),
            hit,
            when,
            thick: THICK.0,
            place: Box::new(place),
        });
    }
    let first = outs[front];
    found.push(Skin {
        half: Vec2::splat(HALF),
        hit: Vec2::new(first.dot(turn), first.dot(turn.perp())) * HALF,
        when: (0.36, 0.92),
        thick: THICK.0,
        place: Box::new(move |p| {
            let at = CASE + turn * p.x + turn.perp() * p.y;
            (at.extend(HIGH), Vec3::Z)
        }),
    });
    // The bell, as if it were unrolled: round it, and up it and over its top.
    let (foot, wide, straight, top) = BELL;
    let quarter = PI / 4.0 * (wide + top);
    let half = Vec2::new(PI * wide, (straight + quarter) / 2.0);
    found.push(Skin {
        half,
        hit: Vec2::new(0.06, 0.10),
        when: (0.42, 0.96),
        thick: THICK.1,
        place: Box::new(move |p| {
            let round = first.rotate(Vec2::from_angle(p.x / wide));
            let up = p.y + half.y;
            let bent = ((up - straight) / quarter).clamp(0.0, 1.0) * FRAC_PI_2;
            let high = foot + up.min(straight) + top * bent.sin();
            let out = (round * bent.cos()).extend(bent.sin() * wide / top);
            let at = CASE + round * wide * bent.cos();
            (at.extend(high), out.normalize_or(Vec3::Z))
        }),
    });
    found
}

/// The least a way passes from where one looks, over all of the time it is in the air; and
/// whether it ever gets between the eye and the S.
pub fn clears(pivot: Vec3, way: Vec3) -> (f32, bool) {
    let steps = (0..=40).map(|k| BROKEN + 0.1 + (MENDED - BROKEN) * k as f32 / 40.0);
    steps.fold((f32::MAX, false), |(least, covers), now| {
        let gone = since(now).max(0.0);
        let at = pivot + flown(way, gone);
        let eye = stands(now);
        let (to_it, to_the_s) = (at - eye, HEART - eye);
        let aside = to_it.normalize_or_zero().dot(to_the_s.normalize_or_zero());
        let before = to_it.length() < to_the_s.length() && aside > 0.955;
        (least.min(at.distance(eye)), covers || before)
    })
}

/// How far what is thrown that way has got: as `How::Thrown` has it.
fn flown(way: Vec3, gone: f32) -> Vec3 {
    fallen(way * (1.0 - 0.3 * gone), gone)
}

/// How something has to be thrown for it to be there, so long after.
fn thrown_to(pivot: Vec3, there: Vec3, gone: f32) -> Vec3 {
    (there - pivot + Vec3::Z * (G / 2.0 * gone * gone)) / (gone * (1.0 - 0.3 * gone))
}

/// So that it is still in the air when all of it goes back.
pub fn lifted(pivot: Vec3, mut way: Vec3) -> Vec3 {
    let last = since(TURNS);
    let low = pivot.z + flown(way, last).z;
    // Over the parapet, and over the water inside it.
    way.z += (0.60 - low).max(0.0) / ((1.0 - 0.3 * last) * last);
    way
}

/// A piece that has still to be thrown: where its middle is, which way its glass looks and
/// how far aside of the blow it is; and how big, as the side of a square.
struct Loose {
    pivot: Vec3,
    out: Vec3,
    away: Vec3,
    near: f32,
    big: f32,
}

/// How it flies, out of its way: from the blow, faster the nearer it was and the smaller it
/// is, and never at whoever looks.
fn way_of(piece: &Loose, looks: Vec3, chance: &mut Chance) -> Vec3 {
    let Loose {
        pivot,
        out,
        away,
        near,
        big,
    } = *piece;
    let comes = out.dot(looks).max(0.0);
    // Some hardly leave and some are half the room away: with time still, one is among them
    // and not before a cloud.
    let far = chance.next();
    let fast = 1.0 + 6.4 * far * far + 2.6 * near * chance.next() + 0.11 / (big + 0.05);
    let fast = fast + comes * chance.from(0.0, 3.4);
    let mut way = lifted(
        pivot,
        out * fast + away * chance.from(0.8, 4.2) + chance.way() * 0.7,
    );
    for _ in 0..14 {
        let (least, covers) = clears(pivot, way);
        if least > 0.42 + 1.2 * big && !(covers && big > 0.07) {
            break;
        }
        // Further aside, and slower towards the eye.
        let ahead = way.dot(looks).max(0.0);
        let aside = if away.length() > 0.05 {
            away
        } else {
            looks.cross(Vec3::Z)
        };
        way = lifted(
            pivot,
            way - looks * ahead * 0.30 + aside.normalize_or_zero() * 0.8,
        );
    }
    way
}

/// All of it: the pieces with their thickness and their edge, and the cracks there are
/// before they part.
pub fn splinters(heap: &mut Heap) {
    let toward = (stands(BROKEN) - HEART).truncate().normalize_or(Vec2::X);
    let looks = (stands(TURNS) - HEART).with_z(0.0).normalize_or(Vec3::X);
    let (slot, from) = (heap.slot(), heap.pile.here());
    let mut cracks = Vec::new();
    // The two that go by one's eyes: when, and how far ahead, to the right and up of them.
    let mut close = vec![(11.6, [0.66, 0.40, -0.06]), (13.4, [0.64, -0.38, 0.12])];
    let mut falls = 0;
    for skin in skins(toward, heap.chance) {
        let all = broken(skin.half, skin.hit, skin.when, heap.chance);
        for ends in &all.cracks {
            let [one, other] = ends.map(|(p, when)| ((skin.place)(p), when));
            cracks.push((one, other));
        }
        for piece in &all.pieces {
            let chance = &mut *heap.chance;
            let own = piece.iter().sum::<Vec2>() / piece.len() as f32;
            let (pivot, out) = (skin.place)(own);
            let near = 1.0 - (own.distance(skin.hit) / 1.2).min(1.0);
            // Aside along the glass, as it is there.
            let beside = (skin.place)(own + (own - skin.hit).clamp_length_max(0.05)).0;
            let away = (beside - pivot) * own.distance(skin.hit) / 0.05;
            let big = area(piece).sqrt();
            let loose = Loose {
                pivot,
                out,
                away,
                near,
                big,
            };
            let mut way = way_of(&loose, looks, chance);
            let mut spin = chance.from(0.9, 3.4) + 0.26 / (big + 0.04);
            let faces = out.truncate().dot(toward);
            if faces > 0.6 && (0.07..0.20).contains(&big) && !close.is_empty() {
                let (now, [ahead, right, up]) = close.remove(0);
                let eye = stands(now);
                let to = (HEART - eye).normalize_or(Vec3::X);
                let side = to.cross(Vec3::Z).normalize_or(Vec3::Y);
                let there = eye + to * ahead + side * right + Vec3::Z * up;
                (way, spin) = (thrown_to(pivot, there, since(now)), 2.2);
            } else if falls < 16
                && pivot.z < LOW + 0.90
                && (0.03..0.21).contains(&big)
                && faces > -0.3
                && chance.next() < 0.40
            {
                // On the water, clear of the bowl, each at its moment.
                let lands = chance.from(0.17, 0.37);
                let round = (pivot.truncate() - CASE).normalize_or(Vec2::X);
                let round = Vec2::from_angle(chance.from(-0.35, 0.35)).rotate(round);
                let there = (CASE + round * chance.from(2.15, 3.05)).extend(WATER);
                way = thrown_to(pivot, there, lands);
                heap.falls.push((there, lands));
                falls += 1;
            }
            let chance = &mut *heap.chance;
            let axis = chance.way();
            heap.flights
                .push(Flight::new(pivot, How::Thrown { way, axis, spin }));
            splinter(heap.pile, piece, own, &skin);
        }
    }
    let each = MOST as u32 * 12;
    let shape = heap
        .pile
        .shape(from, (2, SPLINTER, PIECES), Some((slot, each)));
    heap.shapes.push(shape);
    let from = heap.pile.here();
    for (one, other) in cracks {
        crack(heap.pile, one, other);
    }
    let shape = heap.pile.shape(from, (2, CRACK | SHEETED, CRACKS), None);
    heap.shapes.push(shape);
}

/// A crack from one place to another of the glass, seen from both sides of it: at each end,
/// when it gets there. The nearer the blow, the wider.
fn crack(
    pile: &mut Pile,
    ((a, out), first): ((Vec3, Vec3), f32),
    ((b, other_out), last): ((Vec3, Vec3), f32),
) {
    let aside = (b - a).cross(out).normalize_or(Vec3::Z);
    let four = [(a, out, first), (b, other_out, last)];
    for (way, order) in [(1.0, [0, 1, 2, 2, 1, 3]), (-1.0, [0, 2, 1, 1, 2, 3])] {
        let base = pile.many();
        for (at, out, when) in four {
            let wide = aside * (0.0019 - 0.0008 * when.min(1.0));
            for side in [-1.0, 1.0] {
                // A hair out of the glass, that is as flat as they are. And which side of it
                // it is, for its middle to be the bright part.
                pile.corner(
                    at + wide * side + out * way * 0.0010,
                    out * way,
                    [when, 0.5 + 0.5 * side],
                    told(0.0, 0.0),
                );
            }
        }
        pile.order.extend(order.map(|n| base + n));
    }
}

/// What is said of each corner of a piece instead of its light: see `glass.frag`.
pub fn told(inwards: f32, edge: f32) -> Look {
    Look {
        diffuse: [255; 3],
        shine: [56, 56, 56, 8],
        still: Vec3::new(inwards, edge, 0.0),
    }
}

/// A piece with its two faces and its edge, as thick as it was.
fn splinter(pile: &mut Pile, piece: &[Vec2], own: Vec2, skin: &Skin) {
    let many = piece.len();
    // How far its middle is from its nearest side.
    let nearest = (0..many).map(|k| {
        let (a, b) = (piece[k], piece[(k + 1) % many]);
        (b - a).normalize_or_zero().perp_dot(own - a).abs()
    });
    let deep = nearest.fold(f32::MAX, f32::min) / GROUND;
    let half = skin.thick / 2.0;
    let round: f32 = (0..many)
        .map(|k| piece[k].perp_dot(piece[(k + 1) % many]))
        .sum();
    let middle = (skin.place)(own);
    for k in 0..MOST {
        // The sides it doesn't have are as small as nothing.
        let (a, b) = if k < many {
            (k, (k + 1) % many)
        } else {
            (0, 0)
        };
        let (a, b) = if round < 0.0 { (b, a) } else { (a, b) };
        let (p, q) = ((skin.place)(piece[a]), (skin.place)(piece[b]));
        for (side, one, other) in [(1.0, p, q), (-1.0, q, p)] {
            for ((at, out), inwards) in [(middle, deep), (one, 0.0), (other, 0.0)] {
                pile.push(at + out * half * side, out * side, told(inwards, 0.0));
            }
        }
        let beside = (q.0 - p.0).cross(p.1).normalize_or(p.1);
        let (p_low, p_high) = (p.0 - p.1 * half, p.0 + p.1 * half);
        let (q_low, q_high) = (q.0 - q.1 * half, q.0 + q.1 * half);
        for at in [p_low, q_low, q_high, p_low, q_high, p_high] {
            pile.push(at, beside, told(0.0, 1.0));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn pane(seed: u32) -> (Vec2, Broken) {
        let half = Vec2::new(HALF, (HIGH - LOW) / 2.0);
        let hit = Vec2::new(0.19, 0.08);
        let mut chance = Chance::new(seed);
        (half, broken(half, hit, (0.0, 0.66), &mut chance))
    }

    /// Together they are the pane, with nothing missing and nothing twice; a few of them are
    /// big, and most aren't.
    #[test]
    fn the_pieces_are_the_pane() {
        for seed in [7, 74_589, 900] {
            let (half, all) = pane(seed);
            let areas: Vec<f32> = all.pieces.iter().map(|piece| area(piece)).collect();
            let whole: f32 = areas.iter().sum();
            assert!(
                (whole / (4.0 * half.x * half.y) - 1.0).abs() < 0.03,
                "{whole}"
            );
            assert!(all
                .pieces
                .iter()
                .all(|piece| (3..=MOST).contains(&piece.len())));
            let bigger = |than: f32| areas.iter().filter(|area| **area > than).count();
            assert!((3..=30).contains(&bigger(0.03)), "{}", bigger(0.03));
            assert!(areas.len() > 50 && bigger(0.004) > 15, "{}", areas.len());
        }
    }

    /// The sides of each piece are cracks, or where the pane ends: nothing else parts them.
    #[test]
    fn the_cracks_draw_the_pieces() {
        let (half, all) = pane(74_589);
        let on_a_crack = |p: Vec2| {
            all.cracks.iter().any(|[(a, _), (b, _)]| {
                let way = *b - *a;
                let share = ((p - *a).dot(way) / way.length_squared().max(1e-12)).clamp(0.0, 1.0);
                p.distance(*a + way * share) < 2e-3
            })
        };
        let ends = |p: Vec2| half.x - p.x.abs() < 1e-3 || half.y - p.y.abs() < 1e-3;
        let (mut looked, mut lost) = (0, 0);
        for piece in &all.pieces {
            for (n, a) in piece.iter().enumerate() {
                let middle = a.lerp(piece[(n + 1) % piece.len()], 0.5);
                looked += 1;
                lost += usize::from(!on_a_crack(middle) && !ends(middle));
            }
        }
        assert!(lost * 50 < looked, "{lost} of {looked}");
    }

    /// They leave the blow, none is there before what it leaves, and all of them are there
    /// when the glass parts.
    #[test]
    fn the_cracks_grow_from_the_blow() {
        let (_, all) = pane(74_589);
        let hit = Vec2::new(0.19, 0.08);
        for [(a, one), (b, other)] in &all.cracks {
            assert!((0.0..=0.66 + 1e-5).contains(one) && (0.0..=0.66 + 1e-5).contains(other));
            for (at, when) in [(a, one), (b, other)] {
                // No crack is faster than the ones that leave the blow.
                assert!(
                    *when + 1e-4 >= 0.66 * 0.86 * at.distance(hit) / 1.75,
                    "{at} at {when}"
                );
            }
        }
        let first = all.cracks.iter().map(|two| two[0].1).fold(1.0, f32::min);
        assert!(first < 1e-6);
        let mut chance = Chance::new(74_589);
        for skin in skins(Vec2::X, &mut chance) {
            assert!(skin.when.0 < skin.when.1 && skin.when.1 <= 1.0);
        }
    }

    /// The bell is where it stands and closes over its top.
    #[test]
    fn the_bell_is_round() {
        let mut chance = Chance::new(1);
        let all = skins(Vec2::X, &mut chance);
        let bell = all.last().expect("there is a bell");
        for (x, y) in [(0.0, -1.0), (0.5, -0.2), (1.0, 0.1), (-0.7, 0.9)] {
            let (at, out) = (bell.place)(Vec2::new(x, y) * bell.half);
            let far = at.truncate().distance(CASE);
            assert!(far <= BELL.1 + 1e-4 && at.z > LOW && at.z < HIGH, "{at}");
            assert!(out.is_normalized() && out.truncate().dot(at.truncate() - CASE) >= 0.0);
        }
        let (top, _) = (bell.place)(bell.half);
        assert!(top.truncate().distance(CASE) < 1e-3);
    }
}
