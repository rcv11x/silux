"""`--watch` on a terminal answers the keyboard as `htop` does.

What was typed came out on screen (an arrow as «^[[A»), what didn't fit was
cut, and only Ctrl+C ended it. Now, on a pseudo-terminal of its own: no
echo, the arrows, PgUp and PgDn, Home and End and the mouse's wheel move
through what doesn't fit, `q` ends it with 0, the terminal is given back
as it was, and a resize redraws at once with what was already read. Long
runs of alike rows go in columns when the width allows.
"""

import fcntl
import os
import pty
import select
import signal
import struct
import termios
import threading
import time
import unittest

from silux import cli, i18n
from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot

PLAIN = cli.Style(enabled=False)


class TestTheKeys(unittest.TestCase):

    def test_each_key_by_what_terminals_send(self):
        sent = (b"\x1b[A\x1bOA\x1b[B\x1bOB\x1b[5~\x1b[6~\x1b[H\x1b[1~\x1b[F\x1b[4~q")
        self.assertEqual(cli.watch_keys(sent),
                         ["up", "up", "down", "down", "page_up", "page_down",
                          "home", "home", "end", "end", "quit"])

    def test_the_wheel_with_or_without_a_modifier(self):
        self.assertEqual(cli.watch_keys(b"\x1b[<64;10;5M\x1b[<65;10;5M\x1b[<81;1;1M"),
                         ["wheel_up", "wheel_down", "wheel_down"])

    def test_the_rest_is_skipped_whole(self):
        # A click, F1, F5 and letters: none of their bytes is a key.
        self.assertEqual(cli.watch_keys(b"\x1b[<0;3;4M\x1bOP\x1b[15~abc\x1b[Bx"), ["down"])


class TestColumns(unittest.TestCase):

    def setUp(self):
        self.text = cli.sensors_text(shared_snapshot(EQUIPOS / "7800x3d"), PLAIN)

    def test_each_cpu_in_columns_when_they_fit(self):
        wide = cli.in_columns(self.text, 120).splitlines()
        self.assertLess(len(wide), len(self.text.splitlines()))
        side_by_side = [line for line in wide if "CPU 0 " in line]
        self.assertTrue(side_by_side)
        # Read down each column: CPU 8 beside CPU 0, in the use and the clocks.
        self.assertTrue(all("CPU 8 " in line for line in side_by_side), side_by_side)
        for line in wide:
            self.assertLessEqual(len(line), 120, line)

    def test_as_it_was_when_two_dont_fit(self):
        self.assertEqual(cli.in_columns(self.text, 60), self.text)

    def test_only_long_runs_of_alike_numbered_rows(self):
        wide = cli.in_columns(self.text, 200).splitlines()
        # «Total» heads the use, alone; the board's six temperatures are too
        # few for columns, and the rest of the tree is as it was.
        self.assertIn("    Total", [line[:9] for line in wide])
        board = [line for line in wide if line.startswith("    Temperature ")]
        self.assertEqual(board, [line for line in self.text.splitlines()
                                 if line.startswith("    Temperature ")])

    def test_colours_dont_count_in_the_width(self):
        coloured = cli.Style(enabled=True)
        lines = "\n".join(f"  {coloured.dim(f'CPU {n}')}    {n} %" for n in range(16))
        for line in cli.in_columns(lines, 60).splitlines():
            self.assertLessEqual(len(cli._ANSI.sub("", line)), 60)


class TestTheBar(unittest.TestCase):
    """The keys on the last line, as htop's and nano's: one line, the whole
    width, its background reversed, plain without colors, and cut, not
    wrapped, in a narrow terminal."""

    def _last_line(self, style, columns=80, rows=10, text=None):
        import io
        import types
        from unittest import mock

        class Terminal(io.StringIO):
            def isatty(self):
                return True

        out = Terminal()
        screen = cli._Screen(out, None, style)
        screen.text = BODY if text is None else text
        size = types.SimpleNamespace(columns=columns, lines=rows)
        with mock.patch.object(cli.shutil, "get_terminal_size", return_value=size):
            screen.draw()
        return out.getvalue().split("\n")[-1]

    def test_one_line_the_whole_width_reversed(self):
        last = self._last_line(cli.Style(enabled=True))
        self.assertTrue(last.startswith("\033[7m") and last.endswith("\033[0m"), repr(last))
        bar = cli._ANSI.sub("", last)
        self.assertEqual(len(bar), 80)
        self.assertTrue(bar.startswith(_("cli.watch.bar")))
        self.assertTrue(bar.endswith(_("cli.watch.lines").format(first=1, last=9, total=60)))

    def test_plain_without_colors(self):
        last = self._last_line(cli.Style(enabled=False))
        self.assertNotIn("\033", last)
        self.assertTrue(last.startswith(_("cli.watch.bar")))

    def test_cut_in_a_narrow_terminal(self):
        last = self._last_line(cli.Style(enabled=False), columns=20)
        self.assertEqual(last, _("cli.watch.bar")[:20])

    def test_a_line_wider_than_the_terminal_is_cut_not_wrapped(self):
        # Wrapped, it pushed the whole screen down a line.
        coloured = cli.Style(enabled=True)
        long_line = "  " + coloured.dim("Kernel tainted") + " " + "x" * 200
        import io
        import types
        from unittest import mock

        class Terminal(io.StringIO):
            def isatty(self):
                return True

        out = Terminal()
        screen = cli._Screen(out, None, coloured)
        screen.text = f"short\n{long_line}\nshort"
        size = types.SimpleNamespace(columns=40, lines=10)
        with mock.patch.object(cli.shutil, "get_terminal_size", return_value=size):
            screen.draw()
        frame = out.getvalue().split("\033[2J", 1)[1].split("\n")
        self.assertEqual(len(cli._ANSI.sub("", frame[1])), 40)
        self.assertTrue(frame[1].endswith("\033[0m"))
        self.assertEqual(frame[2], "short")

    def test_when_all_fits_only_the_keys(self):
        last = self._last_line(cli.Style(enabled=False), text="a\nb")
        self.assertEqual(last.rstrip(), _("cli.watch.bar"))


class _Collector:
    interval_s = 1.0

    def __init__(self):
        self.turns = 0

    def snapshot(self):
        self.turns += 1
        return None

    def wants_between_samples(self):
        # A machine with nothing read between samples: one wait a turn.
        return False


ROWS = 60
# Without numbers: alike numbered rows would go in columns.
NAMES = [f"row {chr(65 + n // 26)}{chr(65 + n % 26)}" for n in range(ROWS)]
BODY = "\n".join(NAMES)


class _Pty:
    """A pseudo-terminal of `rows` lines: Silux writes to and reads from its
    child end; the test types into its own end and reads what is drawn."""

    def __init__(self, rows=20, columns=80):
        self.master, self.child = pty.openpty()
        self.resize(rows, columns)
        self.out = os.fdopen(os.dup(self.child), "w", encoding="utf-8")
        self.seen = ""
        self.mark = 0

    def resize(self, rows, columns):
        fcntl.ioctl(self.child, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))

    def type(self, data: bytes):
        """Type `data`; what is drawn after it is looked for from here."""
        self.mark = len(self.seen)
        os.write(self.master, data)

    def until(self, text: str, timeout=10.0) -> str:
        deadline = time.monotonic() + timeout
        while text not in self.seen[self.mark:]:
            left = deadline - time.monotonic()
            if left <= 0:
                raise AssertionError(f"never drawn: {text!r}\n{self.seen[-500:]!r}")
            if select.select([self.master], [], [], left)[0]:
                self.seen += os.read(self.master, 65536).decode("utf-8", "replace")
        return self.seen

    def close(self):
        self.out.close()
        os.close(self.child)
        os.close(self.master)


class TestOnATerminal(unittest.TestCase):

    def setUp(self):
        self.pty = _Pty()
        self.addCleanup(self.pty.close)
        self.before = termios.tcgetattr(self.pty.child)
        self.collector = _Collector()
        self.result = []

    def _watch(self):
        self.result.append(cli.watch(self.collector, PLAIN, 60.0, body=lambda _s: BODY,
                                     out=self.pty.out, keys=self.pty.out))

    def _in_a_thread(self):
        thread = threading.Thread(target=self._watch, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 10)
        # Run first: a test that fails half way still ends the watch.
        self.addCleanup(self.pty.type, b"q")
        return thread

    def _status(self, first, last):
        return _("cli.watch.lines").format(first=first, last=last, total=ROWS)

    def test_no_echo_and_q_ends_it_with_the_terminal_as_it_was(self):
        thread = self._in_a_thread()
        self.pty.until(self._status(1, 19))
        during = termios.tcgetattr(self.pty.child)
        self.assertFalse(during[3] & termios.ECHO, "what is typed would show")
        self.assertFalse(during[3] & termios.ICANON)
        self.assertTrue(during[3] & termios.ISIG, "Ctrl+C would no longer stop it")
        self.pty.type(b"x\x1b[A")
        self.pty.type(b"q")
        thread.join(10)
        self.assertEqual(self.result, [0])
        self.assertEqual(termios.tcgetattr(self.pty.child), self.before)
        seen = self.pty.until(cli.SCREEN_OFF)
        self.assertIn(cli.MOUSE_ON, seen)
        self.assertIn(cli.MOUSE_OFF, seen)
        self.assertNotIn("^[[A", seen)
        self.assertEqual(self.collector.turns, 1)

    def test_the_keys_and_the_wheel_move_through_it(self):
        self._in_a_thread()
        self.pty.until(self._status(1, 19))
        steps = ((b"\x1b[6~", 19, 37), (b"\x1b[B", 20, 38), (b"\x1b[<65;1;1M", 23, 41),
                 (b"\x1b[F", 42, 60), (b"\x1b[5~", 24, 42), (b"\x1b[H", 1, 19))
        for key, first, last in steps:
            with self.subTest(key=key):
                self.pty.type(key)
                seen = self.pty.until(self._status(first, last))
                frame = seen.rsplit("\033[H\033[2J", 1)[1]
                self.assertTrue(frame.startswith(NAMES[first - 1] + "\r\n"), frame[:20])
        self.pty.type(b"q")

    def test_a_resize_redraws_at_once_without_reading_again(self):
        # In the main thread, where SIGWINCH is listened to.
        redrawn = []

        def resize_then_quit():
            try:
                self.pty.until(self._status(1, 19))
                self.pty.resize(30, 80)
                os.kill(os.getpid(), signal.SIGWINCH)
                self.pty.until(self._status(1, 29))
                redrawn.append(True)
            finally:
                self.pty.type(b"q")

        helper = threading.Thread(target=resize_then_quit, daemon=True)
        before = signal.getsignal(signal.SIGWINCH)
        helper.start()
        self._watch()
        helper.join(10)
        self.assertEqual(redrawn, [True])
        self.assertEqual(self.result, [0])
        self.assertEqual(self.collector.turns, 1)
        self.assertEqual(signal.getsignal(signal.SIGWINCH), before)


CHILD = """
import sys
from silux import cli, i18n
i18n.set_language("en")
class Collector:
    interval_s = 1.0
    def snapshot(self):
        return None
    def wants_between_samples(self):
        return False
body = "\\n".join(f"row {chr(65 + n // 26)}{chr(65 + n % 26)}" for n in range(60))
out = sys.stdout
if "while-writing" in sys.argv:
    import io, os, signal
    class Raw(io.FileIO):
        pressed = False
        def write(self, data):
            # Ctrl+Z in the middle of the first drawing's write.
            if not self.pressed and b"row AA" in bytes(data):
                self.pressed = True
                os.kill(os.getpid(), signal.SIGTSTP)
            return super().write(data)
    out = io.TextIOWrapper(io.BufferedWriter(Raw(1, "w", closefd=False)), encoding="utf-8")
sys.exit(cli.watch(Collector(), cli.Style(enabled=False), 60.0, body=lambda _s: body,
                   out=out, keys=sys.stdin))
"""


class TestCtrlZ(unittest.TestCase):
    """Stopped with the terminal taken, the shell came back to a screen of
    Silux's and typed without echo. As `htop`: given back on stopping, and
    taken again, redrawn, on `fg`."""

    def test_given_back_when_stopped_and_taken_again_when_continued(self):
        self._stop_and_continue()

    def test_the_same_in_the_middle_of_a_write(self):
        """It wrote to the screen from the signal's handler: pressed while
        the screen was being drawn, it ended with «reentrant call inside
        BufferedWriter» instead of stopping."""
        self._stop_and_continue("while-writing")

    def _stop_and_continue(self, *args):
        import pathlib
        import subprocess
        import sys

        terminal = _Pty()
        self.addCleanup(terminal.close)
        root = pathlib.Path(__file__).resolve().parent.parent
        # A group of its own in this session: a stop is then a stop, as for
        # a job of a shell (an orphaned group would ignore it).
        child = subprocess.Popen([sys.executable, "-c", CHILD, *args], cwd=root,
                                 stdin=terminal.child, stdout=terminal.child,
                                 stderr=subprocess.PIPE, preexec_fn=os.setpgrp)
        self.addCleanup(child.kill)
        with i18n.speaking("en"):
            status = _("cli.watch.lines").format(first=1, last=19, total=ROWS)
        if not args:
            terminal.until(status)
            self.assertFalse(termios.tcgetattr(terminal.child)[3] & termios.ECHO)
            terminal.mark = len(terminal.seen)
            os.kill(child.pid, signal.SIGTSTP)
        _pid, waited = os.waitpid(child.pid, os.WUNTRACED)
        if not os.WIFSTOPPED(waited):
            child.returncode = os.waitstatus_to_exitcode(waited)
            self.fail(f"it ended instead of stopping:\n{child.stderr.read().decode()}")
        terminal.until(cli.SCREEN_OFF)
        self.assertTrue(termios.tcgetattr(terminal.child)[3] & termios.ECHO,
                        "stopped with the echo off")

        terminal.mark = len(terminal.seen)
        os.kill(child.pid, signal.SIGCONT)
        seen = terminal.until(status)
        self.assertIn(cli.SCREEN_ON, seen[terminal.mark:])
        self.assertFalse(termios.tcgetattr(terminal.child)[3] & termios.ECHO)
        terminal.type(b"q")
        self.assertEqual(child.wait(10), 0, child.stderr.read())


if __name__ == "__main__":
    unittest.main()
