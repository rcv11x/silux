"""A ZFS pool's partitions are in use, not unmounted.

An X570 with its root in ZFS (December 2026): Storage said «Unmounted
2.0 TB», the three partitions of its pool. ZFS mounts its datasets, not its
partitions, so nothing shows them mounted. udev says what each one holds
(`ID_FS_TYPE=zfs_member`), and they go apart, as swap does. The pool's used
and free space is another thing, not read yet.
"""

import unittest

from silux import render
from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "ryzen9-3900x"


def _partitions(dump):
    return {p.name: p for d in shared_snapshot(EQUIPOS / dump).disks for p in d.partitions}


class TestAZfsPool(unittest.TestCase):

    def test_udev_says_which_are_in_it(self):
        partitions = _partitions(DUMP)
        self.assertEqual({n for n, p in partitions.items() if p.zfs_member},
                         {"nvme0n1p2", "nvme1n1p2", "sda1"})

    def test_they_are_not_unmounted(self):
        disks = shared_snapshot(EQUIPOS / DUMP).disks
        *_rest, unmounted = render.space(disks)
        self.assertEqual(unmounted, 0)
        self.assertGreater(render.in_zfs_pool(disks), 1_990_000_000_000)

    def test_storage_says_so(self):
        storage = section(DUMP, "Almacenamiento")
        self.assertIn(_("storage.bar.zfs"), storage)
        self.assertNotIn(_("storage.bar.unmounted"), storage)

    def test_unmounted_space_elsewhere_stays(self):
        """The 5800X3D's other system is unmounted, and still says it."""
        self.assertIn(_("storage.bar.unmounted"), section("5800x3d", "Almacenamiento"))
        self.assertFalse(any(p.zfs_member for p in _partitions("5800x3d").values()))


if __name__ == "__main__":
    unittest.main()
