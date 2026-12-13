"""coretemp's 80 °C are where every fan should run, not a maximum.

A Core i5-4570 (December 2026) reached 83 °C in the processor test, which
said «above its declared maximum (80 °C). The figure may come out lower» and
marked the figure with ⚠; Home said «33 °C from its limit (80 °C,
warning)», and Sensors «declared maximum 80 °C». coretemp's `tempX_max` is
«All cooling devices should be turned on» and its `tempX_crit` the
«Maximum junction temperature» (Documentation/hwmon/coretemp.rst, Linux
7.3): the processor's limit is the critical one, 100 °C there.
"""

import unittest

from silux import cputest
from silux.i18n import _
from tests.screens import section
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

    def test_home_measures_its_room_to_the_critical(self):
        home = section(DUMP, "Inicio")
        self.assertNotIn(f"(80 °C, {_('home.temp.limit.high')})", home)
        self.assertIn(f"(100 °C, {_('home.temp.limit.critical')})", home)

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
