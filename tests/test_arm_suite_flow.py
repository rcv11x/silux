"""What the ARM suite's flow repeats, and what it compares the dumps with.

The tests that fail on ARM run again on four machines. With none, nothing has
to: a list with one empty line in it was a list, and pytest given no test
runs them all, an hour on each machine.
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
WHAT_FAILED = ROOT / ".github" / "arm" / "what_failed.py"
FLOWS = ROOT / ".github" / "workflows"


def listed(*failed: str) -> str:
    """What `--tests` writes for a run of two parts, the second with these."""
    with tempfile.TemporaryDirectory() as tmp:
        for part, tests in ((1, ()), (2, failed)):
            folder = pathlib.Path(tmp) / f"failed-suite-{part}"
            folder.mkdir()
            (folder / "together.jsonl").write_text(
                "".join(json.dumps({"test": test, "when": "call", "why": "E"}) + "\n" for test in tests))
        done = subprocess.run([sys.executable, str(WHAT_FAILED), "--tests", tmp],
                              capture_output=True, text=True, check=True)
    return done.stdout


class TestWhatRunsAgain(unittest.TestCase):
    def test_nothing_when_nothing_failed(self):
        self.assertEqual(listed(), "")

    def test_each_that_failed_once(self):
        self.assertEqual(listed("tests/test_b.py::B::test_b", "tests/test_a.py::A::test_a",
                                "tests/test_b.py::B::test_b"),
                         "tests/test_a.py::A::test_a\ntests/test_b.py::B::test_b\n")

    def test_the_flow_asks_whether_the_list_is_empty(self):
        flow = (FLOWS / "arm-suite.yml").read_text(encoding="utf-8")
        self.assertIn("elif [ -s tests.txt ]; then", flow)


class TestItEndsRed(unittest.TestCase):
    """It was always green, and fourteen failures of a new dump went unseen."""

    def _step(self) -> str:
        """The flow's own commands of its last step."""
        flow = (FLOWS / "arm-suite.yml").read_text(encoding="utf-8")
        said = flow.partition("- name: Nothing fails on ARM\n        run: |\n")[2]
        return "\n".join(line[10:] for line in said.splitlines())

    def _ends(self, message: str, runs: dict[str, list[dict]]) -> int:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / ".github" / "arm").mkdir(parents=True)
            shutil.copy(WHAT_FAILED, root / ".github" / "arm")
            for run, rows in runs.items():
                (root / "failures" / run).mkdir(parents=True)
                (root / "failures" / run / "x.jsonl").write_text(
                    "".join(json.dumps(row) + "\n" for row in rows))
            return subprocess.run(["bash", "-e", "-c", self._step()], cwd=root, capture_output=True,
                                  env={**os.environ, "MESSAGE": message}).returncode

    def test_if_any_failed_and_only_then(self):
        failure = {"test": "tests/test_a.py::A::test_a", "when": "call", "why": "E"}
        skipped = {"test": "tests/test_b.py::B::test_b", "when": "call", "skipped": "x86's"}
        for what, message, runs, code in (
                ("none", "x [suite]", {"failed-suite-1": [], "failed-suite-2": [skipped]}, 0),
                ("one, in a part", "x [suite]", {"failed-suite-1": [], "failed-suite-2": [failure]}, 1),
                ("one that passed the second time", "x [suite]",
                 {"failed-suite-1": [failure], "failed-again-arm-carried": []}, 1),
                ("one of another run, mended", "x [again 12]",
                 {"failed-suite-1": [failure], "failed-again-arm-carried": [],
                  "failed-again-x86-carried": [failure]}, 0),
                ("one of another run, not yet", "x [again 12]",
                 {"failed-suite-1": [failure], "failed-again-arm-carried": [failure]}, 1)):
            with self.subTest(what):
                self.assertEqual(self._ends(message, runs), code)
        self.assertEqual(self._ends("x [suite] [again 12]", {"failed-suite-1": []}), 1)

    def _run(self, files: dict[str, str], *options: str) -> tuple[int, list[dict]]:
        """The flow's own `run` on these tests: how it ends, and what it wrote."""
        flow = (FLOWS / "arm-suite.yml").read_text(encoding="utf-8")
        function = flow[flow.index("          run() {"):flow.index("          mkdir -p failed")]
        function = function.replace("/tmp/pair/bin/python", sys.executable)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for name, text in files.items():
                (root / name).write_text(text)
            (root / "failed").mkdir()
            code = subprocess.run(
                ["bash", "-e", "-c", f"{function}\nrun x -p no:cacheprovider \"$@\"", "bash", *options],
                cwd=root, capture_output=True,
                env={**os.environ, "PYTHONPATH": str(WHAT_FAILED.parent)}).returncode
            rows = [json.loads(line) for line in (root / "failed" / "x.jsonl").read_text().splitlines()]
        return code, rows

    def test_what_breaks_without_a_test_that_fails(self):
        good = "def test_a(): pass\n"
        # It goes on, as with any failure, and `table` ends red.
        code, rows = self._run({"test_a.py": good, "test_b.py": "import nothing_like_it\n"}, "-n", "2")
        self.assertEqual((code, {row["test"] for row in rows if "why" in row}), (0, {"test_b.py"}))
        # One that hangs with no worker to lose.
        hangs = "import time\n\ndef test_b(): time.sleep(30)\n"
        code, rows = self._run({"test_a.py": good, "test_b.py": hangs},
                               "--timeout", "1", "--timeout-method", "thread")
        self.assertEqual((code, rows), (1, []))
        self.assertEqual(self._run({"test_a.py": good}), (0, []))

    def test_what_is_skipped_says_why(self):
        """From pytest itself, with the plugin."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "test_two.py").write_text(
                "import unittest\n\nclass T(unittest.TestCase):\n"
                "    @unittest.skip('the loops are x86-64\\'s')\n    def test_a(self): pass\n"
                "    def test_b(self): self.skipTest('CPUID is x86-64 only')\n"
                "    def test_c(self): self.fail('broken')\n")
            (root / "failures").mkdir()
            subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "what_failed",
                            "-p", "no:cacheprovider", "test_two.py"], cwd=root, capture_output=True,
                           env={**os.environ, "PYTHONPATH": str(WHAT_FAILED.parent),
                                "WHAT_FAILED": str(root / "failures" / "failed-suite-1" / "x.jsonl")})
            table = subprocess.run([sys.executable, str(WHAT_FAILED), "--table", str(root / "failures")],
                                   capture_output=True, text=True, check=True).stdout
        self.assertIn("1 tests fail on ARM", table)
        self.assertIn("2 tests are skipped there", table)
        self.assertIn("- 1: the loops are x86-64's\n", table)
        self.assertIn("- 1: CPUID is x86-64 only\n", table)


class TestWhatTheDumpsAreComparedWith(unittest.TestCase):
    def test_with_what_was_joined_last_whatever_its_branch_was_called(self):
        # A branch's name is gone once it is joined, and with it the base.
        for name in ("arm-suite.yml", "arm-native.yml"):
            with self.subTest(flow=name):
                flow = (FLOWS / name).read_text(encoding="utf-8")
                self.assertIn('before=$(git rev-parse "$(git log --first-parent --merges -1 --format=%H)^2")', flow)
                self.assertNotIn("merge-base", flow)

    def test_saving_them_stops_the_flow_if_it_breaks(self):
        """`bash -e` doesn't see what fails before a pipe: the dumps it didn't
        get to were «new», and the comparison came out in green."""
        flow = (FLOWS / "arm-suite.yml").read_text(encoding="utf-8")
        saving = [line for line in flow.splitlines() if "dump_fingerprint.py --save" in line]
        self.assertEqual(len(saving), 1)
        self.assertNotRegex(saving[0], r"[|&;]")


if __name__ == "__main__":
    unittest.main()
