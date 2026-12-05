"""Every action that deletes asks with Silux's own dialog: what it does in
bold, what that means under it, a warning icon, and buttons that say what
they do, Cancel being the default and what Esc does. The same buttons as
the dialog after an update."""

import unittest
from unittest import mock

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QMessageBox

from silux.i18n import _
from silux.ui import dialogs, widgets
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

CONFIRM = "silux.ui.dialogs.confirm"


class TestTheDialog(unittest.TestCase):

    def setUp(self):
        qt.app()
        self.dialog = dialogs.ConfirmDialog("¿Borrar <todo>?", "Se pierde & no vuelve.", "Borrar")
        self.addCleanup(self.dialog.deleteLater)

    def test_what_it_says(self):
        self.assertEqual(self.dialog.icon(), QMessageBox.Icon.Warning)
        self.assertEqual(self.dialog.text(), "<b>¿Borrar &lt;todo&gt;?</b>")
        self.assertEqual(self.dialog.informativeText(), "Se pierde &amp; no vuelve.")
        self.assertEqual(self.dialog.action.text(), "Borrar")
        self.assertEqual(self.dialog.cancel.text(), _("confirm.cancel"))

    def test_silux_buttons_as_after_an_update(self):
        self.assertIsInstance(self.dialog.action, widgets.Button)
        self.assertIsInstance(self.dialog.cancel, widgets.Button)

    def test_cancel_is_the_default_and_esc(self):
        self.assertIs(self.dialog.defaultButton(), self.dialog.cancel)
        self.assertIs(self.dialog.escapeButton(), self.dialog.cancel)

    def test_esc_does_not_confirm(self):
        self.dialog.show()
        QTest.keyClick(self.dialog, Qt.Key.Key_Escape)
        self.assertFalse(self.dialog.confirmed())

    def test_the_action_confirms(self):
        self.dialog.show()
        self.dialog.action.click()
        self.assertTrue(self.dialog.confirmed())


class TestEachActionAsks(unittest.TestCase):

    def _window(self):
        qt.app()
        return pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d"))

    def test_clearing_the_memory_tests(self):
        with self._window() as window:
            window.select_section("Rendimiento")
            page = window.stack.currentWidget()
            page.select_tab("memory")
            button = next(b for b in page.findChildren(QAbstractButton)
                          if b.text() == _("bench.button.clear"))
            for answer in (False, True):
                with self.subTest(answer=answer), \
                        mock.patch(CONFIRM, return_value=answer) as asked, \
                        mock.patch("silux.memtest.clear_history") as cleared:
                    button.click()
                    self.assertEqual(asked.call_args[0][1:], (
                        _("memtest.dialog.clear"), _("memtest.dialog.clear.text"),
                        _("memtest.dialog.clear.do")))
                    self.assertEqual(cleared.called, answer)

    def test_removing_the_helper(self):
        class Asked(Exception):
            """Past the question: stop before anything runs as root."""

        with self._window() as window:
            for answer in (False, True):
                with self.subTest(answer=answer), \
                        mock.patch(CONFIRM, return_value=answer) as asked, \
                        mock.patch.object(window, "_orden_de_desinstalacion",
                                          side_effect=Asked) as command:
                    try:
                        window._quitar_ayudante()
                    except Asked:
                        pass
                    self.assertEqual(asked.call_args[0][1:], (
                        _("settings.perm.remove.confirm"), _("settings.perm.remove.ask"),
                        _("settings.perm.remove.do")))
                    self.assertEqual(command.called, answer)


if __name__ == "__main__":
    unittest.main()
