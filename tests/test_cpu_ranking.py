"""The comparison table of the processor test: what it sets beside this
machine's result, and what `tools/add_cpu_result.py` lets into it from a
full report."""

import dataclasses
import importlib.util
import json
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import annex, cpu_ranking, cputest, render, report
from silux.i18n import _
from tests.test_equipos import EQUIPOS

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("add_cpu_result",
                                               ROOT / "tools" / "add_cpu_result.py")
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

TABLE = cputest.reference_scales()[0]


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
        rows = cpu_ranking.rows(FIVE + [entry("Other", 640.0)], "all", TABLE, ("Mine", 750.0))
        self.assertEqual([row.score for row in rows], [900, 800, 750, 700, 640, 600, 500])
        mine = [row for row in rows if row.mine]
        self.assertEqual(mine, [cpu_ranking.Row("Mine", 750.0, 0, True)])

    def test_this_machines_processor_in_the_table_is_its_row(self):
        """Two 5800X3D showed, 987 and 985 (December 2026): the table's
        figure for the processor and this machine's own. One row, this
        machine's, with the table's median and count beside it."""
        tests = FIVE + [entry("Mine", 640.0), entry("Mine", 660.0)]
        rows = cpu_ranking.rows(tests, "all", TABLE, ("Mine", 750.0), mine_day="2026-12-09")
        mine = [row for row in rows if row.brand == "Mine"]
        self.assertEqual(mine, [cpu_ranking.Row("Mine", 750.0, 0, True, False, 650.0, 2)])
        self.assertEqual(len(rows), 6)

    def test_the_same_processor_written_another_way_is_the_same_row(self):
        tests = FIVE + [entry("11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz", 281.0)]
        rows = cpu_ranking.rows(tests, "all", TABLE,
                                ("Intel(R) Core(TM) i5-1135G7 CPU @ 2.40GHz", 290.0))
        i5 = [row for row in rows if "1135G7" in row.brand]
        self.assertEqual([(row.mine, row.score, row.table_score) for row in i5],
                         [(True, 290.0, 281.0)])

    def test_two_of_a_processor_are_not_one(self):
        """A server's two Xeons gave their figure as one's: the table's median
        for that processor, and each beside the other as the same."""
        two = dataclasses.replace(entry("CPU 0", 990.0), processors=2)
        rows = cpu_ranking.rows(FIVE + [two], "all", TABLE)
        self.assertEqual([(row.processors, row.score) for row in rows if row.brand == "CPU 0"],
                         [(2, 990.0), (1, 500.0)])
        mine = [row for row in cpu_ranking.rows(FIVE + [two], "all", TABLE, ("CPU 0", 995.0),
                                                mine_processors=2) if row.brand == "CPU 0"]
        self.assertEqual([(row.processors, row.score, row.table_score) for row in mine],
                         [(2, 995.0, 990.0), (1, 500.0, None)])

    def test_with_one_thread_they_are(self):
        one = [dataclasses.replace(e, threads="one") for e in FIVE]
        two = dataclasses.replace(one[0], score=520.0, processors=2)
        rows = cpu_ranking.rows(one + [two], "one", TABLE)
        self.assertEqual([row.score for row in rows if row.brand == "CPU 0"], [510.0])

    def test_a_laptops_processor_says_so(self):
        laptop = dataclasses.replace(FIVE[1], laptop=True)
        rows = cpu_ranking.rows([FIVE[0], laptop, *FIVE[2:]], "all", TABLE)
        self.assertEqual({row.brand: row.laptop for row in rows},
                         {"CPU 0": False, "CPU 1": True, "CPU 2": False, "CPU 3": False,
                          "CPU 4": False})

    def test_one_held_down_by_the_heat_says_so(self):
        """It is ranked all the same; half its tests or more, for a figure
        that is the median of several. A clock that dropped isn't always the
        heat's doing."""
        for tests, braked in (((("throttled",),), True), ((("firmware",),), True),
                              ((("hot", "clock_dropped"),), False), (((),), False),
                              ((("throttled",), ()), True), ((("throttled",), (), ()), False)):
            with self.subTest(tests):
                mine = [dataclasses.replace(FIVE[1], warnings=warnings) for warnings in tests]
                rows = cpu_ranking.rows([FIVE[0], *mine, *FIVE[2:]], "all", TABLE)
                self.assertEqual({row.brand for row in rows if row.braked},
                                 {"CPU 1"} if braked else set())
        rows = cpu_ranking.rows(FIVE, "all", TABLE, ("Mine", 90.0), None, True)
        self.assertEqual([row.brand for row in rows if row.braked], ["Mine"])

    def test_this_machines_test_in_the_table_is_one_row(self):
        """An i5-10400 showed twice at 505 (December 2026): its own result,
        and the table's entry that came from its report, the same test. The
        same brand, day and figure as written are that test, and the table
        has nothing else of it; another day's test of the same processor is
        the table's figure beside this machine's."""
        mine = ("CPU 2", 700.4)
        rows = cpu_ranking.rows(FIVE, "all", TABLE, mine, mine_day="2026-12-06")
        self.assertEqual([(row.brand, row.mine, row.table_score) for row in rows
                          if row.brand == "CPU 2"], [("CPU 2", True, None)])
        self.assertEqual(len(rows), 5)
        another_day = cpu_ranking.rows(FIVE, "all", TABLE, mine, mine_day="2026-12-09")
        self.assertEqual([(row.mine, row.table_score, row.table_tests) for row in another_day
                          if row.brand == "CPU 2"], [(True, 700.0, 1)])

    def test_and_with_the_shipped_table(self):
        rows = cpu_ranking.rows(cpu_ranking.load(), "all", TABLE,
                                ("Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz", 505.2),
                                mine_day="2026-12-09")
        self.assertEqual([row.mine for row in rows if "i5-10400" in row.brand], [True])

    def test_a_processor_is_the_median_of_its_tests(self):
        tests = FIVE + [entry("CPU 0", 560.0), entry("CPU 0", 900.0)]
        row = next(row for row in cpu_ranking.rows(tests, "all", TABLE) if row.brand == "CPU 0")
        self.assertEqual((row.score, row.tests), (560.0, 3))

    def test_only_its_threads_and_the_reference_s_table(self):
        mixed = FIVE[:4] + [entry("One", 100.0, threads="one"), entry("Old", 100.0, table="0ld")]
        self.assertEqual(cpu_ranking.rows(mixed, "all", TABLE), [])
        self.assertEqual(cpu_ranking.rows(FIVE, "all", None), [])

    def test_only_its_engine_s(self):
        second = [dataclasses.replace(test, engine_version=2) for test in FIVE]
        self.assertEqual(cpu_ranking.rows(FIVE[:4] + second[4:], "all", TABLE), [])
        self.assertEqual(len(cpu_ranking.rows(FIVE + second, "all", TABLE)), 5)
        rows = cpu_ranking.rows(FIVE + second, "all", cputest.scale_of(TABLE, 2))
        self.assertEqual([row.tests for row in rows], [1] * 5)

    def test_a_new_engine_doesnt_empty_the_comparison(self):
        """Until enough people send theirs, the newest scale with enough
        processors is the one that shows."""
        second = cputest.scale_of(TABLE, 2)
        theirs = [dataclasses.replace(test, engine_version=2) for test in FIVE]
        with mock.patch.object(cpu_ranking, "reference_scales", return_value=(TABLE, second)):
            for entries, shown in ((FIVE, TABLE), (FIVE + theirs[:4], TABLE),
                                   (FIVE + theirs, second), ([], second)):
                with self.subTest(entries=len(entries)):
                    self.assertEqual(cpu_ranking.default_scale(entries, "all"), shown)
        with mock.patch.object(cpu_ranking, "reference_scales", return_value=()):
            self.assertIsNone(cpu_ranking.default_scale(FIVE, "all"))

    def test_the_table_comes_back_as_it_was_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "table.json"
            cpu_ranking.save(FIVE, path)
            self.assertEqual(sorted(cpu_ranking.load(path), key=lambda e: e.score), FIVE)
            second = [dataclasses.replace(test, engine_version=2) for test in FIVE]
            cpu_ranking.save(second, path)
            self.assertEqual(sorted(cpu_ranking.load(path), key=lambda e: e.score), second)
            path.write_text(json.dumps({"format": 99, "entries": []}))
            self.assertEqual(cpu_ranking.load(path), [])
            path.write_text("{")
            self.assertEqual(cpu_ranking.load(path), [])
        self.assertEqual(cpu_ranking.load(pathlib.Path(folder) / "gone.json"), [])

    def test_the_shipped_table_is_against_the_reference_s_scene(self):
        entries = cpu_ranking.load()
        self.assertTrue(entries)
        self.assertEqual({e.scale for e in entries} - set(cputest.reference_scales()), set())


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

    def report(self, result=None, with_annex=True, dump="5800x3d") -> str:
        cputest.save_history([result or self.result])
        text = "# Informe\n" + report.cpu_test()
        if with_annex:
            text += f"\n```\n{annex.to_text(EQUIPOS / dump)}```\n"
        return text

    def test_it_goes_in_with_how_many_processors_the_annex_has(self):
        self.assertEqual(tool.entries(self.report())[0][0].processors, 1)
        xeons = dataclasses.replace(self.result, brand="Intel(R) Xeon(R) CPU E5-2640 0 @ 2.50GHz")
        text = self.report(xeons, dump="xeon-e5-2640-x2")
        found, refused = tool.entries(text)
        self.assertEqual((refused, found[0].processors), ([], 2))
        # Two that aren't alike are no processor's result.
        other = text.replace("E5-2640 0 @ 2.50GHz\n", "E5-2650 0 @ 2.00GHz\n", 5)
        found, refused = tool.entries(other)
        self.assertEqual(found, [])
        self.assertIn("aren't alike", refused[0])

    def test_the_table_keeps_the_number_only_where_there_are_several(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "table.json"
            entries = [entry("CPU 0", 500.0), dataclasses.replace(entry("CPU 0", 990.0), processors=2)]
            cpu_ranking.save(entries, path)
            self.assertEqual(path.read_text().count('"processors"'), 1)
            self.assertEqual(cpu_ranking.load(path), entries)

    def test_it_says_whether_it_is_a_laptop_by_its_chassis(self):
        """The author asked for laptops marked in the comparison (December
        2026): the annex's DMI chassis says it, a desktop's 3 and a T14's
        10 (SMBIOS 3.x, type 3)."""
        found, _refused = tool.entries(self.report())
        self.assertIs(found[0].laptop, False)
        t14 = dataclasses.replace(self.result, brand="11th Gen Intel(R) Core(TM) i5-1135G7 "
                                                     "@ 2.40GHz")
        found, refused = tool.entries(self.report(t14, dump="i5-1135g7"))
        self.assertEqual(refused, [])
        self.assertIs(found[0].laptop, True)

    def test_the_shipped_table_says_it_where_its_report_did(self):
        laptops = {e.brand: e.laptop for e in cpu_ranking.load()}
        self.assertIs(laptops["11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz"], True)
        self.assertIs(laptops["Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz"], False)

    def test_a_clean_standard_test_goes_in(self):
        found, refused = tool.entries(self.report())
        self.assertEqual(refused, [])
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0].brand, found[0].threads, found[0].table, found[0].version),
                         ("AMD Ryzen 7 5800X3D 8-Core Processor", "all", TABLE, "2026.12.5"))
        self.assertAlmostEqual(found[0].score, 987, delta=0.5)

    def test_it_goes_in_with_its_engine_s_version(self):
        from silux.i18n import _

        row = _("report.cputest.row.engine")
        clean = self.report(dataclasses.replace(self.result, engine_version=1))
        self.assertIn(f"| {row} | 1 |", clean)
        self.assertEqual(tool.entries(clean)[0][0].engine_version, 1)
        # A report from before there were versions has no such row.
        before = clean.replace(f"| {row} | 1 |\n", "")
        self.assertNotIn(row, before)
        self.assertEqual(tool.entries(before)[0][0].engine_version, cputest.FIRST_ENGINE)
        # An engine the reference wasn't measured with, or a cell that says
        # none, stays out.
        for said in ("999", "—", "one"):
            with self.subTest(said=said):
                found, refused = tool.entries(clean.replace(f"| {row} | 1 |", f"| {row} | {said} |"))
                self.assertEqual(found, [])
                self.assertIn("engine", refused[0])
        # Measured by a Silux that says its engine, in a report that doesn't:
        # written after going back to an older one.
        self.assertIsNotNone(tool.updates.version_order(tool.LAST_WITHOUT_ENGINE))
        for measured_by, goes_in in ((tool.LAST_WITHOUT_ENGINE, True), ("2026.12.17.1", False),
                                     ("2027.1.4", False)):
            with self.subTest(measured_by=measured_by):
                later = before.replace("| 2026.12.5 |", f"| {measured_by} |")
                self.assertIn(measured_by, later)
                found, refused = tool.entries(later)
                self.assertEqual(bool(found), goes_in, refused)

    def test_it_goes_in_with_what_silux_took(self):
        for share in (None, 0.3, 4.7):
            with self.subTest(share=share):
                found, refused = tool.entries(self.report(
                    dataclasses.replace(self.result, silux_pct=share)))
                self.assertEqual(refused, [])
                self.assertEqual(found[0].silux_pct, share)
                with tempfile.TemporaryDirectory() as folder:
                    path = pathlib.Path(folder) / "table.json"
                    cpu_ranking.save(found, path)
                    self.assertEqual(cpu_ranking.load(path), found)

    def test_without_its_annex_it_isnt_a_full_report(self):
        found, refused = tool.entries(self.report(with_annex=False))
        self.assertEqual(found, [])
        self.assertIn("annex", refused[0])

    # A test for each warning there is, and whether it goes in: decided by
    # the author on 17 December 2026, one by one.
    WARNED = {
        "hot": ({"temperature_peak_c": 95.2, "temperature_high_c": 95.0}, True),
        "clock_dropped": ({"clock_curve": (4400.0,) * 60 + (4000.0,) * 240}, True),
        "throttled": ({"throttled": True}, True),
        "saving": ({"platform_profile": "low-power"}, False),
        "turbo_off": ({"turbo": False}, False),
        "battery": ({"on_battery": True}, False),
        "virtual": ({"virtual": "KVM"}, False),
        "limited": ({"cpus_allowed": 4}, False),
        "busy": ({"background_pct": 12.0}, False),
        # As those two, until the author says: the heat is what the machine
        # has every day, and a poor charger isn't its processor.
        "firmware": ({"firmware_brakes": ("capped", "hot")}, True),
        "undervoltage": ({"firmware_brakes": ("capped", "undervoltage")}, False),
    }

    def test_every_warning_means_the_same_in_the_window_and_in_the_tool(self):
        # A new warning nobody decided about fails here.
        self.assertEqual(set(self.WARNED), set(render.CPU_TEST_AFTER))
        for code, (changed, goes_in) in self.WARNED.items():
            with self.subTest(code=code):
                result = dataclasses.replace(self.result, **changed)
                self.assertEqual(cputest.warnings_after(result), (code,))
                self.assertIs(cputest.comparable(result), goes_in)
                found, refused = tool.entries(self.report(result))
                self.assertIs(bool(found), goes_in, refused)
                if goes_in:
                    self.assertEqual(found[0].warnings, (code,))
                    self.assertEqual(render.cpu_test_unranked(result), "")
                else:
                    # Why, and what to do, with words of its own.
                    said = _(render.CPU_TEST_UNRANKED[code]).split("{")[0]
                    self.assertIn(said, render.cpu_test_unranked(result))

    def test_what_it_went_in_with_stays_in_the_table(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "table.json"
            hot = dataclasses.replace(FIVE[0], warnings=("hot",))
            cpu_ranking.save([hot], path)
            self.assertEqual(cpu_ranking.load(path), [hot])

    def test_a_report_without_its_warnings_is_refused(self):
        row = _("report.cputest.row.warnings")
        text = "\n".join(line for line in self.report().splitlines()
                         if not line.startswith(f"| {row} |"))
        found, refused = tool.entries(text)
        self.assertEqual(found, [])
        self.assertIn("no row of warnings", refused[0])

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

    def test_only_tests_made_at_rest(self):
        """Other programs past 3 % of the machine keep it out, under the
        10 % that warns: a few points of the score, against processors a
        few points apart. What they took goes in the table with it."""
        from silux.i18n import _

        clean = self.report()
        found, refused = tool.entries(clean)
        self.assertEqual(found[0].background_pct, 0.9)
        # A report up to 2026.12.7 set tests up to 10 % in it, under its own
        # name for the row.
        row = _("report.cputest.row.background")
        self.assertIn(f"| {row} | 0.9 % ·", clean)
        for share, goes_in in ((2.9, True), (3.0, True), (3.4, False), (7.0, False)):
            with self.subTest(share=share):
                old = clean.replace(f"| {row} | 0.9 % ·",
                                    f"| Carga de fondo (media · pico) | {share} % ·")
                found, refused = tool.entries(old)
                self.assertEqual(bool(found), goes_in, refused)
                if not goes_in:
                    self.assertIn("other programs", refused[0])
        found, refused = tool.entries(clean.replace(f"| {row} | 0.9 % ·", f"| {row} | — ·"))
        self.assertEqual(found, [])
        self.assertIn("other programs", refused[0])

    def test_the_shipped_table_was_measured_at_rest(self):
        for entry_ in cpu_ranking.load():
            with self.subTest(entry=entry_.brand):
                self.assertIsNotNone(entry_.background_pct)
                self.assertLessEqual(entry_.background_pct, cputest.RANKED_BUSY_PCT)


class TestAtRestOrNot(unittest.TestCase):
    """Whether a test is set beside other machines', and the window says
    why not and what to do."""

    def result(self, share):
        return cputest.Result(timestamp=1.0, rate=1.0, seconds_asked=cputest.STANDARD_S,
                              threads_asked="all", logical=16, cpus_allowed=16,
                              background_pct=share, background_peak_pct=9.0,
                              table=TABLE)

    def test_the_line(self):
        self.assertEqual(cputest.RANKED_BUSY_PCT, 3.0)
        self.assertEqual(cputest.unranked(self.result(2.0)), ())
        self.assertEqual(cputest.unranked(self.result(6.0)), ("busy",))
        self.assertEqual(cputest.unranked(self.result(None)), ("others_unknown",))

    def test_why_and_what_to_do(self):
        from silux import render
        from silux.i18n import _

        said = render.cpu_test_unranked(self.result(6.0))
        self.assertTrue(said.startswith(_("cputest.unranked").split("{")[0]), said)
        self.assertIn("6 %", said)
        self.assertIn("3 %", said)
        self.assertIn("Discord", said)
        self.assertIn(_("cputest.unranked.others_unknown"),
                      render.cpu_test_unranked(self.result(None)))
        self.assertEqual(render.cpu_test_unranked(self.result(2.0)), "")

    def test_the_result_says_what_others_took(self):
        from silux import render
        from silux.i18n import _

        held = render.cpu_test_held(self.result(2.0))
        self.assertIn(_("cputest.others").format(mean="2 %", peak="9 %"), held)
        # And what Silux itself took, where it is enough to be seen.
        for share, said in ((4.7, "5 %"), (1.0, "1 %"), (0.3, None), (None, None)):
            with self.subTest(share=share):
                held = render.cpu_test_held(dataclasses.replace(self.result(2.0),
                                                                silux_pct=share))
                if said is None:
                    self.assertNotIn("Silux", held)
                else:
                    self.assertTrue(held.endswith(_("cputest.silux").format(pct=said)), held)

    def test_the_report_says_it_too(self):
        from silux.i18n import _

        self.addCleanup(cputest.clear_history)
        for share, said in ((4.7, "4.7 %"), (0.3, "0.3 %"), (None, "—")):
            with self.subTest(share=share):
                cputest.save_history([dataclasses.replace(
                    self.result(2.0), rays_per_s=1.0, silux_pct=share)])
                self.assertIn(f"| {_('report.cputest.row.own')} | {said} |", report.cpu_test())


if __name__ == "__main__":
    unittest.main()
