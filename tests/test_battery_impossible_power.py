"""A battery's power its pack can't move is dropped, and the report says it.

A 2010 netbook's firmware gave 769 W charging a 41 Wh pack (`power_now`),
which would fill it in three minutes, and Battery showed «769 W» and
«0 min» to full. More than ten times the design energy in an hour (10C) is
no laptop pack's; the figure is kept apart for the report.
"""

import unittest

from silux import report
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = EQUIPOS / "atom-n470"


class TestTheNetbook(unittest.TestCase):

    def setUp(self):
        self.snapshot = shared_snapshot(DUMP)
        self.battery = self.snapshot.batteries[0]

    def test_the_power_is_dropped(self):
        self.assertEqual(self.battery.impossible_power_w, 769.45)
        self.assertTrue(self.battery.power_w is None or self.battery.power_w < 41.04 * 10)
        if self.battery.power_w is None:
            self.assertIsNone(self.battery.seconds_left)

    def test_the_page_says_why_there_is_no_figure(self):
        from silux.i18n import _
        from silux.ui.widgets import StatTile
        from tests import pantalla, qt

        qt.app()
        with pantalla.Ventana(self.snapshot) as window:
            window.select_section("Batería")
            page = window.stack.currentWidget()
            tiles = {t.caption.text(): t for t in page.findChildren(StatTile)}
            power = tiles[_("bat.power")]
            self.assertNotEqual(power.figure_text(), _("bat.calculating"))
            self.assertNotIn("769", power.figure_text())
            self.assertIn("769", power.toolTip())
            self.assertNotEqual(tiles[_("bat.tofull")].figure_text(), _("bat.calculating"))

    def test_the_report_says_its_figure(self):
        text = report.build(self.snapshot)
        self.assertIn("769.45 W", text)
        self.assertNotIn("Potencia: 769", text)


class TestEveryDump(unittest.TestCase):

    def test_no_battery_moves_ten_times_its_energy_in_an_hour(self):
        from tests.test_equipos import foto, volcados

        for folder in volcados():
            for battery in foto(folder)[0].batteries:
                with self.subTest(folder.name):
                    if battery.power_w and battery.design_wh:
                        self.assertLessEqual(battery.power_w, 10 * battery.design_wh)


if __name__ == "__main__":
    unittest.main()
