"""No test fakes the `sleep` of the whole process.

`mock.patch.object(cli.time, "sleep", side_effect=KeyboardInterrupt)` patched
the `time` module itself: pytest-xdist's threads sleep too, and now and then
one of them got the KeyboardInterrupt meant for `--watch`, and the worker went
down with a test that had done nothing wrong («node down:
keyboard-interrupt»). A test fakes a module's own `time` (`own_time`).

The clocks faked the old way (`monotonic`, `perf_counter`) don't reach those
threads: `threading` takes its clock at import (`from time import monotonic
as _time`), and they raise nothing. Their `sleep` is what's watched.
"""

import pathlib
import re
import time
import unittest
from unittest import mock

from silux import cli
from tests.module_time import own_time

TESTS = pathlib.Path(__file__).resolve().parent

# `patch.object(<something>.time, "sleep", …)` or `patch("time.sleep", …)`:
# the module's own, the process's.
GLOBAL = re.compile(r"""patch\.object\(\s*[\w.]*\btime\s*,\s*["']sleep|patch\(\s*["']time\.sleep""")


class TestOwnTime(unittest.TestCase):

    def test_only_the_module_sees_it(self):
        def interrupted(_seconds):
            raise KeyboardInterrupt

        with mock.patch.object(cli, "time", own_time(sleep=interrupted)):
            time.sleep(0)                           # the process's, untouched
            with self.assertRaises(KeyboardInterrupt):
                cli.time.sleep(0)
            self.assertIs(cli.time.monotonic, time.monotonic)
        self.assertIs(cli.time, time)


class TestNoTestFakesTheProcesssSleep(unittest.TestCase):

    def test_in_every_test(self):
        found = []
        for path in sorted(TESTS.glob("*.py")):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                # These two only tell of it.
                if GLOBAL.search(line) and path.name not in ("test_module_time.py",
                                                             "module_time.py"):
                    found.append(f"{path.name}:{number}: {line.strip()}")
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
