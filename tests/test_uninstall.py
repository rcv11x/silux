"""«Uninstall Silux…»: what goes, what stays, and that closing doesn't write
again what was removed. Everything happens in a temporary HOME: none of
these tests touches the real one."""

import contextlib
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from silux import desktop, history, presence, registro, settings, uninstall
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

    # Every name Silux gives a file of its own in the data folder.
    OWN = ("silux.db", "silux.db-wal", "silux.db-shm", "silux.db.lock", "silux.db.dañada",
           "silux.db.v2.copia", "silux.db.roto", "silux.db.roto.2-wal", "silux.db.rescate",
           "historial.db", "silux.log", "silux.log.1", "crash-ab12cd_9.txt", "cpu-tests.json",
           "cpu-tests.json.v3", "memory-tests.json", "disk-tests.json.broken.1", "benchmarks.json")

    def _everything(self):
        self.mine = [
            self._file(".config", "silux", "settings.json"),
            self._file(".cache", "silux", "send", "report.md"),
            self._file(".cache", "silux", "helper.py"),
            self._file("run", "silux-icons", "check.png"),
            self._file("run", "silux-chips.lock"),
            self._file("run", "silux-open.lock"),
            *(self._file(".local", "share", "silux", name) for name in self.OWN),
        ]
        self.saved = [self._file(".local", "share", "silux", "informes", "report.md"),
                      self._file(".local", "share", "silux", "registros", "a.csv"),
                      self._file(".local", "share", "silux", "registros", "b.csv")]
        self.shortcut = self._file(".local", "share", "applications", "silux-dev.desktop")
        self.appimage = self._file("AppImages", "silux-x86_64.AppImage")
        self.theirs = [self._file("report-silux.md"),
                       self._file(".config", "other", "settings.json")]
        self.trashed = []

    def _to_the_trash(self, path):
        self.trashed.append(path)
        path.rename(self.home / f"trashed-{path.name}")

    def _remove(self, **choices):
        return uninstall.remove(uninstall.Choices(**choices), trash=self._to_the_trash)

    def test_all_ticked_leaves_nothing_of_silux(self):
        self._everything()
        self.assertEqual(uninstall.saved(), (2, 1))
        failed = self._remove(shortcuts=True, program=self.appimage, data=True, saved=True)
        self.assertEqual(failed, [])
        self.assertEqual([p for p in self.mine if p.exists()], [])
        self.assertFalse(self.shortcut.exists())
        self.assertEqual(self.trashed, [self.appimage, history.data_dir() / "registros",
                                        history.reports_dir()])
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

    def test_the_data_leaves_the_recordings_and_the_reports(self):
        self._everything()
        self.assertEqual(self._remove(data=True), [])
        self.assertEqual([p for p in self.mine if p.exists()], [])
        self.assertEqual([p for p in self.saved if not p.exists()], [])
        self.assertEqual(self.trashed, [])

    def test_the_recordings_and_the_reports_leave_the_data(self):
        self._everything()
        self.assertEqual(self._remove(saved=True), [])
        self.assertEqual([p for p in self.mine if not p.exists()], [])
        self.assertEqual([p for p in self.saved if p.exists()], [])
        self.assertEqual(uninstall.saved(), (0, 0))

    def test_what_isnt_silux_s_stays_with_its_folder(self):
        self._everything()
        somebodys = [self._file(".local", "share", "silux", "notes.txt"),
                     self._file(".local", "share", "silux", "silux.db.mine"),
                     self._file(".config", "silux", "settings.json.old"),
                     self._file(".cache", "silux", "sources", "table.html")]
        self.assertEqual(self._remove(data=True, saved=True), [])
        self.assertEqual([p for p in somebodys if not p.exists()], [])
        self.assertEqual([p for p in self.mine if p.exists()], [])

    def test_nothing_to_remove_is_no_failure(self):
        self.assertEqual(uninstall.saved(), (0, 0))
        self.trashed = []
        self.assertEqual(self._remove(data=True, saved=True, shortcuts=True), [])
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
            uninstall.Choices(program=self.appimage, data=True, saved=True), trash=refuse)
        self.assertEqual(failed, ["program", "saved"])
        self.assertEqual([p for p in self.mine if p.exists()], [])
        # Without a trash, they stay: never deleted instead.
        self.assertEqual([p for p in self.saved if not p.exists()], [])

    def test_the_appimage_goes_to_the_trash(self):
        qt.app()
        appimage = self._file("AppImages", "silux-x86_64.AppImage")
        self.assertEqual(uninstall.remove(uninstall.Choices(program=appimage)), [])
        self.assertFalse(appimage.exists())
        trashed = list((self.home / ".local" / "share" / "Trash" / "files").iterdir())
        self.assertEqual([p.name for p in trashed], [appimage.name])

    def test_so_do_the_recordings_with_their_folder(self):
        qt.app()
        self._everything()
        self.assertEqual(uninstall.remove(uninstall.Choices(saved=True)), [])
        trash = self.home / ".local" / "share" / "Trash" / "files"
        self.assertEqual(sorted(p.name for p in trash.iterdir()), ["informes", "registros"])
        self.assertEqual(sorted(p.name for p in (trash / "registros").iterdir()), ["a.csv", "b.csv"])


class TestTheShortcuts(_InATemporaryHome):
    """Only those that open this copy, or a file that is gone."""

    def setUp(self):
        super().setUp()
        self._file(".config", "user-dirs.dirs").write_text('XDG_DESKTOP_DIR="$HOME/Escritorio"\n')
        self.this, self.that = (self._launcher(folder) for folder in ("this", "that"))

    def _launcher(self, folder):
        path = self._file(folder, "silux.AppImage")
        path.chmod(0o755)
        return desktop.current_launcher({"APPIMAGE": str(path)})

    def _there(self):
        return desktop.desktop_path().exists(), desktop.shortcut_path().exists(), bool(
            desktop.icon_files(desktop.APP_ID))

    def test_this_copy_s_go(self):
        desktop.set_shortcuts(True, True, self.this)
        self.assertEqual(desktop.shortcuts(self.this), desktop.Shortcuts(own=True))
        desktop.remove_own(self.this)
        self.assertEqual(self._there(), (False, False, False))
        self.assertEqual(desktop.shortcuts(self.this), desktop.Shortcuts(own=False))

    def test_another_copy_s_stay_with_their_icons(self):
        desktop.set_shortcuts(True, True, self.that)
        found = desktop.shortcuts(self.this)
        self.assertEqual(found, desktop.Shortcuts(own=False, other=self.that.command[0]))
        desktop.remove_own(self.this)
        self.assertEqual(self._there(), (True, True, True))

    def test_one_of_each(self):
        desktop.set_shortcuts(True, True, self.that)
        desktop.write_desktop(self.this)
        self.assertEqual(desktop.shortcuts(self.this),
                         desktop.Shortcuts(own=True, other=self.that.command[0]))
        desktop.remove_own(self.this)
        self.assertEqual(self._there(), (False, True, True))

    def test_one_that_opens_nothing_goes(self):
        desktop.set_shortcuts(True, False, self.that)
        pathlib.Path(self.that.command[0]).unlink()
        desktop.remove_own(self.this)
        self.assertEqual(self._there(), (False, False, False))

    def test_the_same_file_by_another_path_is_this_copy(self):
        # Fedora Atomic's /home is a link to /var/home, and $APPIMAGE may say
        # either.
        (self.home / "link").symlink_to(self.home / "this")
        linked = desktop.current_launcher({"APPIMAGE": str(self.home / "link" / "silux.AppImage")})
        desktop.set_shortcuts(True, False, linked)
        self.assertEqual(desktop.shortcuts(self.this), desktop.Shortcuts(own=True))
        desktop.remove_own(self.this)
        self.assertFalse(desktop.desktop_path().exists())

    def test_another_copy_by_its_shortcut_its_folder_or_its_package(self):
        self.assertEqual(desktop.other_copy(self.this), "")
        # Beside this one, and only what can be run and is called so.
        self._file("this", "silux-old.AppImage")
        self._file("this", "other.AppImage").chmod(0o755)
        self.assertEqual(desktop.other_copy(self.this), "")
        beside = self._file("this", "silux-x86_64.AppImage")
        beside.chmod(0o755)
        self.assertEqual(desktop.other_copy(self.this), str(beside))
        beside.unlink()
        # In ~/AppImages; a link there to this very one isn't another.
        (self.home / "AppImages").mkdir()
        (self.home / "AppImages" / "silux.AppImage").symlink_to(self.this.command[0])
        self.assertEqual(desktop.other_copy(self.this), "")
        kept = self._file("AppImages", "Silux-2026.AppImage")
        kept.chmod(0o755)
        self.assertEqual(desktop.other_copy(self.this), str(kept))
        # The one another shortcut opens, before any.
        desktop.set_shortcuts(True, False, self.that)
        self.assertEqual(desktop.other_copy(self.this), self.that.command[0])
        desktop.remove_own(self.that)
        kept.unlink()
        package = self._file("usr", "bin", "silux")
        with mock.patch.object(desktop.shutil, "which", return_value=str(package)):
            self.assertEqual(desktop.other_copy(self.this), str(package))

    def test_one_the_user_hid_stays(self):
        entry = desktop.desktop_path()
        entry.parent.mkdir(parents=True)
        entry.write_text(desktop.entry_text(self.this) + "NoDisplay=true\n")
        desktop.remove_own(self.this)
        self.assertTrue(entry.exists())


class TestAnotherSiluxOpen(_InATemporaryHome):

    def setUp(self):
        super().setUp()
        (self.home / "run").mkdir()
        self.addCleanup(presence.leave)

    @contextlib.contextmanager
    def _another(self, code="presence.announce()"):
        """Another process, until the end of the block."""
        root = pathlib.Path(__file__).resolve().parent.parent
        other = subprocess.Popen(
            [sys.executable, "-c", f"import fcntl, os\nfrom silux import presence\n{code}\n"
                                   "print('ready', flush=True)\ninput()"],
            cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(other.stdout.readline().strip(), "ready")
            yield
        finally:
            other.communicate("\n")

    def test_alone_and_with_company(self):
        self.assertFalse(presence.others())
        presence.announce()
        self.assertFalse(presence.others())
        with self._another():
            self.assertTrue(presence.others())
            # Asking doesn't take this one's own away.
            self.assertTrue(presence.others())
            with self._another("assert presence.others(); presence.announce()"):
                self.assertTrue(presence.others())
        self.assertFalse(presence.others())

    def test_a_version_that_doesnt_say_it_is_open(self):
        # It holds the history while it writes it, as they all do.
        history.data_dir().mkdir(parents=True)
        held = ("f = open(presence.data_dir() / presence.HISTORY_LOCK, 'a+')\n"
                "fcntl.flock(f, fcntl.LOCK_EX)")
        with self._another(held):
            self.assertTrue(presence.others())
            # Held by this very window, it says nothing.
            self.assertFalse(presence.others(writes_history=True))
        self.assertFalse(presence.others())

    def test_without_a_session_folder(self):
        with mock.patch.dict(os.environ):
            del os.environ["XDG_RUNTIME_DIR"]
            history.data_dir().mkdir(parents=True)
            presence.announce()
            with self._another():
                self.assertTrue(presence.others())
            self.assertFalse(presence.others())

    def test_the_history_s_lock_has_that_name(self):
        from silux import history_store

        self.assertEqual(presence.HISTORY_LOCK, history_store.FILE_NAME + ".lock")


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

    def test_the_helper_goes_by_default_only_with_the_program(self):
        # It is the whole machine's: another copy may be using it.
        self.assertFalse(self._dialog(helper=True).choices().helper)
        dialog = self._dialog(helper=True, program=pathlib.Path("/a/s.AppImage"))
        self.assertTrue(dialog.choices().helper)
        dialog.program_box.setChecked(False)
        self.assertFalse(dialog.choices().helper)
        dialog.helper_box.setChecked(True)
        self.assertTrue(dialog.choices().helper)

    def test_with_another_copy_the_helper_isnt_ticked_and_is_said_why(self):
        dialog = self._dialog(helper=True, program=self.home / "s.AppImage",
                              other_copy=str(self.home / "Otra" / "silux.AppImage"))
        self.assertTrue(dialog.program_box.isChecked())
        self.assertFalse(dialog.helper_box.isChecked())
        # Nor does the program's box tick it.
        dialog.program_box.setChecked(False)
        dialog.program_box.setChecked(True)
        self.assertFalse(dialog.helper_box.isChecked())

    def test_what_both_copies_use_is_said_once_before_it(self):
        dialog = self._dialog(helper=True, program=self.home / "s.AppImage", saved=(2, 1),
                              other_copy=str(self.home / "Otra" / "silux.AppImage"))
        self.assertEqual(dialog.shared_note.text().replace("\u200b", ""),
                         "Lo que sigue también lo usa la otra copia de Silux: ~/Otra/silux.AppImage")
        layout = dialog.layout()
        order = [layout.itemAt(n).widget() for n in range(layout.count())]
        note = order.index(dialog.shared_note)
        self.assertGreater(note, order.index(dialog.program_path))
        self.assertEqual(order[note + 1:note + 4], [dialog.data_box, dialog.saved_box, dialog.helper_box])
        # The settings and the history are there without the helper too.
        self.assertIsNotNone(self._dialog(other_copy="/b/silux.AppImage").shared_note)
        self.assertIsNone(self._dialog(helper=True).shared_note)

    def test_every_copy_keeps_its_things_in_the_same_folders(self):
        def folders():
            return settings.config_dir(), history.data_dir(), registro.folder(), history.reports_dir()
        with mock.patch.dict(os.environ):
            os.environ.pop("APPIMAGE", None)
            here = folders()
            os.environ["APPIMAGE"] = str(self.home / "Otra" / "silux.AppImage")
            self.assertEqual(folders(), here)

    def test_the_paths_are_shown_from_the_home_folder(self):
        # A picture of it is shared, and that folder has the user's name.
        from PySide6.QtWidgets import QLabel

        dialog = self._dialog(
            helper=True, program=self.home / "AppImages" / "s.AppImage",
            other_copy=str(self.home / "a.AppImage"),
            shortcuts=desktop.Shortcuts(own=False, other=str(self.home / "a.AppImage")))
        said = [label.text().replace("\u200b", "") for label in dialog.findChildren(QLabel)]
        self.assertIn("~/AppImages/s.AppImage", said)
        self.assertFalse([text for text in said if str(self.home) in text])

    def test_nothing_ticked_from_the_start_or_later_leaves_it_off(self):
        dialog = self._dialog(helper=True, program=self.home / "s.AppImage", saved=(1, 1))
        boxes = (dialog.shortcuts_box, dialog.program_box, dialog.data_box, dialog.saved_box,
                 dialog.helper_box)
        for box in boxes:
            box.setChecked(False)
        self.assertFalse(dialog.action.isEnabled())
        for box in boxes:
            box.setChecked(True)
            self.assertTrue(dialog.action.isEnabled(), box.text())
            for other in boxes:
                other.setChecked(False)
            self.assertFalse(dialog.action.isEnabled(), box.text())

    def test_the_recordings_and_reports_have_their_box_unticked(self):
        self.assertIsNone(self._dialog().saved_box)
        dialog = self._dialog(saved=(3, 1))
        self.assertFalse(dialog.saved_box.isChecked())
        self.assertEqual(dialog.saved_box.text(),
                         "Grabaciones (3) e informes (1) (se envían a la papelera)")
        dialog.saved_box.setChecked(True)
        self.assertTrue(dialog.choices().saved)
        self.assertFalse(dialog.choices().data)

    def test_another_copy_s_shortcut_isnt_offered_and_is_said(self):
        dialog = self._dialog(shortcuts=desktop.Shortcuts(own=False, other="/b/s.AppImage"))
        self.assertIsNone(dialog.shortcuts_box)
        self.assertFalse(dialog.choices().shortcuts)
        self.assertIn("/b/s.AppImage", dialog.other_shortcut.text().replace("\u200b", ""))
        # Nothing ticked from the start: nothing to do yet.
        self.assertFalse(dialog.action.isEnabled())
        self.assertIsNone(self._dialog().other_shortcut)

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
        self._asked(window, uninstall.Choices(program=pathlib.Path("/a/s.AppImage")))
        self.assertTrue(settings.config_path().is_file())

    def test_the_shortcuts_alone_dont_close_it(self):
        window = self._window()
        desktop.set_shortcuts(True, False)
        window.settings_page.refresh_desktop()
        self.assertTrue(window.settings_page.menu_switch.isChecked())
        with mock.patch.object(window, "close") as close:
            self._asked(window, uninstall.Choices(shortcuts=True))
            self.assertFalse(window.settings_page.uninstall_button.isEnabled())
            window.settings_page.wait_for_tasks()
            qt.app().processEvents()
        close.assert_not_called()
        self.assertIsNone(window.uninstall_choices)
        self.assertFalse(window.settings_page.menu_switch.isChecked())
        self.assertFalse(desktop.desktop_path().exists())
        self.assertTrue(window.settings_page.uninstall_button.isEnabled())

    def test_nor_do_the_recordings_and_one_under_way_ends(self):
        from silux.registro import SensorLog, folder

        window = self._window()
        page = window.monitor_page
        page._registro = SensorLog(folder() / "now.csv")
        page._registro.open(window._last_snapshot)
        with mock.patch.object(window, "close") as close:
            self._asked(window, uninstall.Choices(saved=True))
        close.assert_not_called()
        self.assertFalse(page._registro.active)
        self.assertEqual(page.record_button.text(), _("sensors.record.button"))
        self.assertEqual(uninstall.saved(), (0, 0))

    def test_with_another_silux_open_it_says_so_and_stops(self):
        from PySide6.QtWidgets import QMessageBox

        from silux.ui import dialogs

        window = self._window()
        # Before asking, and with the question on screen.
        for answers, asked in (([True], 0), ([False, True], 1)):
            with self.subTest(answers=answers), \
                 mock.patch.object(presence, "others", side_effect=answers), \
                 mock.patch.object(QMessageBox, "information") as said, \
                 mock.patch.object(window, "close") as close, \
                 mock.patch.object(dialogs.UninstallDialog, "exec",
                                   return_value=dialogs.QDialog.DialogCode.Accepted) as ask:
                window.settings_page.uninstall_button.click()
            self.assertEqual(ask.call_count, asked)
            self.assertEqual(said.call_args.args[2], _("uninstall.open"))
            close.assert_not_called()
            self.assertIsNone(window.uninstall_choices)

    def test_at_the_end_it_says_what_went(self):
        from PySide6.QtWidgets import QMessageBox

        from silux.ui import app

        qt.app()
        appimage = self._file("AppImages", "s.AppImage")
        with mock.patch.object(QMessageBox, "information") as said:
            app._remove_silux(uninstall.Choices(shortcuts=True, data=True))
            app._remove_silux(uninstall.Choices(program=appimage))
        first, second = (call.args[2] for call in said.call_args_list)
        self.assertEqual(first, "Se ha quitado: los accesos directos, las preferencias, el historial "
                                "y los resultados de las pruebas.")
        self.assertEqual(second, "Se ha quitado: el programa.\n" + _("uninstall.done.trash"))

    def _after_the_password(self, returncode, **chosen):
        from silux.ui.background import CommandResult

        window = self._window()
        window._pending_uninstall = uninstall.Choices(helper=True, **(chosen or {"data": True}))
        with mock.patch.object(window, "close") as close:
            window._helper_gone_for_uninstall(CommandResult(returncode))
        return window, close

    def test_the_helper_and_the_shortcuts_dont_close_it(self):
        window, close = self._after_the_password(0, shortcuts=True)
        window.settings_page.wait_for_tasks()
        close.assert_not_called()
        self.assertIsNone(window.uninstall_choices)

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
        with mock.patch("PySide6.QtWidgets.QMessageBox.information"):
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
