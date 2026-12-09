"""A tile's chart shows 45 samples, so its curve glides.

On an i5-10400 (December 2026) the tiles' charts went in jerks with smooth
motion, on CPU, Graphics, Storage and Network alike: 249 px for 90 samples
is 2.8 px a second, and the glide moves a whole pixel at a time, one jump
every 360 ms. Home's wider charts, 3.8 to 6 px a second, didn't show it.
With 45 samples a tile moves 5.6 px a second; it summarises what is recent
(the author's choice of the three proposed).
"""

import unittest

from tests import qt


class TestTheirSamples(unittest.TestCase):

    def test_a_tile_keeps_45(self):
        from silux.ui import theme
        from silux.ui.widgets import TILE_SAMPLES, StatTile

        self.assertEqual(TILE_SAMPLES, 45)
        tile = StatTile("x", "%", theme.palette_for(qt.app(), "dark"))
        self.addCleanup(tile.deleteLater)
        self.assertEqual(tile.chart.capacity, 45)

    def test_on_every_page_with_tiles(self):
        from silux.ui.widgets import StatTile
        from tests import pantalla
        from tests.test_equipos import EQUIPOS, shared_snapshot

        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "i5-10400")) as window:
            for section in ("CPU", "Gráficos", "Almacenamiento", "Red"):
                window.select_section(section)
                qt.app().processEvents()
                tiles = window.stack.currentWidget().findChildren(StatTile)
                with self.subTest(page=section):
                    self.assertTrue(tiles)
                    self.assertEqual({t.chart.capacity for t in tiles}, {45})


if __name__ == "__main__":
    unittest.main()
