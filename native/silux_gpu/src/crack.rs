//! How a pane of glass cracks. A crack leaves from somewhere and wanders, more or less the way
//! it was going, until it meets another or the pane ends; some fork. A few of them go by
//! themselves, each at its own time; and right before the pane parts, all the others there
//! have to be for it to be in pieces. A piece is what is left between them, and nothing else.
//!
//! Only on the flat: `shatter.rs` says which panes there are and where each place of them is.

use std::f32::consts::{FRAC_PI_2, PI, TAU};

use glam::Vec2;

use crate::ending::Chance;

/// As many corners as the biggest piece can have.
pub const MOST: usize = 14;
/// From when on the cracks that part the pane come, all at once.
pub const AT_ONCE: f32 = 0.86;
/// Any smaller, in square metres, it isn't broken again.
const DUST: f32 = 2.5e-4;

/// A crack: the places it goes by, and when it gets to each, from nought to one.
pub type Crack = Vec<(Vec2, f32)>;
/// When a crack begins, how long it takes to go a metre, and when it is there at the latest.
pub type Pace = (f32, f32, f32);

/// A pane as big as twice `half`, as it is left by the cracks there are.
pub struct Pane {
    half: Vec2,
    pub pieces: Vec<Vec<Vec2>>,
    pub cracks: Vec<Crack>,
}

/// How big the pieces a pane is left in are: where the blow comes from, if from anywhere, and
/// from which area to which one, that far from it.
pub struct Wanted<'a> {
    pub from: Option<Vec2>,
    pub big: &'a dyn Fn(f32) -> (f32, f32),
    /// How many corners are broken off, besides.
    pub chips: usize,
}

fn signed(piece: &[Vec2]) -> f32 {
    let all = piece.iter().enumerate();
    let twice: f32 = all
        .map(|(n, a)| a.perp_dot(piece[(n + 1) % piece.len()]))
        .sum();
    twice / 2.0
}

pub fn area(piece: &[Vec2]) -> f32 {
    signed(piece).abs()
}

fn middle(piece: &[Vec2]) -> Vec2 {
    let first = piece[0];
    let (mut sum, mut whole) = (Vec2::ZERO, 0.0);
    for two in piece[1..].windows(2) {
        let (a, b) = (two[0] - first, two[1] - first);
        let part = a.perp_dot(b);
        sum += (a + b) * part;
        whole += part;
    }
    first + sum / (3.0 * whole).abs().max(1e-12) * whole.signum()
}

/// Whether a place is within a piece.
fn holds(piece: &[Vec2], p: Vec2) -> bool {
    let sides = piece.iter().zip(piece.iter().cycle().skip(1));
    let past = sides.filter(|(a, b)| {
        (a.y > p.y) != (b.y > p.y) && p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x
    });
    past.count() % 2 == 1
}

/// Where who goes from one place to another leaves the piece: by which side, and where.
fn leaves(piece: &[Vec2], from: Vec2, to: Vec2) -> Option<(usize, Vec2)> {
    let way = to - from;
    let mut found: Option<(f32, usize)> = None;
    for (n, a) in piece.iter().enumerate() {
        let side = piece[(n + 1) % piece.len()] - *a;
        let cross = way.perp_dot(side);
        if cross.abs() < 1e-12 {
            continue;
        }
        let gone = (*a - from).perp_dot(side) / cross;
        let along = (*a - from).perp_dot(way) / cross;
        let sooner = found.is_none_or(|(first, _)| gone < first);
        if gone > 1e-4 && gone <= 1.0 && (-1e-6..=1.0 + 1e-6).contains(&along) && sooner {
            found = Some((gone, n));
        }
    }
    found.map(|(gone, n)| (n, from + way * gone))
}

/// The side a place is on.
fn side_of(piece: &[Vec2], p: Vec2) -> usize {
    let far = |n: &usize| {
        let (a, b) = (piece[*n], piece[(*n + 1) % piece.len()]);
        let way = b - a;
        let share = (p - a).dot(way) / way.length_squared().max(1e-12);
        p.distance(a + way * share.clamp(0.0, 1.0))
    };
    let nearest = (0..piece.len()).min_by(|a, b| far(a).total_cmp(&far(b)));
    nearest.unwrap_or_default()
}

/// With no place twice, and always going round the same way.
fn tidy(corners: Vec<Vec2>) -> Vec<Vec2> {
    let mut kept: Vec<Vec2> = Vec::with_capacity(corners.len());
    for p in corners {
        if kept.last().is_none_or(|last| last.distance(p) > 1e-4) {
            kept.push(p);
        }
    }
    while kept.len() > 1 && kept[0].distance(kept[kept.len() - 1]) < 1e-4 {
        kept.pop();
    }
    if signed(&kept) < 0.0 {
        kept.reverse();
    }
    kept
}

/// The two pieces a crack that goes from one side of a piece to another leaves.
fn part(piece: &[Vec2], crack: &[Vec2], out: usize) -> [Vec<Vec2>; 2] {
    let (many, into) = (piece.len(), side_of(piece, crack[0]));
    let there = crack.iter().copied();
    let back = crack.iter().rev().copied();
    if into == out {
        // By the same side it came in: a bite.
        let (a, b) = (piece[into], piece[(into + 1) % many]);
        let far = |p: Vec2| (p - a).dot(b - a);
        let round = (0..many).map(|n| piece[(into + 1 + n) % many]);
        let rest = if far(crack[crack.len() - 1]) > far(crack[0]) {
            round.chain(there.clone()).collect()
        } else {
            round.chain(back).collect()
        };
        return [tidy(there.collect()), tidy(rest)];
    }
    let round = |from: usize, to: usize| {
        let count = (to + many - from) % many;
        (0..count).map(move |n| piece[(from + 1 + n) % many])
    };
    [
        tidy(round(out, into).chain(there).collect()),
        tidy(round(into, out).chain(back).collect()),
    ]
}

/// With no more corners than a piece can have: the ones that say least go first.
fn simpler(mut piece: Vec<Vec2>) -> Vec<Vec2> {
    while piece.len() > MOST {
        let many = piece.len();
        let says = |n: usize| {
            let (a, c) = (piece[(n + many - 1) % many], piece[(n + 1) % many]);
            (piece[n] - a).perp_dot(c - a).abs()
        };
        let least = (0..many).min_by(|a, b| says(*a).total_cmp(&says(*b)));
        piece.remove(least.unwrap_or_default());
    }
    piece
}

/// Somewhere all of a piece is seen from, for its triangles to meet there; if there is any.
pub fn heart(piece: &[Vec2]) -> Option<Vec2> {
    let mut p = middle(piece);
    for _ in 0..12 {
        let sides = piece.iter().zip(piece.iter().cycle().skip(1));
        // How far inside of its worst side it is.
        let inside = sides.map(|(a, b)| {
            let way = (*b - *a).normalize_or_zero();
            (way.perp_dot(p - *a), way.perp())
        });
        let (least, inwards) = inside.min_by(|a, b| a.0.total_cmp(&b.0))?;
        if least > 1e-4 {
            return Some(p);
        }
        p += inwards * (0.004 - least);
    }
    None
}

/// Where a crack goes by within a piece: from a place, that way, a step after another and
/// each a little aside of the last, until it gets to a side. And which side.
fn wander(
    piece: &[Vec2],
    from: Vec2,
    (mut angle, step, bends): (f32, f32, f32),
    chance: &mut Chance,
) -> Option<(Vec<Vec2>, usize)> {
    let (mut places, mut off) = (vec![from], 0.0);
    for _ in 0..60 {
        off = off * 0.75 + chance.from(-bends, bends);
        // Now and then it changes its mind.
        if chance.next() < 0.16 {
            let side = if chance.next() < 0.5 { 1.0 } else { -1.0 };
            angle += side * chance.from(1.4, 2.0) * bends;
        }
        let last = places[places.len() - 1];
        let next = last + Vec2::from_angle(angle + off) * step * chance.from(0.55, 1.45);
        if let Some((side, p)) = leaves(piece, last, next) {
            if places.len() > 1 && p.distance(last) < step * 0.12 {
                places.pop();
            }
            places.push(p);
            return Some((places, side));
        }
        places.push(next);
    }
    None
}

/// How long it is, from its beginning to each of its places.
fn lengths(places: &[Vec2]) -> Vec<f32> {
    let mut gone = 0.0;
    let mut found = vec![0.0];
    for two in places.windows(2) {
        gone += two[0].distance(two[1]);
        found.push(gone);
    }
    found
}

fn timed(places: &[Vec2], (starts, takes, latest): Pace) -> Crack {
    let gone = lengths(places);
    let when = gone.iter().map(|far| (starts + far * takes).min(latest));
    places.iter().copied().zip(when).collect()
}

/// It gets that share of its way, and is still there when all the rest of them come.
pub fn holds_back(crack: &mut Crack, share: f32) {
    let many = crack.len();
    let stops = ((many as f32 * share) as usize).max(2).min(many);
    for (n, (_, when)) in crack[stops..].iter_mut().enumerate() {
        *when = when.max(AT_ONCE + 0.02 + 0.05 * n as f32 / many as f32);
    }
}

/// How a long crack goes, in steps of so many metres, and how much it turns at each.
const LONG: (f32, f32) = (0.085, 0.16);

impl Pane {
    pub fn new(half: Vec2) -> Self {
        let corners = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)];
        Self {
            half,
            pieces: vec![corners.map(|(x, y)| Vec2::new(x, y) * half).to_vec()],
            cracks: Vec::new(),
        }
    }

    /// The piece one gets into leaving a place that way.
    fn ahead_of(&self, from: Vec2, angle: f32) -> Option<usize> {
        let ahead = from + Vec2::from_angle(angle) * 2e-3;
        self.pieces.iter().position(|piece| holds(piece, ahead))
    }

    /// The piece with that number, in two; unless hardly anything of it is one of them.
    fn divide(&mut self, which: usize, places: &[Vec2], out: usize) -> bool {
        let two = part(&self.pieces[which], places, out);
        if two
            .iter()
            .any(|piece| piece.len() < 3 || area(piece) < 1e-5)
        {
            return false;
        }
        self.pieces.splice(which..=which, two);
        true
    }

    /// A crack from a place of another, or of where the pane ends, that way. Which one it is.
    pub fn open(
        &mut self,
        from: Vec2,
        angle: f32,
        pace: Pace,
        chance: &mut Chance,
    ) -> Option<usize> {
        let which = self.ahead_of(from, angle)?;
        let (places, out) = wander(&self.pieces[which], from, (angle, LONG.0, LONG.1), chance)?;
        self.divide(which, &places, out).then(|| {
            self.cracks.push(timed(&places, pace));
            self.cracks.len() - 1
        })
    }

    /// The blow: from there, a crack each of those ways. The first two are one for the pane.
    pub fn hit(&mut self, at: Vec2, ways: &[(f32, Pace)], chance: &mut Chance) -> Vec<usize> {
        let Some(which) = self.ahead_of(at, 0.0) else {
            return Vec::new();
        };
        let mut found = Vec::new();
        for _ in 0..8 {
            let mut goes = |n: usize| {
                let how = (ways[n].0, LONG.0, LONG.1);
                wander(&self.pieces[which], at, how, chance)
            };
            let (Some((one, _)), Some((other, out))) = (goes(0), goes(1)) else {
                continue;
            };
            let both: Vec<Vec2> = one.iter().rev().chain(&other[1..]).copied().collect();
            if self.divide(which, &both, out) {
                self.cracks.push(timed(&one, ways[0].1));
                self.cracks.push(timed(&other, ways[1].1));
                found.extend([self.cracks.len() - 2, self.cracks.len() - 1]);
                break;
            }
        }
        for (angle, pace) in &ways[2..] {
            found.extend(self.open(at, *angle, *pace, chance));
        }
        // And what is crushed right there: hairs that get nowhere.
        for n in 0..6 {
            let angle = (n as f32 + chance.from(-0.4, 0.4)) * TAU / 6.0;
            let long = chance.from(0.006, 0.030);
            let turn = angle + chance.from(-0.5, 0.5);
            let bend = at + Vec2::from_angle(angle) * long * 0.5;
            let hair = [at, bend, bend + Vec2::from_angle(turn) * long * 0.5];
            self.cracks.push(timed(&hair, (0.0, 0.6, 0.04)));
        }
        found
    }

    /// Others that leave one of them, on one side and the other, more or less ahead.
    pub fn fork(
        &mut self,
        which: usize,
        many: usize,
        (takes, latest): (f32, f32),
        chance: &mut Chance,
    ) -> Vec<usize> {
        let mut side = if chance.next() < 0.5 { 1.0 } else { -1.0 };
        let mut found = Vec::new();
        for k in 0..many {
            let crack = &self.cracks[which];
            if crack.len() < 3 {
                break;
            }
            let share = (k as f32 + chance.from(0.35, 0.80)) / many as f32;
            let n = ((crack.len() as f32 * share) as usize).clamp(1, crack.len() - 2);
            let (from, when) = crack[n];
            let ahead = (crack[n + 1].0 - from).to_angle();
            let angle = ahead + side * chance.from(0.42, 0.95);
            side = -side;
            found.extend(self.open(from, angle, (when + 0.03, takes, latest), chance));
        }
        found
    }

    /// Where a crack leaves the pane, if it gets that far before they all come, and when.
    pub fn gets_out(&self, which: usize) -> Option<(Vec2, f32)> {
        let (at, when) = *self.cracks[which].last()?;
        let past = self.half - at.abs();
        (past.min_element() < 1e-4 && when < AT_ONCE).then_some((at, when))
    }

    /// The crack that parts a piece in two, more or less by where one says.
    fn across(
        &self,
        which: usize,
        from: Option<Vec2>,
        chance: &mut Chance,
    ) -> Option<(Vec<Vec2>, [Vec<Vec2>; 2])> {
        let piece = &self.pieces[which];
        let (whole, own) = (area(piece), middle(piece));
        let (mut xx, mut yy, mut xy) = (0.0, 0.0, 0.0);
        for p in piece {
            let d = *p - own;
            (xx, yy, xy) = (xx + d.x * d.x, yy + d.y * d.y, xy + d.x * d.y);
        }
        let along = 0.5 * (2.0 * xy).atan2(xx - yy);
        let uneven = (xx - yy).hypot(2.0 * xy);
        let slim = ((xx + yy - uneven) / (xx + yy + uneven)).max(1e-6).sqrt();
        for turn in 0..16 {
            let mut angle = if slim < chance.from(0.20, 0.55) {
                along + FRAC_PI_2
            } else if let Some(from) = from {
                (own - from).to_angle()
            } else {
                chance.from(0.0, PI)
            };
            angle += chance.from(-0.6, 0.6) * (1.0 + turn as f32 * 0.2);
            let off = Vec2::from_angle(chance.from(0.0, TAU)) * whole.sqrt();
            let by = own + off * chance.from(0.05, 0.62);
            if !holds(piece, by) {
                continue;
            }
            let Some((_, first)) = leaves(piece, by, by - Vec2::from_angle(angle) * 9.0) else {
                continue;
            };
            let how = (angle, (whole.sqrt() * 0.36).max(0.014), 0.13);
            let Some((places, out)) = wander(piece, first, how, chance) else {
                continue;
            };
            let two = part(piece, &places, out);
            if two.iter().any(|part| part.len() < 3) {
                continue;
            }
            let (one, other) = (area(&two[0]), area(&two[1]));
            let lost = (one + other - whole).abs() > whole * 1e-3;
            if !lost && one.min(other) > (whole * 0.03).max(1e-4) {
                return Some((places, two));
            }
        }
        None
    }

    /// When a crack of the ones that come at once is where, by how far the blow is.
    fn at_once(places: &[Vec2], far: f32, chance: &mut Chance) -> Crack {
        let long = 1.0 - AT_ONCE;
        let starts = AT_ONCE + long * 0.75 * (far / 2.0).min(1.0) * chance.from(0.6, 1.0);
        let whole = lengths(places).last().copied().unwrap_or_default();
        timed(places, (starts, long * 0.25 / whole.max(1e-4), 1.0))
    }

    /// All the cracks that are missing for it to be in pieces, at the last moment: some big,
    /// many that aren't, and dust.
    pub fn shatter(&mut self, wanted: &Wanted, chance: &mut Chance) {
        let far = |piece: &[Vec2]| wanted.from.map_or(1.0, |from| middle(piece).distance(from));
        let mut n = 0;
        while n < self.pieces.len() {
            if self.pieces[n].len() > MOST {
                self.pieces[n] = simpler(std::mem::take(&mut self.pieces[n]));
            }
            let piece = &self.pieces[n];
            let (whole, away) = (area(piece), far(piece));
            let (small, big) = (wanted.big)(away);
            // The smaller it is, the easier that it stays as it is.
            let stays = ((big / whole).ln() / (big / small).ln()).clamp(0.0, 1.0);
            let stays = heart(piece).is_some() && chance.next() < stays.powf(0.6);
            if stays || whole < DUST {
                n += 1;
                continue;
            }
            let Some((places, two)) = self.across(n, wanted.from, chance) else {
                n += 1;
                continue;
            };
            self.cracks.push(Self::at_once(&places, away, chance));
            self.pieces.splice(n..=n, two);
        }
        for _ in 0..wanted.chips {
            self.chip(wanted.from, chance);
        }
    }

    /// A corner of a piece that breaks off: the nearer the blow, the sooner it is that one.
    fn chip(&mut self, from: Option<Vec2>, chance: &mut Chance) {
        let mut found: Option<(f32, usize, usize)> = None;
        let tries = if from.is_some() { 4 } else { 1 };
        for _ in 0..tries {
            let which = (chance.next() * self.pieces.len() as f32) as usize;
            let which = which.min(self.pieces.len() - 1);
            let corner = (chance.next() * self.pieces[which].len() as f32) as usize;
            let corner = corner.min(self.pieces[which].len() - 1);
            let far = from.map_or(1.0, |from| self.pieces[which][corner].distance(from));
            if found.is_none_or(|(least, ..)| far < least) {
                found = Some((far, which, corner));
            }
        }
        let Some((far, which, corner)) = found else {
            return;
        };
        let piece = &self.pieces[which];
        let (many, at) = (piece.len(), piece[corner]);
        let (before, after) = (
            piece[(corner + many - 1) % many],
            piece[(corner + 1) % many],
        );
        let long = chance.from(0.012, 0.055);
        let on = |other: Vec2, chance: &mut Chance| {
            let most = at.distance(other) * 0.8;
            at + (other - at).normalize_or_zero() * (long * chance.from(0.6, 1.4)).min(most)
        };
        let (a, b) = (on(before, chance), on(after, chance));
        let bent = a.lerp(b, chance.from(0.35, 0.65)) + (b - a).perp() * chance.from(-0.12, 0.12);
        let out = side_of(piece, b);
        let two = part(piece, &[a, bent, b], out);
        let fits = |part: &Vec<Vec2>| (3..=MOST).contains(&part.len()) && heart(part).is_some();
        let whole = area(piece);
        let same = (area(&two[0]) + area(&two[1]) - whole).abs() < whole * 1e-3;
        if same && two.iter().all(fits) && two.iter().all(|part| area(part) > 4e-5) {
            self.cracks.push(Self::at_once(&[a, bent, b], far, chance));
            self.pieces.splice(which..=which, two);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const HALF: Vec2 = Vec2::new(0.70, 0.90);
    const BLOW: Vec2 = Vec2::new(0.19, 0.08);

    fn broken(seed: u32) -> Pane {
        let mut chance = Chance::new(seed);
        let mut pane = Pane::new(HALF);
        let ways = [
            (2.4, (0.0, 0.36, 0.84)),
            (-1.2, (0.2, 0.38, 0.84)),
            (0.4, (0.44, 0.40, 0.84)),
        ];
        let arms = pane.hit(BLOW, &ways, &mut chance);
        assert!(arms.len() >= 2, "{seed}");
        pane.fork(arms[0], 2, (0.34, 0.84), &mut chance);
        let big = |far: f32| (0.002, 0.05 + 0.17 * far.min(1.0));
        let wanted = Wanted {
            from: Some(BLOW),
            big: &big,
            chips: 24,
        };
        pane.shatter(&wanted, &mut chance);
        pane
    }

    const SEEDS: [u32; 6] = [7, 11, 31, 88, 900, 74_589];

    /// Together they are the pane, with nothing missing and nothing twice; a few of them are
    /// big, and most aren't. And the triangles of each meet inside of it.
    #[test]
    fn the_pieces_are_the_pane() {
        for seed in SEEDS {
            let pane = broken(seed);
            let areas: Vec<f32> = pane.pieces.iter().map(|piece| area(piece)).collect();
            let whole: f32 = areas.iter().sum();
            assert!(
                (whole / (4.0 * HALF.x * HALF.y) - 1.0).abs() < 0.01,
                "{whole}"
            );
            assert!(pane.pieces.iter().all(|p| (3..=MOST).contains(&p.len())));
            let hollow = pane.pieces.iter().filter(|piece| heart(piece).is_none());
            assert!(hollow.count() * 50 <= areas.len(), "{seed}");
            assert!((20..=260).contains(&areas.len()), "{seed}: {}", areas.len());
        }
    }

    /// The sides of each piece are cracks, or where the pane ends: nothing else parts them.
    #[test]
    fn the_cracks_draw_the_pieces() {
        for seed in SEEDS {
            let pane = broken(seed);
            let on_a_crack = |p: Vec2| {
                pane.cracks.iter().any(|crack| {
                    crack.windows(2).any(|two| {
                        let (a, way) = (two[0].0, two[1].0 - two[0].0);
                        let share = (p - a).dot(way) / way.length_squared().max(1e-12);
                        p.distance(a + way * share.clamp(0.0, 1.0)) < 3e-3
                    })
                })
            };
            let ends = |p: Vec2| (HALF - p.abs()).min_element() < 1e-3;
            let (mut looked, mut lost) = (0, 0);
            for piece in &pane.pieces {
                for (n, a) in piece.iter().enumerate() {
                    let middle = a.lerp(piece[(n + 1) % piece.len()], 0.5);
                    looked += 1;
                    lost += usize::from(!on_a_crack(middle) && !ends(middle));
                }
            }
            assert!(lost * 20 < looked, "{seed}: {lost} of {looked}");
        }
    }

    /// None is anywhere before what it leaves: it starts at the blow, where the pane ends or
    /// on another that is already there.
    #[test]
    fn a_crack_leaves_another_that_was_there() {
        for seed in SEEDS {
            let pane = broken(seed);
            for (k, crack) in pane.cracks.iter().enumerate() {
                assert!(crack.windows(2).all(|two| two[0].1 <= two[1].1 + 1e-6));
                assert!(crack.iter().all(|(_, when)| (0.0..=1.0).contains(when)));
                let (from, starts) = crack[0];
                if from.distance(BLOW) < 1e-4 || starts >= AT_ONCE {
                    continue;
                }
                let others = pane.cracks.iter().enumerate().filter(|(n, _)| *n != k);
                let mut there = others.flat_map(|(_, other)| other);
                let leaves = there.any(|(p, when)| p.distance(from) < 1e-3 && *when <= starts);
                assert!(leaves, "{seed}: {from} at {starts}");
            }
        }
    }

    /// Until the last moment there are only a few of them, and long.
    #[test]
    fn few_of_them_come_before_the_rest() {
        for seed in SEEDS {
            let pane = broken(seed);
            let first = pane.cracks.iter().filter(|crack| crack[0].1 < AT_ONCE);
            let long = first.filter(|crack| {
                let places: Vec<Vec2> = crack.iter().map(|(p, _)| *p).collect();
                lengths(&places).last().copied().unwrap_or_default() > 0.05
            });
            assert!((2..=6).contains(&long.count()), "{seed}");
        }
    }
}
