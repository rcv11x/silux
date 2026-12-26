"""Sensors' titles and buttons have the room of the letter they are drawn with.

At 900 × 680 with a wide letter, «Average» lost part of its A and «Curves»
its edges: the columns were measured with the desktop's size and the button
without the semibold it has while it is on, neither of which its font says.
"""

import unittest

from silux import i18n
from silux.i18n import _
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtGui import QFont, QFontMetrics
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "no PySide6")
class TestSensorsHeader(unittest.TestCase):

    def _window(self, letter):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.app import MainWindow

        app = qt.app()
        self.addCleanup(qt.reset_theme)
        theme.apply(app, "dark", "comfortable", letter)
        window = MainWindow(Preferences().normalized())
        window.resize(900, 680)
        window.show()
        window.select_section("sensors")
        window._on_sample(shared_snapshot(EQUIPOS / "5800x3d"))
        app.processEvents()
        return window

    def test_each_title_and_the_curves_button_fit(self):
        from silux.ui import theme

        for letter in ("normal", "grande"):
            for language in ("es", "en"):
                with self.subTest(letter=letter, language=language), i18n.speaking(language):
                    window = self._window(letter)
                    page = window.monitor_page
                    metrics = QFontMetrics(theme.ui_font(theme.METRICS.base_pt, QFont.Weight.Medium))
                    margins = 2 * theme.RELLENO_DE_CELDA + theme.ITEM_TEXT_MARGIN
                    for column, name in enumerate(page.tree.COLUMNS):
                        if name and not page.tree.isColumnHidden(column):
                            self.assertGreaterEqual(
                                page.tree.columnWidth(column),
                                metrics.horizontalAdvance(_(name)) + margins, _(name))
                    button = page.curves_button
                    self.assertTrue(button.isChecked())
                    bold = QFont(button.font())
                    bold.setWeight(QFont.Weight.DemiBold)
                    room = button.width() - button._size_for([""]).width()
                    self.assertGreaterEqual(room, QFontMetrics(bold).horizontalAdvance(button.text()))
                    qt.close_and_delete(window)

    def test_turning_a_button_on_doesnt_change_its_width(self):
        from silux.ui.widgets import Button

        qt.app()
        # Long enough not to be at a push button's least width.
        button = Button("Las curvas del último minuto")
        self.addCleanup(button.deleteLater)
        plain = button.sizeHint().width()
        button.setCheckable(True)
        off = button.sizeHint().width()
        button.setChecked(True)
        self.assertEqual(button.sizeHint().width(), off)
        self.assertGreater(off, plain)


if __name__ == "__main__":
    unittest.main()
