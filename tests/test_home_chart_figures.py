"""Under the cursor, Home's charts say their figure with its unit, as the
card above writes it, and their peak keeps its mark without a figure."""

import dataclasses
import unittest

from tests import pantalla, qt
from tests.interval import later
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestHomeChartFigures(unittest.TestCase):

    def setUp(self):
        qt.app()

    def _home(self, dump, **preferences):
        f = shared_snapshot(EQUIPOS / dump)
        # Not `enterContext`: the floor is Python 3.10.
        context = pantalla.Ventana(f)
        ventana = context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        if preferences:
            ventana._on_preferences(dataclasses.replace(ventana.prefs, **preferences))
        ventana.select_section("Inicio")
        ventana._on_sample(f)
        ventana._on_sample(later(f))
        return ventana.home_page

    def _under_the_cursor(self, chart) -> str:
        return chart._hover_text(chart._values[-1], len(chart._values) - 1)

    def _headline_degrees(self, home, dump) -> float:
        """The Temperatures chart follows the reading on top of its card."""
        readings = home._temperature_readings(shared_snapshot(EQUIPOS / dump))
        return next(r[2] for r in readings if r[0] == home._titular_de_temperaturas)

    def test_each_chart_with_its_unit(self):
        from silux import render
        home = self._home("5800x3d-noviembre")
        expected = {"cpu": render.percent(8.9), "gpu": render.percent(8.0),
                    "temperaturas": render.temperature(self._headline_degrees(home, "5800x3d-noviembre")),
                    "red": render.rate(42148.0)}
        for card, figure in expected.items():
            with self.subTest(card=card):
                self.assertIn(figure, self._under_the_cursor(getattr(home, card).grafica))

    def test_in_fahrenheit_and_bits(self):
        from silux import render
        home = self._home("5800x3d-noviembre", temperature_unit="f", network_unit="bits")
        self.assertIn(render.temperature(self._headline_degrees(home, "5800x3d-noviembre"), True),
                      self._under_the_cursor(home.temperaturas.grafica))
        self.assertIn(render.rate(42148.0, True), self._under_the_cursor(home.red.grafica))

    def test_a_gpu_clock_in_its_unit(self):
        from silux import render
        home = self._home("i5-10400")
        self.assertIn(render.hz(350e6), self._under_the_cursor(home.gpu.grafica))

    def test_the_peak_keeps_no_figure(self):
        from silux.charts import Series
        home = self._home("5800x3d-noviembre")
        chart = home.cpu.grafica
        start = chart._shown.since + 10 * 10**9
        for second, value in enumerate((10.0, 60.0, 12.0, 11.0, 10.0, 12.0, 11.0)):
            chart.add(Series("cpu/usage", "%"), value, at=start + second * 10**9)
        peak = chart._base()["pico"]
        self.assertIsNotNone(peak, "a clear peak, marked")
        self.assertIsNone(peak["texto"])


if __name__ == "__main__":
    unittest.main()
