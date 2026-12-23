"""When the window can't open for want of a library, which one and the package
with it, instead of the loader's words or Qt's abort.

The cases: a library Qt's modules need (libEGL, on a server) and one only its
X11 plugin does (libxcb-cursor, on a small desktop); a distribution of each
family, one of none and Gentoo, whose packages weren't looked up; the
loader's message in another language; an error that isn't a missing library;
and a display that isn't there, where nothing is missing.
"""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from silux import i18n, launch, system_deps

ROOT = pathlib.Path(__file__).resolve().parent.parent
EGL = "libEGL.so.1: cannot open shared object file: No such file or directory"


class TestTheMessage(unittest.TestCase):

    def setUp(self):
        before = i18n.current()
        i18n.set_language("en")
        self.addCleanup(i18n.set_language, before)

    def said(self, error, **os_release):
        with mock.patch.object(system_deps, "read_os_release", return_value=os_release):
            return launch.library_missing(error)

    def test_the_library_and_its_package_in_each_family(self):
        for release, package in (({"ID": "debian"}, "libegl1"), ({"ID": "fedora"}, "libglvnd-egl"),
                                 ({"ID": "cachyos", "ID_LIKE": "arch"}, "libglvnd"),
                                 ({"ID": "gentoo"}, "media-libs/libglvnd")):
            with self.subTest(release):
                self.assertEqual(self.said(EGL, **release),
                                 "a system library is missing, libEGL.so.1. Install the package "
                                 f"that has it: {package}.")

    def test_a_distribution_of_none_gets_them_all(self):
        said = self.said(EGL, ID="void")
        self.assertIn("libegl1 (Debian, Ubuntu)", said)
        self.assertIn("libglvnd-egl (Fedora)", said)

    def test_no_package_is_made_up(self):
        for error, release in (("libxcb-cursor.so.0: not found", {"ID": "gentoo"}),
                               ("libsomething.so.3: not found", {"ID": "debian"})):
            with self.subTest(error):
                library = error.partition(":")[0]
                self.assertEqual(self.said(error, **release),
                                 f"a system library is missing, {library}.")

    def test_the_loader_in_another_language(self):
        said = self.said("libxcb-cursor.so.0: no se puede abrir el archivo del objeto "
                         "compartido: No existe el fichero o el directorio", ID="ubuntu")
        self.assertIn("libxcb-cursor0", said)

    def test_what_is_not_a_missing_library(self):
        for error in ("/usr/lib/libEGL.so.1: undefined symbol: eglFoo",
                      "/lib/libc.so.6: version `GLIBC_2.38' not found (required by libQt6Core.so.6)",
                      "No module named 'PySide6.QtWidgets'"):
            with self.subTest(error):
                self.assertIsNone(self.said(error, ID="debian"))

    def test_launch_says_it(self):
        with mock.patch("silux.cli.qt_can_start", return_value=True), \
                mock.patch("silux.cli.qt_missing_library", return_value=EGL), \
                mock.patch.object(launch, "has_display", return_value=True), \
                mock.patch.object(system_deps, "read_os_release", return_value={"ID": "debian"}):
            self.assertIn("libegl1", launch.window_cannot_start())


class TestWhichPluginIsToBlame(unittest.TestCase):
    """A system lacks a library of Wayland's plugin and one of X11's; which
    one, if any, kept the window from opening depends on the session."""

    NOBODY = "could not connect to display :77"

    def why(self, said, **session):
        import ctypes

        def load(path):
            name = os.path.basename(path)
            library = "libwayland-cursor.so.0" if "wayland" in name else "libxcb-cursor.so.0"
            raise OSError(f"{library}: cannot open shared object file")
        environ = {name: value for name, value in os.environ.items()
                   if name not in ("DISPLAY", "WAYLAND_DISPLAY", "QT_QPA_PLATFORM")}
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.dict(os.environ, {**environ, **session}, clear=True), \
                mock.patch.object(ctypes, "CDLL", side_effect=load):
            for plugin in ("libqwayland.so", "libqxcb.so", "libqoffscreen.so"):
                (pathlib.Path(folder) / plugin).touch()
            return launch.screen_out_of_reach([folder], said)

    def test_x11_that_answers_nobody_lacks_nothing(self):
        """`ssh -X` badly set up: Wayland's library was asked for."""
        for session in ({"DISPLAY": ":77"}, {"DISPLAY": ":77", "QT_QPA_PLATFORM": "xcb"}):
            with self.subTest(session):
                said = self.why([self.NOBODY], **session)
                self.assertIn(self.NOBODY, said)
                self.assertNotIn(".so", said)

    def test_the_plugin_of_the_session(self):
        for session, library in (
                ({"DISPLAY": ":0"}, "libxcb-cursor"),
                ({"WAYLAND_DISPLAY": "wayland-0"}, "libwayland-cursor"),
                ({"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"}, "libwayland-cursor"),
                ({"WAYLAND_DISPLAY": "wayland-0", "QT_QPA_PLATFORM": "xcb"}, "libxcb-cursor")):
            with self.subTest(session):
                self.assertIn(library, self.why([], **session))

    def test_wayland_without_its_library_and_no_xwayland(self):
        """X11 was tried too and found nobody: Wayland's library opens it."""
        said = self.why([self.NOBODY], WAYLAND_DISPLAY="wayland-0", DISPLAY=":77")
        self.assertIn("libwayland-cursor", said)

    def test_a_compositor_that_is_not_there(self):
        said = self.why(["Failed to create wl_display (No such file or directory)"],
                        WAYLAND_DISPLAY="wayland-9")
        self.assertIn("Failed to create wl_display", said)


class TestTheTable(unittest.TestCase):

    def test_every_library_has_the_four_families(self):
        for library, packages in system_deps.QT_LIBRARIES.items():
            with self.subTest(library):
                self.assertEqual(len(packages), 4)
                self.assertTrue(all(packages))

    def test_the_docs_say_the_same(self):
        text = (ROOT / "docs" / "dependencias.md").read_text(encoding="utf-8")
        for library, packages in system_deps.QT_LIBRARIES.items():
            with self.subTest(library):
                [row] = [line for line in text.splitlines() if line.startswith(f"| `{library}`")]
                cells = [cell.strip(" `") for cell in row.strip("|").split("|")]
                self.assertEqual(cells[1:], list(packages))


def _platforms():
    try:
        from PySide6.QtCore import QLibraryInfo
    except ImportError:                                  # pragma: no cover
        return None
    return pathlib.Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath)) / "platforms"


class TestQtWithoutAScreen(unittest.TestCase):
    """The real Qt, with an X11 it can't use."""

    def run_window(self, start="", **env):
        code = f"{start}\nimport sys\nfrom silux import launch\nsys.exit(launch.main([]))"
        with tempfile.TemporaryDirectory() as home:
            environ = {name: value for name, value in os.environ.items()
                       if name not in ("DISPLAY", "WAYLAND_DISPLAY", "PYTHONFAULTHANDLER")}
            environ.update(PYTHONPATH=str(ROOT), LANGUAGE="en", XDG_CONFIG_HOME=home,
                           XDG_DATA_HOME=home, XDG_CACHE_HOME=home, **env)
            done = subprocess.run([sys.executable, "-c", code], cwd=home, env=environ,
                                  capture_output=True, text=True, timeout=90)
            log = pathlib.Path(home) / "silux" / "silux.log"
            left = list(log.parent.glob("crash-*"))
            return done, log.read_text() if log.exists() else "", left

    def test_the_library_its_plugin_lacks(self):
        """A copy of Qt's X11 plugin that asks for a library nobody has."""
        platforms = _platforms()
        plugin = platforms / "libqxcb.so" if platforms else None
        if plugin is None or not plugin.exists():
            self.skipTest("no xcb plugin")
        data = plugin.read_bytes()
        if b"libxcb-cursor.so.0\0" not in data:
            self.skipTest("a plugin that doesn't ask for libxcb-cursor")
        with tempfile.TemporaryDirectory() as folder:
            shutil.copy(plugin, folder)
            (pathlib.Path(folder) / "libqxcb.so").write_bytes(
                data.replace(b"libxcb-cursor.so.0\0", b"libxcb-nobody.so.0\0"))
            # And no other: Qt goes on to the one in its own folder, which
            # is whole here.
            only = ("from PySide6.QtCore import QCoreApplication\n"
                    f"QCoreApplication.setLibraryPaths([{folder!r}])")
            done, log, left = self.run_window(only, DISPLAY=":nowhere", QT_QPA_PLATFORM="xcb",
                                              QT_QPA_PLATFORM_PLUGIN_PATH=folder,
                                              LD_LIBRARY_PATH=str(platforms.parents[1] / "lib"))
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertNotIn("could not connect", done.stderr)
        self.assertIn("Silux can't open its window: a system library is missing, "
                      "libxcb-nobody.so.0.", done.stderr)
        self.assertIn("It works in the terminal without it", done.stderr)
        self.assertIn("libxcb-nobody.so.0", log)
        self.assertEqual(left, [])

    def test_a_display_that_is_not_there(self):
        done, log, left = self.run_window(DISPLAY=":nowhere", QT_QPA_PLATFORM="xcb")
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("Silux can't open its window: ", done.stderr)
        if "a system library is missing" in done.stderr:
            self.skipTest("this machine lacks one of the libraries of Qt's xcb plugin")
        self.assertIn("could not connect to display :nowhere", done.stderr)
        self.assertNotIn("Fatal Python error", done.stderr)
        self.assertIn("ERROR start: ", log)
        self.assertEqual(left, [])


if __name__ == "__main__":
    unittest.main()
