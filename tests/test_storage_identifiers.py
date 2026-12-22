"""Nothing that identifies a disk or a volume leaves the machine, whatever
publishes it: each identifier of a storage stack, invented, put where Linux
publishes it, and looked for in the dump, the report's annex, the window's
report, the terminal's and the anonymous JSON.

UUIDs and labels of file systems and partitions, LVM's ids, LUKS', a ZFS
pool's name, a RAID's UUID and name, a mounted btrfs' folder in sysfs, and the
kernel's command line. The layers' kinds stay: they are what a dump is for.
"""

import dataclasses
import json
import os
import pathlib
import shutil
import tempfile
import unittest
import uuid

from silux import annex, model, privacidad, sysroot, volcado
from silux.collector import Collector
from silux.ui import full_report
from tests import qt
from tests.test_equipos import EQUIPOS


def _invented(number: int) -> str:
    """A UUID of its own for each, never one written in the source: the
    privacy check would take it for a real one."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"https://example.invalid/{number}"))


NAMES = ("root file system", "home file system", "partition", "partition table", "luks",
         "btrfs", "raid", "swap")
SECRETS = {name: _invented(number) for number, name in enumerate(NAMES)}
# What LVM, mdadm and people write, that no pattern gives away by itself.
SECRETS |= {"lvm volume": "aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY", "lvm group": "Zc4Df6Gh8Jk0Lm2Np4Qr6St8Uv0Wx2Yz",
            "file system label": "DiscoDeAinhoa", "partition label": "FotosDeAinhoa",
            "zfs pool": "tanquedeainhoa"}


def _machine(folder: pathlib.Path) -> pathlib.Path:
    machine = folder / "machine"
    shutil.copytree(EQUIPOS / "i5-10400", machine, symlinks=True)
    s = SECRETS
    udev = machine / "run/udev/data"
    udev.mkdir(parents=True, exist_ok=True)
    label = s["file system label"]
    (udev / "b8:3").write_text(
        f"E:ID_FS_TYPE=crypto_LUKS\nE:ID_FS_UUID={s['luks']}\nE:ID_FS_LABEL={label}\n"
        f"E:ID_FS_LABEL_ENC={label}\nE:ID_PART_ENTRY_UUID={s['partition']}\n"
        f"E:ID_PART_ENTRY_NAME={s['partition label']}\n"
        f"E:ID_PART_TABLE_UUID={s['partition table']}\n"
        f"S:disk/by-uuid/{s['luks']}\nS:disk/by-label/{label}\n"
        f"S:disk/by-partlabel/{s['partition label']}\n")
    luks = f"luks-{s['luks']}"
    layers = {
        "dm-0": (luks, f"CRYPT-LUKS2-{s['luks'].replace('-', '')}-{luks}", "sda3"),
        "dm-1": ("fedora-root", f"LVM-{s['lvm group']}{s['lvm volume']}", "dm-0")}
    for number, (name, (mapped, identifier, under)) in enumerate(layers.items()):
        real = machine / "sys/devices/virtual/block" / name
        (real / "slaves" / under).mkdir(parents=True)
        (real / "dm").mkdir()
        (real / "dm/name").write_text(mapped + "\n")
        (real / "dm/uuid").write_text(identifier + "\n")
        (real / "dev").write_text(f"252:{number}\n")
        (real / "size").write_text("1000000\n")
        (machine / "sys/block" / name).symlink_to(f"../devices/virtual/block/{name}")
        (udev / f"b252:{number}").write_text(
            f"E:DM_NAME={mapped}\nE:DM_UUID={identifier}\nE:ID_FS_UUID={s['root file system']}\n"
            f"S:mapper/{mapped}\nS:disk/by-id/dm-uuid-{identifier}\n")
    raid = machine / "sys/devices/virtual/block/md127"
    (raid / "slaves/sda1").mkdir(parents=True)
    (raid / "md").mkdir()
    (raid / "md/uuid").write_text(s["raid"] + "\n")
    (raid / "dev").write_text("9:127\n")
    (raid / "size").write_text("1000000\n")
    (machine / "sys/block/md127").symlink_to("../devices/virtual/block/md127")
    (udev / "b9:127").write_text(f"E:MD_UUID={s['raid']}\nE:MD_NAME=equipo:{label}\n"
                                 f"E:ID_FS_LABEL={label}\n")
    (machine / "sys/fs/btrfs" / s["btrfs"] / "devices/sda1").mkdir(parents=True)
    (machine / "sys/fs/btrfs" / s["btrfs"] / "label").write_text(label + "\n")
    (machine / "proc/mounts").write_text(
        "/dev/mapper/fedora-root / ext4 rw 0 0\n"
        f"/dev/mapper/{luks} /var btrfs rw 0 0\n"
        "/dev/md127 /home btrfs rw 0 0\n"
        f"/dev/disk/by-uuid/{s['home file system']} /mnt/{label} ext4 rw 0 0\n"
        f"/dev/disk/by-label/{label} /run/media/ainhoa/{label} ext4 rw 0 0\n"
        f"{s['zfs pool']}/datos /{s['zfs pool']}/datos zfs rw 0 0\n")
    recorded = machine / sysroot.RECORDING_FILE
    answers = json.loads(recorded.read_text())
    answers.setdefault("realpath", {})[f"/dev/disk/by-label/{label}"] = "/dev/sda3"
    recorded.write_text(json.dumps(answers))
    (machine / "proc/cmdline").write_text(
        f"BOOT_IMAGE=/vmlinuz root=UUID={s['root file system']} ro "
        f"rd.luks.uuid=luks-{s['luks']} rd.luks.name={s['luks']}=cryptroot "
        f"cryptdevice=PARTUUID={s['partition']}:cryptroot rd.md.uuid={s['raid']} "
        f"resume=UUID={s['swap']} root=LABEL={label} root=PARTLABEL={s['partition label']} "
        f"zfs={s['zfs pool']}/ROOT/linux root=ZFS={s['zfs pool']}/ROOT/linux "
        # In a parameter nobody listed, and in systemd's own.
        f"todisk=/dev/disk/by-label/{label} other=/dev/disk/by-id/nvme-X_{s['partition']} "
        f"other=/dev/disk/by-partlabel/{s['partition label']} "
        f"systemd.mount-extra=/dev/disk/by-label/{label}:/mnt quiet\n")
    return machine


class TestNoneOfThemLeaves(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        qt.app()
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        folder = pathlib.Path(temporary.name)
        with volcado.mounted(_machine(folder)):
            collector = Collector()
            try:
                cls.snapshot = collector.snapshot()
            finally:
                collector.close()
            cls.dump = volcado.dump("out", folder)
        cls.anonymous = privacidad.anonymize(cls.snapshot)

    def _clean(self, text: str, where: str) -> None:
        text = text.lower()
        for name, secret in SECRETS.items():
            for form in {secret, secret.replace("-", "")}:
                with self.subTest(where=where, secret=name):
                    self.assertFalse(form.lower() in text)

    def test_the_dump(self):
        for path in self.dump.rglob("*"):
            relative = str(path.relative_to(self.dump))
            self._clean(relative, "a name")
            if path.is_symlink():
                self._clean(os.readlink(path), f"the link {relative}")
            elif path.is_file():
                self._clean(path.read_bytes().decode(errors="replace"), relative)

    def test_the_annex(self):
        self._clean(annex.to_text(self.dump), "annex")

    def test_the_report_of_the_window(self):
        self._clean(full_report.build(self.snapshot, inside_app=True), "report")

    def test_the_json(self):
        self._clean(json.dumps(model.to_jsonable(self.anonymous), ensure_ascii=False), "json")

    def test_what_failed(self):
        """The kernel's errors name a file system by its UUID (btrfs/volumes.c),
        and systemd a mount, a swap or a disk by its path, escaped."""
        s = SECRETS
        escaped = s["swap"].replace("-", r"\x2d")
        label = s["file system label"]
        broken = dataclasses.replace(self.snapshot, system=dataclasses.replace(
            self.snapshot.system,
            failed_units=(rf"dev-disk-by\x2duuid-{escaped}.swap",
                          rf"dev-disk-by\x2dlabel-{label}.device",
                          f"run-media-ainhoa-{label}.mount", "boot-efi.mount", "cups.service"),
            kernel_errors=((f"BTRFS error (device sda3): devid 2 uuid {s['btrfs']} is missing", 1),
                           (f"EXT4-fs (sda1): /dev/disk/by-label/{label}: bad superblock", 2))))
        covered = privacidad.anonymize(broken).system
        self.assertEqual(covered.failed_units, ("….swap", "….device", "….mount",
                                                "boot-efi.mount", "cups.service"))
        self._clean(json.dumps(model.to_jsonable(covered), ensure_ascii=False), "json")
        self._clean(full_report.build(broken, inside_app=True), "report")

    def test_the_kinds_stay(self):
        """Under a substitute, what a dump is for: which device it is."""
        mounts = (self.dump / "proc/self/mounts").read_text()
        self.assertIn("/dev/disk/by-label/disco1 ", mounts)
        answers = json.loads((self.dump / sysroot.RECORDING_FILE).read_text())
        self.assertEqual(answers["realpath"]["/dev/disk/by-label/disco1"], "/dev/sda3")


if __name__ == "__main__":
    unittest.main()
