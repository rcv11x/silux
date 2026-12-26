"""«Uninstall Silux…»: what goes, what stays, and that closing doesn't write
again what was removed. Everything happens in a temporary HOME: none of
these tests touches the real one."""

import ast
import contextlib
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from silux import desktop, history, presence, render, saved, settings, uninstall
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
        # Removing the data ends saving for the whole run (`saved.stop`).
        self.addCleanup(setattr, saved, "_stopped", False)
        # The machine's running the tests doesn't matter.
        cpu = mock.patch.object(uninstall, "_processor",
                                return_value="AMD Ryzen 7 5800X3D 8-Core Processor")
        self.processor = uninstall._processor
        cpu.start()
        self.addCleanup(cpu.stop)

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
           "cpu-tests.json.v3", "memory-tests.json", "disk-tests.json.broken.1", "benchmarks.json",
           "silux-open.lock")

    def _everything(self):
        self.mine = [
            self._file(".config", "silux", "settings.json"),
            self._file(".cache", "silux", "send", "report-ab12_cd9.md"),
            self._file(".cache", "silux", "icons", "arrow-8A94A6-down-5x3.2.png"),
            self._file("run", "silux-icons", "check-0F1216-15.png"),
            self._file("run", "silux-icons", "sensor-temperature-E0857D.png"),
            self._file("run", "silux-chips.lock"),
            self._file("run", "silux-open.lock"),
            *(self._file(".local", "share", "silux", name) for name in self.OWN),
        ]
        self.saved = [
            self._file(".local", "share", "silux", "informes", "informe-silux-2026-12-26-ryzen-7-5800x3d-2.md"),
            self._file(".local", "share", "silux", "registros", "silux-20261225-0930.csv"),
            self._file(".local", "share", "silux", "registros", "silux-20261226-1200.csv")]
        self.shortcut = self._file(".local", "share", "applications", "silux-dev.desktop")
        self.shortcut.write_text(desktop.entry_text(desktop.current_launcher()))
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
        # The program and its shortcut the last: with something left, they are
        # what to try again with.
        self.assertEqual(self.trashed[:3], [*self.saved[1:], self.saved[0]])
        self.assertEqual(self.trashed[-2:], [self.appimage, self.shortcut])
        # Of the rest, all but what is no use to anybody.
        self.assertEqual({p.name for p in self.mine} - {p.name for p in self.trashed}, {
            "silux.db.lock", "silux-open.lock", "silux-chips.lock", "arrow-8A94A6-down-5x3.2.png",
            "check-0F1216-15.png", "sensor-temperature-E0857D.png"})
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
        self.assertEqual(self.trashed, [self.shortcut])

    def test_the_data_leaves_the_recordings_and_the_reports(self):
        self._everything()
        self.assertEqual(self._remove(data=True), [])
        self.assertEqual([p for p in self.mine if p.exists()], [])
        self.assertEqual([p for p in self.saved if not p.exists()], [])
        self.assertEqual(set(self.trashed) - set(self.mine), set())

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
                     self._file(".cache", "silux", "sources", "table.html"),
                     # In the folders that went whole.
                     self._file(".cache", "silux", "send", "letter.md"),
                     self._file("run", "silux-icons", "mine.png"),
                     # Folders called as its files are.
                     self._file(".local", "share", "silux", "crash-ab12cd_8.txt", "a.txt"),
                     self._file(".config", "silux", "settings.json.tmp", "a.txt"),
                     # Among the recordings and the reports.
                     self._file(".local", "share", "silux", "registros", "charts.ods"),
                     self._file(".local", "share", "silux", "registros", "silux-20261224-1000.csv", "a.csv"),
                     self._file(".local", "share", "silux", "informes", "photo.png"),
                     *(self._file(".local", "share", "silux", *parts) for parts in self.ALIKE)]
        self.assertEqual(uninstall.saved(), (2, 1))
        self.assertEqual(self._remove(data=True, saved=True), [])
        self.assertEqual([p for p in somebodys if not p.exists()], [])
        self.assertEqual([p for p in self.mine if p.exists()], [])
        self.assertEqual(set(self.trashed) - set(self.mine), set(self.saved))
        # And each one is said, by itself or by the folder it is in.
        said = uninstall.stayed(uninstall.Choices(data=True, saved=True))
        self.assertEqual([p for p in somebodys if not {p, *p.parents} & set(said)], [])

    # The user's, with names much like Silux's.
    ALIKE = (("silux.db.bak",), ("silux.db copy",), ("mysilux.db",), ("Silux.db",), ("silux.log.2",),
             ("crash-notes.txt",), ("cpu-tests.json.old",), ("benchmarks.json~",),
             ("registros", "silux-20261226-1200 (copia).csv"), ("registros", "game.csv"),
             ("registros", "silux-20261226-1200.csv.bak"), ("informes", "notes.md"),
             ("informes", "informe-silux.md"),
             ("informes", "informe-silux-2026-12-26 mis notas.md"),
             ("informes", "informe-silux-2026-12-26-mis-notas.md"),
             ("informes", "informe-silux-2026-12-26-ryzen-7-5800x3d-antes-de-la-pasta.md"),
             # Of another machine: with this one's list, it is in doubt.
             ("informes", "informe-silux-2026-12-26-core-i5-10400.md"),
             ("informes", "informe-silux-2026-12-26-1.md"))

    def _unsure(self, **environ):
        """With those variables, everything there would be asked to go."""
        with mock.patch.dict(os.environ, environ):
            theirs = [self._file(folder, name) for folder, name in (
                (settings.config_dir(), "settings.json"), (history.data_dir(), "silux.db"),
                (history.reports_dir(), "informe-silux-2026-12-26.md"))]
            failed = uninstall.remove(uninstall.Choices(data=True, saved=True), trash=self._to_the_trash)
            return theirs, failed, uninstall.stayed(uninstall.Choices(data=True, saved=True))

    def test_a_variable_that_points_at_the_home_folder_removes_nothing(self):
        # Then `silux` is any folder of theirs: a clone of the repository.
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(self.home)
        self.trashed = []
        (self.home / "home-too").symlink_to(self.home)
        for value in (str(self.home), f"{self.home}/", f"{self.home}/.config/..",
                      str(self.home / "home-too"), "rel", "."):
            with self.subTest(value=value):
                theirs, failed, said = self._unsure(
                    **dict.fromkeys(("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME",
                                     "XDG_RUNTIME_DIR"), value))
                self.assertEqual([p for p in theirs if not p.exists()], [])
                # It doesn't say they are gone, and does say they stayed.
                self.assertEqual(failed, ["saved", "data"])
                real = {os.path.realpath(path) for path in said}
                self.assertEqual([p for p in theirs if os.path.realpath(p) not in real], [])
        self.assertEqual(self.trashed, [])

    def test_empty_variables_are_as_none(self):
        self._everything()
        with mock.patch.dict(os.environ, dict.fromkeys(
                ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR"), "")):
            self.assertEqual(self._remove(data=True, saved=True), [])
        # The session's folder isn't known then: what is in it stays.
        self.assertEqual({p.parent.name for p in self.mine if p.exists()}, {"run", "silux-icons"})

    def test_silux_s_folder_a_link_to_the_home_folder(self):
        # ~/.local/share/silux -> ~: its folders are the user's own.
        theirs = [self._file("registros", "silux-20261226-1200.csv"), self._file("silux.db")]
        (self.home / ".local" / "share").mkdir(parents=True)
        (self.home / ".local" / "share" / "silux").symlink_to(self.home)
        self.trashed = []
        self.assertEqual(self._remove(data=True, saved=True), ["saved", "data"])
        self.assertEqual([p for p in theirs if not p.exists()], [])

    def test_a_file_changed_meanwhile_stays(self):
        self._everything()
        first, second = self.saved[1:]

        def trash(path):
            self._to_the_trash(path)
            if path == first:
                # Somebody writes the next one before its turn.
                second.unlink()
                second.write_text("mine now", encoding="utf-8")

        self.assertEqual(uninstall.remove(uninstall.Choices(saved=True), trash=trash), ["saved"])
        self.assertEqual(second.read_text(encoding="utf-8"), "mine now")

    def test_another_file_in_the_program_s_place_stays(self):
        self._everything()
        choices = uninstall.Choices(program=self.appimage)
        self.appimage.unlink()
        self.appimage.write_text("the next version", encoding="utf-8")
        self.assertEqual(uninstall.remove(choices, trash=self._to_the_trash), ["program"])
        self.assertTrue(self.appimage.exists())
        # Nor a folder or a link with its name.
        self.appimage.unlink()
        self.appimage.symlink_to(self._file("mine.bin"))
        self.assertEqual(self._remove(program=self.appimage), ["program"])
        self.assertTrue(self.appimage.is_symlink())

    def test_the_icons_drawn_are_on_the_list(self):
        from silux.ui import theme

        qt.app()
        self.assertEqual(set(uninstall.ICON_KINDS), set(theme.SENSOR_COLORS))
        (self.home / "run").mkdir()
        theme.stylesheet(theme.DARK)
        for kind in theme.SENSOR_COLORS:
            theme.sensor_icon(kind, theme.DARK)
        drawn = [path.name for path in theme.icon_cache().iterdir()]
        self.assertGreater(len(drawn), len(theme.SENSOR_COLORS))
        self.assertEqual([name for name in drawn if not uninstall.ICON_FILES.fullmatch(name)], [])

    def test_the_names_silux_gives_are_on_the_list(self):
        import datetime

        from silux import i18n, registro

        self.assertRegex(registro.suggested_name(), uninstall.RECORDINGS)
        for language in ("es", "en"):
            with i18n.speaking(language):
                for brand in (None, "AMD Ryzen AI 9 HX 370 w/ Radeon 890M", "Intel(R) Core(TM) i5-10400"):
                    name = render.report_file_name(brand, datetime.date(2026, 12, 26))
                    self.assertTrue(uninstall.reports(brand).fullmatch(name), name)

    def test_this_machine_s_processor_is_the_report_s(self):
        # The kernel's string, and CPUID's in the window.
        from silux import sysroot
        from tests.test_equipos import EQUIPOS, shared_snapshot

        for name in ("5800x3d", "i5-10400"):
            with self.subTest(name=name), \
                 mock.patch.object(sysroot, "path", lambda path, name=name: f"{EQUIPOS / name}{path}"):
                read = self.processor()
            brand = shared_snapshot(EQUIPOS / name).cpu.types[0].brand
            self.assertEqual(render.model_in_a_file_name(read), render.model_in_a_file_name(brand))
            self.assertTrue(render.model_in_a_file_name(read))

    def test_nothing_to_remove_is_no_failure(self):
        self.assertEqual(uninstall.saved(), (0, 0))
        self.trashed = []
        self.assertEqual(self._remove(data=True, saved=True, shortcuts=True), [])
        self.assertEqual(self.trashed, [])

    def test_in_a_linked_folder_the_files_go_and_the_link_stays(self):
        # Kept on another disk: the box says they are deleted, so they are,
        # and the link and what it points to are the user's.
        links = ((self.home / ".config" / "silux", self.home / "dotfiles" / "silux"),
                 (self.home / ".local" / "share" / "silux", self.home / "disk" / "silux"))
        for link, target in links:
            target.mkdir(parents=True)
            link.parent.mkdir(parents=True)
            link.symlink_to(target)
        self._everything()
        theirs = self._file("disk", "silux", "notes.txt")
        self.assertEqual(self._remove(data=True), [])
        self.assertEqual([p for p in self.mine if p.exists()], [])
        self.assertEqual([p for p in self.saved if not p.exists()], [])
        self.assertTrue(theirs.exists())
        for link, target in links:
            self.assertTrue(link.is_symlink())
            self.assertTrue(target.is_dir())

    def test_a_linked_file_leaves_what_it_points_to(self):
        kept = self._file("dotfiles", "silux.json")
        link = self.home / ".config" / "silux" / "settings.json"
        link.parent.mkdir(parents=True)
        link.symlink_to(kept)
        self.assertEqual(uninstall.remove(uninstall.Choices(data=True)), [])
        # The link is the user's too: it stays, and is said.
        self.assertTrue(link.is_symlink())
        self.assertTrue(kept.exists())
        self.assertEqual(uninstall.stayed(uninstall.Choices(data=True)), [link])

    def test_a_silux_opened_meanwhile_keeps_its_data(self):
        self._everything()
        with mock.patch.object(presence, "others", return_value=True):
            failed = self._remove(program=self.appimage, data=True)
        self.assertEqual(failed, ["data", "program"])
        self.assertEqual([p for p in self.mine if not p.exists()], [])
        self.assertTrue(self.appimage.exists())

    def test_a_test_that_ends_afterwards_isnt_saved(self):
        from silux import cputest

        self.assertEqual(uninstall.remove(uninstall.Choices(data=True)), [])
        self.assertFalse(saved.save(cputest.history_path(), cputest.HISTORY_VERSION, [], ()))
        self.assertFalse(history.data_dir().exists())

    def test_without_a_trash_nothing_goes(self):
        # Nor the locks, nor the shortcuts: never deleted instead.
        self._everything()

        def refuse(_path):
            raise OSError("no trash here")

        failed = uninstall.remove(uninstall.Choices(
            shortcuts=True, program=self.appimage, data=True, saved=True), trash=refuse)
        self.assertEqual(failed, ["saved", "data", "program", "shortcuts"])
        kept = [*self.mine, *self.saved, self.appimage, self.shortcut]
        self.assertEqual([p for p in kept if not p.exists()], [])

    def test_the_shortcuts_stay_with_a_program_that_cant_go(self):
        # On a disk without a trash of its own: the program without its
        # shortcut would be hard to find.
        self._everything()

        def trash(path):
            if path == self.appimage:
                raise OSError("no trash on that disk")
            self._to_the_trash(path)

        self.assertEqual(uninstall.remove(
            uninstall.Choices(shortcuts=True, program=self.appimage), trash=trash), ["program", "shortcuts"])
        self.assertTrue(self.appimage.exists() and self.shortcut.exists())
        self.assertEqual(self.trashed, [])

    def test_one_that_cant_go_doesnt_keep_the_rest(self):
        self._everything()
        database = history.data_dir() / "silux.db"

        def trash(path):
            if path == database:
                raise PermissionError("not this one")
            self._to_the_trash(path)

        self.assertEqual(uninstall.remove(uninstall.Choices(data=True, saved=True), trash=trash), ["data"])
        # With it, only what isn't sent to the trash.
        self.assertEqual({p.name for p in self.mine if p.exists()}, {
            "silux.db", "silux.db.lock", "silux-open.lock", "silux-chips.lock",
            "arrow-8A94A6-down-5x3.2.png", "check-0F1216-15.png", "sensor-temperature-E0857D.png"})
        self.assertEqual([p for p in self.saved if p.exists()], [])

    def test_the_appimage_goes_to_the_trash(self):
        qt.app()
        appimage = self._file("AppImages", "silux-x86_64.AppImage")
        self.assertEqual(uninstall.remove(uninstall.Choices(program=appimage)), [])
        self.assertFalse(appimage.exists())
        trashed = list((self.home / ".local" / "share" / "Trash" / "files").iterdir())
        self.assertEqual([p.name for p in trashed], [appimage.name])

    def test_so_do_the_recordings_and_the_reports(self):
        qt.app()
        self._everything()
        self.assertEqual(uninstall.remove(uninstall.Choices(saved=True)), [])
        trash = self.home / ".local" / "share" / "Trash" / "files"
        self.assertEqual(sorted(p.name for p in trash.iterdir()), sorted(p.name for p in self.saved))
        self.assertFalse(history.reports_dir().exists())


# What takes a folder away with what is in it, or moves one, in Python and Qt.
WHOLE_FOLDERS = {"rmtree", "removedirs", "removeRecursively", "renames", "moveToTrash"}
# The two places that have one of those, each with its own guard and its test:
# the trash, which refuses what isn't a file, and the machine dumps, only in
# the temporary folder where they are made (`test_what_silux_writes`).
GUARDED = {"uninstall.py": ["_move: moveToTrash"], "volcado.py": ["_drop_folder: rmtree"]}
_COMMANDS = {"rm", "mv", "find", "trash", "gio trash", "kioclient"}


def _whole_folders(source: str) -> list[str]:
    """Where a source could remove a folder with what is in it: those names,
    `shutil.move`, a command that removes, or a shell, which could be any."""
    found = []

    def look(node, function: str) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function = node.name
        name = node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) \
            else node.name if isinstance(node, ast.alias) else ""
        if name in WHOLE_FOLDERS:
            found.append(f"{function}: {name}")
        if isinstance(node, ast.Attribute) and (getattr(node.value, "id", ""), node.attr) in (
                ("shutil", "move"), ("os", "system"), ("os", "popen")):
            found.append(f"{function}: {node.attr}")
        if isinstance(node, ast.ImportFrom) and node.module in ("shutil", "os") \
                and {alias.name for alias in node.names} & {"move", "system", "popen"}:
            found.append(f"{function}: from {node.module}")
        # Under another name, none of this would see it.
        if isinstance(node, ast.Import) and any(alias.name in ("shutil", "os") and alias.asname
                                                for alias in node.names):
            found.append(f"{function}: import as")
        if isinstance(node, ast.keyword) and node.arg == "shell" \
                and isinstance(node.value, ast.Constant) and node.value.value is True:
            found.append(f"{function}: shell")
        if isinstance(node, (ast.List, ast.Tuple)):
            words = [str(word.value).rpartition("/")[2] if isinstance(word, ast.Constant) else ""
                     for word in node.elts]
            # After a `sudo`, an `env` or a `sh -c` too.
            if any(word.split(" ")[0] in _COMMANDS for word in words[:4]) \
                    and (words[0].split(" ")[0] in _COMMANDS or words[0] in ("sudo", "env", "sh", "bash", "gio")):
                found.append(f"{function}: {' '.join(words)}".rstrip())
        for child in ast.iter_child_nodes(node):
            look(child, function)

    look(ast.parse(source), "")
    return found


class TestNeverAWholeFolder(_InATemporaryHome):
    """Uninstalling and moving never remove a folder with anything in it."""

    def test_no_part_of_silux_can(self):
        package = pathlib.Path(desktop.__file__).parent
        found = {path.relative_to(package).as_posix(): where
                 for path in sorted(package.rglob("*.py"))
                 if (where := _whole_folders(path.read_text(encoding="utf-8")))}
        self.assertEqual(found, GUARDED)

    def test_the_trash_refuses_what_isnt_a_file(self):
        folder = self._file("mine", "a.txt").parent
        link = self.home / "link"
        link.symlink_to(folder)
        trash = uninstall.Trash()
        with mock.patch.object(trash, "_move") as move:
            for path in (folder, link, self.home / "gone"):
                with self.assertRaises(OSError):
                    trash(path)
        move.assert_not_called()

    def test_the_check_sees_them(self):
        for line in ("shutil.rmtree(folder)", "from shutil import rmtree", "os.removedirs(folder)",
                     "QDir(folder).removeRecursively()", "shutil.move(a, b)",
                     "subprocess.run(['rm', '-rf', folder])", "run(('/usr/bin/rm', '-r', folder))",
                     "take = shutil.rmtree", "from shutil import move", "import shutil as s",
                     "os.system('rm -rf ' + folder)", "subprocess.run(command, shell=True)",
                     "run(['sudo', 'rm', '-r', folder])", "run(['sh', '-c', 'rm -rf x'])",
                     "run(['gio', 'trash', folder])", "QFile(folder).moveToTrash()"):
            self.assertTrue(_whole_folders(line), line)
        self.assertEqual(_whole_folders("path.unlink()\nfolder.rmdir()\nself.move(1, 2)"), [])

    def test_nothing_but_files_goes_and_only_those_on_the_list(self):
        # Every name there is, as a folder with something of the user's in
        # it: nothing goes, by any of the ways there are to remove.
        names = ("settings.json", "silux.db", "silux.log", "cpu-tests.json", "benchmarks.json",
                 "silux-20261226-1200.csv", "informe-silux-2026-12-26.md", "report-ab12cd34.md",
                 "check-0F1216-15.png", "silux-chips.lock", "silux-open.lock")
        theirs = [self._file(place.folder, name, "mine.txt")
                  for place in uninstall.closed_list() for name in names]
        program = self._file("AppImages", "silux.AppImage", "mine.txt")
        trashed = []
        failed = uninstall.remove(
            uninstall.Choices(shortcuts=True, program=program.parent, data=True, saved=True),
            trash=trashed.append)
        self.assertEqual([path for path in (*theirs, program) if not path.exists()], [])
        self.assertEqual((failed, trashed), (["program", "shortcuts"], []))


class TestTheShortcuts(_InATemporaryHome):
    """Only those that open this copy."""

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

    def test_one_that_opens_nothing_stays_and_is_said(self):
        # It doesn't open this copy, and its own may be on a disk that isn't
        # mounted now.
        desktop.set_shortcuts(True, False, self.that)
        pathlib.Path(self.that.command[0]).unlink()
        self.assertEqual(desktop.shortcuts(self.this), desktop.Shortcuts(own=False))
        desktop.remove_own(self.this)
        self.assertEqual(self._there(), (True, False, True))
        # With the icons it needs.
        self.assertEqual(desktop.left_shortcuts(self.this),
                         [desktop.desktop_path(), *desktop.icon_files(desktop.APP_ID)])
        with mock.patch.object(desktop, "current_launcher", return_value=self.this):
            self.assertEqual(uninstall.in_part(uninstall.Choices(shortcuts=True)), ["shortcuts"])

    def test_a_link_the_user_made_stays(self):
        # On the desktop, to the menu's entry: with that one gone it opens
        # nothing, and it is still theirs.
        desktop.set_shortcuts(True, False, self.this)
        desktop.shortcut_path().parent.mkdir(parents=True, exist_ok=True)
        desktop.shortcut_path().symlink_to(desktop.desktop_path())
        desktop.remove_own(self.this)
        self.assertFalse(desktop.desktop_path().exists())
        self.assertTrue(desktop.shortcut_path().is_symlink())
        self.assertEqual(desktop.left_shortcuts(self.this)[0], desktop.shortcut_path())

    def test_an_icon_the_user_put_there_stays(self):
        desktop.set_shortcuts(True, False, self.this)
        theirs = [self._file(".local", "share", "icons", "hicolor", size, "apps", name)
                  for size, name in (("1024x1024", "silux.png"), ("48x48", "silux.svg"),
                                     ("48x48", "silux-mine.png"))]
        desktop.remove_own(self.this)
        self.assertEqual(desktop.icon_files(desktop.APP_ID), [])
        self.assertEqual([path for path in theirs if not path.exists()], [])

    def test_an_entry_edited_by_hand_is_read_as_it_runs(self):
        entry = desktop.desktop_path()
        entry.parent.mkdir(parents=True)
        text = desktop.entry_text(self.this)
        for launcher, found in ((self.this, desktop.Shortcuts(own=True)),
                                (self.that, desktop.Shortcuts(own=False, other=self.that.command[0]))):
            entry.write_text(text.replace(f"Exec={self.this.command[0]}",
                                          f"Exec=env QT_SCALE_FACTOR=2 {launcher.command[0]}"))
            self.assertEqual(desktop.shortcuts(self.this), found)
        # Named without its folder.
        package = self._file("usr", "bin", "silux-gui")
        package.chmod(0o755)
        entry.write_text(text.replace(self.this.command[0], "silux-gui"))
        with mock.patch.object(desktop.shutil, "which", return_value=str(package)):
            self.assertEqual(desktop.shortcuts(self.this),
                             desktop.Shortcuts(own=False, other=str(package)))

    def test_one_run_by_another_program_isnt_another_copy(self):
        # `gamemoderun`, a script of the user's: it stays, and isn't said to
        # be another Silux.
        wrapper = self._file("bin", "gamemoderun")
        wrapper.chmod(0o755)
        entry = desktop.desktop_path()
        entry.parent.mkdir(parents=True)
        entry.write_text(desktop.entry_text(self.this).replace(
            f"Exec={self.this.command[0]}", f"Exec={wrapper} {self.this.command[0]}"))
        self.assertEqual(desktop.shortcuts(self.this), desktop.Shortcuts(own=False))
        self.assertEqual(desktop.left_shortcuts(self.this)[0], entry)

    def test_what_an_action_opens_isnt_what_the_entry_does(self):
        desktop.set_shortcuts(True, False, self.that)
        entry = desktop.desktop_path()
        entry.write_text(entry.read_text() + f"\n[Desktop Action old]\nExec={self.this.command[0]}\n")
        desktop.remove_own(self.this)
        self.assertTrue(entry.exists())

    def test_they_go_to_the_trash_as_the_user_left_them(self):
        # With an option added too, which the entry still opens this copy with.
        desktop.set_shortcuts(True, True, self.this)
        entry, shortcut = desktop.desktop_path(), desktop.shortcut_path()
        program = self.this.command[0]
        entry.write_text(entry.read_text().replace(f"Exec={program}", f"Exec={program} --compact"))
        kept = {path.name: path.read_text() for path in (entry,)}
        desktop.remove_own(self.this)
        trash = self.home / ".local" / "share" / "Trash" / "files"
        self.assertIn(kept[entry.name], [path.read_text() for path in trash.iterdir()])
        self.assertEqual(len(list(trash.iterdir())), 2)
        self.assertFalse(entry.exists() or shortcut.exists())

    def test_without_a_trash_they_stay_with_their_icons(self):
        desktop.set_shortcuts(True, True, self.this)

        def only_one(path):
            if path == desktop.shortcut_path():
                raise OSError("no trash here")
            path.unlink()

        with self.assertRaises(OSError):
            desktop.remove_own(self.this, trash=only_one)
        self.assertEqual(self._there(), (False, True, True))

    def test_one_changed_meanwhile_stays(self):
        desktop.set_shortcuts(True, False, self.this)
        entry, find = desktop.desktop_path(), desktop._find

        def then_changed(launcher):
            found = find(launcher)
            entry.write_text("mine now")
            return found

        with mock.patch.object(desktop, "_find", side_effect=then_changed), self.assertRaises(OSError):
            desktop.remove_own(self.this)
        self.assertEqual(entry.read_text(), "mine now")

    def test_a_package_isnt_another_copy_of_itself(self):
        # It installs two programs, `silux` and `silux-gui`.
        gui, cli = (self._file("usr", "bin", name) for name in ("silux-gui", "silux"))
        launcher = desktop.Launcher("package", desktop.APP_ID, "Silux", "Silux", (str(gui),))
        with mock.patch.object(desktop.shutil, "which", return_value=str(cli)):
            self.assertEqual(desktop.other_copy(launcher), "")
            # From the source, one installed in its own environment neither.
            source = desktop.Launcher("development", desktop.DEV_APP_ID, "Silux", "Silux",
                                      (sys.executable, "-m", desktop.MODULE), str(self.home))
            self.assertEqual(desktop.other_copy(source), str(cli))
            with mock.patch.object(desktop.sys, "prefix", str(self.home / "usr")):
                self.assertEqual(desktop.other_copy(source), "")

    def test_the_source_leaves_a_package_s_entry(self):
        # Without `silux-gui` in the PATH it has the source's very command,
        # but no folder.
        entry = desktop.desktop_path()
        entry.parent.mkdir(parents=True)
        entry.write_text(f"[Desktop Entry]\nExec=/usr/bin/python3 -m {desktop.MODULE}\n")
        source = desktop.Launcher("development", desktop.DEV_APP_ID, "Silux", "Silux",
                                  (sys.executable, "-m", desktop.MODULE), str(self.home))
        desktop.remove_own(source)
        self.assertTrue(entry.exists())
        desktop.set_shortcuts(True, False, source)
        self.assertTrue(entry.exists())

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

    def test_it_can_always_say_it(self):
        # No session's folder and nothing of Silux's yet, or one that isn't
        # there: said in Silux's.
        for runtime in (None, str(self.home / "gone")):
            with self.subTest(runtime=runtime), mock.patch.dict(os.environ):
                os.environ.pop("XDG_RUNTIME_DIR")
                if runtime:
                    os.environ["XDG_RUNTIME_DIR"] = runtime
                presence.announce()
                self.assertIsNotNone(presence._descriptor)
                # Its own isn't another's.
                self.assertFalse(presence.others())
                with self._another():
                    self.assertTrue(presence.others())
                presence.leave()

    def test_one_opened_without_a_session_folder(self):
        presence.announce()
        history.data_dir().mkdir(parents=True)
        with self._another("os.environ.pop('XDG_RUNTIME_DIR'); presence.announce()"):
            self.assertTrue(presence.others())
        self.assertFalse(presence.others())

    def test_its_own_history_s_lock_isnt_another_silux(self):
        # The mode says «write» only while it writes, and the lock is held
        # with the writer stopped or a newer database too.
        import sqlite3

        from silux.history_store import SCHEMA_VERSION, HistoryStore

        store = HistoryStore(history.data_dir())
        store.record("cpu/usage", "%", 1.0, store._clock())
        with mock.patch.object(HistoryStore, "_flush",
                               side_effect=sqlite3.OperationalError("database or disk is full")):
            store.flush_now()
        self.assertEqual((store.mode, store.holds_lock), ("off", True))
        self.assertFalse(presence.others(writes_history=store.holds_lock))
        store.close()
        self.assertFalse(store.holds_lock)
        with contextlib.closing(sqlite3.connect(store.path)) as connection:
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
        newer = HistoryStore(history.data_dir())
        self.addCleanup(newer.close)
        self.assertEqual((newer.mode, newer.holds_lock), ("read", True))
        # Another's is another's.
        second = HistoryStore(history.data_dir())
        self.addCleanup(second.close)
        self.assertEqual((second.mode, second.holds_lock), ("read", False))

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
        # Whose folders are counted: what was saved elsewhere stays.
        self.assertEqual(dialog.saved_box.toolTip(),
                         "~/.local/share/silux/registros\n~/.local/share/silux/informes")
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

    def setUp(self):
        super().setUp()
        from PySide6.QtWidgets import QMessageBox

        # One nobody expected would wait for ever for its button.
        for kind in ("information", "warning"):
            patch = mock.patch.object(QMessageBox, kind)
            patch.start()
            self.addCleanup(patch.stop)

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
            # Not said until it is so.
            self.assertNotIn(_("uninstall.item.shortcuts"), window._status.text())
            window.settings_page.wait_for_tasks()
            qt.app().processEvents()
        self.assertIn(_("uninstall.item.shortcuts"), window._status.text())
        self.assertIn(_("uninstall.done.trash"), window._status.toolTip() or window._status.text())
        close.assert_not_called()
        self.assertIsNone(window.uninstall_choices)
        self.assertFalse(window.settings_page.menu_switch.isChecked())
        self.assertFalse(desktop.desktop_path().exists())
        self.assertTrue(window.settings_page.uninstall_button.isEnabled())

    def test_shortcuts_that_couldnt_be_removed_are_said(self):
        from PySide6.QtWidgets import QMessageBox

        window = self._window()
        with mock.patch.object(desktop, "remove_own", side_effect=OSError("read-only")), \
             mock.patch.object(QMessageBox, "warning") as said:
            self._asked(window, uninstall.Choices(shortcuts=True))
            window.settings_page.wait_for_tasks()
            qt.app().processEvents()
        self.assertEqual(said.call_args.args[2],
                         _("uninstall.failed").format(items=_("uninstall.item.shortcuts")))

    def test_the_shortcuts_wait_for_a_change_under_way(self):
        window = self._window()
        page = window.settings_page
        page._write_shortcuts(True, False, ("menu",))
        window._remove_staying_open(uninstall.Choices(shortcuts=True))
        for _twice in range(2):
            page.wait_for_tasks()
            qt.app().processEvents()
        self.assertFalse(desktop.desktop_path(desktop.DEV_APP_ID).exists())
        self.assertIn(_("uninstall.item.shortcuts"), window._status.text())

    def test_a_recording_kept_elsewhere_goes_on(self):
        from silux.registro import SensorLog

        window = self._window()
        page = window.monitor_page
        page._registro = SensorLog(self.home / "Escritorio" / "now.csv")
        page._registro.open(window._last_snapshot)
        self.addCleanup(page._registro.close)
        self._asked(window, uninstall.Choices(saved=True))
        self.assertTrue(page._registro.active)

    def test_nor_do_the_recordings_and_one_under_way_ends(self):
        from silux.registro import SensorLog, folder, suggested_name

        window = self._window()
        page = window.monitor_page
        page._registro = SensorLog(folder() / suggested_name())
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
        self.assertEqual(first, "Se ha quitado: los accesos directos, las preferencias, el historial, "
                                "las pruebas y el registro de fallos.")
        self.assertEqual(second, "Se ha quitado: el programa.\n" + _("uninstall.done.trash"))

    def test_what_it_says_when_only_part_went(self):
        from PySide6.QtWidgets import QMessageBox

        from silux.ui import app

        qt.app()
        self._file(".config", "silux", "settings.json")
        for n in range(8):
            self._file(".config", "silux", f"mine-{n}")
        self._file(".local", "share", "silux", "registros", "silux-20261226-1200.csv")
        appimage = self._file("AppImages", "s.AppImage")
        sent, move = [], uninstall.Trash._move

        def only_the_recording(trash, path):
            if path.suffix != ".csv":
                raise OSError("no trash here")
            sent.append(path)
            move(trash, path)

        with mock.patch.object(uninstall.Trash, "_move", only_the_recording), \
             mock.patch.object(QMessageBox, "warning") as warned, \
             mock.patch.object(QMessageBox, "information") as said:
            app._remove_silux(uninstall.Choices(program=appimage, data=True, saved=True, helper=True))
        said.assert_not_called()
        self.assertEqual(len(sent), 1)
        self.assertEqual(warned.call_args.args[2].splitlines(), [
            "Se ha quitado: las grabaciones y los informes, los permisos de administrador.",
            "No se ha podido quitar todo. Queda por quitar: las preferencias, el historial, las pruebas y "
            "el registro de fallos, el programa.",
            "Algo no se ha podido enviar a la papelera y sigue donde estaba.",
            _("uninstall.done.trash"),
            "No se ha tocado lo que puede ser tuyo: " + ", ".join(
                f"~/.config/silux/mine-{n}" for n in range(6)) + " y 2 más."])
        self.assertTrue(appimage.exists())

    def test_what_it_says_without_a_trash(self):
        from PySide6.QtWidgets import QMessageBox

        from silux.ui import app

        qt.app()
        kept = self._file(".config", "silux", "settings.json")
        with mock.patch.object(uninstall.Trash, "_move", side_effect=OSError("no trash here")), \
             mock.patch.object(QMessageBox, "warning") as warned:
            app._remove_silux(uninstall.Choices(data=True))
        # Nothing went, so nothing is said of the trash's contents.
        self.assertEqual(warned.call_args.args[2].splitlines(), [
            "No se ha podido quitar todo. Queda por quitar: las preferencias, el historial, las pruebas y "
            "el registro de fallos.",
            "No se ha podido usar la papelera, y Silux no borra nada sin ella."])
        self.assertTrue(kept.exists())

    def test_what_it_says_when_a_link_of_the_user_s_stays(self):
        from PySide6.QtWidgets import QMessageBox

        from silux.ui import app

        qt.app()
        target = self._file("disk", "silux.db")
        link = history.data_dir() / "silux.db"
        link.parent.mkdir(parents=True)
        link.symlink_to(target)
        with mock.patch.object(QMessageBox, "information") as said:
            app._remove_silux(uninstall.Choices(data=True))
        # It isn't true that the history went.
        self.assertEqual(said.call_args.args[2].splitlines(), [
            "Se ha quitado solo en parte: las preferencias, el historial, las pruebas y el registro de "
            "fallos.",
            "No se ha tocado lo que puede ser tuyo: ~/.local/share/silux/silux.db."])
        self.assertTrue(link.is_symlink() and target.exists())

    def test_opened_again_while_it_closed_nothing_goes(self):
        from PySide6.QtWidgets import QMessageBox

        from silux.ui import app

        qt.app()
        appimage = self._file("AppImages", "s.AppImage")
        kept = self._file(".config", "silux", "settings.json")
        with mock.patch.object(presence, "others", return_value=True), \
             mock.patch.object(QMessageBox, "information") as said:
            app._remove_silux(uninstall.Choices(program=appimage, data=True, helper=True))
        # The permissions had gone already, and it says so.
        self.assertEqual(said.call_args.args[2],
                         "Se ha quitado: los permisos de administrador.\n" + _("uninstall.open"))
        self.assertTrue(appimage.exists() and kept.exists())

    def test_it_says_it_is_open_before_writing_anything(self):
        from silux import logfile
        from silux.ui import app

        order = []
        with mock.patch.object(presence, "announce", side_effect=lambda: order.append("open")), \
             mock.patch.object(logfile, "start", side_effect=lambda **_: order.append("log")), \
             mock.patch.object(logfile, "say_line"), \
             mock.patch("signal.signal"), \
             mock.patch.object(app, "_run", return_value=0):
            app.main([])
        self.assertEqual(order, ["open", "log"])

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

    def test_an_update_begun_during_the_password_stops_it(self):
        from PySide6.QtWidgets import QMessageBox

        from silux.ui.background import CommandResult

        window = self._window()
        window._pending_uninstall = uninstall.Choices(helper=True, data=True)
        window._installing = object()
        with mock.patch.object(window, "close") as close, \
             mock.patch.object(QMessageBox, "information") as said:
            window._helper_gone_for_uninstall(CommandResult(0))
        window._installing = None
        close.assert_not_called()
        self.assertEqual(said.call_args.args[2],
                         "Se ha quitado: los permisos de administrador.\n" + _("uninstall.updating"))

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
