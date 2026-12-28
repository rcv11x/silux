"""How the CI shares the suite out: every job in parts that run every test
once between them, shared out by what each test took (the normal pair in
four, the compat ones in two); the width tests with the normal pair only;
and the three that measure, once per pair (`tests/reparto.py`)."""

import pathlib
import re
import subprocess
import sys
import unittest

from tests import reparto

ROOT = pathlib.Path(__file__).resolve().parent.parent
FLOW = (ROOT / ".github" / "workflows" / "appimage.yml").read_text()


class TestTheParts(unittest.TestCase):
    NODES = [f"tests/test_{n % 7}.py::Test{n % 5}::test_{n}" for n in range(101)]

    def test_two_halves_run_every_test_once(self):
        first, second = (reparto.part_of(self.NODES, f"{n}/2") for n in (1, 2))
        self.assertEqual(first | second, set(self.NODES))
        self.assertFalse(first & second)
        self.assertLessEqual(abs(len(first) - len(second)), 1)

    def test_four_quarters_run_every_test_once(self):
        quarters = [reparto.part_of(self.NODES, f"{n}/4") for n in range(1, 5)]
        self.assertEqual(set().union(*quarters), set(self.NODES))
        self.assertEqual(sum(len(q) for q in quarters), len(self.NODES))

    def test_whole_is_everything(self):
        self.assertEqual(reparto.part_of(self.NODES, "1/1"), set(self.NODES))

    def test_the_same_whatever_the_order(self):
        self.assertEqual(reparto.part_of(self.NODES, "2/2"),
                         reparto.part_of(list(reversed(self.NODES)), "2/2"))

    def test_no_such_part(self):
        for spec in ("0/2", "3/2"):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                reparto.part_of(self.NODES, spec)


class TestThePartsByTime(unittest.TestCase):
    """By name, the slower half took up to 2.2 times the other: a few long
    tests fell on the same side."""

    NODES = [f"tests/test_{n % 7}.py::Test{n % 5}::test_{n}" for n in range(101)]
    # Ten long tests, all on the even side by name, and the rest quick.
    SECONDS = {node: (60.0 if n % 2 == 0 and n < 20 else 0.5) for n, node in enumerate(NODES)}

    def _halves(self, seconds):
        return [reparto.part_of(self.NODES, f"{n}/2", seconds) for n in (1, 2)]

    def _time(self, part):
        return sum(self.SECONDS[node] for node in part)

    def test_the_halves_last_about_the_same(self):
        first, second = self._halves(self.SECONDS)
        self.assertEqual(first | second, set(self.NODES))
        self.assertFalse(first & second)
        self.assertLessEqual(abs(self._time(first) - self._time(second)), 1.0)
        # By name the same ten would fall on one side.
        by_name = self._halves(None)
        self.assertGreater(abs(self._time(by_name[0]) - self._time(by_name[1])), 100)

    def test_the_same_whatever_the_order(self):
        self.assertEqual(reparto.part_of(self.NODES, "2/2", self.SECONDS),
                         reparto.part_of(list(reversed(self.NODES)), "2/2", self.SECONDS))

    def test_a_test_it_does_not_know_still_runs_once(self):
        known = {node: s for node, s in self.SECONDS.items() if not node.endswith("_3")}
        first, second = self._halves(known)
        self.assertEqual(first | second, set(self.NODES))
        self.assertFalse(first & second)

    def test_the_table_is_the_suite_s(self):
        table = reparto.durations()
        self.assertGreater(len(table), 500)
        self.assertTrue(all(isinstance(s, (int, float)) and s > 0 for s in table.values()))
        self.assertTrue(all(node.startswith("tests/") for node in table))
        # The longest of the suite are in it.
        self.assertTrue(any(reparto.is_width_test(node) for node in table))

    def test_pytest_keeps_a_half_and_the_halves_make_the_whole(self):
        """Through pytest, as the CI runs it: the part is taken from what
        `-m` leaves, and the two halves are the whole."""
        def collected(*extra):
            out = subprocess.run(
                [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider",
                 "-m", "not a_solas", *extra, "tests/test_reparto_ci.py"],
                capture_output=True, text=True, cwd=ROOT, check=True).stdout
            return {line for line in out.splitlines() if "::" in line}

        whole = collected()
        first, second = collected("--parte", "1/2"), collected("--parte", "2/2")
        self.assertTrue(first and second)
        self.assertEqual(first | second, whole)
        self.assertFalse(first & second)
        quarters = [collected("--parte", f"{n}/4") for n in range(1, 5)]
        self.assertTrue(all(quarters))
        self.assertEqual(set().union(*quarters), whole)
        self.assertEqual(sum(len(q) for q in quarters), len(whole))

    def test_the_part_is_taken_after_the_marks(self):
        # Marked first, since `-m` reads the marks; the part last, from what
        # `-m` left: the compat jobs leave the width tests out.
        from tests import conftest

        self.assertTrue(conftest.pytest_collection_modifyitems.pytest_impl.get("tryfirst"))
        self.assertTrue(conftest._Parts.pytest_collection_modifyitems.pytest_impl.get("trylast"))


class TestTheWidthTests(unittest.TestCase):
    def test_the_classes_it_names_exist(self):
        # Renamed, they would run everywhere again without anyone noticing.
        from tests import test_anchura
        for name in reparto.WIDTH_CLASSES:
            with self.subTest(name=name):
                self.assertTrue(hasattr(test_anchura, name))
                self.assertTrue(reparto.is_width_test(f"tests/test_anchura.py::{name}::test_x"))
        self.assertFalse(reparto.is_width_test("tests/test_anchura.py::TestAWordInABigTile::test_x"))


class TestTheWorkflow(unittest.TestCase):
    def test_every_job_in_parts(self):
        # Whole, a compat job was the longest road, past half an hour; in
        # halves, the normal pair's took 35 minutes and the compat's 19.
        parts = re.findall(r'paquete: (\w+)\n\s+python: "[\d.]+"\n\s+modulo: (\w+)\n\s+parte: "([\d/]+)"',
                           FLOW)
        jobs: dict = {}
        for package, module, part in parts:
            jobs.setdefault((package, module), []).append(part)
        self.assertEqual(jobs, {("normal", "con"): ["1/4", "2/4", "3/4", "4/4"],
                                ("compat", "con"): ["1/2", "2/2"],
                                ("compat", "sin"): ["1/2", "2/2"]})

    def test_ruff_and_mypy_once_in_the_normal_pair(self):
        for step in ("- name: Comprobar el código con ruff", "- name: mypy (informativo)"):
            with self.subTest(step=step):
                start = FLOW.index(step)
                self.assertIn("if: matrix.paquete == 'normal' && startsWith(matrix.parte, '1/')",
                              FLOW[start:FLOW.index("run:", start)])

    def _job(self, name):
        start = FLOW.index(f"\n  {name}:\n")
        following = re.search(r"\n  [\w-]+:\n", FLOW[start + 1:])
        return FLOW[start:start + 1 + following.start()] if following else FLOW[start:]

    def test_the_build_beside_the_tests_and_the_artifact_after_both(self):
        self.assertNotIn("needs:", self._job("build"))
        self.assertIn("name: built", self._job("build"))
        self.assertNotIn("name: appimages", self._job("build"))
        handed_out = self._job("appimages")
        self.assertIn("needs: [rust, tests, build, updates, arm, arm-opens, arm-runs]", handed_out)
        self.assertIn("name: appimages", handed_out)
        self.assertIn("sha256sum -c SHA256SUMS", handed_out)

    def test_the_log_says_the_runner_and_the_longest_tests(self):
        self.assertIn("run: lscpu", self._job("tests"))
        self.assertIn("--durations=30", self._job("tests"))

    def test_compat_leaves_the_width_tests_out_and_both_steal_work(self):
        step = FLOW[FLOW.index("- name: Pasar los tests"):FLOW.index("build:")]
        self.assertIn('marcas="not a_solas and not anchura"', step)
        self.assertIn('--parte "${{ matrix.parte }}"', step)
        self.assertIn("--dist worksteal", step)
        # The three that measure: in the first part only, or they would run
        # more than once for the same pair.
        self.assertIn('case "${{ matrix.parte }}" in 1/*) python -m pytest -q -m a_solas ;; esac', step)

    def test_pip_keeps_its_cache(self):
        self.assertIn("cache: pip", FLOW)


if __name__ == "__main__":
    unittest.main()
