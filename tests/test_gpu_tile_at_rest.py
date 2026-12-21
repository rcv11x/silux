"""How long an integrated GPU slept, under its clock, whole.

«en reposo el 0.0 % del tiempo» was cut in the Frequency tile with the
window at its smallest: with the suite's DejaVu Sans 9 pt it took 180 px of
the tile's 181, and a wider desktop font (Noto Sans) didn't fit. «en reposo
0.0 %» says the same, with room for a font a quarter wider.
"""

# How much wider than the suite's a desktop's font may be (Noto Sans 10 pt
# against DejaVu Sans 9 pt is about a fifth).
WIDER_FONT = 1.25

import unittest

from silux import render
from silux.i18n import _
from silux.ui import theme
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestAtRestUnderTheClock(unittest.TestCase):

    def test_whole_at_the_smallest_window(self):
        from silux.ui.pages.graphics import GpuSection

        # The UHD 630's RC6 residency, awake: its tile says how long it slept.
        snapshot = shared_snapshot(EQUIPOS / "i5-10400")
        with pantalla.Ventana(snapshot) as window:
            window.resize(theme.METRICS.min_window_w, theme.METRICS.min_window_h)
            window.select_section("Gráficos")
            qt.app().processEvents()
            page = window.stack.currentWidget()
            card = next(s for s in page.findChildren(GpuSection) if not s.isHidden())
            detail = card.tile_clock.detail
            qt.app().processEvents()
            self.assertTrue(detail.isVisible())
            gpu = next(g for g in snapshot.gpus if g.sleep_percent is not None)
            self.assertEqual(detail._full, _("gpu.tile.asleep").format(
                pct=render.percent(gpu.sleep_percent)))
            self.assertEqual(detail.text(), detail._full)
            needed = detail.fontMetrics().horizontalAdvance(detail._full) * WIDER_FONT
            self.assertLessEqual(needed, detail.width())


if __name__ == "__main__":
    unittest.main()
