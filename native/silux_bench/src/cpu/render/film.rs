//! The picture as units of work: a tile of it at one pass, the sums that
//! unit must produce, and their fingerprint.
//!
//! The first passes double, so the whole picture is there at once and then
//! clears up: one sample for every pixel, another, two, four. From the pass
//! that would add `UNIT_SAMPLES` on, every pass adds that many: a unit that
//! kept growing would end up taking seconds, and the figure would depend on
//! which of those a run happened to end in. Every sample has its own seed,
//! from its pixel and its number, so which thread renders a unit, and when,
//! doesn't change what comes out.

use super::math::{unit_f32, Vec3};
use super::scene::Scene;
#[cfg(target_arch = "aarch64")]
use super::simd::Neon;
#[cfg(target_arch = "x86_64")]
use super::simd::{Avx2, Avx2Fused, Avx512, Sse2};
use super::simd::{Lanes, Portable};
use super::trace::{Counters, Round, Scratch, Slot};
use super::Kernel;
use crate::common::error::{Error, Result};
use crate::common::hash::{mix, Fingerprint};
use crate::common::rng::Rng;

/// The samples a pass adds to each pixel once the first ones have doubled
/// up to it. A power of two.
pub const UNIT_SAMPLES: u32 = 32;
/// More passes than any table has: this many are over a hundred thousand
/// samples per pixel.
pub const MAX_PASSES: u32 = 4096;
const _: () = assert!(UNIT_SAMPLES.is_power_of_two());
const SEED: u64 = 0x5111_0C5E_5EED_0001;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Layout {
    pub width: u32,
    pub height: u32,
    /// The side of a tile, in pixels. Those on the right and bottom edges
    /// are cut where the picture ends.
    pub tile: u32,
}

impl Layout {
    pub const FULL: Layout = Layout {
        width: 1280,
        height: 720,
        tile: 40,
    };

    pub fn columns(&self) -> u32 {
        self.width.div_ceil(self.tile.max(1))
    }

    pub fn rows(&self) -> u32 {
        self.height.div_ceil(self.tile.max(1))
    }

    pub fn tiles(&self) -> u32 {
        self.columns() * self.rows()
    }

    /// A tile's left, top, width and height.
    pub fn rect(&self, tile: u32) -> Option<(u32, u32, u32, u32)> {
        if self.tile == 0 || tile >= self.tiles() {
            return None;
        }
        let left = (tile % self.columns()) * self.tile;
        let top = (tile / self.columns()) * self.tile;
        Some((
            left,
            top,
            self.tile.min(self.width - left),
            self.tile.min(self.height - top),
        ))
    }

    /// The order a pass takes the tiles in: always the same one, and with
    /// no pattern. A run that stops part of the way through a pass has then
    /// rendered tiles from all over the picture, not its top rows: what it
    /// did by then is a fair sample of the whole.
    pub fn order(&self) -> Vec<u32> {
        const SEED: u64 = 0x5111_0C5E_0000_0DE4;
        let mut order: Vec<u32> = (0..self.tiles()).collect();
        // Fisher and Yates, with the hash for dice.
        for last in (1..order.len()).rev() {
            let pick = mix(SEED ^ last as u64) % (last as u64 + 1);
            order.swap(last, pick as usize);
        }
        order
    }

    /// How many floats a tile's sums are: three per pixel.
    pub fn floats(&self, tile: u32) -> Option<usize> {
        let (_, _, width, height) = self.rect(tile)?;
        Some(width as usize * height as usize * 3)
    }
}

/// The first sample a pass adds to each pixel, and how many.
pub fn pass_samples(pass: u32) -> (u32, u32) {
    // The passes that double: 1, 1, 2, 4… up to half a unit's samples.
    let doubling = UNIT_SAMPLES.trailing_zeros() + 1;
    match pass {
        0 => (0, 1),
        _ if pass < doubling => (1 << (pass - 1), 1 << (pass - 1)),
        _ => (UNIT_SAMPLES * (pass - doubling + 1), UNIT_SAMPLES),
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Unit {
    pub pass: u32,
    pub tile: u32,
}

struct Job<'a> {
    scene: &'a Scene,
    layout: Layout,
    unit: Unit,
}

/// A path's light if every part of it is a finite number. What isn't a
/// number has no bits of its own: its sign and payload depend on who made it
/// and on the order two of them met, which a compiler may change. So none
/// reaches a sum, and whether a value is one is the same everywhere.
#[inline(always)]
fn finite(light: Vec3) -> Option<Vec3> {
    (light.x.is_finite() && light.y.is_finite() && light.z.is_finite()).then_some(light)
}

/// The unit's sums, pixel by pixel: every sample of the pass, added in
/// order. Each of the paths carried at once works for one pixel, a sample
/// after another, so a pixel's sum is added in the same order however many
/// are carried.
///
/// # Safety
/// The processor runs `L`'s instructions.
#[inline(always)]
unsafe fn render<L: Lanes>(job: &Job, scratch: &mut Scratch, sums: &mut [f32]) -> Counters {
    let mut counters = Counters::default();
    let Some((left, top, width, height)) = job.layout.rect(job.unit.tile) else {
        return counters;
    };
    let (first, count) = pass_samples(job.unit.pass);
    let pixels = width as usize * height as usize;
    let (across, down) = (
        1.0 / job.layout.width as f32,
        1.0 / job.layout.height as f32,
    );
    // The slot's next path: its pixel's next sample, from the camera.
    let begin = |slot: &mut Slot, counters: &mut Counters| {
        let x = left + (slot.pixel % width as usize) as u32;
        let y = top + (slot.pixel / width as usize) as u32;
        let pixel = u64::from(y) * u64::from(job.layout.width) + u64::from(x);
        let mut rng = Rng::new(mix((pixel << 32 | u64::from(slot.sample)) ^ SEED));
        let (dx, dy) = (unit_f32(rng.next_u64()), unit_f32(rng.next_u64()));
        let (origin, direction) = job.scene.camera.ray_through_lens(
            (x as f32 + dx) * across,
            (y as f32 + dy) * down,
            &mut rng,
        );
        slot.begin(job.scene, origin, direction, rng, counters);
    };
    let slots = scratch.slots();
    let mut next = 0;
    let mut live = 0;
    for slot in slots.iter_mut() {
        if next == pixels {
            break;
        }
        (slot.pixel, slot.sample, slot.sum, slot.busy) = (next, first, Vec3::ZERO, true);
        next += 1;
        live += 1;
        begin(slot, &mut counters);
    }
    let mut round = Round::default();
    while live > 0 {
        // SAFETY: the caller's guarantee.
        unsafe { round.run::<L>(&job.scene.bvh, slots, &mut counters) };
        for position in round.ended() {
            let Some(slot) = slots.get_mut(position) else {
                continue;
            };
            let Some(light) = slot.settle(job.scene, &mut counters) else {
                continue;
            };
            match finite(light) {
                Some(light) => slot.sum = slot.sum + light,
                None => counters.strays += 1,
            }
            counters.paths += 1;
            slot.sample += 1;
            if slot.sample == first + count {
                let place = sums
                    .get_mut(slot.pixel * 3..)
                    .and_then(|rest| rest.first_chunk_mut::<3>());
                if let Some([red, green, blue]) = place {
                    (*red, *green, *blue) = (slot.sum.x, slot.sum.y, slot.sum.z);
                }
                if next == pixels {
                    slot.busy = false;
                    live -= 1;
                    continue;
                }
                (slot.pixel, slot.sample, slot.sum) = (next, first, Vec3::ZERO);
                next += 1;
            }
            begin(slot, &mut counters);
        }
    }
    counters
}

fn render_unit_portable(job: &Job, scratch: &mut Scratch, sums: &mut [f32]) -> Counters {
    // SAFETY: the portable lanes are plain floats.
    unsafe { render::<Portable>(job, scratch, sums) }
}

#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "sse2")]
fn render_unit_sse2(job: &Job, scratch: &mut Scratch, sums: &mut [f32]) -> Counters {
    // SAFETY: SSE2 is part of x86-64.
    unsafe { render::<Sse2>(job, scratch, sums) }
}

#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx2")]
fn render_unit_avx2(job: &Job, scratch: &mut Scratch, sums: &mut [f32]) -> Counters {
    // SAFETY: this function is compiled for AVX2 and only called where the
    // processor has it.
    unsafe { render::<Avx2>(job, scratch, sums) }
}

#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx512f,avx512vl")]
fn render_unit_avx512(job: &Job, scratch: &mut Scratch, sums: &mut [f32]) -> Counters {
    // SAFETY: this function is compiled for AVX-512F and VL and only called
    // where the processor has both.
    unsafe { render::<Avx512>(job, scratch, sums) }
}

#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx2,fma")]
fn render_unit_avx2_fused(job: &Job, scratch: &mut Scratch, sums: &mut [f32]) -> Counters {
    // SAFETY: this function is compiled for AVX2 and FMA and only called
    // where the processor has both.
    unsafe { render::<Avx2Fused>(job, scratch, sums) }
}

#[cfg(target_arch = "aarch64")]
#[target_feature(enable = "neon")]
fn render_unit_neon(job: &Job, scratch: &mut Scratch, sums: &mut [f32]) -> Counters {
    // SAFETY: this function is compiled for NEON and only called where the
    // processor has it.
    unsafe { render::<Neon>(job, scratch, sums) }
}

/// Render one unit into `sums`, which has to be exactly its size
/// (`Layout::floats`). What comes back is the work it took.
pub fn render_unit(
    kernel: Kernel,
    scene: &Scene,
    layout: Layout,
    unit: Unit,
    scratch: &mut Scratch,
    sums: &mut [f32],
) -> Result<Counters> {
    if unit.pass >= MAX_PASSES {
        return Err(Error::BadSetting("pass"));
    }
    if layout.floats(unit.tile) != Some(sums.len()) {
        return Err(Error::BadSetting("tile"));
    }
    if !kernel.is_available() {
        return Err(Error::BadSetting("kernel"));
    }
    let job = Job {
        scene,
        layout,
        unit,
    };
    let counters = match kernel {
        Kernel::Portable => render_unit_portable(&job, scratch, sums),
        #[cfg(target_arch = "x86_64")]
        // SAFETY: SSE2 is part of x86-64.
        Kernel::Sse2 => unsafe { render_unit_sse2(&job, scratch, sums) },
        #[cfg(target_arch = "x86_64")]
        // SAFETY: `is_available` just said the processor has AVX2.
        Kernel::Avx2 => unsafe { render_unit_avx2(&job, scratch, sums) },
        #[cfg(target_arch = "x86_64")]
        // SAFETY: `is_available` just said the processor has AVX-512F and VL.
        Kernel::Avx512 => unsafe { render_unit_avx512(&job, scratch, sums) },
        #[cfg(target_arch = "x86_64")]
        // SAFETY: `is_available` just said the processor has AVX2 and FMA.
        Kernel::Avx2Fused => unsafe { render_unit_avx2_fused(&job, scratch, sums) },
        #[cfg(target_arch = "aarch64")]
        // SAFETY: `is_available` just said the processor has NEON.
        Kernel::Neon => unsafe { render_unit_neon(&job, scratch, sums) },
        #[cfg(not(target_arch = "x86_64"))]
        _ => return Err(Error::BadSetting("kernel")),
    };
    if scratch.overflowed() {
        return Err(Error::Internal(
            "render: the walk's stack overflowed".to_owned(),
        ));
    }
    Ok(counters)
}

/// What a unit has to give, as one number: its sums and the work they took.
/// A wrong turn in the tree seldom changes the picture, and nearly always
/// the steps counted.
pub fn fingerprint(sums: &[f32], work: &Counters) -> u64 {
    let mut print = Fingerprint::default();
    print.floats(sums);
    for count in [work.nodes, work.leaves, work.rays, work.paths, work.strays] {
        print.word(count);
    }
    print.finish()
}

/// A pixel's colour for the screen, from one channel's sum over `samples`.
/// Only for looking at: it is no part of any fingerprint.
pub fn to_screen(sum: f32, samples: u32) -> u8 {
    let light = sum / samples.max(1) as f32;
    let light = if light > 0.0 { light } else { 0.0 };
    // Bright light is squeezed below one, and the square root stands in for
    // the screen's curve.
    let shown = (light / (1.0 + light)).sqrt();
    (shown * 255.0 + 0.5) as u8
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;
    use crate::common::hash::of_floats;
    use crate::cpu::render::scene::spheres;

    /// A unit's sums alone, as one number: the picture, whatever tree and
    /// whatever order the rays walked it in, and without the work.
    fn picture(sums: &[f32]) -> u64 {
        of_floats(sums)
    }

    pub(crate) const SMALL: Layout = Layout {
        width: 96,
        height: 54,
        tile: 16,
    };
    /// The first tiles of a pass of the full picture.
    const ORDER_STARTS: [u32; 6] = [228, 404, 490, 539, 145, 553];

    #[test]
    fn a_pass_takes_every_tile_once_in_an_order_that_is_always_the_same() {
        for layout in [SMALL, Layout::FULL] {
            let order = layout.order();
            let mut seen = order.clone();
            seen.sort_unstable();
            assert_eq!(seen, (0..layout.tiles()).collect::<Vec<_>>());
            assert_eq!(order, layout.order());
        }
        assert_eq!(Layout::FULL.order()[..6], ORDER_STARTS);
    }

    /// Any sixth of a pass has tiles from the four quarters of the picture,
    /// none with more than twice its share: stopping there, the work done
    /// is a sample of the whole picture. Taken row by row, a sixth of a pass
    /// is three rows.
    #[test]
    fn any_stretch_of_a_pass_is_spread_over_the_picture() {
        let layout = Layout::FULL;
        let order = layout.order();
        let stretch = order.len() / 6;
        let (columns, rows) = (layout.columns(), layout.rows());
        for from in 0..order.len() - stretch {
            let mut quarters = [0usize; 4];
            for tile in &order[from..from + stretch] {
                let right = usize::from(tile % columns >= columns / 2);
                let low = usize::from(tile / columns >= rows / 2);
                quarters[2 * low + right] += 1;
            }
            let (least, most) = (stretch / 8, stretch / 2);
            assert!(
                quarters
                    .iter()
                    .all(|&count| (least..=most).contains(&count)),
                "from {from}: {quarters:?}"
            );
        }
    }

    /// The light of a whole small picture after eight passes, colour by
    /// colour, and the work it took.
    fn whole_picture(scene: &Scene) -> ([f64; 3], Counters) {
        let mut scratch = Scratch::default();
        let mut total = [0.0f64; 3];
        let mut work = Counters::default();
        for pass in 0..8 {
            for tile in 0..SMALL.tiles() {
                let mut sums = vec![0.0; SMALL.floats(tile).unwrap()];
                let unit = Unit { pass, tile };
                let kernel = Kernel::widest();
                work.add(render_unit(kernel, scene, SMALL, unit, &mut scratch, &mut sums).unwrap());
                for pixel in sums.as_chunks::<3>().0 {
                    for (total, sum) in total.iter_mut().zip(pixel) {
                        *total += f64::from(*sum);
                    }
                }
            }
        }
        (total, work)
    }

    /// The scene of spheres with every surface rough metal or coated, but
    /// its glass.
    fn rough_spheres() -> Scene {
        use crate::cpu::render::scene::Material;
        let mut scene = spheres(0).unwrap();
        for (index, material) in scene.materials.iter_mut().enumerate() {
            // From nearly a mirror, where running into a light finds all
            // of it, to rough, where asking does: the floor is the first.
            let roughness = 0.03 + 0.12 * (index % 4) as f32;
            *material = match *material {
                Material::Checker { pale, .. } => Material::Coated {
                    colour: pale,
                    roughness,
                },
                Material::Diffuse { albedo } => Material::Coated {
                    colour: albedo,
                    roughness,
                },
                Material::Metal { albedo, .. } => Material::Metallic {
                    colour: albedo,
                    roughness,
                },
                other => other,
            };
        }
        for sphere in &mut scene.spheres {
            if let Material::Metal { albedo, .. } = sphere.material {
                sphere.material = Material::Metallic {
                    colour: albedo,
                    roughness: 0.2,
                };
            }
        }
        scene
    }

    /// A rough surface does both: it asks a light and it may run into one,
    /// and shares the light between the two ways. Only running into them
    /// gives the same picture: a share that doesn't add up to one, or a
    /// likelihood that isn't the direction's, shows here.
    #[test]
    fn a_rough_surface_that_asks_and_runs_into_lights_counts_them_once() {
        let mut scene = rough_spheres();
        // With no sky, every bit of light is the lamp's, found one way or
        // the other.
        scene.sky = 0.0;
        let (shared, sharing) = whole_picture(&scene);
        scene.direct = false;
        let (met, meeting) = whole_picture(&scene);
        for (shared, met) in shared.iter().zip(met) {
            assert!(
                (shared / met - 1.0).abs() < 0.03,
                "{shared} shared, {met} met"
            );
        }
        assert_eq!(sharing.paths, meeting.paths);
        assert!(sharing.rays > meeting.rays * 5 / 4);
        // And it isn't the matte picture under another name.
        let mut matte = spheres(0).unwrap();
        matte.sky = 0.0;
        let (matte, _) = whole_picture(&matte);
        assert!(
            (shared[0] / matte[0] - 1.0).abs() > 0.05,
            "{shared:?} {matte:?}"
        );
    }

    /// Glass that takes nothing away along the way is plain clear glass,
    /// to the bit; the more it takes, and the thicker it is, the darker.
    #[test]
    fn crystal_darkens_with_what_it_absorbs_and_only_with_that() {
        use crate::cpu::render::scene::Material;
        let with = |glass: Material| {
            let mut scene = spheres(0).unwrap();
            for sphere in &mut scene.spheres {
                if matches!(sphere.material, Material::Glass { .. }) {
                    sphere.material = glass;
                }
            }
            for material in &mut scene.materials {
                if matches!(material, Material::Glass { .. }) {
                    *material = glass;
                }
            }
            scene
        };
        let crystal = |absorb: f32| Material::Crystal {
            index: 1.5,
            absorb: Vec3::splat(absorb),
        };
        let clear = with(Material::Glass {
            index: 1.5,
            tint: Vec3::splat(1.0),
        });
        assert_eq!(
            table(Kernel::widest(), &with(crystal(0.0)), 3),
            table(Kernel::widest(), &clear, 3)
        );
        let (bright, _) = whole_picture(&clear);
        let (dim, _) = whole_picture(&with(crystal(0.3)));
        let (dark, _) = whole_picture(&with(crystal(3.0)));
        assert!(dim[0] < 0.99 * bright[0], "{dim:?} {bright:?}");
        assert!(dark[0] < 0.99 * dim[0], "{dark:?} {dim:?}");
        // One colour taken away more than the others tints it.
        let red = with(Material::Crystal {
            index: 1.5,
            absorb: crate::cpu::render::math::vec3(0.0, 2.0, 2.0),
        });
        let (tinted, _) = whole_picture(&red);
        assert!(tinted[0] / tinted[2] > 1.02 * bright[0] / bright[2]);
    }

    /// Every unit of the first `passes` passes, as fingerprints and work.
    pub(crate) fn table(kernel: Kernel, scene: &Scene, passes: u32) -> Vec<(u64, Counters)> {
        let mut scratch = Scratch::default();
        let mut out = Vec::new();
        for pass in 0..passes {
            for tile in 0..SMALL.tiles() {
                let mut sums = vec![0.0; SMALL.floats(tile).unwrap()];
                let unit = Unit { pass, tile };
                let counters =
                    render_unit(kernel, scene, SMALL, unit, &mut scratch, &mut sums).unwrap();
                assert!(sums.iter().all(|sum| sum.is_finite() && *sum >= 0.0));
                out.push((fingerprint(&sums, &counters), counters));
            }
        }
        out
    }

    /// The picture of every unit of the first `passes` passes.
    fn pictures(kernel: Kernel, scene: &Scene, passes: u32) -> Vec<u64> {
        let mut scratch = Scratch::default();
        let mut out = Vec::new();
        for pass in 0..passes {
            for tile in 0..SMALL.tiles() {
                let mut sums = vec![0.0; SMALL.floats(tile).unwrap()];
                let unit = Unit { pass, tile };
                render_unit(kernel, scene, SMALL, unit, &mut scratch, &mut sums).unwrap();
                out.push(picture(&sums));
            }
        }
        out
    }

    #[test]
    fn tiles_cover_the_picture_once() {
        for layout in [Layout::FULL, SMALL] {
            let mut covered = vec![0u8; (layout.width * layout.height) as usize];
            for tile in 0..layout.tiles() {
                let (left, top, width, height) = layout.rect(tile).unwrap();
                assert_eq!(layout.floats(tile), Some((width * height * 3) as usize));
                for y in top..top + height {
                    for x in left..left + width {
                        covered[(y * layout.width + x) as usize] += 1;
                    }
                }
            }
            assert!(covered.iter().all(|times| *times == 1));
            assert_eq!(layout.rect(layout.tiles()), None);
        }
        assert_eq!(Layout::FULL.tiles(), 576);
        // 54 rows in tiles of 16: the last row of tiles is 6 pixels high.
        assert_eq!(SMALL.rect(SMALL.tiles() - 1), Some((80, 48, 16, 6)));
    }

    #[test]
    fn the_first_passes_double_and_the_rest_add_a_units_samples() {
        let mut so_far = 0;
        let mut sizes = Vec::new();
        for pass in 0..40 {
            let (first, count) = pass_samples(pass);
            // No sample twice, and none left out.
            assert_eq!(first, so_far);
            so_far += count;
            sizes.push(count);
        }
        assert_eq!(sizes[..7], [1, 1, 2, 4, 8, 16, 32]);
        assert!(sizes[6..].iter().all(|size| *size == UNIT_SAMPLES));
        assert_eq!(pass_samples(MAX_PASSES - 1).1, UNIT_SAMPLES);
    }

    #[test]
    fn the_fingerprint_covers_the_picture_and_the_work() {
        let sums = [0.5, 1.25, 3.0];
        let work = Counters {
            nodes: 9,
            leaves: 4,
            rays: 3,
            paths: 1,
            strays: 0,
        };
        let print = fingerprint(&sums, &work);
        assert_ne!(fingerprint(&[0.5, 1.25, 3.5], &work), print);
        for more in [
            Counters { nodes: 10, ..work },
            Counters { leaves: 5, ..work },
            Counters { rays: 4, ..work },
            Counters { paths: 2, ..work },
            Counters { strays: 1, ..work },
        ] {
            assert_ne!(fingerprint(&sums, &more), print, "{more:?}");
        }
    }

    /// The question the whole design rests on: every exact kernel this
    /// processor runs gives the same bits, and does the same work.
    #[test]
    fn every_exact_kernel_gives_the_same_bits() {
        let scene = spheres(0).unwrap();
        let reference = table(Kernel::Portable, &scene, 3);
        let mut compared = 0;
        for kernel in Kernel::EXACT {
            if kernel.is_available() {
                assert_eq!(table(kernel, &scene, 3), reference, "{kernel:?}");
                compared += 1;
            }
        }
        assert!(compared >= 1);
        // The picture isn't flat: units differ from one another.
        let mut distinct: Vec<u64> = reference.iter().map(|(print, _)| *print).collect();
        distinct.sort_unstable();
        distinct.dedup();
        assert_eq!(distinct.len(), reference.len());
    }

    /// The same bits on every machine, not only between kernels on one:
    /// these were taken on a Ryzen 7 5800X3D. A processor that rounds
    /// anything differently, or a compiler that reorders a sum, fails here.
    #[test]
    fn the_bits_are_the_ones_pinned() {
        let scene = spheres(0).unwrap();
        // The picture first: it doesn't depend on the tree or on the order
        // it is walked in, so a change to either leaves this number alone.
        let mut all = Fingerprint::default();
        for picture in pictures(Kernel::widest(), &scene, 3) {
            all.word(picture);
        }
        assert_eq!(all.finish(), 0x6842_0C6F_0BD6_2DC4);
        let mut all = Fingerprint::default();
        let mut work = Counters::default();
        for (print, counters) in table(Kernel::widest(), &scene, 3) {
            all.word(print);
            work.add(counters);
        }
        assert_eq!(all.finish(), 0xEE20_14A0_299A_BA05);
        // The work is the same too: it is what the units weigh.
        assert_eq!(
            (work.paths, work.rays, work.nodes, work.leaves, work.strays),
            (20_736, 68_663, 371_360, 124_528, 0)
        );
    }

    /// The comparison above can fail: one rounding less per product and sum
    /// in the walk is enough to change some units, and leaves others as
    /// they were.
    #[test]
    fn fusing_gives_other_bits() {
        if !Kernel::Avx2Fused.is_available() {
            return;
        }
        let scene = spheres(0).unwrap();
        let exact = table(Kernel::Avx2, &scene, 2);
        let fused = table(Kernel::Avx2Fused, &scene, 2);
        let differ = exact.iter().zip(&fused).filter(|(a, b)| a.0 != b.0).count();
        assert!(differ > 0);
        assert!(differ < exact.len());
    }

    /// Asking the lights directly gives the picture that waiting to run
    /// into them gives, only with less noise: over a whole picture the two
    /// agree to within that noise. A wrong factor in the light a point
    /// gets, a light counted twice or a lamp in its own way shows here.
    #[test]
    fn asking_the_lights_gives_what_running_into_them_gives() {
        let total = whole_picture;
        let mut scene = spheres(0).unwrap();
        assert_eq!(scene.emitters.len(), 2);
        let (asked, asking) = total(&scene);
        scene.direct = false;
        let (met, meeting) = total(&scene);
        for (asked, met) in asked.iter().zip(met) {
            assert!((asked / met - 1.0).abs() < 0.02, "{asked} asked, {met} met");
        }
        // The lamp is a good part of the light: without it, far less.
        scene.emitters.clear();
        scene.direct = true;
        let (dark, _) = total(&scene);
        assert!(dark[0] < 0.8 * asked[0], "{dark:?} {asked:?}");
        // Asking costs rays: one more at every matte surface a path meets.
        assert_eq!(asking.paths, meeting.paths);
        assert!(asking.rays > meeting.rays * 5 / 4);
    }

    #[test]
    fn light_that_isnt_a_finite_number_is_no_light() {
        let good = Vec3 {
            x: 0.5,
            y: 0.0,
            z: 3.0,
        };
        assert_eq!(finite(good), Some(good));
        for bad in [f32::NAN, -f32::NAN, f32::INFINITY, f32::NEG_INFINITY] {
            assert_eq!(finite(Vec3 { x: bad, ..good }), None);
            assert_eq!(finite(Vec3 { y: bad, ..good }), None);
            assert_eq!(finite(Vec3 { z: bad, ..good }), None);
        }
    }

    /// The rounds give each path what it gets alone: a unit rendered one
    /// path after another, each to its end, has the same sums and took the
    /// same work.
    #[test]
    fn the_rounds_give_what_one_path_at_a_time_gives() {
        use crate::cpu::render::trace::tests::path_alone;
        let scene = spheres(0).unwrap();
        for unit in [Unit { pass: 0, tile: 8 }, Unit { pass: 3, tile: 14 }] {
            let (left, top, width, height) = SMALL.rect(unit.tile).unwrap();
            let (first, count) = pass_samples(unit.pass);
            let (across, down) = (1.0 / SMALL.width as f32, 1.0 / SMALL.height as f32);
            let mut expected = Vec::new();
            let mut work = Counters::default();
            for y in top..top + height {
                for x in left..left + width {
                    let pixel = u64::from(y) * u64::from(SMALL.width) + u64::from(x);
                    let mut sum = Vec3::ZERO;
                    for sample in first..first + count {
                        let mut rng = Rng::new(mix((pixel << 32 | u64::from(sample)) ^ SEED));
                        let (dx, dy) = (unit_f32(rng.next_u64()), unit_f32(rng.next_u64()));
                        // Times the inverse, as the renderer does: dividing
                        // rounds another way and is another ray.
                        let (origin, direction) = scene
                            .camera
                            .ray((x as f32 + dx) * across, (y as f32 + dy) * down);
                        let (light, counters) = path_alone(&scene, origin, direction, rng);
                        sum = sum + light;
                        work.add(counters);
                        work.paths += 1;
                    }
                    expected.extend([sum.x, sum.y, sum.z]);
                }
            }
            let mut scratch = Scratch::default();
            let mut sums = vec![0.0; expected.len()];
            let got = render_unit(
                Kernel::Portable,
                &scene,
                SMALL,
                unit,
                &mut scratch,
                &mut sums,
            );
            assert_eq!(got, Ok(work));
            assert_eq!(picture(&sums), picture(&expected));
            assert!(work.rays > work.paths && work.nodes > work.rays);
        }
    }

    /// How many paths a thread carries at once is a matter of speed: one, a
    /// few or the most give the same sums and the same work.
    #[test]
    fn carrying_more_paths_at_once_changes_no_result() {
        let scene = spheres(0).unwrap();
        let unit = Unit { pass: 2, tile: 9 };
        let mut expected = None;
        for wave in [1, 2, 3, 8, crate::cpu::render::trace::MAX_WAVE] {
            let mut scratch = Scratch::carrying(wave);
            let mut sums = vec![0.0; SMALL.floats(unit.tile).unwrap()];
            let work = render_unit(
                Kernel::widest(),
                &scene,
                SMALL,
                unit,
                &mut scratch,
                &mut sums,
            );
            let got = (picture(&sums), work.unwrap());
            assert_eq!(*expected.get_or_insert(got), got, "{wave} at once");
        }
    }

    #[test]
    fn a_unit_doesnt_depend_on_what_was_rendered_before() {
        let scene = spheres(0).unwrap();
        let unit = Unit { pass: 2, tile: 7 };
        let mut sums = vec![0.0; SMALL.floats(7).unwrap()];
        let mut fresh = Scratch::default();
        let kernel = Kernel::widest();
        let alone = render_unit(kernel, &scene, SMALL, unit, &mut fresh, &mut sums).unwrap();
        let alone = (picture(&sums), alone);
        // After other units, with a used scratch and stale sums.
        let mut used = Scratch::default();
        for tile in [3, 11, 0] {
            let mut other = vec![0.0; SMALL.floats(tile).unwrap()];
            let unit = Unit { pass: 1, tile };
            render_unit(kernel, &scene, SMALL, unit, &mut used, &mut other).unwrap();
        }
        sums.fill(123.0);
        let after = render_unit(kernel, &scene, SMALL, unit, &mut used, &mut sums).unwrap();
        assert_eq!((picture(&sums), after), alone);
    }

    #[test]
    fn what_cant_be_rendered_is_refused() {
        let scene = spheres(0).unwrap();
        let mut scratch = Scratch::default();
        let mut sums = vec![0.0; SMALL.floats(0).unwrap()];
        let mut refused = |unit: Unit, sums: &mut [f32]| {
            render_unit(Kernel::Portable, &scene, SMALL, unit, &mut scratch, sums)
        };
        let past = Unit {
            pass: 0,
            tile: SMALL.tiles(),
        };
        assert_eq!(refused(past, &mut sums), Err(Error::BadSetting("tile")));
        let deep = Unit {
            pass: MAX_PASSES,
            tile: 0,
        };
        assert_eq!(refused(deep, &mut sums), Err(Error::BadSetting("pass")));
        let unit = Unit { pass: 0, tile: 0 };
        assert_eq!(
            refused(unit, &mut sums[1..]),
            Err(Error::BadSetting("tile"))
        );
    }

    #[test]
    fn the_screen_colour_is_dark_for_nothing_and_never_wraps() {
        assert_eq!(to_screen(0.0, 4), 0);
        assert_eq!(to_screen(-1.0, 4), 0);
        assert_eq!(to_screen(f32::NAN, 4), 0);
        assert_eq!(to_screen(1e30, 1), 255);
        assert!(to_screen(4.0, 4) > to_screen(2.0, 4));
        assert_eq!(to_screen(8.0, 8), to_screen(1.0, 1));
    }
}
