//! A path tracer whose result is checked bit by bit.
//!
//! The picture is cut into tiles, and a tile at one pass is a unit of work
//! with a fingerprint that has to come out the same on every processor. For
//! that, the code that computes it only uses operations IEEE 754 rounds
//! exactly, in one fixed order, whatever instructions carry them out.

pub mod bvh;
pub mod film;
pub mod math;
pub mod scene;
mod shade;
mod simd;
pub mod table;
pub mod trace;

use crate::memory::kernels::Isa;

/// The instructions a unit is rendered with. All but the last give the same
/// bits; fusing gives others, and is here only to be measured.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Kernel {
    /// Plain floats, one lane after another: the reference.
    Portable,
    Sse2,
    Avx2,
    /// AVX-512's masks on registers of eight lanes (AVX-512F and VL).
    Avx512,
    /// AVX2 rounding a product and a sum once. Other results.
    Avx2Fused,
    #[cfg(target_arch = "aarch64")]
    Neon,
}

impl Kernel {
    #[cfg(not(target_arch = "aarch64"))]
    pub const ALL: [Kernel; 5] = [
        Kernel::Portable,
        Kernel::Sse2,
        Kernel::Avx2,
        Kernel::Avx512,
        Kernel::Avx2Fused,
    ];
    #[cfg(target_arch = "aarch64")]
    pub const ALL: [Kernel; 2] = [Kernel::Portable, Kernel::Neon];
    /// The ones that have to agree.
    #[cfg(not(target_arch = "aarch64"))]
    pub const EXACT: [Kernel; 4] = [Kernel::Portable, Kernel::Sse2, Kernel::Avx2, Kernel::Avx512];
    #[cfg(target_arch = "aarch64")]
    pub const EXACT: [Kernel; 2] = Kernel::ALL;

    pub fn key(self) -> &'static str {
        match self {
            #[cfg(target_arch = "aarch64")]
            Kernel::Neon => "neon",
            Kernel::Portable => "portable",
            Kernel::Sse2 => "sse2",
            Kernel::Avx2 => "avx2",
            Kernel::Avx512 => "avx512",
            Kernel::Avx2Fused => "avx2-fused",
        }
    }

    pub fn from_key(key: &str) -> Option<Kernel> {
        Kernel::ALL.into_iter().find(|kernel| kernel.key() == key)
    }

    /// Whether this processor runs it, asked at run time.
    pub fn is_available(self) -> bool {
        match self {
            Kernel::Portable => true,
            #[cfg(target_arch = "aarch64")]
            Kernel::Neon => Isa::Neon.is_available(),
            Kernel::Sse2 => Isa::Sse2.is_available(),
            Kernel::Avx2 => Isa::Avx2.is_available(),
            // The first AVX-512 processors had no VL: registers of 512 bits
            // or nothing.
            #[cfg(target_arch = "x86_64")]
            Kernel::Avx512 => {
                std::arch::is_x86_feature_detected!("avx512f")
                    && std::arch::is_x86_feature_detected!("avx512vl")
            }
            #[cfg(target_arch = "x86_64")]
            Kernel::Avx2Fused => {
                Isa::Avx2.is_available() && std::arch::is_x86_feature_detected!("fma")
            }
            #[cfg(not(target_arch = "x86_64"))]
            Kernel::Avx512 | Kernel::Avx2Fused => false,
        }
    }

    /// The kernel for an instruction set. An AVX-512 without VL gets the
    /// AVX2 one.
    pub fn for_isa(isa: Isa) -> Kernel {
        match isa {
            Isa::Portable => Kernel::Portable,
            #[cfg(target_arch = "aarch64")]
            Isa::Neon => Kernel::Neon,
            Isa::Sse2 => Kernel::Sse2,
            Isa::Avx2 => Kernel::Avx2,
            Isa::Avx512 if Kernel::Avx512.is_available() => Kernel::Avx512,
            Isa::Avx512 => Kernel::Avx2,
        }
    }

    /// The widest exact kernel this processor runs: what a run uses unless
    /// told otherwise.
    pub fn widest() -> Kernel {
        Kernel::for_isa(Isa::widest())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn keys_go_both_ways() {
        for kernel in Kernel::ALL {
            assert_eq!(Kernel::from_key(kernel.key()), Some(kernel));
        }
        assert_eq!(Kernel::from_key("mmx"), None);
    }

    #[test]
    fn the_widest_is_exact_and_runs_here() {
        let widest = Kernel::widest();
        assert!(widest.is_available());
        assert!(Kernel::EXACT.contains(&widest));
        let masked = Kernel::for_isa(Isa::Avx512);
        assert_eq!(masked == Kernel::Avx512, Kernel::Avx512.is_available());
        assert!(masked == Kernel::Avx512 || masked == Kernel::Avx2);
        assert!(Kernel::Portable.is_available());
    }
}
