"""A snap's mount point (`/snap/<package>/<revision>`) is the system's, not
someone's: an Ubuntu report covered its thirty-one snaps as «/media/unidad1»
to «/media/unidad31», and the dump lost that they were snaps."""

import pathlib
import tempfile
import unittest

from silux import privacidad, volcado

MOUNTS = ("/dev/loop0 /snap/firefox/7084 squashfs ro,nodev,relatime 0 0\n"
          "/dev/loop1 /snap/core22/current squashfs ro,nodev,relatime 0 0\n"
          "/dev/sdb1 /media/ana/FOTOS exfat rw,relatime 0 0\n")


class TestTheRule(unittest.TestCase):

    def test_a_snap_is_the_systems(self):
        for path in ("/snap/firefox/7084", "/snap/core22/current", "/", "/boot/efi"):
            with self.subTest(path=path):
                self.assertTrue(privacidad.is_system_mount(path))

    def test_what_someone_chose_is_not(self):
        for path in ("/media/ana/FOTOS", "/run/media/ana/USB", "/snap/firefox/7084/../../ana",
                     "/snap/mis fotos/1", "/snapshots/ana"):
            with self.subTest(path=path):
                self.assertFalse(privacidad.is_system_mount(path))


class TestTheDump(unittest.TestCase):

    def test_snaps_stay_and_a_pen_drive_is_covered(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        mounts = root / "proc" / "self" / "mounts"
        mounts.parent.mkdir(parents=True)
        mounts.write_text(MOUNTS)
        volcado._Anonymizer(root, {}).clean_contents()
        lines = mounts.read_text().splitlines()
        self.assertEqual([line.split()[1] for line in lines],
                         ["/snap/firefox/7084", "/snap/core22/current", "/media/unidad1"])


if __name__ == "__main__":
    unittest.main()
