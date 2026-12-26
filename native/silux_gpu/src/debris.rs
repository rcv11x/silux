//! What flies at the end: the panes in pieces with their dust, the sparks of the cable,
//! the museum's leaflets and the water. Here is only what each is like and how it is
//! thrown; when, and how time goes meanwhile, is in `ending.rs`.

use std::f32::consts::{FRAC_PI_2, TAU};

use glam::{Vec2, Vec3, Vec4};

use crate::ending::{
    area, broken, on_the_cable, since, stands, Chance, Flight, How, Look, Pile, BROKEN, CASE, G,
    HALF, HEART, HIGH, ISLAND, LONG, LOW, PIECES, RUN, TURN, TURNS, WATER,
};
use crate::scene::Shape;

const GLOWS: u32 = 4096;
const SHEETED: u32 = crate::slip::SHEETED;
/// A thread of water: `case.vert` makes it run and break into drops.
const THREAD: u32 = 4_194_304;
/// A splinter, a sheet of paper, and sparks that go from white to red as they shrink.
const SPLINTER: u32 = 16_777_216;
const PAPER: u32 = 33_554_432;
const COOLS: u32 = 67_108_864;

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

/// The least a way passes from where one looks, over all of the time it is in the air.
fn clears(pivot: Vec3, way: Vec3) -> f32 {
    let steps = (0..=40).map(|k| BROKEN + 0.1 + (TURNS + 1.6) * k as f32 / 40.0);
    let each = steps.map(|now| {
        let gone = since(now).max(0.0);
        let at = pivot + crate::ending::fallen(way * (1.0 - 0.3 * gone), gone);
        at.distance(stands(now))
    });
    each.fold(f32::MAX, f32::min)
}

/// So that it doesn't land before all of it goes back.
fn lifted(pivot: Vec3, mut way: Vec3) -> Vec3 {
    let last = since(BROKEN + TURNS);
    let slowed = 1.0 - 0.3 * last;
    let low = pivot.z + crate::ending::fallen(way * slowed, last).z;
    way.z += (0.2 - low).max(0.0) / (slowed * last);
    way
}

/// The five panes in pieces: each with its two faces and its edge, as thick as it was.
pub fn splinters(heap: &mut Heap) {
    let turn = Vec2::from_angle(TURN);
    let (middle, tall) = ((LOW + HIGH) / 2.0, (HIGH - LOW) / 2.0);
    // Each: its middle, which way its own across and up go, and half its size.
    let mut panes: Vec<(Vec3, Vec3, Vec3, Vec2)> = (0..4)
        .map(|k| {
            let out = turn.rotate(Vec2::from_angle(k as f32 * FRAC_PI_2));
            let at = (CASE + out * HALF).extend(middle);
            (at, out.perp().extend(0.0), Vec3::Z, Vec2::new(HALF, tall))
        })
        .collect();
    let (x, y) = (turn.extend(0.0), turn.perp().extend(0.0));
    panes.push((CASE.extend(HIGH), x, y, Vec2::splat(HALF)));
    let (slot, from) = (heap.slot(), heap.pile.here());
    for (at, across, up, half) in &panes {
        let out = across.cross(*up);
        let chance = &mut *heap.chance;
        let hit = Vec2::new(chance.from(-0.12, 0.12), chance.from(-0.10, 0.16));
        for piece in broken(*half, hit, chance) {
            let own = piece.iter().sum::<Vec2>() / piece.len() as f32;
            let big = area(&piece).sqrt();
            let place = |p: Vec2| *at + *across * p.x + *up * p.y;
            let pivot = place(own);
            // From the middle, faster the nearer the blow and the smaller it is.
            let near = 1.0 - (own.distance(hit) / 0.9).min(1.0);
            let away = *across * (own.x - hit.x) + *up * (own.y - hit.y);
            let fast = chance.from(1.1, 2.6) + 2.4 * near * chance.next() + 0.10 / (big + 0.05);
            let mut way = out * fast + away * chance.from(0.8, 2.2) + chance.way() * 0.35;
            // Towards where one looks from, only slow ones: none is to cover it all.
            let faces = way.truncate().normalize_or_zero().dot(Vec2::X);
            if faces > 0.45 {
                way *= 1.0 - 0.62 * ((faces - 0.45) / 0.55);
            }
            let mut way = lifted(pivot, way);
            // Nor to come at whoever looks, the more so the bigger it is.
            for _ in 0..8 {
                if clears(pivot, way) > 0.30 + 1.6 * big {
                    break;
                }
                way = lifted(pivot, way * Vec3::new(0.72, 0.72, 0.9));
            }
            let spin = chance.from(1.5, 5.0) + 0.35 / (big + 0.04);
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
    for n in 0..2600 {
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
        let size = 0.0007 + 0.0085 * chance.next().powi(5);
        let fast = chance.from(0.4, 5.2) * (1.0 - size * 40.0);
        let mut way = lifted(pivot, out * fast + chance.way() * chance.from(0.3, 1.6));
        for _ in 0..6 {
            if clears(pivot, way) > 0.34 {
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
        let on_the_block = pivot.truncate().distance(CASE) < 0.62;
        let how = How::Spark {
            born,
            way,
            floor: if on_the_block { LOW + 0.003 } else { 0.004 },
            life: chance.from(0.22, 0.75) + 0.75 * heavy,
        };
        spark(heap, pivot, how, (way.length(), heavy), 2.5);
    }
    heap.close_sparks((slot, from));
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
        // On the stone, and not on the water: on the island, or beyond the pool.
        let place = if n % 5 < 3 {
            Vec2::from_angle(chance.from(0.0, TAU)) * chance.from(0.98, ISLAND - 0.2)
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
            let (to_it, to_the_s) = (at - eye, HEART - eye);
            let far = to_it.length();
            let aside = to_it.normalize_or_zero().dot(to_the_s.normalize_or_zero());
            far < 0.75 || (far < to_the_s.length() && aside > 0.965)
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

/// How many threads of water there are round the island, and how they leave: outwards and
/// up.
pub const FALLS: usize = 14;
const LEAVES: (f32, f32) = (1.35, 2.55);

/// How long something thrown up like that takes to get to the water.
fn until(up: f32) -> f32 {
    (up + (up * up + 2.0 * G * (0.03 - WATER)).sqrt()) / G
}

/// When a thread gets to the water, and how far from the middle of the island.
pub fn lands() -> (f32, f32) {
    let long = until(LEAVES.1);
    (long, ISLAND - 0.06 + LEAVES.0 * long)
}

/// Where the water falls, for its rings: the middle, how far and how many.
pub fn falls() -> Vec4 {
    CASE.extend(lands().1).extend(FALLS as f32)
}

/// Threads of water from the edge of the island, each with its drops, what they splash,
/// and the ones that the blow throws up.
pub fn water(heap: &mut Heap) {
    let look = Look {
        diffuse: [255; 3],
        shine: [44, 44, 44, 6],
        still: Vec3::new(0.0030, 0.0042, 0.0056),
    };
    threads(heap, look);
    let (slot, from) = (heap.slot(), heap.pile.here());
    let (_, far) = lands();
    // The drops that go beside each thread and out of it, no two as big.
    for n in 0..FALLS * 20 {
        let chance = &mut *heap.chance;
        let out = Vec2::from_angle((n % FALLS) as f32 * TAU / FALLS as f32);
        let at = CASE + out * (ISLAND - 0.06);
        let fast = LEAVES.0 * chance.from(0.90, 1.12);
        let way = out * fast + out.perp() * chance.from(-0.09, 0.09);
        let up = LEAVES.1 * chance.from(0.90, 1.05);
        let how = How::Drip {
            born: chance.from(0.0, 0.8),
            way: way.extend(up),
            every: 0.8,
            lasts: until(up),
        };
        let wide = 0.0012 + 0.0036 * chance.next().powi(2);
        drop(heap, at.extend(0.03), wide, how, look);
    }
    for n in 0..FALLS * 16 {
        let chance = &mut *heap.chance;
        let angle = (n % FALLS) as f32 * TAU / FALLS as f32;
        let at = CASE + Vec2::from_angle(angle) * (far + chance.from(-0.07, 0.07));
        let aside = Vec2::from_angle(chance.from(0.0, TAU)) * chance.from(0.15, 0.75);
        let how = How::Splash {
            born: chance.from(0.0, 0.5),
            way: aside.extend(chance.from(0.5, 1.9)),
            every: 0.5,
        };
        let wide = 0.0009 + 0.0030 * chance.next().powi(2);
        drop(heap, at.extend(WATER), wide, how, look);
    }
    for _ in 0..260 {
        let chance = &mut *heap.chance;
        let round = Vec2::from_angle(chance.from(0.0, TAU));
        let at = CASE + round * chance.from(ISLAND + 0.15, ISLAND + 1.3);
        let way = round * chance.from(-1.3, 0.5);
        let how = How::Thrown {
            way: way.extend(chance.from(3.0, 7.5)),
            axis: Vec3::Z,
            spin: 0.0,
        };
        let wide = 0.0018 + 0.0080 * chance.next().powi(3);
        drop(heap, at.extend(WATER - 0.03), wide, how, look);
    }
    let shape = heap.pile.shape(from, (2, 0, 0), Some((slot, 90)));
    heap.shapes.push(shape);
}

fn threads(heap: &mut Heap, look: Look) {
    const ALONG: usize = 56;
    const ROUND: usize = 7;
    /// Out of each mouth, that open as they go.
    const STRANDS: usize = 3;
    let from = heap.pile.here();
    for n in 0..FALLS * STRANDS {
        let mouth = Vec2::from_angle((n / STRANDS) as f32 * TAU / FALLS as f32);
        // None goes as the next one, nor is as strong.
        let chance = &mut *heap.chance;
        let first = n.is_multiple_of(STRANDS);
        let strong = if first {
            chance.from(0.75, 1.10)
        } else {
            chance.from(0.32, 0.62)
        };
        let spread = if first { 0.012 } else { 0.060 };
        let out = Vec2::from_angle(chance.from(-spread, spread)).rotate(mouth);
        let leaves = (
            LEAVES.0 * chance.from(1.0 - 1.4 * spread, 1.0 + 1.4 * spread),
            LEAVES.1 * chance.from(1.0 - 1.6 * spread, 1.0 + 0.5 * spread),
        );
        let long = until(leaves.1);
        let side = out.perp().extend(0.0);
        let at = |t: f32| {
            let flat = CASE + mouth * (ISLAND - 0.06) + out * leaves.0 * t;
            flat.extend(0.03 + leaves.1 * t - G / 2.0 * t * t)
        };
        let base = heap.pile.many();
        for k in 0..=ALONG {
            let t = long * k as f32 / ALONG as f32;
            let way = out.extend(0.0) * leaves.0 + Vec3::Z * (leaves.1 - G * t);
            let up = side.cross(way.normalize_or(Vec3::Z));
            // Faster, it is thinner: as much water goes by everywhere.
            let thin = (leaves.0.hypot(leaves.1) / way.length()).sqrt();
            for j in 0..ROUND {
                let turned = Vec2::from_angle(j as f32 * TAU / ROUND as f32);
                let normal = side * turned.x + up * turned.y;
                let which = n as f32 / (FALLS * STRANDS) as f32;
                let along = [k as f32 / ALONG as f32, which];
                let place = at(t) + normal * (0.0055 * thin * strong);
                heap.pile.corner(place, normal, along, look);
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
    let shape = heap.pile.shape(from, (2, THREAD | SHEETED, 0), None);
    heap.shapes.push(shape);
}

/// A ball of water: two rings and two ends, smooth.
fn drop(heap: &mut Heap, pivot: Vec3, wide: f32, how: How, look: Look) {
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
                heap.pile.push(pivot + n * wide, n, look);
            }
        }
    }
}
