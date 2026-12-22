"""Python's collector passes in the interface's thread only (`ui.collecting`).

A pass in any other over a window let go of in a cycle took the process
down: seen in the suite, with the pass in the thread that writes the charts'
history, right after tests that close their windows.
"""

import gc
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

from tests import qt

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


ROOT = pathlib.Path(__file__).resolve().parent.parent

# The program itself, closed after its first sample: whether the collector is
# on while it runs, and once it has ended.
RUNNING = """
import gc
from PySide6.QtCore import QTimer
from silux.ui import app
seen = []
original = app.MainWindow._on_sample
def sample(self, snapshot):
    original(self, snapshot)
    if not seen:
        seen.append(gc.isenabled())
        QTimer.singleShot(0, self.close)
app.MainWindow._on_sample = sample
code = app.main([])
print("running:", *seen, "after:", gc.isenabled())
raise SystemExit(code)
"""


class _Held:
    """Let go of in a cycle: only the collector ends it, and it says where."""

    def __init__(self, where):
        self.itself, self._where = self, where

    def __del__(self):
        self._where.append(threading.get_ident())


def _a_busy_thread():
    """What a thread made, enough for several passes. Kept by the caller:
    freed, it no longer counts for a pass to be due."""
    made = []

    def work():
        for number in range(60_000):
            made.append([number])

    thread = threading.Thread(target=work)
    thread.start()
    thread.join()
    return made


@unittest.skipIf(QApplication is None, "no PySide6")
class TestOnlyHere(unittest.TestCase):
    def setUp(self):
        self.app = qt.app()
        self.addCleanup(gc.enable if gc.isenabled() else gc.disable)
        gc.collect()

    def test_left_to_itself_it_passes_in_any_thread(self):
        # What it is for: without it, the other thread ends the object.
        gc.enable()
        where = []
        _Held(where)
        _a_busy_thread()
        self.assertEqual(len(where), 1)
        self.assertNotEqual(where, [threading.get_ident()])

    def test_never_in_another_thread_and_soon_in_this_one(self):
        from silux.ui.collecting import CollectingHere

        gc.enable()
        collecting = CollectingHere()
        self.addCleanup(collecting.stop)
        where = []
        _Held(where)
        made = _a_busy_thread()
        self.assertEqual(where, [])
        collecting._look()
        self.assertEqual(where, [threading.get_ident()])
        del made

    def test_as_it_was_when_it_stops(self):
        from silux.ui.collecting import CollectingHere

        for before in (gc.enable, gc.disable):
            before()
            on = gc.isenabled()
            with self.subTest(on=on):
                collecting = CollectingHere()
                self.assertFalse(gc.isenabled())
                collecting.stop()
                self.assertEqual(gc.isenabled(), on)

    def test_a_change_of_theme_leaves_it_off(self):
        from silux.ui import theme
        from silux.ui.collecting import CollectingHere

        self.addCleanup(qt.reset_theme)
        collecting = CollectingHere()
        self.addCleanup(collecting.stop)
        theme.apply(self.app, "dark", "normal")
        self.assertFalse(gc.isenabled())


@unittest.skipIf(QApplication is None, "no PySide6")
class TestEachGeneration(unittest.TestCase):
    """The oldest too, whatever the interpreter counts of it: in 3.14.2 the
    count of the last two never says it is due."""

    def test_its_turn(self):
        from silux.ui import collecting

        for counts, thresholds in (((701, 0, 0), (700, 10, 10)),
                                   ((2001, 50, 0), (2000, 10, 0))):
            with self.subTest(thresholds=thresholds), \
                    mock.patch.object(collecting, "gc") as fake:
                fake.get_count.return_value = counts
                fake.get_threshold.return_value = thresholds
                passes = collecting.Passes()
                made = [passes.pass_if_due() for _turn in range(200)]
                self.assertEqual([call.args[0] for call in fake.collect.call_args_list], made)
                self.assertEqual([made.count(g) for g in (0, 1, 2)], [180, 18, 2])
                self.assertEqual((made[9], made[99]), (1, 2))

    def test_not_with_so_little_to_look_at(self):
        from silux.ui import collecting

        with mock.patch.object(collecting, "gc") as fake:
            fake.get_count.return_value = (700, 30, 30)
            fake.get_threshold.return_value = (700, 10, 10)
            self.assertIsNone(collecting.Passes().pass_if_due())
            fake.collect.assert_not_called()


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheProgram(unittest.TestCase):
    def test_it_runs_with_it(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, QT_QPA_PLATFORM="offscreen",
                       **{f"XDG_{kind}_HOME": os.path.join(home, kind.lower())
                          for kind in ("CONFIG", "DATA", "STATE", "CACHE")})
            done = subprocess.run([sys.executable, "-c", RUNNING], cwd=ROOT, env=env,
                                  capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        self.assertIn("running: False after: True", done.stdout)


if __name__ == "__main__":
    unittest.main()
