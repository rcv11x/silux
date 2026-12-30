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
            hears({"done": [[0, step, 0]] * 500, "active": [], "ns": step * 10_000_000_000,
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
                 speaks: str = "es", encoding: str = "utf-8", piped: bool = False,
                 **environment) -> None:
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
            stdin=self.its, stdout=subprocess.PIPE if piped else self.its, stderr=self.its,
            start_new_session=True,
            env={**clean, "PYTHONPATH": str(ROOT), "TERM": "xterm-256color", "SPEAKS": speaks,
                 "PYTHONIOENCODING": encoding, "QT_QPA_PLATFORM": "offscreen", **environment})

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait()
        if self.process.stdout is not None:
            self.process.stdout.close()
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
                         "Errores       ninguno", "GHz ahora", "pico de 44 °C", "últimos ",
                         "Ctrl+C para cancelar"):
                self.assertIn(said, shown)
            # 215 million a second, against the reference machine's.
            points = cputest.points(2.15e8, cputest.reference_scales()[-1], "all")
            self.assertIn(f"{round(points)} de momento", shown)
            self.assertEqual(terminal.ends(), 0)
            self.assert_given_back(terminal)
            shown = terminal.screen.text()
            for said in ("  ┏━┓ ┏━┓ ╺━┓\n", "99 % de un AMD Ryzen 7 5800X3D",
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
            terminal.shows("últimos 60 s")
            for columns, lines, curve in ((44, 20, 0), (100, 30, 1)):
                terminal.size(columns, lines)
                already = len(terminal.bytes)
                terminal.until(lambda: b"\033[2J" in terminal.bytes[already:], "redrawn")
                # Whole again: one of each, and nothing of the size before.
                terminal.until(lambda: [terminal.screen.text().count(said) for said in (
                    "Midiendo", "Ctrl+C para cancelar", "últimos 60 s")] == [1, 1, curve], "whole")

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
            terminal.shows("últimos")
            self.assertIn("____", terminal.screen.text())
            self.assertIn(" · ", terminal.screen.text())
            self.assertEqual(terminal.ends(), 0)
            self.assertIn("987 puntos", terminal.screen.text())
            self.assertNotRegex(terminal.bytes.decode(), "[\u2800-\u28ff━┃╾]")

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
            self.assertIn("99 % de un AMD", terminal.screen.text())

    def test_to_another_program_the_json_of_always(self):
        """`silux --cpu-test | another`, from a terminal: the JSON to it, and
        how it goes on the terminal."""
        with OnATerminal(steps=12, piped=True) as terminal:
            greeting, said = terminal.process.stdout.read().decode().split("\n", 1)
            self.assertEqual(greeting, "$ silux --cpu-test")
            said = json.loads(said)
            self.assertEqual(terminal.ends(), 0)
            self.assertEqual((said["score"], said["comparable"]), (987.0, True))
            self.assertNotIn(b"\033[?1049h", terminal.bytes)
            self.assertIn("Calentando", terminal.bytes.decode())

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

    def test_a_second_ctrl_c_doesnt_leave_the_terminal_halfway(self):
        for one in (signal.SIGINT, signal.SIGTERM):
            with self.subTest(one):
                read, write = os.pipe()
                self.addCleanup(os.close, read)
                with os.fdopen(write, "w", encoding="utf-8") as out:
                    screen = cputest_screen.Screen(out, cli.Style(False))
                    before = signal.getsignal(one)
                    screen.start(cputest.make_plan(range(1), "one", 60.0))
                    with mock.patch.object(screen, "_thread",
                                           mock.Mock(join=lambda timeout: signal.raise_signal(one))):
                        screen.close()
                    self.assertEqual(signal.getsignal(one), before)
                self.assertTrue(os.read(read, 65536).decode().endswith(cli.SCREEN_OFF))

    def test_a_duration_that_isnt_one(self):
        for given in ("inf", "nan", "0", "-5"):
            said = io.StringIO()
            with self.subTest(given), mock.patch("silux.cli.Collector"), redirect_stderr(said):
                self.assertEqual(cli.main(["--cpu-test", f"--duration={given}"]), 2)
                self.assertIn("--duration", said.getvalue())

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

    def said(self, result, earlier=(), columns: int = 90, lines: int = 60) -> str:
        look = cputest_screen.Look(columns, lines, cli.Style(False))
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


    def test_the_score_in_large_where_there_is_room(self):
        self.assertIn("\n  ┏━┓ ┏━┓ ╺━┓\n  ┗━┫ ┣━┫   ┃   puntos\n  ╺━┛ ┗━┛   ╹   99 % de un AMD Ryzen 7 5800X3D\n",
                      self.said(standard()))
        # Said once, and with letters where there are no strokes or no room.
        self.assertNotIn("987", self.said(standard()))
        self.assertIn("987 puntos", self.said(standard(), columns=40))
        plain = cputest_screen.Look(90, 30, cli.Style(False), fine=False)
        self.assertIn("987 puntos   99 % de un", cputest_screen.ended(standard(), (), plain, PROGRAM))
        # With no score there is nothing to write in large.
        self.assertIn(render.cpu_test_figure(standard(table="0ld")), self.said(standard(table="0ld")))

    def test_one_threads_score_says_so_beside_it(self):
        one = standard(threads="one")
        self.assertIn("┃   puntos · 1 hilo\n", self.said(one))
        self.assertIn("987 puntos · 1 hilo\n", self.said(one, columns=40))
        self.assertIn("┃   puntos\n", self.said(standard()))

    def test_the_machine_and_the_silux_that_measured(self):
        for changes, said in (
                ({"cores": 8, "version": "2026.12.31"}, ("Silux 2026.12.31\n", "5800X3D · 8 núcleos / 16 hilos")),
                ({"cores": None}, ("· Silux\n", "5800X3D · 16 hilos\n")),
                ({"cores": None, "logical": None}, ("5800X3D\n",))):
            with self.subTest(changes):
                for one in said:
                    self.assertIn(one, self.said(standard(**changes)))
        self.assertNotIn(_("cli.cputest.machine"), self.said(standard(brand=None)))

    def test_a_machine_with_two_processors(self):
        """As the comparison and the screen while it runs say them."""
        xeon, other = "Intel(R) Xeon(R) CPU E5-2640 0 @ 2.50GHz", "Intel(R) Xeon(R) CPU E5-2650 0 @ 2.00GHz"
        for brand, processors, name in (
                (xeon, 2, "2 × Intel Xeon E5-2640"),
                (xeon, None, "Intel Xeon E5-2640"),              # saved by an older Silux
                (f"{xeon} + {other}", 2, "Intel Xeon E5-2640 + Intel Xeon E5-2650")):
            with self.subTest(name=name):
                result = standard(brand=brand, processors=processors, cores=12, logical=24)
                self.assertIn(f"  {name} · 12 núcleos / 24 hilos\n", self.said(result))

    def test_the_score_stays_on_the_terminal(self):
        """What doesn't fit goes by how little it says of this test."""
        clean = standard(temperature_peak_c=70.0, cores=8)
        busy = dataclasses.replace(clean, background_pct=11.0, seconds_asked=60.0)
        before = [clean] * 9
        history, drawn, send = _("cputest.history.title"), "⣀⣀", "--send"
        for lines, has in ((60, (True, True, True)), (30, (True, True, True)), (24, (False, True, True)),
                           (22, (False, False, True)), (18, (False, False, False))):
            with self.subTest(lines):
                said = self.said(clean, before, lines=lines)
                self.assertEqual(tuple(one in said for one in (history, drawn, send)), has)
                # With the shell's prompt under it.
                self.assertLess(said.count("\n"), lines)
                self.assertIn("puntos", said)
                self.assertIn(_("cli.cputest.pace.steady"), said)
                self.assertIn(_("cli.cputest.compared"), said)
        said = self.said(busy, before, columns=80, lines=24)
        self.assertLess(said.count("\n"), 24)
        self.assertIn(render.cpu_test_after("busy", busy), " ".join(said.split()))
        self.assertIn("--duration 300", said)

    def test_only_what_a_report_brings_is_offered_to_send(self):
        """`report.cpu_test` has the latest test the comparison takes."""
        send = _("cli.cputest.tosend")
        self.assertIn(send, self.said(standard()))
        for changes in ({"seconds_asked": 60.0}, {"on_battery": True}, {"background_pct": 20.0}):
            with self.subTest(changes):
                self.assertNotIn(send, self.said(standard(**changes)))
        # As root it is saved nowhere.
        look = cputest_screen.Look(90, 60, cli.Style(False))
        said = " ".join(cputest_screen.ended(standard(), (), look, PROGRAM, saved=False).split())
        self.assertNotIn(send, said)
        self.assertNotIn(_("cli.cputest.compared"), said)
        self.assertIn(_("cli.cputest.notsaved"), said)

    def test_a_short_fall_in_a_long_test_is_drawn(self):
        for at in range(180):
            curve = tuple(1e9 if one == at else 4e9 for one in range(180))
            said = self.said(standard(seconds_asked=1800.0, curve=curve))
            drawn = [line for line in said.splitlines() if "⣀" in line or "⠉" in line]
            self.assertTrue(set("".join(drawn[-1].split("   ")[-2])) - {"⣀", " "}, (at, drawn))

    def test_a_length_of_ones_own_has_no_name(self):
        self.assertIn("Render · 10 s · ", self.said(standard(seconds_asked=10.0)))
        self.assertIn("Render · Estabilidad (30 min) · ", self.said(standard(seconds_asked=1800.0)))

    def test_its_whole_rate(self):
        fell = self.said(standard(curve=(4e9, 4e9, 1e9, 4e9)))
        for said in ("bajó al 25 %", "de su máximo", "en 5 min"):
            self.assertIn(said, fell)
        self.assertIn("estable", self.said(standard(curve=(4e9, 3.9e9))))
        # One stretch alone is nothing to compare, and a narrow one has no room.
        self.assertNotIn(_("cli.cputest.pace"), self.said(standard(curve=(4e9,))))
        self.assertNotIn(_("cli.cputest.pace"), self.said(standard(), columns=50))


class TestTheLine(unittest.TestCase):

    def test_from_nothing_to_its_best(self):
        self.assertEqual(cputest_screen.fine_line([100] * 4, 100, 2, 3), ["⠉⠉", "  ", "  "])
        # A tremble isn't a fall; a quarter is a quarter, joined on its way.
        self.assertEqual(cputest_screen.fine_line([100, 93], 100, 1, 3), ["⠉", " ", " "])
        self.assertEqual(cputest_screen.fine_line([100, 25, 25, 25], 100, 2, 3), ["⢱ ", "⢸ ", "⠈⠉"])
        self.assertEqual(cputest_screen.fine_line([0, 0], 100, 1, 3), [" ", " ", "⣀"])

    def test_the_latest_at_the_right(self):
        self.assertEqual(cputest_screen.fine_line([100], 100, 3, 2), ["  ⠈", "   "])
        self.assertEqual(cputest_screen.fine_line([0] * 50 + [100] * 6, 100, 3, 2)[0], "⠉⠉⠉")

    def test_in_ascii(self):
        self.assertEqual(cputest_screen.plain_line([9, 9, 1, 1, 1, 1, 9, 9], 9, 5, 3),
                         [" -. .", "  | |", "  '-'"])
        # A short fall is the one that counts of its cell.
        self.assertEqual(cputest_screen.plain_line([9, 9, 1, 9], 9, 2, 2), ["-.", " '"])

    def test_how_much_it_held(self):
        for curve, did in (((), None), ((5.0,), None), ((0.0, 0.0), None),
                           ((4.0, 1.0, 4.0), ("fell", 0.25)), ((4.0, 5.0, 4.0), ("fell", 0.8)),
                           # One that got going didn't fall, nor was it steady.
                           ((1.0, 4.0, 4.0), ("rose", 0.25)), ((0.0, 4.0), ("rose", 0.0)),
                           ((9.5, 10.0, 9.6), ("steady", 0.95))):
            with self.subTest(curve):
                self.assertEqual(cputest_screen.held(curve), did)

    def test_a_slow_board_that_is_steady_isnt_said_to_fall(self):
        """The work comes in whole units, eight alike in a row and some much
        larger than others: a Raspberry Pi 3 finishes some 40 in ten seconds
        with one thread, and four times that with all of them. With too few to
        tell, nothing is said."""
        import random

        sizes = [1e6, 1.5e6, 2e6, 2e6, 2.5e6, 3e6, 4e6, 6e6, 9e6, 22e6]
        for threads in (1, 4):
            for seed in range(8):
                rng, done = random.Random(seed), []
                for _thread in range(threads):
                    at = 0.0
                    while at < 310:
                        size = rng.choice(sizes)
                        for _same in range(8):
                            at += size / 14e6
                            done.append((at, size))
                curve = [sum(size for at, size in done if start <= at < start + 10) / 10
                         for start in range(0, 300, 10)]
                units = sum(at < 300 for at, _size in done) / 300
                did = cputest_screen.held(cputest_screen.evened(curve, units))
                with self.subTest(threads=threads, seed=seed):
                    if threads > 1 or did is not None:
                        self.assertEqual(did.how, "steady")
                    # What it was said to do.
                    if threads == 1:
                        self.assertNotEqual(cputest_screen.held(curve).how, "steady")

    def test_stretches_long_enough(self):
        curve = tuple(map(float, range(1, 8)))
        for units_per_s, evened in ((0, curve), (900, curve), (40, curve), (20, (1.5, 3.5, 6.0)),
                                    (13.4, (2.0, 5.5)), (4, (4.0,)), (0.1, (4.0,))):
            with self.subTest(units_per_s):
                self.assertEqual(cputest_screen.evened(curve, units_per_s), evened)
        self.assertEqual(cputest_screen.evened((), 5), ())

    def test_nothing_done_yet_is_drawn(self):
        for line in (cputest_screen.fine_line, cputest_screen.plain_line):
            self.assertEqual(len(line([0.0, 0.0], 0.0, 4, 3)), 3)

    def test_the_bar_goes_by_halves(self):
        look = cputest_screen.Look(90, 30, cli.Style(False))
        self.assertEqual([cputest_screen._bar(look, share, 4) for share in (0, .13, .25, .99, 1)],
                         ["────", "╾───", "━───", "━━━╾", "━━━━"])
        plain = dataclasses.replace(look, fine=False)
        self.assertEqual(cputest_screen._bar(plain, .99, 4), "###-")

    def test_every_digit_is_as_large(self):
        self.assertEqual(sorted(cputest_screen.DIGITS), list("0123456789"))
        for digit, rows in cputest_screen.DIGITS.items():
            with self.subTest(digit):
                self.assertEqual([len(row) for row in rows], [3, 3, 3])


class TestTheRateUnderWay(unittest.TestCase):

    def state(self, seconds: float, share=lambda _t: 1.0, warmup: float = 3.0) -> cputest_screen.State:
        """A made-up test, fifteen messages a second as the real one's."""
        state = cputest_screen.State()
        state.see(shared_snapshot(EQUIPOS / "5800x3d"))
        state.start(dataclasses.replace(cputest.make_plan(range(16), "all", 300.0), warmup=warmup))
        work = 0
        for n in range(1, round(seconds * 15) + 1):
            work += round(2.0e9 / 15 * share(n / 15))
            # The rays say something else: each tile has its own.
            state.hear({"ns": round(n / 15 * 1e9), "work": work, "rays": n * n, "done": [[0, 0, 0]] * 60})
        return state

    def shown(self, state, columns: int = 90, lines: int = 30) -> str:
        look = cputest_screen.Look(columns, lines, cli.Style(False))
        return "\n".join(cputest_screen.running(state, look))

    def test_a_steady_one(self):
        shown = self.shown(self.state(33))
        for said in ("⠉" * 19, "estable", "varía un 1 %", "últimos 30 s"):
            self.assertIn(said, shown)

    def test_the_time_it_says_is_the_one_it_shows(self):
        for counted, said in ((6, 6), (24, 24), (57, 57), (60, 60), (200, 60)):
            with self.subTest(counted):
                self.assertIn(f"últimos {said} s", self.shown(self.state(3 + counted)))
        # With fewer columns, less of it.
        self.assertRegex(self.shown(self.state(203), columns=62), r"últimos [34]\d s")

    def test_a_fall_is_seen_at_once_and_then_said(self):
        def share(t):
            return 0.3 if 40 <= t < 60 else 1.0
        # Its line is well down two seconds later, and there in four; the
        # figure waits for its ten.
        for at, most in ((42, 0.6), (44, 0.31)):
            state = self.state(at, share)
            self.assertLess(state.paces[-1] / state.best_pace, most)
        self.assertIn("bajó al 30 %", self.shown(self.state(64, share)))
        # Up again, and past the minute shown, it still fell.
        late = self.shown(self.state(150, share))
        self.assertIn("bajó al 30 %", late)
        self.assertIn("⠉" * 40, late)

    def test_one_that_never_comes_back_isnt_drawn_as_its_best(self):
        shown = self.shown(self.state(200, lambda t: 0.3 if t >= 40 else 1.0))
        self.assertNotIn("⠉" * 40, shown.split("Ritmo")[1].splitlines()[0])
        self.assertIn("⠉" * 40, shown.split("Ritmo")[1].splitlines()[2])

    def test_one_that_rose_isnt_said_to_be_steady(self):
        shown = self.shown(self.state(90, lambda t: 0.25 if t < 40 else 1.0))
        self.assertIn("subió del 25 %", shown)
        self.assertNotIn("estable", shown)

    def test_one_that_does_nothing_at_first(self):
        """It divided by its best, nothing yet, and the screen died."""
        for seconds in (4, 8, 30):
            self.assertIn("Midiendo", self.shown(self.state(seconds, lambda t: 0.0 if t < 7 else 1.0)))

    def test_the_warm_up_is_apart(self):
        """What a turbo loses while warming up isn't what the test lost."""
        def share(t):
            return 1.0 if t < 30 else 0.5
        self.assertIn("últimos", self.shown(self.state(50, share, warmup=60.0)))
        shown = self.shown(self.state(90, share, warmup=60.0))
        self.assertIn("estable", shown)
        self.assertIn("últimos 30 s", shown)

    def test_as_tall_as_the_terminal_lets_it(self):
        state = self.state(200)
        for lines, tall in ((30, 3), (17, 3), (16, 2), (15, 0), (14, 0)):
            with self.subTest(lines):
                shown = self.shown(state, lines=lines)
                self.assertLessEqual(len(shown.splitlines()), lines)
                self.assertEqual(sum(cell in shown for cell in ("⠉", "⣀", "últimos")), 3 if tall else 0)
                self.assertIn("estable", shown)
                self.assertIn("Ctrl+C", shown)
        self.assertIn("Ritmo         estable, varía un 1 %\n", self.shown(state, lines=15))
        self.assertNotIn("Ritmo", self.shown(state, columns=59))

    def test_nothing_is_cut_halfway(self):
        self.assertIn("\n  Equipo        AMD Ryzen 7 5800X3D\n  Prueba        Estándar (5 min)\n",
                      self.shown(self.state(20), columns=48))


if __name__ == "__main__":
    unittest.main()
