"""Sensores' table as the closed design draws it.

Taller rows that grow with the font, a device as a band across the table,
the figures that aren't the reading in grey, a pinned sensor's device in grey
after its name, and a button that hides the curves. It is the same tree, so
what hangs from its rows (tooltips, folds, widths, sorting, pins, search, CSV
and the colour of each level) has its own tests.
"""

import dataclasses
import unittest

from tests import qt


class OnSensores(unittest.TestCase):
    """The window on Sensores with the 5800X3D's dump, one sensor pinned."""

    @classmethod
    def setUpClass(cls):
        from silux.ui import theme
        from tests.test_equipos import EQUIPOS, foto
        cls.app = qt.app()
        theme.apply(cls.app, "dark", "normal")
        cls.snapshot = foto(EQUIPOS / "5800x3d")[0]
        cls.pinned = next(s for s in cls.snapshot.sensors
                          if s.kind.value == "temperature" and not s.placeholder)

    def window(self, size=(1440, 900), **prefs):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow
        prefs.setdefault("sensor_pinned", (self.pinned.key,))
        prefs = dataclasses.replace(Preferences(), fluid_charts=False, **prefs).normalized()
        window = MainWindow(prefs)
        self.addCleanup(window.deleteLater)
        window.resize(*size)
        window.show()
        window.select_section("Sensores")
        window._on_sample(self.snapshot)
        window._on_sample(dataclasses.replace(self.snapshot))
        for _turn in range(5):
            self.app.processEvents()
        return window

    def tree(self, window):
        return window.monitor_page.tree

    def first_sensor_row(self, tree):
        device = tree.topLevelItem(1)
        category = device.child(0)
        return category.child(0)

    def cell_image(self, tree, item, column):
        rect = tree.visualItemRect(item)
        left = tree.columnViewportPosition(column)
        image = tree.viewport().grab().toImage()
        return image.copy(left, rect.top(), tree.columnWidth(column), rect.height())

    @staticmethod
    def brightest(image) -> int:
        return max(image.pixelColor(x, y).lightness()
                   for x in range(image.width()) for y in range(image.height()))


class TestTheTable(OnSensores):

    def test_a_row_is_taller_than_its_line(self):
        """1.65 lines of its text in Normal: 38 px with the large font."""
        from PySide6.QtGui import QFontMetrics

        from silux.ui import theme
        window = self.window()
        tree = self.tree(window)
        line = QFontMetrics(theme.ui_font(theme.METRICS.base_pt)).height()
        self.assertGreaterEqual(tree.sizeHintForRow(0), round(line * 1.6))

    def test_no_zebra_rows(self):
        self.assertFalse(self.tree(self.window()).alternatingRowColors())

    def test_min_and_average_are_grey(self):
        from silux.ui import theme
        tree = self.tree(self.window())
        row = self.first_sensor_row(tree)
        muted = theme.DARK.q("muted")
        for column in (2, 4):
            with self.subTest(column=column):
                self.assertEqual(row.foreground(column).color(), muted)
        self.assertNotEqual(row.foreground(1).color(), muted)

    def test_a_pinned_sensor_has_its_device_in_grey(self):
        from PySide6.QtGui import QFontMetrics
        window = self.window()
        tree = self.tree(window)
        row = tree.pinned_branch.child(0)
        name, device = row.text(0).split(" · ", 1)
        image = self.cell_image(tree, row, 0)
        label_end = (QFontMetrics(tree._label_font).horizontalAdvance(f"{name} · ")
                     + tree.indentation() * 2 + tree.iconSize().width())
        head = image.copy(0, 0, label_end, image.height())
        tail = image.copy(label_end, 0, image.width() - label_end, image.height())
        self.assertLess(self.brightest(tail) + 30, self.brightest(head))

    def test_a_pinned_device_takes_no_room_from_the_curve(self):
        """The grey « · device» is cut if it doesn't fit: the name column is
        as wide as without pins, and the curve keeps that room."""
        every = tuple(s.key for s in self.snapshot.sensors)[:100]
        bare = self.tree(self.window(sensor_pinned=()))
        pinned = self.tree(self.window(sensor_pinned=every))
        self.assertEqual(pinned.columnWidth(0), bare.columnWidth(0))

    def test_saved_widths_leave_the_curve_inside_the_table(self):
        """Widths saved in a wider window carry the curve's too: applied at
        1280 they pushed its end past the table's, and its last point was
        cut. The curve takes what the other columns leave, with its margin,
        however it was saved."""
        saved = (309, 125, 87, 87, 88, 328)
        window = self.window(size=(1280, 800), sensor_columns=saved)
        tree = self.tree(window)
        column = tree.TREND_COLUMN

        def margin() -> int:
            return (tree.viewport().width() - tree.columnViewportPosition(column)
                    - tree.columnWidth(column))

        # Applied again with the table up, as on a rebuild.
        tree.set_column_widths(saved)
        self.assertEqual(margin(), tree.TREND_MARGIN)
        # A figure that doesn't fit widens its column: the curve gives it back.
        tree._ensanchar_para(1, "8888.8 MHz")
        self.assertEqual(margin(), tree.TREND_MARGIN)

    def test_a_device_is_a_band_across_the_table(self):
        """Its row is painted to the end, the curve's column too."""
        from silux.ui import theme
        tree = self.tree(self.window())
        device = tree.topLevelItem(1)
        image = self.cell_image(tree, device, tree.TREND_COLUMN)
        centre = image.pixelColor(image.width() // 2, image.height() // 2)
        self.assertEqual(centre.name(), theme.DARK.q("surface_alt").name())


class TestCurvesButton(OnSensores):
    """«Curvas» hides every curve, and the window keeps the choice."""

    def test_it_hides_the_curves_and_keeps_it(self):
        window = self.window()
        page = window.monitor_page
        self.assertTrue(page.curves_button.isChecked())
        page.curves_button.click()
        self.app.processEvents()
        self.assertTrue(self.tree(window).isColumnHidden(self.tree(window).TREND_COLUMN))
        self.assertFalse(window.prefs.sensor_curves)

    def test_a_window_opens_as_it_was_left(self):
        window = self.window(sensor_curves=False)
        tree = self.tree(window)
        self.assertFalse(window.monitor_page.curves_button.isChecked())
        self.assertTrue(tree.isColumnHidden(tree.TREND_COLUMN))

    def test_hidden_they_are_not_drawn(self):
        from unittest import mock

        from PySide6.QtGui import QPainter
        window = self.window(sensor_curves=False)
        traced = []
        draw_path = QPainter.drawPath

        def counted(painter, *args):
            traced.append(args)
            return draw_path(painter, *args)

        with mock.patch.object(QPainter, "drawPath", counted):
            window._on_sample(dataclasses.replace(self.snapshot))
            self.tree(window).viewport().grab()
            self.app.processEvents()
        self.assertEqual(traced, [])


if __name__ == "__main__":
    unittest.main()
