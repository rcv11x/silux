"""Sensores' header as it is painted: each figure's title ends where its
figures do, «Último minuto» starts where its full curve does, and the lines
between columns are the header's height, in the accent under the pointer."""

import dataclasses
import unittest

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QColor, QMouseEvent
from PySide6.QtWidgets import QApplication

from tests import qt
from tests.test_equipos import EQUIPOS, foto

# Ink: a pixel this much lighter than the background under it.
INK = 45


def ink_columns(image, x0: int, x1: int, y0: int, y1: int) -> list[int]:
    """The columns between `x0` and `x1` with ink in rows `y0` to `y1`."""
    background = QColor(image.pixel(x0, y0)).lightness()
    found = []
    for x in range(max(0, x0), min(image.width(), x1)):
        if any(QColor(image.pixel(x, y)).lightness() > background + INK
               for y in range(max(0, y0), min(image.height(), y1))):
            found.append(x)
    return found


class TestTheHeader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.app import MainWindow

        cls.app = qt.app()
        theme.apply(cls.app, "dark", "normal")
        snapshot = foto(EQUIPOS / "5800x3d")[0]
        cls.window = MainWindow(dataclasses.replace(Preferences(), fluid_charts=False)
                                .normalized())
        cls.window.resize(1600, 1000)
        cls.window.show()
        cls.window.select_section("Sensores")
        cls.app.processEvents()
        # A full minute of curve.
        for _turn in range(65):
            cls.window._on_sample(dataclasses.replace(snapshot))
        for _turn in range(3):
            cls.app.processEvents()
        cls.tree = cls.window.monitor_page.tree
        cls.palette = theme.palette_for(cls.app, "dark")

    @classmethod
    def tearDownClass(cls):
        cls.window.close()
        cls.window.deleteLater()

    def header_image(self):
        header = self.tree.header()
        return header, header.grab().toImage()

    def rows_image(self):
        """The rows with the curves, which are painted over the tree."""
        return self.tree.grab(self.tree.viewport().geometry()).toImage()

    def sensor_row(self):
        """The first sensor's row, in the viewport."""
        tree = self.tree
        item = next(row for key, row in tree._rows.items()
                    if not key.startswith("::") and row.text(1).strip())
        return item

    def test_each_title_ends_where_its_figures_do(self):
        tree = self.tree
        header, title_image = self.header_image()
        rows = self.rows_image()
        item = self.sensor_row()
        for column in range(1, tree.TREND_COLUMN):
            left = tree.columnViewportPosition(column)
            right = left + tree.columnWidth(column)
            cell = tree.visualItemRect(item)
            title = ink_columns(title_image, left + 2, right - 2, 2, header.height() - 2)
            figure = ink_columns(rows, left + 2, right - 2, cell.top() + 2, cell.bottom() - 2)
            with self.subTest(column=column, title=tree.headerItem().text(column)):
                self.assertTrue(title and figure)
                self.assertLessEqual(abs(title[-1] - figure[-1]), 1, (title[-1], figure[-1]))

    def test_the_last_minute_starts_where_its_full_curve_does(self):
        tree = self.tree
        header, title_image = self.header_image()
        rows = self.rows_image()
        left = tree.columnViewportPosition(tree.TREND_COLUMN)
        right = left + tree.columnWidth(tree.TREND_COLUMN)
        cell = tree.visualItemRect(self.sensor_row())
        title = ink_columns(title_image, left, right, 2, header.height() - 2)
        curve = ink_columns(rows, left, right, cell.top(), cell.bottom())
        self.assertTrue(title and curve)
        self.assertLessEqual(abs(title[0] - curve[0]), 2, (title[0], curve[0]))

    def test_the_lines_between_columns_are_the_header_s_height(self):
        header, image = self.header_image()
        edge = header.sectionViewportPosition(0) + header.sectionSize(0) - 1
        line = self.palette.q("line").name()
        for y in (2, header.height() // 2, header.height() - 3):
            with self.subTest(y=y):
                self.assertEqual(image.pixelColor(edge, y).name(), line)

    def test_under_the_pointer_the_line_is_in_the_accent_with_the_resize_cursor(self):
        header = self.tree.header()
        edge = header.sectionViewportPosition(1) + header.sectionSize(1) - 1
        at = QPointF(edge, header.height() / 2)
        QApplication.sendEvent(header.viewport(), QMouseEvent(
            QEvent.Type.MouseMove, at, header.viewport().mapToGlobal(at),
            Qt.MouseButton.NoButton, Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier))
        self.addCleanup(header.leaveEvent, QEvent(QEvent.Type.Leave))
        image = header.grab().toImage()
        for y in (2, header.height() - 3):
            with self.subTest(y=y):
                self.assertEqual(image.pixelColor(edge, y).name(),
                                 self.palette.q("accent").name())
        self.assertEqual(header.viewport().cursor().shape(), Qt.CursorShape.SplitHCursor)


if __name__ == "__main__":
    unittest.main()
