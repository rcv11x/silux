"""`--watch` redraws in place on a terminal, and gives it back as it was.

It drew each turn from the top of the terminal's own screen, so what was on
it before was lost, and the same escape sequences went into a file or a
pipe. On a terminal it now works on a screen of its own, as `htop` or
`watch` do, and gives the terminal back however it ends: Ctrl+C, SIGTERM or
a failure. Anywhere else, no escape sequence: each turn goes under the last,
with its time.
"""

import contextlib
import fcntl
import io
import os
import pathlib
import pty
import signal
import struct
import subprocess
import sys
import termios
import types
import unittest
from unittest import mock

from silux import cli, options
from silux.i18n import _
from tests.test_equipos import shared_snapshot, volcados

ROOT = pathlib.Path(__file__).resolve().parent.parent

SCREEN_ON, SCREEN_OFF = "\033[?1049h", "\033[?1049l"
HIDE, SHOW = "\033[?25l", "\033[?25h"


class _Stop(Exception):
    """Ends the loop. Not KeyboardInterrupt: pytest takes that as the whole
    run interrupted."""


class _Terminal(io.StringIO):
    def isatty(self) -> bool:
        return True


class _Collector:
    interval_s = 1.0

    def __init__(self, snapshot):
        self._snapshot = snapshot

    def snapshot(self):
        return self._snapshot

    def wants_between_samples(self):
        # A machine with nothing read between samples: one wait a turn.
        return False


SNAPSHOT = None


def _snapshot():
    global SNAPSHOT
    if SNAPSHOT is None:
        SNAPSHOT = shared_snapshot(next(f for f in volcados() if f.name == "5800x3d"))
    return SNAPSHOT


class TestWatch(unittest.TestCase):

    def _run(self, out, turns=2, end=_Stop, lines=80, on_sleep=None, columns=120):
        """`watch` for `turns` turns, ended by `end` from its wait, on a
        clock of its own."""
        slept = []
        now = [0.0]

        def sleep(seconds):
            slept.append(seconds)
            now[0] += seconds
            if on_sleep is not None:
                on_sleep()
            if len(slept) >= turns:
                raise end()

        def pause(_sources, seconds):
            sleep(seconds)
            return []

        clock = types.SimpleNamespace(sleep=sleep, monotonic=lambda: now[0])
        size = types.SimpleNamespace(columns=columns, lines=lines)
        with mock.patch.object(cli, "time", clock), mock.patch.object(cli, "_pause", pause), \
                mock.patch.object(cli.shutil, "get_terminal_size", return_value=size):
            return cli.watch(_Collector(_snapshot()), cli.Style(enabled=False), 1.0,
                             only_sensors=True, out=out)

    def test_on_a_terminal_its_own_screen_given_back_after_a_failure(self):
        out = _Terminal()
        with self.assertRaises(_Stop):
            self._run(out)
        text = out.getvalue()
        self.assertTrue(text.startswith(SCREEN_ON + HIDE), text[:20])
        self.assertTrue(text.endswith(SHOW + SCREEN_OFF), text[-20:])
        self.assertEqual(text.count("\033[H"), 2)

    def test_ctrl_c_gives_it_back_and_ends_well(self):
        out = _Terminal()
        self.assertEqual(self._run(out, turns=1, end=KeyboardInterrupt), 0)
        self.assertTrue(out.getvalue().endswith(SHOW + SCREEN_OFF))

    def test_sigterm_gives_it_back_and_ends_well(self):
        out = _Terminal()
        before = signal.getsignal(signal.SIGTERM)

        def terminated():
            handler = signal.getsignal(signal.SIGTERM)
            self.assertTrue(callable(handler), "SIGTERM would end it with the screen taken")
            handler(signal.SIGTERM, None)

        self.assertEqual(self._run(out, turns=99, on_sleep=terminated), 0)
        self.assertTrue(out.getvalue().endswith(SHOW + SCREEN_OFF))
        self.assertEqual(signal.getsignal(signal.SIGTERM), before)

    def test_what_doesnt_fit_says_which_lines_are_seen(self):
        out = _Terminal()
        with self.assertRaises(_Stop):
            self._run(out, turns=1, lines=12)
        frame = out.getvalue().split("\033[H")[1]
        self.assertLessEqual(len(frame.replace("\033[2J", "").splitlines()), 12)
        whole = len(cli.in_columns(cli.sensors_text(_snapshot(), cli.Style(enabled=False)),
                                   120).splitlines())
        # The screen given back follows the bar.
        last = frame.splitlines()[-1].removesuffix(SHOW + SCREEN_OFF)
        self.assertTrue(last.startswith(_("cli.watch.bar")), last)
        self.assertTrue(last.endswith(_("cli.watch.lines").format(first=1, last=11, total=whole)))

    def test_on_a_console_that_doesnt_know_its_size(self):
        """A serial console says 0 by 0, and Python 3.10's `shutil` repeats
        it: seen as on one of 80 by 24."""
        frames = {}
        for size in ((80, 24), (0, 0), (80, 0), (0, 24)):
            out = _Terminal()
            with self.assertRaises(_Stop):
                self._run(out, turns=1, columns=size[0], lines=size[1])
            frames[size] = out.getvalue()
        self.assertIn(cli.sensors_text(_snapshot(), cli.Style(enabled=False)).split()[0], frames[80, 24])
        for size, frame in frames.items():
            with self.subTest(size=size):
                self.assertEqual(frame, frames[80, 24])

    def test_to_a_file_no_escape_and_each_turn_added(self):
        out = io.StringIO()
        with self.assertRaises(_Stop):
            self._run(out)
        text = out.getvalue()
        self.assertNotIn("\033", text)
        # Nor the keys' bar: there are no keys to press.
        self.assertNotIn(_("cli.watch.bar"), text)
        first = cli.sensors_text(_snapshot(), cli.Style(enabled=False)).splitlines()[0]
        self.assertEqual(text.count(first), 2)


class TestAConsoleWithoutASize(unittest.TestCase):
    """0 by 0, as a board's serial one, asked for real: with Python 3.10 the
    view and the help ended there with a traceback."""

    def _said(self, *arguments) -> tuple[int, str]:
        ours, its = pty.openpty()
        self.addCleanup(os.close, ours)
        fcntl.ioctl(its, termios.TIOCSWINSZ, struct.pack("HHHH", 0, 0, 0, 0))
        clean = {name: value for name, value in os.environ.items() if name not in ("COLUMNS", "LINES")}
        process = subprocess.Popen([sys.executable, "-m", "silux.cli", *arguments],
                                   stdin=its, stdout=its, stderr=its, start_new_session=True,
                                   # The newest argparse colours the help.
                                   env={**clean, "PYTHONPATH": str(ROOT), "NO_COLOR": "1"})
        os.close(its)
        said = b""
        # Its end, for a pty, is an error of whoever reads.
        with contextlib.suppress(OSError):
            while data := os.read(ours, 65536):
                said += data
        return process.wait(), said.decode("utf-8", "replace")

    def test_the_help(self):
        code, said = self._said("--help")
        self.assertEqual(code, 0, said[-800:])
        self.assertIn("--watch", said)
        self.assertLess(max(map(len, said.splitlines())), 80)

    def test_the_width_of_the_help(self):
        for columns, expected in ((0, 79), (60, 59), (80, 79), (300, 99)):
            with self.subTest(columns=columns), \
                    mock.patch("shutil.get_terminal_size",
                               return_value=os.terminal_size((columns, 24))):
                self.assertEqual(options.help_width(), expected)


if __name__ == "__main__":
    unittest.main()
