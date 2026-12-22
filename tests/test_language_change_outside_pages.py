"""A new language reaches what isn't on a page: the status bar and the sidebar.

The pages are built anew with it; the status bar is built once, and «Copy as
text» stayed in the language the window was opened in.
"""

import dataclasses
import unittest

from PySide6.QtWidgets import QAbstractButton, QLabel

from silux import i18n
from silux.settings import Preferences
from silux.ui.app import MainWindow
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def outside_the_pages(window) -> list[tuple]:
    """What each label and button outside the pages says, with its tooltip."""
    said = []
    for widget in window.findChildren(QLabel) + window.findChildren(QAbstractButton):
        if window.stack.isAncestorOf(widget) or not widget.isVisibleTo(window):
            continue
        said.append((widget.text(), widget.toolTip()))
    said += [(window.nav.item(row).text(), "") for row in range(window.nav.count())]
    return sorted(said)


class TestOutsideThePages(unittest.TestCase):

    def test_as_in_a_window_opened_in_that_language(self):
        self.addCleanup(i18n.set_language, i18n.current())
        app = qt.app()
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        for first, second in (("es", "en"), ("en", "es")):
            with self.subTest(change=f"{first} → {second}"):
                said = []
                for opened in (second, first):
                    i18n.set_language(opened)
                    window = MainWindow(Preferences(language=opened).normalized())
                    window.show()
                    window._on_sample(snapshot)
                    if opened != second:
                        window._on_preferences(dataclasses.replace(
                            window.prefs, language=second))
                        window._on_sample(snapshot)
                    app.processEvents()
                    said.append(outside_the_pages(window))
                    qt.close_and_delete(window)
                self.assertTrue(said[0])
                self.assertEqual(said[1], said[0])


if __name__ == "__main__":
    unittest.main()
