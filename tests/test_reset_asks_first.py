"""«Restablecer valores por defecto» asks before it undoes every setting, as
anything that deletes. Cancelling leaves everything as it was."""

import unittest
from unittest import mock

from PySide6.QtWidgets import QAbstractButton, QMessageBox

from silux.i18n import _
from silux.settings import Preferences
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

QUESTION = "PySide6.QtWidgets.QMessageBox.question"


class TestResetAsksFirst(unittest.TestCase):

    def _press_reset(self, answer):
        """Press the button on the real page, answering `answer`: what was
        asked and what the page said changed."""
        qt.app()
        emitted = []
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            window.select_section("Ajustes")
            page = window.settings_page
            page.changed.connect(emitted.append)
            button = next(b for b in page.findChildren(QAbstractButton)
                          if b.text() == _("settings.reset.button"))
            with mock.patch(QUESTION, return_value=answer) as asked:
                button.click()
        return asked, emitted

    def test_it_asks_first_with_cancel_as_the_default(self):
        asked, _emitted = self._press_reset(QMessageBox.StandardButton.Cancel)
        asked.assert_called_once()
        self.assertEqual(asked.call_args[0][2], _("settings.reset.ask"))
        self.assertEqual(asked.call_args[0][4], QMessageBox.StandardButton.Cancel)

    def test_cancelling_changes_nothing(self):
        _asked, emitted = self._press_reset(QMessageBox.StandardButton.Cancel)
        self.assertEqual(emitted, [])

    def test_yes_goes_back_to_the_defaults_but_the_window_size(self):
        _asked, emitted = self._press_reset(QMessageBox.StandardButton.Yes)
        self.assertEqual(len(emitted), 1)
        defaults = Preferences()
        self.assertEqual((emitted[0].theme, emitted[0].accent, emitted[0].font_scale),
                         (defaults.theme, defaults.accent, defaults.font_scale))


if __name__ == "__main__":
    unittest.main()
