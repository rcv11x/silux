"""A page copied as text, to paste in a forum or a chat (A1).

What a help thread asks for first is «paste your data»: a screenshot can't
be searched or quoted, and the whole report is too much. «Copiar como
texto», in the status bar (and Ctrl+Shift+C), copies the page in sight as
the report writes it: always anonymous, whatever the window shows.
"""

import unittest

from PySide6.QtWidgets import QApplication

from silux.i18n import _
from silux.ui.app import SECTIONS
from silux.ui.full_report import FUERA
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_privacidad import SECRETOS, _foto


class TestAPageAsText(unittest.TestCase):

    def test_nothing_that_identifies_anyone_leaves(self):
        # A snapshot with the machine's name, the user's folder, the
        # addresses and serial numbers: none reaches the text of any page.
        qt.app()
        with pantalla.Ventana(_foto()) as window:
            for key, _active in SECTIONS:
                if key in FUERA:
                    continue
                with self.subTest(page=key):
                    self.assertTrue(window.select_section(_(key)))
                    text = window.page_as_text()
                    self.assertTrue(text)
                    for secret in SECRETOS:
                        self.assertNotIn(secret, text)

    def test_it_is_the_page_in_sight_and_reaches_the_clipboard(self):
        app = qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            window.select_section("CPU")
            window.copy_page_as_text()
            copied = QApplication.clipboard().text()
            self.assertIn(f"## {_('nav.cpu')}", copied)
            self.assertNotIn(f"## {_('nav.memory')}", copied)
            app.processEvents()

    def test_settings_has_nothing_to_copy(self):
        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            window.select_section(_("nav.settings"))
            self.assertIsNone(window.page_as_text())
            self.assertFalse(window._copy_page_button.isVisibleTo(window))


if __name__ == "__main__":
    unittest.main()
