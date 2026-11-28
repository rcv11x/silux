"""A card that keeps a single stat tile doesn't stretch it across the page:
a GeForce with nouveau has only its temperature, and the tile took the
whole width, empty. It takes the column it would have in the full row, as
the tiles of the card below it."""

import unittest

from tests import geometry, pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestALoneTile(unittest.TestCase):

    def test_it_is_as_wide_as_in_a_full_row(self):
        from silux.ui.pages.graphics import GpuSection

        app = qt.app()
        snapshot = shared_snapshot(EQUIPOS / "i7-6700k")
        with pantalla.Ventana(snapshot) as window:
            window.resize(1100, 800)
            window.select_section("Gráficos")
            geometry.settle(app, 6)
            sections = window.graphics_page.findChildren(GpuSection)
            vendors = [g.vendor for g in snapshot.gpus]
            geforce = sections[vendors.index("NVIDIA")]
            radeon = sections[vendors.index("AMD")]
            shown = [t for t in (geforce.tile_usage, geforce.tile_clock,
                                 geforce.tile_temp, geforce.tile_power)
                     if t.isVisibleTo(geforce)]
            self.assertEqual(shown, [geforce.tile_temp])
            # The clock tile reserves room for «en reposo»: the full row's
            # columns differ by a few pixels.
            row = [t.width() for t in (radeon.tile_usage, radeon.tile_clock,
                                       radeon.tile_temp, radeon.tile_power)]
            self.assertGreater(min(row), 0)
            self.assertLessEqual(abs(geforce.tile_temp.width() - sum(row) / 4), 4)

    def test_three_of_four_still_share_the_row(self):
        """With one hidden the other three share the width, with no gap
        where it was; only a lone one keeps its column."""
        from PySide6.QtWidgets import QFrame

        from silux.ui.widgets import ResponsiveRow

        app = qt.app()
        row = ResponsiveRow(min_item_width=150, lone_keeps_its_column=True)
        tiles = [QFrame() for _i in range(4)]
        for tile in tiles:
            row.add(tile)
        row.resize(1000, 100)
        row.show()
        self.addCleanup(row.close)
        geometry.settle(app)
        quarter = tiles[0].width()
        tiles[2].hide()
        geometry.settle(app)
        self.assertEqual(max(t.geometry().right() for t in tiles if t.isVisible()),
                         row.width() - 1)
        for tile in (tiles[0], tiles[1], tiles[3]):
            tile.hide()
        tiles[2].show()
        geometry.settle(app)
        self.assertLessEqual(abs(tiles[2].width() - quarter), 2)


if __name__ == "__main__":
    unittest.main()
