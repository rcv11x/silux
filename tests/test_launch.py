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
import unittest
from contextlib import redirect_stderr
from unittest import mock

from silux import launch
from silux.i18n import _

ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestTheDisplay(unittest.TestCase):

    def test_x11_or_wayland(self):
        self.assertTrue(launch.has_display({"DISPLAY": ":0"}))
        self.assertTrue(launch.has_display({"WAYLAND_DISPLAY": "wayland-0"}))
        self.assertFalse(launch.has_display({}))
        self.assertFalse(launch.has_display({"DISPLAY": ""}))


class TestWithoutADisplay(unittest.TestCase):

    def _run(self, *args):
        env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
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
            os.environ.pop("DISPLAY", None)
            os.environ.pop("WAYLAND_DISPLAY", None)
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
