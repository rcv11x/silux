"""A disk's temperature: its folder found once, its limits kept, one reading.

Every sample, each disk's hwmon folder was searched for again (up to four
folders up, two globs in each), its `temp1_max` and `temp1_crit` read again,
and its `temp1_input` read apart from the one Sensores reads. On an NVMe each
reading is a command to the disk. Now the folder is found when a block or
hwmon device changes (loading drivetemp adds one), the limits are read at the
start and every minute, as Sensores keeps its own, and the temperature is the
sample's hwmon reading, shared with Sensores.
"""

import unittest
from unittest import mock

from silux.providers import storage
from silux.providers.base import Draft
from silux.uevents import DeviceChanges
from tests.opened import opened_paths
from tests.test_equipos import EQUIPOS, _herramienta
from tests.test_uevents import Clock, FakeEvents


class TestOnceAndKept(unittest.TestCase):

    def setUp(self):
        self.events, self.clock = FakeEvents(), Clock()
        self.changes = DeviceChanges(self.events, self.clock)
        self.disks = storage.Disks(changes=self.changes)

    def sample(self) -> tuple[list[str], Draft]:
        self.changes.update()
        draft = Draft()
        with opened_paths() as paths:
            self.disks.collect(draft)
        return paths, draft

    def test_the_second_sample_reads_only_the_temperature(self):
        # Without drivetemp: only the NVMe have a temperature to read.
        with _herramienta().mounted(EQUIPOS / "5800x3d-noviembre"):
            _first, before = self.sample()
            paths, after = self.sample()
        limits = [p for p in paths if p.endswith(("/temp1_max", "/temp1_crit"))]
        readings = [p for p in paths if p.endswith("/temp1_input")]
        self.assertEqual(limits, [])
        nvme = [d for d in after.disks if d.name.startswith("nvme")]
        self.assertEqual(len(readings), len(nvme))
        # The same figures as before.
        self.assertEqual([(d.temp_c, d.temp_high_c, d.temp_critical_c) for d in after.disks],
                         [(d.temp_c, d.temp_high_c, d.temp_critical_c) for d in before.disks])

    def test_the_limits_again_after_a_minute(self):
        with _herramienta().mounted(EQUIPOS / "5800x3d"), \
                mock.patch.object(storage.time, "monotonic") as now:
            now.return_value = 1000.0
            self.sample()
            now.return_value += storage.LIMITS_REFRESH_S
            paths, _draft = self.sample()
        self.assertTrue([p for p in paths if p.endswith("/temp1_max")])

    def test_one_reading_with_sensores(self):
        """The sample's hwmon reads, shared: a temperature already read by
        another provider this sample isn't read again."""
        with _herramienta().mounted(EQUIPOS / "5800x3d"):
            self.sample()
            self.changes.update()
            draft = Draft()
            draft.hwmon_reads = {}
            self.disks.collect(draft)
            reads = dict(draft.hwmon_reads)
            again = Draft()
            again.hwmon_reads = reads
            with opened_paths() as paths:
                self.disks.collect(again)
        self.assertEqual([p for p in paths if p.endswith("/temp1_input")], [])


if __name__ == "__main__":
    unittest.main()
