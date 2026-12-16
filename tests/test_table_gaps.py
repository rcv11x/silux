"""A table a little too wide narrows the air between its columns, then
breaks its widest titles between words, before it hides anything behind a
scroll bar; and takes it all back when there is room."""

import unittest

from tests.qt import app


class TestTheGapsGiveWayFirst(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from silux.ui import theme

        cls.app = app()
        theme.apply(cls.app, "dark", "normal")

    def table(self):
        from silux.ui.widgets import Table

        table = Table(["Fecha", "Uno", "Dos", "Tres", "Cuatro"],
                      numeric=(False, True, True, True, True))
        self.addCleanup(table.deleteLater)
        table.set_rows([["25/11/2026 10:41", "6 592", "3 946", "63.3", "62.9 °C"]])
        table.show()
        return table

    def settle(self, table, width: int) -> None:
        table.resize(width, 200)
        for _turn in range(4):
            self.app.processEvents()

    def test_a_few_pixels_short_and_nothing_is_hidden(self):
        from silux.ui import theme
        from silux.ui.widgets import Table

        table = self.table()
        self.settle(table, 2000)
        wide = theme.METRICS.grid_hspace
        self.assertEqual(table._grid.horizontalSpacing(), wide)
        needed = sum(max(width, table._ancho_de_cabecera(column))
                     for column, width in enumerate(table._anchos))
        # Room for the columns and the narrowest gaps, not for the usual ones.
        self.settle(table, needed + 4 * Table.MIN_COLUMN_GAP + 4)
        self.assertEqual(table.horizontalScrollBar().maximum(), 0)
        self.assertLess(table._grid.horizontalSpacing(), wide)
        self.assertGreaterEqual(table._grid.horizontalSpacing(), Table.MIN_COLUMN_GAP)
        self.settle(table, 2000)
        self.assertEqual(table._grid.horizontalSpacing(), wide)


class TestTitlesBreakOnlyWhenNeeded(unittest.TestCase):
    """«OF / THE MAXIMUM»: a title broken where it didn't need to be, and
    one that widened the table past the window."""

    @classmethod
    def setUpClass(cls):
        from silux.ui import theme

        cls.app = app()
        theme.apply(cls.app, "dark", "normal")

    def test_one_line_with_room_and_whole_words_without(self):
        from silux.ui.widgets import Table

        table = Table(["Fecha", "Lectura, todos los hilos", "Del máximo de tu memoria", "RAM"],
                      numeric=(False, True, True, True))
        self.addCleanup(table.deleteLater)
        table.set_rows([["25/11/2026 10:41", "33.2 GB/s", "78 %", "64.9 ns"]])
        table.show()
        title = table._grid.itemAtPosition(0, 1).widget()
        line = title.fontMetrics().height()
        cell = table._cells[0][1]
        # And back: a title once broken came back to one line no more.
        for width, broken in ((2000, False), (360, True), (2000, False)):
            with self.subTest(width=width):
                table.resize(width, 300)
                for _turn in range(4):
                    self.app.processEvents()
                self.assertEqual(table.horizontalScrollBar().maximum(), 0)
                lines = round(title.height() / line)
                self.assertEqual(lines > 1, broken, lines)
                # The table grows with its titles: the row stays in view.
                bottom = cell.mapTo(table.viewport(), cell.rect().bottomLeft()).y()
                self.assertLessEqual(bottom, table.viewport().height())
                words = title.text().split()
                self.assertGreaterEqual(title.width(),
                                        max(title.fontMetrics().horizontalAdvance(w) for w in words))


class TestATitleIsMeasuredAsItIsLaidOut(unittest.TestCase):
    """«SEQUENTIAL, HEAVY» measured 133.5 px by its advance and 134.5 laid
    out, with the titles' letter spacing: its column got 134 px, and the
    title broke into a third line."""

    @classmethod
    def setUpClass(cls):
        from silux.ui import theme

        cls.app = app()
        theme.apply(cls.app, "dark", "normal")

    def test_each_piece_as_wide_as_qt_lays_it_out(self):
        import math

        from PySide6.QtGui import QTextLayout

        from silux.ui.widgets import Table

        table = Table(["Date", "Sequential, heavy load (write)", "Random, everyday use (read)"],
                      numeric=(False, True, True))
        self.addCleanup(table.deleteLater)
        table.set_rows([["25/11/2026 10:41", "3 946", "63.3"]])
        table.show()
        self.app.processEvents()
        for column in (1, 2):
            title = table._grid.itemAtPosition(0, column).widget()
            with self.subTest(title=title.text()):
                laid_out = 0.0
                for piece in table._two_lines(title.text()):
                    layout = QTextLayout(piece, title.font())
                    layout.beginLayout()
                    line = layout.createLine()
                    line.setLineWidth(10_000)
                    layout.endLayout()
                    laid_out = max(laid_out, line.naturalTextWidth())
                self.assertGreaterEqual(table._title_width(column, table._two_lines),
                                        math.ceil(laid_out))


if __name__ == "__main__":
    unittest.main()
