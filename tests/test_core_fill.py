"""Each logical CPU's cell filled in the accent alone, stronger the busier.

Blue, ochre and salmon-red by load read as an alarm, were too strong for
the rest of the interface, left «CPU N» unreadable on the salmon, and didn't
say whether they meant load or temperature (the author's review). One tone
now: the accent, from 4 % idle to 30 % at full load; at the top the cell's
text keeps a contrast of 5:1 or more with every accent, in both themes.
"""

import unittest

from PySide6.QtGui import QColor

from silux.ui import theme
from silux.ui.corematrix import CoreMatrix
from tests import qt


def _luminance(colour: QColor) -> float:
    def linear(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return (0.2126 * linear(colour.redF()) + 0.7152 * linear(colour.greenF())
            + 0.0722 * linear(colour.blueF()))


def _over(background: str, fill: QColor) -> QColor:
    under, alpha = QColor(background), fill.alphaF()
    return QColor.fromRgbF(*(u * (1 - alpha) + f * alpha for u, f in (
        (under.redF(), fill.redF()), (under.greenF(), fill.greenF()),
        (under.blueF(), fill.blueF()))))


def _contrast(a: QColor, b: QColor) -> float:
    light, dark = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


class TestTheFill(unittest.TestCase):

    def test_one_tone_from_faint_to_its_top(self):
        app = qt.app()
        for name in ("dark", "light"):
            for accent in ("amber", "blue", "green", "raspberry", "purple"):
                palette = theme.palette_for(app, name, accent)
                grid = CoreMatrix(palette)
                self.addCleanup(grid.deleteLater)
                with self.subTest(theme=name, accent=accent):
                    idle, half, full = (grid._fill_for(u) for u in (0, 50, 100))
                    for fill in (idle, half, full):
                        self.assertEqual(fill.rgb(), QColor(palette.accent).rgb())
                    self.assertAlmostEqual(idle.alphaF(), CoreMatrix.FILL_IDLE, places=2)
                    self.assertAlmostEqual(full.alphaF(), CoreMatrix.FILL_FULL, places=2)
                    self.assertLess(idle.alphaF(), half.alphaF())
                    self.assertLess(half.alphaF(), full.alphaF())
                    # Past 100 % or under 0 it stays within its range.
                    self.assertEqual(grid._fill_for(150).alphaF(), full.alphaF())
                    self.assertEqual(grid._fill_for(-5).alphaF(), idle.alphaF())

    def test_its_text_reads_at_the_top(self):
        app = qt.app()
        for name in ("dark", "light"):
            for accent in ("amber", "blue", "green", "raspberry", "purple"):
                palette = theme.palette_for(app, name, accent)
                busiest = _over(palette.surface_alt, CoreMatrix(palette)._fill_for(100))
                with self.subTest(theme=name, accent=accent):
                    for ink in (palette.ink_dim, palette.ink):
                        self.assertGreaterEqual(_contrast(QColor(ink), busiest), 5.0)


if __name__ == "__main__":
    unittest.main()
