"""coretemp's 80 °C are where every fan should run, not a maximum.

A Core i5-4570 (December 2026) reached 83 °C in the processor test, which
said «above its declared maximum (80 °C). The figure may come out lower» and
marked the figure with ⚠, and Sensors «declared maximum 80 °C». coretemp's `tempX_max` is
«All cooling devices should be turned on» and its `tempX_crit` the
«Maximum junction temperature» (Documentation/hwmon/coretemp.rst, Linux
7.3): the processor's limit is the critical one, 100 °C there.
"""

import unittest

from silux import cputest
from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "i5-4570"


def _cpu():
    return shared_snapshot(EQUIPOS / DUMP).cpu


class TestCoretempsFanPoint(unittest.TestCase):

    def test_the_processor_knows_what_its_80_are(self):
        cpu = _cpu()
        self.assertEqual((cpu.temp_high_c, cpu.temp_critical_c), (80.0, 100.0))
        self.assertTrue(cpu.temp_high_is_fans)

    def test_the_test_compares_with_the_critical(self):
        high, critical = cputest.temperature_limits(_cpu())
        self.assertEqual((high, critical), (100.0, 100.0))
        warm = cputest.Result(timestamp=0, temperature_peak_c=83.0,
                              temperature_high_c=high, temperature_critical_c=critical)
        self.assertNotIn("hot", cputest.warnings_after(warm))

    def test_home_says_no_more_than_sensors(self):
        # At 83 °C, past the fan point and short of the critical one: Home's
        # status line counts the sensors that Sensors marks, no more and no
        # less, and names no limit. At 79 °C, none.
        from silux import thermal, volcado
        from silux.collector import Collector
        from tests import pantalla, qt

        app = qt.app()
        for degrees in (79, 83):
            with volcado.mounted(EQUIPOS / DUMP) as root:
                hwmon = next(h for h in (root / "sys/class/hwmon").iterdir()
                             if (h / "name").read_text().strip() == "coretemp")
                (hwmon / "temp1_input").write_text(f"{degrees * 1000}\n")
                collector = Collector()
                try:
                    snapshot = collector.snapshot()
                finally:
                    collector.close()
            self.assertEqual(snapshot.cpu.temperature_c, degrees)
            with self.subTest(degrees=degrees), pantalla.Ventana(snapshot) as window:
                status = window.home_page.status.text()
                window.select_section("Sensores")
                app.processEvents()
                tree = window.monitor_page.tree
                normal = tree._rows["coretemp/temp2"].foreground(1).color().name()
                marked = [s.key for s in snapshot.sensors
                          if s.chip == "coretemp" and s.key in tree._rows
                          and tree._rows[s.key].foreground(1).color().name() != normal]
                self.assertEqual(marked, ["coretemp/temp1"] if degrees == 83 else [])
                self.assertEqual([s.key for s in snapshot.sensors
                                  if s.alarm_level != thermal.OK], marked)
                self.assertEqual(_("home.alarm.high.one").format(n=1) in status, bool(marked))
                self.assertEqual('href="nav.sensors"' in status, bool(marked))
                self.assertNotIn("80 °C", status)

    def test_sensors_names_it(self):
        from silux.settings import Preferences
        from silux.tracking import Tracker
        from silux.ui import theme
        from silux.ui.pages.monitor import MonitorPage
        from tests import qt

        app = qt.app()
        page = MonitorPage(theme.palette_for(app, "dark"), Preferences().normalized(), Tracker())
        self.addCleanup(lambda: qt.close_and_delete(page))
        page.apply(shared_snapshot(EQUIPOS / DUMP))
        app.processEvents()
        tip = page.tree._rows["coretemp/temp1"].toolTip(0)
        self.assertIn(_("temp.limit.fans").format(v="80 °C"), tip)
        self.assertNotIn(_("sensors.limit.high").format(v="80 °C"), tip)

    def test_cpu_s_tile_says_amber_starts_at_the_fan_point(self):
        # Its limits once said «from the warning, amber» with no warning
        # among them: the figure turns amber at the fan point, and says so.
        from silux import render
        from tests import geometry, pantalla, qt

        limits = render.temperature_limits(80.0, 100.0, fans=True)
        app = qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / DUMP)) as window:
            window.select_section("CPU")
            geometry.settle(app)
            tip = window.cpu_page.live.tile_temp._extra_tooltip
        self.assertEqual(tip, _("temp.limits.declared.fans").format(limits=limits))

    def test_a_fan_point_that_is_the_critical_isn_t_named(self):
        # The same figure twice is one, the critical: no fan point listed,
        # and the sentence is the usual one.
        from silux import render

        self.assertEqual(render.temperature_limits(100.0, 100.0, fans=True),
                         _("temp.limit.critical").format(v="100 °C"))
        self.assertFalse(render.limits_name_the_fan_point(100.0, 100.0, fans=True))
        self.assertTrue(render.limits_name_the_fan_point(80.0, 100.0, fans=True))
        self.assertFalse(render.limits_name_the_fan_point(80.0, 100.0, fans=False))


if __name__ == "__main__":
    unittest.main()
