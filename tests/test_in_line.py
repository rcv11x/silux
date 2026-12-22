"""What is in a row or a column of a page is in line.

Seen on dumped machines side by side: in CPU, Graphics, Storage and Network
the chart of a tile without a line under its name went higher than its
neighbours'; a folded line started 10 px to the left of the sections on one
page and 8 to the right on another, and Memory's note about the modules, 10
to the left.
"""

import unittest

from tests import geometry, pantalla, qt
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot

PAGES = ("CPU", "Memoria", "Gráficos", "Almacenamiento", "Red", "Batería", "Sistema",
         "Placa base", "Cachés", "Dispositivos")


def _left(widget, page) -> int:
    return widget.mapTo(page, widget.contentsRect().topLeft()).x()


class TestInLine(unittest.TestCase):
    pass


def _check(self, folder):
    from PySide6.QtWidgets import QLabel

    from silux.ui import theme
    from silux.ui.widgets import Card, Plegable, StatTile

    app = qt.app()
    self.addCleanup(qt.reset_theme)
    theme.apply(app, "dark", "normal")
    with pantalla.Ventana(shared_snapshot(folder)) as window:
        window.resize(1366, 768)
        for section in PAGES:
            if not window.select_section(section):
                continue
            geometry.settle(app, 6)
            page = window.stack.currentWidget().widget()
            with self.subTest(section=section):
                rows = {}
                for tile in page.findChildren(StatTile):
                    if tile.isVisible() and tile.chart.isVisible():
                        top = tile.mapTo(page, tile.rect().topLeft()).y()
                        foot = tile.chart.mapTo(page, tile.chart.rect().bottomLeft()).y()
                        rows.setdefault((id(tile.parentWidget()), top), set()).add(foot)
                for feet in rows.values():
                    self.assertEqual(len(feet), 1, feet)

                # Where the first column of the page's sections starts.
                # With its icon, the title begins there.
                titles = [_left(card.kind_mark if card.kind_mark is not None
                                and card.kind_mark.isVisible() else card._title_label, page)
                          for card in page.findChildren(Card)
                          if card._title_label is not None and card.isVisible()
                          and not card.property("keepcard")]
                if not titles:
                    continue
                column = min(titles)
                for fold in page.findChildren(Plegable):
                    if fold.isVisible() and _left(fold, page) < column + 100:
                        self.assertEqual(_left(fold.boton, page), column, fold.boton.text())
                for label in page.findChildren(QLabel):
                    # A paragraph of the page itself, in no card.
                    if (label.isVisible() and label.wordWrap() and label.text()
                            and label.parentWidget() is page):
                        self.assertEqual(_left(label, page), column, label.text()[:40])


per_dump(TestInLine, "page", _check)


class TestASingleDrive(unittest.TestCase):
    def test_its_name_and_not_the_sum_of_one(self):
        snapshot = shared_snapshot(EQUIPOS / "i5-12450h")
        self.assertEqual(len(snapshot.disks), 1)
        qt.app()
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Almacenamiento")
            self.assertEqual(window.storage_page.tile_read.detail.full_text(),
                             snapshot.disks[0].name)


if __name__ == "__main__":
    unittest.main()
