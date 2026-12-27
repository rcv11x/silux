//! Eight single-precision lanes at a time, once per instruction tier.
//!
//! Every operation works lane by lane and is one IEEE 754 rounds exactly, or
//! a comparison, so each lane ends with the bits it would have computed
//! alone: the width of the registers doesn't show in the result. `min` and
//! `max` follow the x86 rule in every tier, the second operand when either
//! isn't a number.
//!
//! The one exception is `Avx2Fused`, which rounds a product and a sum once
//! instead of twice. Its results are another class, there to measure what
//! fusing would buy.
//!
//! # Safety
//! Every method is unsafe for one reason: the processor has to run that
//! tier's instructions. `Kernel::is_available` is what says so.

#[cfg(target_arch = "aarch64")]
use std::arch::aarch64::*;
#[cfg(target_arch = "x86_64")]
use std::arch::x86_64::*;

use super::math::{larger, smaller};

pub(super) trait Lanes {
    type F: Copy;
    /// A lane-wide yes or no, as a comparison leaves it.
    type M: Copy;

    unsafe fn splat(value: f32) -> Self::F;
    unsafe fn load(from: &[f32; 8]) -> Self::F;
    unsafe fn store(value: Self::F, to: &mut [f32; 8]);
    unsafe fn add(a: Self::F, b: Self::F) -> Self::F;
    unsafe fn sub(a: Self::F, b: Self::F) -> Self::F;
    unsafe fn mul(a: Self::F, b: Self::F) -> Self::F;
    unsafe fn div(a: Self::F, b: Self::F) -> Self::F;
    unsafe fn min(a: Self::F, b: Self::F) -> Self::F;
    unsafe fn max(a: Self::F, b: Self::F) -> Self::F;
    unsafe fn le(a: Self::F, b: Self::F) -> Self::M;
    unsafe fn lt(a: Self::F, b: Self::F) -> Self::M;
    unsafe fn both(a: Self::M, b: Self::M) -> Self::M;
    /// One bit per lane, lane 0 lowest.
    unsafe fn bits(mask: Self::M) -> u32;

    /// Put on a ray's stack the children of a node whose box it hit, in the
    /// order the node asks for: `order` lists the eight slots three bits
    /// each, the first in the low bits. `near` and `child` are the next
    /// eight places of the stack, filled from the first; what is left after
    /// the ones written holds anything. Returns how many were hit.
    #[inline(always)]
    unsafe fn push(
        starts: Self::F,
        hit: Self::M,
        children: &[u32; 8],
        order: u32,
        near: &mut [f32; 8],
        child: &mut [u32; 8],
    ) -> usize {
        let mut lanes = [0.0; 8];
        // SAFETY: the caller's guarantee is this trait's.
        let hits = unsafe {
            Self::store(starts, &mut lanes);
            Self::bits(hit)
        };
        // Every slot is written and only a hit moves on: no branch here
        // depends on which were.
        let mut count = 0;
        for position in 0..8 {
            let lane = (order >> (3 * position)) as usize & 7;
            let place = (near.get_mut(count & 7), child.get_mut(count & 7));
            let from = (lanes.get(lane), children.get(lane));
            if let ((Some(near), Some(child)), (Some(start), Some(reference))) = (place, from) {
                *near = *start;
                *child = *reference;
            }
            count += (hits >> lane) as usize & 1;
        }
        count
    }

    /// `a * b + c`.
    #[inline(always)]
    unsafe fn mul_add(a: Self::F, b: Self::F, c: Self::F) -> Self::F {
        // SAFETY: the caller's guarantee is this trait's.
        unsafe { Self::add(Self::mul(a, b), c) }
    }

    /// `a * b - c`.
    #[inline(always)]
    unsafe fn mul_sub(a: Self::F, b: Self::F, c: Self::F) -> Self::F {
        // SAFETY: the caller's guarantee is this trait's.
        unsafe { Self::sub(Self::mul(a, b), c) }
    }

    /// Where a ray crosses a plane: `(plane - origin) * inverse`.
    /// `origin_inverse` is their product, for the tier that fuses.
    #[inline(always)]
    unsafe fn slab(
        plane: Self::F,
        origin: Self::F,
        inverse: Self::F,
        _origin_inverse: Self::F,
    ) -> Self::F {
        // SAFETY: the caller's guarantee is this trait's.
        unsafe { Self::mul(Self::sub(plane, origin), inverse) }
    }
}

/// Plain floats, one lane after another: any processor, and the reference
/// the vector tiers are compared with.
pub(super) struct Portable;

#[inline(always)]
fn each(a: [f32; 8], b: [f32; 8], op: impl Fn(f32, f32) -> f32) -> [f32; 8] {
    let mut out = [0.0; 8];
    for ((out, a), b) in out.iter_mut().zip(a).zip(b) {
        *out = op(a, b);
    }
    out
}

#[inline(always)]
fn which(a: [f32; 8], b: [f32; 8], test: impl Fn(f32, f32) -> bool) -> u32 {
    let mut bits = 0;
    for (lane, (a, b)) in a.into_iter().zip(b).enumerate() {
        if test(a, b) {
            bits |= 1 << lane;
        }
    }
    bits
}

impl Lanes for Portable {
    type F = [f32; 8];
    type M = u32;

    #[inline(always)]
    unsafe fn splat(value: f32) -> Self::F {
        [value; 8]
    }
    #[inline(always)]
    unsafe fn load(from: &[f32; 8]) -> Self::F {
        *from
    }
    #[inline(always)]
    unsafe fn store(value: Self::F, to: &mut [f32; 8]) {
        *to = value;
    }
    #[inline(always)]
    unsafe fn add(a: Self::F, b: Self::F) -> Self::F {
        each(a, b, |a, b| a + b)
    }
    #[inline(always)]
    unsafe fn sub(a: Self::F, b: Self::F) -> Self::F {
        each(a, b, |a, b| a - b)
    }
    #[inline(always)]
    unsafe fn mul(a: Self::F, b: Self::F) -> Self::F {
        each(a, b, |a, b| a * b)
    }
    #[inline(always)]
    unsafe fn div(a: Self::F, b: Self::F) -> Self::F {
        each(a, b, |a, b| a / b)
    }
    #[inline(always)]
    unsafe fn min(a: Self::F, b: Self::F) -> Self::F {
        each(a, b, smaller)
    }
    #[inline(always)]
    unsafe fn max(a: Self::F, b: Self::F) -> Self::F {
        each(a, b, larger)
    }
    #[inline(always)]
    unsafe fn le(a: Self::F, b: Self::F) -> Self::M {
        which(a, b, |a, b| a <= b)
    }
    #[inline(always)]
    unsafe fn lt(a: Self::F, b: Self::F) -> Self::M {
        which(a, b, |a, b| a < b)
    }
    #[inline(always)]
    unsafe fn both(a: Self::M, b: Self::M) -> Self::M {
        a & b
    }
    #[inline(always)]
    unsafe fn bits(mask: Self::M) -> u32 {
        mask
    }
}

/// Two registers of four lanes: every x86-64 processor.
#[cfg(target_arch = "x86_64")]
pub(super) struct Sse2;

#[cfg(target_arch = "x86_64")]
macro_rules! sse2_pairs {
    ($($name:ident -> $out:ident = $op:ident;)*) => {$(
        #[inline]
        #[target_feature(enable = "sse2")]
        unsafe fn $name(a: Self::F, b: Self::F) -> Self::$out {
            let ([a0, a1], [b0, b1]) = (a, b);
            [$op(a0, b0), $op(a1, b1)]
        }
    )*};
}

#[cfg(target_arch = "x86_64")]
impl Lanes for Sse2 {
    type F = [__m128; 2];
    type M = [__m128; 2];

    #[inline]
    #[target_feature(enable = "sse2")]
    unsafe fn splat(value: f32) -> Self::F {
        let lanes = _mm_set1_ps(value);
        [lanes, lanes]
    }
    #[inline]
    #[target_feature(enable = "sse2")]
    unsafe fn load(from: &[f32; 8]) -> Self::F {
        let first = from.as_ptr();
        // SAFETY: `from` is eight floats: four from its start and four from
        // its middle. Neither load asks for alignment.
        unsafe { [_mm_loadu_ps(first), _mm_loadu_ps(first.add(4))] }
    }
    #[inline]
    #[target_feature(enable = "sse2")]
    unsafe fn store(value: Self::F, to: &mut [f32; 8]) {
        let [low, high] = value;
        let first = to.as_mut_ptr();
        // SAFETY: `to` is eight writable floats, filled in two halves.
        unsafe {
            _mm_storeu_ps(first, low);
            _mm_storeu_ps(first.add(4), high);
        }
    }
    sse2_pairs! {
        add -> F = _mm_add_ps;
        sub -> F = _mm_sub_ps;
        mul -> F = _mm_mul_ps;
        div -> F = _mm_div_ps;
        min -> F = _mm_min_ps;
        max -> F = _mm_max_ps;
        le -> M = _mm_cmple_ps;
        lt -> M = _mm_cmplt_ps;
        both -> M = _mm_and_ps;
    }
    #[inline]
    #[target_feature(enable = "sse2")]
    unsafe fn bits(mask: Self::M) -> u32 {
        let [low, high] = mask;
        (_mm_movemask_ps(low) as u32) | ((_mm_movemask_ps(high) as u32) << 4)
    }
}

/// Two registers of four lanes: every 64-bit ARM processor. A product and a
/// sum are two instructions here, each rounded: its `fmla` would fuse them.
/// Its own `fmin` and `fmax` give NaN when either isn't a number, so the
/// second operand is chosen by a comparison, as in the other tiers.
#[cfg(target_arch = "aarch64")]
pub(super) struct Neon;

#[cfg(target_arch = "aarch64")]
macro_rules! neon_pairs {
    ($($name:ident -> $out:ident = $op:ident;)*) => {$(
        #[inline]
        #[target_feature(enable = "neon")]
        unsafe fn $name(a: Self::$out, b: Self::$out) -> Self::$out {
            let ([a0, a1], [b0, b1]) = (a, b);
            [$op(a0, b0), $op(a1, b1)]
        }
    )*};
    (@compare $($name:ident = $op:ident;)*) => {$(
        #[inline]
        #[target_feature(enable = "neon")]
        unsafe fn $name(a: Self::F, b: Self::F) -> Self::M {
            let ([a0, a1], [b0, b1]) = (a, b);
            [$op(a0, b0), $op(a1, b1)]
        }
    )*};
    (@choose $($name:ident = $op:ident;)*) => {$(
        #[inline]
        #[target_feature(enable = "neon")]
        unsafe fn $name(a: Self::F, b: Self::F) -> Self::F {
            let ([a0, a1], [b0, b1]) = (a, b);
            [
                vbslq_f32($op(a0, b0), a0, b0),
                vbslq_f32($op(a1, b1), a1, b1),
            ]
        }
    )*};
}

#[cfg(target_arch = "aarch64")]
impl Lanes for Neon {
    type F = [float32x4_t; 2];
    type M = [uint32x4_t; 2];

    #[inline]
    #[target_feature(enable = "neon")]
    unsafe fn splat(value: f32) -> Self::F {
        let lanes = vdupq_n_f32(value);
        [lanes, lanes]
    }
    #[inline]
    #[target_feature(enable = "neon")]
    unsafe fn load(from: &[f32; 8]) -> Self::F {
        let first = from.as_ptr();
        // SAFETY: `from` is eight floats: four from its start and four from
        // its middle.
        unsafe { [vld1q_f32(first), vld1q_f32(first.add(4))] }
    }
    #[inline]
    #[target_feature(enable = "neon")]
    unsafe fn store(value: Self::F, to: &mut [f32; 8]) {
        let [low, high] = value;
        let first = to.as_mut_ptr();
        // SAFETY: `to` is eight writable floats, filled in two halves.
        unsafe {
            vst1q_f32(first, low);
            vst1q_f32(first.add(4), high);
        }
    }
    neon_pairs! {
        add -> F = vaddq_f32;
        sub -> F = vsubq_f32;
        mul -> F = vmulq_f32;
        div -> F = vdivq_f32;
        both -> M = vandq_u32;
    }
    neon_pairs! {
        @compare
        le = vcleq_f32;
        lt = vcltq_f32;
    }
    neon_pairs! {
        @choose
        min = vcltq_f32;
        max = vcgtq_f32;
    }
    #[inline]
    #[target_feature(enable = "neon")]
    unsafe fn bits(mask: Self::M) -> u32 {
        const PLACES: [u32; 4] = [1, 2, 4, 8];
        let [low, high] = mask;
        // SAFETY: `PLACES` is four words.
        let places = unsafe { vld1q_u32(PLACES.as_ptr()) };
        vaddvq_u32(vandq_u32(low, places)) | (vaddvq_u32(vandq_u32(high, places)) << 4)
    }
}

/// For each set of hit lanes, the lanes themselves, packed at the front.
#[cfg(target_arch = "x86_64")]
static PACKED: [[u8; 8]; 256] = packed();

#[cfg(target_arch = "x86_64")]
// Evaluated when compiling: an index out of range here would stop the
// build, not a run.
#[allow(clippy::indexing_slicing)]
const fn packed() -> [[u8; 8]; 256] {
    let mut table = [[0; 8]; 256];
    let mut hits = 0;
    while hits < 256 {
        let (mut lane, mut count) = (0, 0);
        while lane < 8 {
            if hits >> lane & 1 == 1 {
                table[hits][count] = lane as u8;
                count += 1;
            }
            lane += 1;
        }
        hits += 1;
    }
    table
}

/// The methods the two 256-bit tiers share, each compiled for `$features`.
#[cfg(target_arch = "x86_64")]
macro_rules! avx_lanes {
    ($features:literal) => {
        type F = __m256;
        type M = __m256;

        #[inline]
        #[target_feature(enable = $features)]
        unsafe fn splat(value: f32) -> Self::F {
            _mm256_set1_ps(value)
        }
        #[inline]
        #[target_feature(enable = $features)]
        unsafe fn load(from: &[f32; 8]) -> Self::F {
            // SAFETY: `from` is eight floats, and the load asks for no
            // alignment.
            unsafe { _mm256_loadu_ps(from.as_ptr()) }
        }
        #[inline]
        #[target_feature(enable = $features)]
        unsafe fn store(value: Self::F, to: &mut [f32; 8]) {
            // SAFETY: `to` is eight writable floats.
            unsafe { _mm256_storeu_ps(to.as_mut_ptr(), value) }
        }
        avx_lanes!(@pairs $features;
            add -> F = _mm256_add_ps;
            sub -> F = _mm256_sub_ps;
            mul -> F = _mm256_mul_ps;
            div -> F = _mm256_div_ps;
            min -> F = _mm256_min_ps;
            max -> F = _mm256_max_ps;
            both -> M = _mm256_and_ps;
        );
        #[inline]
        #[target_feature(enable = $features)]
        unsafe fn le(a: Self::F, b: Self::F) -> Self::M {
            _mm256_cmp_ps::<_CMP_LE_OQ>(a, b)
        }
        #[inline]
        #[target_feature(enable = $features)]
        unsafe fn lt(a: Self::F, b: Self::F) -> Self::M {
            _mm256_cmp_ps::<_CMP_LT_OQ>(a, b)
        }
        #[inline]
        #[target_feature(enable = $features)]
        unsafe fn bits(mask: Self::M) -> u32 {
            _mm256_movemask_ps(mask) as u32
        }
        /// With these instructions a register can be reordered by another:
        /// first into the node's order, then with the hit ones in front.
        #[inline]
        #[target_feature(enable = $features)]
        unsafe fn push(
            starts: Self::F,
            hit: Self::M,
            children: &[u32; 8],
            order: u32,
            near: &mut [f32; 8],
            child: &mut [u32; 8],
        ) -> usize {
            let places = _mm256_setr_epi32(0, 3, 6, 9, 12, 15, 18, 21);
            let ordered = _mm256_and_si256(
                _mm256_srlv_epi32(_mm256_set1_epi32(order as i32), places),
                _mm256_set1_epi32(7),
            );
            // SAFETY: `children` is eight words, and the load asks for no
            // alignment.
            let children = unsafe { _mm256_loadu_si256(children.as_ptr().cast()) };
            let hits = _mm256_movemask_ps(_mm256_permutevar8x32_ps(hit, ordered)) as usize;
            let Some(front) = PACKED.get(hits & 0xFF) else {
                return 0;
            };
            // SAFETY: `front` is eight bytes, which is what this load reads.
            let front = unsafe { _mm256_cvtepu8_epi32(_mm_loadl_epi64(front.as_ptr().cast())) };
            let starts = _mm256_permutevar8x32_ps(_mm256_permutevar8x32_ps(starts, ordered), front);
            let children = _mm256_permutevar8x32_epi32(
                _mm256_permutevar8x32_epi32(children, ordered),
                front,
            );
            // SAFETY: each is eight writable words; no alignment is asked.
            unsafe {
                _mm256_storeu_ps(near.as_mut_ptr(), starts);
                _mm256_storeu_si256(child.as_mut_ptr().cast(), children);
            }
            hits.count_ones() as usize
        }
    };
    (@pairs $features:literal; $($name:ident -> $out:ident = $op:ident;)*) => {$(
        #[inline]
        #[target_feature(enable = $features)]
        unsafe fn $name(a: Self::F, b: Self::F) -> Self::$out {
            $op(a, b)
        }
    )*};
}

/// One register of eight lanes, and no fused operations: the same results
/// as `Sse2`.
#[cfg(target_arch = "x86_64")]
pub(super) struct Avx2;

#[cfg(target_arch = "x86_64")]
impl Lanes for Avx2 {
    avx_lanes!("avx2");
}

/// As `Avx2`, rounding a product and a sum once where the code asks for
/// both: other results.
#[cfg(target_arch = "x86_64")]
pub(super) struct Avx2Fused;

#[cfg(target_arch = "x86_64")]
impl Lanes for Avx2Fused {
    avx_lanes!("avx2,fma");

    #[inline]
    #[target_feature(enable = "avx2,fma")]
    unsafe fn mul_add(a: Self::F, b: Self::F, c: Self::F) -> Self::F {
        _mm256_fmadd_ps(a, b, c)
    }
    #[inline]
    #[target_feature(enable = "avx2,fma")]
    unsafe fn mul_sub(a: Self::F, b: Self::F, c: Self::F) -> Self::F {
        _mm256_fmsub_ps(a, b, c)
    }
    #[inline]
    #[target_feature(enable = "avx2,fma")]
    unsafe fn slab(
        plane: Self::F,
        _origin: Self::F,
        inverse: Self::F,
        origin_inverse: Self::F,
    ) -> Self::F {
        _mm256_fmsub_ps(plane, inverse, origin_inverse)
    }
}

/// One register of eight lanes with AVX-512's masks: a comparison leaves a
/// bit per lane, and a register packs the lanes it is told at its front.
/// The same results as `Sse2`.
#[cfg(target_arch = "x86_64")]
pub(super) struct Avx512;

#[cfg(target_arch = "x86_64")]
macro_rules! avx512_pairs {
    ($($name:ident = $op:ident;)*) => {$(
        #[inline]
        #[target_feature(enable = "avx512f,avx512vl")]
        unsafe fn $name(a: Self::F, b: Self::F) -> Self::F {
            $op(a, b)
        }
    )*};
}

#[cfg(target_arch = "x86_64")]
impl Lanes for Avx512 {
    type F = __m256;
    type M = __mmask8;

    #[inline]
    #[target_feature(enable = "avx512f,avx512vl")]
    unsafe fn splat(value: f32) -> Self::F {
        _mm256_set1_ps(value)
    }
    #[inline]
    #[target_feature(enable = "avx512f,avx512vl")]
    unsafe fn load(from: &[f32; 8]) -> Self::F {
        // SAFETY: `from` is eight floats, and the load asks for no
        // alignment.
        unsafe { _mm256_loadu_ps(from.as_ptr()) }
    }
    #[inline]
    #[target_feature(enable = "avx512f,avx512vl")]
    unsafe fn store(value: Self::F, to: &mut [f32; 8]) {
        // SAFETY: `to` is eight writable floats.
        unsafe { _mm256_storeu_ps(to.as_mut_ptr(), value) }
    }
    avx512_pairs! {
        add = _mm256_add_ps;
        sub = _mm256_sub_ps;
        mul = _mm256_mul_ps;
        div = _mm256_div_ps;
        min = _mm256_min_ps;
        max = _mm256_max_ps;
    }
    #[inline]
    #[target_feature(enable = "avx512f,avx512vl")]
    unsafe fn le(a: Self::F, b: Self::F) -> Self::M {
        _mm256_cmp_ps_mask::<_CMP_LE_OQ>(a, b)
    }
    #[inline]
    #[target_feature(enable = "avx512f,avx512vl")]
    unsafe fn lt(a: Self::F, b: Self::F) -> Self::M {
        _mm256_cmp_ps_mask::<_CMP_LT_OQ>(a, b)
    }
    #[inline]
    #[target_feature(enable = "avx512f,avx512vl")]
    unsafe fn both(a: Self::M, b: Self::M) -> Self::M {
        a & b
    }
    #[inline]
    #[target_feature(enable = "avx512f,avx512vl")]
    unsafe fn bits(mask: Self::M) -> u32 {
        u32::from(mask)
    }
    /// The node's order with one reordering, and the hit ones to the front
    /// with the instruction that does just that.
    #[inline]
    #[target_feature(enable = "avx512f,avx512vl")]
    unsafe fn push(
        starts: Self::F,
        hit: Self::M,
        children: &[u32; 8],
        order: u32,
        near: &mut [f32; 8],
        child: &mut [u32; 8],
    ) -> usize {
        let places = _mm256_setr_epi32(0, 3, 6, 9, 12, 15, 18, 21);
        let ordered = _mm256_and_si256(
            _mm256_srlv_epi32(_mm256_set1_epi32(order as i32), places),
            _mm256_set1_epi32(7),
        );
        // SAFETY: `children` is eight words, and the load asks for no
        // alignment.
        let children = unsafe { _mm256_loadu_si256(children.as_ptr().cast()) };
        // Each place's bit is the bit of the lane that goes there.
        let hits = _mm256_test_epi32_mask(
            _mm256_srlv_epi32(_mm256_set1_epi32(i32::from(hit)), ordered),
            _mm256_set1_epi32(1),
        );
        let starts = _mm256_maskz_compress_ps(hits, _mm256_permutevar8x32_ps(starts, ordered));
        let children =
            _mm256_maskz_compress_epi32(hits, _mm256_permutevar8x32_epi32(children, ordered));
        // SAFETY: each is eight writable words; no alignment is asked.
        unsafe {
            _mm256_storeu_ps(near.as_mut_ptr(), starts);
            _mm256_storeu_si256(child.as_mut_ptr().cast(), children);
        }
        hits.count_ones() as usize
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Whether the processor runs the masked 256-bit tier.
    #[cfg(target_arch = "x86_64")]
    fn has_avx512() -> bool {
        std::arch::is_x86_feature_detected!("avx512f")
            && std::arch::is_x86_feature_detected!("avx512vl")
    }

    /// One bit above one: its square needs more bits than a float has.
    const NEXT_AFTER_ONE: f32 = 1.0 + f32::EPSILON;
    const A: [f32; 8] = [
        NEXT_AFTER_ONE,
        -2.0,
        0.0,
        1e-30,
        3.25,
        f32::NAN,
        f32::INFINITY,
        -0.0,
    ];
    const B: [f32; 8] = [-1.0, 7.0, -0.0, 3e30, 3.25, 1.0, f32::NEG_INFINITY, 0.0];
    const C: [f32; 8] = [NEXT_AFTER_ONE, 0.3, 1.0, -1e-3, 2.5, 2.0, 1.0, 5.0];

    /// A float's bits, with one pattern for everything that isn't a number.
    /// Which of them an operation gives isn't fixed: the processor makes
    /// one, the compiler folding the same operation makes another, and of
    /// two that meet the first operand's comes out. That it isn't a number
    /// is what every tier has to agree on.
    fn bits(value: f32) -> u32 {
        if value.is_nan() {
            f32::NAN.to_bits()
        } else {
            value.to_bits()
        }
    }

    /// Every operation on two awkward vectors, as bits.
    ///
    /// # Safety
    /// The processor runs `L`'s instructions.
    unsafe fn everything<L: Lanes>() -> Vec<u32> {
        // SAFETY: the caller's guarantee.
        unsafe {
            let (a, b) = (L::load(&A), L::load(&B));
            let mut out = Vec::new();
            let mut keep = |value: L::F| {
                let mut lanes = [0.0; 8];
                L::store(value, &mut lanes);
                out.extend(lanes.map(bits));
            };
            keep(L::add(a, b));
            keep(L::sub(a, b));
            keep(L::mul(a, b));
            keep(L::div(a, b));
            keep(L::min(a, b));
            keep(L::max(a, b));
            keep(L::min(b, a));
            keep(L::max(b, a));
            keep(L::splat(0.7));
            let masks = [
                L::bits(L::le(a, b)),
                L::bits(L::lt(a, b)),
                L::bits(L::both(L::le(a, b), L::le(b, a))),
            ];
            out.extend(masks);
            out
        }
    }

    /// As `everything`, for the three that a fusing tier rounds once.
    ///
    /// # Safety
    /// The processor runs `L`'s instructions.
    unsafe fn products_and_sums<L: Lanes>() -> Vec<u32> {
        // SAFETY: the caller's guarantee.
        unsafe {
            let (a, b, c) = (L::load(&A), L::load(&B), L::load(&C));
            let mut out = Vec::new();
            for value in [
                L::mul_add(a, c, b),
                L::mul_sub(a, c, b),
                L::slab(a, b, c, L::mul(b, c)),
            ] {
                let mut lanes = [0.0; 8];
                L::store(value, &mut lanes);
                out.extend(lanes.map(bits));
            }
            out
        }
    }

    #[test]
    fn the_portable_lanes_do_what_scalar_code_does() {
        // SAFETY: plain floats run anywhere.
        let got = unsafe { everything::<Portable>() };
        let sum: Vec<u32> = A.iter().zip(B).map(|(a, b)| bits(a + b)).collect();
        assert_eq!(got.get(..8), Some(sum.as_slice()));
        // The first is above -1; -2 <= 7; 0 <= -0; 1e-30 <= 3e30; 3.25 <= 3.25;
        // a NaN compares false; inf <= -inf is false; -0 <= 0.
        assert_eq!(got.get(72), Some(&0b1001_1110));
        assert_eq!(got.get(73), Some(&0b0000_1010));
        assert_eq!(got.get(74), Some(&0b1001_0100));
    }

    #[cfg(target_arch = "x86_64")]
    #[test]
    fn every_tier_gives_the_bits_of_the_portable_one() {
        // SAFETY: plain floats, and SSE2 is part of x86-64.
        let (portable, sse2) = unsafe { (everything::<Portable>(), everything::<Sse2>()) };
        assert_eq!(sse2, portable);
        // SAFETY: as above.
        let (portable, sse2) =
            unsafe { (products_and_sums::<Portable>(), products_and_sums::<Sse2>()) };
        assert_eq!(sse2, portable);
        if std::arch::is_x86_feature_detected!("avx2") {
            // SAFETY: the processor just said it has AVX2.
            let avx2 = unsafe { (everything::<Avx2>(), products_and_sums::<Avx2>()) };
            // SAFETY: as above.
            let portable = unsafe { (everything::<Portable>(), products_and_sums::<Portable>()) };
            assert_eq!(avx2, portable);
        }
        if has_avx512() {
            // SAFETY: the processor just said it has AVX-512F and VL.
            let masked = unsafe { (everything::<Avx512>(), products_and_sums::<Avx512>()) };
            // SAFETY: plain floats run anywhere.
            let portable = unsafe { (everything::<Portable>(), products_and_sums::<Portable>()) };
            assert_eq!(masked, portable);
        }
    }

    #[cfg(target_arch = "aarch64")]
    #[test]
    fn neon_gives_the_bits_of_the_portable_one() {
        // SAFETY: plain floats, and NEON is part of 64-bit ARM.
        let (portable, neon) = unsafe { (everything::<Portable>(), everything::<Neon>()) };
        assert_eq!(neon, portable);
        // SAFETY: as above.
        let (portable, neon) =
            unsafe { (products_and_sums::<Portable>(), products_and_sums::<Neon>()) };
        assert_eq!(neon, portable);
        let mut order = 0o76543210u32;
        for hits in 0..256u32 {
            order = order.rotate_left(3) & 0x00FF_FFFF | (order >> 21 & 7);
            // SAFETY: as above.
            let (portable, neon) =
                unsafe { (pushed::<Portable>(hits, order), pushed::<Neon>(hits, order)) };
            assert_eq!(neon, portable, "{hits:08b}");
        }
    }

    /// The comparison above can fail: with ARM's own instruction for the
    /// smaller of two, or its fused product and sum, the bits are others.
    #[cfg(target_arch = "aarch64")]
    #[test]
    fn arms_own_minimum_and_fused_sum_would_give_other_bits() {
        // SAFETY: NEON is part of 64-bit ARM.
        unsafe {
            let mut lanes = [0.0; 8];
            let (a, b) = (Neon::load(&A), Neon::load(&B));
            let ([a0, a1], [b0, b1]) = (a, b);
            Neon::store([vminq_f32(a0, b0), vminq_f32(a1, b1)], &mut lanes);
            let own = lanes.map(bits);
            Neon::store(Neon::min(a, b), &mut lanes);
            assert_ne!(own, lanes.map(bits));
            // (1 + 2^-12)^2 is 1 + 2^-11 + 2^-24, and its last bit doesn't
            // fit: rounded first, what is left of the sum is nothing.
            let factor = Neon::splat(1.0 + 1.0 / 4096.0);
            let rest = Neon::splat(-(1.0 + 1.0 / 2048.0));
            Neon::store(Neon::mul_add(factor, factor, rest), &mut lanes);
            assert_eq!(lanes, [0.0; 8]);
            let ([f0, f1], [r0, r1]) = (factor, rest);
            Neon::store([vfmaq_f32(r0, f0, f0), vfmaq_f32(r1, f1, f1)], &mut lanes);
            assert_eq!(lanes, [1.0 / 16_777_216.0; 8]);
        }
    }

    /// What `push` leaves at the front of the stack, and how many.
    ///
    /// # Safety
    /// The processor runs `L`'s instructions.
    unsafe fn pushed<L: Lanes>(hits: u32, order: u32) -> (Vec<f32>, Vec<u32>) {
        let starts: [f32; 8] = [10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0];
        let children: [u32; 8] = [100, 101, 102, 103, 104, 105, 106, 107];
        // A mask with exactly those lanes: a number is below 20 where the
        // bit is set.
        let mut limits = [0.0f32; 8];
        for (lane, limit) in limits.iter_mut().enumerate() {
            *limit = if hits >> lane & 1 == 1 { 0.0 } else { 99.0 };
        }
        let (mut near, mut child) = ([-1.0; 8], [0; 8]);
        // SAFETY: the caller's guarantee.
        let count = unsafe {
            let hit = L::lt(L::load(&limits), L::splat(20.0));
            L::push(
                L::load(&starts),
                hit,
                &children,
                order,
                &mut near,
                &mut child,
            )
        };
        (near[..count].to_vec(), child[..count].to_vec())
    }

    #[test]
    fn the_hit_children_go_on_the_stack_in_the_nodes_order() {
        // The slots 5, 0, 7, 2, 1, 3, 6, 4, three bits each.
        let order = [5, 0, 7, 2, 1, 3, 6, 4]
            .iter()
            .rev()
            .fold(0u32, |order, slot| order << 3 | slot);
        // SAFETY: plain floats run anywhere.
        let (near, child) = unsafe { pushed::<Portable>(0b1010_0101, order) };
        // Hit: 0, 2, 5 and 7, taken in the order above.
        assert_eq!(child, vec![105, 100, 107, 102]);
        assert_eq!(near, vec![15.0, 10.0, 17.0, 12.0]);
        // SAFETY: as above.
        assert_eq!(unsafe { pushed::<Portable>(0, order) }, (vec![], vec![]));
        // SAFETY: as above.
        let (_, all) = unsafe { pushed::<Portable>(0xFF, order) };
        assert_eq!(all, vec![105, 100, 107, 102, 101, 103, 106, 104]);
    }

    #[cfg(target_arch = "x86_64")]
    #[test]
    fn every_tier_pushes_the_same_children_in_the_same_order() {
        let avx2 = std::arch::is_x86_feature_detected!("avx2");
        let mut order = 0o76543210u32;
        for hits in 0..256u32 {
            // Another permutation each time: rotate the slots and swap two.
            order = order.rotate_left(3) & 0x00FF_FFFF | (order >> 21 & 7);
            let slots: Vec<u32> = (0..8).map(|at| order >> (3 * at) & 7).collect();
            let mut seen = slots.clone();
            seen.sort_unstable();
            assert_eq!(seen, (0..8).collect::<Vec<_>>(), "{order:o}");
            // SAFETY: plain floats, and SSE2 is part of x86-64.
            let (portable, sse2) =
                unsafe { (pushed::<Portable>(hits, order), pushed::<Sse2>(hits, order)) };
            assert_eq!(sse2, portable, "{hits:08b}");
            assert_eq!(portable.1.len(), hits.count_ones() as usize);
            if avx2 {
                // SAFETY: the processor just said it has AVX2.
                let wide = unsafe { pushed::<Avx2>(hits, order) };
                assert_eq!(wide, portable, "{hits:08b}");
            }
            if has_avx512() {
                // SAFETY: the processor just said it has AVX-512F and VL.
                let masked = unsafe { pushed::<Avx512>(hits, order) };
                assert_eq!(masked, portable, "{hits:08b}");
            }
        }
    }

    /// The comparison above can fail: fusing changes the last bit of at
    /// least one of these lanes, and nothing else does.
    #[cfg(target_arch = "x86_64")]
    #[test]
    fn fusing_gives_other_bits_only_where_it_fuses() {
        if !(std::arch::is_x86_feature_detected!("avx2")
            && std::arch::is_x86_feature_detected!("fma"))
        {
            return;
        }
        // SAFETY: the processor just said it has AVX2 and FMA.
        let (plain, fused) = unsafe { (everything::<Avx2>(), everything::<Avx2Fused>()) };
        assert_eq!(fused, plain);
        // SAFETY: as above.
        let (plain, fused) = unsafe {
            (
                products_and_sums::<Avx2>(),
                products_and_sums::<Avx2Fused>(),
            )
        };
        assert_ne!(fused, plain);
    }
}
