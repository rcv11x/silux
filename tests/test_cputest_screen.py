"""`--cpu-test` on a terminal: its screen while it runs, and its result.

In a process of its own on a terminal of its own, as a shell gives it, and
read as a person would (`emulated_terminal`). The test's child is made up: it
says ten seconds of a test each tenth of one.
"""

import dataclasses
import fcntl
import io
import json
import os
import pathlib
import pickle
import pty
import re
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from silux import cli, cputest, cputest_screen, options, render
from silux.i18n import _
from tests.emulated_terminal import Emulated
from tests.test_cputest_tab import standard
from tests.test_equipos import EQUIPOS, shared_snapshot

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROGRAM = "./silux-x86_64.AppImage"
PROCESS = """
import fcntl, json, os, pathlib, pickle, sys, termios, time
from unittest import mock
fcntl.ioctl(0, termios.TIOCSCTTY, 0)
from silux import cli, cputest, cputest_screen, i18n

steps, saved = int(sys.argv[1]), pathlib.Path(sys.argv[2])
snapshot, result, earlier = pickle.loads((saved.parent / "made-up").read_bytes())

def run_watched(collector, allowed, threads, seconds, follow, see=None):
    if see is not None:
        see(snapshot)
    hears = follow(cputest.make_plan(allowed, threads, seconds))
    for step in range(1, steps + 1):
        if hears is not None:
            hears({"done": [[0, step, 0]], "active": [], "ns": step * 10_000_000_000,
                   "rays": step * 500_000_000, "work": step * 2_150_000_000})
        time.sleep(0.1)
    return result

i18n.TERMINAL = os.environ["SPEAKS"]
sys.argv = ["silux", *sys.argv[3:]]
print("$ silux --cpu-test", flush=True)
with mock.patch.object(cputest, "native_module",
                       return_value=mock.Mock(allowed_cpus=lambda: list(range(16)))), \\
        mock.patch.object(cputest, "run_watched", run_watched), \\
        mock.patch.object(cputest, "load_history", lambda: [earlier]), \\
        mock.patch.object(cputest, "append_history", lambda one: saved.write_text("saved")), \\
        mock.patch.object(cputest_screen.Screen, "EVERY_S", 0.1), \\
        mock.patch.object(cli.CpuTestProgress, "EVERY_S", 0.1), \\
        mock.patch("silux.cli.Collector"):
    code = cli.main(sys.argv[1:])
sys.exit(code)
"""


class OnATerminal:
    """`--cpu-test` running, and what its terminal shows."""

    def __init__(self, columns: int = 90, lines: int = 30, steps: int = 36, arguments=(),
                 speaks: str = "es", encoding: str = "utf-8", **environment) -> None:
        self.ours, self.its = pty.openpty()
        self.encoding = encoding
        self.screen = Emulated(columns or 80, lines or 24)
        self.size(columns, lines, told=False)
        folder = tempfile.TemporaryDirectory()
        self._folder = folder
        self.saved = pathlib.Path(folder.name) / "saved"
        # Made here: what makes them brings Qt, a second for each process.
        (self.saved.parent / "made-up").write_bytes(pickle.dumps(
            (shared_snapshot(EQUIPOS / "5800x3d"), standard(), standard(score=561.0))))
        self.said: list[tuple[float, bytes]] = []
        clean = {name: value for name, value in os.environ.items()
                 if name not in ("NO_COLOR", "APPIMAGE", "COLUMNS", "LINES")}
        self.process = subprocess.Popen(
            [sys.executable, "-c", PROCESS, str(steps), str(self.saved), "--cpu-test",
             "--duration", "300", *arguments],
            stdin=self.its, stdout=self.its, stderr=self.its, start_new_session=True,
            env={**clean, "PYTHONPATH": str(ROOT), "TERM": "xterm-256color", "SPEAKS": speaks,
                 "PYTHONIOENCODING": encoding, "QT_QPA_PLATFORM": "offscreen", **environment})

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait()
        os.close(self.ours)
        os.close(self.its)
        self._folder.cleanup()

    def size(self, columns: int, lines: int, told: bool = True) -> None:
        fcntl.ioctl(self.its, termios.TIOCSWINSZ, struct.pack("HHHH", lines, columns, 0, 0))
        if told:
            self.screen.resize(columns, lines)

    def read(self, seconds: float) -> None:
        if select.select([self.ours], [], [], seconds)[0]:
            data = os.read(self.ours, 65536)
            self.said.append((time.monotonic(), data))
            self.screen.feed(data, self.encoding)

    def until(self, condition, what: str) -> None:
        limit = time.monotonic() + 20
        while not condition():
            if time.monotonic() > limit:
                raise AssertionError(f"never {what}:\n{self.screen.text()}")
            self.read(0.05)

    def shows(self, text: str) -> None:
        self.until(lambda: text in self.screen.text(), f"«{text}»")

    def ends(self) -> int:
        self.until(lambda: self.process.poll() is not None, "ended")
        while select.select([self.ours], [], [], 0.05)[0]:
            self.read(0)
        return self.process.returncode

    def echoes(self) -> bool:
        return bool(termios.tcgetattr(self.its)[3] & termios.ECHO)

    @property
    def bytes(self) -> bytes:
        return b"".join(data for _when, data in self.said)


class TestTheScreen(unittest.TestCase):

    def assert_given_back(self, terminal: OnATerminal) -> None:
        """The terminal is as it was, with what was on it."""
        self.assertFalse(terminal.screen.apart)
        self.assertTrue(terminal.screen.cursor_shown)
        self.assertTrue(terminal.echoes())
        self.assertTrue(terminal.screen.text().startswith("$ silux --cpu-test"))

    def test_from_its_warm_up_to_its_result(self):
        with OnATerminal() as terminal:
            terminal.shows("Calentando")
            self.assertTrue(terminal.screen.apart)
            self.assertFalse(terminal.screen.cursor_shown)
            self.assertFalse(terminal.echoes())
            self.assertNotIn("Puntos", terminal.screen.text())
            terminal.shows("de momento")
            shown = terminal.screen.text()
            for said in ("AMD Ryzen 7 5800X3D · 8 núcleos / 16 hilos", "Estándar (5 min)", "Midiendo",
                         "Errores       ninguno", "GHz ahora", "pico de 44 °C", "último minuto",
                         "Ctrl+C para cancelar"):
                self.assertIn(said, shown)
            # 215 million a second, against the reference machine's.
            points = cputest.points(2.15e8, cputest.reference_scales()[-1], "all")
            self.assertIn(f"{round(points)} de momento", shown)
            self.assertEqual(terminal.ends(), 0)
            self.assert_given_back(terminal)
            shown = terminal.screen.text()
            for said in ("987 puntos   99 % de un AMD Ryzen 7 5800X3D",
                         "Entra en la comparación con otros equipos.", "561 puntos   limpia",
                         "--report informe.md", "--send informe.md"):
                self.assertIn(said, shown)
            self.assertNotIn("Midiendo", shown)
            self.assertTrue(terminal.saved.exists())

    def test_ctrl_c_gives_the_terminal_back_as_it_was(self):
        with OnATerminal(steps=600) as terminal:
            terminal.shows("Midiendo")
            os.write(terminal.ours, b"typed\x03")
            self.assertEqual(terminal.ends(), 130)
            self.assert_given_back(terminal)
            self.assertEqual(terminal.screen.text().splitlines(),
                             ["$ silux --cpu-test", "Cancelada. Una prueba parada no da cifra."])
            self.assertFalse(terminal.saved.exists())

    def test_so_does_being_asked_to_end(self):
        with OnATerminal(steps=600) as terminal:
            terminal.shows("Midiendo")
            terminal.process.send_signal(signal.SIGTERM)
            self.assertEqual(terminal.ends(), 143)
            self.assert_given_back(terminal)

    def test_ctrl_z_does_nothing(self):
        """Stopped halfway, what it says it measured is something else."""
        with OnATerminal(steps=20) as terminal:
            terminal.shows("Calentando")
            os.write(terminal.ours, b"\x1a")
            self.assertEqual(terminal.ends(), 0)
            self.assert_given_back(terminal)

    def test_only_what_changes_is_written(self):
        """Over SSH too: under a kilobyte a second, and never the whole
        screen cleared again, which is what flickers."""
        with OnATerminal(steps=30) as terminal:
            terminal.shows("de momento")
            before = len(terminal.said)
            began = time.monotonic()
            while time.monotonic() - began < 1:
                terminal.read(0.05)
            drawn = b"".join(data for _when, data in terminal.said[before:])
            # Ten turns here, which are ten seconds of the real one.
            self.assertLess(len(drawn), 10 * 1024)
            self.assertNotIn(b"\033[2J", drawn)
            self.assertNotIn("AMD Ryzen".encode(), drawn)

    def test_whatever_its_size(self):
        for columns, lines in ((40, 30), (30, 5), (20, 2), (0, 0), (300, 100)):
            with self.subTest(columns=columns, lines=lines), \
                    OnATerminal(columns, lines, steps=20) as terminal:
                terminal.shows("Midiendo")
                rows = terminal.screen.text().splitlines()
                # The first is the first: nothing scrolled, and nothing wrapped.
                self.assertTrue(rows[0].startswith("  "), rows)
                self.assertEqual(sum("Midiendo" in row for row in rows), 1)
                self.assertIn("%", next(row for row in rows if "Midiendo" in row))
                self.assertEqual(terminal.ends(), 0)

    def test_one_that_changes_size(self):
        with OnATerminal(steps=60) as terminal:
            terminal.shows("último minuto")
            for columns, lines, curve in ((44, 20, 0), (100, 30, 1)):
                terminal.size(columns, lines)
                already = len(terminal.bytes)
                terminal.until(lambda: b"\033[2J" in terminal.bytes[already:], "redrawn")
                # Whole again: one of each, and nothing of the size before.
                terminal.until(lambda: [terminal.screen.text().count(said) for said in (
                    "Midiendo", "Ctrl+C para cancelar", "último minuto")] == [1, 1, curve], "whole")

    def test_without_colours(self):
        coloured = re.compile(rb"\033\[[\d;]*m")
        for name, environment, arguments, has in (
                ("as it comes", {}, (), True), ("NO_COLOR", {"NO_COLOR": "1"}, (), False),
                ("--no-color", {}, ("--no-color",), False)):
            with self.subTest(name), OnATerminal(steps=12, arguments=arguments, **environment) as terminal:
                terminal.shows("Midiendo")
                self.assertEqual(terminal.ends(), 0)
                self.assertEqual(bool(coloured.search(terminal.bytes)), has)

    def test_a_terminal_that_isnt_utf8(self):
        """Its own letters where it has them, and never a «?» for ours."""
        for encoding, title in (("iso-8859-1", "Prueba de procesador"), ("ascii", "Processor test")):
            with self.subTest(encoding), OnATerminal(
                    steps=20, encoding=encoding, speaks="en" if encoding == "ascii" else "es") as terminal:
                terminal.shows("###")
                self.assertIn(title, terminal.screen.text())
                self.assertEqual(terminal.ends(), 0)
                # «°» is the one thing ASCII has no letter for.
                self.assertNotIn("?", terminal.screen.text().replace("? C", "").replace("?C", ""))

    def test_the_linux_consoles_font(self):
        with OnATerminal(steps=20, TERM="linux") as terminal:
            terminal.shows("###")
            self.assertNotIn("▇", terminal.screen.text())
            self.assertIn(" · ", terminal.screen.text())
            self.assertEqual(terminal.ends(), 0)

    def test_one_that_cant_move_back_gets_lines(self):
        with OnATerminal(steps=20, TERM="dumb") as terminal:
            self.assertEqual(terminal.ends(), 0)
            self.assertNotIn(b"\033", terminal.bytes)
            self.assertIn("Calentando", terminal.screen.text())
            self.assertIn("987 puntos", terminal.screen.text())

    def test_one_somebody_paused(self):
        """Ctrl+S. The test goes on and is saved; the terminal gets the rest
        when it is let go."""
        with OnATerminal(steps=20) as terminal:
            terminal.shows("Midiendo")
            termios.tcflow(terminal.its, termios.TCOOFF)
            terminal.until(terminal.saved.exists, "saved")
            termios.tcflow(terminal.its, termios.TCOON)
            self.assertEqual(terminal.ends(), 0)
            self.assert_given_back(terminal)
            self.assertIn("987 puntos", terminal.screen.text())

    def test_with_json_the_json_of_always(self):
        with OnATerminal(steps=12, lines=200, arguments=("--json",)) as terminal:
            self.assertEqual(terminal.ends(), 0)
            self.assertFalse(terminal.screen.apart)
            self.assertNotIn(b"\033[?1049h", terminal.bytes)
            shown = terminal.bytes.decode()
            self.assertEqual(json.loads(shown[shown.index("{"):])["score"], 987.0)

    def test_in_english_too(self):
        with OnATerminal(speaks="en") as terminal:
            terminal.shows("so far")
            self.assertEqual(terminal.ends(), 0)
            self.assertIn("It goes in the comparison with other machines.", terminal.screen.text())


class TestWhoGetsIt(unittest.TestCase):

    def test_a_size_whatever_python_says_of_none(self):
        """3.10's `shutil` gives back the 0 by 0 of a serial console."""
        with mock.patch.object(os, "get_terminal_size", return_value=os.terminal_size((0, 0))), \
                mock.patch.object(cli.shutil, "get_terminal_size",
                                  return_value=os.terminal_size((0, 0))):
            self.assertEqual(cli._terminal_size(mock.Mock(fileno=lambda: 1)), (80, 24))
            self.assertEqual(options.help_width(), 79)

    def test_not_a_job_left_behind(self):
        """`silux --cpu-test &`: it would draw over what is being typed."""
        out = mock.Mock(fileno=lambda: 1)
        for front, said in ((os.getpgrp(), True), (os.getpgrp() + 1, False), (OSError(), True)):
            with self.subTest(front), mock.patch.object(os, "tcgetpgrp", side_effect=[front]):
                self.assertIs(cli._in_front(out), said)

    def test_not_a_file(self):
        with mock.patch.object(cli, "cpu_test", return_value=0) as written, \
                mock.patch.object(cli, "cpu_test_shown", return_value=0) as shown, \
                mock.patch("silux.cli.Collector"), redirect_stdout(io.StringIO()), \
                redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["--cpu-test"]), 0)
        self.assertEqual((written.call_count, shown.call_count), (1, 0))


class TestWhatItSaysAtTheEnd(unittest.TestCase):

    def said(self, result, earlier=(), columns: int = 90) -> str:
        look = cputest_screen.Look(columns, 30, cli.Style(False))
        return cputest_screen.ended(result, earlier, look, PROGRAM)

    def test_the_command_for_the_standard_one(self):
        quick = dataclasses.replace(standard(), seconds_asked=60.0)
        self.assertIn(f"\n    {PROGRAM} --cpu-test --duration 300\n", self.said(quick))
        one = dataclasses.replace(quick, threads_asked="one")
        self.assertIn(f"\n    {PROGRAM} --cpu-test --duration 300 --threads one\n", self.said(one))
        self.assertNotIn("--duration", self.said(standard()))

    def test_each_warning_and_why_it_isnt_compared(self):
        result = dataclasses.replace(standard(), on_battery=True, throttled=True, throttled_ms=4000)
        said = " ".join(self.said(result).split())
        for code in ("battery", "throttled"):
            self.assertIn(render.cpu_test_after(code, result), said)
        self.assertIn(render.cpu_test_unranked(result), said)
        self.assertNotIn(_("cli.cputest.compared"), said)

    def test_heat_alone_doesnt_leave_it_out(self):
        said = self.said(dataclasses.replace(standard(), throttled=True, throttled_ms=4000))
        self.assertIn(_("cli.cputest.compared"), said)

    def test_the_tests_before_with_their_reason(self):
        clean = standard()
        for changes, why in (
                ({}, _("cli.cputest.clean")),
                ({"on_battery": True}, _("cli.cputest.why.battery")),
                ({"on_battery": True, "throttled": True}, _("cli.cputest.andmore").format(
                    why=_("cli.cputest.why.throttled"), n=1))):
            with self.subTest(changes):
                said = self.said(clean, [dataclasses.replace(clean, **changes)])
                self.assertRegex(said, rf"987 \S+   {re.escape(why)}\n")
        many = [dataclasses.replace(clean, timestamp=float(n)) for n in range(9)]
        self.assertEqual(self.said(clean, many).count(render.threads(16) + "   "),
                         cputest_screen.EARLIER_TESTS)

    def test_a_reason_for_every_warning(self):
        self.assertEqual(set(cputest_screen.SHORT_REASONS), set(render.CPU_TEST_AFTER))

    def test_one_that_gave_no_figure(self):
        for reason in ("no_memory", "failed", "wrong_units"):
            result = dataclasses.replace(standard(), rate=None, rays_per_s=None, reason=reason,
                                         detail="it broke", wrong=3)
            with self.subTest(reason):
                said = " ".join(self.said(result).split())
                self.assertIn(render.cpu_test_outcome(result), said)
                self.assertNotIn(_("cli.cputest.tosend"), said)

    def test_no_command_is_cut_and_no_text_is_wider(self):
        clean = standard()
        result = dataclasses.replace(clean, seconds_asked=60.0, on_battery=True)
        for columns in (30, 50, 90, 200):
            with self.subTest(columns):
                lines = self.said(result, [clean], columns).splitlines()
                self.assertIn(f"    {PROGRAM} --cpu-test --duration 300", lines)
                wide = [line for line in lines if len(line) > columns and PROGRAM not in line
                        and _("cli.cputest.clean") not in line and _("cputest.title") not in line
                        and _("cputest.history.title") not in line]
                self.assertEqual(wide, [])


class TestTheCurve(unittest.TestCase):

    def test_from_nothing_to_its_highest(self):
        self.assertEqual(cputest_screen.curve([0, 1, 2, 3, 4], 60), "▁▂▄▆▇")
        # A drop to a quarter isn't the bottom, nor a tremble a fall.
        self.assertEqual(cputest_screen.curve([100, 99, 25, 100], 60), "▇▇▂▇")
        self.assertEqual(cputest_screen.curve(range(100), 3), "▇▇▇")
        for nothing in ([], [0, 0]):
            self.assertEqual(cputest_screen.curve(nothing, 60), "")
        self.assertEqual(cputest_screen.curve([1, 2], 0), "")


if __name__ == "__main__":
    unittest.main()
