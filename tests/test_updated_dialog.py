"""After an update, a dialog that says what happened and asks to restart:
Silux's icon, not the question mark, and «Reiniciar ahora» and «Más
tarde», not Qt's «Yes / No»."""

import unittest
from unittest import mock

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheDialog(unittest.TestCase):

    def setUp(self):
        from silux import i18n
        from tests import qt

        qt.app()
        self.addCleanup(i18n.set_language, i18n.current())

    def _dialog(self, language):
        from silux import i18n
        from silux.ui.app import application_icon
        from silux.ui.dialogs import UpdatedDialog

        i18n.set_language(language)
        dialog = UpdatedDialog("2026.12.7", application_icon())
        self.addCleanup(dialog.deleteLater)
        return dialog

    def test_in_spanish(self):
        dialog = self._dialog("es")
        self.assertEqual(dialog.windowTitle(), "Silux actualizado")
        self.assertEqual(dialog.text(), "Silux se ha actualizado a la 2026.12.7. Reinicia la "
                                        "aplicación para usar la versión nueva.")
        self.assertEqual([b.text() for b in dialog.buttons()], ["Reiniciar ahora", "Más tarde"])

    def test_in_english(self):
        dialog = self._dialog("en")
        self.assertEqual(dialog.windowTitle(), "Silux updated")
        self.assertEqual(dialog.text(), "Silux has been updated to 2026.12.7. Restart it to "
                                        "use the new version.")
        self.assertEqual([b.text() for b in dialog.buttons()], ["Restart now", "Later"])

    def test_silux_s_icon_and_restart_by_default(self):
        from PySide6.QtWidgets import QMessageBox

        dialog = self._dialog("es")
        self.assertEqual(dialog.icon(), QMessageBox.Icon.NoIcon)
        self.assertFalse(dialog.iconPixmap().isNull())
        self.assertIs(dialog.defaultButton(), dialog.restart)
        self.assertIs(dialog.escapeButton(), dialog.later)


@unittest.skipIf(QApplication is None, "no PySide6")
class TestAfterInstalling(unittest.TestCase):
    """Only «Reiniciar ahora» starts the new copy."""

    def _installed(self, clicked):
        from silux import updates
        from silux.ui import app as app_module
        from silux.ui.dialogs import UpdatedDialog
        from tests import pantalla, qt
        from tests.test_equipos import EQUIPOS, shared_snapshot

        def answered(dialog):
            setattr(dialog, "clickedButton", lambda: getattr(dialog, clicked))
            return 0

        release = updates.Release((2026, 12, 7), "2026.12.7", "https://example.org", {})
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window, \
                mock.patch.object(UpdatedDialog, "exec", answered), \
                mock.patch.object(updates, "replaceable_path",
                                  return_value="/tmp/silux.AppImage"), \
                mock.patch.object(updates, "why_not_starting", return_value=None), \
                mock.patch.object(app_module.os, "execve") as execve:
            window._version_nueva = release
            window._instalar_version = lambda _release, path: path
            window._actualizar()
            # The download, and then whether the new copy starts.
            for _task in range(2):
                window._tarea_de_red.wait(5000)
                qt.app().processEvents()
        return execve

    def test_restart_now(self):
        self.assertTrue(self._installed("restart").called)

    def test_later(self):
        self.assertFalse(self._installed("later").called)


if __name__ == "__main__":
    unittest.main()
