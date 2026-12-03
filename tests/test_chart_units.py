"""The charts keep their points in base units and convert only to write
them: going to °F loses no curve on any page, and under the cursor the same
reading reads in °F."""

import dataclasses
import unittest

from tests import pantalla, qt
from tests.interval import later
from tests.test_chart_series import _cpu_temp, _disks, _gpu
from tests.test_equipos import EQUIPOS, shared_snapshot

DEGREES = 50.0
BASE_UNITS = {"%", "W", "Hz", "°C", "B/s"}


class TestFahrenheitKeepsTheCurve(unittest.TestCase):

    def setUp(self):
        qt.app()
        f = shared_snapshot(EQUIPOS / "5800x3d")
        self.f = _disks(_gpu(_cpu_temp(f, DEGREES), temp_c=DEGREES),
                        {"nvme0n1": DEGREES, "nvme1n1": 40.0})

    def _check(self, section, chart):
        with pantalla.Ventana(self.f) as ventana:
            ventana.select_section(section)
            ventana._on_sample(self.f)
            ventana._on_sample(later(self.f))
            ventana._on_preferences(dataclasses.replace(ventana.prefs, temperature_unit="f"))
            ventana._on_sample(later(self.f, 2.0))
            drawn = chart(ventana)
            self.assertEqual(drawn._values, [DEGREES] * 3)
            from silux import render
            self.assertIn(render.temperature(DEGREES, True),
                          drawn._hover_text(drawn._values[-1], 2))

    def test_cpu(self):
        self._check("CPU", lambda v: v.cpu_page.live.tile_temp.chart)

    def test_home(self):
        self._check("Inicio", lambda v: v.home_page.temperaturas.grafica)

    def test_graphics(self):
        self._check("Gráficos", lambda v: v.graphics_page._sections[0].tile_temp.chart)

    def test_storage(self):
        self._check("Almacenamiento", lambda v: v.storage_page.tile_temp.chart)


class TestEverySeriesInABaseUnit(unittest.TestCase):
    """What the history keeps on every page: a clock in Hz, not GHz or MHz."""

    def _check(self, dump):
        qt.app()
        f = shared_snapshot(EQUIPOS / dump)
        with pantalla.Ventana(f) as ventana:
            for second, (_section, _page) in enumerate(pantalla.recorrer(ventana)):
                ventana._on_sample(later(f, second + 1.0))
            units = {series.unit for series in ventana._charts._points}
        self.assertIn("Hz", units)
        self.assertLessEqual(units, BASE_UNITS)

    def test_with_a_gpu_usage(self):
        self._check("5800x3d")

    def test_with_only_a_gpu_clock_on_home(self):
        self._check("i5-10400")


if __name__ == "__main__":
    unittest.main()
