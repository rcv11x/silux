"""The reference the processor test's score is set against: which runs it
keeps, and the file it writes, as the score reads it."""

import dataclasses
import importlib.util
import json
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import cputest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def tool():
    spec = importlib.util.spec_from_file_location(
        "measure_cpu_reference", ROOT / "tools" / "measure_cpu_reference.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(threads: str, rate: float, table: str = "efdf8818", **changes) -> cputest.Result:
    """A standard run as `run_watched` leaves it on a desktop at rest."""
    threads_ = tuple(cputest.Thread(cpu, 100, rate / 16, 4340.0) for cpu in range(16))
    result = cputest.Result(timestamp=1.0, threads_asked=threads, seconds_asked=300.0, depth=8,
                            isa="avx2", rate=rate, rays_per_s=rate / 40, units=1600,
                            measured_seconds=300.0, threads=threads_, table=table,
                            checked=1600, governor="powersave", driver="amd-pstate-epp",
                            energy_preference="balance_performance", turbo=True,
                            on_battery=False, temperature_start_c=45.0,
                            temperature_peak_c=80.0, temperature_high_c=90.0,
                            background_pct=0.6, background_peak_pct=1.5)
    return dataclasses.replace(result, **changes)


class TestWhatIsKept(unittest.TestCase):

    def test_a_run_at_rest_is_kept_and_one_something_took_from_isnt(self):
        refused = tool().refused
        self.assertIsNone(refused(run("all", 2.16e9)))
        self.assertIsNone(refused(run("all", 2.16e9, silux_pct=1.4)))
        self.assertEqual(tool().run_record(run("all", 2.16e9, silux_pct=1.4))["silux_pct"], 1.4)
        for changes in ({"background_pct": 3.5}, {"background_pct": None},
                        # 0.6 of the others and this of Silux's, past the 2.
                        {"silux_pct": 1.5},
                        {"energy_preference": "power"}, {"throttled": True},
                        {"turbo": False}, {"temperature_peak_c": 92.0},
                        {"virtual": "kvm"}, {"reason": "cancelled"}):
            with self.subTest(**{key: str(value) for key, value in changes.items()}):
                self.assertIsNotNone(refused(run("all", 2.16e9, **changes)))

    def test_each_kind_keeps_its_median(self):
        runs = [run("all", rate) for rate in (2.16e9, 2.15e9, 2.17e9)]
        runs += [run("one", rate) for rate in (2.0e8, 2.02e8, 1.99e8, 2.01e8, 1.98e8)]
        self.assertEqual(tool().reference(runs), {"all": 2.16e9, "one": 2.0e8})

    def test_what_it_writes_scores_the_median_a_thousand_and_keeps_other_tables(self):
        measure = tool()
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "cpu_bench.json"
            path.write_text(json.dumps({"tables": {"e4fde39f": {"all": 1.8e9}}}))
            runs = [run("all", rate) for rate in (2.16e9, 2.15e9, 2.17e9)]
            runs += [run("one", rate) for rate in (2.0e8, 2.02e8, 1.99e8)]
            measure.write(path, runs, {"machine": "AMD Ryzen 7 5800X3D"})
            kept = json.loads(path.read_text())
            self.assertEqual(kept["tables"]["e4fde39f"], {"all": 1.8e9})
            self.assertEqual(kept["measured"]["efdf8818"]["runs"]["all"][0]["ghz"], 4.34)
            with mock.patch.object(cputest, "REFERENCE", path):
                self.assertEqual(cputest.score(run("all", 2.16e9)), 1000.0)
                self.assertEqual(cputest.score(run("one", 2.0e8 * 1.1)), 1100.0)
                self.assertEqual(cputest.score(run("all", 1.8e9, table="e4fde39f")), 1000.0)
                self.assertIsNone(cputest.score(run("all", 2.16e9, table="00000000")))

    def test_a_new_engine_s_is_kept_beside_the_one_before(self):
        """Each engine's results keep being scored by their own reference,
        and the newest is the last."""
        measure = tool()
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "cpu_bench.json"
            measure.write(path, [run("all", 2.0e9)], {"machine": "AMD Ryzen 7 5800X3D"})
            measure.write(path, [run("all", 2.2e9, engine_version=2)],
                          {"machine": "AMD Ryzen 7 5800X3D"})
            with mock.patch.object(cputest, "REFERENCE", path):
                self.assertEqual(cputest.score(run("all", 2.0e9)), 1000.0)
                self.assertEqual(cputest.score(run("all", 2.0e9, engine_version=1)), 1000.0)
                self.assertEqual(cputest.score(run("all", 2.2e9, engine_version=2)), 1000.0)
                self.assertIsNone(cputest.score(run("all", 2.2e9, engine_version=3)))
                newest = cputest.reference_scales()[-1]
                self.assertEqual(newest, run("all", 1.0, engine_version=2).scale)
                self.assertEqual(cputest.reference_machine(newest), "AMD Ryzen 7 5800X3D")

    def test_runs_of_two_scales_arent_one_reference(self):
        for other in ({"table": "e4fde39f"}, {"engine_version": 2}):
            with self.subTest(**other), tempfile.TemporaryDirectory() as folder:
                path = pathlib.Path(folder) / "cpu_bench.json"
                with self.assertRaises(ValueError):
                    tool().write(path, [run("all", 2.16e9), run("all", 2.16e9, **other)], {})
                self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
