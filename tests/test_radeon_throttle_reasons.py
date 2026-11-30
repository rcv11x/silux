"""Why a Radeon throttles, from the bits of `indep_throttle_status`.

The bits are the kernel's `SMU_THROTTLER_*_BIT` (amdgpu_smu.h): power from
0, current from 16, temperature from 32, the rest from 56. The table is the
one a Radeon RX 7900 XTX published, as its dump keeps it.
"""

import unittest

from silux import gpumetrics, render
from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot

# amdgpu_smu.h, the same from Linux 5.14 to 7.3.
KERNEL_BITS = {
    0: "ppt0", 1: "ppt1", 2: "ppt2", 3: "ppt3", 4: "spl", 5: "fppt", 6: "sppt", 7: "sppt",
    16: "tdcgfx", 17: "tdcsoc", 18: "tdcmem", 19: "tdcvdd", 20: "tdccvip",
    21: "edccpu", 22: "edcgfx", 23: "apcc",
    32: "tgpu", 33: "tcore", 34: "tmem", 35: "tedge", 36: "thotspot", 37: "tsoc",
    38: "tvrgfx", 39: "tvrsoc", 40: "tvrmem", 41: "tvrmem", 42: "tliquid", 43: "tliquid",
    44: "vrhot", 45: "vrhot", 46: "prochotcpu", 47: "prochotgfx",
    56: "ppm", 57: "fit",
}


def the_7900xtx_table() -> bytes:
    path = next((EQUIPOS / "7800x3d").rglob("0000:03:00.0/gpu_metrics"))
    return path.read_bytes()


class TestTheBits(unittest.TestCase):

    def test_the_7900_xtx_was_held_by_its_hotspot(self):
        # indep_throttle_status = 1 << 36, and the chip's own status says
        # the same (bit 1 of SMU 13.0.0's, THROTTLER_TEMP_HOTSPOT_BIT).
        metrics = gpumetrics.parse(the_7900xtx_table())
        self.assertTrue(metrics.throttled)
        self.assertEqual(metrics.throttle_reasons, ("gpu.throttle.amd.thotspot",))

    def test_each_bit_is_the_kernels(self):
        for bit, name in KERNEL_BITS.items():
            with self.subTest(bit=bit):
                self.assertEqual(gpumetrics._reasons(1 << bit), (f"gpu.throttle.amd.{name}",))

    def test_a_bit_the_kernel_does_not_define_names_nothing(self):
        self.assertEqual(gpumetrics._reasons(1 << 8), ())


class TestOnThePage(unittest.TestCase):

    def test_the_state_says_why(self):
        gpu = next(g for g in shared_snapshot(EQUIPOS / "7800x3d").gpus if g.driver == "amdgpu")
        self.assertEqual(render.throttle_state(gpu), _("gpu.throttle.why").format(
            motivos=_("gpu.throttle.amd.thotspot")))


if __name__ == "__main__":
    unittest.main()
