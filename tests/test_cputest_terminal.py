"""`--cpu-test`: its result, with its score and whether the comparison takes
it, on the standard output; how it goes, on the standard error, and never a
word of it in the JSON. It was six minutes without saying anything."""

import contextlib
import dataclasses
import fcntl
import io
import json
import os
import pathlib
import pty
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest
from unittest import mock

from silux import cli, cputest, render
from silux.i18n import _
from tests.test_cputest_tab import standard
from tests.test_equipos import EQUIPOS, shared_snapshot

ROOT = pathlib.Path(__file__).resolve().parent.parent
NATIVE = cputest.native_module()
SECOND = 1_000_000_000


def report(second: float, units: int = 1, rays: float = 1.3e6) -> dict:
    """What the child says at `second`, as the native module writes it."""
    return {"done": [[0, unit, 0] for unit in range(units)], "active": [[0, 1]],
            "ns": round(second * SECOND), "rays": round(second * rays), "work": 9}


class Terminal(io.StringIO):
    def isatty(self):
        return True


class CpuTest(unittest.TestCase):

    def setUp(self):
        cputest.clear_history()
        self.addCleanup(cputest.clear_history)
        fast = mock.patch.object(cli.CpuTestProgress, "EVERY_S", 0.01)
        fast.start()
        self.addCleanup(fast.stop)

    def main(self, err, test=None, *arguments, result=None, **environment):
        """`test(hears)` is the child: what it says as it goes."""
        def run(plan, hears=None):
            if test is not None:
                test(hears)
            return result or standard()

        out = io.StringIO()
        module = mock.Mock(allowed_cpus=lambda: [0, 1])
        # What it ran in is the test's own, and not whoever runs the suite's.
        collector = mock.Mock(snapshot=lambda: shared_snapshot(EQUIPOS / "5800x3d"))
        with mock.patch.object(cputest, "native_module", return_value=module), \
                mock.patch.object(cputest, "run", side_effect=run), \
                mock.patch("silux.cli.Collector", return_value=collector), \
                mock.patch.object(cputest.Watch, "apply", lambda self, measured: measured), \
                mock.patch.dict(os.environ, environment), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["--cpu-test", *(arguments or ("--duration", "300"))])
        return code, json.loads(out.getvalue() or "null")

    def until(self, condition):
        limit = time.monotonic() + 10
        while not condition():
            self.assertLess(time.monotonic(), limit, "it was never said")
            time.sleep(0.005)


class TestTheResult(CpuTest):

    def printed(self, result):
        return self.main(io.StringIO(), result=result)[1]

    def test_its_score_and_that_the_comparison_takes_it(self):
        said = self.printed(standard(26.04))
        self.assertEqual((said["score"], said["comparable"], said["not_comparable_why"]),
                         (26.0, True, []))
        # What it says is what the window does with it.
        self.assertEqual(render.cpu_test_figure(cputest.load_history()[0]),
                         render.cpu_test_points(26))

    def test_why_the_comparison_leaves_it_out(self):
        for why, result in (
                (["length"], standard(seconds_asked=60.0)),
                (["busy"], standard(background_pct=5.0)),
                (["length", "busy"], standard(seconds_asked=60.0, background_pct=5.0)),
                (["undervoltage"], standard(firmware_brakes=("undervoltage",))),
                (["no_score"], standard(table="0ld"))):
            with self.subTest(why=why):
                said = self.printed(result)
                self.assertEqual((said["comparable"], said["not_comparable_why"]), (False, why))
                self.assertIs(said["score"] is None, "no_score" in why)

    def test_the_heat_doesnt_leave_it_out(self):
        for brakes in ({"throttled": True}, {"firmware_brakes": ("capped", "hot")}):
            with self.subTest(brakes):
                self.assertTrue(self.printed(standard(**brakes))["comparable"])

    def test_one_that_didnt_measure_has_no_score_and_one_reason(self):
        for why, changes in ((["unmeasured"], {"reason": "cancelled", "background_pct": 0.5}),
                             (["unmeasured"], {"reason": "no_memory", "seconds_asked": 60.0}),
                             (["unmeasured", "wrong"], {"reason": "wrong_units", "wrong": 2})):
            with self.subTest(changes):
                code, said = self.main(io.StringIO(), result=cputest.Result(
                    **{"timestamp": 300.0, "seconds_asked": 300.0, **changes}))
                self.assertEqual((code, said["score"], said["comparable"]), (1, None, False))
                self.assertEqual(said["not_comparable_why"], why)

    def test_what_it_had_is_as_it_was_and_what_is_saved_too(self):
        said = self.printed(standard())
        saved = json.loads(json.dumps(dataclasses.asdict(cputest.load_history()[0])))
        self.assertEqual(saved, {key: value for key, value in said.items()
                                 if key not in ("score", "comparable", "not_comparable_why")})


class TestHowItGoes(CpuTest):

    def test_in_a_file_a_line_now_and_then(self):
        err = io.StringIO()

        def test(hears):
            hears(report(2, units=3))
            self.until(lambda: err.getvalue())
            # Said already, and less than half a minute goes by: nothing.
            hears(report(20))
            time.sleep(0.1)
            self.assertEqual(err.getvalue().count("\n"), 1, err.getvalue())
            hears(report(187))
            self.until(lambda: err.getvalue().count("\n") == 2)

        code, _said = self.main(err, test)
        self.assertEqual(code, 0)
        plan = cputest.make_plan([0, 1], seconds=300.0)
        live = cputest.Live(plan.cpus, 0)
        live.take(report(2, units=3))
        first, second = err.getvalue().splitlines()
        self.assertEqual(first, render.cpu_test_progress(live, plan))
        # Past the minute it warms up, the time that counts, and its rate.
        self.assertIn("2:07", second)
        self.assertIn(render.rays_per_second(1.3e6), second)
        self.assertNotIn("\033", err.getvalue())

    def test_on_a_terminal_one_line_over_itself_and_no_wider(self):
        err = Terminal()

        def test(hears):
            for second in (2, 3, 4):
                hears(report(second))
                self.until(lambda: f"0:0{second}" in err.getvalue())

        with mock.patch.object(cli, "_terminal_size", return_value=os.terminal_size((24, 20))):
            self.main(err, test, TERM="xterm")
        said = err.getvalue()
        self.assertEqual((said.count("\n"), said[-1]), (1, "\n"))
        lines = said.rstrip("\n").split("\r")[1:]
        self.assertGreaterEqual(len(lines), 3)
        for line in lines:
            self.assertTrue(line.endswith("\033[K"), repr(line))
            self.assertLess(len(line.removesuffix("\033[K")), 24)

    def test_a_terminal_that_cant_move_back_gets_lines(self):
        err = Terminal()

        def test(hears):
            hears(report(2))
            self.until(lambda: err.getvalue())

        self.main(err, test, TERM="dumb")
        self.assertNotIn("\r", err.getvalue())
        self.assertEqual(err.getvalue().count("\n"), 1)

    def test_one_that_starts_nothing_says_nothing(self):
        err = io.StringIO()
        self.main(err)
        self.assertEqual(err.getvalue(), "")

    def test_ctrl_c_says_so_and_gives_no_figure(self):
        """It left Python's traceback on the terminal."""
        def test(hears):
            raise KeyboardInterrupt

        err = Terminal()
        code, said = self.main(err, test)
        self.assertEqual((code, said), (130, None))
        self.assertEqual(err.getvalue(), _("cputest.reason.cancelled") + "\n")
        self.assertEqual(cputest.load_history(), [])
        # With no standard error, not among the result either.
        self.assertEqual(self.main(None, test), (130, None))


# `--cpu-test` in a process of its own, to its very end, with a child that
# says something every tenth of a second for one and gives a figure.
PROCESS = """
import json, sys, time
from unittest import mock
from silux import cli, cputest

def run_watched(collector, allowed, threads, seconds, follow):
    hears = follow(cputest.make_plan(allowed, threads, seconds))
    for tenth in range(1, 11):
        if hears is not None:
            hears({"done": [[0, 1, 0]], "active": [], "ns": tenth * 3_000_000_000,
                   "rays": tenth * 3_900_000, "work": 9})
        time.sleep(0.1)
    return cputest.Result(timestamp=300.0, rate=1.5e9)

with mock.patch.object(cputest, "native_module", return_value=mock.Mock(allowed_cpus=lambda: [0])), \\
        mock.patch.object(cputest, "run_watched", run_watched), \\
        mock.patch.object(cputest, "append_history"), \\
        mock.patch.object(cli.CpuTestProgress, "EVERY_S", 0.1):
    code = cli.cpu_test(None, "all", 300.0)
sys.exit(code)
"""


class TestWhereverItIsWritten(unittest.TestCase):
    """That how it goes never gets in the way of the result, nor of how the
    process ends: by the very descriptors, as a shell gives them."""

    def ends(self, err, *before: str) -> tuple[int, str]:
        """How it ends with that standard error, and what the file its result
        goes to has. `err` gets that file, and gives the descriptor; `before`
        is what starts the process, if it isn't started as it is."""
        with tempfile.TemporaryFile() as out:
            done = subprocess.run([*before, sys.executable, "-c", PROCESS], stdout=out,
                                  stderr=err(out), timeout=30,
                                  env={**os.environ, "PYTHONPATH": str(ROOT),
                                       "LANGUAGE": "es", "TERM": "xterm"})
            out.seek(0)
            return done.returncode, out.read().decode()

    def terminal(self, rows: int = 24, columns: int = 80) -> tuple[int, int]:
        ours, its = pty.openpty()
        for descriptor in (ours, its):
            self.addCleanup(os.close, descriptor)
        fcntl.ioctl(its, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
        return ours, its

    def assert_the_result(self, ended: tuple[int, str]) -> None:
        code, said = ended
        self.assertEqual((code, json.loads(said)["rate"]), (0, 1.5e9))

    def test_in_the_same_file_as_the_result_nothing_is_said(self):
        """`nohup` sends the standard error there by itself, and it is how a
        test is left running on a board: the JSON began with «Calentando»."""
        self.assert_the_result(self.ends(lambda out: out))

    def test_with_nobody_reading_it(self):
        """What couldn't be written was tried again as Python ended, and a
        good test ended in an error."""
        reads, writes = os.pipe()
        os.close(reads)
        self.addCleanup(os.close, writes)
        self.assert_the_result(self.ends(lambda out: writes))
        with open("/dev/full", "w") as full:
            self.assert_the_result(self.ends(lambda out: full))

    def test_closed(self):
        # Python has no standard error then.
        self.assert_the_result(self.ends(lambda out: None, "sh", "-c", 'exec "$@" 2>&-', "sh"))

    def test_on_a_terminal_somebody_paused(self):
        """Ctrl+S: whoever writes waits. The test doesn't, and neither does
        its end: it aborted there, waiting for who was writing."""
        _ours, its = self.terminal()
        termios.tcflow(its, termios.TCOOFF)
        began = time.monotonic()
        self.assert_the_result(self.ends(lambda out: its))
        self.assertLess(time.monotonic() - began, 15)

    def test_on_a_terminal_that_doesnt_know_its_size(self):
        """A serial console, as a board's: 0 by 0, and every line was empty."""
        ours, its = self.terminal(0, 0)
        self.assert_the_result(self.ends(lambda out: its))
        self.assertIn("Calentando", os.read(ours, 65536).decode())


@unittest.skipUnless(NATIVE is not None, "this branch's silux_bench isn't installed")
class TestForReal(unittest.TestCase):

    def test_the_two_outputs_apart(self):
        cputest.clear_history()
        self.addCleanup(cputest.clear_history)
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(cputest, "WARMUP_S", 0.2), \
                mock.patch.object(cli.CpuTestProgress, "EVERY_S", 0.2), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["--cpu-test", "--threads", "one", "--duration", "1"])
        said = json.loads(out.getvalue())
        self.assertEqual((code, said["reason"], said["wrong"]), (0, None, 0))
        self.assertIn("length", said["not_comparable_why"])
        self.assertTrue(err.getvalue().strip(), "six minutes would go by without a word")


if __name__ == "__main__":
    unittest.main()
