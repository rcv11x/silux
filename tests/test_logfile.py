"""The failure log (`silux.logfile`): what is written, how often, how much, and
what happens where it can't be.

The cases: the same failure every second, a message with a figure that
changes, thousands of different ones, a log that fills, two Silux at once, no
room, a folder that can't be written, a link or a pipe in the log's place,
somebody else's folder, a file others could read, root, a message with line
breaks or escape sequences, a terminal with colours, without them and with
none, and a crash of before with its Silux closed and with it still open.
"""

import errno
import fcntl
import io
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from silux import failures, i18n, logfile
from tests.test_log_privacy import CASES, HOME, machine

ROOT = pathlib.Path(__file__).resolve().parent.parent


class Terminal(io.StringIO):
    def isatty(self):
        return True


class WithAFolder(unittest.TestCase):
    """A data folder of its own, and the log closed at the end."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_DATA_HOME": folder.name})
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(logfile.stop)
        before = i18n.current()
        i18n.set_language("es")
        self.addCleanup(i18n.set_language, before)
        self.folder = pathlib.Path(folder.name) / "silux"
        self.file = self.folder / "silux.log"
        self.stderr = io.StringIO()
        redirected = redirect_stderr(self.stderr)
        redirected.__enter__()
        self.addCleanup(redirected.__exit__, None, None, None)

    def text(self):
        return self.file.read_text(encoding="utf-8")

    def entries(self):
        """The first line of each entry, without its date."""
        return [line[20:] for line in self.text().splitlines()
                if re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d ", line)]

    def breaks(self, message="no", where="ui.somewhere"):
        logfile.failure(where, f"ValueError: {message}", "Traceback: here")


class TestWhatIsWritten(WithAFolder):

    def test_the_window_writes_its_header_as_it_opens(self):
        import platform

        from silux import __version__

        with mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "KDE",
                                          "XDG_SESSION_TYPE": "wayland"}):
            logfile.start(window=True, versions="PySide6 9.8 / Qt 9.7")
        [header] = self.entries()
        for part in (f"Silux {__version__}", "kernel ", "KDE (wayland)",
                     f"Python {platform.python_version()}", "PySide6 9.8 / Qt 9.7"):
            self.assertIn(part, header)

    def test_the_terminal_writes_nothing_unless_something_fails(self):
        logfile.start()
        logfile.stop()
        self.assertFalse(self.folder.exists())
        logfile.start()
        self.breaks()
        header, entry = self.entries()
        self.assertTrue(header.startswith("==== Silux "), header)
        self.assertEqual(entry, "ERROR ui.somewhere: ValueError: no")
        self.assertIn("\n    Traceback: here\n", self.text())
        # And says nothing: what the terminal prints doesn't change.
        self.assertEqual(self.stderr.getvalue(), "")

    def test_without_starting_it_nothing_is_written(self):
        """The tests and the tools that build a window."""
        self.breaks()
        logfile.child_died("silux.memtest", -11, "")
        self.assertFalse(self.folder.exists())
        self.assertFalse(logfile.says_it())

    def test_what_goes_through_failures_gets_here(self):
        logfile.start(window=True)
        try:
            raise KeyError("a slot")
        except KeyError as exc:
            failures.Failures().caught(exc)
        self.assertIn("KeyError: 'a slot'", self.entries()[-1])
        self.assertIn("test_what_goes_through_failures_gets_here", self.text())

    def test_nothing_in_a_message_passes_for_another_entry(self):
        logfile.start(window=True)
        self.breaks("first\n2026-01-01 00:00:00 ERROR ui: made up\x1b[31m\x1b]0;title\x07")
        self.assertEqual(len(self.entries()), 2)
        self.assertNotIn("\x1b", self.text())

    def test_only_its_owner_can_read_it(self):
        logfile.start(window=True)
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o600)
        self.file.chmod(0o644)
        self.breaks()
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o600)


class TestTheFolder(WithAFolder):
    """Only its owner's, whoever makes it: the log comes before the charts'
    history, whose file others could read counted on the folder."""

    def mode(self):
        return stat.S_IMODE(self.folder.stat().st_mode)

    def setUp(self):
        super().setUp()
        self.addCleanup(os.umask, os.umask(0o022))

    def test_whichever_part_comes_first(self):
        from silux import saved
        from silux.history_store import HistoryStore

        def the_history():
            HistoryStore(self.folder).close()

        def a_test():
            self.assertTrue(saved.save(self.folder / "memtest.json", 1, [], ()))

        def the_log():
            logfile.start(window=True)
            logfile.stop()
        for first in (the_log, the_history, a_test):
            with self.subTest(first.__name__):
                first()
                self.assertEqual(self.mode(), 0o700)
                # One an earlier version made open.
                self.folder.chmod(0o755)
                first()
                self.assertEqual(self.mode(), 0o700)
                shutil.rmtree(self.folder)

    def test_a_link_somebody_made_is_left_as_it_is(self):
        elsewhere = self.folder.parent / "elsewhere"
        elsewhere.mkdir(mode=0o755)
        self.folder.symlink_to(elsewhere)
        logfile.start(window=True)
        self.assertEqual(self.mode(), 0o755)
        self.assertTrue(self.file.exists())


class TestWhatIsPrivate(WithAFolder):

    def test_none_of_it_gets_there(self):
        with machine():
            logfile.start()
            for name, (line, _gone) in CASES.items():
                logfile.failure(f"ui.{name}", f"OSError: {line}", f'File "{HOME}/a.py"\n{line}')
            logfile.stop()
        self.assertEqual(self.text().count("ERROR ui."), len(CASES))
        # Without the names of the cases, which aren't what they carry.
        written = "\n".join(line.partition(": ")[2] if " ERROR " in line else line
                            for line in self.text().splitlines())
        for _line, gone in CASES.values():
            for part in gone:
                self.assertNotIn(part, written)

    def test_a_disk_pulled_out_with_the_window_open(self):
        with machine(mounts=["/datos/boda"]):
            logfile.start(window=True)
        with machine(mounts=[]), mock.patch.object(logfile, "COVER_FOR_S", -1):
            self.breaks("no /datos/boda/a.png")
        self.assertIn("no [mount]/a.png", self.text())

    def test_what_cannot_be_covered_is_not_written(self):
        with mock.patch("silux.privacidad.Cover", side_effect=OSError("no /proc")):
            logfile.start()
            logfile.failure("ui", "OSError: 00:00:5e:00:53:af", "aruiz")
            logfile.stop()
        self.assertIn("ERROR ui: [not written", self.text())
        self.assertNotIn("00:5e", self.text())
        self.assertNotIn("aruiz", self.text())

    def test_the_report_does_not_carry_it(self):
        from silux import report
        from tests.test_equipos import EQUIPOS, shared_snapshot

        logfile.start()
        self.breaks("only-in-the-log")
        text = report.build(shared_snapshot(EQUIPOS / "i5-10400"))
        self.assertNotIn("only-in-the-log", text)
        self.assertNotIn("silux.log", text)


class TestWhatRepeats(WithAFolder):

    def test_once_and_counted(self):
        logfile.start(window=True)
        clock = mock.patch.object(logfile.time, "monotonic", return_value=1000.0)
        with clock as now, mock.patch.object(os, "write", wraps=os.write) as write:
            for _time in range(500):
                self.breaks()
            self.assertEqual(write.call_count, 1)
            # Ten minutes on, if it goes on, how many times.
            now.return_value += logfile.REPEATS_EVERY_S
            self.breaks()
            self.assertEqual(write.call_count, 2)
            self.breaks()
            self.assertEqual(write.call_count, 2)
        logfile.stop()
        again = [e for e in self.entries() if e.startswith("again")]
        self.assertEqual(again, ["again ×500: ERROR ui.somewhere: ValueError: no",
                                 "again ×1: ERROR ui.somewhere: ValueError: no"])
        self.assertEqual(self.text().count("Traceback: here"), 1)
        self.assertEqual(self.stderr.getvalue().count("ValueError"), 1)

    def test_a_figure_does_not_make_it_another(self):
        logfile.start(window=True)
        self.breaks("timed out after 5.21 s at 0x7f3a2b")
        self.breaks("timed out after 6.4 s at 0x55e1c0")
        self.assertEqual(len(self.entries()), 2)

    def test_what_is_new_each_time_has_an_end(self):
        logfile.start(window=True)
        words = [f"{a}{b}{c}" for a in "abcdefghij" for b in "klmnopqrst" for c in "uvwxyz"]
        with mock.patch("silux.privacidad.Cover", _NoCover):
            for word in words:
                logfile.qt_message(logfile.WARNING, word)
            self.assertEqual(len(self.entries()), 1 + logfile.MAX_ENTRIES)
            # What breaks still has room.
            self.breaks()
        self.assertIn("ERROR ui.somewhere: ValueError: no", self.entries())
        logfile.stop()
        self.assertEqual(self.entries()[-1], "WARNING log: "
                         f"{len(words) - logfile.MAX_ENTRIES} more messages not written")


class _NoCover:
    def __init__(self, before=None):
        pass

    def text(self, text):
        return text


class TestItsSize(WithAFolder):

    def test_it_turns_and_there_are_two_at_most(self):
        with mock.patch.object(logfile, "LIMIT_BYTES", 4000):
            logfile.start(window=True)
            for word in ("alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf"):
                logfile.failure("ui", word, "x" * 1500)
        self.assertEqual(sorted(p.name for p in self.folder.glob("silux*")),
                         ["silux.log", "silux.log.1"])
        for file in self.folder.glob("silux*"):
            self.assertLessEqual(file.stat().st_size, 4000)
            self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o600)
        # Each one says what it is of.
        self.assertTrue(self.entries()[0].startswith("==== Silux "))
        self.assertIn("golf", self.text())

    def test_a_huge_message_keeps_its_two_ends(self):
        logfile.start(window=True)
        logfile.failure("ui", "E: " + "m" * 100_000, "first line\n" + "x" * 900_000 + "\nlast line")
        self.assertLess(self.file.stat().st_size, 20_000)
        self.assertIn("first line", self.text())
        self.assertIn("last line", self.text())

    def test_two_at_once_lose_nothing(self):
        """Eight processes on one log that turns meanwhile: every line whole."""
        code = ("import sys\n"
                "from silux import logfile, privacidad\n"
                "privacidad.Cover = type('C', (), {'__init__': lambda self, before=None: None,\n"
                "                                  'text': lambda self, t: t})\n"
                "logfile.LIMIT_BYTES = 60_000\n"
                "logfile.LOCK_TRIES = 2000\n"
                "logfile.start()\n"
                "for a in 'abcdefghij':\n"
                "    for b in 'klmno':\n"
                "        logfile.failure(sys.argv[1], a + b, 'x' * 100)\n"
                "print(logfile.problem())\n")
        running = [subprocess.Popen([sys.executable, "-c", code, f"p{letter}"], cwd=ROOT,
                                    stdout=subprocess.PIPE, text=True)
                   for letter in "abcdefgh"]
        for process in running:
            self.assertEqual(process.communicate(timeout=60)[0].strip(), "None")
        text = "".join(p.read_text() for p in self.folder.glob("silux.log*"))
        written = re.findall(r"^\S+ \S+ ERROR (p\w): (\w\w)\n    x{100}$", text, re.M)
        self.assertEqual(len(set(written)), 8 * 50)


    def test_one_turned_by_another_silux_meanwhile(self):
        """Opened, and before its turn comes another Silux turns it: what is
        written goes to the new one, not to the one already full."""
        logfile.start(window=True)
        real = logfile._lock
        turned = []

        def slow(fd):
            if not turned:
                turned.append(os.replace(self.file, self.folder / "silux.log.1"))
            return real(fd)
        with mock.patch.object(logfile, "_lock", slow):
            self.breaks()
        self.assertIn("ValueError: no", self.text())
        self.assertNotIn("ValueError", (self.folder / "silux.log.1").read_text())

    def test_nobody_else_writes_meanwhile(self):
        logfile.start(window=True)
        real, held = os.write, []

        def write(fd, data):
            with open(self.file, "rb") as other:
                try:
                    fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    held.append(True)
            return real(fd, data)
        with mock.patch.object(logfile.os, "write", write):
            self.breaks()
        self.assertEqual(held, [True])


class TestWhereItCantBe(WithAFolder):

    def check_it_goes_on(self):
        """Silux goes on, and what breaks is told with its traceback."""
        logfile.start(window=True)
        self.breaks()
        self.assertTrue(logfile.problem())
        said = self.stderr.getvalue()
        self.assertIn("Algo ha fallado en Silux (ValueError: no).", said)
        self.assertIn("Traceback: here", said)
        self.assertNotIn("silux.log", said)
        logfile.stop()

    def test_no_room(self):
        def full(*_args):
            raise OSError(errno.ENOSPC, "No space left on device")
        with mock.patch.object(logfile.os, "write", side_effect=full):
            self.check_it_goes_on()

    @unittest.skipIf(os.geteuid() == 0, "root writes anywhere")
    def test_a_read_only_folder(self):
        self.folder.mkdir()
        self.folder.chmod(0o500)
        self.addCleanup(self.folder.chmod, 0o700)
        self.check_it_goes_on()

    def test_a_link_is_not_followed(self):
        self.folder.mkdir()
        other = self.folder / "other"
        other.write_text("mine")
        other.chmod(0o644)
        self.file.symlink_to(other)
        self.check_it_goes_on()
        self.assertEqual(other.read_text(), "mine")
        # Not even its permissions, which are Silux's log's own.
        self.assertEqual(stat.S_IMODE(other.stat().st_mode), 0o644)

    def test_a_pipe_is_not_waited_for(self):
        self.folder.mkdir()
        os.mkfifo(self.file)
        self.check_it_goes_on()

    def test_somebody_elses_folder(self):
        self.folder.mkdir()
        with mock.patch.object(logfile.os, "geteuid", return_value=os.geteuid() + 1):
            self.check_it_goes_on()
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_nobodys_home(self):
        with mock.patch.dict(os.environ), \
                mock.patch.object(pathlib.Path, "home", side_effect=RuntimeError("no home")):
            del os.environ["XDG_DATA_HOME"]
            logfile.start(window=True)
            self.breaks()
            self.assertIsNotNone(logfile.open_it())

    def test_as_root_no_file(self):
        with mock.patch.object(logfile.os, "geteuid", return_value=0):
            logfile.start()
            self.breaks()
        self.assertFalse(self.folder.exists())
        self.assertFalse(logfile.says_it())

    def test_one_held_by_a_stopped_silux_does_not_wait(self):
        logfile.start(window=True)
        with open(self.file, "ab") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            self.breaks()
        self.assertIn("ValueError: no", self.text())


class TestTheTerminal(WithAFolder):

    def said(self, stream, environ=None, verbose=False):
        with mock.patch.dict(os.environ, {"TERM": "xterm", **(environ or {})}), \
                redirect_stderr(stream):
            if not (environ or {}).get("NO_COLOR"):
                os.environ.pop("NO_COLOR", None)
            logfile.start(window=True, verbose=verbose)
            self.breaks()
            logfile.qt_message(logfile.WARNING, "a small thing of Qt's")
            logfile.qt_message(logfile.ERROR, "a big thing of Qt's")
            logfile.stop()
        return stream.getvalue()

    def test_one_line_for_each_thing_that_breaks(self):
        with mock.patch.object(logfile, "shown_path", return_value="~/silux.log"):
            said = self.said(io.StringIO())
        self.assertEqual(said, "Error: Algo ha fallado en Silux (ValueError: no). "
                               "El detalle está en ~/silux.log\n"
                               "Error: a big thing of Qt's\n")

    def test_in_colour_only_on_a_terminal(self):
        self.assertIn("\x1b[31mError:\x1b[0m ", self.said(Terminal()))
        self.assertNotIn("\x1b", self.said(io.StringIO()))
        self.assertNotIn("\x1b", self.said(Terminal(), {"NO_COLOR": "1"}))
        self.assertNotIn("\x1b", self.said(Terminal(), {"TERM": "dumb"}))

    def test_verbose_says_it_all(self):
        said = self.said(io.StringIO(), verbose=True)
        for part in ("==== Silux", "Traceback: here", "Aviso: a small thing of Qt's"):
            self.assertIn(part.removeprefix("==== "), said)

    def test_a_terminal_that_is_gone(self):
        closed = io.StringIO()
        closed.close()
        for stream in (closed, None):
            out = io.StringIO()
            with self.subTest(stream=stream), mock.patch.object(sys, "stderr", stream), \
                    redirect_stdout(out):
                logfile.start(window=True, verbose=True)
                self.breaks()
                logfile.stop()
            # Nor on the other one, where the JSON goes.
            self.assertEqual(out.getvalue(), "")


CRASH = ("Silux 2026.12.23 · Arch Linux\n"
         "Fatal Python error: Segmentation fault\n\n"
         "Current thread 0x00007f1 (most recent call first):\n"
         '  File "/home/ana/silux/ui/app.py", line 7 in paint\n\n'
         "Extension modules: shiboken6.Shiboken, PySide6.QtCore (total: 2)\n")


class TestACrashOfBefore(WithAFolder):

    def left_behind(self, name="crash-abcd1234.txt", text=CRASH):
        self.folder.mkdir(exist_ok=True)
        (self.folder / name).write_text(text)
        return self.folder / name

    def test_it_goes_to_the_log_clean_and_its_file_away(self):
        left = self.left_behind()
        logfile.start(window=True)
        self.assertFalse(left.exists())
        text = self.text()
        self.assertIn("ERROR crash: on 20", text)
        self.assertIn("Silux 2026.12.23 · Arch Linux", text)
        self.assertIn('    Fatal Python error: Segmentation fault', text)
        self.assertIn('File "/home/[user]/silux/ui/app.py", line 7 in paint', text)
        self.assertNotIn("ana", text)
        self.assertNotIn("Extension modules", text)
        self.assertIn("Silux se cerró de golpe la última vez.", self.stderr.getvalue())

    def test_two_crashes_are_two(self):
        self.left_behind()
        self.left_behind("crash-wxyz5678.txt", CRASH.replace("paint", "resize"))
        logfile.start(window=True)
        self.assertIn("in paint", self.text())
        self.assertIn("in resize", self.text())
        self.assertEqual(self.stderr.getvalue().count("de golpe"), 1)

    def test_one_that_ended_well_or_was_killed_says_nothing(self):
        left = self.left_behind(text="Silux 2026.12.23 · Arch Linux\n")
        empty = self.left_behind("crash-00000000.txt", "")
        logfile.start(window=True)
        self.assertFalse(left.exists() or empty.exists())
        self.assertNotIn("crash", self.text())
        self.assertEqual(self.stderr.getvalue(), "")

    def test_the_one_of_a_silux_still_open_is_its_own(self):
        left = self.left_behind()
        with open(left) as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            logfile.start(window=True)
        self.assertTrue(left.exists())
        self.assertNotIn("Segmentation", self.text())

    def test_it_waits_while_the_log_cannot_be_written(self):
        left = self.left_behind()
        self.file.mkdir()
        logfile.start(window=True)
        self.assertTrue(left.exists())

    def test_its_file_is_never_standard_error(self):
        """Started with `2>&-`: the next file opened is number 2, and what a
        driver says there went to it, uncovered, and passed for a crash."""
        code = ("import os\n"
                "from silux import logfile\n"
                "real, opened = logfile._write_all, []\n"
                "logfile._write_all = lambda fd, data: (opened.append(fd), real(fd, data))\n"
                "logfile.start(window=True)\n"
                "try:\n"
                "    os.write(2, b'/home/ana: a driver')\n"
                "except OSError:\n"
                "    pass\n"
                "print(min(opened), logfile._log._crash_fd, flush=True)\n"
                "os._exit(0)\n")
        env = {name: value for name, value in os.environ.items() if name != "PYTHONFAULTHANDLER"}
        done = subprocess.run(["sh", "-c", 'exec "$0" -c "$1" 2>&-', sys.executable, code],
                              cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, timeout=60)
        lowest, trap = map(int, done.stdout.split())
        self.assertGreater(lowest, 2)
        self.assertGreater(trap, 2)
        for file in self.folder.iterdir():
            self.assertNotIn("a driver", file.read_text())
        # Killed without closing, and still nothing to tell.
        logfile.start(window=True)
        self.assertNotIn("ERROR crash", self.text())

    def test_nothing_else_in_the_folder_is_touched(self):
        mine = self.left_behind("crash-notes.txt")
        logfile.start(window=True)
        self.assertTrue(mine.exists())


class TestAChildThatCrashes(WithAFolder):

    def test_its_traceback_is_in_the_log_and_not_on_the_page(self):
        from silux import childrun

        logfile.start(window=True)
        outcome = childrun.run("tests.crashing_child", "segv")
        self.assertEqual(outcome.detail, "exit -11")
        self.assertIn("WARNING tests.crashing_child: the child process died: SIGSEGV", self.text())
        self.assertIn("in falls", self.text())
        self.assertEqual(self.stderr.getvalue(), "")

    def test_the_ones_that_do_not_go_through_childrun(self):
        """The one that asks the drivers, where a driver that falls is the
        usual thing, and the simple memory measure."""
        from silux import gpuapi, membench, pychild

        crashing = pychild.command("tests.crashing_child", "segv")
        env = {name: value for name, value in os.environ.items() if name != "PYTHONFAULTHANDLER"}
        for name, ask in (("gpuapi", gpuapi.query), ("membench", lambda: membench.query(None))):
            logfile.start(window=True)
            with self.subTest(name), mock.patch.object(pychild, "command", return_value=crashing), \
                    mock.patch.dict(os.environ, env, clear=True):
                ask()
                said, _sep, trace = self.text().partition(f"WARNING silux.{name}: the child ")
                self.assertTrue(trace.startswith("process died: SIGSEGV"), said[-300:])
                self.assertIn("in falls", trace)

    def test_one_stopped_by_silux_is_no_crash(self):
        from silux import childrun

        logfile.start(window=True)
        stop = threading.Event()
        threading.Timer(0.5, stop.set).start()
        self.assertTrue(childrun.run("tests.crashing_child", "wait", stop=stop).cancelled)
        # Nor one that took too long.
        self.assertEqual(childrun.run("tests.crashing_child", "wait", timeout_s=0.5).detail,
                         "exit -9")
        self.assertNotIn("crashing_child", self.text())


class TestOpeningIt(WithAFolder):

    def test_with_the_desktops_program_and_the_counts_in(self):
        logfile.start(window=True)
        self.breaks()
        self.breaks()
        with mock.patch("silux.system_env.open_path", return_value=True) as opened:
            self.assertIsNone(logfile.open_it())
        opened.assert_called_once_with(str(self.file))
        self.assertIn("again ×1", self.text())

    def test_deleted_with_the_window_open(self):
        logfile.start(window=True)
        self.file.unlink()
        with mock.patch("silux.system_env.open_path", return_value=True):
            self.assertIsNone(logfile.open_it())
        self.assertTrue(self.entries()[0].startswith("==== Silux "))

    def test_when_it_cannot_it_says_why(self):
        with mock.patch("silux.system_env.open_path", return_value=False) as opened:
            self.assertEqual(logfile.open_it(), i18n._("log.open.none"))
            opened.assert_not_called()
            logfile.start(window=True)
            self.assertIn("No se ha podido abrir", logfile.open_it())
            logfile.stop()
            self.file.unlink()
            self.file.mkdir()
            logfile.start(window=True)
            self.assertIn("No se puede escribir", logfile.open_it())


if __name__ == "__main__":
    unittest.main()
