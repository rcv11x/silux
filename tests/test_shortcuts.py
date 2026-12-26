"""«Accesos directos» in Settings: one switch each, and an AppImage that stays put.

It was a badge, a switch for the desktop and a separate «Añadir» button, with
the AppImage's path in the main text. Now each shortcut has its switch and is
applied at once; the path goes small. And a shortcut to an AppImage in
Downloads breaks the day that folder is emptied, so turning one on asks where
to keep Silux, proposing to move it to ~/AppImages and open it from there.
"""

import errno
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest
from typing import Optional
from unittest import mock

from silux import desktop
from silux.i18n import _
from tests import qt

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


def running_from(path) -> dict:
    """What an AppImage's runtime and its AppRun leave in the environment."""
    return {"APPIMAGE": str(path), "SILUX_APPDIR": str(desktop.ROOT)}


ENTRIES = pathlib.Path(__file__).parent / "fixtures" / "entries"


def former_entry(version, path, mode="appimage") -> str:
    """The entry an earlier version wrote, by its own code, with that path."""
    form = {"2026.12.1": "0.4.0rc11", "2026.12.26": "2026.12.4"}.get(version, version)
    text = (ENTRIES / f"{form}-{mode}.desktop").read_text(encoding="utf-8")
    return text.replace('"/home/ana/Mis programas/silux.AppImage"', str(path)).replace(
        "/home/ana/Mis programas/silux.AppImage", str(path))


def changed(text, path) -> str:
    """An entry as a user may leave it: its name, its icon, an option, a
    variable, a line of their own and an action."""
    return (text.replace("Name=Silux", "Name=Mi Silux").replace("Icon=silux", "Icon=/home/ana/mio.png")
            .replace(f"Exec={path}", f"Exec=env QT_SCALE_FACTOR=2 {path} --compact %U", 1)
            + "X-Mine=1\n\n[Desktop Action Terminal]\nName=En la terminal\nExec=konsole -e top\n")


class _FakeHome(unittest.TestCase):
    """HOME, the data folder and the desktop folder, all in a temporary one."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = pathlib.Path(tmp.name)
        (self.home / "config").mkdir()
        (self.home / "config" / "user-dirs.dirs").write_text(
            f'XDG_DESKTOP_DIR="{self.home}/Escritorio"\nXDG_DOWNLOAD_DIR="$HOME/Descargas"\n')
        for patch in (mock.patch.dict(os.environ, {"HOME": str(self.home),
                                                   "XDG_DATA_HOME": str(self.home / "data"),
                                                   "XDG_CONFIG_HOME": str(self.home / "config")}),
                      mock.patch.object(desktop, "FSTAB", self.home / "fstab"),
                      mock.patch.object(desktop, "refresh_caches")):
            patch.start()
            self.addCleanup(patch.stop)

    def appimage(self, folder="Descargas", name="silux-x86_64.AppImage", content=b"silux"):
        path = self.home / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        path.chmod(0o755)
        return path


@unittest.skipIf(QApplication is None, "no PySide6")
class TestEachShortcutOnItsOwn(_FakeHome):

    def setUp(self):
        super().setUp()
        qt.app()
        self.launcher = desktop.current_launcher({"APPIMAGE": str(self.appimage())})

    def _there(self):
        return (desktop.desktop_path().exists(), desktop.shortcut_path().exists(),
                desktop.scalable_path().exists())

    def test_menu_desktop_both_and_none(self):
        for menu, on_desktop in ((True, False), (False, True), (True, True), (False, False)):
            with self.subTest(menu=menu, desktop=on_desktop):
                desktop.set_shortcuts(menu, on_desktop, self.launcher)
                self.assertEqual(self._there(), (menu, on_desktop, menu or on_desktop))


class TestWhoseAnEntryIs(_FakeHome):

    def setUp(self):
        super().setUp()
        self.path = self.appimage("Mis programas")
        self.this = desktop.current_launcher({"APPIMAGE": str(self.path)})
        self.entry = desktop.desktop_path()
        self.entry.parent.mkdir(parents=True)

    def _changes(self, text):
        yield text.replace("Name=Silux", "Name=Mi Silux", 1)
        yield text.replace("Icon=", "Icon=mine-", 1)
        yield text.replace("Terminal=false", "Terminal=true")
        yield re.sub(r"^(Exec=.*)$", r"\1 --compact", text, flags=re.M)
        yield re.sub(r"^Exec=", "Exec=env A=1 ", text, flags=re.M)
        yield text + "NoDisplay=true\n"
        yield text + "\n[Desktop Action a]\nName=a\nExec=true\n"

    def test_the_versions_before_the_print(self):
        # The nine texts, of the three forms there have been, for an
        # AppImage, a package and the source.
        entries = sorted(ENTRIES.iterdir())
        self.assertEqual(len(entries), 9)
        for file in entries:
            text = file.read_text(encoding="utf-8")
            with self.subTest(file=file.name):
                self.assertTrue(desktop.by_silux(text))
                for new in self._changes(text):
                    self.assertNotEqual(new, text)
                    self.assertFalse(desktop.by_silux(new), new)

    def test_this_one_s(self):
        for launcher in (self.this, desktop.current_launcher({}),
                         desktop.Launcher("package", desktop.APP_ID, "Silux", "Silux", ("/usr/bin/silux-gui",))):
            text = desktop.written_text(launcher)
            self.assertTrue(desktop.by_silux(text))
            for new in (*self._changes(text), text.replace("X-Silux=", "X-Silux=0")):
                self.assertFalse(desktop.by_silux(new), new)
        # Without its line it isn't known, when in doubt.
        self.assertFalse(desktop.by_silux(re.sub(r"^X-Silux=.*\n", "", desktop.written_text(self.this),
                                                 flags=re.M)))

    def test_with_another_template_it_is_still_known(self):
        self.entry.write_text(desktop.written_text(self.this))
        with mock.patch.object(desktop, "DESKTOP_TEMPLATE",
                               desktop.DESKTOP_TEMPLATE.replace("Terminal=false", "Terminal=false\nX-New=1")), \
             mock.patch.object(desktop, "_icons_up_to_date", return_value=True):
            self.assertEqual(desktop.stale_shortcuts(self.this), (True, False))
            desktop.repoint(self.this)
            self.assertEqual(self.entry.read_text(), desktop.written_text(self.this))
            self.assertIn("X-New=1", self.entry.read_text())

    def test_the_desktop_takes_the_two_lines(self):
        if shutil.which("desktop-file-validate") is None:
            self.skipTest("no desktop-file-validate")
        self.entry.write_text(desktop.written_text(self.this))
        done = subprocess.run(["desktop-file-validate", str(self.entry)], capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout), (0, ""))

    def test_only_the_path_changes_whatever_is_around_it(self):
        there = desktop.current_launcher({"APPIMAGE": "/new/a b/silux.AppImage"})
        old, new = f'"{self.path}"', '"/new/a b/silux.AppImage"'
        for before, after in (
                (old, new), (f"{old} --compact %U", f"{new} --compact %U"),
                (f"%f {old} %U -x", f"%f {new} %U -x"),
                (f"env A=1 B=2 {old}", f"env A=1 B=2 {new}"),
                (f"gamemoderun --config=/x/silux.conf {old} --page CPU",
                 f"gamemoderun --config=/x/silux.conf {new} --page CPU"),
                (f'{old} --name "100%% mío"', f'{new} --name "100%% mío"')):
            with self.subTest(before=before):
                text = f"[Desktop Entry]\nExec={before}\nTryExec=gamemoderun\nPath=/mine\nName=x\r\n"
                self.assertTrue(desktop.opens_this(text, self.this))
                self.assertEqual(desktop.pointed(text, there), text.replace(before, after))

    def test_from_the_source_to_an_appimage_and_back(self):
        source = desktop.Launcher("development", "silux-dev", "S", "S", ("/v/python", "-m", desktop.MODULE), "/repo")
        text = "[Desktop Entry]\nName=mine\nExec=/v/python -m silux.ui.app --compact\nPath=/repo\n"
        self.assertTrue(desktop.opens_this(text, source))
        there = desktop.pointed(text, self.this)
        self.assertEqual(there, f'[Desktop Entry]\nName=mine\nExec="{self.path}" --compact\nPath=\n')
        self.assertTrue(desktop.opens_this(there, self.this))

    def test_a_full_disk_leaves_the_one_there_was(self):
        self.entry.write_text(changed(desktop.written_text(self.this), self.path))
        before = self.entry.read_text()
        with mock.patch.object(desktop.os, "replace", side_effect=OSError(errno.ENOSPC, "full")), \
             self.assertRaises(OSError):
            desktop._replace_text(self.entry, "new", 0o755)
        self.assertEqual(self.entry.read_text(), before)
        self.assertEqual([path.name for path in self.entry.parent.iterdir()], [self.entry.name])


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTurningAChangedOne(_FakeHome):
    """The switches and «Usar esta AppImage», with an entry the user changed."""

    def setUp(self):
        super().setUp()
        qt.app()
        self.this = desktop.current_launcher({"APPIMAGE": str(self.appimage())})
        self.that = desktop.current_launcher({"APPIMAGE": str(self.appimage("Otra"))})
        desktop.set_shortcuts(True, False, self.that)
        self.entry = desktop.desktop_path()
        self.entry.write_text(changed(self.entry.read_text(), self.that.command[0]))

    def test_use_this_one_changes_only_the_path(self):
        before = self.entry.read_text()
        desktop.set_shortcuts(True, False, self.this, asked=("menu",))
        after = [line for line in self.entry.read_text().splitlines()
                 if not line.startswith(desktop.FILE_KEY)]
        self.assertEqual(after, [
            line.replace(self.that.command[0], self.this.command[0]) for line in before.splitlines()
            if not line.startswith(desktop.FILE_KEY)])
        self.assertEqual(desktop.status(self.this).state, "current")

    def test_byte_by_byte(self):
        # Line endings of Windows, and a name that isn't in UTF-8.
        raw = self.entry.read_bytes().replace(b"\n", b"\r\n").replace(b"X-Mine=1", "X-Mine=año".encode("latin-1"))
        self.entry.write_bytes(raw)
        desktop.set_shortcuts(True, False, self.this, asked=("menu",))
        mark = re.compile(rb"X-Silux-File=\S+")
        self.assertEqual(mark.sub(b"", self.entry.read_bytes()), mark.sub(b"", raw.replace(
            self.that.command[0].encode(), self.this.command[0].encode())))

    def test_one_that_opens_nothing_goes_to_the_trash(self):
        text = "[Desktop Entry]\nType=Link\nURL=https://example.org\n"
        self.entry.write_text(text)
        # Not by itself, on starting.
        self.assertFalse(desktop.repoint(self.this))
        self.assertEqual(self.entry.read_text(), text)
        desktop.set_shortcuts(True, False, self.this, asked=("menu",))
        self.assertEqual(self.entry.read_text(), desktop.written_text(self.this))
        trash = desktop.data_home() / "Trash" / "files"
        self.assertEqual([path.read_text() for path in trash.iterdir()], [text])

    def test_off_it_goes_to_the_trash_and_hidden_it_is_shown_again(self):
        text = self.entry.read_text()
        self.entry.write_text(text.replace("Terminal=false", "Terminal=false\nNoDisplay=true"))
        desktop.set_shortcuts(True, False, self.that, asked=("menu",))
        self.assertEqual(self.entry.read_text(), text)
        desktop.set_shortcuts(False, False, self.that, asked=("menu",))
        self.assertFalse(self.entry.exists())
        trash = desktop.data_home() / "Trash" / "files"
        self.assertEqual([path.read_text() for path in trash.iterdir()], [text])

    def test_one_of_silux_s_own_doesnt_fill_the_trash(self):
        self.entry.unlink()
        desktop.set_shortcuts(True, True, self.this)
        desktop.set_shortcuts(False, False, self.this)
        self.assertFalse((desktop.data_home() / "Trash").exists())

    def test_copied_to_another_disk_by_silux_it_follows_it(self):
        with mock.patch.object(desktop.os, "link", side_effect=OSError(errno.EXDEV, "cross-device")):
            moved = desktop.move_appimage(self.that.command[0], self.home / "Programas")
        there = desktop.current_launcher({"APPIMAGE": str(moved.path)})
        desktop.set_shortcuts(True, True, there, asked=("desktop",), former=self.that.command[0])
        self.assertIn(f"Exec=env QT_SCALE_FACTOR=2 {moved.path} --compact %U", self.entry.read_text())
        self.assertIn("Name=Mi Silux", self.entry.read_text())


@unittest.skipIf(QApplication is None, "no PySide6")
class TestWhatIsTheUsers(_FakeHome):
    """Writing the shortcuts, as moving and starting do, never goes over
    anything of the user's nor of another copy's."""

    def setUp(self):
        super().setUp()
        self.this = desktop.current_launcher({"APPIMAGE": str(self.appimage())})
        self.that = desktop.current_launcher({"APPIMAGE": str(self.appimage("Otra"))})

    def _linked(self, path, text="mine"):
        """`path`, a link to a file of the user's."""
        kept = self.home / "dotfiles" / path.name
        kept.parent.mkdir(exist_ok=True)
        kept.write_text(text)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        path.symlink_to(kept)
        return kept

    def test_an_icon_that_is_a_link_isnt_written_through(self):
        desktop.set_shortcuts(True, False, self.this)
        icons = [desktop.scalable_path(), desktop.icon_path(48)]
        kept = [self._linked(icon) for icon in icons]
        # On start, without asking; and by hand.
        self.assertEqual(desktop.stale_shortcuts(self.this), (False, False))
        desktop.desktop_path().write_text(former_entry("2026.12.1", self.this.command[0]))
        self.assertTrue(desktop.repoint(self.this))
        desktop.set_shortcuts(True, True, self.this)
        desktop.set_shortcuts(False, False, self.this)
        self.assertEqual([path.read_text() for path in kept], ["mine", "mine"])
        self.assertEqual([icon.is_symlink() for icon in icons], [True, True])

    def test_nor_an_entry(self):
        for name, path in (("menu", desktop.desktop_path()), ("desktop", desktop.shortcut_path())):
            with self.subTest(name=name):
                # One that opens nothing any more, which starting puts right.
                text = desktop.entry_text(self.that).replace("Otra", "Gone")
                kept = self._linked(path, text)
                self.assertFalse(desktop.repoint(self.this))
                other = "desktop" if name == "menu" else "menu"
                desktop.set_shortcuts(True, True, self.this, asked=(other,))
                for on in (True, False):
                    with self.assertRaises(desktop.DesktopError):
                        desktop.set_shortcuts(on, on, self.this, asked=(name,))
                self.assertEqual(kept.read_text(), text)
                self.assertTrue(path.is_symlink())
                path.unlink()

    def test_another_copy_s_isnt_changed_unless_asked(self):
        for name, other, path in (("menu", "desktop", desktop.shortcut_path()),
                                  ("desktop", "menu", desktop.desktop_path())):
            with self.subTest(asked=name):
                desktop.set_shortcuts(other == "menu", other == "desktop", self.that)
                before = path.read_text()
                desktop.set_shortcuts(True, True, self.this, asked=(name,))
                self.assertEqual(path.read_text(), before)
                desktop.set_shortcuts(True, True, self.this, asked=(other,))
                self.assertEqual(path.read_text(), desktop.written_text(self.this))
                desktop.set_shortcuts(False, False, self.this)

    def test_its_own_follows_it_when_it_moves(self):
        desktop.set_shortcuts(True, True, self.this)
        moved = desktop.move_appimage(self.this.command[0], self.home / "Programas")
        there = desktop.current_launcher({"APPIMAGE": str(moved.path)})
        desktop.set_shortcuts(True, True, there, asked=("menu",))
        for path in (desktop.desktop_path(), desktop.shortcut_path()):
            self.assertEqual(path.read_text(), desktop.written_text(there))

    def test_use_this_one_points_both_here(self):
        from tests.test_ajustes import _pagina

        desktop.set_shortcuts(True, True, self.that)
        with mock.patch.dict(os.environ, running_from(self.this.command[0])):
            page = _pagina(qt.app())
            self.addCleanup(page.deleteLater)
            page.refresh_desktop()
            self.assertEqual(page.desktop_state, "elsewhere")
            with mock.patch.object(type(page), "_ask_where", return_value=False):
                page.desktop_fix.click()
                page.wait_for_tasks()
                qt.app().processEvents()
            # Put right, there is nothing else to press.
            self.assertEqual(page.desktop_state, "current")
        for path in (desktop.desktop_path(), desktop.shortcut_path()):
            self.assertEqual(path.read_text(), desktop.written_text(self.this))

    def test_another_s_on_the_desktop_isnt_an_old_one(self):
        # The notice of «another version» with a button that changed nothing.
        desktop.set_shortcuts(False, True, self.that)
        desktop.set_shortcuts(True, True, self.this, asked=("menu",))
        self.assertEqual(desktop.status(self.this).state, "current")
        self._linked(desktop.shortcut_path(), "[Desktop Entry]\nExec=/bin/true\n")
        self.assertEqual(desktop.status(self.this).state, "current")

    def test_moved_to_another_submenu_it_stays_there(self):
        menu = desktop.kde_menu_file()
        menu.parent.mkdir(parents=True)
        name = "<Filename>silux.desktop</Filename>"
        text = f"<Menu><Exclude>{name}</Exclude><Menu><Include>{name}</Include></Menu></Menu>"
        menu.write_text(text)
        desktop.set_shortcuts(True, True, self.this)
        self.assertEqual(menu.read_text(), text)

    def test_one_hidden_on_the_desktop_stays(self):
        path = desktop.shortcut_path()
        path.parent.mkdir(parents=True)
        path.write_text(desktop.entry_text(self.this) + "Hidden=true\n")
        desktop.set_shortcuts(True, False, self.this)
        self.assertTrue(path.exists())

    def test_nor_the_former_name_s_if_it_is_a_link(self):
        path = desktop.desktop_path(desktop.LEGACY_ID)
        kept = self._linked(path, "[Desktop Entry]\nExec=python3 -m cpuz.ui.app\n")
        desktop.set_shortcuts(True, False, self.this)
        self.assertTrue(path.is_symlink() and kept.exists())

    def test_plasma_s_menu_file_may_be_a_link(self):
        menu = desktop.kde_menu_file()
        kept = self._linked(menu, "<Menu><Exclude><Filename>silux.desktop</Filename></Exclude></Menu>")
        desktop.set_shortcuts(True, False, self.this)
        self.assertTrue(menu.is_symlink())
        self.assertEqual(kept.read_text(), "<Menu></Menu>")

    def test_with_a_link_in_the_way_it_isnt_moved_either(self):
        from tests.test_ajustes import _pagina

        page = _pagina(qt.app())
        self.addCleanup(page.deleteLater)
        self._linked(desktop.desktop_path())
        page._move_and_write(self.this.command[0], self.home / "Programas", True, False, ("menu",))
        page.wait_for_tasks()
        qt.app().processEvents()
        self.assertTrue(pathlib.Path(self.this.command[0]).exists())
        self.assertIn("es un enlace tuyo", page.menu_row.explicacion.text())


class TestMovingToAppImages(_FakeHome):

    def test_moved_when_it_can_be(self):
        old = self.appimage()
        moved = desktop.move_appimage(old, desktop.appimages_dir())
        self.assertEqual(moved.path, self.home / "AppImages" / old.name)
        self.assertFalse(moved.copied)
        self.assertFalse(old.exists())
        self.assertTrue(os.access(moved.path, os.X_OK))

    def test_never_over_another_file(self):
        other = self.appimage("AppImages", content=b"another one")
        moved = desktop.move_appimage(self.appimage(), desktop.appimages_dir())
        self.assertEqual(moved.path.name, "silux-x86_64-2.AppImage")
        self.assertEqual(other.read_bytes(), b"another one")

    def test_copied_across_file_systems(self):
        old = self.appimage()
        with mock.patch.object(desktop.os, "link", side_effect=OSError(errno.EXDEV, "cross-device")):
            moved = desktop.move_appimage(old, desktop.appimages_dir())
        self.assertTrue(moved.copied)
        self.assertTrue(old.exists())
        self.assertEqual(moved.path.read_bytes(), b"silux")
        self.assertTrue(os.access(moved.path, os.X_OK))

    def test_opened_through_a_link_the_link_stays(self):
        # The link is the user's, and so is where they keep the file.
        kept = self.appimage("Programas")
        link = self.home / "Descargas" / "silux.AppImage"
        link.parent.mkdir()
        link.symlink_to(kept)
        moved = desktop.move_appimage(link, desktop.appimages_dir())
        self.assertTrue(moved.copied)
        self.assertTrue(link.is_symlink() and kept.exists())
        self.assertFalse(os.path.samefile(moved.path, kept))

    def test_another_file_put_in_its_place_stays(self):
        old, link = self.appimage(), os.link

        def linked(source, target):
            link(source, target)
            pathlib.Path(source).unlink()
            pathlib.Path(source).write_bytes(b"mine")

        with mock.patch.object(desktop.os, "link", side_effect=linked):
            moved = desktop.move_appimage(old, desktop.appimages_dir())
        self.assertTrue(moved.copied)
        self.assertEqual((old.read_bytes(), moved.path.read_bytes()), (b"mine", b"silux"))

    def test_a_name_taken_by_a_broken_link(self):
        # `exists` says no and linking says yes: it went round for ever.
        (self.home / "AppImages").mkdir()
        broken = self.home / "AppImages" / "silux-x86_64.AppImage"
        broken.symlink_to(self.home / "gone")
        moved = desktop.move_appimage(self.appimage(), desktop.appimages_dir())
        self.assertEqual(moved.path.name, "silux-x86_64-2.AppImage")
        self.assertTrue(broken.is_symlink())

    def test_a_copy_cut_short_leaves_nothing_with_its_name(self):
        seen = []

        def cut(_source, _target, _size):
            seen.extend(path.name for path in desktop.appimages_dir().iterdir())
            raise OSError(errno.ENOSPC, "no space left")

        old = self.appimage()
        with mock.patch.object(desktop.os, "link", side_effect=OSError(errno.EXDEV, "cross-device")), \
             mock.patch.object(desktop.shutil, "copyfileobj", side_effect=cut), \
             self.assertRaises(OSError):
            desktop.move_appimage(old, desktop.appimages_dir())
        # Nor while it is being copied: a power cut leaves what there is then.
        self.assertEqual([name for name in seen if not name.endswith(".part")], [])
        self.assertEqual(list(desktop.appimages_dir().iterdir()), [])
        self.assertTrue(old.exists())

    def test_a_link_in_appimages_is_in_appimages(self):
        target = self.appimage()
        (self.home / "AppImages").mkdir()
        link = self.home / "AppImages" / "silux.AppImage"
        link.symlink_to(target)
        self.assertTrue(desktop.in_appimages(link))
        self.assertFalse(desktop.in_appimages(target))

    def test_copied_when_the_old_one_cannot_be_removed(self):
        old = self.appimage()
        with mock.patch.object(pathlib.Path, "unlink", side_effect=PermissionError):
            moved = desktop.move_appimage(old, desktop.appimages_dir())
        self.assertTrue(moved.copied)
        self.assertTrue(old.exists())


class TestDestination(_FakeHome):

    def test_where_it_would_land(self):
        old = self.appimage()
        folder = self.home / "Programas"
        self.assertEqual(desktop.destination(old, folder), folder / old.name)
        self.assertFalse(folder.exists())

    def test_the_folder_it_is_already_in(self):
        old = self.appimage()
        self.assertEqual(desktop.destination(old, old.parent), old)

    def test_a_taken_name(self):
        self.appimage("Programas", content=b"another one")
        self.assertEqual(desktop.destination(self.appimage(), self.home / "Programas").name,
                         "silux-x86_64-2.AppImage")


class TestWhereFilesDontLast(_FakeHome):

    def _emptied(self, path):
        return desktop.gets_emptied(path)

    def test_downloads_in_its_own_language_and_what_is_in_it(self):
        self.assertTrue(self._emptied(self.home / "Descargas" / "s.AppImage"))
        self.assertTrue(self._emptied(self.home / "Descargas" / "silux" / "s.AppImage"))
        for folder in ("AppImages", "Programas", "Descargas viejas", "."):
            self.assertFalse(self._emptied(self.home / folder / "s.AppImage"), folder)

    def test_without_user_dirs_it_is_downloads(self):
        (self.home / "config" / "user-dirs.dirs").unlink()
        self.assertTrue(self._emptied(self.home / "Downloads" / "s.AppImage"))
        self.assertFalse(self._emptied(self.home / "Descargas" / "s.AppImage"))

    def test_downloads_turned_off_is_not_the_whole_home(self):
        (self.home / "config" / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/"\n')
        self.assertFalse(self._emptied(self.home / "s.AppImage"))
        self.assertFalse(self._emptied(self.home / "Programas" / "s.AppImage"))

    def test_the_systems_temporary_folders(self):
        with mock.patch.dict(os.environ, {"HOME": "/home/user", "XDG_RUNTIME_DIR": "/run/user/1000",
                                          "TMPDIR": "/scratch"}):
            for path in ("/tmp/s.AppImage", "/var/tmp/a/s.AppImage", "/run/user/1000/s.AppImage",
                         "/scratch/s.AppImage"):
                self.assertTrue(self._emptied(path), path)
            for path in ("/opt/s.AppImage", "/home/user/tmp/s.AppImage", "/tmpfs/s.AppImage"):
                self.assertFalse(self._emptied(path), path)

    def test_a_link_to_downloads(self):
        (self.home / "Descargas").mkdir()
        (self.home / "bajadas").symlink_to(self.home / "Descargas")
        self.assertTrue(self._emptied(self.home / "bajadas" / "s.AppImage"))


class TestWhoseAppImageItIs(_FakeHome):

    def test_anothers_isnt_moved_nor_put_in_the_menu(self):
        # In the terminal of an editor that is an AppImage, it is the editor's.
        editor = self.appimage(name="editor.AppImage")
        inherited = {"APPIMAGE": str(editor), "APPDIR": "/tmp/.mount_editor"}
        for extra in ({}, {"SILUX_APPDIR": str(desktop.ROOT)}):
            with self.subTest(extra=extra), mock.patch.dict(os.environ, {**inherited, **extra}):
                self.assertEqual(desktop.current_launcher().mode, "development")

    def test_its_own_is(self):
        path = self.appimage()
        with mock.patch.dict(os.environ, running_from(path)):
            self.assertEqual(desktop.current_launcher().command, (str(path),))


class TestOpeningItAgain(unittest.TestCase):

    def test_without_what_this_mount_added(self):
        env = {"APPDIR": "/tmp/.mount_abc", "APPIMAGE": "/home/u/Descargas/s.AppImage",
               "ARGV0": "s", "OWD": "/home/u", "PYTHONHOME": "/tmp/.mount_abc/usr",
               "PYTHONPATH": "/tmp/.mount_abc/usr/lib/python:/home/u/mine",
               "LD_LIBRARY_PATH": "/tmp/.mount_abc/usr/lib", "LANG": "es_ES.UTF-8"}
        clean = desktop.relaunch_environment(env)
        self.assertEqual(clean, {"PYTHONPATH": "/home/u/mine", "LANG": "es_ES.UTF-8"})


@unittest.skipIf(QApplication is None, "no PySide6")
class TestInSettings(_FakeHome):

    def setUp(self):
        super().setUp()
        self.app = qt.app()
        from tests.test_ajustes import _pagina
        self.page = _pagina(self.app)
        self.addCleanup(self.page.deleteLater)

    def _wait(self):
        if self.page._tarea is not None:
            self.page._tarea.wait()
        for _turn in range(5):
            self.app.processEvents()

    def test_two_switches_applied_at_once_and_no_add_button(self):
        self.assertEqual(self.page.desktop_state, "missing")
        self.assertFalse(hasattr(self.page, "desktop_add"))
        self.page.menu_switch.setChecked(True)
        self._wait()
        self.assertTrue(desktop.desktop_path("silux-dev").is_file())
        self.page.desktop_shortcut.setChecked(True)
        self._wait()
        self.assertTrue(desktop.shortcut_path("silux-dev").is_file())
        self.page.menu_switch.setChecked(False)
        self._wait()
        self.assertFalse(desktop.desktop_path("silux-dev").exists())
        self.assertTrue(desktop.shortcut_path("silux-dev").is_file())
        self.assertTrue(desktop.scalable_path("silux-dev").is_file())

    def _as_appimage(self, folder="Descargas"):
        path = self.appimage(folder)
        patch = mock.patch.dict(os.environ, running_from(path))
        patch.start()
        self.addCleanup(patch.stop)
        self.page.refresh_desktop()
        return path

    def test_the_path_goes_small_not_in_the_main_text(self):
        path = self._as_appimage()
        self.assertEqual(self.page.desktop_path.text(),
                         _("settings.shortcut.path").format(ruta="~/Descargas/" + path.name))
        self.assertEqual(self.page.desktop_path.toolTip(), str(path))
        self.assertNotIn("Descargas", self.page.menu_row.explicacion.text())

    def test_move_and_add_moves_points_there_and_opens_it_again(self):
        old = self._as_appimage()
        opened = []
        self.page.relaunch_requested.connect(opened.append)
        with mock.patch.object(type(self.page), "_ask_where",
                               return_value=self.home / "Programas"):
            self.page.menu_switch.setChecked(True)
            self._wait()
        new = self.home / "Programas" / old.name
        self.assertTrue(new.is_file())
        self.assertFalse(old.exists())
        self.assertIn(f"Exec={new}", desktop.desktop_path().read_text())
        self.assertEqual(opened, [str(new)])

    def test_left_where_it_is_it_warns_only_where_files_dont_last(self):
        for folder, warned in (("Descargas", True), ("Programas", False)):
            with self.subTest(folder=folder):
                old = self._as_appimage(folder)
                with mock.patch.object(type(self.page), "_ask_where", return_value=False):
                    self.page._set_shortcuts(True, False, ask=True)
                    self._wait()
                self.assertIn(f"Exec={old}", desktop.desktop_path().read_text())
                self.assertFalse((self.home / "AppImages").exists())
                self.assertIs(self.page.desktop_fragile.isVisibleTo(self.page), warned)

    def test_with_a_shortcut_to_this_copy_it_doesnt_ask_again(self):
        self._as_appimage("Programas")
        with mock.patch.object(type(self.page), "_ask_where", return_value=False) as ask:
            self.page.menu_switch.setChecked(True)
            self._wait()
            self.page.desktop_shortcut.setChecked(True)
            self._wait()
            ask.assert_called_once()
            self.assertTrue(desktop.shortcut_path().is_file())
            # Both off, it is a first time again.
            self.page.menu_switch.setChecked(False)
            self._wait()
            self.page.desktop_shortcut.setChecked(False)
            self._wait()
            self.page.menu_switch.setChecked(True)
            self._wait()
            self.assertEqual(ask.call_count, 2)

    def test_with_a_shortcut_to_another_copy_it_asks(self):
        self._as_appimage("Programas")
        other = self.appimage("Otra")
        desktop.set_shortcuts(True, False, desktop.current_launcher({"APPIMAGE": str(other)}))
        self.page.refresh_desktop()
        self.assertFalse(self.page.desktop_fragile.isVisibleTo(self.page))
        with mock.patch.object(type(self.page), "_ask_where", return_value=None) as ask:
            self.page.desktop_shortcut.setChecked(True)
            self._wait()
        ask.assert_called_once()

    def test_another_appimage_in_the_menu_is_named_by_its_path(self):
        from silux import render

        mine = self._as_appimage()
        other = self.appimage("AppImages")
        desktop.set_shortcuts(True, False, desktop.current_launcher({"APPIMAGE": str(other)}))
        self.page.refresh_desktop()
        self.assertEqual(self.page.menu_row.explicacion.text(),
                         "La entrada del menú abre otra AppImage: "
                         f"{render.home_path(other)}.")
        self.assertEqual(self.page.desktop_fix.text(), _("settings.shortcut.fix"))
        self.assertEqual(_("settings.shortcut.fix"), "Usar esta AppImage")
        self.assertEqual(self.page.desktop_path.text(),
                         f"AppImage en uso: {render.home_path(mine)}")

    def test_what_is_not_an_appimage_is_not_called_one(self):
        # The menu opens an installed package's Silux: not «another AppImage».
        from silux import render

        self._as_appimage()
        script = self.home / "bin" / "silux-gui"
        script.parent.mkdir()
        script.write_text("#!/bin/sh\n")
        script.chmod(0o755)
        package = desktop.Launcher("package", desktop.APP_ID, "Silux", "Silux", (str(script),))
        desktop.set_shortcuts(True, False, package)
        self.page.refresh_desktop()
        self.assertEqual(self.page.desktop_state, "elsewhere")
        self.assertEqual(self.page.menu_row.explicacion.text(),
                         f"La entrada del menú abre otra copia de Silux: {render.home_path(script)}.")

    def test_closing_the_question_changes_nothing(self):
        self._as_appimage()
        with mock.patch.object(type(self.page), "_ask_where", return_value=None):
            self.page.menu_switch.setChecked(True)
            self._wait()
        self.assertFalse(desktop.desktop_path().exists())
        self.assertFalse(self.page.menu_switch.isChecked())

    def test_moved_it_opens_again_even_if_a_shortcut_failed(self):
        old = self._as_appimage()
        opened = []
        self.page.relaunch_requested.connect(opened.append)
        with mock.patch.object(type(self.page), "_ask_where",
                               return_value=self.home / "AppImages"), \
             mock.patch.object(desktop, "set_shortcuts", side_effect=OSError("disk full")):
            self.page.menu_switch.setChecked(True)
            self._wait()
        self.assertEqual(opened, [str(self.home / "AppImages" / old.name)])

    def test_pointing_them_here_asks_too(self):
        old = self._as_appimage()
        other = desktop.current_launcher({"APPIMAGE": str(self.appimage("Otra"))})
        desktop.set_shortcuts(True, False, other)
        self.page.refresh_desktop()
        self.assertEqual(self.page.desktop_state, "elsewhere")
        with mock.patch.object(type(self.page), "_ask_where", return_value=False) as ask:
            self.page.desktop_fix.click()
            self._wait()
        ask.assert_called_once()
        self.assertIn(f"Exec={old}", desktop.desktop_path().read_text())

    def test_the_folder_chooser_opened_from_here_is_not_see_through(self):
        # The sheet makes the grandchildren of a scroll area transparent, and
        # the page is one: a chooser two windows below it came up black.
        from PySide6.QtGui import QColor, QPalette
        from PySide6.QtWidgets import QFileDialog

        from silux.ui import theme

        from PySide6.QtWidgets import QMainWindow

        self._as_appimage()
        window = QMainWindow()      # the page lives in one
        self.addCleanup(window.deleteLater)
        window.setCentralWidget(self.page)
        self.addCleanup(self.page.setParent, None)
        self.addCleanup(self.app.setPalette, self.app.palette())
        self.addCleanup(self.app.setStyleSheet, self.app.styleSheet())
        palette = QPalette(self.app.palette())
        palette.setColor(QPalette.ColorRole.Window, QColor("#ff0000"))
        self.app.setPalette(palette)
        self.app.setStyleSheet(theme.stylesheet(theme.LIGHT))
        seen = []

        def open_the_chooser(dialog):
            chooser = QFileDialog(dialog)
            chooser.setOption(QFileDialog.Option.DontUseNativeDialog)
            chooser.show()
            seen.append(chooser.grab().toImage().pixelColor(2, 2).name())
            chooser.close()

        with mock.patch("silux.ui.dialogs.MoveAppImageDialog.exec", open_the_chooser):
            self.page.menu_switch.setChecked(True)
        self.assertEqual(seen, ["#ff0000"])

    def test_already_in_appimages_it_does_not_ask(self):
        path = self.appimage("AppImages")
        with mock.patch.dict(os.environ, running_from(path)), \
             mock.patch.object(type(self.page), "_ask_where") as ask:
            self.page.refresh_desktop()
            self.page.menu_switch.setChecked(True)
            self._wait()
            ask.assert_not_called()


# What Plasma's menu editor writes when an entry is deleted: the .desktop
# stays, and its name goes into an <Exclude> of its submenu.
KMENUEDIT = """<!DOCTYPE Menu PUBLIC '-//freedesktop//DTD Menu 1.0//EN' 'http://www.freedesktop.org/standards/menu-spec/1.0/menu.dtd'>
<Menu>
 <Menu>
  <Name>System</Name>
  <Layout>
   <Merge type="menus"/>
   <Merge type="files"/>
  </Layout>
  <Exclude>
   <Filename>silux.desktop</Filename>
   <Filename>other.desktop</Filename>
  </Exclude>
 </Menu>
 <Menu>
  <Name>Utilities</Name>
  <Exclude>
   <Filename>silux.desktop</Filename>
  </Exclude>
 </Menu>
</Menu>
"""


def _glib_try_exec(entry: pathlib.Path) -> Optional[str]:
    """TryExec as GLib reads it (GNOME's menus), or what went wrong reading
    it. None only when GLib cannot be imported here."""
    python = "/usr/bin/python3"
    probe = "import gi; gi.require_version('Gio', '2.0'); from gi.repository import Gio"
    if not os.path.exists(python) or subprocess.run(
            [python, "-I", "-c", probe], capture_output=True, timeout=30).returncode != 0:
        return None
    code = (probe + "\nimport sys\napp = Gio.DesktopAppInfo.new_from_filename(sys.argv[1])\n"
            "try:\n    print(app.get_string('TryExec') if app else 'not loaded')\n"
            "except Exception as error:\n    print('error:', error)")
    result = subprocess.run([python, "-I", "-c", code, str(entry)],
                            capture_output=True, text=True, timeout=30)
    return result.stdout.rstrip("\n") or result.stderr


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTryExec(_FakeHome):

    def setUp(self):
        super().setUp()
        qt.app()
        # A space and a backslash: the value is read back with its escapes.
        self.path = self.appimage(folder="Mis cosas/a\\b", name="Silux x86_64.AppImage")
        desktop.set_shortcuts(True, False, desktop.current_launcher({"APPIMAGE": str(self.path)}))

    def test_it_names_the_appimage(self):
        escaped = str(self.path).replace("\\", "\\\\")
        self.assertIn(f"TryExec={escaped}\n", desktop.desktop_path().read_text())

    def test_a_real_reader_gets_the_appimage_back(self):
        read = _glib_try_exec(desktop.desktop_path())
        if read is None:
            self.skipTest("no GLib from Python here")
        self.assertEqual(read, str(self.path))


@unittest.skipIf(QApplication is None, "no PySide6")
class TestMovedByTheUser(_FakeHome):
    """Moved by hand, the shortcuts follow it the next time it opens."""

    def setUp(self):
        super().setUp()
        self.app = qt.app()
        self.old = self.appimage()
        desktop.set_shortcuts(True, True, desktop.current_launcher({"APPIMAGE": str(self.old)}))
        self.new = self.home / "Programas" / self.old.name
        self.new.parent.mkdir()

    def _open_from(self, path):
        from silux import settings
        from silux.ui.app import MainWindow

        with mock.patch.dict(os.environ, running_from(path)):
            window = MainWindow(settings.Preferences().normalized())
            self.addCleanup(window.deleteLater)
            window.settings_page.wait_for_tasks()
            for _turn in range(5):
                self.app.processEvents()
            state = desktop.status()
            window.settings_page.wait_for_tasks()
        return state

    def test_both_follow_it_without_asking(self):
        os.rename(self.old, self.new)
        with mock.patch("silux.ui.dialogs.MoveAppImageDialog.exec") as asked:
            state = self._open_from(self.new)
        asked.assert_not_called()
        self.assertEqual(state.state, "current")
        self.assertIn(f"Exec={self.new}", desktop.desktop_path().read_text())
        self.assertIn(f"Exec={self.new}", desktop.shortcut_path().read_text())

    def test_one_from_an_older_version_is_brought_up_to_date(self):
        launcher = desktop.current_launcher({"APPIMAGE": str(self.old)})
        for version in ("0.4.0rc1", "0.4.0rc11"):
            with self.subTest(version=version):
                desktop.desktop_path().write_text(former_entry(version, self.old))
                self.assertEqual(desktop.status(launcher).state, "outdated")
                self.assertEqual(self._open_from(self.old).state, "current")
                self.assertEqual(desktop.desktop_path().read_text(), desktop.written_text(launcher))

    def test_after_an_update_it_still_follows_it(self):
        # Another file in its place, and moved by hand later. Nothing of what
        # is seen changes with the update, so the desktop isn't told.
        update = self.old.with_name("new.part")
        update.write_bytes(b"silux, the next")
        update.chmod(0o755)
        os.replace(update, self.old)
        with mock.patch.object(desktop, "refresh_caches") as told:
            self._open_from(self.old)
        told.assert_not_called()
        os.rename(self.old, self.new)
        self.assertEqual(self._open_from(self.new).state, "current")
        self.assertIn(f"Exec={self.new}", desktop.desktop_path().read_text())

    def test_what_the_user_changed_stays_as_it_is(self):
        # In place, not a byte; moved, only the path.
        entry = desktop.desktop_path()
        entry.write_text(changed(entry.read_text(), self.old))
        entry.chmod(0o600)
        before = entry.read_text()
        self.assertEqual(self._open_from(self.old).state, "current")
        self.assertEqual(entry.read_text(), before)
        os.rename(self.old, self.new)
        self.assertEqual(self._open_from(self.new).state, "current")
        after = entry.read_text()
        self.assertEqual(after, before.replace(str(self.old), str(self.new)))
        self.assertEqual(entry.stat().st_mode & 0o777, 0o600)
        self.assertIn("Name=Mi Silux", after)
        self.assertIn(f"Exec=env QT_SCALE_FACTOR=2 {self.new} --compact %U", after)

    def _entries(self):
        """As this version writes it, as the user may leave it and as a
        published one did, each in the menu and on the desktop."""
        text = desktop.desktop_path().read_text()
        for entry in (text, changed(text, self.old), former_entry("2026.12.26", self.old)):
            for path in (desktop.desktop_path(), desktop.shortcut_path()):
                path.write_text(entry)
            with self.subTest(entry=entry[:120]):
                yield entry

    def test_a_new_version_downloaded_by_hand(self):
        # Another file, in another folder, and the old one removed: its
        # folder is still there.
        self.new.write_bytes(b"silux, the next")
        self.new.chmod(0o755)
        self.old.unlink()
        there = desktop.current_launcher({"APPIMAGE": str(self.new)})
        for entry in self._entries():
            state = self._open_from(self.new)
            self.assertEqual((state.state, state.lost), ("current", ""))
            for path in (desktop.desktop_path(), desktop.shortcut_path()):
                after = path.read_text()
                if "Mi Silux" in entry:
                    # Only the path, and which file it is.
                    marks = re.compile(f"^{desktop.FILE_KEY}.*$", re.M)
                    self.assertEqual(marks.sub("", after),
                                     marks.sub("", entry.replace(str(self.old), str(self.new))))
                else:
                    self.assertEqual(after, desktop.written_text(there))

    def _left_alone(self):
        for entry in self._entries():
            state = self._open_from(self.new)
            self.assertEqual((state.state, state.lost), ("broken", str(self.old)))
            # Nor by turning the other one on, or moving this one.
            there = desktop.current_launcher({"APPIMAGE": str(self.new)})
            desktop.set_shortcuts(True, True, there, asked=())
            self.assertEqual([desktop.desktop_path().read_text(), desktop.shortcut_path().read_text()],
                             [entry, entry])

    def test_a_copy_on_a_disk_that_isnt_mounted_is_left_alone(self):
        # Its folder isn't there. Even one copied with its times: it isn't
        # the same file.
        shutil.copy2(self.old, self.new)
        self.old.unlink()
        self.old.parent.rmdir()
        self._left_alone()

    def test_nor_one_on_a_disk_of_fstab_whose_folder_is_there(self):
        # /mnt/games, empty with nothing mounted on it.
        shutil.copy2(self.old, self.new)
        self.old.unlink()
        folder = str(self.old.parent).replace(" ", "\\040")
        (self.home / "fstab").write_text(
            f"# a comment\nUUID=1 / btrfs defaults 0 0\nUUID=2 {folder} ext4 noauto 0 2\nUUID=3 none swap sw 0 0\n")
        self._left_alone()
        # Mounted, the file was removed.
        with mock.patch.object(desktop.os.path, "ismount", return_value=True):
            self.assertEqual(self._open_from(self.new).state, "current")

    def test_settings_says_which_one_isnt_found_and_puts_it_right(self):
        from tests.test_ajustes import _pagina

        shutil.copy2(self.old, self.new)
        self.old.unlink()
        self.old.parent.rmdir()
        for menu in (True, False):
            with self.subTest(menu=menu), mock.patch.dict(os.environ, running_from(self.new)):
                if not menu:
                    desktop.desktop_path().unlink()
                    desktop.shortcut_path().write_text(former_entry("2026.12.26", self.old))
                page = _pagina(self.app)
                self.addCleanup(page.deleteLater)
                page.refresh_desktop()
                said = _("settings.shortcut.broken").format(ruta="~/Descargas/" + self.old.name)
                self.assertEqual(page.shortcut_row.explicacion.text(), said)
                self.assertTrue(page.shortcut_row.explicacion.isVisibleTo(page))
                self.assertIs(page.menu_row.explicacion.text() == said, menu)
                self.assertTrue(page._arreglo.isVisibleTo(page))
                with mock.patch.object(type(page), "_ask_where", return_value=False):
                    page.desktop_fix.click()
                    page.wait_for_tasks()
                    self.app.processEvents()
                self.assertFalse(page.shortcut_row.explicacion.isVisibleTo(page))
                self.assertFalse(page._arreglo.isVisibleTo(page))
                self.assertIn(f"Exec={self.new}", desktop.shortcut_path().read_text())
                self.assertIs(desktop.desktop_path().exists(), menu)

    def test_a_copy_that_still_exists_is_left_alone(self):
        self.new.write_bytes(self.old.read_bytes())
        self.new.chmod(0o755)
        before = desktop.desktop_path().read_text()
        self.assertEqual(self._open_from(self.new).state, "elsewhere")
        self.assertEqual(desktop.desktop_path().read_text(), before)

    def test_one_the_user_deleted_is_not_brought_back(self):
        desktop.desktop_path().unlink()
        os.rename(self.old, self.new)
        self._open_from(self.new)
        self.assertFalse(desktop.desktop_path().exists())
        self.assertIn(f"Exec={self.new}", desktop.shortcut_path().read_text())

    def test_one_deleted_from_the_kde_menu_stays_deleted(self):
        menu = desktop.kde_menu_file()
        menu.parent.mkdir(parents=True)
        menu.write_text(KMENUEDIT)
        os.rename(self.old, self.new)
        self._open_from(self.new)
        self.assertIn(f"Exec={self.old}", desktop.desktop_path().read_text())
        self.assertEqual(menu.read_text(), KMENUEDIT)

    def test_from_the_code_nothing_is_touched(self):
        os.rename(self.old, self.new)
        before = desktop.desktop_path().read_text()
        self.assertEqual(desktop.stale_shortcuts(desktop.current_launcher({})), (False, False))
        self.assertEqual(desktop.desktop_path().read_text(), before)


@unittest.skipIf(QApplication is None, "no PySide6")
class TestDeletedByHand(_FakeHome):
    """Deleted from a terminal or the menu: not added, and nothing else said."""

    def setUp(self):
        super().setUp()
        self.app = qt.app()
        self.path = self.appimage("AppImages")
        patch = mock.patch.dict(os.environ, running_from(self.path))
        patch.start()
        self.addCleanup(patch.stop)
        desktop.set_shortcuts(True, True)
        from tests.test_ajustes import _pagina
        self.page = _pagina(self.app)
        self.addCleanup(self.page.deleteLater)

    def _quietly_off(self, switch):
        self.page.refresh_desktop()
        self.assertFalse(switch.isChecked())
        self.assertEqual(self.page._error_del_escritorio, "")
        self.assertFalse(self.page._arreglo.isVisibleTo(self.page))

    def test_from_a_terminal(self):
        desktop.desktop_path().unlink()
        self._quietly_off(self.page.menu_switch)
        self.assertEqual(self.page.menu_row.explicacion.text(), _("settings.shortcut.menu.help"))
        desktop.shortcut_path().unlink()
        self._quietly_off(self.page.desktop_shortcut)

    def test_hidden_with_nodisplay(self):
        entry = desktop.desktop_path()
        entry.write_text(entry.read_text() + "NoDisplay=true\n")
        self._quietly_off(self.page.menu_switch)

    def _wait(self):
        self.page.wait_for_tasks()
        for _turn in range(5):
            self.app.processEvents()

    def test_from_the_kde_menu_and_back(self):
        menu = desktop.kde_menu_file()
        menu.parent.mkdir(parents=True)
        menu.write_text(KMENUEDIT)
        self._quietly_off(self.page.menu_switch)
        self.page.menu_switch.setChecked(True)
        self._wait()
        self.assertTrue(self.page.menu_switch.isChecked())
        self.assertTrue(desktop.in_menu())
        text = menu.read_text()
        self.assertNotIn("<Filename>silux.desktop</Filename>", text)
        self.assertIn("<Filename>other.desktop</Filename>", text)
        self.assertNotIn("<Name>Utilities</Name>\n  <Exclude>", text)
        self.assertTrue(text.startswith("<!DOCTYPE Menu"))

    def test_moved_to_another_kde_submenu_is_still_there(self):
        menu = desktop.kde_menu_file()
        menu.parent.mkdir(parents=True)
        menu.write_text(KMENUEDIT.replace(" <Menu>\n  <Name>Utilities</Name>\n  <Exclude>",
                                          " <Menu>\n  <Name>Utilities</Name>\n  <Include>")
                        .replace("</Filename>\n  </Exclude>\n </Menu>\n</Menu>",
                                 "</Filename>\n  </Include>\n </Menu>\n</Menu>"))
        self.assertTrue(desktop.in_menu())


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheQuestion(_FakeHome):

    def setUp(self):
        super().setUp()
        qt.app()
        self.old = self.appimage()

    def _dialog(self):
        from silux.ui.dialogs import MoveAppImageDialog

        dialog = MoveAppImageDialog(str(self.old))
        self.addCleanup(dialog.deleteLater)
        return dialog

    @staticmethod
    def _shown(label):
        # Without the break points a long path wraps at.
        return label.text().replace("\u200b", "")

    def test_it_cant_be_maximized(self):
        # A fixed size is what takes the button away on every desktop.
        dialog = self._dialog()
        dialog.show()
        self.assertEqual(dialog.minimumSize(), dialog.maximumSize())

    def test_the_question_its_options_and_full_paths(self):
        from PySide6.QtWidgets import QLabel, QPushButton

        dialog = self._dialog()
        self.assertEqual(dialog.windowTitle(), "Crear acceso directo")
        texts = [w.text() for w in dialog.findChildren(QLabel)]
        self.assertIn("¿Dónde quieres guardar Silux?", texts)
        # A sentence to a line.
        self.assertIn("El acceso directo abrirá Silux desde esa carpeta.\n"
                      "Silux se moverá ahí y se volverá a abrir.", texts)
        self.assertEqual(dialog.leave_radio.text(), "Carpeta actual (no recomendada)")
        self.assertEqual(dialog.move_radio.text(), "Carpeta AppImages (recomendada)")
        self.assertTrue(dialog.move_radio.isChecked())
        # The recommended one goes first.
        layout = dialog.layout()
        options = [layout.itemAt(i).layout().itemAt(0).widget() for i in (2, 3)]
        self.assertEqual(options, [dialog.move_radio, dialog.leave_radio])
        # From the home folder, which has the user's name in it.
        self.assertEqual(self._shown(dialog.leave_path), f"~/Descargas/{self.old.name}")
        self.assertEqual(self._shown(dialog.move_path), f"~/AppImages/{self.old.name}")
        self.assertEqual(sorted(b.text() for b in dialog.findChildren(QPushButton)),
                         sorted(["No crear", "Crear", "Cambiar…"]))
        self.assertTrue(dialog.create_button.isDefault())
        # No warning: the heading, its line and the two paths.
        self.assertEqual(len(texts), 4)

    def test_reopening_is_announced_only_when_it_will_move(self):
        dialog = self._dialog()
        announced = "se volverá a abrir"
        dialog.leave_radio.setChecked(True)
        self.assertNotIn(announced, dialog.hint.text())
        dialog.move_radio.setChecked(True)
        self.assertIn(announced, dialog.hint.text())
        # The folder it is in already: nothing moves.
        with mock.patch("silux.ui.dialogs.QFileDialog.getExistingDirectory",
                        return_value=str(self.old.parent)):
            dialog.browse_button.click()
        self.assertNotIn(announced, dialog.hint.text())

    def test_it_says_so_where_the_shortcut_wont_last(self):
        warning = _("settings.shortcut.fragile")
        dialog = self._dialog()                             # from Downloads
        self.assertNotIn(warning, dialog.hint.text())       # to ~/AppImages
        dialog.leave_radio.setChecked(True)
        self.assertIn(warning, dialog.hint.text())
        # Moved from one folder that gets emptied to another.
        other = self.home / "Descargas" / "programas"
        other.mkdir()
        with mock.patch("silux.ui.dialogs.QFileDialog.getExistingDirectory", return_value=str(other)):
            dialog.browse_button.click()
        self.assertIn(warning, dialog.hint.text())
        # A folder the user keeps it in: as good as any other.
        self.old = self.appimage("Programas")
        dialog = self._dialog()
        self.assertEqual(dialog.leave_radio.text(), "Carpeta actual")
        dialog.leave_radio.setChecked(True)
        self.assertNotIn(warning, dialog.hint.text())

    def test_in_english(self):
        from silux import i18n

        with i18n.speaking("en"):
            dialog = self._dialog()
            self.assertEqual(dialog.windowTitle(), "Create shortcut")
            self.assertEqual(dialog.move_radio.text(), "AppImages folder (recommended)")
            self.assertEqual(dialog.create_button.text(), "Create")
            self.assertEqual(dialog.cancel_button.text(), "Don't create")

    def test_cancel_and_esc_change_nothing(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        dialog = self._dialog()
        dialog.show()
        QTest.keyClick(dialog, Qt.Key.Key_Escape)
        self.assertIsNone(dialog.choice)
        dialog.cancel_button.click()
        self.assertIsNone(dialog.choice)
        self.assertFalse((self.home / "AppImages").exists())
        self.assertTrue(self.old.is_file())

    def test_create_with_each_option(self):
        dialog = self._dialog()
        dialog.create_button.click()
        self.assertEqual(dialog.choice, "move")
        self.assertEqual(dialog.folder, self.home / "AppImages")
        # The dialog only asks: the folder is made when the file is moved.
        self.assertFalse((self.home / "AppImages").exists())
        dialog = self._dialog()
        dialog.leave_radio.setChecked(True)
        dialog.create_button.click()
        self.assertEqual(dialog.choice, "leave")

    def test_another_folder_is_chosen(self):
        dialog = self._dialog()
        dialog.leave_radio.setChecked(True)
        other = self.home / "Programas"
        other.mkdir()
        with mock.patch("silux.ui.dialogs.QFileDialog.getExistingDirectory",
                        return_value=str(other)) as ask:
            dialog.browse_button.click()
        # ~/AppImages does not exist yet: the chooser starts at home.
        self.assertEqual(ask.call_args.args[2], str(self.home))
        self.assertTrue(dialog.move_radio.isChecked())
        self.assertEqual(dialog.move_radio.text(), "Carpeta elegida")
        self.assertEqual(self._shown(dialog.move_path), f"~/Programas/{self.old.name}")
        self.assertFalse((self.home / "AppImages").exists())

    def test_choosing_appimages_again_is_the_recommended_one(self):
        dialog = self._dialog()
        folders = [self.home / "Programas", self.home / "AppImages"]
        for folder in folders:
            folder.mkdir()
        with mock.patch("silux.ui.dialogs.QFileDialog.getExistingDirectory",
                        side_effect=[str(folder) for folder in folders]):
            dialog.browse_button.click()
            dialog.browse_button.click()
        self.assertEqual(dialog.move_radio.text(), "Carpeta AppImages (recomendada)")

    def test_choosing_no_folder_keeps_the_proposed_one(self):
        dialog = self._dialog()
        with mock.patch("silux.ui.dialogs.QFileDialog.getExistingDirectory", return_value=""):
            dialog.browse_button.click()
        self.assertEqual(dialog.folder, self.home / "AppImages")

    def test_choosing_the_folder_it_is_in_is_leaving_it(self):
        dialog = self._dialog()
        with mock.patch("silux.ui.dialogs.QFileDialog.getExistingDirectory",
                        return_value=str(self.old.parent)):
            dialog.browse_button.click()
        dialog.create_button.click()
        self.assertEqual(dialog.choice, "leave")

    def test_the_radio_buttons_follow_the_theme(self):
        from silux.ui import theme

        self.assertIn("QRadioButton::indicator:checked", theme.stylesheet(theme.DARK))


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheWindowOpensItAgain(_FakeHome):

    def test_saved_and_closed_before_the_new_one_opens(self):
        from silux import settings
        from silux.ui.app import MainWindow

        app = qt.app()
        window = MainWindow(settings.Preferences().normalized())
        window.show()
        app.processEvents()
        saved = settings.config_path()
        seen = {}

        def popen(args, **kwargs):
            seen["visible"] = window.isVisible()
            seen["saved"] = saved.is_file()
            seen["args"], seen["env"] = args, kwargs["env"]
            seen["session"] = kwargs.get("start_new_session")
            return mock.Mock()

        env = {**os.environ, "APPIMAGE": "/old/silux.AppImage", "APPDIR": "/tmp/.mount_x",
               "PYTHONHOME": "/tmp/.mount_x/usr"}
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch("silux.ui.app.subprocess.Popen", side_effect=popen):
            window.settings_page.relaunch_requested.emit(str(self.home / "AppImages" / "s"))
        self.assertFalse(seen["visible"])
        self.assertTrue(seen["saved"])
        self.assertEqual(seen["args"], [str(self.home / "AppImages" / "s")])
        self.assertTrue(seen["session"])
        for variable in ("APPIMAGE", "APPDIR", "PYTHONHOME"):
            self.assertNotIn(variable, seen["env"])


if __name__ == "__main__":
    unittest.main()
