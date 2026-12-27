"""A dump carries the block devices' chain and what is on each, whether
Silux reads it yet or not, and tells a folder it read empty from one it
only checked.

An Ubuntu with its root encrypted (LUKS over LVM) showed «1.8 GB libres» on
a 960 GB disk, and its dump couldn't say why: the partition's `holders` came
out empty because nobody listed them, the device-mapper's own folders
weren't there, and only the mounts Silux read had their space recorded.
"""

import glob
import json
import os
import pathlib
import shutil
import tempfile
import unittest

from silux import annex, sysroot, volcado
from silux.providers import storage
from tests.test_equipos import EQUIPOS

BLOCK = pathlib.Path("/sys/class/block")


class TestTheDeviceMappersIds(unittest.TestCase):
    """Formats as cryptsetup and LVM write them in `dm/uuid` and DM_UUID."""

    def test_a_luks_volume_keeps_its_kind_and_loses_its_id(self):
        clean = volcado.dm_uuid_without_ids(
            "CRYPT-LUKS2-4f2a1c9e8b7d6a5f4e3d2c1b0a9f8e7d-dm_crypt-0")
        self.assertEqual(clean, "CRYPT-LUKS2-" + "0" * 32 + "-dm_crypt-0")

    def test_an_lvm_volume_too(self):
        real = "LVM-" + "aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY" + "Zc4Df6Gh8Jk0Lm2Np4Qr6St8Uv0Wx2Yz"
        self.assertEqual(volcado.dm_uuid_without_ids(real), "LVM-" + "0" * 64)


# A Hyper-V disk's path, as GitHub's runners have it: its VMBus device is a
# GUID, and the dump's tree keeps it.
HYPER_V_DISK = ("/sys/devices/LNXSYSTM:00/LNXSYBUS:00/ACPI0004:00/MSFT1000:00/"
                "f8b3781a-1e82-4818-a1c3-63d806ec15bb/host0/target0:0:0/0:0:0:0/block/sda")


class TestAReadFolderStaysRead(unittest.TestCase):
    """An empty folder that was read is «vacios», whatever its path holds;
    one only there is «sin_leer». The read ones are matched with the tree as
    the anonymizing leaves it: an interface's folder renamed, nothing else."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = pathlib.Path(tmp.name)
        self.interface = "/sys/devices/virtual/net/redcasa/queues"
        for folder in (f"{HYPER_V_DISK}/holders", self.interface, "/sys/firmware/efi",
                       "/sys/class/net/redcasa"):
            (self.work / folder.lstrip("/")).mkdir(parents=True)
        self.clean = volcado._Anonymizer(self.work, {})
        self.clean.rename_interfaces()

    def _split(self):
        return volcado._empty_folders(
            self.work, {f"{HYPER_V_DISK}/holders", self.interface}, self.clean)

    def test_a_guid_in_its_path(self):
        read, unread = self._split()
        self.assertIn(f"{HYPER_V_DISK}/holders", read)
        self.assertNotIn(f"{HYPER_V_DISK}/holders", unread)

    def test_under_a_renamed_interface(self):
        read, _unread = self._split()
        renamed = self.clean.interfaces["redcasa"]
        self.assertIn(f"/sys/devices/virtual/net/{renamed}/queues", read)

    def test_one_only_there(self):
        read, unread = self._split()
        self.assertIn("/sys/firmware/efi", unread)
        self.assertNotIn("/sys/firmware/efi", read)


class TestABtrfsKeepsItsDevicesAndNotItsUuid(unittest.TestCase):
    """sysfs names a mounted btrfs' folder after its UUID, which says whose
    disk it is; which devices it is on is what the dump is for."""

    # In two pieces: whole, the privacy check would take it for a real one.
    UUID = "4f2a1c9e-8b7d-4a5f-" + "9e3d-2c1b0a9f8e7d"

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        machine = pathlib.Path(cls._tmp.name) / "machine"
        shutil.copytree(EQUIPOS / "i5-10400", machine, symlinks=True)
        devices = machine / "sys/fs/btrfs" / cls.UUID / "devices"
        devices.mkdir(parents=True)
        for name in ("sda1", "sda3"):
            (devices / name).symlink_to(f"../../../../block/sda/{name}")
        # A link that names it, as `bdi` and udev's do.
        (machine / "sys/fs/btrfs/mine").symlink_to(f"/sys/fs/btrfs/{cls.UUID}")
        (machine / "sys/fs/btrfs/features").mkdir()
        with volcado.mounted(machine):
            cls.folder = volcado.dump("out", pathlib.Path(cls._tmp.name))

    def test_nowhere_in_the_dump_nor_in_the_reports_annex(self):
        for path in self.folder.rglob("*"):
            self.assertNotIn(self.UUID, str(path))
            if path.is_symlink():
                self.assertNotIn(self.UUID, os.readlink(path))
            elif path.is_file():
                self.assertNotIn(self.UUID.encode(), path.read_bytes().lower(), path)
        self.assertNotIn(self.UUID, annex.to_text(self.folder).lower())

    def test_which_devices_it_is_on_stays(self):
        found = {path.parent.name: sorted(p.name for p in path.iterdir())
                 for path in (self.folder / "sys/fs/btrfs").glob("*/devices")}
        self.assertEqual(list(found.values()), [["sda1", "sda3"]])
        self.assertTrue(next(iter(found)).startswith("00000000-0000-0000-"))
        with volcado.mounted(self.folder):
            self.assertEqual(storage._members({"sda3": ("btrfs", "/")}), {"sda1"})

    def test_an_efi_variables_guid_is_the_standards_and_stays(self):
        clean = volcado._Anonymizer(self.folder, {})
        name = "/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"
        self.assertEqual(clean.renamed_path(name), name)
        self.assertNotIn(self.UUID, clean.renamed_path(f"/sys/fs/btrfs/{self.UUID}/devices"))


class TestThisMachinesDump(unittest.TestCase):
    """Dumped from the machine that runs the tests: what it has is checked,
    and nothing in particular is asked of it."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.folder = volcado.dump("equipo", pathlib.Path(cls._tmp.name), own={})
        cls.manifest = json.loads((cls.folder / volcado.MANIFEST).read_text())
        cls.recorded = json.loads((cls.folder / sysroot.RECORDING_FILE).read_text())

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def _inside(self, path: pathlib.Path) -> pathlib.Path:
        return self.folder / str(path).lstrip("/")

    def test_no_btrfs_by_its_uuid(self):
        try:
            mounted = [name for name in os.listdir(storage.SYS_BTRFS) if "-" in name]
        except OSError:
            self.skipTest("no btrfs here")
        text = annex.to_text(self.folder)
        names = "\n".join(str(path) for path in self.folder.rglob("*"))
        for number, name in enumerate(mounted):
            # By number: a failure mustn't write it.
            self.assertFalse(name in text or name in names, f"btrfs {number}")

    def test_every_block_devices_holders_and_slaves(self):
        empty, unread = set(self.manifest["vacios"]), set(self.manifest["sin_leer"])
        for device in sorted(BLOCK.iterdir()):
            for folder in ("holders", "slaves"):
                real = (device / folder).resolve()
                if not real.is_dir():
                    continue
                with self.subTest(device=device.name, folder=folder):
                    self.assertTrue(self._inside(real).is_dir())
                    self.assertEqual(sorted(p.name for p in self._inside(real).iterdir()),
                                     sorted(os.listdir(real)))
                    # Read, so empty is empty: never «only checked».
                    self.assertNotIn(str(real), unread)
                    if not os.listdir(real):
                        self.assertIn(str(real), empty)

    def test_every_device_mappers_name_and_kind(self):
        for device in sorted(BLOCK.glob("dm-*")):
            with self.subTest(device=device.name):
                inside = self._inside((device / "dm").resolve())
                self.assertTrue((inside / "name").is_file())
                self.assertTrue((inside / "uuid").is_file())

    def test_every_block_devices_udev_record_without_its_ids(self):
        for device in sorted(BLOCK.iterdir()):
            number = (device / "dev").read_text().strip()
            record = pathlib.Path(f"/run/udev/data/b{number}")
            if not record.is_file():
                continue
            with self.subTest(device=device.name):
                inside = self._inside(record)
                self.assertTrue(inside.is_file())
                kept = inside.read_text()
                self.assertNotIn("ID_FS_UUID", kept)
                self.assertNotIn("ID_FS_LABEL", kept)
                self.assertNotIn("ID_SERIAL", kept)
                if "E:ID_FS_TYPE=" in record.read_text(errors="replace"):
                    self.assertIn("E:ID_FS_TYPE=", kept)

    def test_the_space_of_every_disks_mount(self):
        # The provider's list: a snap's squashfs on /dev/loop* is no disk's.
        mounts = set(storage.device_mounts(pathlib.Path("/proc/self/mounts").read_text()))
        self.assertGreaterEqual(len(self.recorded.get("statfs", {})), len(mounts))

    def test_a_folder_only_checked_is_said_so(self):
        # The manifest has the list, even when nothing was only checked.
        self.assertIn("sin_leer", self.manifest)
        for folder in self.manifest["sin_leer"]:
            with self.subTest(folder=folder):
                self.assertNotIn(folder, self.manifest["vacios"])


def unread_and_listed(folder: pathlib.Path) -> list[str]:
    """The folders of the dump that the Collector lists and the dump only
    checked: their empty listing isn't what the machine had."""
    from silux.collector import Collector

    manifest = json.loads((folder / volcado.MANIFEST).read_text())
    unread = set(manifest.get("sin_leer", ()))
    if not unread:
        return []
    with volcado.mounted(folder), volcado._noting() as (_read, listed, _checked):
        collector = Collector()
        try:
            collector.snapshot()
        finally:
            collector.close()
        real = {sysroot.unrooted(os.path.realpath(sysroot.path(path))) for path in listed}
    return sorted(real & unread)


class TestWhatADumpDidNotRead(unittest.TestCase):
    """Silux listing a folder a dump only checked would read it empty and
    take that for the machine's: the test names the folder, for the dump to
    be taken again or its data asked for."""

    def test_it_is_seen(self):
        import shutil

        from tests.test_equipos import EQUIPOS

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = pathlib.Path(tmp.name) / "equipo"
        shutil.copytree(EQUIPOS / "celeron-g3900", folder, symlinks=True)
        manifest = json.loads((folder / volcado.MANIFEST).read_text())
        # As if the dump had only checked the folder of the block devices.
        manifest["sin_leer"] = ["/sys/class/block"]
        (folder / volcado.MANIFEST).write_text(json.dumps(manifest))
        self.assertEqual(unread_and_listed(folder), ["/sys/class/block"])


class TestEveryWayOfListing(unittest.TestCase):
    """Whatever a folder is listed with, the dump notes it: Python 3.13's
    `Path.glob` keeps its own copy of `os.scandir`, as 3.10's pathlib of all
    of them, and what it listed wasn't noted."""

    def test_each_is_noted_and_left_as_it_was(self):
        folder = pathlib.Path("/sys/class")
        ways = {"os.listdir": lambda: os.listdir(folder),
                "os.scandir": lambda: os.scandir(folder).close(),
                "iterdir": lambda: list(folder.iterdir()),
                "glob": lambda: list(folder.glob("n*")),
                "glob, two levels": lambda: list(folder.parent.glob("cl?ss/n*")),
                "rglob": lambda: next(folder.rglob("*"), None)}
        before = vars(glob).get("_StringGlobber") and dict(vars(glob._StringGlobber))
        for way, list_it in ways.items():
            with self.subTest(way):
                with volcado._noting() as (_read, listed, _checked):
                    list_it()
                # Some write it with a slash at the end.
                self.assertIn("/sys/class", {os.path.normpath(path) for path in listed})
                listed.clear()
                list_it()
                self.assertEqual(listed, set())
        if before:
            self.assertEqual(dict(vars(glob._StringGlobber)), before)


def _nothing_unread_is_listed(self, folder):
    """What the Collector lists, the dump read."""
    self.assertEqual(unread_and_listed(folder), [])


from tests.per_dump import per_dump  # noqa: E402

per_dump(TestWhatADumpDidNotRead, "nothing_unread_is_listed", _nothing_unread_is_listed)


class TestMounting(unittest.TestCase):

    def test_a_folder_only_checked_is_there_and_empty(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = pathlib.Path(tmp.name)
        (folder / volcado.MANIFEST).write_text(json.dumps(
            {"herramienta": 1, "vacios": ["/sys/leido"], "sin_leer": ["/sys/comprobado"]}))
        (folder / sysroot.RECORDING_FILE).write_text("{}")
        with volcado.mounted(folder) as root:
            self.assertTrue((root / "sys/leido").is_dir())
            self.assertTrue((root / "sys/comprobado").is_dir())


if __name__ == "__main__":
    unittest.main()
