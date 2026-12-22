"""A limit the driver gives every part is no limit of this part.

k10temp gives `temp1_max = 70000` to every AMD before Zen, and Silux took it
for a limit the part declares: amber from 70 °C, and Home counting it as
one. Its critical point is the part's HTC limit and stays, unless its field
is all ones: then nobody set it. radeon's critical point is the 120 °C it
programs on every card.
"""

import unittest

from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestBeforeZen(unittest.TestCase):

    def test_no_maximum_from_the_driver(self):
        for dump in ("fx-8150", "a8-6410"):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                k10temp = [s for s in snapshot.sensors if s.chip == "k10temp"]
                self.assertTrue(k10temp)
                self.assertEqual([s.high for s in k10temp if s.high is not None], [])
                self.assertIsNone(snapshot.cpu.temp_high_c)

    def test_the_critical_point_stays(self):
        self.assertEqual(shared_snapshot(EQUIPOS / "fx-8150").cpu.temp_critical_c, 80.0)

    def test_a_full_htc_field_is_no_limit(self):
        # 0x7f × 0.5 + 52 = 115.5 °C: the most the field holds, unset.
        folder = EQUIPOS / "a8-6410" / "sys" / "class" / "hwmon"
        declared = [(h / "temp1_crit").read_text().strip() for h in folder.iterdir()
                    if (h / "name").read_text().strip() == "k10temp"]
        self.assertEqual(declared, ["115500"])
        self.assertIsNone(shared_snapshot(EQUIPOS / "a8-6410").cpu.temp_critical_c)


class TestRadeon(unittest.TestCase):

    def test_no_critical_point_from_the_driver(self):
        snapshot = shared_snapshot(EQUIPOS / "a8-6410")
        gpu = next(g for g in snapshot.gpus if g.driver == "radeon")
        self.assertIsNone(gpu.temp_critical_c)
        radeon = [s for s in snapshot.sensors if s.chip == "radeon"]
        self.assertTrue(radeon)
        self.assertEqual([s.critical for s in radeon if s.critical is not None], [])

    def test_home_claims_nothing_about_limits(self):
        # Neither its processor nor its graphics declares one: «no
        # temperature past its limit» would be said of none.
        from tests import pantalla, qt

        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "a8-6410")) as window:
            self.assertNotIn(_("home.status.temps.ok"), window.home_page.status.text())


if __name__ == "__main__":
    unittest.main()
