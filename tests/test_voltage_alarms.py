"""A voltage alarms only with a name, and only once it stays beyond its
limits for three samples in a row; and a chip's limits are read at the
start and now and then, a changed one taken only when read twice.

An it8688 gave «Tensión 3» at 1.992 V an alarm: its `in3_max` read 0.468 V
for one sample, and 3.06 V every other time. That channel has no label:
nobody can say what it measures.
"""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import sysroot
from silux.model import VOLTAGE_ALARM_SAMPLES
from silux.providers import hwmon
from silux.providers.base import Draft
from tests.interval import fake_clock

CHIP = "sys/class/hwmon/hwmon0"


class _Board:
    """A Super I/O with a named voltage (in1, «Vcore») and an unnamed one
    (in3), each 1.992 V, with its limits in millivolts."""

    def __init__(self, test):
        tmp = tempfile.TemporaryDirectory()
        test.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        environment = mock.patch.dict(os.environ, {sysroot.VARIABLE: tmp.name})
        environment.start()
        test.addCleanup(environment.stop)
        sysroot.forget()
        test.addCleanup(sysroot.forget)
        self.write("name", "it8688")
        self.write("in1_label", "Vcore")
        for channel in ("in1", "in3"):
            self.write(f"{channel}_input", 1992)
            self.write(f"{channel}_min", 0)
            self.write(f"{channel}_max", 3060)
        self.provider = hwmon.HwmonSensors()

    def write(self, name: str, value) -> None:
        path = self.root / CHIP / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{value}\n")

    def sample(self):
        draft = Draft()
        self.provider.collect(draft)
        return {s.label: s for s in draft.sensors}


class TestTheLimits(unittest.TestCase):
    def test_a_maximum_that_drops_once_raises_no_alarm(self):
        board = _Board(self)
        with fake_clock() as clock:
            first = board.sample()["Vcore"]
            board.write("in1_max", 468)
            clock.advance(hwmon.LIMITS_REFRESH_S + 1)
            glitch = board.sample()["Vcore"]
            board.write("in1_max", 3060)
            for _sample in range(VOLTAGE_ALARM_SAMPLES):
                clock.advance(hwmon.LIMITS_REFRESH_S + 1)
                after = board.sample()["Vcore"]
                self.assertEqual(after.alarm_level, "ok")
        self.assertEqual((first.high, glitch.high, after.high), (3.06, 3.06, 3.06))
        self.assertEqual(glitch.alarm_level, "ok")

    def test_a_limit_read_twice_the_same_is_taken(self):
        board = _Board(self)
        with fake_clock() as clock:
            board.sample()
            board.write("in1_max", 1000)
            clock.advance(hwmon.LIMITS_REFRESH_S + 1)
            self.assertEqual(board.sample()["Vcore"].high, 3.06)
            clock.advance(hwmon.LIMITS_REFRESH_S + 1)
            self.assertEqual(board.sample()["Vcore"].high, 1.0)

    def test_between_refreshes_the_files_arent_read_again(self):
        board = _Board(self)
        with fake_clock() as clock:
            board.sample()
            board.write("in1_max", 468)
            clock.advance(1.0)
            self.assertEqual(board.sample()["Vcore"].high, 3.06)


class TestAChipThatNeverAgrees(unittest.TestCase):
    """A limit that reads differently every time: at the start it gives up
    after three readings and there is no limit; on a refresh it is read once
    and the known one stays. Never a loop."""

    def _unstable(self):
        calls = []

        def read_int(path):
            calls.append(path)
            return 1000 + len(calls)
        return calls, mock.patch.object(hwmon, "read_int", read_int)

    def test_at_the_start_three_readings_then_no_limit(self):
        calls, patch = self._unstable()
        with patch, fake_clock():
            self.assertIsNone(hwmon._Limits().read("it8688@/x", "/sys/class/hwmon/hwmon0/in1_max"))
        self.assertEqual(len(calls), 3)

    def test_on_a_refresh_one_reading_and_the_known_one_stays(self):
        limits = hwmon._Limits()
        path = "/sys/class/hwmon/hwmon0/in1_max"
        with mock.patch.object(hwmon, "read_int", return_value=3060), fake_clock() as clock:
            self.assertEqual(limits.read("it8688@/x", path), 3060)
            calls, patch = self._unstable()
            with patch:
                for _refresh in range(5):
                    clock.advance(hwmon.LIMITS_REFRESH_S + 1)
                    self.assertEqual(limits.read("it8688@/x", path), 3060)
        self.assertEqual(len(calls), 5)


class TestAChipTakingAnothersNumber(unittest.TestCase):
    """The kernel gives a gone chip's hwmonN to the next one: kept by the
    path, the new chip took the old one's limits for up to two minutes."""

    def test_the_new_chip_reads_its_own(self):
        board = _Board(self)
        # Each chip hangs from its own device, as in sysfs.
        old_device = board.root / "sys/devices/platform/it87.2624"
        old_device.mkdir(parents=True)
        (board.root / CHIP / "device").symlink_to(old_device)
        with fake_clock() as clock:
            self.assertEqual(board.sample()["Vcore"].high, 3.06)
            new_device = board.root / "sys/devices/platform/nct6775.656"
            new_device.mkdir(parents=True)
            (board.root / CHIP / "device").unlink()
            (board.root / CHIP / "device").symlink_to(new_device)
            board.write("name", "nct6798")
            board.write("in1_max", 1000)
            board.provider._chips.forget()
            clock.advance(1.0)
            self.assertEqual(board.sample()["Vcore"].high, 1.0)


class TestTheSamples(unittest.TestCase):
    def test_a_named_voltage_alarms_on_its_third_sample_beyond(self):
        board = _Board(self)
        board.write("in1_max", 1000)
        levels = []
        with fake_clock() as clock:
            for _sample in range(VOLTAGE_ALARM_SAMPLES + 1):
                levels.append(board.sample()["Vcore"].alarm_level)
                clock.advance(1.0)
        self.assertEqual(levels, ["ok", "ok", "alto", "alto"])

    def test_one_sample_back_in_range_starts_over(self):
        board = _Board(self)
        board.write("in1_max", 1000)
        with fake_clock() as clock:
            board.sample()
            clock.advance(1.0)
            board.sample()
            board.write("in1_input", 900)
            clock.advance(1.0)
            self.assertEqual(board.sample()["Vcore"].out_of_range_samples, 0)
            board.write("in1_input", 1992)
            clock.advance(1.0)
            self.assertEqual(board.sample()["Vcore"].alarm_level, "ok")

    def test_an_unnamed_voltage_never_alarms(self):
        board = _Board(self)
        board.write("in3_max", 1000)
        with fake_clock() as clock:
            for _sample in range(2 * VOLTAGE_ALARM_SAMPLES):
                unnamed = board.sample()["Voltaje 3"]
                clock.advance(1.0)
        self.assertTrue(unnamed.unnamed)
        self.assertEqual(unnamed.limits_level, "alto")
        self.assertEqual(unnamed.alarm_level, "ok")


if __name__ == "__main__":
    unittest.main()
