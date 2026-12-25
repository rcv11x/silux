"""An image system's partition isn't «mounted on /etc», nor on someone's disk.

On Bazzite, Silverblue or any bootc system the root is an overlay, and the
partition behind it is mounted at /etc, /sysroot, its deployment's /var, /var
and /var/home, in that order. Storage gave the first, a corner of it, and the
report covered that one as «/media/unidad1», as if somebody had named it.
"""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import annex, privacidad, sysroot, volcado
from silux.providers import storage
from silux.providers.base import Draft
from tests.test_equipos import EQUIPOS

DEPLOYED = "/sysroot/ostree/deploy/default/var"
# As /proc/mounts lists them on an image system with composefs.
BAZZITE = ("composefs / overlay ro,relatime 0 0\n"
           "/dev/nvme0n1p3 /etc btrfs rw,subvol=/root 0 0\n"
           "/dev/nvme0n1p3 /sysroot btrfs ro,subvol=/root 0 0\n"
           f"/dev/nvme0n1p3 {DEPLOYED} btrfs rw,subvol=/root 0 0\n"
           "/dev/nvme0n1p2 /boot ext4 rw 0 0\n"
           "/dev/nvme0n1p3 /var btrfs rw,subvol=/var 0 0\n"
           "/dev/nvme0n1p3 /var/home btrfs rw,subvol=/home 0 0\n")


def _where(table: str) -> str:
    return storage._mounts(table)["nvme0n1p3"][1]


class TestWhichMountIsShown(unittest.TestCase):

    def test_the_one_that_says_whose_it_is(self):
        self.assertEqual(_where(BAZZITE), "/sysroot")
        self.assertEqual(storage._mounts(BAZZITE)["nvme0n1p2"][1], "/boot")
        # Without /sysroot in sight, any before /etc; alone, /etc it is.
        line = "/dev/nvme0n1p3 {} btrfs rw 0 0\n"
        self.assertEqual(_where(line.format("/etc") + line.format("/var")), "/var")
        self.assertEqual(_where(line.format("/etc")), "/etc")

    def test_the_root_wins_wherever_it_is_listed(self):
        line = "/dev/nvme0n1p3 {} btrfs rw 0 0\n"
        for order in (("/", "/home", "/var"), ("/nix/store", "/"), ("/var", "/")):
            with self.subTest(order=order):
                self.assertEqual(_where("".join(map(line.format, order))), "/")

    def test_without_any_of_them_the_first(self):
        line = "/dev/nvme0n1p3 {} btrfs rw 0 0\n"
        self.assertEqual(_where(line.format("/mnt/b") + line.format("/mnt/a")), "/mnt/b")

    def test_of_a_machine(self):
        # A Bazzite's dump, with the paths an older Silux covered as they are.
        real = {"/media/unidad1": "/etc", "/media/unidad2": "/sysroot",
                "/media/unidad3": DEPLOYED, "/media/unidad4": "/var/home"}
        with volcado.mounted(EQUIPOS / "ryzen7-5700x3d") as root:
            for name in ("proc/mounts", "grabado.json"):
                path = pathlib.Path(root, name)
                text = path.read_text(encoding="utf-8")
                for covered, folder in real.items():
                    text = text.replace(covered, folder)
                path.write_text(text, encoding="utf-8")
            sysroot.forget()
            draft = Draft()
            storage.Disks().collect(draft)
        [partition] = [p for d in draft.disks for p in d.partitions if p.name == "nvme0n1p3"]
        self.assertEqual(partition.mountpoint, "/sysroot")
        self.assertGreater(partition.used_bytes, 0)


class TestTheSystemsDriveFirst(unittest.TestCase):

    def test_with_its_root_on_sysroot(self):
        from silux.model import Disk, Partition
        from silux.ui.pages.storage import _orden

        def disk(name, *points):
            return Disk(name=name, kind="NVMe", partitions=tuple(
                Partition(name=f"{name}p{n}", mountpoint=point) for n, point in enumerate(points)))

        data = disk("nvme0n1", "/var/mnt/datos")
        for root in ("/", "/sysroot"):
            with self.subTest(root=root):
                system = disk("nvme1n1", "/boot", root)
                self.assertEqual(sorted((data, system), key=_orden), [system, data])


class TestWhatIsCovered(unittest.TestCase):

    def test_the_systems_own_mounts_arent(self):
        for path in ("/etc", "/sysroot", "/var", "/var/home", DEPLOYED,
                     "/ostree/deploy/fedora/var"):
            with self.subTest(path=path):
                self.assertTrue(privacidad.is_system_mount(path))

    def test_what_names_somebody_is(self):
        # A person's folder by either path, what hangs from the deployment's
        # home, and an installation somebody named.
        for path in ("/var/home/luisa", "/var/home/luisa/Fotos", f"{DEPLOYED}/home",
                     f"{DEPLOYED}/home/luisa", f"{DEPLOYED}/home/luisa/Fotos",
                     "/ostree/deploy/fedora/var/home/luisa",
                     "/sysroot/ostree/deploy/casa-de-luisa/var", f"{DEPLOYED}/../home/luisa",
                     "/etc/luisa"):
            with self.subTest(path=path):
                self.assertFalse(privacidad.is_system_mount(path))

    def test_in_a_dump(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            mounts = root / "proc" / "self" / "mounts"
            mounts.parent.mkdir(parents=True)
            mounts.write_text(BAZZITE + f"/dev/sda1 {DEPLOYED}/home/luisa ext4 rw 0 0\n"
                              "/dev/sdb1 /var/home/luisa/Fotos ext4 rw 0 0\n")
            volcado._Anonymizer(root, {}).clean_contents()
            points = [line.split()[1] for line in mounts.read_text().splitlines()]
        # The overlay's line isn't of a disk, and a dump doesn't keep it.
        self.assertEqual(points, ["/etc", "/sysroot", DEPLOYED, "/boot", "/var", "/var/home",
                                  "/media/unidad1", "/media/unidad2"])

    def test_in_why_there_is_no_annex(self):
        table = BAZZITE + f"/dev/sda1 {DEPLOYED}/home/luisa ext4 rw 0 0\n"
        original = pathlib.Path.read_text

        def read_text(path, *args, **kwargs):
            return table if str(path) == "/proc/mounts" else original(path, *args, **kwargs)

        with mock.patch.object(pathlib.Path, "read_text", read_text), \
                mock.patch.dict(os.environ, {"HOME": "/var/home/marta"}):
            said = annex.covered_reason(f"OSError: ['{DEPLOYED}/home/luisa/x', '/etc/x']")
        self.assertNotIn("luisa", said)
        self.assertIn("/etc/x", said)


if __name__ == "__main__":
    unittest.main()
