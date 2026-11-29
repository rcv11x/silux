//! The benchmark's scene: Silux's S in glass, lying on the lid of a
//! processor in its socket, on its board.
//!
//! The S is the one of the logo, a circuit track with a ring at each end,
//! as thick glass with its edges cut. Around it is what a board has there:
//! the socket's steel frame and its lever, the power stages (cans, coils and
//! finned heat sinks), memory slots, chips with their legs, and thousands of
//! small parts, vias and tracks under the mask. Round things are cut finer
//! with `detail`; nothing else changes with it.

use super::{emitters_of, Camera, Material, Mesh, Scene, MAX_DETAIL};
use crate::common::error::{Error, Result};
use crate::common::hash::mix;
use crate::cpu::render::bvh::{self, Triangle};
use crate::cpu::render::math::{sin_cos_turns, unit_f32, vec3, Vec3};

/// What can change between two pictures of the scene without changing what
/// is in it: how the S is turned, its glass, the board's colour, the lights
/// and the camera.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Look {
    /// How far the S is turned about the vertical, in turns.
    pub turn: f32,
    /// What the glass takes of the light for each unit of the way through
    /// it, colour by colour.
    pub absorb: Vec3,
    /// The colour of the board's mask.
    pub board: Vec3,
    pub eye: Vec3,
    pub target: Vec3,
    /// The tangent of half the vertical angle of view.
    pub half_height: f32,
    /// The radius of the camera's lens: what is nearer or further than the
    /// S blurs with it.
    pub lens: f32,
    /// The light from the front and one side, the soft one at `fill_at`,
    /// the one behind and above at `rim_at`, and the one low behind the S,
    /// which goes through the glass and lands on the lid in front of it.
    ///
    /// The soft one is above and behind the camera, where the cuts of the
    /// glass that face the camera look: each is a prism, and sends back
    /// what is there.
    ///
    /// The one at `rim_at` is what lights the glass from inside: under its
    /// flat top one sees the lid, and the lid shows this light. It is a
    /// fifth of a right angle off where a mirror would show it to the
    /// camera: the lid is rough and shows it all the same, and the top of
    /// the glass, which is a mirror, doesn't, and stays clear.
    pub key: Vec3,
    pub fill: Vec3,
    pub fill_at: Vec3,
    pub rim: Vec3,
    pub rim_at: Vec3,
    pub back: Vec3,
    pub sky: f32,
}

/// The scene as it is seen: a green board under warm light, amber glass,
/// from well above, so that the gaps of the S are plain to see.
pub const LOOKS: [Look; 1] = [Look {
    turn: -0.035,
    absorb: vec3(0.04, 0.72, 2.7),
    board: vec3(0.008, 0.055, 0.03),
    eye: vec3(-5.6, 13.2, -10.25),
    target: vec3(0.0, 0.8, 0.4),
    half_height: 0.29,
    lens: 0.16,
    key: vec3(13.5, 12.5, 10.9),
    fill: vec3(5.0, 4.9, 4.7),
    fill_at: vec3(0.6, 13.9, -13.0),
    rim: vec3(7.5, 7.5, 7.8),
    rim_at: vec3(3.0, 19.5, 8.2),
    back: vec3(26.0, 22.0, 17.0),
    sky: 0.14,
}];

const MASK: u32 = 0;
const GLASS: u32 = 1;
const KEY: u32 = 2;
const FILL: u32 = 3;
const RIM: u32 = 4;
const TRACK: u32 = 5;
const NICKEL: u32 = 6;
const SOCKET: u32 = 7;
const SUBSTRATE: u32 = 8;
const FINS: u32 = 9;
const BLACK: u32 = 10;
const GOLD: u32 = 11;
const TIN: u32 = 12;
const CERAMIC: u32 = 13;
const SILK: u32 = 14;
const ACCENT: u32 = 15;
const STEEL: u32 = 16;
const FERRITE: u32 = 17;
const SLOT: u32 = 18;
const HOLE: u32 = 19;
const BACK: u32 = 20;
const BRUSHED: u32 = 21;
const ETCHED: u32 = 22;
const BACKING: u32 = 23;

fn materials(look: &Look) -> Vec<Material> {
    let coated = |r, g, b, roughness| Material::Coated {
        colour: vec3(r, g, b),
        roughness,
    };
    let metal = |r, g, b, roughness| Material::Metallic {
        colour: vec3(r, g, b),
        roughness,
    };
    let light = |emission| Material::Light { emission };
    vec![
        Material::Coated {
            colour: look.board,
            roughness: 0.3,
        },
        Material::Crystal {
            index: 1.5,
            absorb: look.absorb,
        },
        light(look.key),
        light(look.fill),
        light(look.rim),
        // Copper under the mask: the mask's colour, paler.
        Material::Coated {
            colour: look.board * 2.2 + Vec3::splat(0.012),
            roughness: 0.3,
        },
        metal(0.8, 0.79, 0.76, 0.28),
        coated(0.03, 0.03, 0.035, 0.4),
        coated(0.02, 0.09, 0.045, 0.4),
        metal(0.3, 0.31, 0.34, 0.38),
        coated(0.02, 0.02, 0.022, 0.35),
        metal(1.0, 0.77, 0.34, 0.25),
        metal(0.86, 0.86, 0.88, 0.35),
        coated(0.55, 0.4, 0.25, 0.5),
        coated(0.8, 0.8, 0.78, 0.6),
        coated(0.89, 0.42, 0.08, 0.35),
        metal(0.75, 0.76, 0.78, 0.2),
        coated(0.035, 0.035, 0.04, 0.6),
        coated(0.035, 0.035, 0.04, 0.45),
        Material::Diffuse {
            albedo: vec3(0.004, 0.004, 0.004),
        },
        light(look.back),
        // The lid's metal where the brush left it a little rougher, a shade
        // from the rest and no more, and where a laser marked it.
        metal(0.775, 0.765, 0.735, 0.33),
        coated(0.2, 0.2, 0.2, 0.7),
        // Under the glass: matte, so that it gives back the light that
        // comes down through it whatever way it came.
        Material::Diffuse {
            albedo: vec3(0.88, 0.87, 0.84),
        },
    ]
}

// The S as the logo draws it, in the logo's own units: a line of this
// half width through these points, with its corners rounded on the outside,
// and a ring around each end.
const TRACK_LINE: [(f32, f32); 10] = [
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
const HALF_WIDTH: f32 = 4.0;
const RING_OUTER: f32 = 9.0;
const RING_HOLE: f32 = 3.9;
/// How thick the glass is, and how much of its edges is cut away: a little
/// below, where it rests, and a wide slope above. The slope is what lets
/// thick glass stay an S: seen from one side, what covers the gaps between
/// each ring and the middle bar is the top edge of the wall in front, and
/// the cut takes that edge down and back. Uncut and this thick, it reads
/// as an 8.
const THICKNESS: f32 = 7.5;
const CUT_BELOW: f32 = 0.3;
const CUT_ABOVE: f32 = 2.2;
/// What one unit of the logo measures in the scene.
const SCALE: f32 = 0.088;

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
    let points: Vec<Vec3> = TRACK_LINE.iter().map(|&(x, y)| vec3(x, y, 0.0)).collect();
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
/// along every edge, wider above than below.
fn glass_s(mesh: &mut Mesh, placing: &Placing) {
    let narrowed = |cut: f32| outline(HALF_WIDTH - cut, RING_OUTER - cut, RING_HOLE + cut);
    let wall = outline(HALF_WIDTH, RING_OUTER, RING_HOLE);
    let (below, above) = (narrowed(CUT_BELOW), narrowed(CUT_ABOVE));
    let within = THICKNESS * 0.5;
    for (face, depth) in [(&below, 0.0), (&above, THICKNESS)] {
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
        (&below, 0.0, &wall, CUT_BELOW),
        (&wall, CUT_BELOW, &wall, THICKNESS - CUT_ABOVE),
        (&wall, THICKNESS - CUT_ABOVE, &above, THICKNESS),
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

/// How far under the glass its backing is, in the logo's units: between the
/// lid and the glass, touching neither.
const BACKING_UNDER: f32 = 0.11;

/// How far inside the glass's outline its backing stops, so that it doesn't
/// show round it.
const BACKING_INSIDE: f32 = 0.08;

/// The white backing a glass emblem has, just under it. A bar of glass as
/// thick as it is wide is no window: a ray that comes in through its top
/// crosses it slantwise and leaves by the far edge of its base, or by its
/// wall. So the backing is nearly the whole of the S's outline, not only
/// its lower face: what one sees through the top is then the glass's own
/// colour, lit, and not the lid beside it.
fn backing(mesh: &mut Mesh, placing: &Placing) {
    let shape = outline(
        HALF_WIDTH - BACKING_INSIDE,
        RING_OUTER - BACKING_INSIDE,
        RING_HOLE + BACKING_INSIDE,
    );
    for [a, b, c] in &shape.fill {
        let triangle = Triangle {
            v0: placing.at(*a, -BACKING_UNDER),
            v1: placing.at(*b, -BACKING_UNDER),
            v2: placing.at(*c, -BACKING_UNDER),
        };
        mesh.push(triangle, placing.at(*a, -1.0), BACKING);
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

/// A box on the board with its top edges cut: walls, a slope in on every
/// side and a lid.
fn cut_box(mesh: &mut Mesh, footprint: [f32; 4], from: f32, to: f32, cut: f32, material: u32) {
    let [x0, z0, x1, z1] = footprint;
    let inside = vec3((x0 + x1) * 0.5, (from + to) * 0.5, (z0 + z1) * 0.5);
    let outer = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)];
    let inner = [
        (x0 + cut, z0 + cut),
        (x1 - cut, z0 + cut),
        (x1 - cut, z1 - cut),
        (x0 + cut, z1 - cut),
    ];
    let at = |(x, z): (f32, f32), y: f32| vec3(x, y, z);
    let sides = outer.iter().zip(inner).zip(
        outer
            .iter()
            .cycle()
            .skip(1)
            .zip(inner.iter().cycle().skip(1)),
    );
    for ((&a, a_in), (&b, &b_in)) in sides {
        let wall = [at(a, from), at(b, from), at(b, to - cut), at(a, to - cut)];
        quad(mesh, wall, inside, material);
        let slope = [at(a, to - cut), at(b, to - cut), at(b_in, to), at(a_in, to)];
        quad(mesh, slope, inside, material);
    }
    quad(mesh, inner.map(|corner| at(corner, to)), inside, material);
}

/// A square frame lying flat, with its outer top edge cut: the wall around
/// it, the slope, its top and the wall of its opening.
fn frame(mesh: &mut Mesh, outer: f32, inner: f32, from: f32, to: f32, cut: f32, material: u32) {
    let ring = |half: f32| [(-half, -half), (half, -half), (half, half), (-half, half)];
    let (out, top, hole) = (ring(outer), ring(outer - cut), ring(inner));
    let at = |(x, z): (f32, f32), y: f32| vec3(x, y, z);
    for side in 0..4usize {
        let pick = |corners: [(f32, f32); 4]| {
            let a = corners.get(side).copied().unwrap_or((0.0, 0.0));
            let b = corners.get((side + 1) % 4).copied().unwrap_or((0.0, 0.0));
            (a, b)
        };
        let ((a, b), (a_top, b_top), (a_hole, b_hole)) = (pick(out), pick(top), pick(hole));
        // A point inside the frame's metal on this side.
        let within = vec3(
            (a.0 + b.0 + a_hole.0 + b_hole.0) * 0.25,
            (from + to) * 0.5,
            (a.1 + b.1 + a_hole.1 + b_hole.1) * 0.25,
        );
        let wall = [at(a, from), at(b, from), at(b, to - cut), at(a, to - cut)];
        quad(mesh, wall, within, material);
        let slope = [
            at(a, to - cut),
            at(b, to - cut),
            at(b_top, to),
            at(a_top, to),
        ];
        quad(mesh, slope, within, material);
        let flat = [at(a_top, to), at(b_top, to), at(b_hole, to), at(a_hole, to)];
        quad(mesh, flat, within, material);
        let opening = [
            at(a_hole, to),
            at(b_hole, to),
            at(b_hole, from),
            at(a_hole, from),
        ];
        quad(mesh, opening, within, material);
    }
}

/// An upright cylinder of `sides` flat sides: its wall, a cut edge and a
/// lid. The part of the lid that a straight line cuts off, `marked` of the
/// way round its rim, is of the material `mark`: what a capacitor has
/// printed on top.
#[allow(clippy::too_many_arguments)]
fn can(
    mesh: &mut Mesh,
    base: Vec3,
    radius: f32,
    height: f32,
    sides: u32,
    wall: u32,
    lid: u32,
    mark: u32,
    marked: f32,
) {
    let cut = radius * 0.12;
    let inside = base + vec3(0.0, height * 0.5, 0.0);
    let around = |step: u32, radius: f32, up: f32| {
        let (sin, cos) = sin_cos_turns((step % sides) as f32 / sides as f32);
        base + vec3(radius * cos, up, radius * sin)
    };
    for step in 0..sides {
        let next = step + 1;
        let side = [
            around(step, radius, 0.0),
            around(next, radius, 0.0),
            around(next, radius, height - cut),
            around(step, radius, height - cut),
        ];
        quad(mesh, side, inside, wall);
        let slope = [
            around(step, radius, height - cut),
            around(next, radius, height - cut),
            around(next, radius - cut, height),
            around(step, radius - cut, height),
        ];
        quad(mesh, slope, inside, wall);
    }
    // The lid as a fan from one corner of its rim: the triangles up to the
    // corner the line reaches are the mark's.
    let reaches = marked * sides as f32;
    for step in 1..sides.saturating_sub(1) {
        let material = if (step as f32) < reaches { mark } else { lid };
        mesh.push(
            Triangle {
                v0: around(0, radius - cut, height),
                v1: around(step, radius - cut, height),
                v2: around(step + 1, radius - cut, height),
            },
            inside,
            material,
        );
    }
}

/// How far above the board the flat things on it are: tracks, pads and
/// vias, and what is printed over them.
const TRACK_HEIGHT: f32 = 0.004;
const PAD_HEIGHT: f32 = 0.007;
const PRINT_HEIGHT: f32 = 0.01;

/// A flat patch at a height, seen from above.
fn patch(mesh: &mut Mesh, footprint: [f32; 4], height: f32, material: u32) {
    let [x0, z0, x1, z1] = footprint;
    let corners = [
        vec3(x0, height, z0),
        vec3(x1, height, z0),
        vec3(x1, height, z1),
        vec3(x0, height, z1),
    ];
    let below = vec3((x0 + x1) * 0.5, height - 1.0, (z0 + z1) * 0.5);
    quad(mesh, corners, below, material);
}

/// A track under the mask between two points of the board.
fn track(mesh: &mut Mesh, from: (f32, f32), to: (f32, f32), half_width: f32) {
    let (a, b) = (
        vec3(from.0, TRACK_HEIGHT, from.1),
        vec3(to.0, TRACK_HEIGHT, to.1),
    );
    let along = (b - a).normalized();
    let aside = vec3(-along.z, 0.0, along.x) * half_width;
    let below = (a + b) * 0.5 - vec3(0.0, 1.0, 0.0);
    quad(
        mesh,
        [a + aside, b + aside, b - aside, a - aside],
        below,
        TRACK,
    );
}

/// A via: a ring of gold flat on the board, with its hole.
fn via(mesh: &mut Mesh, x: f32, z: f32, radius: f32, sides: u32) {
    let centre = vec3(x, PAD_HEIGHT, z);
    let below = centre - vec3(0.0, 1.0, 0.0);
    let around = |step: u32, radius: f32| {
        let (sin, cos) = sin_cos_turns((step % sides) as f32 / sides as f32);
        centre + vec3(radius * cos, 0.0, radius * sin)
    };
    let hole = radius * 0.45;
    for step in 0..sides {
        let next = step + 1;
        let ring = [
            around(step, radius),
            around(next, radius),
            around(next, hole),
            around(step, hole),
        ];
        quad(mesh, ring, below, GOLD);
        mesh.push(
            Triangle {
                v0: centre,
                v1: around(step, hole),
                v2: around(next, hole),
            },
            below,
            HOLE,
        );
    }
}

/// A heat sink: a base and thin fins close together, across its long side.
fn heat_sink(mesh: &mut Mesh, footprint: [f32; 4], height: f32) {
    const BASE: f32 = 0.4;
    const PITCH: f32 = 0.2;
    const THICK: f32 = 0.07;
    let [x0, z0, x1, z1] = footprint;
    on_board(mesh, footprint, 0.0, BASE, FINS);
    let along_x = x1 - x0 > z1 - z0;
    let length = if along_x { x1 - x0 } else { z1 - z0 };
    let fins = (length / PITCH) as u32;
    for fin in 0..fins {
        let at = fin as f32 * PITCH + (length - fins as f32 * PITCH + PITCH - THICK) * 0.5;
        let fin = if along_x {
            [x0 + at, z0, x0 + at + THICK, z1]
        } else {
            [x0, z0 + at, x1, z0 + at + THICK]
        };
        on_board(mesh, fin, BASE, height, FINS);
    }
}

/// A coil of the power stages: a block of ferrite with its edges cut and a
/// pale bar printed on top.
fn coil(mesh: &mut Mesh, x: f32, z: f32) {
    const HALF: f32 = 0.6;
    const HEIGHT: f32 = 1.05;
    cut_box(
        mesh,
        [x - HALF, z - HALF, x + HALF, z + HALF],
        0.0,
        HEIGHT,
        0.1,
        FERRITE,
    );
    patch(
        mesh,
        [x - 0.28, z - 0.07, x + 0.28, z + 0.07],
        HEIGHT + 0.002,
        SILK,
    );
}

/// A part with a terminal at each end, lying along x or along z, on its two
/// gold pads: `long`, `wide` and `tall` are its halves and its height.
fn two_ends(mesh: &mut Mesh, centre: (f32, f32), size: (f32, f32, f32), along_x: bool, body: u32) {
    let (x, z) = centre;
    let (long, wide, tall) = size;
    let turned = |along: (f32, f32), across: f32| {
        if along_x {
            [x + along.0, z - across, x + along.1, z + across]
        } else {
            [x - across, z + along.0, x + across, z + along.1]
        }
    };
    let end = long * 0.45;
    on_board(
        mesh,
        turned((end - long, long - end), wide),
        0.0,
        tall,
        body,
    );
    for side in [-1.0f32, 1.0] {
        let (near, far) = (side * (long - end), side * long);
        let span = (near.min(far), near.max(far));
        on_board(mesh, turned(span, wide + 0.006), 0.0, tall + 0.004, TIN);
        let pad = (span.0 - 0.03, span.1 + 0.03);
        patch(mesh, turned(pad, wide + 0.035), PAD_HEIGHT, GOLD);
    }
}

/// A small chip with three legs on each long side.
fn small_chip(mesh: &mut Mesh, x: f32, z: f32, along_x: bool) {
    let turned = |along: (f32, f32), across: (f32, f32)| {
        if along_x {
            [x + along.0, z + across.0, x + along.1, z + across.1]
        } else {
            [x + across.0, z + along.0, x + across.1, z + along.1]
        }
    };
    cut_box(
        mesh,
        turned((-0.17, 0.17), (-0.09, 0.09)),
        0.02,
        0.13,
        0.015,
        BLACK,
    );
    for leg in [-0.11f32, 0.0, 0.11] {
        for side in [-1.0f32, 1.0] {
            let across = (side * 0.09, side * 0.17);
            let across = (across.0.min(across.1), across.0.max(across.1));
            on_board(
                mesh,
                turned((leg - 0.025, leg + 0.025), across),
                0.0,
                0.05,
                TIN,
            );
        }
    }
}

/// A chip with legs on its four sides and a dot at its first corner.
fn large_chip(mesh: &mut Mesh, footprint: [f32; 4]) {
    const PITCH: f32 = 0.16;
    let [x0, z0, x1, z1] = footprint;
    cut_box(mesh, footprint, 0.03, 0.3, 0.04, BLACK);
    let legs = ((x1 - x0 - 0.3) / PITCH) as u32;
    for leg in 0..legs {
        let x = x0 + 0.18 + PITCH * leg as f32;
        on_board(mesh, [x, z0 - 0.2, x + 0.07, z0], 0.0, 0.09, TIN);
        on_board(mesh, [x, z1, x + 0.07, z1 + 0.2], 0.0, 0.09, TIN);
    }
    let legs = ((z1 - z0 - 0.3) / PITCH) as u32;
    for leg in 0..legs {
        let z = z0 + 0.18 + PITCH * leg as f32;
        on_board(mesh, [x0 - 0.2, z, x0, z + 0.07], 0.0, 0.09, TIN);
        on_board(mesh, [x1, z, x1 + 0.2, z + 0.07], 0.0, 0.09, TIN);
    }
    patch(
        mesh,
        [x0 + 0.14, z0 + 0.14, x0 + 0.3, z0 + 0.3],
        0.302,
        SILK,
    );
}

const LID_TOP: f32 = 1.0;
const LID_HALF: f32 = 3.15;
/// The board is this far each way; its parts stop well before.
const REACH: f32 = 60.0;
const SEED: u64 = 0x5111_0C5E_000A_5CE7;

/// The socket with its steel frame, screws and lever, and the processor in
/// it: its own board and its lid, with its cut edge and the mark at its
/// first corner.
fn socket(mesh: &mut Mesh, sides: u32) {
    on_board(mesh, [-4.6, -4.6, 4.6, 4.6], 0.0, 0.45, SOCKET);
    on_board(mesh, [-3.55, -3.55, 3.55, 3.55], 0.45, 0.58, SUBSTRATE);
    frame(mesh, 4.5, 3.28, 0.45, 0.64, 0.03, STEEL);
    for (x, z) in [
        (-3.95f32, -3.95f32),
        (3.95, -3.95),
        (3.95, 3.95),
        (-3.95, 3.95),
    ] {
        can(
            mesh,
            vec3(x, 0.64, z),
            0.3,
            0.1,
            sides,
            STEEL,
            STEEL,
            STEEL,
            0.0,
        );
        patch(mesh, [x - 0.2, z - 0.035, x + 0.2, z + 0.035], 0.7402, HOLE);
        patch(mesh, [x - 0.035, z - 0.2, x + 0.035, z + 0.2], 0.7402, HOLE);
    }
    on_board(mesh, [4.62, -4.3, 4.78, 3.2], 0.45, 0.78, STEEL);
    on_board(mesh, [4.5, -5.0, 4.95, -4.3], 0.45, 0.86, STEEL);
    cut_box(
        mesh,
        [-LID_HALF, -LID_HALF, LID_HALF, LID_HALF],
        0.58,
        LID_TOP,
        0.09,
        NICKEL,
    );
    lid_finish(mesh);
}

/// What makes the lid a lid and not a plate: the lines a brush left along
/// it, and what a laser marked on it. No letters and nobody's sign: a
/// triangle at its first corner, two rows of dashes where a part number
/// goes and a square of dots where its code does.
fn lid_finish(mesh: &mut Mesh) {
    const FLAT: f32 = LID_HALF - 0.09;
    let brushed = LID_TOP + 0.0006;
    let marked = LID_TOP + 0.0012;
    // Hair-thin strips of uneven width from side to side, close together:
    // a satin, not scratches.
    let mut z = -FLAT;
    let mut strip = 0u64;
    while z < FLAT {
        let chance = mix((strip << 8 | 3) ^ SEED);
        let wide = 0.008 + 0.022 * unit_f32(chance);
        let until = (z + wide).min(FLAT);
        patch(mesh, [-FLAT, z, FLAT, until], brushed, BRUSHED);
        z = until + 0.008 + 0.024 * unit_f32(mix(chance));
        strip += 1;
    }
    let corner = 0.28 - LID_HALF;
    mesh.push(
        Triangle {
            v0: vec3(corner, marked, corner),
            v1: vec3(corner + 0.5, marked, corner),
            v2: vec3(corner, marked, corner + 0.5),
        },
        vec3(corner, marked - 1.0, corner),
        ETCHED,
    );
    // The dashes, along the lid's near edge.
    for row in 0..2u64 {
        let z = -2.92 + 0.2 * row as f32;
        let mut x = -1.9;
        let mut dash = 0u64;
        while x < 1.7 {
            let chance = mix((row << 16 | dash << 8 | 4) ^ SEED);
            let long = 0.06 + 0.22 * unit_f32(chance);
            patch(mesh, [x, z, x + long, z + 0.1], marked, ETCHED);
            x += long + 0.05 + 0.08 * unit_f32(mix(chance));
            dash += 1;
        }
    }
    // The square of dots, in its near right corner, with two solid sides.
    const DOT: f32 = 0.055;
    const DOTS: u64 = 12;
    let (left, near) = (2.2, -2.95);
    for row in 0..DOTS {
        for column in 0..DOTS {
            let chance = mix((row << 24 | column << 8 | 5) ^ SEED);
            if row == 0 || column == 0 || chance & 1 == 0 {
                let (x, z) = (left + DOT * column as f32, near + DOT * row as f32);
                patch(mesh, [x, z, x + DOT, z + DOT], marked, ETCHED);
            }
        }
    }
}

/// The power stages behind the socket and to its left: a row of cans, a row
/// of coils and a finned heat sink each.
fn power(mesh: &mut Mesh, sides: u32) {
    let capacitor = |mesh: &mut Mesh, x: f32, z: f32| {
        can(
            mesh,
            vec3(x, 0.0, z),
            0.42,
            1.25,
            sides,
            STEEL,
            STEEL,
            ACCENT,
            0.36,
        );
    };
    for place in 0..9 {
        capacitor(mesh, -4.4 + 1.1 * place as f32, 5.55);
    }
    for place in 0..8 {
        coil(mesh, -5.6 + 1.6 * place as f32, 7.1);
    }
    heat_sink(mesh, [-6.6, 8.3, 6.6, 10.9], 2.3);
    for place in 0..7 {
        capacitor(mesh, -5.55, -3.3 + 1.1 * place as f32);
    }
    for place in 0..5 {
        coil(mesh, -7.1, -3.2 + 1.6 * place as f32);
    }
    heat_sink(mesh, [-10.9, -5.6, -8.3, 5.6], 2.3);
}

/// Four memory slots to the right, with their latches, two of them with a
/// module in.
fn memory(mesh: &mut Mesh) {
    for slot in 0..4 {
        let x = 7.3 + 1.5 * slot as f32;
        on_board(mesh, [x - 0.42, -11.0, x + 0.42, 11.0], 0.0, 0.55, SLOT);
        patch(mesh, [x - 0.1, -10.6, x + 0.1, 10.6], 0.552, HOLE);
        for z in [-11.6f32, 11.0] {
            on_board(mesh, [x - 0.5, z, x + 0.5, z + 0.6], 0.0, 1.0, SILK);
        }
        if slot & 1 == 1 {
            on_board(mesh, [x - 0.06, -10.5, x + 0.06, 10.5], 0.55, 0.9, MASK);
            cut_box(
                mesh,
                [x - 0.16, -10.4, x + 0.16, 10.4],
                0.9,
                3.1,
                0.06,
                FINS,
            );
            on_board(mesh, [x - 0.17, -10.4, x + 0.17, 10.4], 2.4, 2.5, ACCENT);
        }
    }
}

/// In front of the socket: a chip with legs all round, a fan's header, a
/// long slot further out, and behind and to the left a power socket.
fn front(mesh: &mut Mesh) {
    large_chip(mesh, [-2.9, -9.3, -0.7, -7.1]);
    on_board(mesh, [2.6, -6.95, 3.9, -6.4], 0.0, 0.75, SILK);
    for pin in 0..4 {
        let x = 2.8 + 0.3 * pin as f32;
        on_board(mesh, [x, -6.72, x + 0.08, -6.64], 0.75, 1.0, GOLD);
    }
    on_board(mesh, [-9.0, -15.5, 9.0, -14.6], 0.0, 0.9, SLOT);
    patch(mesh, [-8.7, -15.15, 8.7, -14.95], 0.902, HOLE);
    cut_box(mesh, [-7.2, 12.4, -3.8, 14.3], 0.0, 1.6, 0.05, BLACK);
    for hole in 0..8 {
        let (x, z) = (
            -6.95 + 0.82 * (hole % 4) as f32,
            12.65 + 0.85 * (hole / 4) as f32,
        );
        patch(mesh, [x, z, x + 0.55, z + 0.55], 1.602, HOLE);
    }
}

/// The footprints of everything above: no small part, via or print goes on
/// them.
const TAKEN: [[f32; 4]; 12] = [
    [-5.0, -5.1, 5.1, 5.0],
    [-5.0, 5.0, 5.0, 6.1],
    [-6.4, 6.3, 6.4, 7.9],
    [-6.7, 8.1, 6.7, 11.1],
    [-6.1, -3.9, -5.0, 3.9],
    [-7.9, -4.0, -6.3, 4.0],
    [-11.1, -5.8, -8.1, 5.8],
    [6.75, -11.8, 12.5, 11.8],
    [-3.3, -9.7, -0.3, -6.7],
    [2.4, -7.2, 4.1, -6.2],
    [-9.2, -15.7, 9.2, -14.4],
    [-7.4, 12.2, -3.6, 14.5],
];

/// The tracks under the mask: from each side of the socket, bundles of thin
/// lines that start at a row of vias, turn half a right angle all together
/// and run on; and the memory's, straight to its slots.
fn tracks(mesh: &mut Mesh, via_sides: u32) {
    const HALF_WIDTH: f32 = 0.017;
    const APART: f32 = 0.085;
    // What a corner moves along its line for each unit across, so that the
    // lines stay as far apart after the turn, and none crosses another: the
    // tangent of a quarter of a right angle.
    const TURN: f32 = 0.414_213_57;
    for side in 0..4u64 {
        // The whole side turns the same way, at the same slant.
        let all = mix((side << 16 | 2) ^ SEED);
        let turns_at = 7.2 + 1.6 * unit_f32(all);
        let shift = 0.8 + 1.4 * unit_f32(mix(all));
        let way = if all & 1 == 0 { 1.0 } else { -1.0 };
        let place = |aside: f32, out: f32| match side {
            0 => (aside, -out),
            1 => (out, aside),
            2 => (aside, out),
            _ => (-out, aside),
        };
        for bundle in 0..5u64 {
            let chance = mix((side << 16 | bundle << 8 | 3) ^ SEED);
            let middle = (bundle as f32 - 2.0) * 1.8 + (unit_f32(chance) - 0.5) * 0.3;
            let lines = 7 + (chance >> 40 & 7) as u32;
            for line in 0..lines {
                let aside = middle + (line as f32 - (lines - 1) as f32 * 0.5) * APART;
                let first = turns_at - way * aside * TURN;
                let then = aside + way * shift;
                // Every other line starts a little further out: its via
                // wouldn't fit beside its neighbour's.
                let from = 5.2 + 0.11 * (line & 1) as f32;
                let (x, z) = place(aside, from);
                via(mesh, x, z, 0.036, via_sides);
                track(mesh, place(aside, from), place(aside, first), HALF_WIDTH);
                track(
                    mesh,
                    place(aside, first),
                    place(then, first + shift),
                    HALF_WIDTH,
                );
                track(
                    mesh,
                    place(then, first + shift),
                    place(then, 34.0),
                    HALF_WIDTH,
                );
            }
        }
    }
    for line in 0..44 {
        let z = (line as f32 - 21.5) * 0.14;
        track(mesh, (4.6, z), (6.8, z * 1.5), HALF_WIDTH);
    }
}

/// What is printed in white on the board.
const PRINT_WIDTH: f32 = 0.022;

/// A printed line round a footprint.
fn printed_box(mesh: &mut Mesh, footprint: [f32; 4]) {
    let [x0, z0, x1, z1] = footprint;
    for line in [
        [x0, z0, x1, z0 + PRINT_WIDTH],
        [x0, z1 - PRINT_WIDTH, x1, z1],
        [x0, z0, x0 + PRINT_WIDTH, z1],
        [x1 - PRINT_WIDTH, z0, x1, z1],
    ] {
        patch(mesh, line, PRINT_HEIGHT, SILK);
    }
}

/// A row of printed dashes of uneven length from `x` on, where a board has
/// its lettering: nothing that reads.
fn printed_row(mesh: &mut Mesh, x: f32, z: f32, length: f32, number: u64) {
    let mut at = x;
    let mut dash = 0u64;
    while at < x + length {
        let chance = mix((number << 16 | dash << 8 | 6) ^ SEED);
        let long = 0.05 + 0.16 * unit_f32(chance);
        patch(mesh, [at, z, at + long, z + 0.09], PRINT_HEIGHT, SILK);
        at += long + 0.04 + 0.06 * unit_f32(mix(chance));
        dash += 1;
    }
}

/// The board's print: a line round the socket and round each group of big
/// parts, and rows of dashes beside them.
fn print(mesh: &mut Mesh) {
    for footprint in [
        [-4.95, -4.95, 4.95, 4.95],
        [-4.95, 5.05, 4.95, 6.05],
        [-6.3, 6.4, 6.3, 7.8],
        [-6.05, -3.85, -5.05, 3.85],
        [-7.8, -3.95, -6.4, 3.95],
        [-3.25, -9.65, -0.35, -6.75],
        [2.45, -7.15, 4.05, -6.25],
    ] {
        printed_box(mesh, footprint);
    }
    let rows = [
        (-4.9, -5.62, 2.2),
        (1.2, -5.62, 1.5),
        (-3.2, -6.5, 1.6),
        (2.5, -7.5, 1.5),
        (5.3, -3.0, 1.2),
        (5.3, 2.4, 1.2),
        (-4.6, 6.12, 1.8),
        (1.5, 6.12, 2.4),
        (-8.0, 4.25, 1.6),
        (-3.0, -10.1, 2.6),
        (1.0, -11.2, 3.0),
        (-8.5, -8.4, 2.4),
    ];
    for ((x, z, length), number) in rows.into_iter().zip(0u64..) {
        printed_row(mesh, x, z, length, number);
    }
}

/// The small parts and the vias: a grid of places, each with a part, a via
/// or nothing as its number says, more of them where the board is busy.
fn small_parts(mesh: &mut Mesh, via_sides: u32) {
    const CELL: f32 = 0.42;
    const CELLS: i32 = 62;
    for row in -CELLS..CELLS {
        for column in -CELLS..CELLS {
            let chance = mix((u64::from(row as u32) << 32 | u64::from(column as u32)) ^ SEED);
            let nudge = |bits: u64| (unit_f32(mix(chance ^ bits)) - 0.5) * 0.1;
            let x = (column as f32 + 0.5) * CELL + nudge(1);
            let z = (row as f32 + 0.5) * CELL + nudge(2);
            if TAKEN.iter().any(|&[x0, z0, x1, z1]| {
                x > x0 - 0.3 && x < x1 + 0.3 && z > z0 - 0.3 && z < z1 + 0.3
            }) {
                continue;
            }
            // How busy this part of the board is: the same for a block of
            // places.
            let block = u64::from((row >> 3) as u32) << 32 | u64::from((column >> 3) as u32);
            let busy = unit_f32(mix(block ^ SEED ^ 0x77));
            let parts = 14 + (busy * busy * 170.0) as u64;
            let (kind, pick) = (chance & 0xFF, (chance >> 8) & 0xFF);
            let along_x = (chance >> 16) & 1 == 0;
            if kind >= parts {
                if kind < parts + 90 {
                    via(mesh, x, z, 0.05, via_sides);
                }
                continue;
            }
            let (long, wide) = match pick {
                0..=95 => {
                    two_ends(mesh, (x, z), (0.135, 0.07, 0.13), along_x, CERAMIC);
                    (0.135, 0.07)
                }
                96..=159 => {
                    two_ends(mesh, (x, z), (0.085, 0.045, 0.08), along_x, CERAMIC);
                    (0.085, 0.045)
                }
                160..=223 => {
                    two_ends(mesh, (x, z), (0.085, 0.045, 0.055), along_x, BLACK);
                    (0.085, 0.045)
                }
                _ => {
                    small_chip(mesh, x, z, along_x);
                    (0.17, 0.17)
                }
            };
            // Two parts in five have their outline printed round them.
            if (chance >> 24) % 5 < 2 {
                let (long, wide) = (long + 0.075, wide + 0.075);
                let (half_x, half_z) = if along_x { (long, wide) } else { (wide, long) };
                printed_box(mesh, [x - half_x, z - half_z, x + half_x, z + half_z]);
            }
        }
    }
}

/// Everything on the board but the S.
fn board(mesh: &mut Mesh, detail: u32) {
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
        MASK,
    );
    let sides = 12 << detail;
    let via_sides = 8 << detail;
    socket(mesh, sides);
    power(mesh, sides);
    memory(mesh);
    front(mesh);
    tracks(mesh, via_sides);
    small_parts(mesh, via_sides);
    print(mesh);
}

/// Where the S lies: flat on the lid, turned as the look says, its middle
/// over the lid's.
fn placing(look: &Look) -> Placing {
    const GAP: f32 = 0.02;
    let (sin, cos) = sin_cos_turns(look.turn);
    Placing {
        origin: vec3(0.0, LID_TOP + GAP, 0.0),
        across: vec3(cos, 0.0, sin),
        up: vec3(-sin, 0.0, cos),
        deep: vec3(0.0, 1.0, 0.0),
    }
}

/// The scene, seen one of the ways of `LOOKS` or another, with its round
/// parts cut `detail` times finer.
pub fn emblem(look: &Look, detail: u32) -> Result<Scene> {
    if detail > MAX_DETAIL {
        return Err(Error::BadSetting("detail"));
    }
    let materials = materials(look);
    let mut mesh = Mesh::default();
    board(&mut mesh, detail);

    let origin = vec3(0.0, 0.0, 0.0);
    lamp(&mut mesh, vec3(-10.0, 14.0, -10.0), origin, (5.0, 5.0), KEY);
    // Wide: each cut of the glass looks at its own part of it.
    lamp(&mut mesh, look.fill_at, origin, (9.5, 5.5), FILL);
    // What the lid shows the camera, and under the glass too.
    lamp(&mut mesh, look.rim_at, origin, (7.0, 4.0), RIM);
    // Low and far behind, out of the picture and over the heat sink: its
    // light goes through the glass from the back.
    let glass = vec3(0.0, LID_TOP + 0.2, 0.0);
    lamp(&mut mesh, vec3(0.5, 8.0, 26.0), glass, (9.0, 3.0), BACK);
    let placing = placing(look);
    glass_s(&mut mesh, &placing);
    backing(&mut mesh, &placing);

    let emitters = emitters_of(&mesh, &materials);
    let focus = (look.target - look.eye).length();
    Ok(Scene {
        spheres: Vec::new(),
        bvh: bvh::build(&mesh.triangles)?,
        facets: mesh.facets,
        materials,
        emitters,
        sky: look.sky,
        direct: true,
        camera: Camera::looking(look.eye, look.target, look.half_height, 16.0 / 9.0)
            .focused(look.lens, focus),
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
        let length: f32 = TRACK_LINE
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
        for cut in [CUT_BELOW, CUT_ABOVE] {
            let face = outline(HALF_WIDTH - cut, RING_OUTER - cut, RING_HOLE + cut);
            assert_eq!(wall.fill.len(), face.fill.len());
            assert_eq!(wall.border.len(), face.border.len());
            // Each piece of the smaller one is close to the same piece of
            // the other.
            for (a, b) in wall.border.iter().zip(&face.border) {
                assert!((a[0] - b[0]).length() < 3.0 * cut, "{a:?} {b:?}");
            }
        }
    }

    /// Whether anything of `triangles` is in the way between two points.
    fn in_the_way(triangles: &[Triangle], from: Vec3, to: Vec3) -> bool {
        let along = to - from;
        triangles.iter().any(|triangle| {
            let (e1, e2) = (triangle.v1 - triangle.v0, triangle.v2 - triangle.v0);
            let p = along.cross(e2);
            let scale = 1.0 / e1.dot(p);
            let s = from - triangle.v0;
            let u = s.dot(p) * scale;
            let q = s.cross(e1);
            let v = along.dot(q) * scale;
            let t = e2.dot(q) * scale;
            u >= 0.0 && v >= 0.0 && u + v <= 1.0 && t > 1e-4 && t < 1.0 - 1e-4
        })
    }

    /// How much of the lid between a ring and the bend of the track nearest
    /// to it the camera sees, from the ring's edge to the track's: what
    /// makes the letter an S and not an 8.
    fn gap_seen(look: &Look, thickness: f32, cut: f32, ring: (f32, f32), bend: (f32, f32)) -> f32 {
        // The glass as `glass_s` makes it, with this thickness and cut.
        let placing = placing(look);
        let wall = outline(HALF_WIDTH, RING_OUTER, RING_HOLE);
        let above = outline(HALF_WIDTH - cut, RING_OUTER - cut, RING_HOLE + cut);
        let mut glass = Vec::new();
        let mut face = |corners: [Vec3; 3], depths: [f32; 3]| {
            let [a, b, c] = [0, 1, 2].map(|at| placing.at(corners[at], depths[at]));
            glass.push(Triangle {
                v0: a,
                v1: b,
                v2: c,
            });
        };
        for [a, b, c] in &above.fill {
            face([*a, *b, *c], [thickness; 3]);
        }
        let (low, high) = (thickness - cut, thickness);
        for ([a, b, _], [c, d, _]) in wall.border.iter().zip(&above.border) {
            face([*a, *b, *b], [0.0, 0.0, low]);
            face([*a, *b, *a], [0.0, low, low]);
            face([*a, *b, *d], [low, low, high]);
            face([*a, *d, *c], [low, high, high]);
        }
        let (ring, bend) = (vec3(ring.0, ring.1, 0.0), vec3(bend.0, bend.1, 0.0));
        let apart = (bend - ring).length();
        let towards = (bend - ring) * (1.0 / apart);
        let (from, to) = (RING_OUTER, apart - HALF_WIDTH);
        let steps = 200;
        let seen = (0..steps)
            .filter(|step| {
                let reach = from + (to - from) * (*step as f32 + 0.5) / steps as f32;
                let on_lid = placing.at(ring + towards * reach, 0.0);
                !in_the_way(&glass, look.eye, on_lid)
            })
            .count();
        seen as f32 / steps as f32
    }

    /// The gaps of the S are there to see from the camera: between each
    /// ring and the bend of the track beside it, a good part of the lid
    /// shows. Glass this thick with its edges hardly cut, or the thick
    /// glass the scene had at first, covers them from there: an 8.
    #[test]
    fn the_s_is_not_an_8_from_the_camera() {
        // Each ring, and the corner of the logo's line next to it.
        let gaps = [(RINGS[0], (56.0, 48.0)), (RINGS[1], (40.0, 48.0))];
        for look in &LOOKS {
            for (ring, bend) in gaps {
                let seen = gap_seen(look, THICKNESS, CUT_ABOVE, ring, bend);
                // The same glass with a narrow cut, and the first one.
                let uncut = gap_seen(look, THICKNESS, 0.6, ring, bend);
                let first = gap_seen(look, 10.0, 1.1, ring, bend);
                // And the thin one that was found to read well.
                let thin = gap_seen(look, 5.5, 0.8, ring, bend);
                let what = format!(
                    "{seen} seen, {uncut} uncut, {first} at first, {thin} thin, by {ring:?}"
                );
                assert!(seen > 0.3 && seen > 0.8 * thin, "{what}");
                assert!(uncut < seen - 0.1 && first < 0.12, "{what}");
            }
        }
    }

    /// Where a ray ends that goes through the glass as light does, bending
    /// at each face or mirrored inside: on the backing, or out of the glass
    /// without having met it.
    #[derive(Debug, PartialEq)]
    enum Ends {
        OnTheBacking,
        Leaves(Vec3),
        Lost,
    }

    fn through_the_glass(mesh: &Mesh, mut origin: Vec3, mut direction: Vec3) -> Ends {
        for _ in 0..24 {
            let mut nearest: Option<(f32, usize)> = None;
            for (index, triangle) in mesh.triangles.iter().enumerate() {
                let (e1, e2) = (triangle.v1 - triangle.v0, triangle.v2 - triangle.v0);
                let p = direction.cross(e2);
                let scale = 1.0 / e1.dot(p);
                let s = origin - triangle.v0;
                let u = s.dot(p) * scale;
                let q = s.cross(e1);
                let v = direction.dot(q) * scale;
                let t = e2.dot(q) * scale;
                let hit = u >= 0.0 && v >= 0.0 && u + v <= 1.0 && t > 1e-4;
                if hit && nearest.is_none_or(|(best, _)| t < best) {
                    nearest = Some((t, index));
                }
            }
            let Some((t, index)) = nearest else {
                return Ends::Leaves(direction);
            };
            let facet = mesh.facets[index];
            if facet.material == BACKING {
                return Ends::OnTheBacking;
            }
            let outside = facet.normal.dot(direction) < 0.0;
            let normal = if outside { facet.normal } else { -facet.normal };
            let ratio = if outside { 1.0 / 1.5 } else { 1.5 };
            let cos_in = -direction.dot(normal);
            let sin2 = ratio * ratio * (1.0 - cos_in * cos_in);
            origin = origin + direction * t;
            direction = if sin2 < 1.0 {
                (direction * ratio + normal * (ratio * cos_in - (1.0 - sin2).sqrt())).normalized()
            } else {
                direction - normal * (2.0 * direction.dot(normal))
            };
        }
        Ends::Lost
    }

    /// Through the flat top of the glass the camera sees its backing, lit,
    /// and not the lid beside it or the dark of the room: along the middle
    /// of the track, nearly every ray that goes in ends there.
    #[test]
    fn through_the_top_of_the_glass_one_sees_its_backing() {
        let look = &LOOKS[0];
        let placing = placing(look);
        let mut mesh = Mesh::default();
        glass_s(&mut mesh, &placing);
        backing(&mut mesh, &placing);
        let mut ends = [0usize; 3];
        // Across the top of each straight stretch of the logo's line.
        for pair in TRACK_LINE.windows(2) {
            let (a, b) = (
                vec3(pair[0].0, pair[0].1, 0.0),
                vec3(pair[1].0, pair[1].1, 0.0),
            );
            let along = (b - a).normalized();
            let aside = left_of(along);
            for step in 1..8 {
                let at = a + (b - a) * (step as f32 / 8.0);
                for across in [-0.8f32, -0.4, 0.0, 0.4, 0.8] {
                    let on_top = at + aside * (across * (HALF_WIDTH - CUT_ABOVE));
                    let aim = placing.at(on_top, THICKNESS);
                    let direction = (aim - look.eye).normalized();
                    match through_the_glass(&mesh, look.eye, direction) {
                        Ends::OnTheBacking => ends[0] += 1,
                        Ends::Leaves(_) => ends[1] += 1,
                        Ends::Lost => ends[2] += 1,
                    }
                }
            }
        }
        let all: usize = ends.iter().sum();
        assert!(ends[0] * 10 >= all * 9, "{ends:?} of {all}");
    }

    /// The cut of the glass that faces the camera is a prism: a ray that
    /// goes in through it is mirrored inside and comes back out, up and
    /// towards the camera. So what that cut shows, which is the widest band
    /// of the S from there, is whatever is above and behind the camera: the
    /// soft light is put there, and the cut shows it, through the glass.
    #[test]
    fn the_cut_that_faces_the_camera_shows_the_light_in_front() {
        let look = &LOOKS[0];
        let placing = placing(look);
        let mut mesh = Mesh::default();
        glass_s(&mut mesh, &placing);
        backing(&mut mesh, &placing);
        let glass = placing.at(vec3(MIDDLE, MIDDLE, 0.0), THICKNESS);
        let to_light = (look.fill_at - glass).normalized();
        let (mut back_out, mut at_the_light) = (0, 0);
        // Across the near cut of the two bars that lie across the view.
        for at in [(48.0, 48.0), (49.0, 28.0)] {
            for step in 1..10 {
                let down = CUT_ABOVE * step as f32 / 10.0;
                let lateral = HALF_WIDTH - CUT_ABOVE + down;
                let aim = placing.at(vec3(at.0, at.1 + lateral, 0.0), THICKNESS - down);
                let direction = (aim - look.eye).normalized();
                if let Ends::Leaves(out) = through_the_glass(&mesh, look.eye, direction) {
                    if out.y > 0.0 {
                        back_out += 1;
                        // Within a sixth of a right angle of the light's
                        // middle: inside the lamp.
                        at_the_light += usize::from(out.dot(to_light) > 0.966);
                    }
                }
            }
        }
        assert!(back_out >= 10, "{back_out} of 18 came back out");
        assert!(
            at_the_light * 10 >= back_out * 8,
            "{at_the_light} of {back_out}"
        );
    }

    /// Every edge of the solid is shared by exactly two triangles, with the
    /// same corners to the bit: no ray gets in or out between two of them.
    #[test]
    fn the_glass_is_closed() {
        let mut mesh = Mesh::default();
        glass_s(&mut mesh, &placing(&LOOKS[0]));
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

    /// From every camera the S is the logo's and not its mirror image, and
    /// the right way up: its upper ring is above the lower one in the
    /// picture and to its right, and three of its points turn the way they
    /// do in the logo. The whole of it is in the picture, on the lid.
    #[test]
    fn the_s_reads_as_in_the_logo_from_every_camera() {
        for look in &LOOKS {
            let placing = placing(look);
            let camera = Camera::looking(look.eye, look.target, look.half_height, 16.0 / 9.0);
            let seen = |(x, y): (f32, f32)| {
                camera
                    .project(placing.at(vec3(x, y, 0.0), THICKNESS))
                    .unwrap()
            };
            let (upper, lower, middle) = (seen(RINGS[0]), seen(RINGS[1]), seen((56.0, 48.0)));
            assert!(
                upper.1 < lower.1 && upper.0 > lower.0,
                "{upper:?} {lower:?}"
            );
            // In the logo, whose second coordinate also grows downwards.
            let turn = |a: (f32, f32), b: (f32, f32), c: (f32, f32)| {
                (b.0 - a.0) * (c.1 - a.1) - (b.1 - a.1) * (c.0 - a.0)
            };
            let drawn = turn(RINGS[0], RINGS[1], (56.0, 48.0));
            assert!(turn(upper, lower, middle) * drawn > 0.0);
            for corner in [(23.0, 19.0), (73.0, 19.0), (73.0, 77.0), (23.0, 77.0)] {
                let (across, down) = seen(corner);
                assert!((0.05..0.95).contains(&across) && (0.05..0.95).contains(&down));
                let on_lid = placing.at(vec3(corner.0, corner.1, 0.0), 0.0);
                assert!(
                    on_lid.x.abs() < LID_HALF && on_lid.z.abs() < LID_HALF,
                    "{on_lid:?}"
                );
            }
        }
    }

    #[test]
    fn every_look_is_a_scene_with_lights_and_the_same_parts() {
        let mut triangles = Vec::new();
        for look in &LOOKS {
            let scene = emblem(look, 0).unwrap();
            // Four lamps, two triangles each.
            assert_eq!(scene.emitters.len(), 8);
            assert!(scene.spheres.is_empty());
            triangles.push(scene.triangles());
        }
        assert!(triangles.iter().all(|&count| count == triangles[0]));
        assert!(triangles[0] > 100_000, "{triangles:?}");
        assert!(emblem(&LOOKS[0], MAX_DETAIL + 1).is_err());
    }

    #[test]
    fn detail_cuts_what_is_round_twice_as_fine() {
        let coarse = emblem(&LOOKS[0], 0).unwrap().triangles();
        let fine = emblem(&LOOKS[0], 1).unwrap().triangles();
        let finer = emblem(&LOOKS[0], 2).unwrap().triangles();
        // What isn't round stays, and the rest doubles with each step.
        assert!(fine > coarse);
        assert_eq!(finer - fine, 2 * (fine - coarse));
    }

    /// What the brush and the laser left is on the flat of the lid, inside
    /// its cut edge, and under the glass that lies on it: a strip sticking
    /// out over the edge, or a mark the glass sat in, would show.
    #[test]
    fn the_lids_finish_is_on_its_flat_top_and_under_the_glass() {
        let mut mesh = Mesh::default();
        socket(&mut mesh, 12);
        let flat = LID_HALF - 0.09 + 1e-4;
        let under = placing(&LOOKS[0]).origin.y;
        let mut marks = 0;
        for (triangle, facet) in mesh.triangles.iter().zip(&mesh.facets) {
            if facet.material != BRUSHED && facet.material != ETCHED {
                continue;
            }
            marks += 1;
            assert!(facet.normal.y > 0.999, "{:?}", facet.normal);
            for corner in [triangle.v0, triangle.v1, triangle.v2] {
                assert!(
                    corner.x.abs() <= flat && corner.z.abs() <= flat,
                    "{corner:?}"
                );
                assert!(corner.y > LID_TOP && corner.y < under, "{corner:?}");
            }
        }
        // Strips from side to side, two rows of dashes, a square of dots
        // and a triangle.
        assert!(marks > 150, "{marks}");
    }

    /// No part stands where another is: a small part or a via in the
    /// socket's footprint would be a mistake in the places kept free.
    #[test]
    fn the_big_parts_footprints_dont_overlap() {
        for (first, a) in TAKEN.iter().enumerate() {
            for b in TAKEN.iter().skip(first + 1) {
                let apart = a[2] <= b[0] || b[2] <= a[0] || a[3] <= b[1] || b[3] <= a[1];
                assert!(apart, "{a:?} {b:?}");
            }
        }
    }
}
