"""Nothing that names a disk, a volume, a folder or a person leaves the
machine, whatever publishes it: a different invented name in every place where
Linux writes one, read the way Silux reads it (sysfs, udev, /proc, and what
`grabado.json` says systemd and the kernel's log answered), and looked for in
everything that goes out: the report, «Copy as text», the anonymous JSON and
terminal, the annex with its folders' names, links and manifest, and the dump
of a dump.

What must stay readable is in `test_free_text`.
"""

import json
import os
import pathlib
import re
import shutil
import tempfile
import unittest
import uuid
from unittest import mock

from silux import annex, cli, model, privacidad, report, sysroot, volcado
from silux.collector import Collector
from silux.ui import full_report
from tests import qt
from tests.test_equipos import EQUIPOS

# The person behind the invented machine, and their home.
LOGIN = "ainhoaxq"
HOME = f"/home/{LOGIN}"


def _uuid(number: int) -> str:
    """A UUID of its own for each, never one written in the source: the
    privacy check would take it for a real one."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"https://example.invalid/{number}"))


def _escaped(name: str) -> str:
    """As systemd-escape writes it."""
    return "".join(c if re.fullmatch(r"[A-Za-z0-9:_.]", c)
                   else "".join(f"\\x{byte:02x}" for byte in c.encode()) for c in name)


class Secrets(dict):
    """Each place and what was written there."""

    def name(self, where: str, value: str = "") -> str:
        """A name nobody else has; `value` where it has its own look."""
        assert where not in self, where
        self[where] = value or f"Xq{len(self):03d}Zorro"
        return self[where]

    def uuid(self, where: str) -> str:
        return self.name(where, _uuid(len(self)))


def _mounts(s: Secrets) -> str:
    """/proc/mounts, by every name a device can be mounted by."""
    lines = [
        "/dev/mapper/fedora-root / ext4 rw 0 0",
        f"/dev/mapper/luks-{s['luks']} /var btrfs rw 0 0",
        f"/dev/md127 /home btrfs rw,subvol=/@/{s.name('a subvolume')} 0 0",
        f"/dev/sda1 /mnt/{s.name('a mount in /mnt')} ext4 rw 0 0",
        f"/dev/sda2 /run/media/{LOGIN}/{s.name('a mount in /run/media')} vfat rw 0 0",
        f"/dev/sda5 {HOME}/{s.name('a mount in the home')} ext4 rw 0 0",
        f"/dev/sda6 /{s.name('a mount at the root')}/Mis\\040{s.name('after a space')} ext4 rw 0 0"]
    by = {"label": s.name("mounted by label"), "partlabel": s.name("mounted by partlabel"),
          "id": "ata-X_" + s.name("mounted by id"), "uuid": s.uuid("mounted by UUID"),
          "partuuid": s.uuid("mounted by PARTUUID")}
    short = {"vfat's UUID": ("uuid", "7A3C-9E1B"), "NTFS' UUID": ("uuid", "5E3C1A7B3C1A4F2D"),
             "an MBR's PARTUUID": ("partuuid", "9c7e41d2-03")}
    links = [f"{kind}/{name}" for kind, name in by.items()] + [
        f"{kind}/{s.name(where, value)}" for where, (kind, value) in short.items()]
    links.append(f"loop-ref/{s.name('mounted by loop-ref')}")
    for number, link in enumerate(links):
        lines.append(f"/dev/disk/by-{link} /mnt/disk{number} ext4 rw 0 0")
    volumes = [
        f"/dev/mapper/{s['dm name']}", f"/dev/mapper/{s['VG']}-{s['LV']}",
        f"/dev/{s.name('mounted by VG')}/{s.name('mounted by LV')}",
        f"/dev/md/{s.name('mounted by /dev/md')}", f"/dev/md_{s['md name']}",
        f"/dev/zvol/{s.name('zvol pool')}/{s.name('zvol')}", f"/dev/{s.name('own udev link')}"]
    for number, volume in enumerate(volumes):
        lines.append(f"{volume} /mnt/volume{number} ext4 rw 0 0")
    for number, name in enumerate((f"L'{s.name('subvolume, quote')}",
                                   f"A\\040({s.name('subvolume, bracket')})\\040B",
                                   f"A,{s.name('subvolume, comma')}")):
        lines.append(f"/dev/sda3 /mnt/subvolume{number} btrfs rw,subvolid=257,subvol=/{name} 0 0")
    lines.append(f"{s.name('ZFS pool')}/datos /{s.name('ZFS mount')}/datos zfs rw 0 0")
    return "".join(f"{line}\n" for line in lines)


def _cmdline(s: Secrets) -> str:
    n, u = s.name, s.uuid
    return " ".join((
        f"BOOT_IMAGE=/vmlinuz root=UUID={u('root=')} ro rd.luks.uuid=luks-{s['luks']}",
        f"rd.luks.name={s['luks']}={n('rd.luks.name=')} rd.luks.key=/k:LABEL={n('rd.luks.key=')}",
        f"cryptdevice=PARTUUID={u('cryptdevice=')}:{n('cryptdevice name')}",
        f"rd.md.uuid={u('rd.md.uuid=')} resume=UUID={u('resume=')} zfs={n('zfs=')}/ROOT/linux",
        f"rd.lvm.vg={n('rd.lvm.vg=')} rd.lvm.lv={n('rd.lvm.lv=')}/root cryptdm={n('cryptdm=')}",
        f"real_root=/dev/mapper/{n('real_root=')} crypt_root=/dev/{n('crypt_root=')}/root",
        f"mount.usr=/dev/md/{n('mount.usr=')} systemd.swap-extra=/dev/mapper/{n('swap-extra=')}",
        f"systemd.mount-extra=LABEL={n('mount-extra=')}:/mnt/{n('mount-extra point')}:ext4",
        f"todisk=/dev/disk/by-label/{n('by-label')} other=/dev/disk/by-id/nvme-X_{n('by-id')}",
        f"other=/dev/disk/by-partlabel/{n('by-partlabel')},{n('after a comma')}",
        f"other=/dev/disk/by-uuid/{n('short by-uuid', '8B4D-0F2C')}",
        f"other=/dev/disk/by-partuuid/{n('short by-partuuid', 'ad8f52e3-04')}",
        f"other=uuid={n('short uuid=', '8D6F-2B4E')} label={n('label=')} cow_label={n('cow_label=')}",
        f"persistence-label={n('persistence-label=')} findiso=/{n('findiso=')}/linux.iso",
        f'other="LABEL={n("in quotes")} {n("in quotes, after a space")}"',
        f'"other=LABEL=Mi {n("a whole parameter in quotes")}" username={LOGIN}',
        f"rootflags=subvol=@{n('rootflags=')} cifspass={n('cifspass=')} rd.iscsi.password={n('rd.iscsi.password=')} quiet\n"))


# A unit, or a line of the kernel's log, for each name in it; and what must
# still be read there, which is what failed.
def _units(s: Secrets) -> dict[str, str]:
    n, u = s.name, s.uuid
    return {
        rf"dev-disk-by\x2duuid-{_escaped(u('swap unit'))}.swap": r"dev-disk-by\x2duuid-….swap",
        rf"dev-disk-by\x2dlabel-{n('device unit')}.device": r"dev-disk-by\x2dlabel-….device",
        rf"dev-mapper-{n('mapper unit')}.swap": r"dev-mapper-",
        f"run-media-{LOGIN}-{n('mount unit')}.mount": "run-media-….mount",
        rf"mnt-Fotos\x20{n('mount unit, after a space')}.mount": "mnt-….mount",
        f"home-{LOGIN}-{n('home unit')}.mount": "home-….mount",
        f"{n('own folder unit')}.automount": "….automount",
        f"{LOGIN}-backup.service": "usuario-backup.service",
        f"wg-quick@{n('instance')}.service": "wg-quick@….service",
        f"lvm-activate-{n('lvm-activate')}.service": "lvm-activate-",
        f"zfs-import-{n('zfs-import')}.service": "zfs-import-",
        f"btrfs-scrub-mnt-{n('btrfs-scrub')}.service": "btrfs-scrub-mnt-….service",
        rf"mkswap-dev-disk-by\x2duuid-{_escaped(u('mkswap'))}.service": "mkswap-dev-disk-by",
        f"copy-{u('UUID in a service')}.service": "copy-….service",
        f"mnt-{n('path unit')}.path": "mnt-….path",
        "boot-efi.mount": "boot-efi.mount", "cups.service": "cups.service"}


def _errors(s: Secrets) -> dict[str, str]:
    n, u = s.name, s.uuid
    unit = n("generator")
    return {
        f"BTRFS error (device sda3): devid 2 uuid {u('btrfs devid')} is missing":
            "BTRFS error (device sda3): devid 2 uuid … is missing",
        f"BTRFS error (device sda4): device belongs to fsid {u('btrfs fsid').upper()}":
            "BTRFS error (device sda4): device belongs to fsid …",
        f"/dev/disk/by-uuid/{u('blockdev UUID')}: Can't lookup blockdev":
            "/dev/disk/by-uuid/…: Can't lookup blockdev",
        f"/dev/disk/by-label/{n('blockdev label')}: Can't open blockdev":
            "/dev/disk/by-label/…: Can't open blockdev",
        f"/dev/disk/by-uuid/{n('blockdev vfat', '9D7F-3C5E')}: bad superblock":
            "/dev/disk/by-uuid/…: bad superblock",
        f"/dev/mapper/{n('blockdev mapper')}: failed to open": ": failed to open",
        f"/dev/mapper/{s['dm name']}: unable to read": ": unable to read",
        f"EXT4-fs (sda1): /dev/disk/by-label/Mis {n('label with a space')}: bad geometry":
            "EXT4-fs (sda1): /dev/disk/by-label/…: bad geometry",
        f"Failed to mount mnt-{unit}.mount - /mnt/{unit}.": "Failed to mount mnt-….mount",
        rf"Failed to create unit file '/run/systemd/generator/mnt-{unit}.mount', as it already "
        "exists. Duplicate entry in '/etc/fstab'?":
            "Failed to create unit file '/run/systemd/generator/mnt-….mount', as it already "
            "exists. Duplicate entry in '/etc/fstab'?",
        f"exFAT-fs (sdb1): error, /run/media/{LOGIN}/{n('a path in /run/media')}/a":
            "exFAT-fs (sdb1): error, /run/media/…",
        f"FAT-fs (sdb2): error on /mnt/{s['a mount in /mnt']}/{n('a file on a mount')}":
            "FAT-fs (sdb2): error on /media/unidad",
        f'VFS: Cannot open root device "LABEL={n("root device")}" or unknown-block(0,0): error -6':
            'VFS: Cannot open root device "LABEL=…" or unknown-block(0,0): error -6',
        f'VFS: Cannot open root device "PARTUUID={n("root PARTUUID", "cf0a7405-06")}" or x':
            'VFS: Cannot open root device "PARTUUID=…"',
        rf"CIFS: VFS: \\{n('file server')}\{n('share')} has not responded in 180 seconds":
            r"CIFS: VFS: \\… has not responded in 180 seconds",
        rf"CIFS: VFS: \\{n('server address', '198.51.100.44')} Send error in SessSetup = -13":
            r"CIFS: VFS: \\… Send error in SessSetup = -13",
        f"overlayfs: failed to resolve '{HOME}/{n('a path in the home')}': -2":
            "overlayfs: failed to resolve '/home/…': -2",
        f"md/raid1:md_{s['md name']}: Disk failure on sda1": "Disk failure on sda1",
        f"BTRFS: device label {n('btrfs label')} devid 1 transid 7 /dev/sda3 bad":
            "BTRFS: device label … devid 1 transid 7 /dev/sda3 bad",
        f"Pool '{n('pool in an error')}' has encountered an uncorrectable I/O failure":
            "Pool '…' has encountered an uncorrectable I/O failure",
        f"usb 1-1: SerialNumber: {n('USB serial')}": "usb 1-1: SerialNumber: …"}


def _stack(machine: pathlib.Path, s: Secrets) -> None:
    """The layers on a disk: LUKS, LVM and RAID in sysfs and udev, and two
    mounted btrfs."""
    udev = machine / "run/udev/data"
    udev.mkdir(parents=True, exist_ok=True)
    label = s.name("ID_FS_LABEL")
    (udev / "b8:3").write_text(
        f"E:ID_FS_TYPE=crypto_LUKS\nE:ID_FS_UUID={s.uuid('luks')}\nE:ID_FS_LABEL={label}\n"
        f"E:ID_FS_LABEL_ENC={label}\nE:ID_PART_ENTRY_UUID={s.uuid('ID_PART_ENTRY_UUID')}\n"
        f"E:ID_PART_ENTRY_NAME={s.name('ID_PART_ENTRY_NAME')}\n"
        f"E:ID_PART_TABLE_UUID={s.uuid('ID_PART_TABLE_UUID')}\n"
        f"E:ID_SERIAL_SHORT={s.name('ID_SERIAL_SHORT')}\n"
        f"S:disk/by-uuid/{s['luks']}\nS:disk/by-label/{label}\n")
    own, group, volume = s.name("dm name"), s.name("VG"), s.name("LV")
    ids = s.name("LVM's group id", "Zc4Df6Gh8Jk0Lm2Np4Qr6St8Uv0Wx2Yz") + s.name(
        "LVM's volume id", "aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY")
    luks, personal = s["luks"].replace("-", ""), s.uuid("a LUKS with its own name")
    layers = {
        "dm-0": (f"luks-{s['luks']}", f"CRYPT-LUKS2-{luks}-luks-{s['luks']}", "sda3"),
        "dm-1": ("fedora-root", f"LVM-{ids}", "dm-0"),
        "dm-2": (own, f"CRYPT-LUKS2-{personal.replace('-', '')}-{own}", "sda4"),
        "dm-3": (f"{group}-{volume}", f"LVM-{ids}", "dm-2"),
        "dm-4": (f"{group}-{volume}_rimage_0", f"LVM-{ids}-real", "dm-2"),
        "dm-5": (f"x_{s.uuid('a UUID in a dm name')}", "CRYPT-PLAIN-" + s.name("CRYPT-PLAIN"),
                 "sda5")}
    array = f"md_{s.name('md name')}"
    blocks = machine / "sys/devices/virtual/block"

    def block(name: str, number: str, under: str, record: str) -> pathlib.Path:
        real = blocks / name
        (real / "slaves" / under).mkdir(parents=True)
        (real / "holders").mkdir()
        (real / "dev").write_text(f"{number}\n")
        (real / "size").write_text("1000000\n")
        (machine / "sys/block" / name).symlink_to(f"../devices/virtual/block/{name}")
        (machine / "sys/class/block").mkdir(parents=True, exist_ok=True)
        (machine / "sys/class/block" / name).symlink_to(f"../../devices/virtual/block/{name}")
        (udev / f"b{number}").write_text(record)
        return real

    for number, (name, (mapped, identifier, under)) in enumerate(layers.items()):
        lvm = (f"E:DM_VG_NAME={group}\nE:DM_LV_NAME={volume}\n" if group in mapped else "")
        real = block(name, f"252:{number}", under,
                     f"E:DM_NAME={mapped}\nE:DM_UUID={identifier}\n{lvm}"
                     f"S:mapper/{mapped}\nS:disk/by-id/dm-uuid-{identifier}\n")
        (real / "dm").mkdir()
        (real / "dm/name").write_text(mapped + "\n")
        (real / "dm/uuid").write_text(identifier + "\n")
    for name, number in ((array, "9:126"), ("md127", "9:127")):
        real = block(name, number, "sda1", f"E:MD_NAME=pc:{s.name('MD_NAME ' + name)}\n"
                                           f"E:MD_UUID={s.uuid('MD_UUID ' + name)}\n")
        (real / "md").mkdir()
        (real / "md/uuid").write_text(s.uuid("md/uuid " + name) + "\n")
    # The disk names what is on it, too.
    for partition in (machine / "sys/devices").rglob("sda/sda1"):
        (partition / "holders" / array).mkdir(parents=True, exist_ok=True)
    for number, under in ((1, "sda1"), (2, "sda4")):
        folder = s.uuid(f"btrfs {number}")
        folder = folder.upper() if number == 2 else folder
        (machine / "sys/fs/btrfs" / folder / "devices" / under).mkdir(parents=True)
        (machine / "sys/fs/btrfs" / folder / "label").write_text(
            s.name(f"btrfs {number} label") + "\n")


def _swaps(s: Secrets) -> str:
    return ("Filename\t\t\t\tType\t\tSize\t\tUsed\t\tPriority\n"
            f"/mnt/{s['a mount in /mnt']}/swapfile file\t4194300\t0\t-2\n"
            f"/run/media/{LOGIN}/{s.name('swap in /run/media')}/swapfile file\t4194300\t0\t-3\n"
            f"/{s.name('swap in a pool')}/Mis\\040{s.name('swap, after a space')} file\t4\t0\t-4\n"
            f"{HOME}/swapfile file\t4194300\t0\t-5\n"
            f"/dev/md_{s['md name']} partition\t4194300\t0\t-6\n"
            "/swapfile file\t4194300\t0\t-7\n")


def machine_of_secrets(folder: pathlib.Path) -> tuple[pathlib.Path, Secrets, dict, dict]:
    """A machine with an invented name everywhere, its names, and what its
    units and its kernel's errors must still say."""
    machine = folder / "machine"
    shutil.copytree(EQUIPOS / "i5-10400", machine, symlinks=True)
    s = Secrets(login=LOGIN)
    _stack(machine, s)
    mounts = _mounts(s)
    (machine / "proc/self/mounts").write_text(mounts)
    (machine / "proc/swaps").write_text(_swaps(s))
    (machine / "proc/cmdline").write_text(_cmdline(s))
    units, errors = _units(s), _errors(s)
    recorded = machine / sysroot.RECORDING_FILE
    answers = json.loads(recorded.read_text())
    answers.setdefault("systemd", {})["fallidos"] = list(units)
    answers["kernel"] = {"errores": list(errors), "diario_legible": True}
    answers.setdefault("realpath", {}).update({
        f"/dev/disk/by-label/{s['mounted by label']}": "/dev/sda3",
        f"/dev/mapper/{s['dm name']}": "/dev/dm-2",
        f"/dev/md/{s['mounted by /dev/md']}": f"/dev/md_{s['md name']}"})
    answers.setdefault("mount_device", {})[f"/mnt/{s['a mount in /mnt']}"] = "sda1"
    recorded.write_text(json.dumps(answers, ensure_ascii=False))
    return machine, s, units, errors


class TestNoneOfThemLeaves(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        qt.app()
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        folder = pathlib.Path(temporary.name)
        for name, value in (("person_login", LOGIN), ("person_home", HOME)):
            patch = mock.patch.object(privacidad, name, return_value=value)
            patch.start()
            cls.addClassCleanup(patch.stop)
        machine, cls.secrets, cls.units, cls.errors = machine_of_secrets(folder)
        with volcado.mounted(machine):
            collector = Collector()
            try:
                collector.snapshot()
                cls.snapshot = collector.snapshot()
            finally:
                collector.close()
            # A refusal here is the failure: a report without its annex.
            cls.dump = volcado.dump("first", folder)
        with volcado.mounted(cls.dump):
            cls.second = volcado.dump("second", folder)
        cls.again = volcado.snapshot_of(cls.dump)
        cls.anonymous = privacidad.anonymize(cls.snapshot)

    def _clean(self, text: str, where: str) -> None:
        text = text.lower()
        for name, secret in self.secrets.items():
            for form in {secret, secret.replace("-", ""), _escaped(secret),
                         _escaped(secret).replace("\\", "\\\\")}:
                if form.lower() in text:
                    with self.subTest(where=where, secret=name):
                        self.fail("it leaves")

    def _clean_folder(self, dump: pathlib.Path) -> None:
        for path in dump.rglob("*"):
            relative = str(path.relative_to(dump))
            self._clean(relative, "a name")
            if path.is_symlink():
                self._clean(os.readlink(path), f"the link {relative}")
            elif path.is_file():
                self._clean(path.read_bytes().decode(errors="replace"), relative)

    def test_the_machine_has_them(self):
        """Read as they were written: where nothing is, nothing leaks."""
        read = json.dumps(model.to_jsonable(self.snapshot), ensure_ascii=False)
        for where in ("a mount in /mnt", "swap in a pool", "mount unit", "blockdev label"):
            with self.subTest(where=where):
                self.assertIn(self.secrets[where], read)

    def test_the_dump(self):
        self._clean_folder(self.dump)

    def test_the_dump_of_the_dump(self):
        self._clean_folder(self.second)

    def test_the_annex(self):
        self._clean(annex.to_text(self.dump), "annex")

    def test_nothing_was_taken_out(self):
        """Covered where it is, and not a whole file gone for one name."""
        manifest = json.loads((self.dump / volcado.MANIFEST).read_text())
        self.assertNotIn("quitados", manifest)

    def test_the_report_of_the_window(self):
        self._clean(full_report.build(self.snapshot, inside_app=True), "report")

    def test_the_short_report_and_the_text_copied(self):
        self._clean(report.build(self.snapshot, anonymous=True), "short report")
        self._clean(full_report.build(self.snapshot, sections=["system", "storage"],
                                      anonymous=True, inside_app=True), "copied text")

    def test_the_json(self):
        self._clean(json.dumps(model.to_jsonable(self.anonymous), ensure_ascii=False), "json")

    def test_the_terminal(self):
        style = cli.Style(False)
        self._clean(cli.dump(self.anonymous, style) + cli.sensors_text(self.anonymous, style),
                    "terminal")

    def test_what_failed_is_still_said(self):
        """In the report and in the annex alike."""
        for where, system in (("report", self.anonymous.system), ("annex", self.again.system)):
            for expected, found in zip(self.units.values(), system.failed_units, strict=True):
                with self.subTest(where=where, unit=expected):
                    self.assertTrue(found.startswith(expected), found)
            lines = [text for text, _times in system.kernel_errors]
            for expected in self.errors.values():
                with self.subTest(where=where, error=expected):
                    self.assertTrue(any(expected in line for line in lines), lines)

    def test_a_swap_file_keeps_its_name_and_its_disk(self):
        for where, system, disks in (
                ("report", self.anonymous.system, self.anonymous.disks),
                ("annex", self.again.system, self.again.disks)):
            with self.subTest(where=where):
                devices = [swap.device for swap in system.swaps]
                point = next(p.mountpoint for d in disks for p in d.partitions
                             if p.name == "sda1")
                self.assertEqual(devices[0], f"{point}/swapfile")
                self.assertEqual(devices[1], "/run/media/…/swapfile")
                self.assertEqual(devices[2:4], ["/…", "/home/…/swapfile"])
                self.assertTrue(devices[4].startswith("/dev/md_"))
                self.assertEqual(devices[5], "/swapfile")

    def test_the_kinds_stay(self):
        """Under a substitute, what a dump is for: which device it is."""
        mounts = (self.dump / "proc/self/mounts").read_text()
        self.assertIn("/dev/disk/by-label/disco1 ", mounts)
        self.assertIn("/dev/mapper/fedora-root / ", mounts)
        answers = json.loads((self.dump / sysroot.RECORDING_FILE).read_text())
        self.assertEqual(answers["realpath"]["/dev/disk/by-label/disco1"], "/dev/sda3")

    def test_a_volume_is_the_same_everywhere(self):
        blocks = self.dump / "sys/devices/virtual/block"
        name = (blocks / "dm-2/dm/name").read_text().strip()
        self.assertRegex(name, r"^volumen\d+$")
        self.assertIn(f"/dev/mapper/{name} ", (self.dump / "proc/self/mounts").read_text())
        self.assertRegex((self.dump / "run/udev/data/b252:2").read_text(),
                         rf"E:DM_NAME={name}\nE:DM_UUID=CRYPT-LUKS2-0+-{name}\n")
        recorded = json.loads((self.dump / sysroot.RECORDING_FILE).read_text())
        self.assertIn(f"/dev/mapper/{name}: unable to read", recorded["kernel"]["errores"])
        self.assertEqual(recorded["realpath"][f"/dev/mapper/{name}"], "/dev/dm-2")
        volume = (blocks / "dm-3/dm/name").read_text().strip()
        group, _dash, logical = volume.partition("-")
        self.assertRegex(volume, r"^volumen\d+-volumen\d+$")
        self.assertIn(f"E:DM_VG_NAME={group}\nE:DM_LV_NAME={logical}\n",
                      (self.dump / "run/udev/data/b252:3").read_text())
        self.assertEqual((blocks / "dm-4/dm/name").read_text().strip(), f"{volume}_rimage_0")

    def test_an_array_is_the_same_everywhere(self):
        (array,) = [path.name for path in (self.dump / "sys/block").iterdir()
                    if path.name.startswith("md_")]
        self.assertRegex(array, r"^md_volumen\d+$")
        self.assertTrue((self.dump / "sys/devices/virtual/block" / array / "dev").is_file())
        self.assertTrue((self.dump / "sys/block" / array / "dev").is_file())
        self.assertIn(f"/dev/{array} ", (self.dump / "proc/self/mounts").read_text())
        self.assertIn(f"/dev/{array} ", (self.dump / "proc/swaps").read_text())

    def test_the_second_dump_says_the_same(self):
        for relative in ("sys/devices/virtual/block/dm-2/dm/name",
                         "sys/devices/virtual/block/dm-3/dm/name", "proc/cmdline"):
            with self.subTest(file=relative):
                self.assertEqual((self.dump / relative).read_text(),
                                 (self.second / relative).read_text())


if __name__ == "__main__":
    unittest.main()
