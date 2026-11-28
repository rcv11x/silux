"""A GPU spec sheet's figures worked out from what the driver reads.

Shading and texture units, FP32 TFLOPS and fill rates come from the
compute units, the ROPs and the core's top clock, by each architecture's
own formula. An architecture with no formula here gives none: no figure
beats a wrong one, and no table of models fills a gap.

- AMD: the units, the texture units, TFLOPS and both fill rates.
- NVIDIA: TFLOPS only, from the CUDA cores NVML gives, with the boost
  clock NVIDIA declares or the default application clock; with neither, no
  figure. The top of its curve (`nvmlDeviceGetMaxClockInfo`) runs a quarter
  above the spec sheet's. NVML gives neither ROPs nor texture units.
- Intel with i915: TFLOPS only, from the execution units it gives.

Each is a calculation, and the page says so with what it used.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

# GCN (gfx6 to 9) and RDNA (gfx10 to 12): 64 stream processors and 4 texture
# units per compute unit. RDNA 3 and 4 issue two FP32 operations per clock
# (dual issue), which AMD counts in its TFLOPS.
AMD_SHADERS_PER_CU = 64
AMD_TMUS_PER_CU = 4
AMD_KNOWN = range(6, 13)
AMD_DUAL_ISSUE = (11, 12)
# A CUDA core does one fused multiply-add per clock: NVIDIA's own count of
# FP32 operations, Ampere's doubled lanes included in its cores.
NVIDIA_OPERATIONS = 2
# An Intel EU has two SIMD4 FP32 units with fused multiply-add: 16 operations
# per clock, from Haswell (where i915 starts answering the EU total) to
# Xe-HPG. Xe2, with twice as wide units, runs only on `xe`, not on i915.
INTEL_I915_OPERATIONS = 16


@dataclass(frozen=True)
class Figures:
    shading_units: int
    texture_units: Optional[int]
    clock_hz: int
    # Operations per unit and clock: 2 for a fused multiply-add, times 2 more
    # with dual issue.
    operations: int
    rops: Optional[int] = None
    # The units come from the driver as they are (NVIDIA's cores, Intel's
    # EUs): not a calculation, and already on the page.
    units_read: bool = False
    # Which clock it is: «top» (the driver's highest step), «boost» (the
    # one NVIDIA declares) or «application» (NVIDIA's default one).
    clock_source: str = "top"

    @property
    def tflops(self) -> float:
        return self.shading_units * self.operations * self.clock_hz / 1e12

    @property
    def gigapixels(self) -> Optional[float]:
        return self.rops * self.clock_hz / 1e9 if self.rops else None

    @property
    def gigatexels(self) -> Optional[float]:
        return self.texture_units * self.clock_hz / 1e9 if self.texture_units else None


def _amd_generation(isa: Optional[str]) -> Optional[int]:
    """«gfx1201» -> 12, «gfx906» -> 9, «gfx90a» -> 9."""
    if not isa or not isa.startswith("gfx") or len(isa) < 6:
        return None
    try:
        return int(isa[3:-2])
    except ValueError:
        return None


def amd(compute_units: Optional[int], rops: Optional[int], isa: Optional[str],
        clock_hz: Optional[int]) -> Optional[Figures]:
    generation = _amd_generation(isa)
    if not compute_units or not clock_hz or generation not in AMD_KNOWN:
        return None
    return Figures(shading_units=compute_units * AMD_SHADERS_PER_CU,
                   texture_units=compute_units * AMD_TMUS_PER_CU,
                   clock_hz=clock_hz,
                   operations=4 if generation in AMD_DUAL_ISSUE else 2,
                   rops=rops)


def of(gpu) -> Optional[Figures]:
    """A card's figures, with the top clock it reports; None where there is
    no formula for it."""
    if gpu.driver == "amdgpu":
        return amd(gpu.compute_units, gpu.rops, gpu.isa, gpu.clocks.core_max_hz)
    if gpu.driver == "nvidia":
        clock, source = ((gpu.clocks.core_boost_hz, "boost") if gpu.clocks.core_boost_hz
                         else (gpu.clocks.core_default_app_hz, "application"))
        if not gpu.compute_units or not clock:
            return None
        return Figures(shading_units=gpu.compute_units, texture_units=None,
                       clock_hz=clock, operations=NVIDIA_OPERATIONS,
                       units_read=True, clock_source=source)
    clock = gpu.clocks.silicon_max_hz or gpu.clocks.core_max_hz
    if gpu.driver == "i915" and gpu.compute_units and clock:
        return Figures(shading_units=gpu.compute_units, texture_units=None,
                       clock_hz=clock, operations=INTEL_I915_OPERATIONS, units_read=True)
    return None
