"""`--cpu-test`: its result, with its score and whether the comparison takes
it, on the standard output; how it goes, on the standard error, and never a
word of it in the JSON. It was six minutes without saying anything."""

import contextlib
import dataclasses
import io
import json
import os
import time
import unittest
from unittest import mock

from silux import cli, cputest, render
from tests.test_cputest_tab import standard
from tests.test_equipos import EQUIPOS, shared_snapshot

NATIVE = cputest.native_module()
SECOND = 1_000_000_000


def report(second: float, units: int = 1, rays: float = 1.3e6) -> dict:
    """What the child says at `second`, as the native module writes it."""
    return {"done": [[0, unit, 0] for unit in range(units)], "active": [[0, 1]],
            "ns": round(second * SECOND), "rays": round(second * rays), "work": 9}


class Terminal(io.StringIO):
    def isatty(self):
        return True


class Broken(io.StringIO):
    """A standard error whose reader is gone."""

    def write(self, text):
        raise BrokenPipeError(32, "Broken pipe")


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
        return code, json.loads(out.getvalue())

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
        code, said = self.main(io.StringIO(), result=cputest.Result(
            timestamp=300.0, seconds_asked=300.0, reason="cancelled", background_pct=0.5))
        self.assertEqual((code, said["score"], said["comparable"], said["not_comparable_why"]),
                         (1, None, False, ["unmeasured"]))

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

    def test_nobody_reading_it_costs_no_test(self):
        def test(hears):
            hears(report(2))
            time.sleep(0.1)

        self.assertEqual(self.main(Broken(), test)[1]["score"], 987.0)
        # Closed from the start (`2>&-`): Python has none.
        heard = []
        self.assertEqual(self.main(None, heard.append)[1]["score"], 987.0)
        self.assertEqual(heard, [None])

    def test_a_terminal_somebody_paused_doesnt_hold_the_test(self):
        """Ctrl+S: whoever writes waits. The child is heard all the same, or
        it would wait too, and the test with it."""
        class Paused(Terminal):
            def write(self, text):
                time.sleep(3)

        def test(hears):
            hears(report(2))
            time.sleep(0.1)
            for second in range(3, 60):
                hears(report(second))

        began = time.monotonic()
        self.assertEqual(self.main(Paused(), test, TERM="xterm")[1]["score"], 987.0)
        self.assertLess(time.monotonic() - began, 2.5)

    def test_one_that_starts_nothing_says_nothing(self):
        err = io.StringIO()
        self.main(err)
        self.assertEqual(err.getvalue(), "")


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
