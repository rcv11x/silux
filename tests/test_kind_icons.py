"""The kinds' icons: a drive's, a network interface's, a device's.

Drawn in the sidebar's own strokes (`icons.KINDS`), one colour. Each one
paints something, inside its box, and a kind without one gets none, never
another kind's. Not yet on the pages: that, with its reviewer.
"""

import unittest

from PySide6.QtGui import QColor

from silux.ui import icons
from tests import qt


class TestTheKinds(unittest.TestCase):

    def test_each_paints_in_its_one_colour(self):
        qt.app()
        for kind in icons.KINDS:
            with self.subTest(kind=kind):
                pixmap = icons.kind_pixmap(kind, "#336699", 20)
                self.assertIsNotNone(pixmap)
                image = pixmap.toImage()
                painted = [image.pixelColor(x, y)
                           for y in range(image.height()) for x in range(image.width())
                           if image.pixelColor(x, y).alpha() > 200]
                self.assertTrue(painted)
                # One colour, give or take the rounding of a smoothed edge.
                wanted = QColor("#336699")
                for colour in painted:
                    self.assertLessEqual(max(abs(colour.red() - wanted.red()),
                                             abs(colour.green() - wanted.green()),
                                             abs(colour.blue() - wanted.blue())), 4)

    def test_a_kind_without_one_gets_none(self):
        qt.app()
        self.assertIsNone(icons.kind_pixmap("drive.tape", "#336699", 20))


if __name__ == "__main__":
    unittest.main()
