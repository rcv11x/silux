//! The benchmark's scene: Silux's S in glass, on the lid of a processor in
//! the middle of its board.
//!
//! The S is the one of the logo, a circuit track with a ring at each end,
//! as thick glass with its edges cut. Around the socket the board is a small
//! city: heat sinks, cans, memory, tracks, and thousands of small parts and
//! beads. Only the beads change with `detail`.

use super::{emitters_of, Camera, Material, Mesh, Scene, MAX_DETAIL};
use crate::common::error::{Error, Result};
use crate::common::hash::mix;
use crate::cpu::render::bvh::{self, Triangle};
use crate::cpu::render::math::{sin_cos_turns, unit_f32, vec3, Vec3};

/// What can change between two pictures of the scene without changing what
/// is in it: how the S is set down, its glass, the lights and the camera.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Look {
    /// How far the S leans back from upright, in turns: at a quarter it
    /// lies flat on the lid.
    pub lean: f32,
    /// How far it is turned about the vertical, in turns.
    pub turn: f32,
    /// What the glass leaves of the light each time it goes through its
    /// surface.
    pub tint: Vec3,
    pub eye: Vec3,
    pub target: Vec3,
    /// The tangent of half the vertical angle of view.
    pub half_height: f32,
    /// The light from above and one side, the soft one from the other side
    /// and the one from behind.
    pub key: Vec3,
    pub fill: Vec3,
    pub rim: Vec3,
    /// Where the light from behind is: out of the picture.
    pub rim_at: Vec3,
    pub sky: f32,
}

/// Three ways of looking at it, to choose from.
pub const LOOKS: [Look; 3] = [
    // Flat on the lid in amber, seen from above the front edge of the board.
    Look {
        lean: 0.25,
        turn: 0.0,
        tint: vec3(0.99, 0.79, 0.46),
        eye: vec3(0.0, 13.5, -14.5),
        target: vec3(0.0, 0.6, 0.4),
        half_height: 0.3,
        key: vec3(17.0, 15.5, 13.5),
        fill: vec3(3.0, 3.6, 4.6),
        rim: vec3(13.0, 13.0, 14.0),
        rim_at: vec3(2.0, 13.0, 15.0),
        sky: 0.1,
    },
    // Standing, in pale blue glass against the sky, from low down: more of
    // the board behind it.
    Look {
        lean: 0.03,
        turn: -0.03,
        tint: vec3(0.7, 0.88, 0.98),
        eye: vec3(4.5, 4.4, -15.5),
        target: vec3(0.0, 3.5, 0.0),
        half_height: 0.3,
        key: vec3(15.0, 15.5, 17.0),
        fill: vec3(4.0, 4.0, 4.2),
        rim: vec3(18.0, 16.5, 14.5),
        rim_at: vec3(2.0, 21.0, 18.0),
        sky: 0.22,
    },
    // Flat and turned, in a deeper orange, from close and to one side: warm
    // light in front and a blue one behind.
    Look {
        lean: 0.25,
        turn: -0.035,
        tint: vec3(0.99, 0.66, 0.3),
        eye: vec3(-6.0, 9.5, -11.0),
        target: vec3(0.0, 0.9, 0.3),
        half_height: 0.27,
        key: vec3(20.0, 16.0, 11.5),
        fill: vec3(2.4, 2.8, 3.6),
        rim: vec3(9.0, 14.0, 26.0),
        rim_at: vec3(2.0, 13.0, 15.0),
        sky: 0.08,
    },
];

const BOARD: u32 = 0;
const GLASS: u32 = 1;
const KEY: u32 = 2;
const FILL: u32 = 3;
const RIM: u32 = 4;
const COPPER: u32 = 5;
const NICKEL: u32 = 6;
const SOCKET: u32 = 7;
const SUBSTRATE: u32 = 8;
const ALUMINIUM: u32 = 9;
const BLACK: u32 = 10;
const GOLD: u32 = 11;
const TIN: u32 = 12;
const TAN: u32 = 13;
const WHITE: u32 = 14;
const ORANGE: u32 = 15;
const DARK_METAL: u32 = 16;
const SLOT: u32 = 17;

fn materials(look: &Look) -> Vec<Material> {
    let diffuse = |r, g, b| Material::Diffuse {
        albedo: vec3(r, g, b),
    };
    let metal = |r, g, b, fuzz| Material::Metal {
        albedo: vec3(r, g, b),
        fuzz,
    };
    let light = |emission| Material::Light { emission };
    vec![
        diffuse(0.03, 0.05, 0.07),
        Material::Glass {
            index: 1.5,
            tint: look.tint,
        },
        light(look.key),
        light(look.fill),
        light(look.rim),
        diffuse(0.75, 0.42, 0.14),
        metal(0.84, 0.84, 0.82, 0.2),
        diffuse(0.06, 0.06, 0.07),
        diffuse(0.1, 0.3, 0.16),
        metal(0.8, 0.82, 0.86, 0.12),
        diffuse(0.02, 0.02, 0.02),
        metal(1.0, 0.78, 0.34, 0.08),
        metal(0.85, 0.85, 0.88, 0.25),
        diffuse(0.6, 0.45, 0.28),
        diffuse(0.85, 0.85, 0.82),
        diffuse(0.89, 0.45, 0.1),
        metal(0.25, 0.26, 0.28, 0.3),
        diffuse(0.07, 0.07, 0.08),
    ]
}

// The S as the logo draws it, in the logo's own units: a line of this
// half width through these points, with its corners rounded on the outside,
// and a ring around each end.
const TRACK: [(f32, f32); 10] = [
    (58.0, 28.0),
    (40.0, 28.0),
    (32.0, 36.0),
    (32.0, 40.0),
    (40.0, 48.0),
    (56.0, 48.0),
    (64.0, 56.0),
    (64.0, 60.0),
    (56.0, 68.0),
    (38.0, 68.0),
];
const RINGS: [(f32, f32); 2] = [(64.0, 28.0), (32.0, 68.0)];
const MIDDLE: f32 = 48.0;
/// How far below the middle the S reaches: the bottom of the lower ring.
const LOWEST: f32 = 68.0 + RING_OUTER - MIDDLE;
const HALF_WIDTH: f32 = 4.0;
const RING_OUTER: f32 = 9.0;
const RING_HOLE: f32 = 3.9;
/// How thick the glass is, and how much of each edge is cut away.
const THICKNESS: f32 = 10.0;
const CUT: f32 = 1.1;
/// What one unit of the logo measures in the scene.
const SCALE: f32 = 0.09;

/// Pieces a rounded corner of the track is made of.
const CORNER_STEPS: usize = 4;
/// Pieces of a ring's rim where the track runs into it: an even number.
const MOUTH_STEPS: usize = 6;
/// Pieces of the rest of the rim, which starts and ends this far, in turns,
/// from the middle of the mouth: past where the track's sides meet it.
const RIM_STEPS: usize = 40;
const RIM_FROM: f32 = 1.0 / 12.0;

/// The flat shape of the S: the triangles that fill it, and its border as
/// edges, each with a point on the glass side of it.
#[derive(Default)]
struct Outline {
    fill: Vec<[Vec3; 3]>,
    border: Vec<[Vec3; 3]>,
}

/// The two sides of the track at one place along it.
#[derive(Clone, Copy)]
struct Across {
    left: Vec3,
    right: Vec3,
    /// Which corner of the track this is part of.
    corner: usize,
    /// Whether the corner turns to the left: that side is then one point.
    left_is_inside: bool,
}

fn left_of(direction: Vec3) -> Vec3 {
    vec3(-direction.y, direction.x, 0.0)
}

fn halfway(a: Vec3, b: Vec3) -> Vec3 {
    (a + b) * 0.5
}

/// The S with a track of this half width and rings of these radii. Two
/// calls give the same triangles and edges in the same order whatever the
/// sizes, so one outline can be joined to another piece by piece.
fn outline(half_width: f32, outer: f32, hole: f32) -> Outline {
    let points: Vec<Vec3> = TRACK.iter().map(|&(x, y)| vec3(x, y, 0.0)).collect();
    let mut shape = Outline::default();

    let mut track = Vec::new();
    for (corner, window) in points.windows(3).enumerate() {
        let [before, at, after] = *window else {
            continue;
        };
        let (coming, going) = ((at - before).normalized(), (after - at).normalized());
        let (from, to) = (left_of(coming), left_of(going));
        let left_is_inside = coming.x * going.y - coming.y * going.x > 0.0;
        let side = if left_is_inside { 1.0 } else { -1.0 };
        // Inside the turn the two edges meet at a point; outside, the corner
        // goes round.
        let inside = at + (from + to) * (side * half_width / (1.0 + from.dot(to)));
        for step in 0..=CORNER_STEPS {
            let along = step as f32 / CORNER_STEPS as f32;
            let outward = (from * (1.0 - along) + to * along).normalized();
            let round = at - outward * (side * half_width);
            let (left, right) = if left_is_inside {
                (inside, round)
            } else {
                (round, inside)
            };
            track.push(Across {
                left,
                right,
                corner,
                left_is_inside,
            });
        }
    }
    for pair in track.windows(2) {
        let [a, b] = *pair else {
            continue;
        };
        if a.corner != b.corner {
            shape.fill.push([a.left, b.left, b.right]);
            shape.fill.push([a.left, b.right, a.right]);
            shape
                .border
                .push([a.left, b.left, halfway(a.right, b.right)]);
            shape
                .border
                .push([a.right, b.right, halfway(a.left, b.left)]);
        } else if a.left_is_inside {
            shape.fill.push([a.left, a.right, b.right]);
            shape.border.push([a.right, b.right, a.left]);
        } else {
            shape.fill.push([a.right, a.left, b.left]);
            shape.border.push([a.left, b.left, a.right]);
        }
    }

    // Each ring, with the end of the track that runs into it. `towards` goes
    // from the ring's middle to the track, and `across` to the track's left.
    let ends = [
        (track.first(), points.first(), points.get(1), 1.0),
        (
            track.last(),
            points.get(points.len().wrapping_sub(2)),
            points.last(),
            -1.0,
        ),
    ];
    for (&(x, y), (end, from, to, sign)) in RINGS.iter().zip(ends) {
        let (Some(end), Some(from), Some(to)) = (end, from, to) else {
            continue;
        };
        let middle = vec3(x, y, 0.0);
        let direction = (*to - *from).normalized();
        let (towards, across) = (direction * sign, left_of(direction));
        let mut rim = Vec::new();
        for step in 0..=MOUTH_STEPS {
            let aside = half_width * (2.0 * step as f32 / MOUTH_STEPS as f32 - 1.0);
            let ahead = (outer * outer - aside * aside).sqrt();
            rim.push(middle + towards * ahead + across * aside);
        }
        // The mouth, filled from the track's two corners.
        for (step, pair) in rim.windows(2).enumerate() {
            let [a, b] = *pair else {
                continue;
            };
            let apex = if step < MOUTH_STEPS / 2 {
                end.right
            } else {
                end.left
            };
            shape.fill.push([apex, a, b]);
        }
        if let (Some(&first), Some(&centre), Some(&last)) =
            (rim.first(), rim.get(MOUTH_STEPS / 2), rim.last())
        {
            shape.fill.push([end.right, centre, end.left]);
            shape.border.push([first, end.right, end.left]);
            shape.border.push([last, end.left, end.right]);
        }
        for step in 0..=RIM_STEPS {
            let turns = RIM_FROM + (1.0 - 2.0 * RIM_FROM) * step as f32 / RIM_STEPS as f32;
            let (sin, cos) = sin_cos_turns(turns);
            rim.push(middle + (towards * cos + across * sin) * outer);
        }
        let inner = |point: Vec3| middle + (point - middle) * (hole / outer);
        for (place, &a) in rim.iter().enumerate() {
            let Some(&b) = rim.get((place + 1) % rim.len()) else {
                continue;
            };
            shape.fill.push([a, b, inner(b)]);
            shape.fill.push([a, inner(b), inner(a)]);
            shape.border.push([inner(a), inner(b), halfway(a, b)]);
            // Across the mouth the ring goes on into the track.
            if place >= MOUTH_STEPS {
                shape.border.push([a, b, middle]);
            }
        }
    }
    shape
}

/// Where the S is: the scene's point for a point of the logo at some depth
/// into the glass.
struct Placing {
    origin: Vec3,
    across: Vec3,
    up: Vec3,
    deep: Vec3,
}

impl Placing {
    fn at(&self, point: Vec3, depth: f32) -> Vec3 {
        self.origin
            + self.across * ((point.x - MIDDLE) * SCALE)
            + self.up * ((MIDDLE - point.y) * SCALE)
            + self.deep * (depth * SCALE)
    }
}

/// The S as a solid: its two flat faces, the wall between them and a cut
/// along every edge.
fn glass_s(mesh: &mut Mesh, placing: &Placing) {
    let wall = outline(HALF_WIDTH, RING_OUTER, RING_HOLE);
    let face = outline(HALF_WIDTH - CUT, RING_OUTER - CUT, RING_HOLE + CUT);
    let within = THICKNESS * 0.5;
    for depth in [0.0, THICKNESS] {
        for [a, b, c] in &face.fill {
            let triangle = Triangle {
                v0: placing.at(*a, depth),
                v1: placing.at(*b, depth),
                v2: placing.at(*c, depth),
            };
            mesh.push(triangle, placing.at(*a, within), GLASS);
        }
    }
    let bands = [
        (&face, 0.0, &wall, CUT),
        (&wall, CUT, &wall, THICKNESS - CUT),
        (&wall, THICKNESS - CUT, &face, THICKNESS),
    ];
    for (near, near_depth, far, far_depth) in bands {
        for (([a, b, _], [c, d, _]), [_, _, inside]) in
            near.border.iter().zip(&far.border).zip(&wall.border)
        {
            let corners = [
                placing.at(*a, near_depth),
                placing.at(*b, near_depth),
                placing.at(*d, far_depth),
                placing.at(*c, far_depth),
            ];
            quad(mesh, corners, placing.at(*inside, within), GLASS);
        }
    }
}

/// A flat face of four corners, in order round it.
fn quad(mesh: &mut Mesh, corners: [Vec3; 4], inside: Vec3, material: u32) {
    let [a, b, c, d] = corners;
    mesh.push(
        Triangle {
            v0: a,
            v1: b,
            v2: c,
        },
        inside,
        material,
    );
    mesh.push(
        Triangle {
            v0: a,
            v1: c,
            v2: d,
        },
        inside,
        material,
    );
}

/// A box standing on something: its four walls and its lid.
fn block(mesh: &mut Mesh, lo: Vec3, hi: Vec3, material: u32) {
    let inside = halfway(lo, hi);
    let corner = |x: bool, y: bool, z: bool| {
        vec3(
            if x { hi.x } else { lo.x },
            if y { hi.y } else { lo.y },
            if z { hi.z } else { lo.z },
        )
    };
    const N: bool = false;
    const Y: bool = true;
    let faces = [
        [(N, Y, N), (Y, Y, N), (Y, Y, Y), (N, Y, Y)],
        [(N, N, N), (N, N, Y), (N, Y, Y), (N, Y, N)],
        [(Y, N, N), (Y, N, Y), (Y, Y, Y), (Y, Y, N)],
        [(N, N, N), (Y, N, N), (Y, Y, N), (N, Y, N)],
        [(N, N, Y), (Y, N, Y), (Y, Y, Y), (N, Y, Y)],
    ];
    for face in faces {
        quad(
            mesh,
            face.map(|(x, y, z)| corner(x, y, z)),
            inside,
            material,
        );
    }
}

/// A box given by its footprint on the board and its height.
fn on_board(mesh: &mut Mesh, footprint: [f32; 4], from: f32, to: f32, material: u32) {
    let [x0, z0, x1, z1] = footprint;
    block(mesh, vec3(x0, from, z0), vec3(x1, to, z1), material);
}

const CAN_SIDES: usize = 16;

/// An upright cylinder of flat sides, with a lid of another material.
fn can(mesh: &mut Mesh, base: Vec3, radius: f32, height: f32, side: u32, lid: u32) {
    let inside = base + vec3(0.0, height * 0.5, 0.0);
    let top = base + vec3(0.0, height, 0.0);
    let around = |step: usize| {
        let (sin, cos) = sin_cos_turns((step % CAN_SIDES) as f32 / CAN_SIDES as f32);
        vec3(radius * cos, 0.0, radius * sin)
    };
    for step in 0..CAN_SIDES {
        let (a, b) = (around(step), around(step + 1));
        quad(mesh, [base + a, base + b, top + b, top + a], inside, side);
        mesh.push(
            Triangle {
                v0: top,
                v1: top + a,
                v2: top + b,
            },
            inside,
            lid,
        );
    }
}

/// A track on the board between two points of it: a flat strip just above.
fn track(mesh: &mut Mesh, from: (f32, f32), to: (f32, f32), half_width: f32) {
    const HEIGHT: f32 = 0.012;
    let (a, b) = (vec3(from.0, HEIGHT, from.1), vec3(to.0, HEIGHT, to.1));
    let along = (b - a).normalized();
    let aside = vec3(-along.z, 0.0, along.x) * half_width;
    let below = halfway(a, b) - vec3(0.0, 1.0, 0.0);
    quad(
        mesh,
        [a + aside, b + aside, b - aside, a - aside],
        below,
        COPPER,
    );
}

/// A rectangle that shines on `target`.
fn lamp(mesh: &mut Mesh, centre: Vec3, target: Vec3, half: (f32, f32), material: u32) {
    let facing = (target - centre).normalized();
    let aside = vec3(0.0, 1.0, 0.0).cross(facing).normalized();
    let upward = facing.cross(aside);
    let (aside, upward) = (aside * half.0, upward * half.1);
    let corners = [
        centre - aside - upward,
        centre + aside - upward,
        centre + aside + upward,
        centre - aside + upward,
    ];
    quad(mesh, corners, centre - facing, material);
}

/// A block of metal with fins, thin from side to side.
fn heat_sink(mesh: &mut Mesh, footprint: [f32; 4], height: f32, fins: u32) {
    const BASE: f32 = 0.45;
    let [x0, z0, x1, z1] = footprint;
    on_board(mesh, footprint, 0.0, BASE, ALUMINIUM);
    let pitch = (x1 - x0) / fins as f32;
    for fin in 0..fins {
        let x = x0 + pitch * fin as f32;
        on_board(mesh, [x, z0, x + pitch * 0.35, z1], BASE, height, ALUMINIUM);
    }
}

const LID_TOP: f32 = 1.0;
/// The board is this far each way; the small parts stop well before.
const REACH: f32 = 60.0;
const PARTS_REACH: i32 = 46;
const CELL: f32 = 0.7;
const SEED: u64 = 0x5111_0C5E_000A_5CE7;

/// The footprints of everything big: no small part goes on them.
fn taken() -> Vec<[f32; 4]> {
    let mut taken = vec![
        [-5.0, -5.0, 5.0, 5.0],
        [-7.2, 4.8, 7.2, 10.3],
        [-9.0, -4.7, -4.9, 4.7],
        [6.8, -8.4, 11.5, 8.4],
        [-3.3, -9.8, -0.2, -6.7],
        [1.7, -10.3, 5.3, -7.7],
        [8.8, -16.2, 14.2, -10.8],
        [-14.2, 13.8, 6.4, 19.2],
    ];
    for row in 0..3 {
        let z = -14.0 - 3.0 * row as f32;
        taken.push([-30.2, z - 0.5, -11.8, z + 0.5]);
    }
    taken
}

/// Everything on the board but the S.
fn board(mesh: &mut Mesh, detail: u32) -> Result<()> {
    let below = vec3(0.0, -1.0, 0.0);
    let corner = |x: f32, z: f32| vec3(x * REACH, 0.0, z * REACH);
    quad(
        mesh,
        [
            corner(-1.0, -1.0),
            corner(1.0, -1.0),
            corner(1.0, 1.0),
            corner(-1.0, 1.0),
        ],
        below,
        BOARD,
    );

    // The socket's frame, the processor's own board and its lid, with a lip.
    for footprint in [
        [-4.7, -4.7, -4.0, 4.7],
        [4.0, -4.7, 4.7, 4.7],
        [-4.0, -4.7, 4.0, -4.0],
        [-4.0, 4.0, 4.0, 4.7],
    ] {
        on_board(mesh, footprint, 0.0, 0.5, SOCKET);
    }
    on_board(mesh, [-3.9, -3.9, 3.9, 3.9], 0.0, 0.42, SUBSTRATE);
    on_board(mesh, [-3.6, -3.6, 3.6, 3.6], 0.42, 0.56, NICKEL);
    on_board(mesh, [-3.2, -3.2, 3.2, 3.2], 0.56, LID_TOP, NICKEL);

    // Behind the socket and to its left, the power stages: coils, heat
    // sinks and a row of cans.
    heat_sink(mesh, [-7.0, 6.2, 7.0, 8.6], 2.6, 28);
    heat_sink(mesh, [-8.8, -4.5, -6.4, 4.5], 2.2, 6);
    for coil in 0..8 {
        let x = -6.3 + 1.8 * coil as f32;
        on_board(mesh, [x - 0.5, 4.95, x + 0.5, 5.95], 0.0, 0.85, DARK_METAL);
    }
    for coil in 0..5 {
        let z = -3.6 + 1.8 * coil as f32;
        on_board(mesh, [-6.1, z - 0.5, -5.1, z + 0.5], 0.0, 0.85, DARK_METAL);
    }
    for standing in 0..12 {
        let x = -6.6 + 1.2 * standing as f32;
        can(mesh, vec3(x, 0.0, 9.6), 0.42, 1.2, BLACK, ALUMINIUM);
    }

    // To the right, four memory slots, two of them with a module in.
    for slot in 0..4 {
        let x = 7.4 + 1.15 * slot as f32;
        on_board(mesh, [x - 0.25, -8.0, x + 0.25, 8.0], 0.0, 0.5, SLOT);
        if slot & 1 == 1 {
            on_board(mesh, [x - 0.09, -7.6, x + 0.09, 7.6], 0.5, 3.3, DARK_METAL);
            on_board(mesh, [x - 0.13, -7.6, x + 0.13, 7.6], 3.3, 3.42, ORANGE);
        }
    }

    // In front, two chips with their legs, and a low heat sink further out.
    for [x0, z0, x1, z1] in [[-3.0, -9.5, -0.5, -7.0], [2.0, -10.0, 5.0, -8.0]] {
        on_board(mesh, [x0, z0, x1, z1], 0.0, 0.24, BLACK);
        let legs = ((x1 - x0) / 0.25) as u32;
        for leg in 0..legs {
            let x = x0 + 0.08 + 0.25 * leg as f32;
            on_board(mesh, [x, z0 - 0.16, x + 0.1, z0], 0.0, 0.08, GOLD);
            on_board(mesh, [x, z1, x + 0.1, z1 + 0.16], 0.0, 0.08, GOLD);
        }
    }
    heat_sink(mesh, [9.0, -16.0, 14.0, -11.0], 0.9, 12);

    // Far behind, the connectors, and to the left the long slots.
    for (place, height) in [3.2f32, 2.4, 3.8, 2.8, 3.4].into_iter().enumerate() {
        let x = -14.0 + 4.1 * place as f32;
        let material = if place & 1 == 0 { TIN } else { DARK_METAL };
        on_board(mesh, [x, 14.0, x + 3.6, 19.0], 0.0, height, material);
    }
    for row in 0..3 {
        let z = -14.0 - 3.0 * row as f32;
        on_board(mesh, [-30.0, z - 0.3, -12.0, z + 0.3], 0.0, 0.6, SLOT);
    }

    // Tracks leave each side of the socket, turn once and run to the edge.
    for side in 0..4u64 {
        for line in 0..24u64 {
            let chance = mix((side << 40 | line << 8 | 1) ^ SEED);
            let aside = (line as f32 - 11.5) * 0.33;
            let straight = 6.0 + 7.0 * unit_f32(chance);
            let shift =
                (1.0 + 4.0 * unit_f32(mix(chance))) * if chance & 1 == 0 { 1.0 } else { -1.0 };
            let place = |aside: f32, out: f32| match side {
                0 => (aside, -out),
                1 => (out, aside),
                2 => (aside, out),
                _ => (-out, aside),
            };
            let turned = straight + shift.abs();
            track(mesh, place(aside, 4.7), place(aside, straight), 0.07);
            track(
                mesh,
                place(aside, straight),
                place(aside + shift, turned),
                0.07,
            );
            track(
                mesh,
                place(aside + shift, turned),
                place(aside + shift, PARTS_REACH as f32 * CELL),
                0.07,
            );
        }
    }

    // The small parts: a grid of places, each with a bead, a resistor, a
    // capacitor or nothing, as its number says.
    let taken = taken();
    for row in -PARTS_REACH..PARTS_REACH {
        for column in -PARTS_REACH..PARTS_REACH {
            let chance = mix((u64::from(row as u32) << 32 | u64::from(column as u32)) ^ SEED);
            let nudge = |bits: u64| (unit_f32(mix(chance ^ bits)) - 0.5) * 0.16;
            let x = (column as f32 + 0.5) * CELL + nudge(1);
            let z = (row as f32 + 0.5) * CELL + nudge(2);
            if taken.iter().any(|&[x0, z0, x1, z1]| {
                x > x0 - 0.4 && x < x1 + 0.4 && z > z0 - 0.4 && z < z1 + 0.4
            }) {
                continue;
            }
            let (kind, pick) = (chance & 0xFF, (chance >> 8) & 0xFF);
            if kind < 80 {
                let radius = 0.14 + 0.1 * unit_f32(mix(chance ^ 3));
                let material = match pick {
                    0..=127 => GOLD,
                    128..=179 => TIN,
                    180..=217 => WHITE,
                    _ => ORANGE,
                };
                mesh.ball(vec3(x, radius * 0.8, z), radius, detail, material)?;
            } else if kind < 140 {
                // A body with a metal cap at each end, lying one way or the
                // other.
                let (body, long, wide, tall) = if kind < 112 {
                    (BLACK, 0.17, 0.09, 0.1)
                } else {
                    (TAN, 0.15, 0.09, 0.16)
                };
                let (along_x, along_z) = if pick & 1 == 0 {
                    (long, wide)
                } else {
                    (wide, long)
                };
                let (cap_x, cap_z) = if pick & 1 == 0 {
                    (0.07, 0.0)
                } else {
                    (0.0, 0.07)
                };
                on_board(
                    mesh,
                    [x - along_x, z - along_z, x + along_x, z + along_z],
                    0.0,
                    tall,
                    body,
                );
                for end in [-1.0f32, 1.0] {
                    let (cx, cz) = (x + end * (along_x + cap_x), z + end * (along_z + cap_z));
                    let (half_x, half_z) = if pick & 1 == 0 {
                        (cap_x, wide)
                    } else {
                        (wide, cap_z)
                    };
                    on_board(
                        mesh,
                        [cx - half_x, cz - half_z, cx + half_x, cz + half_z],
                        0.0,
                        tall,
                        TIN,
                    );
                }
            }
        }
    }
    Ok(())
}

/// The scene, seen one of the ways of `LOOKS` or another, with the beads
/// cut `detail` times.
pub fn emblem(look: &Look, detail: u32) -> Result<Scene> {
    if detail > MAX_DETAIL {
        return Err(Error::BadSetting("detail"));
    }
    let materials = materials(look);
    let mut mesh = Mesh::default();
    board(&mut mesh, detail)?;

    let origin = vec3(0.0, 0.0, 0.0);
    lamp(&mut mesh, vec3(-9.0, 15.0, -9.0), origin, (5.0, 5.0), KEY);
    lamp(&mut mesh, vec3(14.0, 8.0, -10.0), origin, (5.0, 4.0), FILL);
    lamp(&mut mesh, look.rim_at, origin, (9.0, 2.0), RIM);

    // Upright, the S faces the front of the board and stands on its lower
    // ring; leaning back a quarter of a turn, it lies on the lid.
    let vertical = vec3(0.0, 1.0, 0.0);
    let (turn_sin, turn_cos) = sin_cos_turns(look.turn);
    let (lean_sin, lean_cos) = sin_cos_turns(look.lean);
    let across = vec3(turn_cos, 0.0, turn_sin);
    let back = vec3(-turn_sin, 0.0, turn_cos);
    let up = vertical * lean_cos + back * lean_sin;
    let deep = vertical * lean_sin - back * lean_cos;
    // Its lowest point is the bottom of the lower ring, on the face the
    // depth is counted from: that is what rests just above the lid. Seen
    // from above, the middle of the glass is the middle of the lid.
    const GAP: f32 = 0.02;
    let half_thick = THICKNESS * SCALE * 0.5;
    let placing = Placing {
        origin: vec3(0.0, LID_TOP + GAP + LOWEST * SCALE * up.y, 0.0)
            + back * (half_thick * lean_cos),
        across,
        up,
        deep,
    };
    glass_s(&mut mesh, &placing);

    let emitters = emitters_of(&mesh, &materials);
    Ok(Scene {
        spheres: Vec::new(),
        bvh: bvh::build(&mesh.triangles)?,
        facets: mesh.facets,
        materials,
        emitters,
        sky: look.sky,
        direct: true,
        camera: Camera::looking(look.eye, look.target, look.half_height, 16.0 / 9.0),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The area of a triangle of the logo, counted once whichever way round
    /// its corners go.
    fn area(triangle: &[Vec3; 3]) -> f32 {
        let [a, b, c] = *triangle;
        0.5 * (b - a).cross(c - a).length()
    }

    #[test]
    fn the_outline_covers_the_logos_s_once() {
        let shape = outline(HALF_WIDTH, RING_OUTER, RING_HOLE);
        let covered: f32 = shape.fill.iter().map(area).sum();
        // Two rings, and a track of eight wide along the logo's line from
        // where it leaves one ring to where it enters the other. Rounded
        // corners and the rings' flat sides are a few units of area.
        let ring = std::f32::consts::PI * (RING_OUTER * RING_OUTER - RING_HOLE * RING_HOLE);
        let length: f32 = TRACK
            .windows(2)
            .map(|pair| {
                let (a, b) = (pair[0], pair[1]);
                ((b.0 - a.0).powi(2) + (b.1 - a.1).powi(2)).sqrt()
            })
            .sum();
        let track = 2.0 * HALF_WIDTH * (length - 2.0 * (RING_OUTER - 6.0));
        let expected = 2.0 * ring + track;
        assert!(
            (covered / expected - 1.0).abs() < 0.02,
            "{covered} {expected}"
        );
    }

    #[test]
    fn two_sizes_of_outline_have_the_same_pieces() {
        let wall = outline(HALF_WIDTH, RING_OUTER, RING_HOLE);
        let face = outline(HALF_WIDTH - CUT, RING_OUTER - CUT, RING_HOLE + CUT);
        assert_eq!(wall.fill.len(), face.fill.len());
        assert_eq!(wall.border.len(), face.border.len());
        // Each piece of the smaller one is close to the same piece of the
        // other.
        for (a, b) in wall.border.iter().zip(&face.border) {
            assert!((a[0] - b[0]).length() < 3.0 * CUT, "{a:?} {b:?}");
        }
    }

    /// Every edge of the solid is shared by exactly two triangles, with the
    /// same corners to the bit: no ray gets in or out between two of them.
    #[test]
    fn the_glass_is_closed() {
        let mut mesh = Mesh::default();
        let placing = Placing {
            origin: vec3(0.0, 1.0, 0.0),
            across: vec3(1.0, 0.0, 0.0),
            up: vec3(0.0, 0.0, 1.0),
            deep: vec3(0.0, 1.0, 0.0),
        };
        glass_s(&mut mesh, &placing);
        let bits = |v: Vec3| (v.x.to_bits(), v.y.to_bits(), v.z.to_bits());
        let mut edges = std::collections::HashMap::new();
        for triangle in &mesh.triangles {
            let corners = [triangle.v0, triangle.v1, triangle.v2].map(bits);
            for (a, b) in [(0, 1), (1, 2), (2, 0)] {
                let (a, b) = (corners[a], corners[b]);
                *edges.entry((a.min(b), a.max(b))).or_insert(0u32) += 1;
            }
        }
        let open = edges.values().filter(|&&count| count != 2).count();
        assert_eq!(open, 0, "of {}", edges.len());
    }

    #[test]
    fn every_look_is_a_scene_with_lights_and_the_same_parts() {
        let mut triangles = Vec::new();
        for look in &LOOKS {
            let scene = emblem(look, 0).unwrap();
            assert_eq!(scene.emitters.len(), 6);
            assert!(scene.spheres.is_empty());
            triangles.push(scene.triangles());
        }
        assert!(triangles.iter().all(|&count| count == triangles[0]));
        assert!(triangles[0] > 60_000, "{triangles:?}");
        assert!(emblem(&LOOKS[0], MAX_DETAIL + 1).is_err());
    }

    #[test]
    fn detail_cuts_each_bead_triangle_in_four() {
        let coarse = emblem(&LOOKS[0], 0).unwrap().triangles();
        let fine = emblem(&LOOKS[0], 1).unwrap().triangles();
        // Twenty triangles a bead become eighty.
        assert_eq!((fine - coarse) % 60, 0);
        assert!((fine - coarse) / 60 > 1500, "{}", (fine - coarse) / 60);
    }
}
