//! How the glass of the last case breaks: one blow, on the pane before whoever looks, and from
//! it a long crack; nothing for a while; then some more of it, by jerks, and another that
//! answers it. Where one gets to the end of its pane it goes on in the one beside it. At the
//! last moment all the rest of them come (`crack.rs`), and the pieces that fly are the ones
//! those cracks draw, all of them and no other: a few big ones, many that aren't, and dust.
//!
//! Each flies by a sum of its own (`ending.rs`), so when time goes back every one of them
//! fits in its place. A few fall on the water, and two go by right before one's eyes.

use std::f32::consts::{FRAC_PI_2, PI};

use glam::{Vec2, Vec3};

use crate::crack::{area, heart, holds_back, Crack, Pane, Wanted, MOST};
use crate::debris::{Heap, CRACK, SPLINTER};
use crate::ending::{
    fallen, since, stands, Chance, Flight, How, Look, Pile, BROKEN, CASE, CRACKS, G, HALF, HEART,
    HIGH, LOW, MENDED, PIECES, TURN, TURNS, WATER,
};
use crate::slip::SHEETED;

/// How thick the glass of the case and that of the bell are, in metres.
const THICK: (f32, f32) = (0.0060, 0.0036);
/// `glass.frag` counts how far from its edge each point of a piece is in these.
const GROUND: f32 = 0.030;
/// How far to each side of a crack what is behind the glass is seen moved, in metres; and the
/// most a crack leans, for each metre it goes in. `glass.frag` has both.
const BESIDE: f32 = 0.012;
const LEANS: f32 = 0.55;
/// The bell (`last_valve.py`): where it stands, how wide it is, how high it is straight and
/// how tall its round top.
const BELL: (f32, f32, f32, f32) = (1.739 + 0.125, 0.3744, 0.883, 0.3444);

/// Where a place of a skin of glass is in the scene, and which way the glass looks there.
type Place = Box<dyn Fn(Vec2) -> (Vec3, Vec3)>;

/// One of the skins that break: where the blow is for how its pieces fly, how thick it is, where
/// each place of it is, and what is left of it.
struct Skin {
    hit: Vec2,
    thick: f32,
    place: Place,
    pane: Pane,
}

/// How big the pieces of a pane are that nobody hit.
fn beside_the_blow(_far: f32) -> (f32, f32) {
    (0.003, 0.50)
}

/// What gets into a pane from the one beside it: it goes on, more or less inwards, and forks.
/// Where they end.
fn goes_on(
    pane: &mut Pane,
    comes: &[(Vec2, f32)],
    inwards: f32,
    (takes, latest): (f32, f32),
    chance: &mut Chance,
) -> Vec<(Vec2, f32)> {
    let mut found = Vec::new();
    for (from, when) in comes {
        let angle = inwards + chance.from(-0.55, 0.55);
        let pace = ((when + 0.02).min(latest - 0.03), takes, latest);
        if let Some(which) = pane.open(*from, angle, pace, chance) {
            found.push(which);
            found.extend(pane.fork(which, 1, (takes, latest), chance));
        }
    }
    found
        .into_iter()
        .filter_map(|which| pane.gets_out(which))
        .collect()
}

/// The five panes and the bell. The blow is on the pane that looks at `toward`; what of it
/// gets to its end goes on in the others, and none has a middle of its own.
fn skins(toward: Vec2, chance: &mut Chance) -> Vec<Skin> {
    let turn = Vec2::from_angle(TURN);
    let (middle, tall) = ((LOW + HIGH) / 2.0, (HIGH - LOW) / 2.0);
    let outs = [0, 1, 2, 3].map(|k| turn.rotate(Vec2::from_angle(k as f32 * FRAC_PI_2)));
    let faces = |k: &usize| outs[*k].dot(toward);
    let front = (0..4).max_by(|a, b| faces(a).total_cmp(&faces(b)));
    let front = front.unwrap_or_default();
    let half = Vec2::new(HALF, tall);
    let blow = Vec2::new(0.19, 0.08);

    // Three from the blow, none across from another: a long one, one that answers it, and one
    // that stops half way until the last moment.
    let mut first = Pane::new(half);
    let ways = [
        (2.42 + chance.from(-0.2, 0.2), (0.0, 0.36, 0.84)),
        (-1.22 + chance.from(-0.3, 0.3), (0.20, 0.38, 0.84)),
        (0.38 + chance.from(-0.3, 0.3), (0.44, 0.40, 0.84)),
    ];
    let mut arms = first.hit(blow, &ways, chance);
    if let Some(third) = arms.get(2) {
        holds_back(&mut first.cracks[*third], 0.6);
    }
    let forks = arms.iter().take(2).copied().zip([2, 1]);
    for (arm, many) in forks.collect::<Vec<_>>() {
        arms.extend(first.fork(arm, many, (0.34, 0.84), chance));
    }
    let gone: Vec<(Vec2, f32)> = arms.iter().filter_map(|k| first.gets_out(*k)).collect();
    let by = |side: Vec2| {
        let there = gone
            .iter()
            .filter(move |(at, _)| (at.dot(side) - half.dot(side.abs())).abs() < 1e-3);
        there.copied().take(2).collect::<Vec<_>>()
    };
    let nearer = |far: f32| (0.0008 + 0.0012 * far.min(1.0), 0.05 + 0.17 * far.min(1.0));
    let wanted = Wanted {
        from: Some(blow),
        big: &nearer,
        chips: 26,
    };
    first.shatter(&wanted, chance);

    // Those at both sides of it, and out of them the one behind.
    let mut behind = Pane::new(half);
    let mut sides = Vec::new();
    for side in [1.0, -1.0] {
        let mut pane = Pane::new(half);
        let across = |(at, when): &(Vec2, f32)| (Vec2::new(-at.x, at.y), *when);
        let comes: Vec<_> = by(Vec2::X * side).iter().map(across).collect();
        let inwards = if side > 0.0 { 0.0 } else { PI };
        let ends = goes_on(&mut pane, &comes, inwards, (0.24, 0.85), chance);
        let past = ends.iter().filter(|(at, _)| at.x * side > HALF - 1e-3);
        let past: Vec<_> = past.map(across).take(1).collect();
        goes_on(&mut behind, &past, inwards, (0.12, 0.90), chance);
        let from = Vec2::new(-side * HALF * 2.2, chance.from(-0.5, 0.5));
        let wanted = Wanted {
            from: Some(from),
            big: &beside_the_blow,
            chips: 16,
        };
        pane.shatter(&wanted, chance);
        sides.push(pane);
    }
    let from_nowhere = Wanted {
        from: None,
        big: &beside_the_blow,
        chips: 16,
    };
    behind.shatter(&from_nowhere, chance);
    let (left, right) = (sides.pop(), sides.pop());
    let mut panes = [Some(first), right, Some(behind), left];

    let mut found = Vec::new();
    for (k, out) in outs.into_iter().enumerate() {
        let which = (k + 4 - front) % 4;
        let hit = match which {
            0 => blow,
            1 => Vec2::new(-HALF, blow.y + 0.10),
            3 => Vec2::new(HALF, blow.y - 0.16),
            _ => Vec2::new(chance.from(-0.3, 0.3), tall),
        };
        let place = move |p: Vec2| {
            let at = CASE + out * HALF + out.perp() * p.x;
            (at.extend(middle + p.y), out.extend(0.0))
        };
        found.push(Skin {
            hit,
            thick: THICK.0,
            place: Box::new(place),
            pane: panes[which].take().unwrap_or_else(|| Pane::new(half)),
        });
    }

    // The top, that has its own way of being told: what comes from the front one gets in by
    // whichever of its sides is over it.
    let ahead = outs[front];
    let on_top = |way: Vec2| Vec2::new(way.dot(turn), way.dot(turn.perp()));
    let (out, along) = (on_top(ahead), on_top(ahead.perp()));
    let mut top = Pane::new(Vec2::splat(HALF));
    let comes = by(Vec2::Y);
    let comes: Vec<_> = comes
        .iter()
        .map(|(at, when)| (out * HALF + along * at.x, *when))
        .collect();
    goes_on(&mut top, &comes, (-out).to_angle(), (0.24, 0.85), chance);
    let wanted = Wanted {
        from: Some(out * HALF * 2.3),
        big: &beside_the_blow,
        chips: 16,
    };
    top.shatter(&wanted, chance);
    found.push(Skin {
        hit: out * HALF,
        thick: THICK.0,
        place: Box::new(move |p| {
            let at = CASE + turn * p.x + turn.perp() * p.y;
            (at.extend(HIGH), Vec3::Z)
        }),
        pane: top,
    });

    // The bell, as if it were unrolled: round it, and up it and over its top. A crack goes up
    // it from its foot, and opens in two.
    let (foot, wide, straight, top) = BELL;
    let quarter = PI / 4.0 * (wide + top);
    let half = Vec2::new(PI * wide, (straight + quarter) / 2.0);
    let mut bell = Pane::new(half);
    let from = Vec2::new(chance.from(-0.10, 0.25), -half.y);
    let up = FRAC_PI_2 + chance.from(-0.25, 0.25);
    if let Some(which) = bell.open(from, up, (0.52, 0.22, 0.85), chance) {
        bell.fork(which, 2, (0.24, 0.85), chance);
    }
    let round = Wanted {
        from: None,
        big: &|_| (0.002, 0.36),
        chips: 26,
    };
    bell.shatter(&round, chance);
    found.push(Skin {
        hit: Vec2::new(0.06, 0.10),
        thick: THICK.1,
        place: Box::new(move |p| {
            let round = ahead.rotate(Vec2::from_angle(p.x / wide));
            let up = p.y + half.y;
            let bent = ((up - straight) / quarter).clamp(0.0, 1.0) * FRAC_PI_2;
            let high = foot + up.min(straight) + top * bent.sin();
            let out = (round * bent.cos()).extend(bent.sin() * wide / top);
            let at = CASE + round * wide * bent.cos();
            (at.extend(high), out.normalize_or(Vec3::Z))
        }),
        pane: bell,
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
    // The two that go by one's eyes: when, and how far ahead, to the right and up of them.
    let mut close = vec![(11.6, [0.66, 0.40, -0.06]), (13.4, [0.64, -0.38, 0.12])];
    let mut falls = 0;
    let all = skins(toward, heap.chance);
    for skin in &all {
        for piece in &skin.pane.pieces {
            let chance = &mut *heap.chance;
            let own = piece.iter().sum::<Vec2>() / piece.len() as f32;
            let own = heart(piece).unwrap_or(own);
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
            splinter(heap.pile, piece, own, skin);
        }
    }
    let each = MOST as u32 * 12;
    let shape = heap
        .pile
        .shape(from, (2, SPLINTER, PIECES), Some((slot, each)));
    heap.shapes.push(shape);
    let from = heap.pile.here();
    for skin in &all {
        for crack in &skin.pane.cracks {
            let leans = heap.chance.from(-1.0, 1.0);
            face_of(heap.pile, crack, leans, skin);
        }
    }
    let shape = heap.pile.shape(from, (2, CRACK | SHEETED, CRACKS), None);
    heap.shapes.push(shape);
}

/// A crack: a face of air that goes from one side of the glass to the other, leaning a little.
/// What is drawn is a strip of each side of the glass over it, as wide as what it moves of
/// what is behind; `glass.frag` finds in it where one sees the crack, as deep as it is.
/// Each corner says when it gets there, on which edge of the strip it is, which way is across
/// and how much the crack leans.
fn face_of(pile: &mut Pile, crack: &Crack, leans: f32, skin: &Skin) {
    let many = crack.len();
    let way = |n: usize| (crack[n + 1].0 - crack[n].0).normalize_or_zero();
    for side in [1.0, -1.0] {
        let first = pile.many();
        for (n, (p, when)) in crack.iter().enumerate() {
            // Where it turns, half way between both: the strip has no gaps.
            let (before, after) = (way(n.max(1) - 1), way(n.min(many - 2)));
            let along = (before + after).normalize_or(after);
            let wide = BESIDE / along.dot(after).max(0.5);
            let across = along.perp();
            let (at, out) = (skin.place)(*p);
            let beside = (skin.place)(*p + across * 0.004).0 - at;
            // On the very top of the bell every way is the same place.
            let any = out.any_orthonormal_vector();
            let aside = (beside - out * beside.dot(out)).normalize_or(any);
            // On the other side of the glass it is where it has got to by leaning.
            let there = if side > 0.0 {
                Vec3::ZERO
            } else {
                aside * leans * LEANS * skin.thick
            };
            let middle = at + there + out * side * (skin.thick / 2.0 + 0.0004);
            let look = Look {
                diffuse: [255; 3],
                shine: [56, 56, 56, (127.5 + 127.0 * leans * side) as u8],
                // It is kept as light is, that is never under nought.
                still: aside * 0.5 + Vec3::splat(0.5),
            };
            for edge in [-1.0, 1.0] {
                let place = [*when, 0.5 + 0.5 * edge];
                pile.corner(middle + aside * wide * edge, out * side, place, look);
            }
        }
        for n in 0..many as u32 - 1 {
            let base = first + n * 2;
            let order = if side > 0.0 {
                [0, 1, 2, 2, 1, 3]
            } else {
                [0, 2, 1, 1, 2, 3]
            };
            pile.order.extend(order.map(|k| base + k));
        }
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
    use crate::crack::AT_ONCE;
    use crate::scene::CORNER;

    /// What gets to the end of a pane goes on from there in the one beside it, a little later;
    /// and no pane but the one that is hit has any that begins inside of it by itself.
    #[test]
    fn a_crack_goes_round_the_corner() {
        let mut gone_on = 0;
        for seed in [1, 7, 900, 74_589] {
            let mut chance = Chance::new(seed);
            let all = skins(Vec2::from_angle(TURN), &mut chance);
            assert_eq!(all.len(), 6);
            let first = |skin: &Skin| {
                let early = skin.pane.cracks.iter().filter(|crack| crack[0].1 < AT_ONCE);
                early.cloned().collect::<Vec<Crack>>()
            };
            let ends: Vec<(Vec3, f32)> = all[..5]
                .iter()
                .flat_map(|skin| {
                    let last = first(skin)
                        .into_iter()
                        .filter_map(|crack| crack.last().copied());
                    last.map(|(p, when)| ((skin.place)(p).0, when))
                        .collect::<Vec<_>>()
                })
                .collect();
            for skin in &all[1..5] {
                let cracks = first(skin);
                for crack in &cracks {
                    let (p, starts) = crack[0];
                    let at = (skin.place)(p).0;
                    let from_beside = ends
                        .iter()
                        .any(|(end, when)| end.distance(at) < 2e-3 && *when <= starts);
                    let of_another = cracks.iter().any(|other| {
                        other[0] != crack[0]
                            && other
                                .iter()
                                .any(|(q, when)| q.distance(p) < 1e-3 && *when <= starts)
                    });
                    assert!(from_beside || of_another, "{seed}: {at} at {starts}");
                    gone_on += usize::from(from_beside);
                }
            }
        }
        assert!(gone_on >= 4, "{gone_on}");
    }

    /// Each corner of a crack says which way is across it, whatever way that is: kept as the light
    /// of a corner is, one that went under nought would be lost.
    #[test]
    fn a_crack_knows_which_way_is_across() {
        let mut chance = Chance::new(74_589);
        let mut under = 0;
        for skin in skins(Vec2::X, &mut chance) {
            for crack in &skin.pane.cracks {
                let mut pile = Pile::on((0, 0));
                face_of(&mut pile, crack, 0.3, &skin);
                let (corners, _) = pile.done();
                for corner in corners.chunks(CORNER as usize) {
                    let kept = |n: usize| u16::from_le_bytes([corner[n], corner[n + 1]]);
                    let way = [32, 34, 36].map(|n| {
                        let (power, rest) = (kept(n) >> 10, f32::from(kept(n) & 1023));
                        (1.0 + rest / 1024.0) * 2f32.powi(i32::from(power) - 15) * 2.0 - 1.0
                    });
                    let out = [12, 14, 16].map(|n| f32::from(kept(n) as i16) / 32767.0);
                    let (way, out) = (Vec3::from(way), Vec3::from(out));
                    assert!((way.length() - 1.0).abs() < 0.01, "{way}");
                    assert!(way.dot(out).abs() < 0.02, "{way} on {out}");
                    under += usize::from(way.max_element() < 0.1);
                }
            }
        }
        assert!(under > 0);
    }

    /// There are as many pieces as the card has room for, and no more than there were.
    #[test]
    fn there_arent_too_many_pieces() {
        let mut chance = Chance::new(74_589);
        let all = skins(Vec2::X, &mut chance);
        let many: usize = all.iter().map(|skin| skin.pane.pieces.len()).sum();
        assert!((200..=620).contains(&many), "{many}");
    }

    /// The bell is where it stands and closes over its top.
    #[test]
    fn the_bell_is_round() {
        let mut chance = Chance::new(1);
        let all = skins(Vec2::X, &mut chance);
        let bell = all.last().expect("there is a bell");
        let half = Vec2::new(PI * BELL.1, (BELL.2 + PI / 4.0 * (BELL.1 + BELL.3)) / 2.0);
        for (x, y) in [(0.0, -1.0), (0.5, -0.2), (1.0, 0.1), (-0.7, 0.9)] {
            let (at, out) = (bell.place)(Vec2::new(x, y) * half);
            let far = at.truncate().distance(CASE);
            assert!(far <= BELL.1 + 1e-4 && at.z > LOW && at.z < HIGH, "{at}");
            assert!(out.is_normalized() && out.truncate().dot(at.truncate() - CASE) >= 0.0);
        }
        let (top, _) = (bell.place)(half);
        assert!(top.truncate().distance(CASE) < 1e-3);
    }
}
