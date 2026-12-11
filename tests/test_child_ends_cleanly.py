"""A test's child that listens for its input to close ends cleanly when it
finishes by itself, as the processor test's does every time."""

import json
import os
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


@unittest.skipUnless(sys.platform.startswith("linux"), "the tests' children are Linux's")
class TestAChildThatListensEndsCleanly(unittest.TestCase):

    def test_it_exits_with_zero_while_its_input_is_still_open(self):
        # As `childrun.run` does with a grace: the parent keeps the child's
        # input open, to close it only to ask it to stop, and here the child
        # ends on its own. Its watcher was blocked reading that input inside
        # Python's buffered reader, holding its lock, and closing stdin at
        # the interpreter's exit aborted the process: «Fatal Python error:
        # _enter_buffered_busy», SIGABRT and a core dump after every test.
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        child = subprocess.Popen(
            [sys.executable, "-m", "tests.stopping_child",
             json.dumps({"listens": True, "counts": 5})],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            cwd=ROOT, env=env)
        try:
            out = child.stdout.read()
            errors = child.stderr.read()
            child.wait(timeout=30)
        finally:
            child.stdin.close()
            child.stdout.close()
            child.stderr.close()
        self.assertEqual(child.returncode, 0, errors.decode(errors="replace")[-2000:])
        self.assertIn({"result": {"counted": 5}},
                      [json.loads(line) for line in out.splitlines()])


if __name__ == "__main__":
    unittest.main()
