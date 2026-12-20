"""gpu_metrics' «memory voltage» is a different rail by generation.

RDNA 3's firmware gives its own memory interface's (the PHY's, about 0.7 V)
and RDNA 4's the memory chips' (GDDR6 at 1.25 to 1.35 V); both came out as
«Voltaje de memoria». Each goes under its own name. Where the rail isn't
known (Navi 1x and 2x), the figure doesn't show, and a note says why.
"""

import unittest

from silux.i18n import _
from silux.providers.base import Draft
from tests.test_equipos import EQUIPOS, shared_snapshot


def _amd(dump: str):
    return next(g for g in shared_snapshot(EQUIPOS / dump).gpus
                if g.voltage_memory_v is not None or g.voltage_memory_phy_v is not None)


class TestByGeneration(unittest.TestCase):

    def test_rdna3_is_the_phy(self):
        for dump in ("7800x3d", "core-ultra5-245k", "i7-6700k"):
            with self.subTest(dump=dump):
                gpu = _amd(dump)
                self.assertIsNone(gpu.voltage_memory_v)
                self.assertLess(gpu.voltage_memory_phy_v, 0.8)

    def test_rdna4_is_the_chips(self):
        for dump in ("5800x3d", "ryzen5-9600x"):
            with self.subTest(dump=dump):
                gpu = _amd(dump)
                self.assertIsNone(gpu.voltage_memory_phy_v)
                self.assertGreater(gpu.voltage_memory_v, 1.2)

    def test_an_unknown_rail_is_not_shown(self):
        from silux.providers.drm import _memory_voltage

        draft, gpu = Draft(), {"amd_family": 143}      # AMDGPU_FAMILY_NV: Navi 1x, 2x
        _memory_voltage(gpu, 1.35, draft, 0)
        self.assertNotIn("voltage_memory_v", gpu)
        self.assertNotIn("voltage_memory_phy_v", gpu)
        self.assertTrue(gpu["memory_voltage_rail_unknown"])
        self.assertEqual([(n.path, n.key) for n in draft.notes],
                         [("gpus.0.vmem", "gpu.vmem.unknown")])


class TestOnScreen(unittest.TestCase):

    def test_the_rows(self):
        from silux.ui import full_report
        from tests import qt

        qt.app()
        rdna3 = full_report.build(shared_snapshot(EQUIPOS / "7800x3d"), sections=["graficos"])
        self.assertIn(f"- {_('gpu.sensor.vmemphy')}: 0.691 V", rdna3)
        self.assertNotIn(f"- {_('gpu.sensor.vmem')}:", rdna3)
        rdna4 = full_report.build(shared_snapshot(EQUIPOS / "5800x3d-noviembre"),
                                  sections=["graficos"])
        self.assertIn(f"- {_('gpu.sensor.vmem')}: 1.350 V", rdna4)
        self.assertNotIn(_("gpu.sensor.vmemphy"), rdna4)

    def test_an_unknown_rail_is_no_gap_at_the_foot(self):
        from silux.model import Gpu
        from silux.ui.pages.graphics import _silent_on_this_amd

        rule = _silent_on_this_amd(Gpu(driver="amdgpu", memory_voltage_rail_unknown=True))
        hidden, (_key, names) = rule["sensors"]
        self.assertIn("gpu.sensor.vmem", hidden)
        self.assertNotIn("gpu.na.piece.vmem", names)


if __name__ == "__main__":
    unittest.main()
