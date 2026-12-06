"""No window of Silux depends on the window manager giving it the size it
asks for.

A tester on Debian 13 with sway saw the welcome as an empty strip, only its
title bar, and being modal it let him touch nothing: it set its width as its
minimum, and not its height. A tiling window manager can give a window less
than it asks (here, a rule); the minimum is what it can't take away. And Esc
always closes a dialog."""

import unittest

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from silux.settings import Preferences
from silux.ui import theme
from tests import qt

# What a window manager's rule gave the welcome in a headless sway: 30 px.
STRIP = 30


def _settle():
    for _turn in range(4):
        QApplication.processEvents()


def _welcome(page: int):
    from silux.ui.welcome import WelcomeDialog

    app = qt.app()
    return WelcomeDialog(Preferences().normalized(), theme.palette_for(app, "dark"), page=page)


def _text_windows():
    from silux.ui.pages.settings import _DialogoDeAvisos
    from silux.ui.report_preview import ReportPreviewDialog

    app = qt.app()
    return {"avisos": _DialogoDeAvisos(theme.palette_for(app, "dark")),
            "report": ReportPreviewDialog(None)}


class TestTheWelcome(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        theme.apply(qt.app(), "dark", "normal")

    def test_given_a_strip_it_keeps_what_each_screen_needs(self):
        for page in (0, 1, 2):
            with self.subTest(page=page):
                dialog = _welcome(page)
                self.addCleanup(dialog.deleteLater)
                dialog.show()
                _settle()
                needed = dialog.layout().totalHeightForWidth(dialog.width())
                dialog.resize(dialog.width(), STRIP)
                _settle()
                self.assertGreaterEqual(dialog.height(), needed)
                dialog.close()

    def test_esc_closes_it(self):
        dialog = _welcome(0)
        self.addCleanup(dialog.deleteLater)
        dialog.show()
        _settle()
        QTest.keyClick(dialog, Qt.Key.Key_Escape)
        self.assertFalse(dialog.isVisible())


class TestTheTextWindows(unittest.TestCase):
    """The notices of Settings and the report's preview scroll what they
    hold, but a strip shows none of it."""

    @classmethod
    def setUpClass(cls):
        theme.apply(qt.app(), "dark", "normal")

    def test_given_a_strip_they_keep_some_lines(self):
        for name, window in _text_windows().items():
            with self.subTest(window=name):
                self.addCleanup(window.deleteLater)
                window.show()
                _settle()
                window.resize(STRIP, STRIP)
                _settle()
                lines = QFontMetrics(window.font()).lineSpacing()
                self.assertGreaterEqual(window.height(), 10 * lines)
                self.assertGreater(window.width(), 20 * lines)
                window.close()

    def test_esc_closes_them(self):
        for name, window in _text_windows().items():
            with self.subTest(window=name):
                self.addCleanup(window.deleteLater)
                window.show()
                _settle()
                QTest.keyClick(window, Qt.Key.Key_Escape)
                self.assertFalse(window.isVisible())


if __name__ == "__main__":
    unittest.main()
