"""Home's row of three cards (Temperatures, Network, Board) goes in three
columns only while every headline fits on one line; else in two, with the
board's card under them across the row. At 1100 px the 245K's
«wlp129s0 · 192.168.1.120» took two lines, and «Memoria 32.0 °C» too.
"""

import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtGui import QFontMetrics

from tests import geometry, qt
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot

WIDTH, HEIGHT = 1100, 1000


def _home(test, snapshot, width=WIDTH):
    from silux.settings import Preferences
    from silux.ui import theme
    from silux.ui.app import MainWindow

    app = qt.app()
    # Widths are measured with the theme's headline letter, at normal size.
    theme.apply(app, "dark", "normal", "normal")
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    environment = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp.name})
    environment.start()
    test.addCleanup(environment.stop)
    window = MainWindow(Preferences(window_width=width, window_height=HEIGHT).normalized())
    window.resize(width, HEIGHT)
    window.show()
    test.addCleanup(window.close)
    window._on_sample(snapshot)
    window._on_sample(snapshot)
    geometry.settle(app)
    return window.home_page


def _one_line(card) -> bool:
    label = card.nombre
    return QFontMetrics(label.font()).size(0, label.text()).width() <= label.width()


class TestEveryDump(unittest.TestCase):
    pass


def _check(self, folder):
    """In more than one column, every headline shown on one line. A card that
    isn't shown (Temperatures in a virtual machine) has no width to fit."""
    home = _home(self, shared_snapshot(folder))
    row = home.tercera
    if row._columns > 1:
        for card in (home.temperaturas, home.red, home.placa):
            if not card.isVisibleTo(row):
                continue
            with self.subTest(card=card.nombre.text()):
                self.assertTrue(_one_line(card), card.nombre.text())


per_dump(TestEveryDump, "third_row", _check)


class TestThe245K(unittest.TestCase):
    def test_two_columns_and_the_board_across(self):
        # Its network's headline asks for 412 px, half the row from here on.
        home = _home(self, shared_snapshot(EQUIPOS / "core-ultra5-245k"), width=1140)
        row = home.tercera
        self.assertEqual(row._columns, 2)
        self.assertTrue(_one_line(home.red))
        self.assertEqual(home.placa.width(), row.width())
        self.assertGreater(home.placa.y(), home.red.y())

    def test_wide_enough_it_goes_back_to_three(self):
        home = _home(self, shared_snapshot(EQUIPOS / "core-ultra5-245k"), width=1600)
        self.assertEqual(home.tercera._columns, 3)
        self.assertEqual(home.red.y(), home.placa.y())


if __name__ == "__main__":
    unittest.main()
