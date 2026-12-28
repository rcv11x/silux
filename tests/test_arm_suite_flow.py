"""What the ARM suite's flow repeats, and what it compares the dumps with.

The tests that fail on ARM run again on four machines. With none, nothing has
to: a list with one empty line in it was a list, and pytest given no test
runs them all, an hour on each machine.
"""

import json
import pathlib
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
