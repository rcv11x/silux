"""The processor test, from Python: its plan, its child, stopping it, its
result and the tests it saves. What needs the native module is skipped where
this branch's isn't installed."""

import dataclasses
import json
import pathlib
import signal
import subprocess
import sys
import threading
import time
import unittest
from unittest import mock

from silux import cputest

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
    jiffies less the test's own. Readings are (seconds, total, idle, own)."""

    def _load(self, *readings):
        feed = iter(readings)
        return cputest.Load(read=lambda: next(feed))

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

    def test_without_a_snapshot_nothing_is_known(self):
        conditions = cputest.Watch(None).conditions()
        self.assertEqual(set(conditions.values()), {None})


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


@unittest.skipUnless(sys.platform.startswith("linux"), "prctl is Linux's")
class TestTheChild(unittest.TestCase):

    def test_it_dies_with_its_parent_and_asks_for_what_the_plan_says(self):
        done = subprocess.run([sys.executable, "-c", CHILD], cwd=ROOT, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)
        last = [line for line in done.stdout.splitlines() if line.strip()][-1]
        answer = json.loads(last)["result"]
        self.assertEqual(answer["on_parent_death"], signal.SIGKILL, done.stderr)
        self.assertEqual(answer["asked"], ["control", "cpus", "frame_fd", "isa", "report_fd",
                                           "seconds", "warmup"])
        # And what other programs took meanwhile, which it watches itself.
        for key in ("background_pct", "background_peak_pct"):
            self.assertIn(key, answer)
            self.assertTrue(answer[key] is None or 0.0 <= answer[key] <= 100.0, answer)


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
        # What other programs took meanwhile, as a share of the machine.
        self.assertGreaterEqual(result.background_pct, 0.0)
        self.assertLessEqual(result.background_pct, 100.0)

    def test_the_tier_asked_for_is_the_one_it_runs(self):
        narrowest = NATIVE.cpu_info()["tiers"][0]
        result = cputest.run(self._plan(0.5, isa=narrowest))
        self.assertEqual((result.reason, result.isa), (None, narrowest))

    def test_a_tier_that_isnt_one_is_refused(self):
        for isa in ("avx2-fused", "mmx"):
            result = cputest.run(self._plan(0.5, isa=isa))
            self.assertEqual((result.reason, result.measured), ("bad_setting", False), isa)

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
        result = cputest.run(self._plan(120.0, report=True), lambda _message: said.set(), stop)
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
        result = cputest.run(self._plan(1.0, report=True), messages.append)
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
        # in them: many colours, not one.
        painted = picture.memory[3::4].count(b"\xff")
        tile = info["tile"]
        self.assertGreater(painted, 20 * tile * tile)
        self.assertEqual(painted % (tile * tile), 0)
        self.assertGreater(len(set(picture.memory[0::4])), 50)

    def test_a_picture_of_another_size_is_refused(self):
        picture = cputest.Picture(64, 64)
        self.addCleanup(picture.close)
        result = cputest.run(self._plan(0.5), picture=picture)
        self.assertEqual((result.reason, result.measured), ("bad_setting", False))

    def test_without_being_asked_it_says_nothing_as_it_goes(self):
        messages = []
        cputest.run(self._plan(0.5), messages.append)
        self.assertEqual(messages, [])

    def test_what_it_says_as_it_goes_gives_the_rate_of_the_moment(self):
        plan = self._plan(1.5, report=True)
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
        code, out, _err, run = self._main(["--cpu-test-seconds", "5"], module, result)
        self.assertEqual(code, 0)
        plan = run.call_args.args[0]
        self.assertEqual((plan.seconds, plan.cpus, plan.threads), (5.0, (0, 1, 2, 3), "all"))
        printed = json.loads(out)
        self.assertEqual((printed["rate"], printed["table"]), (1.5e9, "5f0c21ab"))
        self.assertEqual(printed["threads"], [{"cpu": 0, "units": 10, "rate": 1.5e9, "mhz": 4000.0}])
        # What is saved is what was printed, with the conditions of this
        # machine, whatever they are.
        saved = cputest.load_history()
        self.assertEqual(len(saved), 1)
        self.assertEqual(json.loads(json.dumps(dataclasses.asdict(saved[0]))), printed)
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
        _code, _out, _err, run = self._main(["--cpu-test-threads", "one"], module, result)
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
