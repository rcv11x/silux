"""A block device without hardware below is no drive.

A Ryzen 9 3900X with its root on ZFS (December 2026): the pool's two
volumes, zd0 and zd16, were counted as «2 × SSD», and the machine came out
with 3.1 TB in six drives instead of 3.0 TB in four. They live in
/sys/devices/virtual/block, as loop, zram, device-mapper and RAID do.
"""

import unittest

from tests.test_equipos import EQUIPOS, shared_snapshot


class TestZfsVolumes(unittest.TestCase):

    def test_a_volume_is_no_drive(self):
        disks = shared_snapshot(EQUIPOS / "ryzen9-3900x").disks
        self.assertEqual([d.name for d in disks if d.name.startswith("zd")], [])
        self.assertEqual(len(disks), 4)


if __name__ == "__main__":
    unittest.main()
