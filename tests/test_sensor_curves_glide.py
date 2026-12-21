"""Sensores' curves: where each is drawn, and that they don't glide.

They lie over the tree's rows, so a frame of gliding repaints every row
under them: with smooth motion they still take each sample's step at once.
The delegate can still place a curve part way (`SparklineDelegate.advance`).
"""

import dataclasses
import unittest
from unittest import mock

from tests import qt


def rows_with_a_curve_in_sight(tree) -> int:
    from PySide6.QtWidgets import QTreeWidgetItemIterator

    from silux.ui.sensortree import ROL_SERIE
    rows = 0
    items = QTreeWidgetItemIterator(tree)
    while items.value():
        item = items.value()
        series = item.data(tree.TREND_COLUMN, ROL_SERIE)
        if series and len(series) >= 2 and \
                tree.visualItemRect(item).intersects(tree.viewport().rect()):
            rows += 1
        items += 1
    return rows


class TestWhileItFills(unittest.TestCase):
    """The first minute: a curve grows from the right at its final step, as
    the charts of Home do, instead of stretching over the cell."""

    def drawn_columns(self, series: tuple, phase: float = 1.0) -> tuple[int, int, int]:
        """The first and last column painted for `series` at `phase` of its
        glide, and the cell's width."""
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QImage, QPainter

        from silux.ui import theme
        from silux.ui.sensortree import SparklineDelegate
        qt.app()
        image = QImage(600, 20, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        curves = SparklineDelegate(theme.DARK)
        curves.advance(phase, 600)
        curves.paint_row(painter, 0, series, curves.placing(QRect(0, 0, 600, 20), 1.0))
        painter.end()
        painted = [x for x in range(600) if any(image.pixelColor(x, y).alpha() for y in range(20))]
        return painted[0], painted[-1], 600

    def test_it_enters_from_the_right_at_its_final_step(self):
        from silux.tracking import HISTORY_LENGTH
        from silux.ui.sensortree import SparklineDelegate
        first, _last, width = self.drawn_columns(tuple([40.0] * 10))
        box = width - SparklineDelegate.MARGEN - 1
        step = box / (HISTORY_LENGTH - 1)
        self.assertAlmostEqual(first, SparklineDelegate.MARGEN + box - 9 * step, delta=2)

    def test_full_it_takes_the_whole_box_as_before(self):
        from silux.tracking import HISTORY_LENGTH
        from silux.ui.sensortree import SparklineDelegate
        first, _last, _width = self.drawn_columns(tuple([40.0] * (HISTORY_LENGTH + 1)))
        self.assertAlmostEqual(first, SparklineDelegate.MARGEN, delta=2)

    def test_it_reaches_the_right_edge_at_every_moment(self):
        """The new point comes in from beyond the edge: no gap opens there
        while the curve glides."""
        from silux.tracking import HISTORY_LENGTH
        series = tuple(40.0 + (n % 5) for n in range(HISTORY_LENGTH + 1))
        for phase in (0.0, 0.3, 0.7, 1.0):
            with self.subTest(phase=phase):
                _first, last, width = self.drawn_columns(series, phase)
                self.assertGreaterEqual(last, width - 3)


class TestItsScale(unittest.TestCase):

    def test_an_extreme_that_goes_leaves_the_curve_where_it_was(self):
        """Fitted to the last decimal, a tenth of a degree out of sight
        moved the whole curve."""
        from silux.ui.sensortree import SparklineDelegate

        series = (44.3, 45.0, 51.8, 47.0, 46.0, 51.2, 44.9)
        self.assertEqual(SparklineDelegate._heights(series),
                         SparklineDelegate._heights(series[3:]))
        low, high = SparklineDelegate._heights(series)
        self.assertTrue(low <= min(series) and high >= max(series))
        self.assertEqual(SparklineDelegate._heights((12.0, 12.0)), (12.0, 12.0))


class TestTheWindow(unittest.TestCase):
    """The whole window, with the 5800X3D's dump and its hundred sensors."""

    @classmethod
    def setUpClass(cls):
        from tests.test_equipos import EQUIPOS, foto
        cls.app = qt.app()
        cls.snapshot = foto(EQUIPOS / "5800x3d")[0]

    def window(self, own_frames: bool = True, size=(1440, 900)):
        """On Sensores after two samples (a curve needs two points). With
        `own_frames` the test moves the frames: the window's timer, on the
        real clock, would slide the curves while the tree settles."""
        from silux.settings import Preferences
        from silux.ui.app import MainWindow
        window = MainWindow(dataclasses.replace(Preferences(), fluid_charts=True).normalized())
        self.addCleanup(window.deleteLater)
        window.resize(*size)
        window.show()
        window.select_section("Sensores")
        self.app.processEvents()
        window._on_sample(self.snapshot)
        window._on_sample(dataclasses.replace(self.snapshot))
        if own_frames:
            window._latido.stop()
            self.settle(window)
        return window

    def settle(self, window):
        """Until the tree stops changing on its own (its columns fit their
        figures a moment after a sample)."""
        last = None
        for _turn in range(20):
            self.app.processEvents()
            now = self.trend_column(window)
            if now == last:
                return
            last = now
        self.fail("the tree kept changing")

    def at_phase(self, window, phase):
        elapsed = round(phase * window._intervalo_real)
        with mock.patch.object(window._desde_la_muestra, "elapsed", return_value=elapsed):
            window._avanzar_graficas()
        self.app.processEvents()

    def trend_column(self, window):
        tree = window.monitor_page.tree
        # The tree over its rows' area: the rows and the curves on top of them.
        image = tree.grab(tree.viewport().geometry()).toImage()
        left = tree.columnViewportPosition(tree.TREND_COLUMN)
        return image.copy(left, 0, tree.columnWidth(tree.TREND_COLUMN), image.height())

    def test_on_sensores_the_timer_stops(self):
        """Sensores' curves don't glide: each frame of it repainted every row
        under them. Only the page's curves ask for frames, so none come."""
        window = self.window(own_frames=False)
        self.at_phase(window, 0.1)
        self.assertFalse(window._latido.isActive())

    def test_the_curves_take_their_step_at_once(self):
        window = self.window()
        at_rest = self.trend_column(window)
        self.at_phase(window, 0.5)
        self.assertEqual(self.trend_column(window), at_rest)

    def test_a_frame_draws_nothing(self):
        from PySide6.QtGui import QPainter
        window = self.window()
        tree = window.monitor_page.tree
        self.trend_column(window)
        traced = []
        draw_path = QPainter.drawPath

        def counted(painter, *args):
            traced.append(args)
            return draw_path(painter, *args)

        self.assertGreater(rows_with_a_curve_in_sight(tree), 10)
        with mock.patch.object(QPainter, "drawPath", counted):
            for frame in range(1, 31):
                self.at_phase(window, frame / 30)
                self.trend_column(window)
        self.assertEqual(traced, [])


if __name__ == "__main__":
    unittest.main()
