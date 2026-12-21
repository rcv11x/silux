"""An idle thread, said the same in the window and the report, and read.

Three of the evening review's minors, the author's decision:
- Clocks' «Frecuencia: — en reposo» had its why only on hover: the report
  writes it beside, as it does a bare «—»'s (core-ultra5-225h, whose
  processor's clock is at rest in its dump);
- the idle bar's legend wrote «C2 80 %» above a tooltip with «80.0 %»: one
  decimal, as every share of time at rest (docs/convenciones.md);
- an idle thread's «— en reposo» in the labels' grey read at 4.46:1 in the
  light theme: at least 4.5 in both, with every accent.
"""

import unittest

from PySide6.QtGui import QColor

from silux import render
from silux.i18n import _
from silux.ui import full_report, theme
from silux.ui.corematrix import CoreMatrix
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_report_tooltips import _with_idle


def _luminance(colour: QColor) -> float:
    def linear(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return (0.2126 * linear(colour.redF()) + 0.7152 * linear(colour.greenF())
            + 0.0722 * linear(colour.blueF()))


class TestTheReport(unittest.TestCase):

    def test_the_clocks_row_says_why(self):
        # A hybrid: one of its core types is at rest in its dump.
        snapshot = shared_snapshot(EQUIPOS / "core-ultra5-225h")
        self.assertTrue(any(t.clocks.at_rest for t in snapshot.cpu.types))
        qt.app()
        report = full_report.build(snapshot, sections=["cpu"])
        self.assertIn(f"- {_('cpu.clock.current')}: {render.cpu_clock(None, True)} "
                      f"({render.cpu_clock_why(True)})", report)


class TestTheLegend(unittest.TestCase):

    def test_one_decimal(self):
        snapshot = _with_idle(shared_snapshot(EQUIPOS / "i5-10400"), "i5-10400")
        qt.app()
        with pantalla.Ventana(snapshot) as window:
            window.select_section("CPU")
            qt.app().processEvents()
            chips = [w.text() for w in window.cpu_page.idle_bar._legend._widgets]
        self.assertTrue(chips)
        for chip in chips:
            with self.subTest(chip):
                self.assertRegex(chip, r"\d\.\d %$")


class TestTheGreyReads(unittest.TestCase):

    def test_at_least_4_5_to_1(self):
        app = qt.app()
        for name in ("dark", "light"):
            for accent in ("amber", "blue", "green", "raspberry", "purple"):
                palette = theme.palette_for(app, name, accent)
                grid = CoreMatrix(palette)
                self.addCleanup(grid.deleteLater)
                ground = QColor(palette.surface_alt)
                light, dark = sorted((_luminance(grid._resting_ink()), _luminance(ground)),
                                     reverse=True)
                with self.subTest(theme=name, accent=accent):
                    self.assertGreaterEqual((light + 0.05) / (dark + 0.05), 4.5)


if __name__ == "__main__":
    unittest.main()
