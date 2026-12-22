"""The window and the report's own process don't read a board's chips at once.

An X570 with `it87` and `gigabyte_wmi` gave −27 °C and other registers' values
(December 2026): two ways into one Super I/O. Making a report is one more
reader, in another process, while the window goes on sampling. What another
program does is out of Silux's hands, and none of its readings is dropped.
"""

import contextlib
import os
import pathlib
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from unittest import mock

from silux import chip_turn
from silux.model import DeviceKind
from silux.providers import hwmon
from tests.test_equipos import EQUIPOS, foto, volcados

ROOT = pathlib.Path(__file__).resolve().parent.parent
DUMP = EQUIPOS / "5800x3d"


class _WithALock(unittest.TestCase):
    """A runtime folder of its own, and the lock also with a dump mounted:
    the chips read here are a dump's."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "silux-chips.lock")
        for patch in (mock.patch.object(chip_turn, "lock_path", lambda: self.path),
                      mock.patch.object(chip_turn, "_descriptor", None),
                      mock.patch.object(chip_turn, "_no_wait_until", 0.0)):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(lambda: chip_turn._descriptor is not None
                        and os.close(chip_turn._descriptor))

    def other(self, seconds: float) -> subprocess.Popen:
        """Another Silux process that holds the turn for so long."""
        process = subprocess.Popen(
            [sys.executable, "-c", textwrap.dedent(f"""
                import time
                from silux import chip_turn
                chip_turn.lock_path = lambda: {self.path!r}
                with chip_turn.turn():
                    print("taken", flush=True)
                    time.sleep({seconds})
            """)], cwd=ROOT, stdout=subprocess.PIPE, text=True)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.assertEqual(process.stdout.readline(), "taken\n")
        return process

    @staticmethod
    def waited() -> float:
        start = time.monotonic()
        with chip_turn.turn():
            return time.monotonic() - start


class TestTheTurn(_WithALock):

    def test_it_waits_for_the_other_to_finish(self):
        self.other(0.25)
        self.assertGreater(self.waited(), 0.1)
        self.assertLess(self.waited(), 0.1)

    def test_one_stuck_in_a_driver_stops_nobody(self):
        """Read as if there was no lock, and not waited for at each chip."""
        self.other(60)
        self.assertLess(self.waited(), chip_turn.WAIT_S + 0.5)
        self.assertLess(self.waited(), 0.1)

    def test_a_dead_one_holds_nothing(self):
        process = self.other(60)
        process.kill()
        process.wait()
        self.assertLess(self.waited(), 0.1)

    def test_any_other_chip_waits_for_nobody(self):
        self.other(60)
        start = time.monotonic()
        with chip_turn.turn(False):
            pass
        self.assertLess(time.monotonic() - start, 0.1)

    def test_an_error_inside_lets_it_go(self):
        with self.assertRaises(OSError), chip_turn.turn():
            raise OSError
        process = self.other(0)
        self.assertEqual(process.wait(), 0)

    def test_without_the_session_s_folder_there_is_no_lock(self):
        self.path = None
        with chip_turn.turn():
            pass
        self.path = "/nonexistent/silux-chips.lock"
        with chip_turn.turn():
            pass


class TestWhereItIs(unittest.TestCase):

    def test_in_the_session_s_folder_and_never_with_a_dump(self):
        with mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": "/run/user/1000"}):
            os.environ.pop("SILUX_SYSROOT", None)
            self.assertEqual(chip_turn.lock_path(), "/run/user/1000/silux-chips.lock")
            os.environ["SILUX_SYSROOT"] = str(DUMP)
            self.assertIsNone(chip_turn.lock_path())
            del os.environ["SILUX_SYSROOT"], os.environ["XDG_RUNTIME_DIR"]
            self.assertIsNone(chip_turn.lock_path())


class TestWhoTakesIt(_WithALock):
    """The four ways Silux reads a chip: the window's sample, the dump's own
    samples, the copy of the files and their second reading."""

    def setUp(self):
        super().setUp()
        self.turns = 0
        self.inside = False
        real = chip_turn.turn

        @contextlib.contextmanager
        def counted(shared=True):
            with real(shared):
                self.turns += shared
                self.inside = shared
                try:
                    yield
                finally:
                    self.inside = False
        patch = mock.patch.object(chip_turn, "turn", counted)
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_sample_reads_every_board_chip_in_its_turn(self):
        outside, chips = [], set()
        real = hwmon.HwmonSensors._parse

        def parse(chip, *args, **kwargs):
            if hwmon.is_board_chip(chip):
                chips.add(chip)
                if not self.inside:
                    outside.append(chip)
            else:
                self.assertFalse(self.inside, chip)
            return real(chip, *args, **kwargs)
        with mock.patch.object(hwmon.HwmonSensors, "_parse", staticmethod(parse)):
            foto(DUMP)
        self.assertEqual(outside, [])
        self.assertTrue({"gigabyte_wmi"} < chips, chips)

    def test_the_copy_and_its_second_reading_too(self):
        from silux import volcado

        with tempfile.TemporaryDirectory() as target, \
                mock.patch.dict(os.environ, {"SILUX_SYSROOT": str(DUMP)}):
            base = DUMP / "sys/class/hwmon"
            chips = {(entry / "name").read_text().strip(): entry.name
                     for entry in base.iterdir()}
            copy = volcado._Copy(pathlib.Path(target))
            for chip, entry in chips.items():
                file = next((DUMP / "sys/class/hwmon" / entry).glob("temp*_input"), None)
                if file is None:
                    continue
                with self.subTest(chip=chip):
                    self.turns = 0
                    copy.copy_file(f"/sys/class/hwmon/{entry}/{file.name}")
                    self.assertEqual(self.turns, hwmon.is_board_chip(chip))
                    self.turns = 0
                    copy.copy_file(f"/sys/class/hwmon/{entry}/name")
                    self.assertEqual(self.turns, 0)
            read = [path for path in copy.counters if copy._of_a_board_chip(path)]
            self.assertTrue(read)
            self.turns = 0
            copy.second_reading(0)
            self.assertEqual(self.turns, len(read))


class TestWhichChipsAreTheBoards(unittest.TestCase):

    def test_the_same_as_the_tree_says_on_every_dump(self):
        names = {path.read_text(errors="replace").strip()
                 for folder in volcados() for path in folder.glob("sys/class/hwmon/*/name")}
        self.assertGreater(len(names), 20)
        nowhere = pathlib.Path("/nonexistent")
        for chip in sorted(names):
            with self.subTest(chip=chip):
                kind = hwmon.device_for(chip, nowhere, "", "")[1]
                self.assertEqual(hwmon.is_board_chip(chip), kind == DeviceKind.BOARD)


if __name__ == "__main__":
    unittest.main()
