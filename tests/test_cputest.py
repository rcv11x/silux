"""The processor test, from Python: its plan, its child, stopping it, its
result and the tests it saves. What needs the native module is skipped where
this branch's isn't installed."""

import dataclasses
import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from silux import cputest, render
from silux.i18n import _

ROOT = pathlib.Path(__file__).resolve().parent.parent
NATIVE = cputest.native_module()


def _allowed() -> list[int]:
    return list(NATIVE.allowed_cpus())


class TestThePlan(unittest.TestCase):

    def test_all_is_every_cpu_it_may_use(self):
        plan = cputest.make_plan([0, 1, 2, 3], cputest.ALL, 30)
        self.assertEqual((plan.cpus, plan.threads, plan.seconds), ((0, 1, 2, 3), "all", 30.0))

    def test_one_is_a_cpu_of_the_fast_type_and_not_the_first(self):
        core = lambda cpus: mock.Mock(cpus=cpus, caches=())  # noqa: E731
        plan = cputest.make_plan(range(8), cputest.ONE, types=[core((0, 1, 2, 3)), core((4, 5, 6, 7))])
        self.assertEqual(plan.cpus, (1,))
        # Only what it may run on counts.
        plan = cputest.make_plan([4, 5], cputest.ONE, types=[core((0, 1)), core((4, 5))])
        self.assertEqual(plan.cpus, (5,))

    def test_all_and_one_is_the_two_one_after_the_other(self):
        core = lambda cpus: mock.Mock(cpus=cpus, caches=())  # noqa: E731
        plans = cputest.make_plans(range(8), cputest.BOTH, 300.0,
                                   types=[core((0, 1, 2, 3)), core((4, 5, 6, 7))])
        self.assertEqual([(plan.threads, plan.cpus, plan.seconds) for plan in plans],
                         [("all", tuple(range(8)), 300.0), ("one", (1,), 300.0)])
        self.assertEqual([plan.threads for plan in cputest.make_plans(range(8), cputest.ONE)],
                         ["one"])

    def test_the_standard_and_longer_warm_up_a_minute_and_the_quick_three_seconds(self):
        # Past the window of a higher power limit, as long as Intel's 28 s
        # at most: what is counted is what the machine holds. The quick one
        # keeps a laptop's turbo.
        self.assertEqual([cputest.make_plan([0, 1], seconds=seconds).warmup
                          for seconds in cputest.DURATIONS], [3.0, 60.0, 60.0, 60.0, 60.0])
        self.assertEqual([plan.warmup for plan in cputest.make_plans(range(4), cputest.BOTH)],
                         [60.0, 60.0])

    def test_each_thread_takes_eight_passes_of_a_tile(self):
        self.assertEqual(cputest.make_plan([0, 1]).depth, 8)
        self.assertEqual([plan.depth for plan in cputest.make_plans(range(4), cputest.BOTH)],
                         [8, 8])
        # A plan made by hand too, as the tools that measure the test make
        # theirs: with 1 they measured another test.
        self.assertEqual(cputest.Plan(seconds=60.0, cpus=(0,)).depth, 8)
        # And the result says which it was.
        plan = cputest.make_plan([0])
        with mock.patch.object(cputest, "native_module", return_value=None):
            self.assertEqual(cputest.run(plan).depth, plan.depth)

    def test_the_lengths_are_the_quick_the_standard_and_three_of_stability(self):
        self.assertEqual(cputest.DURATIONS, (60.0, 300.0, 600.0, 1200.0, 1800.0))
        self.assertEqual(cputest.STANDARD_S, 300.0)

    def test_with_no_cpu_there_is_nothing_to_run(self):
        plan = cputest.make_plan([], cputest.ONE)
        self.assertEqual(plan.cpus, ())
        with mock.patch.object(cputest, "native_module", return_value=object()):
            result = cputest.run(plan)
        self.assertEqual((result.reason, result.measured), ("failed", False))


class TestWithoutTheModule(unittest.TestCase):

    def test_it_says_the_module_is_missing_and_starts_nothing(self):
        with mock.patch.object(cputest, "native_module", return_value=None), \
                mock.patch.object(cputest.childrun, "run") as child:
            result = cputest.run(cputest.make_plan([0, 1], seconds=5))
        child.assert_not_called()
        self.assertEqual((result.reason, result.rate, result.seconds_asked), ("no_module", None, 5.0))
        self.assertFalse(result.measured)


class TestWithoutRoom(unittest.TestCase):
    """A board with 1 GB may not have what a test takes."""

    def test_it_says_so_and_starts_nothing(self):
        plan = cputest.make_plan([0, 1], seconds=5)
        with mock.patch.object(cputest, "native_module", return_value=object()), \
                mock.patch.object(cputest, "fits", return_value=False), \
                mock.patch.object(cputest.childrun, "run") as child:
            result = cputest.run(plan)
        child.assert_not_called()
        self.assertEqual((result.reason, result.measured), ("no_memory", False))
        self.assertEqual(render.cpu_test_outcome(result),
                         _("cputest.reason.no_memory").format(need="176 MiB"))

    def test_where_it_is_asked(self):
        # What a Raspberry Pi 3 B+ had free, in its report, is enough.
        for machine, free_mib, fits in (("aarch64", 296, True), ("aarch64", 150, False),
                                        ("aarch64", None, True), ("x86_64", 150, True)):
            free = None if free_mib is None else free_mib << 20
            with self.subTest(machine=machine, free=free_mib), \
                    mock.patch("silux.membench._available_memory", return_value=free):
                self.assertEqual(cputest.fits(machine), fits)

    @unittest.skipUnless(NATIVE is not None, "this branch's silux_bench isn't installed")
    def test_a_test_takes_no_more_than_it_says(self):
        """In a process of its own, whose only child is the test's."""
        code = ("import resource; from silux import cputest as c; i = c.native_module().cpu_info();"
                "p = c.Picture(i['width'], i['height']);"
                "r = c.run(c.make_plan(c.native_module().allowed_cpus()[:2], seconds=0.5), picture=p);"
                "print(r.reason, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)")
        said = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                              timeout=60, cwd=pathlib.Path(__file__).parent.parent)
        reason, peak_kib = said.stdout.split()
        self.assertEqual(reason, "None", said.stderr)
        self.assertLessEqual(int(peak_kib) << 10, cputest.RUN_BYTES)


class TestTheResult(unittest.TestCase):

    ANSWER = {"isa": "avx2", "rate": 1.5e9, "rays_per_s": 6.0e7, "units": 900,
              "measured_seconds": 10.02, "table": "5f0c21ab", "strays": 0,
              "threads": [{"cpu": 2, "units": 450, "rate": 7.4e8, "mhz": 4301.5, "later": 1},
                          {"cpu": 3, "units": 450, "rate": 7.6e8, "mhz": None}]}

    def _run(self, outcome) -> cputest.Result:
        with mock.patch.object(cputest, "native_module", return_value=object()), \
                mock.patch.object(cputest.childrun, "run", return_value=outcome):
            return cputest.run(cputest.make_plan([2, 3], seconds=10))

    def test_what_the_child_answers_is_the_result(self):
        result = self._run(cputest.childrun.Outcome(answer=self.ANSWER))
        self.assertTrue(result.measured)
        self.assertEqual((result.rate, result.isa, result.units), (1.5e9, "avx2", 900))
        # A field of a thread this version has no name for is left out.
        self.assertEqual(result.threads, (cputest.Thread(2, 450, 7.4e8, 4301.5),
                                          cputest.Thread(3, 450, 7.6e8, None)))

    def test_figures_of_two_tables_arent_to_be_compared(self):
        result = self._run(cputest.childrun.Outcome(answer=self.ANSWER))
        again = self._run(cputest.childrun.Outcome(answer=dict(self.ANSWER, rate=1.6e9)))
        self.assertTrue(result.comparable_with(again))
        other = self._run(cputest.childrun.Outcome(answer=dict(self.ANSWER, table="0d9e77c3")))
        self.assertFalse(result.comparable_with(other))
        self.assertFalse(other.comparable_with(result))
        # Nor one that has no figure, or that doesn't say its table.
        stopped = self._run(cputest.childrun.Outcome(answer=self.ANSWER, cancelled=True))
        self.assertFalse(result.comparable_with(stopped))
        unnamed = {key: value for key, value in self.ANSWER.items() if key != "table"}
        unnamed = self._run(cputest.childrun.Outcome(answer=unnamed))
        self.assertFalse(unnamed.comparable_with(unnamed))

    def test_figures_of_two_engines_arent_to_be_compared(self):
        """A change in native/ moved the figure by 0.69 % on a 5800X3D and by
        -0.41 % on an i5-10400 with the picture the same bit for bit: the
        table's key doesn't tell them apart (December 2026)."""
        def by(engine) -> cputest.Result:
            answer = dict(self.ANSWER, table="efdf8818")
            if engine is not None:
                answer["engine_version"] = engine
            return self._run(cputest.childrun.Outcome(answer=answer))

        # An engine no reference will be measured with.
        first, second = by(1), by(999)
        self.assertEqual(second.engine_version, 999)
        self.assertTrue(second.comparable_with(by(999)))
        self.assertFalse(first.comparable_with(second))
        self.assertFalse(second.comparable_with(first))
        # One saved before there were versions is the first engine's.
        self.assertTrue(by(None).comparable_with(first))
        self.assertFalse(by(None).comparable_with(second))
        # And the reference of one engine doesn't score another's.
        self.assertIsNotNone(cputest.score(first))
        self.assertEqual(cputest.score(by(None)), cputest.score(first))
        self.assertIsNone(cputest.score(second))

    def test_a_unit_that_came_out_wrong_leaves_no_figure_and_says_where(self):
        wrong = [{"cpu": 3, "pass": 7, "tile": 12}, {"cpu": 3, "pass": 9, "tile": 400}]
        answer = dict(self.ANSWER, checked=900, wrong=wrong)
        result = self._run(cputest.childrun.Outcome(answer=answer))
        self.assertEqual((result.reason, result.measured, result.wrong, result.checked),
                         ("wrong_units", False, 2, 900))
        self.assertEqual(json.loads(result.detail), wrong)
        clean = self._run(cputest.childrun.Outcome(answer=dict(self.ANSWER, checked=900, wrong=[])))
        self.assertEqual((clean.reason, clean.measured, clean.wrong), (None, True, 0))

    def test_a_stopped_test_has_no_figure_even_if_the_child_answered(self):
        result = self._run(cputest.childrun.Outcome(answer=self.ANSWER, cancelled=True))
        self.assertEqual((result.reason, result.rate, result.measured), ("cancelled", None, False))

    def test_a_stopped_test_keeps_what_it_did_until_then(self):
        answer = dict(self.ANSWER, interrupted=True, checked=930, wrong=[], measured_seconds=6.5)
        result = self._run(cputest.childrun.Outcome(answer=answer, cancelled=True))
        self.assertEqual((result.reason, result.interrupted, result.rate, result.rays_per_s),
                         ("cancelled", True, None, None))
        self.assertEqual((result.units, result.checked, result.wrong, result.measured_seconds),
                         (900, 930, 0, 6.5))
        self.assertEqual(tuple(thread.cpu for thread in result.threads), (2, 3))
        # One that ran to its end wasn't interrupted.
        whole = self._run(cputest.childrun.Outcome(answer=dict(self.ANSWER, interrupted=False)))
        self.assertEqual((whole.reason, whole.interrupted), (None, False))

    def test_a_wrong_unit_counts_more_than_the_stop(self):
        wrong = [{"cpu": 2, "pass": 1, "tile": 30}]
        answer = dict(self.ANSWER, interrupted=True, checked=930, wrong=wrong)
        result = self._run(cputest.childrun.Outcome(answer=answer, cancelled=True))
        self.assertEqual((result.reason, result.interrupted, result.wrong), ("wrong_units", True, 1))
        self.assertEqual(json.loads(result.detail), wrong)

    def test_a_child_that_fails_or_doesnt_start_says_why(self):
        failed = self._run(cputest.childrun.Outcome(detail="Traceback…"))
        self.assertEqual((failed.reason, failed.detail), ("failed", "Traceback…"))
        missing = self._run(cputest.childrun.Outcome(not_started="no python"))
        self.assertEqual((missing.reason, missing.detail), ("not_started", "no python"))
        refused = self._run(cputest.childrun.Outcome(answer={"reason": "bad_setting", "detail": "isa"}))
        self.assertEqual((refused.reason, refused.measured), ("bad_setting", False))


class TestTheHistory(unittest.TestCase):

    def setUp(self):
        cputest.clear_history()
        self.addCleanup(cputest.clear_history)

    def test_saved_tests_come_back_as_they_were_newest_first(self):
        first = cputest.Result(timestamp=100.0, threads_asked="one", seconds_asked=60.0,
                               isa="sse2", rate=2.0e8, rays_per_s=5.0e6, units=3400,
                               measured_seconds=60.01, table="5f0c21ab",
                               threads=(cputest.Thread(1, 3400, 2.0e8, 4512.0),))
        second = dataclasses.replace(first, timestamp=200.0, reason="cancelled", rate=None,
                                     threads=())
        cputest.append_history(first)
        self.assertEqual(cputest.append_history(second), [second, first])
        self.assertEqual(cputest.load_history(), [second, first])

    def test_its_curve_is_saved_with_it(self):
        result = cputest.Result(timestamp=100.0, rate=1.0, curve=(1000.5, 990.0, 985.25))
        cputest.append_history(result)
        self.assertEqual(cputest.load_history(), [result])

    def test_the_conditions_are_saved_with_the_test(self):
        result = cputest.Result(timestamp=100.0, rate=1.0, governor="powersave",
                                energy_preference="balance_performance", turbo=True,
                                on_battery=False, temperature_start_c=41.0,
                                temperature_peak_c=88.5, temperature_end_c=86.0,
                                throttled=True, throttled_ms=1250,
                                background_pct=0.4, background_peak_pct=3.1)
        cputest.append_history(result)
        self.assertEqual(cputest.load_history(), [result])

    def test_a_field_from_a_newer_version_is_kept_when_saving_again(self):
        cputest.append_history(cputest.Result(timestamp=100.0, rate=1.0))
        path = cputest.history_path()
        data = json.loads(path.read_text(encoding="utf-8"))
        data["tests"][0]["score"] = 1234
        path.write_text(json.dumps(data), encoding="utf-8")
        cputest.append_history(cputest.Result(timestamp=200.0, rate=2.0))
        kept = json.loads(path.read_text(encoding="utf-8"))["tests"]
        self.assertEqual([row.get("score") for row in kept], [None, 1234])


class TestTheLoadOfOthers(unittest.TestCase):
    """What other programs take while the test runs: the machine's busy
    jiffies less the test's own and those of the Silux that started it.
    Readings are (seconds, total, idle, own, Silux's)."""

    def _load(self, *readings):
        feed = iter(reading and cputest.Reading(*reading) for reading in readings)
        return cputest.Load(read=lambda: next(feed))

    def test_the_window_that_watches_isnt_another_program(self):
        """On a machine with two threads, at 200 jiffies a second, a window
        that takes 9 a second is 4.5 % of it: as «other programs» it alone is
        over the 3 % a test is let in the comparison with."""
        readings = [(0.0, 0, 0, 0, 500), (1.0, 200, 0, 190, 509), (2.0, 400, 0, 380, 518)]
        load = self._load(*readings, readings[-1], readings[-1])
        load.take()
        load.take()
        self.assertEqual((load.peak, load.whole(), load.silux()), (0.5, 0.5, 4.5))
        # And what neither of them took is still someone else's.
        load = self._load((0.0, 0, 0, 0, 500), (1.0, 200, 0, 150, 510), (1.0, 200, 0, 150, 510))
        self.assertEqual((load.whole(), load.silux()), (20.0, 5.0))

    def test_where_silux_s_time_cant_be_read_it_isnt_made_up(self):
        for before, after in ((None, 510), (500, None), (None, None), (510, 500)):
            with self.subTest(before=before, after=after):
                readings = ((0.0, 0, 0, 0, before), (1.0, 200, 0, 190, after))
                load = self._load(*readings, readings[-1])
                self.assertEqual((load.whole(), load.silux()), (5.0, None))

    def test_silux_is_the_process_that_started_the_test(self):
        """A process's every thread, whatever its name has in it."""
        code = ("import ctypes, sys\n"
                "ctypes.CDLL(None).prctl(15, b') R 1 (', 0, 0, 0)\n"
                "n = sum(i * i for i in range(6_000_000))\n"
                "print('ready', flush=True)\nsys.stdin.read()\n")
        with subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as other:
            self.assertEqual(other.stdout.readline(), "ready\n")
            self.assertGreater(cputest._jiffies_of(other.pid), 5)
            other.stdin.close()
            other.wait()
        self.assertIsNone(cputest._jiffies_of(other.pid))
        # In a sandbox with its own PIDs and the outside's /proc, the parent's
        # number is someone else's there.
        self.assertIsNotNone(cputest._jiffies_of(os.getpid()))
        with mock.patch.object(cputest.os, "readlink", return_value="1"):
            self.assertIsNone(cputest._jiffies_of(os.getpid()))
        with mock.patch.object(cputest, "_jiffies_of", return_value=1234) as asked:
            cputest.Load()
        asked.assert_called_once_with(os.getppid())

    def test_it_is_what_is_busy_and_isnt_the_test(self):
        # 16 CPUs at 100 jiffies a second: 1 600 a second. The test took
        # 1 500 of the first second and 1 580 of the second.
        load = self._load((0.0, 10_000, 9_000, 0), (1.0, 11_600, 9_000, 1_500),
                          (2.0, 13_200, 9_000, 3_080), (2.0, 13_200, 9_000, 3_080))
        load.take()
        load.take()
        # The most in one second, 100 of 1 600, and over the whole run 120
        # of 3 200.
        self.assertEqual((load.peak, load.whole()), (6.2, 3.8))

    def test_its_own_work_isnt_anyone_elses(self):
        load = self._load((0.0, 0, 0, 0), (1.0, 1_600, 0, 1_600), (1.0, 1_600, 0, 1_600))
        load.take()
        self.assertEqual((load.peak, load.whole()), (0.0, 0.0))
        # Ticks counted a little apart can make it a hair below zero.
        load = self._load((0.0, 0, 0, 0), (1.0, 1_600, 0, 1_603))
        load.take()
        self.assertEqual(load.peak, 0.0)

    def test_a_reading_that_makes_no_window_gives_nothing_and_is_the_new_start(self):
        # Two readings a tenth of a second apart, and then a counter that
        # went backwards.
        load = self._load((0.0, 0, 0, 0), (0.1, 160, 0, 100), (1.1, 1_760, 0, 1_700),
                          (2.1, 1_000, 0, 1_800))
        load.take()
        self.assertIsNone(load.peak)
        load.take()
        self.assertEqual(load.peak, 0.0)
        load.take()
        self.assertEqual(load.peak, 0.0)

    def test_a_program_opened_half_way_is_in_the_whole_and_the_peak(self):
        # 1 600 jiffies a second. Two quiet seconds; then a game takes 640
        # a second, and the test the rest.
        readings = [(0.0, 0, 0, 0), (1.0, 1_600, 0, 1_600), (2.0, 3_200, 0, 3_200),
                    (3.0, 4_800, 0, 4_160), (4.0, 6_400, 0, 5_120)]
        load = self._load(*readings, readings[-1])
        for _second in range(4):
            load.take()
        whole = load.whole()
        self.assertEqual((load.peak, whole), (40.0, 20.0))
        result = cputest.Result(timestamp=1.0, rate=1.0, background_pct=whole,
                                background_peak_pct=load.peak)
        self.assertIn("busy", cputest.warnings_after(result))

    def test_without_proc_stat_there_is_no_load(self):
        load = self._load(None, None, None)
        load.take()
        self.assertEqual((load.peak, load.whole()), (None, None))


def later(snapshot, degrees: float, more: int = 0, ms: int = 0):
    """The same machine a while later, `degrees` warmer, having throttled
    `more` times for `ms` more milliseconds."""
    cpu = snapshot.cpu
    throttle = cpu.thermal_throttle
    if throttle is not None:
        throttle = dataclasses.replace(throttle, package_count=throttle.package_count + more,
                                       package_ms=throttle.package_ms + ms)
    cpu = dataclasses.replace(cpu, package_temp_c=cpu.temperature_c + degrees,
                              thermal_throttle=throttle)
    return dataclasses.replace(snapshot, cpu=cpu)


class TestTheConditions(unittest.TestCase):
    """What a test ran in, from the snapshots taken around it."""

    def test_it_comes_from_the_snapshot_before_and_those_after(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        before = shared_snapshot(EQUIPOS / "i5-10400-turbo")
        clocks = before.cpu.types[0].clocks
        watch = cputest.Watch(before)
        watch.take(later(before, 40.0, more=3, ms=1250))
        watch.take(later(before, 35.0, more=3, ms=1250))
        conditions = watch.conditions()
        self.assertEqual(
            {key: conditions[key] for key in ("governor", "energy_preference", "turbo")},
            {"governor": clocks.governor, "energy_preference": clocks.energy_preference,
             "turbo": clocks.turbo_enabled})
        start = before.cpu.temperature_c
        self.assertEqual((conditions["temperature_start_c"], conditions["temperature_peak_c"],
                          conditions["temperature_end_c"]), (start, start + 40.0, start + 35.0))
        self.assertEqual((conditions["throttled"], conditions["throttled_ms"]), (True, 1250))
        # A desktop has no battery to be on.
        self.assertIsNone(conditions["on_battery"])
        # And the machine, for comparing with others' later.
        self.assertEqual((conditions["brand"], conditions["cores"], conditions["logical"]),
                         (before.cpu.types[0].brand, 6, 12))
        # And the result takes them.
        result = watch.apply(cputest.Result(timestamp=1.0, rate=2.0))
        self.assertEqual((result.governor, result.throttled_ms, result.rate),
                         (clocks.governor, 1250, 2.0))

    def test_an_intel_that_didnt_throttle_says_so_and_an_amd_cant(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        intel = shared_snapshot(EQUIPOS / "i5-10400-turbo")
        watch = cputest.Watch(intel)
        watch.take(later(intel, 10.0))
        self.assertEqual((watch.conditions()["throttled"], watch.conditions()["throttled_ms"]),
                         (False, 0))
        amd = shared_snapshot(EQUIPOS / "5800x3d")
        self.assertIsNone(amd.cpu.thermal_throttle)
        watch = cputest.Watch(amd)
        watch.take(later(amd, 10.0))
        self.assertEqual((watch.conditions()["throttled"], watch.conditions()["throttled_ms"]),
                         (None, None))

    def test_a_laptop_says_whether_it_ran_on_its_battery(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        laptop = shared_snapshot(EQUIPOS / "i5-8350u")
        self.assertTrue(laptop.batteries)
        for status, on_battery in (("bat.status.discharging", True),
                                   ("bat.status.charging", False)):
            batteries = tuple(dataclasses.replace(battery, status=status)
                              for battery in laptop.batteries)
            watch = cputest.Watch(dataclasses.replace(laptop, batteries=batteries))
            self.assertEqual(watch.conditions()["on_battery"], on_battery, status)

    def test_what_a_raspberry_pis_firmware_did_meanwhile(self):
        """MADE UP: a real one's firmware said these with other words, one at
        a time. Kept each once, though they come and go; and said after it."""
        from silux.i18n import _
        from silux.model import PiFirmware
        from tests.test_equipos import EQUIPOS, shared_snapshot

        before = dataclasses.replace(shared_snapshot(EQUIPOS / "5800x3d"),
                                     pi_firmware=PiFirmware(now=()))
        watch = cputest.Watch(before)
        for now in (("hot",), (), ("undervoltage", "hot"), None):
            watch.take(dataclasses.replace(later(before, 1.0), pi_firmware=PiFirmware(now=now)))
        result = watch.apply(cputest.Result(timestamp=1.0, rate=2.0))
        self.assertEqual(result.firmware_brakes, ("hot", "undervoltage"))
        self.assertIn("undervoltage", cputest.warnings_after(result))
        hot = dataclasses.replace(result, firmware_brakes=("throttled", "hot"))
        self.assertIn("firmware", cputest.warnings_after(hot))
        self.assertEqual(render.cpu_test_after("firmware", hot),
                         _("cputest.after.firmware").format(why=render.enumeration(
                             [_("pi.brake.throttled"), _("pi.brake.hot")], "list.and")))
        quiet = cputest.Watch(before)
        quiet.take(later(before, 1.0))
        self.assertEqual(quiet.conditions()["firmware_brakes"], ())

    def test_without_a_snapshot_nothing_is_known(self):
        conditions = cputest.Watch(None).conditions()
        # A curve with no points is an empty one, and so are no warnings.
        self.assertEqual(conditions.pop("clock_curve"), ())
        self.assertEqual(conditions.pop("firmware_brakes"), ())
        self.assertEqual(set(conditions.values()), {None})

    def test_from_the_terminal_the_peak_is_of_the_whole_run(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        before = shared_snapshot(EQUIPOS / "5800x3d")
        start = before.cpu.temperature_c
        # Hottest halfway, cooler again by its end.
        rises = iter([0.0, 20.0, 35.0, 25.0, 15.0])
        taken = threading.Semaphore(0)

        class Collector:
            def snapshot(self):
                taken.release()
                return later(before, next(rises, 10.0))

        def run(plan, _hears):
            for _times in range(5):
                self.assertTrue(taken.acquire(timeout=5))
            return cputest.Result(timestamp=1.0, rate=2.0)

        with mock.patch.object(cputest, "run", side_effect=run), \
                mock.patch.object(cputest, "WATCH_EVERY_S", 0.01):
            result = cputest.run_watched(Collector(), [0, 1], cputest.ALL, 60.0)
        self.assertEqual((result.temperature_start_c, result.temperature_peak_c),
                         (start, start + 35.0))
        self.assertLess(result.temperature_end_c, start + 35.0)


CHILD = """
import ctypes, sys, types
from silux import cputest

def render_run(**asked):
    signal_number = ctypes.c_int()
    ctypes.CDLL(None).prctl(2, ctypes.byref(signal_number), 0, 0, 0)  # PR_GET_PDEATHSIG
    return {"on_parent_death": signal_number.value, "asked": sorted(asked)}

fake = types.SimpleNamespace(render_run=render_run, Control=lambda: types.SimpleNamespace(cancel=lambda: None))
cputest.native_module = lambda: fake
sys.argv = ["child", '{"seconds": 1, "cpus": [0]}']
cputest.main()
"""


def clocked(snapshot, second: float, ghz: float):
    """`snapshot` taken `second` seconds after the test began, every CPU at
    `ghz`."""
    cpu = snapshot.cpu
    logical = tuple(dataclasses.replace(each, freq_hz=round(ghz * 1e9)) for each in cpu.logical)
    return dataclasses.replace(snapshot, cpu=dataclasses.replace(cpu, logical=logical),
                               monotonic_ns=round(second * 1e9))


class TestTheClockThatDrops(unittest.TestCase):
    """«If the clock dropped»: the threads' clock over the counted stretch,
    from the snapshots taken meanwhile, said from the standard test up."""

    def watched(self, name: str, seconds: float, clock_at, after=()):
        """A test of `seconds` on every CPU of dump `name`, watched with a
        snapshot a second, each at `clock_at(counted second)` GHz."""
        from tests.test_equipos import EQUIPOS, shared_snapshot

        before = shared_snapshot(EQUIPOS / name)
        plan = cputest.make_plan([cpu.index for cpu in before.cpu.logical], cputest.ALL,
                                 seconds, types=before.cpu.types)
        with mock.patch.object(cputest.time, "monotonic_ns", return_value=0):
            watch = cputest.Watch(before, plan)
        for second in range(int(plan.warmup + seconds) + 1):
            watch.take(clocked(before, second, clock_at(second - plan.warmup)))
        for second, ghz in after:
            watch.take(clocked(before, second, ghz))
        result = cputest.Result(timestamp=1.0, seconds_asked=seconds, rate=1.0,
                                threads_asked=cputest.ALL)
        return watch.apply(result)

    def test_a_clock_that_falls_says_from_and_to_and_since_when(self):
        # An i5-10400 at its all-core 4.0 GHz, down to 3.85 after two minutes.
        result = self.watched("i5-10400-turbo", cputest.STANDARD_S,
                              lambda s: 4.0 if s < 130 else 3.85)
        self.assertEqual(len(result.clock_curve), 30)
        drop = cputest.clock_dropped(result)
        self.assertEqual((round(drop.from_mhz), round(drop.to_mhz), drop.minute),
                         (4000, 3850, 3))
        self.assertIn("clock_dropped", cputest.warnings_after(result))
        self.assertEqual(render.cpu_test_after("clock_dropped", result),
                         "A partir del minuto 3, el reloj bajó de 4.00 a 3.85 GHz y se quedó abajo.")

    def test_what_the_clock_did_from_its_curve(self):
        """Down for good, down and up, or up in part: each said as it was."""
        up, low = 3414.0, 851.0
        often = "El reloj bajó al menos {} veces, de {} a un mínimo de {}, y entre medias volvió a subir. Acabó a {}."
        partly = "El reloj bajó de {} a {} en el minuto {} y no se recuperó del todo: acabó a {}."
        for name, clocks, said in (
                # Said until now as down «from minute 1 on», or not at all.
                ("three times", (up, low, up, up, low, up, low, up),
                 often.format(3, "3.41 GHz", "851 MHz", "3.41 GHz")),
                ("four, and it ended down", (up, low, up, low, up, low, up, low),
                 often.format(4, "3.41 GHz", "851 MHz", "851 MHz")),
                # Each up is most of the way, as the mean of ten seconds with
                # a fall in them is: it did rise.
                ("never quite back", (up, low, 3200.0, low, 3200.0, low),
                 often.format(3, "3.41 GHz", "851 MHz", "851 MHz")),
                ("never quite back, and up at the end", (up, low, 3200.0, low, 3200.0),
                 often.format(2, "3.41 GHz", "851 MHz", "3.20 GHz")),
                ("a higher one later", (3400.0, 3000.0, 3400.0, 4200.0, 3400.0, 3400.0),
                 often.format(2, "4.20", "3.00 GHz", "3.40 GHz")),
                ("once", (up,) * 7 + (2500.0, 2000.0, up),
                 "El reloj bajó de 3.41 a 2.00 GHz en el minuto 2 y volvió a subir."),
                ("once, and less than it was at the end", (4000.0, 3000.0, 3900.0, 3700.0),
                 partly.format("4.00", "3.00 GHz", 1, "3.70 GHz")),
                ("up a little", (4000.0, 3500.0, 3820.0, 3820.0),
                 partly.format("4.00", "3.50 GHz", 1, "3.82 GHz")),
                ("up in part", (up,) * 6 + (low, low, 2000.0, 2000.0),
                 partly.format("3.41 GHz", "851 MHz", 2, "2.00 GHz")),
                # A dip in the first minute isn't since when it is down.
                ("a dip and then for good", (4000.0, 3900.0) + (4000.0,) * 16 + (3850.0,) * 6,
                 "A partir del minuto 4, el reloj bajó de 4.00 a 3.85 GHz y se quedó abajo."),
                ("from more than it began with", (3000.0,) + (4000.0,) * 10 + (3100.0,) * 10,
                 "A partir del minuto 2, el reloj bajó de 4.00 a 3.10 GHz y se quedó abajo."),
                ("at the very end", (4000.0,) * 29 + (3000.0,),
                 "A partir del minuto 5, el reloj bajó de 4.00 a 3.00 GHz y se quedó abajo."),
                # A power limit's own comings and goings.
                ("a few percent, all along", (4000.0, 3800.0) * 8 + (4000.0,), None),
                ("one that got going", (2000.0, 4000.0, 4000.0), None)):
            with self.subTest(name):
                result = cputest.Result(timestamp=1.0, seconds_asked=cputest.STANDARD_S, rate=1.0,
                                        clock_curve=clocks)
                self.assertEqual("clock_dropped" in cputest.warnings_after(result), said is not None)
                if said is not None:
                    self.assertEqual(render.cpu_test_after("clock_dropped", result), said)

    def test_one_that_falls_under_a_gigahertz_says_each_unit(self):
        # As a laptop's was seen to: «de 3.41 a 851.00 MHz».
        for clocks, said in (((3414.0, 851.0), "de 3.41 GHz a 851 MHz"), ((950.0, 600.0), "de 950 MHz a 600 MHz"),
                             ((3414.0, 1000.0), "de 3.41 a 1.00 GHz")):
            with self.subTest(clocks):
                result = cputest.Result(timestamp=1.0, seconds_asked=cputest.STANDARD_S, rate=1.0,
                                        clock_curve=clocks)
                self.assertEqual(render.cpu_test_after("clock_dropped", result),
                                 f"A partir del minuto 1, el reloj bajó {said} y se quedó abajo.")

    def test_what_it_says_is_true_of_any_curve(self):
        """Made-up clocks, against what each sentence claims."""
        import random

        rng = random.Random(29)
        seen = set()
        for _turn in range(3000):
            levels = [rng.uniform(600, 5000) for _level in range(rng.randint(1, 3))]
            clocks = tuple(rng.choice(levels) * rng.uniform(0.98, 1.02) for _step in range(rng.randint(2, 30)))
            drop = cputest.clock_dropped(cputest.Result(
                timestamp=1.0, seconds_asked=cputest.STANDARD_S, rate=1.0, clock_curve=clocks))
            if drop is None:
                self.assertGreater(clocks[-1], clocks[0] * 0.98)
                continue
            seen.add(drop.how)
            self.assertIn(drop.from_mhz, clocks)
            self.assertEqual(drop.to_mhz, clocks[-1])
            after = clocks[clocks.index(drop.from_mhz):]
            if drop.how == "stayed":
                self.assertLess(clocks[-1], drop.from_mhz * 0.981)
                self.assertLess(max(clocks[drop.minute * 6:], default=0), drop.from_mhz)
                # Nor well up again from its lowest.
                self.assertLess(clocks[-1] - min(after), drop.from_mhz * 0.05)
            elif drop.how == "back":
                self.assertGreater(clocks[-1], drop.from_mhz * 0.98)
            elif drop.how == "partly":
                self.assertLess(clocks[-1], drop.from_mhz * 0.981)
                self.assertGreater(clocks[-1], drop.lowest_mhz)
            else:
                self.assertGreater(drop.times, 1)
        self.assertEqual(seen, {"stayed", "partly", "back", "often"})

    def test_a_clock_under_a_gigahertz_has_no_decimals(self):
        thread = cputest.Thread(0, 1, 1.0, 907.16)
        result = cputest.Result(timestamp=1.0, rate=1.0, threads=(thread,))
        self.assertIn("907 MHz de media", render.cpu_test_held(result))
        self.assertEqual(render.cpu_test_clock_tick(907.16), "907 MHz")
        from tests.test_equipos import EQUIPOS, shared_snapshot

        cpu = shared_snapshot(EQUIPOS / "5800x3d").cpu
        slow = dataclasses.replace(cpu, logical=tuple(
            dataclasses.replace(cell, freq_hz=hz) for cell, hz in zip(cpu.logical, (851_000_000, 1_200_000_000))))
        self.assertIn("mín. 851 MHz · máx. 1.20 GHz", render.cpu_test_cores(slow))

    def test_a_steady_clock_a_small_dip_or_a_quick_test_say_nothing(self):
        steady = self.watched("5800x3d", cputest.STANDARD_S, lambda s: 4.45)
        self.assertIsNone(cputest.clock_dropped(steady))
        self.assertNotIn("clock_dropped", cputest.warnings_after(steady))
        # Under the 2 %: the spread of repeating the test.
        dip = self.watched("5800x3d", cputest.STANDARD_S, lambda s: 4.45 if s < 100 else 4.40)
        self.assertIsNone(cputest.clock_dropped(dip))
        # The quick test keeps the turbo while it lasts: falling is what it shows.
        quick = self.watched("i5-10400-turbo", cputest.QUICK_S,
                             lambda s: 4.0 if s < 30 else 3.6)
        self.assertTrue(quick.clock_curve)
        self.assertIsNone(cputest.clock_dropped(quick))

    def test_the_cores_at_rest_after_the_test_dont_count(self):
        # The terminal takes a snapshot once the test is over; two of them,
        # seconds later, would fill a last stretch long enough to count.
        end = cputest.HEAT_S + cputest.STANDARD_S
        result = self.watched("5800x3d", cputest.STANDARD_S, lambda s: 4.45,
                              after=[(end + 6, 0.55), (end + 7, 0.55)])
        self.assertIsNone(cputest.clock_dropped(result))

    def test_the_warm_up_doesnt_count(self):
        # The turbo's first minute, higher, is the warm-up's.
        result = self.watched("i5-10400-turbo", cputest.STANDARD_S,
                              lambda s: 4.3 if s < 0 else 4.0)
        self.assertEqual(round(result.clock_curve[0]), 4000)
        self.assertIsNone(cputest.clock_dropped(result))

    def test_it_is_kept_in_the_history(self):
        result = self.watched("i5-10400-turbo", cputest.STANDARD_S,
                              lambda s: 4.0 if s < 130 else 3.85)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(
                cputest, "history_path", return_value=pathlib.Path(folder) / "cpu.json"):
            cputest.save_history([result])
            self.assertEqual(cputest.load_history()[0].clock_curve, result.clock_curve)


@unittest.skipUnless(sys.platform.startswith("linux"), "prctl is Linux's")
class TestTheChild(unittest.TestCase):

    def test_it_dies_with_its_parent_and_asks_for_what_the_plan_says(self):
        done = subprocess.run([sys.executable, "-c", CHILD], cwd=ROOT, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)
        last = [line for line in done.stdout.splitlines() if line.strip()][-1]
        answer = json.loads(last)["result"]
        self.assertEqual(answer["on_parent_death"], signal.SIGKILL, done.stderr)
        self.assertEqual(answer["asked"], ["control", "cpus", "depth", "frame_fd", "isa",
                                           "report_fd", "seconds", "warmup"])
        # And what other programs took meanwhile, which it watches itself.
        for key in ("background_pct", "background_peak_pct"):
            self.assertIn(key, answer)
            self.assertTrue(answer[key] is None or 0.0 <= answer[key] <= 100.0, answer)


@unittest.skipUnless(NATIVE is not None, "this branch's silux_bench isn't installed")
class TestThePicture(unittest.TestCase):
    """The memory the child paints, with a word after the pixels that the
    window counts up to have it start again."""

    def test_starting_again_counts_up_the_word_after_the_pixels(self):
        picture = cputest.Picture(4, 2)
        self.addCleanup(picture.close)
        self.assertEqual(len(picture.memory), 4 * 2 * 4 + cputest.Picture.CONTROL_BYTES)
        self.assertEqual(picture.restarts(), 0)
        picture.restart()
        picture.restart()
        self.assertEqual(picture.restarts(), 2)
        # The pixels are the child's to change, not this.
        self.assertEqual(picture.memory[:4 * 2 * 4], bytes(4 * 2 * 4))
        picture.clear()
        self.assertEqual(picture.restarts(), 0)


@unittest.skipUnless(NATIVE is not None, "this branch's silux_bench isn't installed")
class TestWithTheModule(unittest.TestCase):

    def _plan(self, seconds: float, **more) -> cputest.Plan:
        plan = cputest.make_plan(_allowed()[:2], seconds=seconds, **more)
        return dataclasses.replace(plan, warmup=0.2)

    def test_a_short_test_gives_a_rate_and_what_each_thread_did(self):
        plan = self._plan(1.0)
        result = cputest.run(plan)
        self.assertTrue(result.measured, (result.reason, result.detail))
        self.assertGreater(result.rate, 0)
        self.assertGreater(result.rays_per_s, 0)
        self.assertEqual(tuple(thread.cpu for thread in result.threads), plan.cpus)
        self.assertEqual(sum(thread.units for thread in result.threads), result.units)
        self.assertGreater(result.units, 0)
        self.assertGreaterEqual(result.measured_seconds, 0.9)
        self.assertEqual(result.isa, NATIVE.cpu_info()["widest"])
        # Every unit it rendered was checked, and none was wrong.
        self.assertGreaterEqual(result.checked, result.units)
        self.assertEqual(result.wrong, 0)
        # Against the table the module is built with, named by its contents.
        self.assertRegex(result.table, r"^[0-9a-f]{8}$")
        self.assertEqual(result.table, NATIVE.cpu_info()["table"])
        self.assertEqual(result.engine_version, NATIVE.CPU_ENGINE_VERSION)
        # What other programs took meanwhile, as a share of the machine.
        self.assertGreaterEqual(result.background_pct, 0.0)
        self.assertLessEqual(result.background_pct, 100.0)
        # And this process, which is the Silux that started it, apart.
        self.assertGreaterEqual(result.silux_pct, 0.0)

    def test_the_tier_asked_for_is_the_one_it_runs(self):
        narrowest = NATIVE.cpu_info()["tiers"][0]
        result = cputest.run(self._plan(0.5, isa=narrowest))
        self.assertEqual((result.reason, result.isa), (None, narrowest))

    def test_a_tier_that_isnt_one_is_refused(self):
        for isa in ("avx2-fused", "mmx"):
            result = cputest.run(self._plan(0.5, isa=isa))
            self.assertEqual((result.reason, result.measured), ("bad_setting", False), isa)

    def test_any_depth_that_divides_the_passes_runs_and_another_is_refused(self):
        for depth in (1, 4, 16):
            result = cputest.run(dataclasses.replace(self._plan(0.5), depth=depth))
            self.assertTrue(result.measured, (depth, result.reason, result.detail))
            self.assertEqual(result.depth, depth)
        result = cputest.run(dataclasses.replace(self._plan(0.5), depth=7))
        self.assertEqual((result.reason, result.measured), ("bad_setting", False))

    def test_stopping_it_ends_it_at_once_with_no_figure(self):
        stop = threading.Event()
        said = threading.Event()
        stopped_at = []

        def stopper() -> None:
            said.wait(60)
            time.sleep(0.5)
            stopped_at.append(time.monotonic())
            stop.set()

        threading.Thread(target=stopper, daemon=True).start()
        result = cputest.run(self._plan(120.0), lambda _message: said.set(), stop)
        took = time.monotonic() - stopped_at[0]
        self.assertEqual((result.reason, result.rate), ("cancelled", None))
        # It was running, and it stopped because it was asked: sooner than
        # the moment it is given before it is killed.
        self.assertTrue(said.is_set())
        self.assertLess(took, cputest.GRACE_S - 0.5)
        # And it answered with what it had done, every unit checked.
        self.assertTrue(result.interrupted)
        self.assertGreater(result.checked, 0)
        self.assertGreaterEqual(result.checked, result.units)
        self.assertEqual(result.wrong, 0)
        self.assertEqual(result.table, NATIVE.cpu_info()["table"])

    def test_it_says_as_it_goes_which_tiles_are_done_and_who_is_on_what(self):
        messages = []
        result = cputest.run(self._plan(1.0), messages.append)
        self.assertTrue(result.measured, (result.reason, result.detail))
        self.assertGreater(len(messages), 5)
        done = [unit for message in messages for unit in message["done"]]
        info = NATIVE.cpu_info()
        tiles = -(-info["width"] // info["tile"]) * -(-info["height"] // info["tile"])
        for _pass, tile, thread in done:
            self.assertIn(thread, (0, 1))
            self.assertLess(tile, tiles)
        # Counted or not, every unit it rendered was told.
        self.assertGreaterEqual(len(done), result.units)
        self.assertTrue(any(message["active"] for message in messages))

    def test_it_paints_the_tiles_it_finishes_in_the_picture_it_is_handed(self):
        info = NATIVE.cpu_info()
        picture = cputest.Picture(info["width"], info["height"])
        self.addCleanup(picture.close)
        self.assertEqual(picture.memory[:], bytes(len(picture.memory)))
        result = cputest.run(self._plan(1.0), picture=picture)
        self.assertTrue(result.measured, (result.reason, result.detail))
        # Whole tiles, each pixel with its fourth byte set, and a picture
        # in them: many colours, not one. Each thread finishes a tile
        # before it takes another: in a second, at least the two in hand.
        painted = picture.memory[3::4].count(b"\xff")
        tile = info["tile"]
        self.assertGreaterEqual(painted, 2 * tile * tile)
        self.assertEqual(painted % (tile * tile), 0)
        self.assertGreater(len(set(picture.memory[0::4])), 50)

    def test_the_picture_shown_starting_again_takes_nothing_from_the_test(self):
        # Asked at every report: each unit painted may be the first again.
        # The units are checked as ever, none wrong, against the same table.
        info = NATIVE.cpu_info()
        picture = cputest.Picture(info["width"], info["height"])
        self.addCleanup(picture.close)
        result = cputest.run(self._plan(1.0), lambda _message: picture.restart(),
                             picture=picture)
        self.assertTrue(result.measured, (result.reason, result.detail))
        self.assertGreater(picture.restarts(), 3)
        self.assertGreaterEqual(result.checked, result.units)
        self.assertEqual(result.wrong, 0)
        self.assertEqual(result.table, info["table"])
        # And it is still painted.
        self.assertGreaterEqual(picture.memory[3::4].count(b"\xff"), 2 * info["tile"] ** 2)

    def test_a_picture_of_another_size_is_refused(self):
        picture = cputest.Picture(64, 64)
        self.addCleanup(picture.close)
        result = cputest.run(self._plan(0.5), picture=picture)
        self.assertEqual((result.reason, result.measured), ("bad_setting", False))

    def test_it_always_says_as_it_goes_what_its_curve_is_made_of(self):
        messages = []
        cputest.run(self._plan(0.5), messages.append)
        self.assertGreater(len(messages), 2)
        self.assertTrue(all(isinstance(message.get("work"), int) for message in messages))

    def test_what_it_says_as_it_goes_gives_the_rate_of_the_moment(self):
        plan = self._plan(1.5)
        messages = []
        result = cputest.run(plan, messages.append)
        self.assertTrue(result.measured, (result.reason, result.detail))
        info = NATIVE.cpu_info()
        tiles = -(-info["width"] // info["tile"]) * -(-info["height"] // info["tile"])
        live = cputest.Live(plan.cpus, tiles)
        finished = [tile for message in messages for tile in live.take(message)]
        self.assertEqual(live.units, len(finished))
        self.assertGreaterEqual(live.units, result.units)
        # The last report is after every thread left: nobody has a tile.
        self.assertEqual(live.active, {})
        self.assertGreater(live.elapsed_s, 1.0)
        # The same rays a second as the result, give or take what the
        # moment's are against the whole run's.
        self.assertGreater(live.rays_per_s, result.rays_per_s / 3)
        self.assertLess(live.rays_per_s, result.rays_per_s * 3)

    def test_a_picture_is_black_again_when_cleared(self):
        info = NATIVE.cpu_info()
        picture = cputest.Picture(info["width"], info["height"])
        self.addCleanup(picture.close)
        cputest.run(self._plan(0.5), picture=picture)
        self.assertNotEqual(picture.memory[:], bytes(len(picture.memory)))
        picture.clear()
        self.assertEqual(picture.memory[:], bytes(len(picture.memory)))


class TestWhatTheWindowFollows(unittest.TestCase):
    """What a window makes of the child's reports, in the shape the native
    module writes them (`render_run`, `report_fd`)."""

    TILES = 576

    @staticmethod
    def report(ns, rays, done=(), active=()):
        return {"done": [list(unit) for unit in done], "active": [list(a) for a in active],
                "ns": ns, "rays": rays, "work": rays * 9}

    def test_it_counts_the_tiles_told_and_says_which_they_were(self):
        live = cputest.Live((4, 9), self.TILES)
        self.assertEqual(live.take(self.report(10_000_000, 0, done=[(0, 17, 0), (0, 300, 1)])),
                         (17, 300))
        self.assertEqual(live.take(self.report(20_000_000, 0, done=[(1, 5, 1)])), (5,))
        self.assertEqual((live.units, live.pass_number), (3, 1))
        self.assertEqual(live.take(self.report(30_000_000, 0)), ())
        self.assertEqual(live.units, 3)

    def test_each_frame_is_the_cpu_of_its_thread_on_the_tile_of_its_unit(self):
        live = cputest.Live((4, 9), self.TILES)
        # A unit is the table's: pass 2, tile 40 is 2 * 576 + 40.
        live.take(self.report(10_000_000, 0, active=[(0, 2 * self.TILES + 40), (1, 7)]))
        self.assertEqual(live.active, {4: 40, 9: 7})
        live.take(self.report(20_000_000, 0, active=[(1, 8)]))
        self.assertEqual(live.active, {9: 8})

    def test_the_rate_is_of_the_last_two_seconds_and_waits_for_half_of_one(self):
        live = cputest.Live((0,), self.TILES)
        # Ten million rays a second, reported every tenth of a second.
        for step in range(1, 5):
            live.take(self.report(step * 100_000_000, step * 1_000_000))
        self.assertIsNone(live.rays_per_s)
        for step in range(5, 31):
            live.take(self.report(step * 100_000_000, step * 1_000_000))
        self.assertAlmostEqual(live.rays_per_s, 1e7)
        self.assertAlmostEqual(live.elapsed_s, 3.0)
        # Then twice as fast: two seconds later only that is left.
        rays = 30_000_000
        for step in range(31, 52):
            rays += 2_000_000
            live.take(self.report(step * 100_000_000, rays))
        self.assertAlmostEqual(live.rays_per_s, 2e7)

    def test_a_report_without_its_time_counts_tiles_and_no_rate(self):
        live = cputest.Live((0,), self.TILES)
        self.assertEqual(live.take({"done": [[0, 3, 0]], "active": []}), (3,))
        self.assertEqual((live.units, live.rays_per_s, live.elapsed_s), (1, None, 0.0))
        # Nor one from before the clock started.
        live.take(self.report(0, 0))
        self.assertEqual(live.elapsed_s, 0.0)

    def test_a_unit_that_came_out_wrong_marks_its_tile_with_its_cpu(self):
        live = cputest.Live((4, 9), self.TILES)
        message = dict(self.report(10_000_000, 0, done=[(3, 17, 1)]), wrong=[[3, 17, 1]])
        live.take(message)
        self.assertEqual(live.wrong, {17: 9})
        # It stays when the next reports say nothing of it.
        live.take(self.report(20_000_000, 0))
        self.assertEqual(live.wrong, {17: 9})

    def test_the_rate_of_each_second_is_kept_for_its_curve(self):
        live = cputest.Live((0,), self.TILES)
        rays = 0
        for step in range(1, 46):
            rays += 1_000_000
            live.take(self.report(step * 100_000_000, rays))
        # Ten million rays a second, from the first second with a rate.
        self.assertEqual(len(live.history), 4)
        for value in live.history:
            self.assertAlmostEqual(value, 1e7)


class TestHowItHeld(unittest.TestCase):
    """The rate every ten seconds of the counted stretch, from the child's
    reports, and how much of the first it kept at the end."""

    @staticmethod
    def report(seconds: float, work: int) -> dict:
        return {"done": [], "active": [], "ns": round(seconds * 1e9), "rays": work // 9,
                "work": work}

    def test_every_ten_seconds_after_the_warm_up(self):
        curve = cputest.Curve(warmup_s=3.0)
        # 100 a second during the warm-up, then 1 000, then 800 from 23 s.
        work = 0
        for tenth in range(1, 431):
            seconds = tenth / 10
            work += 10 if seconds <= 3 else (100 if seconds <= 23 else 80)
            curve.take(self.report(seconds, work))
        points = curve.points()
        self.assertEqual(len(points), 4)
        for got, expected in zip(points, (1000.0, 1000.0, 800.0, 800.0)):
            self.assertAlmostEqual(got, expected, delta=12)
        self.assertAlmostEqual(cputest.sustained(points), 80.0, delta=1.5)

    def test_a_last_stretch_shorter_than_half_a_step_isnt_a_point(self):
        curve = cputest.Curve(warmup_s=0.0)
        for tenth in range(1, 144):
            curve.take(self.report(tenth / 10, tenth * 100))
        # 14.3 s: one whole step, and 4.3 s that aren't half of one.
        self.assertEqual(len(curve.points()), 1)
        curve.take(self.report(15.2, 15_200))
        self.assertEqual(len(curve.points()), 2)

    def test_without_two_points_nothing_is_said_of_how_it_held(self):
        self.assertIsNone(cputest.sustained(()))
        self.assertIsNone(cputest.sustained((1000.0,)))
        self.assertIsNone(cputest.sustained((0.0, 900.0)))

    def test_ending_faster_than_it_began_is_keeping_all_of_it(self):
        self.assertEqual(cputest.sustained((980.0, 1000.0, 990.0)), 100.0)

    def test_the_child_run_keeps_its_curve(self):
        reports = [self.report(seconds, round(seconds * 1000)) for seconds in range(1, 25)]
        answer = {"rate": 1000.0, "units": 10, "table": "5f0c21ab"}

        def child(*_args, **_kwargs):
            on_message = _args[2]
            for report in reports:
                on_message(report)
            return cputest.childrun.Outcome(answer=answer)

        seen = []
        plan = dataclasses.replace(cputest.make_plan([0], seconds=20), warmup=3.0)
        with mock.patch.object(cputest, "native_module", return_value=object()), \
                mock.patch.object(cputest.childrun, "run", side_effect=child):
            result = cputest.run(plan, seen.append)
        self.assertEqual(len(seen), len(reports))
        self.assertEqual(len(result.curve), 2)
        for value in result.curve:
            self.assertAlmostEqual(value, 1000.0)

    def test_the_mean_frequency_is_of_the_threads_that_said_one(self):
        threads = (cputest.Thread(0, 1, 1.0, 4400.0), cputest.Thread(1, 1, 1.0, None),
                   cputest.Thread(2, 1, 1.0, 4200.0))
        self.assertEqual(cputest.mean_mhz(cputest.Result(timestamp=1.0, threads=threads)), 4300.0)
        self.assertIsNone(cputest.mean_mhz(cputest.Result(timestamp=1.0)))


class TestTheRestOfTheMachine(unittest.TestCase):
    """How busy the rest of the machine is before a test: the snapshots'
    usage less what this process used, over about three seconds."""

    def snapshot(self, seconds: float, usage: float):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        base = shared_snapshot(EQUIPOS / "5800x3d")
        return dataclasses.replace(base, monotonic_ns=round(seconds * 1e9),
                                   cpu=dataclasses.replace(base.cpu, usage_percent=usage))

    def test_a_spike_isnt_a_busy_machine_and_a_steady_load_is(self):
        busy = cputest.Busy(own=lambda: 0.0)
        for seconds, usage in ((0, 2.0), (1, 25.0), (2, 2.0), (3, 2.0)):
            busy.take(self.snapshot(seconds, usage))
        self.assertAlmostEqual(busy.others(), (25.0 + 2.0 + 2.0) / 3, places=1)
        self.assertNotIn("busy", cputest.warnings_before(self.snapshot(3, 2.0), busy.others()))
        for seconds in (4, 5, 6):
            busy.take(self.snapshot(seconds, 15.0))
        # Only the last three seconds.
        self.assertAlmostEqual(busy.others(), 15.0, places=1)
        self.assertIn("busy", cputest.warnings_before(self.snapshot(6, 15.0), busy.others()))

    def test_this_process_isnt_the_rest(self):
        # 16 CPUs: a second of this process in a second is 6.25 % of them.
        own = iter([0.0, 1.0, 2.0, 3.0])
        busy = cputest.Busy(own=lambda: next(own))
        for seconds in range(4):
            busy.take(self.snapshot(seconds, 18.25))
        self.assertAlmostEqual(busy.others(), 12.0, places=1)

    def test_this_process_counts_the_children_it_waited_for(self):
        # The test itself runs in a child.
        times = os.times_result((1.0, 2.0, 30.0, 40.0, 0.0))
        with mock.patch.object(os, "times", return_value=times):
            self.assertEqual(cputest._own_seconds(), 73.0)

    def test_less_than_its_span_says_nothing(self):
        own = iter([0.0, 0.0])
        busy = cputest.Busy(own=lambda: next(own))
        busy.take(self.snapshot(0, 50.0))
        busy.take(self.snapshot(1, 50.0))
        self.assertIsNone(busy.others())
        # Nor do snapshots without a usage, or of the same moment.
        busy = cputest.Busy(own=lambda: 0.0)
        for seconds in range(4):
            busy.take(self.snapshot(0, 50.0))
        self.assertIsNone(busy.others())


class TestTheScore(unittest.TestCase):
    """Against the reference machine, 5800X3D = 1000, once it is measured;
    until then, nothing."""

    def test_without_a_reference_there_is_no_score(self):
        result = cputest.Result(timestamp=1.0, rate=1.8e9, table="e4fde39f", threads_asked="all")
        self.assertIsNone(cputest.score(result))

    def test_with_one_it_is_the_rate_over_its_rate(self):
        import tempfile

        folder = tempfile.mkdtemp()
        path = pathlib.Path(folder) / "cpu_bench.json"
        path.write_text(json.dumps({"version": 1, "machine": "AMD Ryzen 7 5800X3D",
                                    "tables": {"e4fde39f": {"all": 1.8e9, "one": 1.7e8}}}))
        result = cputest.Result(timestamp=1.0, rate=0.9e9, table="e4fde39f", threads_asked="all")
        with mock.patch.object(cputest, "REFERENCE", path):
            self.assertAlmostEqual(cputest.score(result), 500.0)
            one = dataclasses.replace(result, rate=1.7e8, threads_asked="one")
            self.assertAlmostEqual(cputest.score(one), 1000.0)
            # Another table, or no figure: no score.
            self.assertIsNone(cputest.score(dataclasses.replace(result, table="00000000")))
            self.assertIsNone(cputest.score(dataclasses.replace(result, rate=None,
                                                                reason="cancelled")))


class TestTheSlowThreads(unittest.TestCase):
    """A busy thread clocked well under the others of its kind, now."""

    @staticmethod
    def cpus(*threads):
        from silux.model import LogicalCpu

        return [LogicalCpu(index=i, core_id=i // 2, package_id=0, type_key=kind,
                           freq_hz=hz, usage_percent=usage)
                for i, (hz, usage, kind) in enumerate(threads)]

    def test_one_under_the_rest_is_slow_with_the_rest_s_median(self):
        threads = [(4_400_000_000, 100.0, "general")] * 15 + [(3_600_000_000, 100.0, "general")]
        self.assertEqual(cputest.slow_threads(self.cpus(*threads)), {15: 4_400_000_000})

    def test_a_small_difference_isnt(self):
        threads = [(4_400_000_000, 100.0, "general")] * 15 + [(4_100_000_000, 100.0, "general")]
        self.assertEqual(cputest.slow_threads(self.cpus(*threads)), {})

    def test_an_idle_thread_low_isnt_slow(self):
        # Resting, a core clocks down: that is no news.
        threads = [(4_400_000_000, 100.0, "general")] * 15 + [(1_800_000_000, 3.0, "general")]
        self.assertEqual(cputest.slow_threads(self.cpus(*threads)), {})

    def test_each_kind_of_core_against_its_own(self):
        # An E-core always runs below a P-core: that isn't slowing down.
        threads = ([(4_700_000_000, 100.0, "performance")] * 8
                   + [(3_600_000_000, 100.0, "efficient")] * 7
                   + [(2_900_000_000, 100.0, "efficient")])
        self.assertEqual(cputest.slow_threads(self.cpus(*threads)), {15: 3_600_000_000})

    def test_alone_or_without_clocks_none_is(self):
        self.assertEqual(cputest.slow_threads(self.cpus((3_000_000_000, 100.0, "general"),
                                                        (4_400_000_000, 2.0, "general"))), {})
        self.assertEqual(cputest.slow_threads(self.cpus((None, 100.0, "general"),
                                                        (None, 100.0, "general"))), {})


class TestTheWarnings(unittest.TestCase):
    """What a test has to be read with, before it starts and after it ends,
    as codes for the window to word."""

    def test_before_a_test_on_an_idle_desktop_there_is_nothing_to_say(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        self.assertEqual(cputest.warnings_before(shared_snapshot(EQUIPOS / "5800x3d")), ())
        self.assertEqual(cputest.warnings_before(None), ())

    def test_a_laptop_on_its_battery(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        laptop = shared_snapshot(EQUIPOS / "i5-8350u")
        batteries = tuple(dataclasses.replace(battery, status="bat.status.discharging")
                          for battery in laptop.batteries)
        on_battery = dataclasses.replace(laptop, batteries=batteries)
        self.assertIn("battery", cputest.warnings_before(on_battery))

    def test_the_turbo_off(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        snapshot = shared_snapshot(EQUIPOS / "ryzen7-5800x")
        clocks = snapshot.cpu.types[0].clocks
        self.assertEqual((clocks.turbo_supported, clocks.turbo_enabled), (True, False))
        self.assertIn("turbo_off", cputest.warnings_before(snapshot))

    def test_saving_energy_and_a_busy_machine(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        kind = snapshot.cpu.types[0]
        saving = dataclasses.replace(kind, clocks=dataclasses.replace(
            kind.clocks, energy_preference="power"))
        cpu = dataclasses.replace(snapshot.cpu, types=(saving,))
        warned = cputest.warnings_before(dataclasses.replace(snapshot, cpu=cpu), others=35.0)
        self.assertEqual(set(warned), {"saving", "busy"})
        # The machine's usage alone isn't the rest of it: Silux is in it.
        busy = dataclasses.replace(snapshot.cpu, usage_percent=35.0)
        self.assertEqual(cputest.warnings_before(dataclasses.replace(snapshot, cpu=busy)), ())

    def test_powersave_is_a_saving_only_where_the_governor_sets_the_clock(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        kind = snapshot.cpu.types[0]
        for driver, saving in (("amd-pstate-epp", False), ("intel_pstate", False),
                               ("acpi-cpufreq", True), ("amd-pstate", True)):
            clocks = dataclasses.replace(kind.clocks, driver=driver, governor="powersave",
                                         energy_preference=None)
            cpu = dataclasses.replace(snapshot.cpu, types=(dataclasses.replace(kind, clocks=clocks),))
            warned = cputest.warnings_before(dataclasses.replace(snapshot, cpu=cpu))
            self.assertEqual("saving" in warned, saving, driver)

    def test_after_a_test_from_what_it_ran_in(self):
        clean = cputest.Result(timestamp=1.0, rate=1.0, on_battery=False, turbo=True,
                               energy_preference="performance", throttled=False,
                               background_pct=1.2, background_peak_pct=4.0)
        self.assertEqual(cputest.warnings_after(clean), ())
        spoilt = dataclasses.replace(clean, on_battery=True, turbo=False,
                                     energy_preference="power", throttled=True,
                                     background_pct=12.5)
        self.assertEqual(set(cputest.warnings_after(spoilt)),
                         {"battery", "turbo_off", "saving", "throttled", "busy"})
        # The same line as before a test: 7 % isn't a busy machine after
        # either.
        self.assertEqual(cputest.warnings_after(dataclasses.replace(clean, background_pct=7.0)),
                         ())
        # What nobody knows warns of nothing.
        self.assertEqual(cputest.warnings_after(cputest.Result(timestamp=1.0)), ())

    def test_only_the_preference_set_to_save_is_a_saving(self):
        """«balance_power» is what many laptops come with: their tests are
        compared (the author, 17 December 2026)."""
        from tests.test_equipos import EQUIPOS, shared_snapshot

        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        kind = snapshot.cpu.types[0]
        for preference, saving in (("power", True), ("balance_power", False),
                                   ("balance_performance", False), ("performance", False),
                                   ("default", False), (None, False)):
            with self.subTest(preference=preference):
                clocks = dataclasses.replace(kind.clocks, energy_preference=preference)
                cpu = dataclasses.replace(snapshot.cpu,
                                          types=(dataclasses.replace(kind, clocks=clocks),))
                warned = cputest.warnings_before(dataclasses.replace(snapshot, cpu=cpu))
                self.assertEqual("saving" in warned, saving)
                result = cputest.Result(timestamp=1.0, rate=1.0, background_pct=0.8,
                                        energy_preference=preference)
                self.assertEqual("saving" in cputest.warnings_after(result), saving)
                self.assertEqual("saving" in cputest.unranked(result), saving)

    def test_a_firmware_profile_that_saves_energy_is_a_saving(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        for profile, saving in (("low-power", True), ("quiet", False), ("cool", False),
                                ("balanced", False), ("performance", False), (None, False)):
            cpu = dataclasses.replace(snapshot.cpu, platform_profile=profile)
            warned = cputest.warnings_before(dataclasses.replace(snapshot, cpu=cpu))
            self.assertEqual("saving" in warned, saving, profile)
            result = cputest.Result(timestamp=1.0, rate=1.0, platform_profile=profile)
            self.assertEqual("saving" in cputest.warnings_after(result), saving, profile)

    def test_hot_a_virtual_machine_and_fewer_threads_than_the_machine(self):
        clean = cputest.Result(timestamp=1.0, rate=1.0, temperature_peak_c=80.0,
                               temperature_high_c=90.0, logical=16, cpus_allowed=16)
        self.assertEqual(cputest.warnings_after(clean), ())
        self.assertEqual(cputest.warnings_after(dataclasses.replace(
            clean, temperature_peak_c=90.0)), ("hot",))
        self.assertEqual(cputest.warnings_after(dataclasses.replace(clean, virtual="KVM")),
                         ("virtual",))
        self.assertEqual(cputest.warnings_after(dataclasses.replace(clean, container=True)),
                         ("virtual",))
        self.assertEqual(cputest.warnings_after(dataclasses.replace(clean, cpus_allowed=4)),
                         ("limited",))
        self.assertEqual(cputest.warnings_after(dataclasses.replace(clean, cpu_quota=2.0)),
                         ("limited",))
        # One thread asked for is one thread: nothing was kept from it.
        self.assertEqual(cputest.warnings_after(dataclasses.replace(
            clean, threads_asked="one", cpus_allowed=None)), ())


class TestTheRanking(unittest.TestCase):
    """What isn't set beside other machines, and why; the history keeps it."""

    def test_a_clean_measure_is_ranked_and_the_rest_say_why_not(self):
        # Clean is at rest too: what other programs took, measured and low.
        clean = cputest.Result(timestamp=1.0, rate=1.0, logical=16, cpus_allowed=16,
                               background_pct=0.8)
        self.assertEqual(cputest.unranked(clean), ())
        for changed, why in (({"on_battery": True}, ("battery",)),
                             ({"virtual": "KVM"}, ("virtual",)),
                             ({"container": True}, ("virtual",)),
                             ({"cpus_allowed": 4}, ("limited",)),
                             ({"background_pct": 4.0}, ("busy",)),
                             ({"background_pct": None}, ("others_unknown",)),
                             ({"rate": None, "reason": "cancelled"}, ("unmeasured",)),
                             ({"rate": None, "reason": "wrong_units", "wrong": 3},
                              ("unmeasured", "wrong"))):
            self.assertEqual(cputest.unranked(dataclasses.replace(clean, **changed)), why,
                             changed)

    def test_a_result_with_units_wrong_is_never_ranked_and_says_how_many(self):
        answer = {"rate": 5.0e8, "units": 900, "checked": 900, "table": "e4fde39f",
                  "wrong": [{"pass": 3, "tile": 17, "cpu": 2}, {"pass": 9, "tile": 4, "cpu": 2}]}
        result = cputest._result(answer, {"timestamp": 1.0, "threads_asked": "all",
                                          "seconds_asked": 1800.0})
        # It ran its whole length: what it checked is all of it.
        self.assertEqual((result.checked, result.wrong, result.reason), (900, 2, "wrong_units"))
        self.assertIn("wrong", cputest.unranked(result))
        self.assertIsNone(result.rate)

    def test_the_wrong_units_the_module_only_counted_are_wrong_too(self):
        """A thread lists its first wrong units and counts the rest: the
        result says them all."""
        answer = {"rate": 5.0e8, "units": 900, "checked": 900, "table": "e4fde39f",
                  "wrong": [{"pass": 3, "tile": 17, "cpu": 2}], "wrong_more": 40}
        result = cputest._result(answer, {"timestamp": 1.0, "threads_asked": "all",
                                          "seconds_asked": 1800.0})
        self.assertEqual((result.wrong, result.reason), (41, "wrong_units"))


class TestWhereItRuns(unittest.TestCase):
    """A container and a CPU quota: what this machine gives isn't the
    processor."""

    def test_a_container_says_so(self):
        from tests.arbol import arbol

        with arbol({"/run/.containerenv": ""}):
            self.assertTrue(cputest.in_container())
        with arbol({"/proc/self/cgroup": "0::/\n"}):
            self.assertFalse(cputest.in_container())

    def test_the_tightest_quota_of_its_group_and_those_above(self):
        from tests.arbol import arbol

        group = "/user.slice/user-1000.slice/app.slice/silux.scope"
        files = {"/proc/self/cgroup": f"0::{group}\n",
                 f"/sys/fs/cgroup{group}/cpu.max": "max 100000\n",
                 "/sys/fs/cgroup/user.slice/user-1000.slice/cpu.max": "250000 100000\n",
                 "/sys/fs/cgroup/user.slice/cpu.max": "400000 100000\n"}
        with arbol(files):
            self.assertEqual(cputest.cpu_quota(), 2.5)
        with arbol({"/proc/self/cgroup": f"0::{group}\n",
                    f"/sys/fs/cgroup{group}/cpu.max": "max 100000\n"}):
            self.assertIsNone(cputest.cpu_quota())
        # cgroup v1 only: nothing it can read.
        with arbol({"/proc/self/cgroup": "4:cpu,cpuacct:/user.slice\n"}):
            self.assertIsNone(cputest.cpu_quota())

    def test_the_result_says_where_it_ran(self):
        from tests.arbol import arbol

        with arbol({"/run/.containerenv": "",
                    "/proc/self/cgroup": "0::/\n",
                    "/sys/fs/cgroup/cpu.max": "max 100000\n"}), \
                mock.patch.object(cputest, "native_module", return_value=None):
            result = cputest.run(cputest.Plan(seconds=1.0, cpus=(0, 1, 2, 3)))
        self.assertEqual((result.container, result.cpu_quota, result.cpus_allowed),
                         (True, None, 4))

    def test_a_virtual_machine_names_its_hypervisor(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        guest = shared_snapshot(EQUIPOS / "qemu-kvm")
        self.assertTrue(guest.cpu.in_virtual_machine)
        hypervisor = next(kind.hypervisor for kind in guest.cpu.types if kind.hypervisor)
        self.assertEqual(cputest.Watch(guest).conditions()["virtual"], hypervisor)
        self.assertIsNone(cputest.Watch(shared_snapshot(EQUIPOS / "5800x3d"))
                          .conditions()["virtual"])


class TestTheTemperature(unittest.TestCase):
    """Hot is said and the test goes on; at the critical temperature the
    sensor declares, it stops."""

    def test_the_limits_go_with_the_result(self):
        from silux import thermal
        from tests.test_equipos import EQUIPOS, shared_snapshot

        intel = shared_snapshot(EQUIPOS / "i5-10400-turbo")
        conditions = cputest.Watch(intel).conditions()
        _fans, critical = thermal.limits(intel.cpu.temp_high_c, intel.cpu.temp_critical_c)
        self.assertIsNotNone(critical)
        # coretemp's high one is where the firmware asks for every fan: the
        # test's is the critical one (test_coretemp_fan_point).
        self.assertTrue(intel.cpu.temp_high_is_fans)
        self.assertEqual((conditions["temperature_high_c"], conditions["temperature_critical_c"]),
                         (critical, critical))

    def test_only_the_declared_critical_one_stops_it(self):
        from silux import thermal
        from tests.test_equipos import EQUIPOS, shared_snapshot

        intel = shared_snapshot(EQUIPOS / "i5-10400-turbo")
        _high, critical = cputest.temperature_limits(intel.cpu)
        self.assertFalse(cputest.critical(intel))
        # Past where the firmware asks for every fan: amber, and it goes on.
        fans = intel.cpu.temp_high_c
        hot = dataclasses.replace(intel, cpu=dataclasses.replace(intel.cpu,
                                                                 package_temp_c=fans + 1))
        self.assertEqual(hot.cpu.temp_level, thermal.HIGH)
        self.assertFalse(cputest.critical(hot))
        burning = dataclasses.replace(intel, cpu=dataclasses.replace(intel.cpu,
                                                                     package_temp_c=critical))
        self.assertTrue(cputest.critical(burning))
        # The maker's sheet only warns: it never stops a test.
        amd = shared_snapshot(EQUIPOS / "5800x3d")
        sheet = dataclasses.replace(amd.cpu, temp_high_c=None, temp_critical_c=None,
                                    temp_sheet_high_c=90.0, package_temp_c=95.0)
        self.assertFalse(cputest.critical(dataclasses.replace(amd, cpu=sheet)))
        self.assertFalse(cputest.critical(None))


class TestFromTheTerminal(unittest.TestCase):

    def setUp(self):
        cputest.clear_history()
        self.addCleanup(cputest.clear_history)

    def _main(self, arguments, module, result=None):
        import contextlib
        import io

        from silux import cli

        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(cputest, "native_module", return_value=module), \
                mock.patch.object(cputest, "run", return_value=result) as run, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["--cpu-test", "render", *arguments])
        return code, out.getvalue(), err.getvalue(), run

    def test_it_prints_the_result_as_json_and_saves_it(self):
        module = mock.Mock(allowed_cpus=lambda: [0, 1, 2, 3])
        result = cputest.Result(timestamp=300.0, seconds_asked=5.0, isa="avx2", rate=1.5e9,
                                units=10, table="5f0c21ab",
                                threads=(cputest.Thread(0, 10, 1.5e9, 4000.0),))
        code, out, _err, run = self._main(["--duration", "5"], module, result)
        self.assertEqual(code, 0)
        plan = run.call_args.args[0]
        self.assertEqual((plan.seconds, plan.cpus, plan.threads), (5.0, (0, 1, 2, 3), "all"))
        printed = json.loads(out)
        self.assertEqual((printed["rate"], printed["table"]), (1.5e9, "5f0c21ab"))
        self.assertEqual(printed["threads"], [{"cpu": 0, "units": 10, "rate": 1.5e9, "mhz": 4000.0}])
        # What is saved is what was printed, with the conditions of this
        # machine, whatever they are, but for its score and whether the
        # comparison takes it, which are worked out each time.
        saved = cputest.load_history()
        self.assertEqual(len(saved), 1)
        kept = json.loads(json.dumps(dataclasses.asdict(saved[0])))
        self.assertEqual({**printed, **kept}, printed)
        self.assertEqual(set(printed) - set(kept), {"score", "comparable", "not_comparable_why"})
        self.assertEqual(dataclasses.replace(saved[0], **cputest.Watch(None).conditions()), result)

    def test_the_conditions_come_from_a_snapshot_before_and_one_after(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        before = shared_snapshot(EQUIPOS / "i5-10400-turbo")
        collector = mock.Mock()
        collector.snapshot.side_effect = [before, later(before, 30.0, more=2, ms=400)]
        module = mock.Mock(allowed_cpus=lambda: [0, 1])
        result = cputest.Result(timestamp=300.0, rate=1.0)
        with mock.patch("silux.cli.Collector", return_value=collector):
            code, out, _err, _run = self._main([], module, result)
        self.assertEqual(code, 0)
        printed = json.loads(out)
        start = before.cpu.temperature_c
        self.assertEqual((printed["temperature_start_c"], printed["temperature_end_c"],
                          printed["throttled"], printed["throttled_ms"]),
                         (start, start + 30.0, True, 400))
        self.assertEqual(printed["governor"], before.cpu.types[0].clocks.governor)

    def test_one_thread_runs_on_one_cpu(self):
        module = mock.Mock(allowed_cpus=lambda: [0, 1, 2, 3])
        result = cputest.Result(timestamp=300.0, rate=1.0)
        _code, _out, _err, run = self._main(["--threads", "one"], module, result)
        plan = run.call_args.args[0]
        self.assertEqual((len(plan.cpus), plan.threads, plan.seconds), (1, "one", 60.0))
        self.assertIn(plan.cpus[0], (0, 1, 2, 3))

    def test_a_test_that_didnt_measure_is_an_error_and_isnt_saved(self):
        module = mock.Mock(allowed_cpus=lambda: [0])
        result = cputest.Result(timestamp=300.0, reason="cancelled")
        code, out, _err, _run = self._main([], module, result)
        self.assertEqual((code, json.loads(out)["reason"]), (1, "cancelled"))
        self.assertEqual(cputest.load_history(), [])

    def test_without_the_module_it_says_so_and_runs_nothing(self):
        code, out, err, run = self._main([], None)
        self.assertEqual((code, out), (1, ""))
        self.assertTrue(err.strip())
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
