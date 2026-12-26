//! What flies: at the end, the panes in pieces with their cracks and their dust, the
//! lightning, the sparks of the cable and the museum's leaflets; and always, the water of
//! the fountain. Here is only what each is like and how it is thrown; when, and how time
//! goes meanwhile, is in `ending.rs`.

use std::f32::consts::{FRAC_PI_2, TAU};

use glam::{Vec2, Vec3};

use crate::ending::{
    area, broken, on_the_cable, since, stands, Chance, Flight, How, Look, Pile, BROKEN, CASE,
    CRACKS, G, HALF, HEART, HIGH, LONG, LOW, MENDED, PIECES, RIM, RUN, TURN, TURNS, WATER,
};
use crate::museum::{Fountain, Threads};
use crate::scene::Shape;

const GLOWS: u32 = 4096;
const SHEETED: u32 = crate::slip::SHEETED;
/// A thread of water: `case.vert` makes it run and break into drops.
const THREAD: u32 = 4_194_304;
/// A splinter, a sheet of paper, and sparks that go from white to red as they shrink.
const SPLINTER: u32 = 16_777_216;
const PAPER: u32 = 33_554_432;
const COOLS: u32 = 67_108_864;
/// A crack in a pane, that is only there once it has got that far.
const CRACK: u32 = 134_217_728;

/// What is being put together, for each of the ones here to add its own.
pub struct Heap<'a> {
    pub pile: &'a mut Pile,
    pub shapes: &'a mut Vec<Shape>,
    pub flights: &'a mut Vec<Flight>,
    /// How many flights there are before these.
    pub slots: usize,
    pub chance: &'a mut Chance,
}

impl Heap<'_> {
    fn slot(&self) -> usize {
        self.slots + self.flights.len()
    }

    /// Where a shape begins, for whoever puts its pieces one by one.
    pub fn open(&self) -> (usize, u32) {
        (self.slot(), self.pile.here())
    }

    /// All since then are sparks: see `spark`.
    pub fn close_sparks(&mut self, (slot, from): (usize, u32)) {
        let shape = self
            .pile
            .shape(from, (1, GLOWS | COOLS, 0), Some((slot, 18)));
        self.shapes.push(shape);
    }

    /// All since then are bits of glass, drawn as any other: see `chip`.
    pub fn close_glass(&mut self, (slot, from): (usize, u32)) {
        let shape = self.pile.shape(from, (2, 0, 0), Some((slot, 6)));
        self.shapes.push(shape);
    }
}

/// A bit of glass: three corners, and as thin as nothing.
///
/// `light`: what is said of it, that for a splinter isn't its light: see `told`.
pub fn chip(heap: &mut Heap, pivot: Vec3, size: f32, how: How, light: Vec3) {
    let look = Look {
        still: light,
        ..told(0.0, 0.0)
    };
    let chance = &mut *heap.chance;
    let (a, b) = (chance.from(0.0, TAU), chance.from(1.6, 2.5));
    let three = [a, a + b, a + b + chance.from(1.5, 2.3)].map(|angle| {
        let flat = Vec2::from_angle(angle) * size * chance.from(0.6, 1.2);
        pivot + flat.extend(0.0)
    });
    heap.flights.push(Flight::new(pivot, how));
    for (way, order) in [(1.0, [0, 1, 2]), (-1.0, [0, 2, 1])] {
        for k in order {
            heap.pile.push(three[k], Vec3::Z * way, look);
        }
    }
}

/// A thin lozenge, along the way it flies: longer the faster it goes, and thicker the
/// heavier it is, from nought to one.
///
/// `far`: from about how many metres it is seen. One as thin as it really is would fall
/// between two points of the screen, where the eye would see it all the same.
pub fn spark(heap: &mut Heap, pivot: Vec3, how: How, (fast, heavy): (f32, f32), far: f32) {
    heap.flights.push(Flight::new(pivot, how));
    let chance = &mut *heap.chance;
    let seen = (far / 2.5).max(1.0);
    let wide = (0.00055 + 0.0012 * heavy + 0.0003 * chance.next()) * seen.powf(0.9);
    let long = (0.0035 + 0.0065 * fast * chance.from(0.4, 1.0)) * (1.0 - 0.4 * heavy);
    let long = long * seen.powf(0.8);
    let look = Look {
        diffuse: [0; 3],
        shine: [0, 0, 0, 255],
        still: Vec3::splat(chance.from(26.0, 58.0)) * seen.powf(0.6),
    };
    let ring =
        |k: usize| pivot + (Vec2::from_angle(k as f32 * TAU / 3.0) * wide).extend(long * 0.3);
    for k in 0..3 {
        let (a, b) = (ring(k), ring(k + 1));
        heap.pile.flat([a, b, pivot + Vec3::Z * long], look);
        heap.pile.flat([b, a, pivot - Vec3::Z * long], look);
    }
}

/// As many corners as the biggest splinter can have.
pub const MOST: usize = 9;
/// Of a case's glass, in metres.
const THICK: f32 = 0.0048;
/// `glass.frag` counts how far from its edge each point of a splinter is in these.
const GROUND: f32 = 0.030;

/// The least a way passes from where one looks, over all of the time it is in the air; and
/// whether it ever gets between the eye and the S.
fn clears(pivot: Vec3, way: Vec3) -> (f32, bool) {
    let steps = (0..=40).map(|k| BROKEN + 0.1 + (MENDED - BROKEN) * k as f32 / 40.0);
    steps.fold((f32::MAX, false), |(least, covers), now| {
        let gone = since(now).max(0.0);
        let at = pivot + crate::ending::fallen(way * (1.0 - 0.3 * gone), gone);
        let eye = stands(now);
        (
            least.min(at.distance(eye)),
            covers || is_before_the_s(eye, at, 0.94),
        )
    })
}

/// Whether what is there is seen over the S, or right beside it: `near`, the cosine of how
/// far aside.
fn is_before_the_s(eye: Vec3, at: Vec3, near: f32) -> bool {
    let (to_it, to_the_s) = (at - eye, HEART - eye);
    let aside = to_it.normalize_or_zero().dot(to_the_s.normalize_or_zero());
    to_it.length() < to_the_s.length() && aside > near
}

/// So that it doesn't land before all of it goes back.
fn lifted(pivot: Vec3, mut way: Vec3) -> Vec3 {
    let last = since(TURNS);
    let slowed = 1.0 - 0.3 * last;
    let low = pivot.z + crate::ending::fallen(way * slowed, last).z;
    // On the parapet, or over the water inside it.
    way.z += (0.75 - low).max(0.0) / (slowed * last);
    way
}

/// The five panes of the case. Each: its middle, which way its own across and up go, and
/// half its size.
fn panes() -> Vec<(Vec3, Vec3, Vec3, Vec2)> {
    let turn = Vec2::from_angle(TURN);
    let (middle, tall) = ((LOW + HIGH) / 2.0, (HIGH - LOW) / 2.0);
    let mut panes: Vec<_> = (0..4)
        .map(|k| {
            let out = turn.rotate(Vec2::from_angle(k as f32 * FRAC_PI_2));
            let at = (CASE + out * HALF).extend(middle);
            (at, out.perp().extend(0.0), Vec3::Z, Vec2::new(HALF, tall))
        })
        .collect();
    let (x, y) = (turn.extend(0.0), turn.perp().extend(0.0));
    panes.push((CASE.extend(HIGH), x, y, Vec2::splat(HALF)));
    panes
}

/// The five panes in pieces: each with its two faces and its edge, as thick as it was. And
/// the cracks there are between them before they part.
///
/// Of the ones behind the S, seen through all the others, there are fewer; and some of the
/// biggest come forward, past whoever looks, which is where a piece of glass is seen well.
pub fn splinters(heap: &mut Heap) {
    let looks = (stands(TURNS) - HEART).truncate().normalize_or(Vec2::X);
    let (slot, from) = (heap.slot(), heap.pile.here());
    let mut cracks = Vec::new();
    for (at, across, up, half) in panes() {
        let out = across.cross(up);
        let chance = &mut *heap.chance;
        let hit = Vec2::new(chance.from(-0.16, 0.16), chance.from(-0.20, 0.12));
        let place = |p: Vec2| at + across * p.x + up * p.y;
        let furthest = half.length() + hit.length();
        // From nought, before whoever looks, to one, behind the S.
        let behind = 0.5 - 0.5 * out.truncate().dot(looks);
        for piece in broken(half, hit, chance) {
            for (n, a) in piece.iter().enumerate() {
                let b = piece[(n + 1) % piece.len()];
                // Each is of two pieces, and once will do.
                if a.x < b.x || (a.x == b.x && a.y < b.y) {
                    let far = |p: Vec2| p.distance(hit) / furthest;
                    cracks.push((place(*a), place(b), out, [far(*a), far(b)]));
                }
            }
            if chance.next() < 0.62 * ((behind - 0.55) / 0.45).max(0.0) {
                continue;
            }
            let own = piece.iter().sum::<Vec2>() / piece.len() as f32;
            let big = area(&piece).sqrt();
            let pivot = place(own);
            // From the middle, faster the nearer the blow and the smaller it is.
            let near = 1.0 - (own.distance(hit) / 1.2).min(1.0);
            let away = across * (own.x - hit.x) + up * (own.y - hit.y);
            let fast = chance.from(1.0, 2.4) + 2.2 * near * chance.next() + 0.10 / (big + 0.05);
            let mut way = out * fast + away * chance.from(0.8, 2.0) + chance.way() * 0.35;
            if behind < 0.35 && big > 0.12 && chance.next() < 0.30 {
                way = out * chance.from(3.6, 5.6) + away * chance.from(2.2, 3.4);
            }
            let mut way = lifted(pivot, way);
            // None comes at whoever looks, the more so the bigger it is, nor covers the S.
            for _ in 0..10 {
                let (least, covers) = clears(pivot, way);
                if least > 0.45 + 1.6 * big && !(covers && big > 0.10) {
                    break;
                }
                // Further aside, and slower towards the eye.
                let ahead = way.truncate().dot(looks).max(0.0);
                way -= (looks * ahead * 0.35).extend(0.0);
                way = lifted(pivot, way + away * 0.5);
            }
            let spin = chance.from(1.2, 4.2) + 0.30 / (big + 0.04);
            let axis = chance.way();
            heap.flights
                .push(Flight::new(pivot, How::Thrown { way, axis, spin }));
            splinter(heap.pile, &piece, own, place, out);
        }
    }
    let each = MOST as u32 * 12;
    let shape = heap
        .pile
        .shape(from, (2, SPLINTER, PIECES), Some((slot, each)));
    heap.shapes.push(shape);
    let from = heap.pile.here();
    for (a, b, out, far) in cracks {
        crack(heap.pile, (a, b), out, far);
    }
    let shape = heap.pile.shape(from, (2, CRACK | SHEETED, CRACKS), None);
    heap.shapes.push(shape);
}

/// A crack from one place to another of a pane, seen from both sides of it: at each end,
/// `far`, how far from where it was hit that is, as a share of all there is. The nearer the
/// blow, the wider.
fn crack(pile: &mut Pile, (a, b): (Vec3, Vec3), out: Vec3, far: [f32; 2]) {
    let aside = (b - a).cross(out).normalize_or(Vec3::Z);
    let wide = far.map(|far| aside * (0.0016 - 0.0009 * far));
    let four = [(a, wide[0], 0), (b, wide[1], 1)];
    let corners = four.map(|(at, wide, n)| [(at - wide, far[n]), (at + wide, far[n])]);
    for (way, order) in [(1.0, [0, 1, 2, 2, 1, 3]), (-1.0, [0, 2, 1, 1, 2, 3])] {
        let base = pile.many();
        for (at, far) in corners.as_flattened() {
            // A hair out of the glass, that is as flat as they are.
            pile.corner(
                *at + out * way * 0.0012,
                out * way,
                [*far, 0.0],
                told(0.0, 0.0),
            );
        }
        pile.order.extend(order.map(|n| base + n));
    }
}

/// What is said of each corner of a splinter instead of its light: see `glass.frag`.
fn told(inwards: f32, edge: f32) -> Look {
    Look {
        diffuse: [255; 3],
        shine: [56, 56, 56, 8],
        still: Vec3::new(inwards, edge, 0.0),
    }
}

fn splinter(pile: &mut Pile, piece: &[Vec2], own: Vec2, place: impl Fn(Vec2) -> Vec3, out: Vec3) {
    let many = piece.len();
    // How far its middle is from its nearest side.
    let nearest = (0..many).map(|k| {
        let (a, b) = (piece[k], piece[(k + 1) % many]);
        (b - a).normalize_or_zero().perp_dot(own - a).abs()
    });
    let deep = nearest.fold(f32::MAX, f32::min) / GROUND;
    let half = out * (THICK / 2.0);
    let round: f32 = (0..many)
        .map(|k| piece[k].perp_dot(piece[(k + 1) % many]))
        .sum();
    for k in 0..MOST {
        // The sides it doesn't have are as small as nothing.
        let (a, b) = if k < many {
            (k, (k + 1) % many)
        } else {
            (0, 0)
        };
        let (a, b) = if round < 0.0 { (b, a) } else { (a, b) };
        let (p, q, m) = (place(piece[a]), place(piece[b]), place(own));
        for (side, one, other) in [(1.0, p, q), (-1.0, q, p)] {
            for (at, inwards) in [(m, deep), (one, 0.0), (other, 0.0)] {
                pile.push(at + half * side, out * side, told(inwards, 0.0));
            }
        }
        let beside = (q - p).cross(out).normalize_or(out);
        for at in [p - half, q - half, q + half, p - half, q + half, p + half] {
            pile.push(at, beside, told(0.0, 1.0));
        }
    }
}

/// What a pane leaves besides its pieces: chips as big as a nail and dust that only shows
/// where it catches the light. They go further than the rest, and turn faster.
pub fn dust(heap: &mut Heap) {
    let turn = Vec2::from_angle(TURN);
    let (slot, from) = (heap.slot(), heap.pile.here());
    for n in 0..1500 {
        let chance = &mut *heap.chance;
        let side = n % 9;
        let (aside, up) = (chance.from(-0.95, 0.95) * HALF, chance.from(0.05, 0.98));
        let (pivot, out) = if side < 8 {
            let out = turn.rotate(Vec2::from_angle((side % 4) as f32 * FRAC_PI_2));
            let at = CASE + out * HALF + out.perp() * aside;
            (at.extend(LOW + (HIGH - LOW) * up), out.extend(0.0))
        } else {
            let at = CASE + Vec2::new(aside, (up * 2.0 - 1.0) * HALF).rotate(turn);
            (at.extend(HIGH), Vec3::Z)
        };
        // Many more of the smallest.
        let size = 0.0011 + 0.0110 * chance.next().powi(5);
        let fast = chance.from(0.4, 5.2) * (1.0 - size * 30.0);
        let mut way = lifted(pivot, out * fast + chance.way() * chance.from(0.3, 1.6));
        for _ in 0..6 {
            if clears(pivot, way).0 > 0.45 {
                break;
            }
            way = lifted(pivot, way * 0.7);
        }
        let how = How::Thrown {
            way,
            axis: chance.way(),
            spin: chance.from(4.0, 22.0),
        };
        // As far from its edge as one can be, and it isn't one.
        chip(heap, pivot, size, how, Vec3::X);
    }
    let shape = heap
        .pile
        .shape(from, (2, SPLINTER, PIECES), Some((slot, 6)));
    heap.shapes.push(shape);
}

/// Lightning inside the glass of the valve, from its S to its wall, as it goes white: one
/// after another, each in its own place, so that nothing flashes; and the last ones, that
/// are left there as all stops.
pub fn lightning(heap: &mut Heap) {
    const PARTS: usize = 9;
    const COMES_AND_GOES: usize = 16;
    const STAYS: usize = 5;
    // As far as the wall of the glass, and as high as the S (`last_valve.py`).
    const WALL: f32 = 0.355;
    const TALL: f32 = 0.36;
    let (slot, from) = (heap.slot(), heap.pile.here());
    let look = Look {
        diffuse: [0; 3],
        shine: [0, 0, 0, 255],
        still: Vec3::new(34.0, 40.0, 52.0),
    };
    for n in 0..COMES_AND_GOES + STAYS {
        let chance = &mut *heap.chance;
        // Each a third of a turn from the one before, more or less.
        let round = Vec2::from_angle(n as f32 * 2.4 + chance.from(-0.4, 0.4));
        let foot = HEART + (round * 0.05).extend(chance.from(-0.8, 0.8) * TALL);
        let end = HEART + (round * WALL).extend(chance.from(-1.0, 1.1) * TALL);
        let how = if n < COMES_AND_GOES {
            How::Arc {
                born: -2.0 + 1.85 * n as f32 / COMES_AND_GOES as f32,
                life: chance.from(0.16, 0.30),
            }
        } else {
            How::Arc {
                born: chance.from(-0.16, -0.06),
                life: 0.8,
            }
        };
        heap.flights.push(Flight::new(foot, how));
        let line: Vec<Vec3> = (0..=PARTS)
            .map(|k| {
                let share = k as f32 / PARTS as f32;
                // It leaves the straight way in the middle, and never at its ends.
                let off = chance.way() * 0.040 * (share * (1.0 - share) * 4.0).sqrt();
                foot.lerp(end, share) + off
            })
            .collect();
        for two in line.windows(2) {
            let along = (two[1] - two[0]).normalize_or(Vec3::Z);
            let (side, other) = along.any_orthonormal_pair();
            let ring = |k: usize| {
                let turned = Vec2::from_angle(k as f32 * TAU / 3.0) * 0.0030;
                side * turned.x + other * turned.y
            };
            for k in 0..3 {
                let (a, b) = (ring(k), ring(k + 1));
                heap.pile.flat([two[0] + a, two[0] + b, two[1] + b], look);
                heap.pile.flat([two[0] + a, two[1] + b, two[1] + a], look);
            }
        }
    }
    let each = PARTS as u32 * 18;
    let shape = heap.pile.shape(from, (1, GLOWS, 0), Some((slot, each)));
    heap.shapes.push(shape);
}

/// What runs along the cable, a few at a time, thrown aside and up, and what the S lets
/// go of as it bursts. None as another: most are a thread that lasts nothing, and a few
/// are heavy, bounce three times and go out red on the floor.
pub fn sparks(heap: &mut Heap) {
    const RUNNING: usize = 420;
    const BURST: usize = 160;
    let (slot, from) = (heap.slot(), heap.pile.here());
    for n in 0..RUNNING + BURST {
        let chance = &mut *heap.chance;
        let heavy = chance.next().powi(4);
        let round = Vec2::from_angle(chance.from(0.0, TAU));
        let (born, pivot, way) = if n < RUNNING {
            // By spurts, and not one after another.
            let along = n as f32 / RUNNING as f32;
            let spurt = (along * 26.0).floor() / 26.0 + chance.next().powi(2) * 0.030;
            let born = -RUN * (1.0 - spurt.min(0.995));
            let way = round * chance.from(0.2, 1.9);
            let way = way.extend(chance.from(0.5, 2.9));
            (born, on_the_cable((born + RUN) / RUN), way)
        } else {
            let way = round * chance.from(0.8, 4.2);
            let pivot = HEART + Vec3::new(0.0, 0.0, chance.from(0.1, 0.34));
            (
                chance.from(-0.05, 0.02),
                pivot,
                way.extend(chance.from(0.4, 4.2)),
            )
        };
        let how = How::Spark {
            born,
            way,
            floor: under(pivot),
            life: chance.from(0.22, 0.75) + 0.75 * heavy,
        };
        spark(heap, pivot, how, (way.length(), heavy), 4.4);
    }
    heap.close_sparks((slot, from));
}

/// How high what there is right under a place is, near the fountain: the stone the case
/// stands on, the water, the parapet or the floor.
pub fn under(at: Vec3) -> f32 {
    match at.truncate().distance(CASE) {
        far if far < 1.0 => LOW + 0.003,
        far if far < RIM - 0.40 => WATER,
        far if far < RIM => 0.403,
        _ => 0.004,
    }
}

type Ink = [f32; 3];
/// What is printed on a sheet, across and down it, and in which of its rows.
type Print = fn(f32, f32, usize) -> Ink;
const CREAM: Ink = [208.0, 199.0, 176.0];
const DARK: Ink = [46.0, 40.0, 38.0];
const RED: Ink = [124.0, 30.0, 24.0];

/// The museum's leaflet, that unfolds in three: its name, its S and what one reads.
fn leaflet(u: f32, v: f32, row: usize) -> Ink {
    let margin = (0.08..0.92).contains(&u);
    if v < 0.15 {
        let title = (0.045..0.075).contains(&v) && (0.12..0.86).contains(&u);
        let under = (0.095..0.115).contains(&v) && (0.12..0.60).contains(&u);
        return if title || under { CREAM } else { RED };
    }
    if (0.19..0.47).contains(&v) && margin {
        // The S, alight over the dark.
        let p = Vec2::new((u - 0.5) * 0.10 / 0.028, (0.33 - v) * 0.21 / 0.028);
        let (high, low) = (p - Vec2::Y * 0.42, p + Vec2::Y * 0.42);
        let on_high = (high.length() - 0.42).abs() < 0.12 && !(high.x > 0.05 && high.y < 0.0);
        let on_low = (low.length() - 0.42).abs() < 0.12 && !(low.x < -0.05 && low.y > 0.0);
        return if on_high || on_low {
            [236.0, 140.0, 52.0]
        } else {
            [28.0, 30.0, 40.0]
        };
    }
    let ends = 0.55 + 0.36 * ((row * 7 % 5) as f32 / 4.0);
    let line = v > 0.51 && v < 0.94 && row.is_multiple_of(2) && !row.is_multiple_of(10);
    if line && (0.08..ends).contains(&u) {
        DARK
    } else {
        CREAM
    }
}

/// A ticket, with the piece that is torn off when one comes in.
fn ticket(u: f32, v: f32, row: usize) -> Ink {
    const PINK: Ink = [204.0, 146.0, 104.0];
    let torn = (v - 0.72).abs() < 0.012 && ((u * 20.0) as usize).is_multiple_of(2);
    let border = !(0.07..0.93).contains(&u) || !(0.035..0.965).contains(&v);
    let name = (0.10..0.17).contains(&v) && (0.18..0.82).contains(&u);
    let number = (0.80..0.89).contains(&v) && (0.25..0.75).contains(&u);
    let small = (0.26..0.60).contains(&v) && row.is_multiple_of(3) && (0.18..0.74).contains(&u);
    match () {
        () if torn || name || small => DARK,
        () if number => RED,
        () if border => [170.0, 110.0, 78.0],
        () => PINK,
    }
}

/// The plan of the museum that is handed out at the door, in white on blue.
fn plan(u: f32, v: f32, _row: usize) -> Ink {
    const BLUE: Ink = [34.0, 62.0, 112.0];
    const PALE: Ink = [206.0, 214.0, 220.0];
    // Its rooms, as `plan.py` has them: left, low, right and high, out of 28 by 38 metres.
    const ROOMS: [[f32; 4]; 4] = [
        [0.0, 0.0, 10.0, 8.0],
        [0.0, 8.0, 10.0, 28.0],
        [0.0, 28.0, 28.0, 37.6],
        [12.0, 10.0, 28.0, 26.0],
    ];
    let at = Vec2::new((u - 0.10) * 35.0, (0.88 - v) * 50.0);
    let wall = ROOMS.iter().any(|[left, low, right, high]| {
        let (x, y) = (
            (left..=right).contains(&&at.x),
            (low..=high).contains(&&at.y),
        );
        let by_x = (at.x - left).abs().min((at.x - right).abs()) < 0.75;
        let by_y = (at.y - low).abs().min((at.y - high).abs()) < 0.60;
        (y && by_x) || (x && by_y)
    });
    let island = (at - Vec2::new(20.0, 18.0)).length() < 2.6;
    let title = (0.035..0.060).contains(&v) && (0.10..0.62).contains(&u);
    if wall || title {
        PALE
    } else if island {
        [236.0, 150.0, 60.0]
    } else {
        BLUE
    }
}

/// Leaflets, tickets and plans of the museum, and dry leaves: a few go along the floor,
/// and at the end all of them go round the S. Never before the eyes of whoever looks.
pub fn papers(heap: &mut Heap) {
    for (many, leaf) in [(54, false), (44, true)] {
        let (across, down) = if leaf { (8, 10) } else { (20, 44) };
        let (slot, from) = (heap.slot(), heap.pile.here());
        for n in 0..many {
            let (pivot, how) = blown(heap.chance, n);
            heap.flights.push(Flight::new(pivot, how));
            sheet(heap, n, leaf, (across, down), pivot);
        }
        let each = (across * down * 6) as u32;
        let flags = if leaf { 0 } else { PAPER };
        let shape = heap.pile.shape(from, (1, flags, 0), Some((slot, each)));
        heap.shapes.push(shape);
    }
}

/// One of them, bent as it will: `n` says what it is.
fn sheet(heap: &mut Heap, n: usize, leaf: bool, (across, down): (usize, usize), pivot: Vec3) {
    let chance = &mut *heap.chance;
    let (print, wide, tall): (Print, f32, f32) = match n % 7 {
        0 | 2 | 4 => (leaflet, 0.050, 0.105),
        1 | 5 => (plan, 0.074, 0.105),
        _ => (ticket, 0.027, 0.062),
    };
    let (wide, tall) = if leaf {
        (chance.from(0.020, 0.032), chance.from(0.032, 0.052))
    } else {
        (wide, tall)
    };
    let turn = Vec2::from_angle(chance.from(0.0, TAU));
    let (roll, curl) = (chance.from(-2.4, 2.4), chance.from(0.6, 1.9));
    let (askew, wave) = (chance.from(-0.6, 0.6), chance.from(0.0, TAU));
    let folds = !leaf && n % 7 != 3 && n % 7 != 6;
    let point = |i: usize, j: usize| {
        let (u, v) = (i as f32 / across as f32, j as f32 / down as f32);
        let (x, y) = (2.0 * u - 1.0, 1.0 - 2.0 * v);
        // A leaf is narrow at its ends, and its rim has teeth.
        let teeth = 1.0 - 0.10 * (j % 2) as f32;
        let narrow = if leaf {
            (1.0 - y * y).max(0.0).powf(0.62) * teeth
        } else {
            1.0
        };
        let flat = turn.rotate(Vec2::new(x * wide * narrow, y * tall));
        // Rolled along one side and lifted by a corner, as paper that has been in a hand.
        let along = y + askew * x;
        let mut up = tall * 0.30 * curl * (along * roll * 0.5).cos().mul_add(-1.0, 1.0);
        up += tall * 0.05 * (along * 4.0 + wave).sin() * (x * 1.6 + wave).cos();
        if folds {
            let third = ((v * 3.0).fract() - 0.5).abs();
            up += tall * 0.10 * (third - 0.25);
        }
        if leaf {
            up += wide * 0.35 * x.abs();
        }
        pivot + flat.extend(up)
    };
    let tone = chance.from(0.82, 1.0);
    let browns = [[112.0, 66.0, 28.0], [134.0, 88.0, 34.0], [86.0, 50.0, 26.0]];
    let still = Vec3::new(0.022, 0.029, 0.040);
    for i in 0..across {
        for j in 0..down {
            let (u, v) = (
                (i as f32 + 0.5) / across as f32,
                (j as f32 + 0.5) / down as f32,
            );
            let ink: Ink = if leaf {
                // Its rib, paler, and what is between darker by the rim.
                let rib = (u - 0.5).abs() < 0.07;
                browns[n % 3].map(|c: f32| if rib { c * 1.5 } else { c * (0.75 + 0.25 * v) })
            } else {
                print(u, v, j)
            };
            let look = Look {
                diffuse: ink.map(|c| (c * tone).min(255.0) as u8),
                shine: [40, 40, 40, 200],
                still,
            };
            let corners = [(i, j + 1), (i + 1, j + 1), (i + 1, j), (i, j)];
            let normals = corners.map(|(i, j)| {
                let (a, b) = (i.max(1).min(across - 1), j.max(1).min(down - 1));
                let x = point(a + 1, b) - point(a - 1, b);
                let y = point(a, b - 1) - point(a, b + 1);
                x.cross(y).normalize_or(Vec3::Z)
            });
            let places = corners.map(|(i, j)| point(i, j));
            for [a, b, c] in [[0, 1, 2], [0, 2, 3]] {
                for k in [a, b, c] {
                    heap.pile.push(places[k], normals[k], look);
                }
            }
        }
    }
}

/// Where it lies and how the air takes it: again, until it comes neither near whoever
/// looks nor between them and the S.
fn blown(chance: &mut Chance, n: usize) -> (Vec3, How) {
    let mut last = None;
    for _ in 0..60 {
        // On the floor, and not on the water: by the parapet, or by the walls.
        let place = if n % 5 < 3 {
            Vec2::from_angle(chance.from(0.0, TAU)) * chance.from(RIM + 0.15, 5.6)
        } else {
            let side = Vec2::from_angle((n % 4) as f32 * FRAC_PI_2);
            side.rotate(Vec2::new(chance.from(5.8, 6.6), chance.from(-4.8, 4.8)))
        };
        let pivot = (CASE + place).extend(0.004);
        let how = How::Blown {
            from: if n.is_multiple_of(9) {
                -7.0
            } else {
                chance.from(-4.2, -0.6)
            },
            far: place.length(),
            angle: place.to_angle(),
            high: chance.from(0.5, 3.1),
            pace: chance.from(0.35, 0.85),
            axis: chance.way(),
            spin: chance.from(1.0, 3.4),
        };
        let covers = |k: usize| {
            let now = LONG * k as f32 / 120.0;
            let (eye, at) = (stands(now), Flight::new(pivot, how).when(since(now)));
            // By the S, that lights the whole room, it would be a white stain.
            at.distance(eye) < 1.0 || at.distance(HEART) < 1.6 || is_before_the_s(eye, at, 0.93)
        };
        last = Some((pivot, how));
        if !(0..120).any(covers) {
            break;
        }
    }
    last.unwrap_or((
        CASE.extend(0.0),
        How::Hinged {
            axis: Vec3::Z,
            open: 0.0,
        },
    ))
}

/// What water is like, so thin that it only shows by what it reflects.
const OF_WATER: Look = Look {
    diffuse: [255; 3],
    shine: [44, 44, 44, 6],
    // Hardly any light of its own: with more, it would seem to be of plastic.
    still: Vec3::new(0.0007, 0.0010, 0.0013),
};
/// How many corners each drop has: see `drop`.
const A_DROP: u32 = 90;

/// The water of the fountain, that falls from its drum into its bowl and from its bowl
/// into its pool: its threads, the drops that go with them and what they splash. `slots`,
/// how many ways there are already.
pub fn fountain(pile: &mut Pile, slots: usize, of: &Fountain) -> (Vec<Shape>, Vec<Flight>) {
    let (mut shapes, mut flights) = (Vec::new(), Vec::new());
    let mut chance = Chance::new(77_191);
    let mut heap = Heap {
        pile,
        shapes: &mut shapes,
        flights: &mut flights,
        slots,
        chance: &mut chance,
    };
    for some in &of.threads {
        threads(&mut heap, of.middle, some);
    }
    let (slot, from) = (heap.slot(), heap.pile.here());
    for some in &of.threads {
        let (_, far) = some.lands();
        for n in 0..some.many * 14 {
            let chance = &mut *heap.chance;
            let turn = ((n % some.many) as f32 + some.first) * TAU / some.many as f32;
            let out = Vec2::from_angle(turn);
            if n < some.many * 8 {
                // The drops that go beside each thread and out of it, no two as big.
                let at = (of.middle + out * some.far).extend(some.high);
                let fast = some.out * chance.from(0.90, 1.12);
                let up = some.up + chance.from(-0.05, 0.08);
                let way = out * fast + out.perp() * chance.from(-0.07, 0.07);
                let (lasts, _) = Threads { up, ..*some }.lands();
                let how = How::Drip {
                    born: chance.from(0.0, 0.8),
                    way: way.extend(up),
                    every: 0.8,
                    lasts,
                };
                let wide = 0.0014 + 0.0038 * chance.next().powi(2);
                drop(&mut heap, at, wide, how);
            } else {
                let at = of.middle + out * (far + chance.from(-0.05, 0.05));
                let aside = Vec2::from_angle(chance.from(0.0, TAU)) * chance.from(0.10, 0.50);
                let how = How::Splash {
                    born: chance.from(0.0, 0.5),
                    way: aside.extend(chance.from(0.4, 1.4)),
                    every: 0.5,
                };
                let wide = 0.0011 + 0.0030 * chance.next().powi(2);
                drop(&mut heap, at.extend(some.falls_on), wide, how);
            }
        }
    }
    let shape = heap.pile.shape(from, (2, 0, 0), Some((slot, A_DROP)));
    heap.shapes.push(shape);
    (shapes, flights)
}

/// What the blow throws up out of the pool, and hangs there with all the rest.
pub fn thrown(heap: &mut Heap) {
    let (slot, from) = (heap.slot(), heap.pile.here());
    for _ in 0..220 {
        let chance = &mut *heap.chance;
        let round = Vec2::from_angle(chance.from(0.0, TAU));
        let at = CASE + round * chance.from(1.95, RIM - 0.5);
        let way = round * chance.from(-0.4, 1.1);
        let how = How::Thrown {
            way: way.extend(chance.from(3.0, 7.0)),
            axis: Vec3::Z,
            spin: 0.0,
        };
        let wide = 0.0022 + 0.0090 * chance.next().powi(3);
        drop(heap, at.extend(WATER - 0.03), wide, how);
    }
    let shape = heap.pile.shape(from, (2, 0, 0), Some((slot, A_DROP)));
    heap.shapes.push(shape);
}

/// Each of those threads, as two strands that open as they go, one thinner.
fn threads(heap: &mut Heap, middle: Vec2, some: &Threads) {
    const ALONG: usize = 44;
    const ROUND: usize = 6;
    const STRANDS: usize = 2;
    let from = heap.pile.here();
    let all = some.many * STRANDS;
    for n in 0..all {
        let turn = ((n / STRANDS) as f32 + some.first) * TAU / some.many as f32;
        let mouth = Vec2::from_angle(turn);
        // None goes as the next one, nor is as strong.
        let chance = &mut *heap.chance;
        let first = n.is_multiple_of(STRANDS);
        let (strong, spread) = if first {
            (chance.from(0.80, 1.08), 0.012)
        } else {
            (chance.from(0.35, 0.60), 0.050)
        };
        let out = Vec2::from_angle(chance.from(-spread, spread)).rotate(mouth);
        let leaves = Threads {
            out: some.out * chance.from(1.0 - 1.4 * spread, 1.0 + 1.4 * spread),
            ..*some
        };
        let (long, _) = leaves.lands();
        let side = out.perp().extend(0.0);
        let at = |t: f32| {
            let flat = middle + mouth * some.far + out * leaves.out * t;
            flat.extend(some.high + some.up * t - G / 2.0 * t * t)
        };
        let base = heap.pile.many();
        for k in 0..=ALONG {
            let t = long * k as f32 / ALONG as f32;
            let way = out.extend(0.0) * leaves.out + Vec3::Z * (some.up - G * t);
            let up = side.cross(way.normalize_or(Vec3::Z));
            // Faster, it is thinner: as much water goes by everywhere.
            let thin = (leaves.out.hypot(some.up) / way.length()).sqrt();
            for j in 0..ROUND {
                let turned = Vec2::from_angle(j as f32 * TAU / ROUND as f32);
                let normal = side * turned.x + up * turned.y;
                // Which strand it is, for `case.vert`: right in the middle of its share.
                let along = [k as f32 / ALONG as f32, (n as f32 + 0.5) / all as f32];
                let place = at(t) + normal * (some.thick * thin * strong);
                heap.pile.corner(place, normal, along, OF_WATER);
            }
        }
        for k in 0..ALONG as u32 {
            for j in 0..ROUND as u32 {
                let next = (j + 1) % ROUND as u32;
                let (a, b) = (base + k * ROUND as u32, base + (k + 1) * ROUND as u32);
                heap.pile
                    .order
                    .extend([a + j, b + j, b + next, a + j, b + next, a + next]);
            }
        }
    }
    let mut shape = heap.pile.shape(from, (2, THREAD | SHEETED, 0), None);
    // How many strands there are, and how thick the threads.
    shape.told.turn[0] = [all as f32, some.thick, 0.0];
    heap.shapes.push(shape);
}

/// A ball of water: two rings and two ends, smooth.
fn drop(heap: &mut Heap, pivot: Vec3, wide: f32, how: How) {
    heap.flights.push(Flight::new(pivot, how));
    let on = |ring: usize, j: usize| {
        let (up, out) = [(1.0, 0.0), (0.45, 0.89), (-0.45, 0.89), (-1.0, 0.0)][ring];
        let round = Vec2::from_angle((j as f32 + ring as f32 * 0.5) * TAU / 5.0) * out;
        round.extend(up)
    };
    for ring in 0..3 {
        for j in 0..5 {
            let four = [(ring, j), (ring + 1, j), (ring + 1, j + 1), (ring, j + 1)];
            let [a, b, c, d] = four.map(|(ring, j)| on(ring, j));
            for n in [a, b, c, a, c, d] {
                heap.pile.push(pivot + n * wide, n, OF_WATER);
            }
        }
    }
}
