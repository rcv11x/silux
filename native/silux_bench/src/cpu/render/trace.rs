//! Following rays: what each hits first, and the light a path brings back.
//!
//! A thread carries several paths at once. One ray's steps wait for one
//! another: which node comes next isn't known until this one's boxes are
//! tested. Steps of different rays don't, so the processor overlaps them,
//! and the width of its registers gets to count.
//!
//! For that, the work goes in rounds without a branch that depends on what
//! a ray found. Each round sorts the rays by what they are about to do: test
//! a node's boxes, test a leaf's triangles, or finish. Then it does all of
//! one kind, one after another. A branch taken or not by the ray, among the
//! steps of other rays, is one the processor can't guess, and every wrong
//! guess throws away the steps it had overlapped.
//!
//! Written once over `Lanes` and compiled once per tier. A ray's result
//! doesn't depend on the order the tree is walked in: the nearest hit wins,
//! between two at the same distance the one with the lower number, and a box
//! is only skipped when it starts beyond the hit already found. And a path
//! doesn't know about the others, so how many are carried at once changes
//! the speed and nothing else.

use super::bvh::{octant, Bvh, EMPTY, LEAF, STACK, WIDTH};
use super::math::{vec3, Vec3};
use super::scene::Scene;
use super::shade::shade;
use super::simd::Lanes;
use crate::common::rng::Rng;

/// The number of a ray's hit when it hit nothing.
pub const NO_HIT: u32 = u32::MAX;
/// A ray starts this far from where the last one ended, so it doesn't hit
/// the surface it leaves.
pub(super) const START: f32 = 1e-3;
pub const MAX_BOUNCES: u32 = 12;
/// The most paths a thread carries at once. A power of two: an index into a
/// round's lists is wrapped with a mask.
pub const MAX_WAVE: usize = 32;
/// How many it carries unless told otherwise.
pub const WAVE: usize = 8;
const _: () = assert!(MAX_WAVE.is_power_of_two() && MAX_WAVE <= 256);

/// The work done, counted the same on every machine: it is what a unit
/// weighs.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Counters {
    /// Tree nodes whose eight boxes were tested.
    pub nodes: u64,
    /// Leaves whose eight triangles were tested.
    pub leaves: u64,
    pub rays: u64,
    pub paths: u64,
    /// Paths whose light wasn't a finite number, and counted as none.
    pub strays: u64,
}

impl Counters {
    pub fn add(&mut self, other: Counters) {
        self.nodes += other.nodes;
        self.leaves += other.leaves;
        self.rays += other.rays;
        self.paths += other.paths;
        self.strays += other.strays;
    }

    /// The work as one number, close to the time it takes: a leaf costs
    /// about one and a half nodes, and a ray about seven and a half besides
    /// the tree it walks (starting it, and shading what it finds). The
    /// share of each depends on the instruction tier more than on the
    /// processor: with the widest, a ray weighs nearer twelve nodes, with
    /// SSE2 nearer seven. No weight fits every tier exactly.
    pub fn weight(&self) -> u64 {
        2 * self.nodes + 3 * self.leaves + 15 * self.rays
    }
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub(super) struct Nearest {
    pub t: f32,
    pub prim: u32,
}

const NOTHING: Nearest = Nearest {
    t: f32::INFINITY,
    prim: NO_HIT,
};

/// A ray on its way through the tree.
#[repr(C, align(64))]
struct Flight {
    origin: Vec3,
    direction: Vec3,
    inverse: Vec3,
    /// The origin times the inverse, for the tier that fuses.
    scaled: Vec3,
    /// The axes along which the ray meets a box's far plane first, and the
    /// same as one number.
    backwards: [bool; 3],
    octant: usize,
    nearest: Nearest,
    /// Triangles are numbered from here: the spheres come first.
    first_triangle: u32,
    /// The child taken off the stack for this round.
    current: u32,
    top: usize,
    /// Any hit will do: the ray only asks whether something is in the way.
    any: bool,
    overflowed: bool,
    /// The children still to visit: where each one's box starts along the
    /// ray, and the child.
    near: [f32; STACK],
    child: [u32; STACK],
}

impl Flight {
    fn idle() -> Flight {
        Flight {
            origin: Vec3::ZERO,
            direction: Vec3::ZERO,
            inverse: Vec3::ZERO,
            scaled: Vec3::ZERO,
            backwards: [false; 3],
            octant: 0,
            nearest: NOTHING,
            first_triangle: 0,
            current: EMPTY,
            top: 0,
            any: false,
            overflowed: false,
            near: [0.0; STACK],
            child: [EMPTY; STACK],
        }
    }

    /// Set off along a ray that has to beat `nearest`. With `any`, the
    /// first thing it hits ends it: one that already has a hit doesn't go
    /// into the tree at all.
    #[inline(always)]
    fn launch(&mut self, bvh: &Bvh, origin: Vec3, direction: Vec3, nearest: Nearest, any: bool) {
        let inverse = vec3(1.0 / direction.x, 1.0 / direction.y, 1.0 / direction.z);
        self.origin = origin;
        self.direction = direction;
        self.inverse = inverse;
        self.scaled = origin * inverse;
        // The sign of the inverse, not of the direction: a zero that is
        // negative has to take the far plane first like any other negative.
        self.backwards = [inverse.x < 0.0, inverse.y < 0.0, inverse.z < 0.0];
        self.octant = octant(self.backwards);
        self.nearest = nearest;
        self.any = any;
        self.top = 0;
        if bvh.root != EMPTY && !(any && nearest.prim != NO_HIT) {
            if let (Some(near), Some(child)) = (self.near.first_mut(), self.child.first_mut()) {
                (*near, *child) = (0.0, bvh.root);
                self.top = 1;
            }
        }
    }

    /// Take the next child off the stack, if there is one worth visiting:
    /// one whose box starts beyond the hit already found is dropped.
    /// Without a branch: the three answers are numbers.
    #[inline(always)]
    fn take(&mut self) -> Taken {
        let waiting = self.top > 0;
        let at = self.top.wrapping_sub(1) & (STACK - 1);
        let (Some(&entered), Some(&reference)) = (self.near.get(at), self.child.get(at)) else {
            return Taken::default();
        };
        let worth = waiting & (entered <= self.nearest.t);
        let leaf = reference & LEAF != 0;
        self.top -= usize::from(waiting);
        self.current = reference;
        Taken {
            waiting,
            node: worth & !leaf,
            leaf: worth & leaf,
        }
    }
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
struct Taken {
    /// There was something on the stack.
    waiting: bool,
    node: bool,
    leaf: bool,
}

/// # Safety
/// The processor runs `L`'s instructions.
#[inline(always)]
unsafe fn splat3<L: Lanes>(v: Vec3) -> [L::F; 3] {
    // SAFETY: the caller's guarantee.
    unsafe { [L::splat(v.x), L::splat(v.y), L::splat(v.z)] }
}

/// # Safety
/// The processor runs `L`'s instructions.
#[inline(always)]
unsafe fn load3<L: Lanes>(from: &[[f32; WIDTH]; 3]) -> [L::F; 3] {
    let [x, y, z] = from;
    // SAFETY: the caller's guarantee.
    unsafe { [L::load(x), L::load(y), L::load(z)] }
}

/// # Safety
/// The processor runs `L`'s instructions.
#[inline(always)]
unsafe fn dot<L: Lanes>(a: [L::F; 3], b: [L::F; 3]) -> L::F {
    let ([ax, ay, az], [bx, by, bz]) = (a, b);
    // SAFETY: the caller's guarantee.
    unsafe { L::mul_add(az, bz, L::mul_add(ay, by, L::mul(ax, bx))) }
}

/// # Safety
/// The processor runs `L`'s instructions.
#[inline(always)]
unsafe fn cross<L: Lanes>(a: [L::F; 3], b: [L::F; 3]) -> [L::F; 3] {
    let ([ax, ay, az], [bx, by, bz]) = (a, b);
    // SAFETY: the caller's guarantee.
    unsafe {
        [
            L::mul_sub(ay, bz, L::mul(az, by)),
            L::mul_sub(az, bx, L::mul(ax, bz)),
            L::mul_sub(ax, by, L::mul(ay, bx)),
        ]
    }
}

/// Test the eight boxes of the node the ray took, and put on its stack the
/// children it hit.
///
/// # Safety
/// The processor runs `L`'s instructions.
#[inline(always)]
unsafe fn node_step<L: Lanes>(bvh: &Bvh, flight: &mut Flight) {
    let Some(node) = bvh.nodes.get(flight.current as usize) else {
        return;
    };
    let window = (
        flight
            .near
            .get_mut(flight.top..)
            .and_then(|rest| rest.first_chunk_mut::<WIDTH>()),
        flight
            .child
            .get_mut(flight.top..)
            .and_then(|rest| rest.first_chunk_mut::<WIDTH>()),
        node.order.get(flight.octant),
    );
    let (Some(near_window), Some(child_window), Some(&order)) = window else {
        flight.overflowed = true;
        return;
    };
    // SAFETY: the caller's guarantee covers every `L::` call below.
    unsafe {
        // Each box is three pairs of planes; the ray is inside it from the
        // last near plane it crosses to the first far one. What isn't a
        // number (a ray along a plane it starts on) drops out, because the
        // limit it is compared with always comes second.
        let (o, inv, o_inv) = (
            splat3::<L>(flight.origin),
            splat3::<L>(flight.inverse),
            splat3::<L>(flight.scaled),
        );
        let mut near = L::splat(START);
        let mut far = L::splat(flight.nearest.t);
        let axes = node.lo.iter().zip(&node.hi).zip(flight.backwards);
        for ((((lo, hi), backwards), o), (inv, o_inv)) in
            axes.zip(o).zip(inv.into_iter().zip(o_inv))
        {
            let (first, last) = if backwards { (hi, lo) } else { (lo, hi) };
            near = L::max(L::slab(L::load(first), o, inv, o_inv), near);
            far = L::min(L::slab(L::load(last), o, inv, o_inv), far);
        }
        // A slot without a child has a box nothing hits.
        let count = L::push(
            near,
            L::le(near, far),
            &node.child,
            order,
            near_window,
            child_window,
        );
        flight.top += count;
    }
}

/// Test the eight triangles of the leaf the ray took.
///
/// # Safety
/// The processor runs `L`'s instructions.
#[inline(always)]
unsafe fn leaf_step<L: Lanes>(bvh: &Bvh, flight: &mut Flight) {
    let Some(leaf) = bvh.leaves.get((flight.current & !LEAF) as usize) else {
        return;
    };
    // SAFETY: the caller's guarantee covers every `L::` call below.
    unsafe {
        // Möller and Trumbore's test, eight triangles at a time. A flat
        // triangle, and a lane without one, divide by zero and fail every
        // comparison.
        let (o, d) = (splat3::<L>(flight.origin), splat3::<L>(flight.direction));
        let (e1, e2, v0) = (
            load3::<L>(&leaf.e1),
            load3::<L>(&leaf.e2),
            load3::<L>(&leaf.v0),
        );
        let (zero, one, start) = (L::splat(0.0), L::splat(1.0), L::splat(START));
        let p = cross::<L>(d, e2);
        let scale = L::div(one, dot::<L>(e1, p));
        let ([ox, oy, oz], [vx, vy, vz]) = (o, v0);
        let s = [L::sub(ox, vx), L::sub(oy, vy), L::sub(oz, vz)];
        let u = L::mul(dot::<L>(s, p), scale);
        let q = cross::<L>(s, e1);
        let v = L::mul(dot::<L>(d, q), scale);
        let t = L::mul(dot::<L>(e2, q), scale);
        let inside = L::both(
            L::both(L::le(zero, u), L::le(zero, v)),
            L::le(L::add(u, v), one),
        );
        let ahead = L::both(L::lt(start, t), L::le(t, L::splat(flight.nearest.t)));
        let mut hits = L::bits(L::both(inside, ahead));
        // Most leaves a ray tests it misses: this one is easy to guess.
        if hits == 0 {
            return;
        }
        let mut distances = [0.0; WIDTH];
        L::store(t, &mut distances);
        while hits != 0 {
            let lane = hits.trailing_zeros() as usize;
            hits &= hits - 1;
            let (Some(&t), Some(&id)) = (distances.get(lane), leaf.id.get(lane)) else {
                continue;
            };
            let prim = id.wrapping_add(flight.first_triangle);
            let nearest = flight.nearest;
            if t < nearest.t || (t == nearest.t && prim < nearest.prim) {
                flight.nearest = Nearest { t, prim };
            }
        }
        if flight.any {
            flight.top = 0;
        }
    }
}

/// What a path's ray in flight is for.
#[derive(Debug, Clone, Copy, PartialEq)]
enum Errand {
    /// Finding what the path hits next.
    Next,
    /// Asking whether a light reaches the last point: the light it brings
    /// if nothing is in the way, and whether the path goes on afterwards.
    Shadow { light: Vec3, goes_on: bool },
}

/// A path between the camera and wherever it ends, one ray at a time.
pub(super) struct Path {
    flight: Flight,
    errand: Errand,
    /// Where the path is and where it goes next.
    pub origin: Vec3,
    pub direction: Vec3,
    /// How much of the light found from here on reaches the camera.
    pub carried: Vec3,
    pub light: Vec3,
    pub bounce: u32,
    /// The path comes straight from the camera, a mirror or glass: a light
    /// it runs into wasn't already asked for at the last point.
    pub sharp: bool,
    /// How likely its direction was, per unit of solid angle, where the
    /// last surface both asked a light and may run into one: the two ways
    /// then share the light between them. Zero where that isn't so.
    pub likelihood: f32,
    pub rng: Rng,
}

impl Path {
    /// What the ray that just ended hit.
    pub fn hit(&self) -> Nearest {
        self.flight.nearest
    }
}

/// Send a ray from where the path is: the spheres are tested here, and the
/// tree is left for the rounds. `limit` and `any` are for a ray that asks
/// whether anything is nearer than a light.
#[inline(always)]
fn launch(
    scene: &Scene,
    path: &mut Path,
    direction: Vec3,
    limit: f32,
    any: bool,
    counters: &mut Counters,
) {
    counters.rays += 1;
    let origin = path.origin;
    let mut nearest = Nearest {
        t: limit,
        prim: NO_HIT,
    };
    for (sphere, index) in scene.spheres.iter().zip(0u32..) {
        let from_center = origin - sphere.center;
        let half_b = from_center.dot(direction);
        let c = from_center.dot(from_center) - sphere.radius * sphere.radius;
        let discriminant = half_b * half_b - c;
        if discriminant < 0.0 {
            continue;
        }
        let root = discriminant.sqrt();
        // The near crossing, or the far one from inside the sphere.
        let mut t = -half_b - root;
        if t <= START {
            t = root - half_b;
        }
        if t > START && t < nearest.t {
            nearest = Nearest { t, prim: index };
        }
    }
    path.flight.first_triangle = scene.spheres.len() as u32;
    path.flight
        .launch(&scene.bvh, origin, direction, nearest, any);
}

/// One of the paths a thread carries, and the pixel it is working for.
pub(super) struct Slot {
    path: Path,
    /// Whatever the caller keeps about the pixel this slot is on.
    pub pixel: usize,
    pub sample: u32,
    pub sum: Vec3,
    pub busy: bool,
}

impl Slot {
    /// Start a path from the camera.
    #[inline(always)]
    pub fn begin(
        &mut self,
        scene: &Scene,
        origin: Vec3,
        direction: Vec3,
        rng: Rng,
        counters: &mut Counters,
    ) {
        self.path.origin = origin;
        self.path.direction = direction;
        self.path.carried = Vec3::splat(1.0);
        self.path.light = Vec3::ZERO;
        self.path.bounce = 0;
        self.path.sharp = true;
        self.path.likelihood = 0.0;
        self.path.rng = rng;
        self.path.errand = Errand::Next;
        launch(
            scene,
            &mut self.path,
            direction,
            f32::INFINITY,
            false,
            counters,
        );
    }

    /// The path's ray has nothing left to visit. When the path ends there,
    /// the light it brought; otherwise its next ray is on its way: first
    /// one towards a light, if the surface asks for it, and then the one
    /// that carries the path on.
    #[inline(always)]
    pub fn settle(&mut self, scene: &Scene, counters: &mut Counters) -> Option<Vec3> {
        let path = &mut self.path;
        let goes_on = match path.errand {
            Errand::Shadow { light, goes_on } => {
                if path.hit().prim == NO_HIT {
                    path.light = path.light + light;
                }
                goes_on
            }
            Errand::Next => {
                let shaded = shade(scene, path);
                if let Some(shadow) = shaded.shadow {
                    path.errand = Errand::Shadow {
                        light: shadow.light,
                        goes_on: shaded.goes_on,
                    };
                    launch(scene, path, shadow.direction, shadow.limit, true, counters);
                    return None;
                }
                shaded.goes_on
            }
        };
        if !goes_on {
            return Some(path.light);
        }
        path.errand = Errand::Next;
        launch(scene, path, path.direction, f32::INFINITY, false, counters);
        None
    }

    fn overflowed(&self) -> bool {
        self.path.flight.overflowed
    }
}

/// The slots that have each kind of work in a round, by their position.
pub(super) struct Round {
    nodes: [u8; MAX_WAVE],
    leaves: [u8; MAX_WAVE],
    ended: [u8; MAX_WAVE],
    ended_count: usize,
}

impl Default for Round {
    fn default() -> Self {
        Round {
            nodes: [0; MAX_WAVE],
            leaves: [0; MAX_WAVE],
            ended: [0; MAX_WAVE],
            ended_count: 0,
        }
    }
}

impl Round {
    /// The slots whose ray ended in this round, to be settled.
    pub fn ended(&self) -> impl Iterator<Item = usize> + '_ {
        self.ended
            .iter()
            .take(self.ended_count)
            .map(|slot| usize::from(*slot))
    }

    /// One round: every busy slot takes the next child off its ray's stack,
    /// then the nodes are tested, then the leaves. The rays with nothing
    /// left are listed in `ended`.
    ///
    /// # Safety
    /// The processor runs `L`'s instructions.
    #[inline(always)]
    pub unsafe fn run<L: Lanes>(&mut self, bvh: &Bvh, slots: &mut [Slot], counters: &mut Counters) {
        let (mut nodes, mut leaves, mut ended) = (0, 0, 0);
        for (slot, position) in slots.iter_mut().zip(0u8..) {
            let taken = slot.path.flight.take();
            // Each slot is written to the three lists and stays in the one
            // it belongs to: nothing here branches on what the ray found.
            let places = (
                self.nodes.get_mut(nodes & (MAX_WAVE - 1)),
                self.leaves.get_mut(leaves & (MAX_WAVE - 1)),
                self.ended.get_mut(ended & (MAX_WAVE - 1)),
            );
            if let (Some(node), Some(leaf), Some(end)) = places {
                (*node, *leaf, *end) = (position, position, position);
            }
            nodes += usize::from(taken.node);
            leaves += usize::from(taken.leaf);
            ended += usize::from(slot.busy & !taken.waiting);
        }
        self.ended_count = ended;
        counters.nodes += nodes as u64;
        counters.leaves += leaves as u64;
        for position in self.nodes.iter().take(nodes) {
            if let Some(slot) = slots.get_mut(usize::from(*position)) {
                // SAFETY: the caller's guarantee.
                unsafe { node_step::<L>(bvh, &mut slot.path.flight) };
            }
        }
        for position in self.leaves.iter().take(leaves) {
            if let Some(slot) = slots.get_mut(usize::from(*position)) {
                // SAFETY: the caller's guarantee.
                unsafe { leaf_step::<L>(bvh, &mut slot.path.flight) };
            }
        }
    }
}

/// What a thread keeps between units: the paths it carries, set up once.
pub struct Scratch {
    slots: Box<[Slot]>,
    wave: usize,
}

impl Default for Scratch {
    fn default() -> Self {
        Scratch::carrying(WAVE)
    }
}

impl Scratch {
    /// A scratch that carries `wave` paths at once, between one and
    /// `MAX_WAVE`. How many changes the speed and no result.
    pub fn carrying(wave: usize) -> Scratch {
        let slots = (0..MAX_WAVE)
            .map(|_| Slot {
                path: Path {
                    flight: Flight::idle(),
                    origin: Vec3::ZERO,
                    direction: Vec3::ZERO,
                    errand: Errand::Next,
                    carried: Vec3::ZERO,
                    light: Vec3::ZERO,
                    bounce: 0,
                    sharp: true,
                    likelihood: 0.0,
                    rng: Rng::new(0),
                },
                pixel: 0,
                sample: 0,
                sum: Vec3::ZERO,
                busy: false,
            })
            .collect();
        Scratch {
            slots,
            wave: wave.clamp(1, MAX_WAVE),
        }
    }

    pub fn wave(&self) -> usize {
        self.wave
    }

    /// The slots in use, all idle.
    pub(super) fn slots(&mut self) -> &mut [Slot] {
        let wave = self.wave;
        let slots = self.slots.get_mut(..wave).unwrap_or(&mut []);
        for slot in slots.iter_mut() {
            slot.busy = false;
            slot.path.flight.top = 0;
            slot.path.flight.overflowed = false;
        }
        slots
    }

    /// Whether some ray ran out of stack: a tree deeper than `build` allows.
    pub(super) fn overflowed(&self) -> bool {
        self.slots.iter().any(Slot::overflowed)
    }
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;
    use crate::cpu::render::bvh::tests::scattered as scattered_triangles;
    use crate::cpu::render::bvh::{build, Triangle};
    use crate::cpu::render::math::unit_f32;
    use crate::cpu::render::simd::Portable;
    #[cfg(target_arch = "x86_64")]
    use crate::cpu::render::simd::{Avx2, Avx512, Sse2};

    fn rays(count: usize, seed: u64) -> Vec<(Vec3, Vec3)> {
        let mut rng = Rng::new(seed);
        let mut unit = || unit_f32(rng.next_u64());
        (0..count)
            .map(|_| {
                let origin = vec3(unit(), unit(), unit()) * 14.0 - Vec3::splat(2.0);
                let towards = vec3(unit(), unit(), unit()) * 10.0;
                (origin, (towards - origin).normalized())
            })
            .collect()
    }

    /// The same test as the walk's, one triangle at a time and all of them.
    fn by_brute_force(triangles: &[Triangle], origin: Vec3, direction: Vec3) -> Nearest {
        let mut nearest = NOTHING;
        for (triangle, index) in triangles.iter().zip(0u32..) {
            let (e1, e2) = (triangle.v1 - triangle.v0, triangle.v2 - triangle.v0);
            let p = direction.cross(e2);
            let scale = 1.0 / e1.dot(p);
            let s = origin - triangle.v0;
            let u = s.dot(p) * scale;
            let q = s.cross(e1);
            let v = direction.dot(q) * scale;
            let t = e2.dot(q) * scale;
            let hit = 0.0 <= u && 0.0 <= v && u + v <= 1.0 && START < t;
            if hit && (t < nearest.t || (t == nearest.t && index < nearest.prim)) {
                nearest = Nearest { t, prim: index };
            }
        }
        nearest
    }

    /// A ray alone to its end, a step at a time: what the rounds have to
    /// do for each of the rays they carry.
    ///
    /// # Safety
    /// The processor runs `L`'s instructions.
    unsafe fn fly<L: Lanes>(bvh: &Bvh, flight: &mut Flight, counters: &mut Counters) {
        while flight.top > 0 {
            flight.top -= 1;
            let (entered, reference) = (flight.near[flight.top], flight.child[flight.top]);
            if entered > flight.nearest.t {
                continue;
            }
            flight.current = reference;
            // SAFETY: the caller's guarantee.
            unsafe {
                if reference & LEAF != 0 {
                    counters.leaves += 1;
                    leaf_step::<L>(bvh, flight);
                } else {
                    counters.nodes += 1;
                    node_step::<L>(bvh, flight);
                }
            }
        }
        assert!(!flight.overflowed);
    }

    /// # Safety
    /// The processor runs `L`'s instructions.
    unsafe fn walked<L: Lanes>(bvh: &Bvh, origin: Vec3, direction: Vec3) -> (Nearest, Counters) {
        let mut flight = Box::new(Flight::idle());
        let mut counters = Counters::default();
        flight.launch(bvh, origin, direction, NOTHING, false);
        // SAFETY: the caller's guarantee.
        unsafe { fly::<L>(bvh, &mut flight, &mut counters) };
        (flight.nearest, counters)
    }

    fn slot() -> Box<Slot> {
        let mut scratch = Scratch::carrying(1);
        let slots = std::mem::take(&mut scratch.slots);
        Box::new(slots.into_vec().remove(0))
    }

    /// A whole path alone, without rounds: the light it brings and the work
    /// it takes.
    pub(crate) fn path_alone(
        scene: &Scene,
        origin: Vec3,
        direction: Vec3,
        rng: Rng,
    ) -> (Vec3, Counters) {
        let mut slot = slot();
        let mut counters = Counters::default();
        slot.begin(scene, origin, direction, rng, &mut counters);
        loop {
            // SAFETY: plain floats run anywhere.
            unsafe { fly::<Portable>(&scene.bvh, &mut slot.path.flight, &mut counters) };
            if let Some(light) = slot.settle(scene, &mut counters) {
                return (light, counters);
            }
        }
    }

    #[test]
    fn the_walk_finds_what_testing_every_triangle_finds() {
        let triangles = scattered_triangles(3000, 21);
        let bvh = build(&triangles).unwrap();
        let mut hits = 0;
        for (origin, direction) in rays(2000, 4) {
            let expected = by_brute_force(&triangles, origin, direction);
            // SAFETY: plain floats run anywhere.
            let (found, counters) = unsafe { walked::<Portable>(&bvh, origin, direction) };
            assert_eq!(found, expected);
            hits += usize::from(found.prim != NO_HIT);
            // The tree has to save work, not only agree.
            assert!(counters.leaves < 200, "{}", counters.leaves);
        }
        assert!(hits > 500, "{hits}");
    }

    #[cfg(target_arch = "x86_64")]
    #[test]
    fn every_tier_walks_to_the_same_hit_by_the_same_steps() {
        let triangles = scattered_triangles(3000, 22);
        let bvh = build(&triangles).unwrap();
        let avx2 = std::arch::is_x86_feature_detected!("avx2");
        let masked = crate::cpu::render::Kernel::Avx512.is_available();
        for (origin, direction) in rays(2000, 5) {
            // SAFETY: plain floats run anywhere.
            let portable = unsafe { walked::<Portable>(&bvh, origin, direction) };
            // SAFETY: SSE2 is part of x86-64.
            assert_eq!(unsafe { walked::<Sse2>(&bvh, origin, direction) }, portable);
            if avx2 {
                // SAFETY: the processor just said it has AVX2.
                assert_eq!(unsafe { walked::<Avx2>(&bvh, origin, direction) }, portable);
            }
            if masked {
                // SAFETY: the processor just said it has AVX-512F and VL.
                let found = unsafe { walked::<Avx512>(&bvh, origin, direction) };
                assert_eq!(found, portable);
            }
        }
    }

    #[test]
    fn rays_along_the_axes_and_from_inside_a_box_are_walked() {
        let triangles = scattered_triangles(500, 23);
        let bvh = build(&triangles).unwrap();
        let mut hits = 0;
        for triangle in &triangles {
            let middle = (triangle.v0 + triangle.v1 + triangle.v2) * (1.0 / 3.0);
            for (axis, sign) in [
                (0, 1.0),
                (1, 1.0),
                (2, 1.0),
                (0, -1.0),
                (1, -1.0),
                (2, -1.0),
            ] {
                // A direction with two zeros, one of them negative.
                let mut direction = vec3(0.0, -0.0, 0.0);
                match axis {
                    0 => direction.x = sign,
                    1 => direction.y = sign,
                    _ => direction.z = sign,
                }
                let origin = middle - direction * 3.0;
                let expected = by_brute_force(&triangles, origin, direction);
                // SAFETY: plain floats run anywhere.
                let (found, _) = unsafe { walked::<Portable>(&bvh, origin, direction) };
                assert_eq!(found, expected);
                hits += usize::from(found.prim != NO_HIT);
            }
        }
        assert!(hits > 1000, "{hits}");
    }

    #[test]
    fn of_two_triangles_at_the_same_distance_the_lower_number_wins() {
        let one = Triangle {
            v0: vec3(-1.0, -1.0, 5.0),
            v1: vec3(1.0, -1.0, 5.0),
            v2: vec3(0.0, 1.0, 5.0),
        };
        // Many copies: they end up in different leaves and nodes.
        let bvh = build(&vec![one; 300]).unwrap();
        let towards = vec3(0.0, 0.0, 1.0);
        // SAFETY: plain floats run anywhere.
        let (found, _) = unsafe { walked::<Portable>(&bvh, Vec3::ZERO, towards) };
        assert_eq!(found, Nearest { t: 5.0, prim: 0 });
    }

    /// The nearest box is walked first, whichever way the ray goes: a ray
    /// that hits something in it doesn't open the ones behind.
    #[test]
    fn the_nearest_child_is_visited_first() {
        // Six walls one behind another, each of eight triangles, which is a
        // leaf.
        let mut triangles = Vec::new();
        for wall in 1..=6 {
            let z = wall as f32 * 10.0;
            let one = Triangle {
                v0: vec3(-4.0, -4.0, z),
                v1: vec3(4.0, -4.0, z),
                v2: vec3(0.0, 4.0, z),
            };
            triangles.extend([one; 8]);
        }
        let bvh = build(&triangles).unwrap();
        for (from, towards, wall) in [
            (Vec3::ZERO, vec3(0.0, 0.0, 1.0), 0),
            (vec3(0.0, 0.0, 70.0), vec3(0.0, 0.0, -1.0), 5),
        ] {
            // SAFETY: plain floats run anywhere.
            let (found, counters) = unsafe { walked::<Portable>(&bvh, from, towards) };
            let expected = Nearest {
                t: 10.0,
                prim: wall * 8,
            };
            assert_eq!(found, expected);
            assert_eq!(found, by_brute_force(&triangles, from, towards));
            // The node and the nearest wall's leaf, and no other leaf.
            assert_eq!((counters.nodes, counters.leaves), (1, 1));
        }
    }

    /// A path's first ray, walked alone.
    fn first_hit(scene: &Scene, origin: Vec3, direction: Vec3) -> Nearest {
        let mut slot = slot();
        let mut counters = Counters::default();
        slot.begin(scene, origin, direction, Rng::new(1), &mut counters);
        // SAFETY: plain floats run anywhere.
        unsafe { fly::<Portable>(&scene.bvh, &mut slot.path.flight, &mut counters) };
        assert_eq!(counters.rays, 1);
        slot.path.flight.nearest
    }

    #[test]
    fn a_ray_inside_a_sphere_hits_its_far_side() {
        let scene = crate::cpu::render::scene::prototype(0).unwrap();
        // From the middle of the glass sphere, of radius 2, straight up.
        let (origin, up) = (vec3(0.0, 2.0, 0.0), vec3(0.0, 1.0, 0.0));
        assert_eq!(first_hit(&scene, origin, up), Nearest { t: 2.0, prim: 0 });
        // And from above it, down: its near side, not the floor behind.
        let above = vec3(0.0, 9.0, 0.0);
        assert_eq!(first_hit(&scene, above, -up), Nearest { t: 5.0, prim: 0 });
    }

    #[test]
    fn taking_from_the_stack_says_what_comes_next() {
        let mut flight = Box::new(Flight::idle());
        assert_eq!(flight.take(), Taken::default());
        // A node, a leaf beyond the hit already found, and a leaf.
        flight.nearest = Nearest { t: 5.0, prim: 3 };
        for (at, (near, child)) in [(1.0, 7), (6.0, LEAF | 2), (5.0, LEAF | 9)]
            .into_iter()
            .enumerate()
        {
            (flight.near[at], flight.child[at]) = (near, child);
        }
        flight.top = 3;
        let leaf = Taken {
            waiting: true,
            node: false,
            leaf: true,
        };
        // As far as the hit is still worth a visit: it may hold a lower
        // number at the same distance.
        assert_eq!((flight.take(), flight.current), (leaf, LEAF | 9));
        let dropped = Taken {
            waiting: true,
            node: false,
            leaf: false,
        };
        assert_eq!(flight.take(), dropped);
        let node = Taken {
            waiting: true,
            node: true,
            leaf: false,
        };
        assert_eq!((flight.take(), flight.current, flight.top), (node, 7, 0));
        assert_eq!(flight.take(), Taken::default());
    }

    /// A ray that only asks whether something is in the way stops at the
    /// first thing it hits, and doesn't look beyond its limit.
    #[test]
    fn a_ray_that_takes_any_hit_stops_at_the_first() {
        let mut triangles = Vec::new();
        for wall in 1..=6 {
            let z = wall as f32 * 10.0;
            let one = Triangle {
                v0: vec3(-4.0, -4.0, z),
                v1: vec3(4.0, -4.0, z),
                v2: vec3(0.0, 4.0, z),
            };
            triangles.extend([one; 8]);
        }
        let bvh = build(&triangles).unwrap();
        let towards = vec3(0.0, 0.0, 1.0);
        let within = |limit: f32| {
            let mut flight = Box::new(Flight::idle());
            let mut counters = Counters::default();
            let nothing_yet = Nearest {
                t: limit,
                prim: NO_HIT,
            };
            flight.launch(&bvh, Vec3::ZERO, towards, nothing_yet, true);
            // SAFETY: plain floats run anywhere.
            unsafe { fly::<Portable>(&bvh, &mut flight, &mut counters) };
            (flight.nearest.prim != NO_HIT, counters.leaves)
        };
        // Six walls on the way: the first is enough.
        assert_eq!(within(f32::INFINITY), (true, 1));
        assert_eq!(within(10.0), (true, 1));
        // Nothing before the first wall: its box isn't even opened.
        assert_eq!(within(9.5), (false, 0));
        // One that starts with a hit doesn't go into the tree.
        let mut flight = Box::new(Flight::idle());
        flight.launch(&bvh, Vec3::ZERO, towards, Nearest { t: 3.0, prim: 0 }, true);
        assert_eq!(flight.top, 0);

        // Many triangles in one place, in many leaves, all as far: a ray
        // after the nearest has to look at every one for the lowest number,
        // and one that takes any stops at the first leaf.
        let one = triangles[0];
        let bvh = build(&vec![one; 300]).unwrap();
        let leaves = |any: bool| {
            let mut flight = Box::new(Flight::idle());
            let mut counters = Counters::default();
            flight.launch(&bvh, Vec3::ZERO, towards, NOTHING, any);
            // SAFETY: plain floats run anywhere.
            unsafe { fly::<Portable>(&bvh, &mut flight, &mut counters) };
            assert_eq!(flight.nearest.t, 10.0);
            counters.leaves
        };
        assert_eq!((leaves(true), leaves(false)), (1, 40));
    }

    #[test]
    fn a_scratch_carries_between_one_path_and_the_most() {
        assert_eq!(Scratch::default().wave(), WAVE);
        assert_eq!(Scratch::carrying(0).wave(), 1);
        assert_eq!(Scratch::carrying(1000).wave(), MAX_WAVE);
        assert_eq!(Scratch::carrying(5).slots().len(), 5);
    }
}
