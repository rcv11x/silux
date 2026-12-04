"""The comparison table of the processor test: what it sets beside this
machine's result, and what `tools/add_cpu_result.py` lets into it from a
full report."""

import dataclasses
import importlib.util
import json
import pathlib
import tempfile
import unittest

from silux import annex, cpu_ranking, cputest, report
from tests.test_equipos import EQUIPOS

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("add_cpu_result",
                                               ROOT / "tools" / "add_cpu_result.py")
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

TABLE = cputest.reference_tables()[0]


def entry(brand: str, score: float, threads: str = "all", table: str = TABLE):
    return cpu_ranking.Entry(brand=brand, threads=threads, score=score, rays_per_s=score * 5e4,
                             table=table, version="2026.12.6", day="2026-12-06")


FIVE = [entry(f"CPU {n}", 500.0 + 100 * n) for n in range(5)]


class TestTheRows(unittest.TestCase):
    def test_nothing_below_five_processors(self):
        self.assertEqual(cpu_ranking.rows(FIVE[:4], "all", TABLE, ("Mine", 700.0)), [])
        # Four processors tested twice are still four.
        self.assertEqual(cpu_ranking.rows(FIVE[:4] * 2, "all", TABLE), [])
        self.assertEqual(len(cpu_ranking.rows(FIVE, "all", TABLE)), 5)

    def test_highest_first_with_this_machine_as_a_row_of_its_own(self):
        rows = cpu_ranking.rows(FIVE + [entry("Mine", 640.0)], "all", TABLE, ("Mine", 750.0))
        self.assertEqual([row.score for row in rows], [900, 800, 750, 700, 640, 600, 500])
        mine = [row for row in rows if row.mine]
        self.assertEqual(mine, [cpu_ranking.Row("Mine", 750.0, 0, True)])

    def test_a_processor_is_the_median_of_its_tests(self):
        tests = FIVE + [entry("CPU 0", 560.0), entry("CPU 0", 900.0)]
        row = next(row for row in cpu_ranking.rows(tests, "all", TABLE) if row.brand == "CPU 0")
        self.assertEqual((row.score, row.tests), (560.0, 3))

    def test_only_its_threads_and_the_reference_s_table(self):
        mixed = FIVE[:4] + [entry("One", 100.0, threads="one"), entry("Old", 100.0, table="0ld")]
        self.assertEqual(cpu_ranking.rows(mixed, "all", TABLE), [])
        self.assertEqual(cpu_ranking.rows(FIVE, "all", None), [])

    def test_the_table_comes_back_as_it_was_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "table.json"
            cpu_ranking.save(FIVE, path)
            self.assertEqual(sorted(cpu_ranking.load(path), key=lambda e: e.score), FIVE)
            path.write_text(json.dumps({"format": 99, "entries": []}))
            self.assertEqual(cpu_ranking.load(path), [])
            path.write_text("{")
            self.assertEqual(cpu_ranking.load(path), [])
        self.assertEqual(cpu_ranking.load(pathlib.Path(folder) / "gone.json"), [])

    def test_the_shipped_table_is_against_the_reference_s_scene(self):
        entries = cpu_ranking.load()
        self.assertTrue(entries)
        self.assertEqual({e.table for e in entries} - set(cputest.reference_tables()), set())


def _reference_rays() -> float:
    runs = json.loads(cputest.REFERENCE.read_text())["measured"][TABLE]["runs"]["all"]
    return sum(run["rays_per_s"] for run in runs) / len(runs)


class TestAddingAReport(unittest.TestCase):
    """A full report of the 5800X3D's dump with a standard test in it."""

    def setUp(self):
        cputest.clear_history()
        self.addCleanup(cputest.clear_history)
        rate = json.loads(cputest.REFERENCE.read_text())["tables"][TABLE]["all"]
        self.result = cputest.Result(
            timestamp=1764855900.0, threads_asked="all", seconds_asked=cputest.STANDARD_S,
            rate=0.987 * rate, rays_per_s=0.987 * _reference_rays(), table=TABLE,
            brand="AMD Ryzen 7 5800X3D 8-Core Processor", version="2026.12.5", logical=16,
            cpus_allowed=16, background_pct=0.9)

    def report(self, result=None, with_annex=True) -> str:
        cputest.save_history([result or self.result])
        text = "# Informe\n" + report._cpu_test()
        if with_annex:
            text += f"\n```\n{annex.to_text(EQUIPOS / '5800x3d')}```\n"
        return text

    def test_a_clean_standard_test_goes_in(self):
        found, refused = tool.entries(self.report())
        self.assertEqual(refused, [])
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0].brand, found[0].threads, found[0].table, found[0].version),
                         ("AMD Ryzen 7 5800X3D 8-Core Processor", "all", TABLE, "2026.12.5"))
        self.assertAlmostEqual(found[0].score, 987, delta=0.5)

    def test_without_its_annex_it_isnt_a_full_report(self):
        found, refused = tool.entries(self.report(with_annex=False))
        self.assertEqual(found, [])
        self.assertIn("annex", refused[0])

    def test_a_warning_keeps_it_out(self):
        busy = dataclasses.replace(self.result, background_pct=25.0)
        found, refused = tool.entries(self.report(busy))
        self.assertEqual(found, [])
        self.assertIn("busy", refused[0])

    def test_another_processor_than_the_annex_s_keeps_it_out(self):
        other = dataclasses.replace(self.result, brand="Intel(R) Core(TM) i9-14900K")
        found, refused = tool.entries(self.report(other))
        self.assertEqual(found, [])
        self.assertIn("isn't the processor in the annex", refused[0])

    def test_a_score_its_rays_dont_give_keeps_it_out(self):
        inflated = dataclasses.replace(self.result, rate=self.result.rate * 1.2)
        found, refused = tool.entries(self.report(inflated))
        self.assertEqual(found, [])
        self.assertIn("doesn't match its rays", refused[0])


if __name__ == "__main__":
    unittest.main()
