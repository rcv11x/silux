"""A card's chart is read anywhere over the card, by the pointer's
horizontal position: over its figure and its name too, not only over the
thin strip of the curve."""

import unittest

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from silux import render
from silux.charts import Series
from silux.ui import theme
from tests import qt

SERIES = Series("cpu/usage", "%")
VALUES = [10.0, 30.0, 90.0, 40.0, 20.0, 60.0]


def move_over(widget, x_global: float, y_local: float) -> None:
    """The pointer over `widget`, at global `x_global`, as Qt sends it."""
    local = QPointF(widget.mapFromGlobal(QPointF(x_global, 0)).x(), y_local)
    QApplication.sendEvent(widget, QMouseEvent(
        QEvent.Type.MouseMove, local, widget.mapToGlobal(local), Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))


class TestReadAcrossTheCard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        theme.apply(cls.app, "dark", "normal")
        cls.palette = theme.palette_for(cls.app, "dark")

    def filled(self, chart) -> None:
        chart.set_formatter(render.percent, interval_s=1.0)
        for value in VALUES:
            chart.add(SERIES, value)

    def stat_tile(self):
        from silux.ui.widgets import StatTile

        tile = StatTile("Uso", "%", self.palette)
        self.addCleanup(tile.deleteLater)
        self.filled(tile.chart)
        tile.resize(320, 220)
        tile.show()
        self.app.processEvents()
        return tile, tile.chart, tile.caption

    def home_card(self):
        from PySide6.QtWidgets import QLabel

        from silux.ui.pages.home import _TarjetaResumen

        card = _TarjetaResumen("Procesador", "cpu", self.palette)
        self.addCleanup(card.deleteLater)
        self.filled(card.grafica)
        card.resize(320, 260)
        card.show()
        self.app.processEvents()
        return card, card.grafica, card.findChildren(QLabel)[0]

    def test_over_the_card_s_words_the_curve_is_read_at_that_x(self):
        for build in (self.stat_tile, self.home_card):
            card, chart, label = build()
            index = len(VALUES) - 2
            origin, step = chart._geometria()
            x = chart.mapToGlobal(QPointF(origin + index * step, 0)).x()
            with self.subTest(card=type(card).__name__):
                QApplication.sendEvent(card, QEvent(QEvent.Type.Enter))
                self.assertIsNone(chart._hover)
                # Over a label of the card, far above the curve.
                move_over(label, x, 2)
                self.assertEqual(chart._hover, index)
                # Over the card itself, left of where the curve has points.
                move_over(card, chart.mapToGlobal(QPointF(-40, 0)).x(), 2)
                self.assertIsNone(chart._hover)
                move_over(card, x, 2)
                self.assertEqual(chart._hover, index)
                QApplication.sendEvent(card, QEvent(QEvent.Type.Leave))
                self.assertIsNone(chart._hover)
                # Out of the card, moves elsewhere don't read it.
                move_over(label, x, 2)
                self.assertIsNone(chart._hover)


if __name__ == "__main__":
    unittest.main()
