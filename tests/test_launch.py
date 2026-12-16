"""How Silux starts with no display, or with no graphics libraries.

On a Proxmox server (root, no desktop), `./silux-x86_64.AppImage --help`
died with a traceback, `ImportError: libGL.so.1`, from `silux/ui/app.py`
importing PySide6 before reading any option. `silux.launch` starts first:
with no display, the terminal; with one, the window once Qt loads, and if
it doesn't, a clear message and never a traceback.
"""

import io
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from unittest import mock

from silux import launch, options
from silux.i18n import _

ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestTheDisplay(unittest.TestCase):

    def test_x11_or_wayland(self):
        self.assertTrue(launch.has_display({"DISPLAY": ":0"}))
        self.assertTrue(launch.has_display({"WAYLAND_DISPLAY": "wayland-0"}))
        self.assertFalse(launch.has_display({}))
        self.assertFalse(launch.has_display({"DISPLAY": ""}))

    def test_a_qt_platform_that_needs_no_session(self):
        """Whoever asks Qt for `offscreen` has somewhere to draw: the CI's
        screenshot on Ubuntu 20.04, with no DISPLAY, went to the terminal."""
        for platform in ("offscreen", "minimal", "vnc:size=800x600", "eglfs", "linuxfb",
                         "wayland;offscreen"):
            with self.subTest(platform=platform):
                self.assertTrue(launch.has_display({"QT_QPA_PLATFORM": platform}))
        for platform in ("xcb", "wayland", "wayland-egl", "wayland;xcb", ""):
            with self.subTest(platform=platform):
                self.assertFalse(launch.has_display({"QT_QPA_PLATFORM": platform}))


NO_DISPLAY = ("DISPLAY", "WAYLAND_DISPLAY", "QT_QPA_PLATFORM")


def _without_a_display():
    """The environment with no display at all; the suite runs with
    QT_QPA_PLATFORM=offscreen, which is one."""
    patch = mock.patch.dict(os.environ)
    patch.start()
    for name in NO_DISPLAY:
        os.environ.pop(name, None)
    return patch


class TestTheOptionsDecideFirst(unittest.TestCase):
    """What is asked for decides before the display: an option only the
    window has goes to the window, one only the terminal has to the
    terminal, and the two together are an error that does nothing."""

    def _main(self, argv, environ=None):
        patch = _without_a_display()
        self.addCleanup(patch.stop)
        os.environ.update(environ or {})
        err = io.StringIO()
        with mock.patch("silux.cli.main", return_value=0) as terminal, \
                mock.patch("silux.ui.app.main", return_value=0) as window, \
                redirect_stderr(err):
            code = launch.main(argv)
        return code, terminal, window, err.getvalue()

    def test_the_window_options_are_the_windows(self):
        parser = options.window_parser()
        written = {s for a in parser._actions for s in a.option_strings}
        self.assertEqual(written, options.WINDOW_OPTIONS | options.HELP_OPTIONS)

    def test_the_tabs_are_the_performance_pages(self):
        try:
            from silux.ui.pages import benchmarks
        except ImportError:                              # pragma: no cover
            self.skipTest("without PySide6")
        self.assertEqual(options.BENCHMARK_TABS, tuple(key for key, _name in benchmarks.TABS))

    def test_the_window_parser_loads_no_qt(self):
        code = ("import sys\n"
                "from silux import options\n"
                "options.window_parser().parse_args(['--dark', '--tab', 'disk'])\n"
                "print('QT' if any(m.startswith('PySide6') for m in sys.modules) else 'NOQT')\n")
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True,
                              text=True, timeout=60)
        self.assertEqual(done.stdout.strip(), "NOQT", done.stderr)

    def test_a_window_option_with_no_display_is_the_windows(self):
        """`--page` with no display went to the terminal, which said
        «unrecognized arguments»; with nowhere to draw, the clear message."""
        code, terminal, window, said = self._main(["--page", "CPU"])
        terminal.assert_not_called()
        window.assert_not_called()
        self.assertEqual(code, 1)
        self.assertIn(_("launch.noqt").format(error=_("launch.window.nodisplay")), said)
        self.assertNotIn("Traceback", said)

    def test_with_offscreen_the_window_opens(self):
        code, terminal, window, _said = self._main(["--page", "CPU"],
                                                   {"QT_QPA_PLATFORM": "offscreen"})
        terminal.assert_not_called()
        window.assert_called_once_with(["--page", "CPU"])

    def test_a_terminal_option_with_a_display_is_the_terminals(self):
        code, terminal, window, said = self._main(["--json"], {"DISPLAY": ":0"})
        window.assert_not_called()
        terminal.assert_called_once_with(["--json"])
        self.assertNotIn(_("launch.nodisplay"), said)

    def test_window_and_terminal_together_is_an_error_that_does_nothing(self):
        for environ in ({}, {"DISPLAY": ":0"}):
            with self.subTest(environ=environ):
                code, terminal, window, said = self._main(
                    ["--screenshot", "/tmp/s.png", "--json"], environ)
                self.assertEqual(code, 2)
                terminal.assert_not_called()
                window.assert_not_called()
                self.assertIn(_("launch.mixed").format(window="--screenshot",
                                                       terminal="--json"), said)

    def test_the_terminal_refuses_them_too(self):
        """The AppImage sends `--report …` straight to the terminal, without
        going through here: the terminal says the same."""
        from silux import cli
        err, out = io.StringIO(), io.StringIO()
        with redirect_stderr(err), mock.patch("sys.stdout", out):
            code = cli.main(["--json", "--screenshot", "s.png", "--compact", "--watch"])
        self.assertEqual(code, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertIn(_("launch.mixed").format(window="--screenshot, --compact",
                                               terminal="--json, --watch"), err.getvalue())

    def test_the_window_refuses_them_too(self):
        """`python3 -m silux.ui.app` doesn't go through here."""
        from silux.ui import app
        err = io.StringIO()
        with redirect_stderr(err), mock.patch.object(app, "build_app") as build:
            code = app.main(["--page", "CPU", "--report"])
        self.assertEqual(code, 2)
        build.assert_not_called()
        self.assertIn(_("launch.mixed").format(window="--page", terminal="--report"),
                      err.getvalue())

    def test_as_argparse_reads_them_and_written_as_they_came(self):
        window, terminal = options.sides(["--scr=a.png", "--page", "--json", "--only",
                                          "cpu", "--help", "--", "--dark"])
        self.assertEqual((window, terminal), (["--scr", "--page"], ["--json", "--only"]))


class TestTheCIScreenshot(unittest.TestCase):

    def test_offscreen_with_no_display_takes_it(self):
        """The CI's step on Ubuntu 20.04: no DISPLAY, QT_QPA_PLATFORM=offscreen,
        `--screenshot … --page Inicio`. It went to the terminal and failed."""
        with tempfile.TemporaryDirectory() as tmp:
            png = pathlib.Path(tmp) / "s.png"
            env = {k: v for k, v in os.environ.items() if k not in NO_DISPLAY}
            env.update(QT_QPA_PLATFORM="offscreen", XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp,
                       XDG_CACHE_HOME=tmp, XDG_STATE_HOME=tmp)
            done = subprocess.run([sys.executable, "-m", "silux.launch", "--anonymous",
                                   "--screenshot", str(png), "--page", "Inicio",
                                   "--samples", "1"],
                                  cwd=ROOT, env=env, capture_output=True, text=True, timeout=180)
            self.assertEqual(done.returncode, 0, done.stderr[-2000:])
            self.assertGreater(png.stat().st_size if png.exists() else 0, 0, done.stderr[-2000:])


class TestWithoutADisplay(unittest.TestCase):

    def _run(self, *args):
        env = {k: v for k, v in os.environ.items() if k not in NO_DISPLAY}
        code = ("import sys\n"
                "from silux import launch\n"
                "try:\n"
                f"    launch.main({list(args)!r})\n"
                "except SystemExit:\n"
                "    pass\n"
                "print('QT' if any(m.startswith('PySide6') for m in sys.modules) else 'NOQT')\n")
        return subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=60)

    def test_help_is_the_terminals_and_loads_nothing_graphic(self):
        done = self._run("--help")
        self.assertEqual(done.stdout.splitlines()[-1], "NOQT")
        self.assertIn("--report", done.stdout)
        self.assertNotIn("Traceback", done.stderr)

    def test_with_no_option_it_says_so_and_goes_to_the_terminal(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            for name in NO_DISPLAY:
                os.environ.pop(name, None)
            with mock.patch("silux.cli.main", return_value=0) as terminal:
                err = io.StringIO()
                with redirect_stderr(err):
                    self.assertEqual(launch.main(["--json"]), 0)
        terminal.assert_called_once_with(["--json"])
        self.assertIn(_("launch.nodisplay"), err.getvalue())


class TestWhenTheWindowCantLoad(unittest.TestCase):

    ERROR = "libGL.so.1: cannot open shared object file: No such file or directory"

    def _failing(self, environ):
        with mock.patch.dict(os.environ, {"DISPLAY": ":0", **environ}), \
                mock.patch.object(launch, "window_cannot_start", return_value=self.ERROR), \
                mock.patch("silux.ui.app.main") as window:
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(launch.main([]), 1)
        window.assert_not_called()
        return err.getvalue()

    def test_a_clear_message_and_no_traceback(self):
        said = self._failing({})
        self.assertIn(_("launch.noqt").format(error=self.ERROR), said)
        self.assertNotIn("Traceback", said)

    def test_the_appimage_says_its_cli(self):
        said = self._failing({"APPIMAGE": "/home/ana/silux-x86_64.AppImage"})
        self.assertIn(_("launch.noqt.hint").format(command="./silux-x86_64.AppImage --cli"), said)

    def test_from_the_code_its_module(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("APPIMAGE", None)
            said = self._failing({})
        self.assertIn(_("launch.noqt.hint").format(command="python3 -m silux.cli"), said)


class TestTheAppImage(unittest.TestCase):

    def test_it_starts_through_launch(self):
        source = (ROOT / "tools" / "build_appimage.py").read_text()
        self.assertIn('exec "$AQUI/usr/bin/python3" -c "$ARRANQUE" silux.launch "$@"', source)
        self.assertNotIn('exec "$AQUI/usr/bin/python3" -c "$ARRANQUE" silux.ui.app "$@"', source)

    def test_pips_window_command_too(self):
        self.assertIn('silux-gui = "silux.launch:main"', (ROOT / "pyproject.toml").read_text())


if __name__ == "__main__":
    unittest.main()
