"""«Uninstall Silux…»: what goes, what stays, and that closing doesn't write
again what was removed. Everything happens in a temporary HOME: none of
these tests touches the real one."""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import desktop, history, settings, uninstall
from silux.i18n import _
from tests import qt


class _InATemporaryHome(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = pathlib.Path(tmp.name)
        patch = mock.patch.dict(os.environ, {
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_DATA_HOME": str(self.home / ".local" / "share"),
            "XDG_CACHE_HOME": str(self.home / ".cache"),
            "XDG_RUNTIME_DIR": str(self.home / "run"),
        })
        patch.start()
        self.addCleanup(patch.stop)
        which = mock.patch.object(desktop.shutil, "which", return_value=None)
        which.start()
        self.addCleanup(which.stop)

    def _file(self, *parts) -> pathlib.Path:
        path = self.home.joinpath(*parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
        return path


class TestRemoving(_InATemporaryHome):

    def _everything(self):
        self.mine = [
            self._file(".config", "silux", "settings.json"),
            self._file(".local", "share", "silux", "informes", "report.md"),
            self._file(".cache", "silux", "send", "report.md"),
            self._file("run", "silux-icons", "check.png"),
            self._file("run", "silux-chips.lock"),
        ]
        self.shortcut = self._file(".local", "share", "applications", "silux-dev.desktop")
        self.appimage = self._file("AppImages", "silux-x86_64.AppImage")
        self.theirs = [self._file("report-silux.md"),
                       self._file(".config", "other", "settings.json")]
        self.trashed = []

    def _remove(self, **choices):
        return uninstall.remove(uninstall.Choices(**choices), trash=self.trashed.append)

    def test_all_ticked_leaves_nothing_of_silux(self):
        self._everything()
        failed = self._remove(shortcuts=True, program=self.appimage, data=True)
        self.assertEqual(failed, [])
        self.assertEqual([p for p in self.mine if p.exists()], [])
        self.assertFalse(self.shortcut.exists())
        self.assertEqual(self.trashed, [self.appimage])
        for path in self.theirs:
            self.assertTrue(path.exists(), path)
        self.assertTrue(self.appimage.parent.is_dir())
        self.assertFalse(settings.config_dir().exists())
        self.assertFalse(history.data_dir().exists())

    def test_only_what_is_ticked(self):
        self._everything()
        self._remove(shortcuts=True)
        self.assertEqual([p for p in self.mine if not p.exists()], [])
        self.assertFalse(self.shortcut.exists())
        self.assertEqual(self.trashed, [])

    def test_a_linked_folder_is_unlinked_not_emptied(self):
        kept = self._file("dotfiles", "silux", "settings.json")
        (self.home / ".config").mkdir()
        (self.home / ".config" / "silux").symlink_to(kept.parent)
        self.assertEqual(uninstall.remove(uninstall.Choices(data=True)), [])
        self.assertFalse(os.path.lexists(self.home / ".config" / "silux"))
        self.assertTrue(kept.exists())

    def test_what_fails_is_said_and_the_rest_goes_on(self):
        self._everything()

        def refuse(_path):
            raise OSError("no trash here")

        failed = uninstall.remove(
            uninstall.Choices(program=self.appimage, data=True), trash=refuse)
        self.assertEqual(failed, ["program"])
        self.assertEqual([p for p in self.mine if p.exists()], [])

    def test_the_appimage_goes_to_the_trash(self):
        qt.app()
        appimage = self._file("AppImages", "silux-x86_64.AppImage")
        self.assertEqual(uninstall.remove(uninstall.Choices(program=appimage)), [])
        self.assertFalse(appimage.exists())
        trashed = list((self.home / ".local" / "share" / "Trash" / "files").iterdir())
        self.assertEqual([p.name for p in trashed], [appimage.name])


class TestTheDialog(_InATemporaryHome):

    def _dialog(self, **options):
        from silux.ui import dialogs

        qt.app()
        dialog = dialogs.UninstallDialog(**options)
        self.addCleanup(dialog.deleteLater)
        return dialog

    def test_as_designed(self):
        dialog = self._dialog(program=pathlib.Path("/a/b/silux-x86_64.AppImage"))
        self.assertTrue(dialog.shortcuts_box.isChecked())
        self.assertTrue(dialog.program_box.isChecked())
        self.assertFalse(dialog.data_box.isChecked())
        self.assertIsNone(dialog.helper_box)
        self.assertEqual(dialog.program_path.text().replace("\u200b", ""),
                         "/a/b/silux-x86_64.AppImage")
        self.assertIs(dialog.cancel.isDefault(), True)

    def test_without_an_appimage_the_program_is_not_offered(self):
        dialog = self._dialog()
        self.assertIsNone(dialog.program_box)
        self.assertIsNone(dialog.choices().program)

    def test_the_helper_has_its_box(self):
        dialog = self._dialog(helper=True)
        self.assertTrue(dialog.helper_box.isChecked())
        self.assertTrue(dialog.choices().helper)

    def test_it_cant_be_maximized(self):
        # A fixed size is what takes the button away on every desktop.
        dialog = self._dialog()
        dialog.show()
        self.assertEqual(dialog.minimumSize(), dialog.maximumSize())

    def test_nothing_ticked_nothing_to_do(self):
        dialog = self._dialog()
        dialog.shortcuts_box.setChecked(False)
        self.assertFalse(dialog.action.isEnabled())
        dialog.data_box.setChecked(True)
        self.assertTrue(dialog.action.isEnabled())


class TestTheWindow(_InATemporaryHome):

    def _window(self):
        from tests import pantalla
        from tests.test_equipos import EQUIPOS, shared_snapshot

        qt.app()
        window = pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d"))
        opened = window.__enter__()
        self.addCleanup(window.__exit__, None, None, None)
        return opened

    def _asked(self, window, choices):
        """«Uninstall Silux…» pressed and accepted with `choices`."""
        from silux.ui import dialogs

        with mock.patch.object(dialogs.UninstallDialog, "exec",
                               return_value=dialogs.QDialog.DialogCode.Accepted), \
             mock.patch.object(dialogs.UninstallDialog, "choices", return_value=choices):
            window.settings_page.uninstall_button.click()

    def test_the_button_has_its_own_section(self):
        from silux.ui.widgets import Card

        window = self._window()
        parent = window.settings_page.uninstall_button.parentWidget()
        while parent is not None and not isinstance(parent, Card):
            parent = parent.parentWidget()
        self.assertIsNotNone(parent)
        self.assertEqual(parent._title_label.text(), _("uninstall.group"))

    def test_the_button_closes_and_keeps_what_was_chosen(self):
        window = self._window()
        choices = uninstall.Choices(data=True)
        with mock.patch.object(window, "close") as close:
            self._asked(window, choices)
        close.assert_called_once()
        self.assertEqual(window.uninstall_choices, choices)

    def test_removed_preferences_are_not_written_again(self):
        window = self._window()
        self._asked(window, uninstall.Choices(data=True))
        uninstall.remove(window.uninstall_choices)
        window._guardar(window.prefs)
        self.assertFalse(settings.config_dir().exists())

    def test_kept_preferences_are_saved_on_closing(self):
        window = self._window()
        self._asked(window, uninstall.Choices(shortcuts=True))
        self.assertTrue(settings.config_path().is_file())

    def _after_the_password(self, returncode):
        from silux.ui.background import CommandResult

        window = self._window()
        window._pending_uninstall = uninstall.Choices(data=True, helper=True)
        with mock.patch.object(window, "close") as close:
            window._helper_gone_for_uninstall(CommandResult(returncode))
        return window, close

    def test_cancelling_the_password_removes_nothing(self):
        window, close = self._after_the_password(126)
        close.assert_not_called()
        self.assertIsNone(window.uninstall_choices)

    def test_with_the_helper_gone_it_goes_on(self):
        window, close = self._after_the_password(0)
        close.assert_called_once()
        self.assertIsNotNone(window.uninstall_choices)

    def test_the_log_doesnt_write_its_folder_again(self):
        from silux import logfile
        from silux.ui import app

        qt.app()
        logfile.start(window=True)
        self.addCleanup(logfile.stop)
        self.assertTrue(history.data_dir().is_dir())
        app._remove_silux(uninstall.Choices(data=True))
        logfile.failure("test", "after", "")
        logfile.flush()
        self.assertFalse(history.data_dir().exists())

    def test_not_during_an_update(self):
        from PySide6.QtWidgets import QMessageBox

        window = self._window()
        window._installing = object()
        with mock.patch.object(QMessageBox, "information") as said:
            window.settings_page.uninstall_button.click()
        said.assert_called_once()
        self.assertEqual(said.call_args.args[2], _("uninstall.updating"))
        self.assertIsNone(window.uninstall_choices)


if __name__ == "__main__":
    unittest.main()
