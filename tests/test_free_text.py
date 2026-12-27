"""The names somebody gave are covered in a free text, and the system's stay:
the report has to say what failed. Both sides, case by case, and that
cleaning twice gives the same as once: the dump cleans with these rules what
`anonymize` cleans again when it is read, and what changed then left the
report without its annex.

`test_storage_identifiers` follows the names all the way out, and
`test_kernel_log` has the kernel's errors.
"""

import json
import random
import unittest
import uuid

from silux import privacidad
from silux.free_text import FreeText
from tests.per_dump import per_dump


def _uuid(number: int) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"https://example.invalid/{number}"))


# Apart, for the privacy check not to read a unit's instance as an address.
AT = "@"

# Units that are everyone's: a distribution's, systemd's or a package's.
SYSTEM_UNITS = (
    "-.mount", "boot.mount", "boot-efi.mount", "boot-firmware.mount", "efi.automount",
    "home.mount", "root.mount", "mnt.mount", "opt.mount", "srv.mount", "tmp.mount",
    "usr-local.mount", "var.mount", "var-log.mount", "var-tmp.mount", "var-lib-docker.mount",
    "var-lib-containers.mount", "var-lib-machines.mount", "var-lib-libvirt.mount",
    "var-lib-flatpak.mount", "sysroot.mount", r"\x2esnapshots.mount",
    "snap-core22-1234.mount", r"snap-gnome\x2d42\x2d2204-141.mount",
    "var-lib-snapd-snap-core22-1234.mount",
    "proc-sys-fs-binfmt_misc.automount", "dev-hugepages.mount", "dev-mqueue.mount",
    "dev-binderfs.mount", "sys-kernel-debug.mount", "sys-kernel-config.mount",
    "sys-fs-fuse-connections.mount", "run-user-1000.mount", "run-lock.mount",
    # Swap: its file or its partition.
    "swapfile.swap", "swap.img.swap", "swap-swapfile.swap", "var-swap.swap", "dev-zram0.swap",
    "dev-nvme0n1p3.swap", "dev-sda2.swap", r"dev-dm\x2d1.swap", r"dev-mapper-cryptswap.swap",
    r"dev-mapper-ubuntu\x2d\x2dvg\x2dswap_1.swap",
    # Devices, by the kernel's name.
    "dev-sda1.device", "dev-mmcblk0p2.device", "dev-md127.device", "dev-ttyS0.device",
    "dev-tpmrm0.device", "sys-subsystem-net-devices-eth0.device",
    r"sys-devices-pci0000:00-0000:00:17.0-ata3-host2.device",
    # Services, some starting as a folder does.
    "cups.service", "mdmonitor.service", "home-assistant.service", "media-server.service",
    "zfs-import-cache.service", "zfs-import-scan.service", "zfs-import-rpool.service",
    "lvm-activate-ubuntu-vg.service", "btrfs-scrub--.service", "btrfs-scrub-home.service",
    "systemd-networkd-wait-online.service", "fstrim.timer", "cups.path", "app.slice",
    "drkonqi-coredump-processor@….service", "….mount", "….swap")

# Units named after something of somebody's, and what is left.
PRIVATE_UNITS = {
    "mnt-Zorro.mount": "mnt-….mount",
    r"mnt-Mis\x20fotos.automount": "mnt-….automount",
    r"run-media-ana-Fotos\x20\xc3\xa1rbol.mount": "run-media-….mount",
    "home-ana-NAS.mount": "home-….mount",
    "datos.mount": "….mount",
    "var-lib-docker-volumes-zorro.mount": "var-lib-docker-….mount",
    "mnt-Zorro-swapfile.swap": "mnt-…-swapfile.swap",
    r"dev-disk-by\x2dlabel-Zorro.swap": r"dev-disk-by\x2dlabel-….swap",
    r"dev-disk-by\x2duuid-7A3C\x2d9E1B.device": r"dev-disk-by\x2duuid-….device",
    r"dev-disk-by\x2dpartuuid-9c7e41d2\x2d03.device": r"dev-disk-by\x2dpartuuid-….device",
    "dev-mapper-Zorro.swap": "dev-mapper-….swap",
    r"dev-mapper-fedora\x2dzorro.swap": r"dev-mapper-fedora\x2d….swap",
    "dev-zorro-swap.swap": "dev-…-swap.swap",
    r"dev-serial-by\x2did-usb\x2dZorro.device": r"dev-serial-by\x2did-….device",
    "sys-subsystem-net-devices-zorro_vpn.device": "sys-subsystem-net-devices-….device",
    f"systemd-cryptsetup{AT}Zorro.service": "systemd-cryptsetup@….service",
    f"openvpn-client{AT}casa.service": "openvpn-client@….service",
    "lvm-activate-Zorro.service": "lvm-activate-….service",
    "zfs-import-zorro.service": "zfs-import-….service",
    "zfs-load-key-zorro.service": "zfs-load-key-….service",
    "backup-mnt-Zorro.service": "backup-mnt-….service",
    "btrfs-scrub-mnt-Zorro.service": "btrfs-scrub-mnt-….service",
    "mnt-Zorro.path": "mnt-….path", "mnt-Zorro.service": "mnt-….service",
    "ana-backup.service": "usuario-backup.service"}

SYSTEM_PATHS = ("/", "/boot/efi", "/swapfile", "/swap.img", "/swap/swapfile", "/var/swap",
                "/home/swapfile", "/dev/zram0", "/dev/dm-1", "/dev/nvme0n1p3", "/dev/md127",
                "/dev/mapper/luks-…", "/dev/mapper/nvme0n1p3_crypt", "/dev/mapper/dm_crypt-0",
                "/dev/mapper/fedora-root", "/dev/mapper/fedora_localhost--live-home",
                "/dev/mapper/debian--vg-swap_1", "/dev/mapper/data-root", "/dev/mapper/ventoy",
                "/dev/mapper/pve-vm--100--disk--0", "/dev/ubuntu-vg/ubuntu-lv",
                "/dev/zvol/rpool/swap", "/dev/disk/by-path/pci-0000:00:17.0-ata-1-part2",
                "/media/unidad3", "/dev/mapper/volumen2", "/usr/lib/modules/6.18.1/kernel/x.ko")
PRIVATE_PATHS = {
    "/mnt/Zorro/swapfile": "/mnt/…/swapfile", "/zorro/swap": "/…/swap", "/zorro": "/…",
    "/run/media/ana/Zorro/swapfile": "/run/media/…/swapfile", "/home/ana/x": "/home/…",
    "/media/unidad3/zorro": "/media/unidad3/…", "/dev/mapper/zorro": "/dev/mapper/…",
    # A distribution's name and somebody's machine: Anaconda's group.
    "/dev/mapper/fedora_zorro-root": "/dev/mapper/…-root",
    "/dev/mapper/zorro--vg-root": "/dev/mapper/…-root", "/dev/zorro/root": "/dev/…/root",
    "/dev/md/zorro": "/dev/md/…", "/dev/md_zorro": "/dev/md_…", "/dev/zvol/zorro/vm": "/dev/zvol/…/…",
    "/dev/disk/by-id/ata-X_123": "/dev/disk/by-id/…",
    "/dev/disk/by-loop-ref/zorro": "/dev/disk/by-loop-ref/…",
    "/dev/disk/by-path/ip-198.51.100.7:3260-iscsi-iqn.x-lun-1": "/dev/disk/by-path/…",
    "/usr/local/zorro": "/usr/local/…", "/var/lib/docker/volumes/zorro": "/var/lib/docker/…"}

SYSTEM_PARAMETERS = (
    "BOOT_IMAGE=/boot/vmlinuz-6.18.18-061818-generic", "BOOT_IMAGE=/@/boot/vmlinuz-linux-cachyos",
    "BOOT_IMAGE=(hd0,gpt2)/vmlinuz-linux", "initrd=/casper/initrd.lz", "quiet", "splash", "rw",
    r"initrd=\EFI\Linux\initrd.img", "rootflags=subvol=/@", "rootfstype=btrfs",
    "rootflags=subvol=/@,compress=zstd:3,space_cache=v2,ssd,device=/dev/sda2,device=/dev/nvme0n1p3",
    "rootflags=device=/dev/mapper/cryptroot,data=ordered",
    "mitigations=off", "amdgpu.ppfeaturemask=0xffffffff", "nvidia-drm.modeset=1", "vt.handoff=7",
    "archisosearchuuid=2026-11-23-00-22-34-00", "archisolabel=ARCH_202611", "username=mint",
    "console-setup/layoutcode=eu", "quiet,nova_core,nova_core", "rd.luks.options=discard",
    "systemd.unit=multi-user.target", 'dyndbg="file drivers/usb/* +p"', "rd.lvm=0", "root=",
    "ds=nocloud", "ds=openstack", "ci.ds=NoCloud")
PRIVATE_PARAMETERS = {
    # What cloud-init is told of this machine alone: its instance, its name,
    # the server it asks, its network and a configuration of its own.
    "ds=nocloud;i=rpi-imager-1234567890123": "ds=nocloud;…",
    "ds=nocloud-net;h=zorro": "ds=nocloud-net;…",
    "ds=nocloud;s=https://nas.casa/x/;local-hostname=zorro quiet": "ds=nocloud;… quiet",
    r"ds=nocloud\;i=zorro": "ds=nocloud;…", '"ds=nocloud;h=mi zorro"': "ds=nocloud;…",
    "ds=;i=zorro": "ds=…",
    "cloud-config-url=http://nas.casa/x": "cloud-config-url=…",
    "network-config=em9ycm8K": "network-config=…",
    "ro cc: ssh_import_id: [zorro, ana] end_cc quiet": "ro cc:… end_cc quiet",
    "ro cc:ssh_import_id: [zorro]": "ro cc:…",
    # Where a swap file starts on its disk: no other machine's is the same.
    "resume_offset=8577599": "resume_offset=…", "resume-offset=8577599": "resume-offset=…",
    "real_root=/dev/mapper/zorro": "real_root=/dev/mapper/…",
    "real_root=/dev/mapper/cryptroot": "real_root=/dev/mapper/cryptroot",
    "mount.usr=/dev/zorro/usr": "mount.usr=/dev/…/usr",
    "cow_label=Zorro": "cow_label=…", "label=Zorro": "label=…", "x=uuid=7A3C-9E1B": "x=uuid=…",
    "systemd.mount-extra=LABEL=Zorro:/mnt/Fotos:ext4:ro":
        "systemd.mount-extra=LABEL=…:/mnt/…:ext4:ro",
    "systemd.mount-extra=/dev/sda1:/home:btrfs:subvol=@zorro,ro":
        "systemd.mount-extra=/dev/sda1:/home:btrfs:subvol=…,ro",
    "x=/dev/disk/by-label/Fotos,Zorro,ro": "x=/dev/disk/by-label/…,…,ro",
    'x="LABEL=Mi disco zorro"': 'x="LABEL=…"', '"root=LABEL=Mi disco"': "root=…",
    "rootflags=subvol=@fotos,noatime": "rootflags=subvol=…,noatime",
    "rootflags=noatime,subvol=L'zorro(2),compress=zstd":
        "rootflags=noatime,subvol=…,compress=zstd",
    'rootflags="subvol=Mi disco,ro" quiet': 'rootflags="subvol=…,ro" quiet',
    "systemd.wants=mnt-Zorro.mount": "systemd.wants=mnt-….mount",
    "x=nas.casa:/fotos": "x=…:/…", "x=//nas/fotos": "x=//…",
    "init=/home/ana/init": "init=/home/…", "username=ana": "username=…",
    "url=http://nas.casa/x": "url=http://…", "iscsi=198.51.100.7": "iscsi=…",
    "cryptopts=target=zorro,source=/dev/sda2": "cryptopts=…",
    'dm-mod.create="mi zorro,,,ro,0 1 linear 8:1 0"': "dm-mod.create=…",
    "rd.lvm.snapshot=zorro/raiz": "rd.lvm.snapshot=…", "nbdroot=nas,zorro": "nbdroot=…",
    # A parameter nobody knows: a volume's name after its system's device.
    "luks=/dev/sda2:zorro": "luks=/dev/sda2:…",
    # The other disks of a root on several, among its mount options.
    "rootflags=subvol=@,device=/dev/mapper/zorro,device=/dev/sdb2":
        "rootflags=subvol=@,device=/dev/mapper/…,device=/dev/sdb2",
    "rootflags=device=/dev/disk/by-label/Zorro,ro": "rootflags=device=/dev/disk/by-label/…,ro",
    'rootflags="device=/dev/zorro/root,subvol=/@"': 'rootflags="device=/dev/…/root,subvol=/@"',
    'rootflags="device=/dev/disk/by-label/Mi zorro,ro"':
        'rootflags="device=/dev/disk/by-label/…,ro"',
    # The quotes around one option's value only.
    'rootflags=subvol="mi zorro",ro': 'rootflags=subvol="…",ro',
    'rootflags=ro,device="/dev/mapper/mi zorro"': 'rootflags=ro,device="/dev/mapper/…"',
    "rootflags=device='/dev/mapper/zorro',ro": "rootflags=device='/dev/mapper/…,ro",
    "real_rootflags=journal_path=/dev/zorro/j": "real_rootflags=journal_path=/dev/…/…",
    # The kernel and systemd take «-» and «_» in a parameter's name as one.
    'dm_mod.create="zorro,,,ro,0 1 linear 8:1 0"': "dm_mod.create=…",
    "systemd.set-credential=x:zorro": "systemd.set-credential=…",
    "systemd.machine-id=zorro": "systemd.machine-id=…",
    "rd_LVM_LV=zorro/root": "rd_LVM_LV=…", "rd_LVM_VG=zorro": "rd_LVM_VG=…"}


class TestWhatStaysAndWhatGoes(unittest.TestCase):

    def setUp(self):
        self.rules = FreeText(user="ana")

    def _command_line(self, text: str) -> str:
        return " ".join(self.rules.command_line(text))

    def _check(self, rule, stay, go) -> None:
        for text, expected in (*((text, text) for text in stay), *go.items()):
            with self.subTest(text=text):
                clean = rule(text)
                self.assertEqual(clean, expected)
                self.assertEqual(rule(clean), clean, "twice isn't once")

    def test_units(self):
        self._check(self.rules.unit, SYSTEM_UNITS, PRIVATE_UNITS)

    def test_paths(self):
        self._check(self.rules.path, SYSTEM_PATHS, PRIVATE_PATHS)

    def test_parameters(self):
        self._check(self._command_line, SYSTEM_PARAMETERS, PRIVATE_PARAMETERS)

    def test_a_login_that_is_everyones_stays(self):
        self.assertEqual(FreeText(user="deck").unit("deck-update.service"), "deck-update.service")
        self.assertEqual(privacidad.free_text_rules({}, frozenset({"nobara"})).unit(
            "nobara-updater.service"), "nobara-updater.service")

    def test_a_known_mount_goes_by_its_number(self):
        rules = FreeText({"/mnt/Mis fotos": "/media/unidad1", "/mnt/Mis": "/media/unidad2"})
        self.assertEqual(rules.unit(r"mnt-Mis\x20fotos.mount"), "media-unidad1.mount")
        self.assertEqual(rules.path("/mnt/Mis/swapfile"), "/media/unidad2/swapfile")

    def test_a_volume_is_numbered_part_by_part(self):
        given: dict[str, str] = {}
        rules = FreeText(number=lambda name: given.setdefault(name, f"volumen{len(given) + 1}"))
        self.assertEqual(rules.path("/dev/mapper/mi--grupo-fotos"),
                         "/dev/mapper/volumen1-volumen2")
        self.assertEqual(rules.path("/dev/mi-grupo/fotos"), "/dev/volumen1/volumen2")
        self.assertEqual(rules.volume("mi--grupo-fotos_rimage_0"), "volumen1-volumen2_rimage_0")


class TestTwiceIsOnce(unittest.TestCase):
    """Whatever the text: names, words and separators, thrown together."""

    PIECES = ("/mnt/Zorro", "/mnt/Mis fotos/a", "/dev/mapper/zorro-root", "/dev/sda1", "/usr/lib/x",
              "/dev/disk/by-label/A,B", "LABEL=Zorro", 'LABEL="Mi disco"', "uuid=7A3C-9E1B",
              r"\\nas\Fotos", "//nas/x", "nas:/x", "mnt-Zorro.mount", r"dev-disk-by\x2dlabel-Z.swap",
              "cups.service", f"wg{AT}casa.service", "md_zorro", "198.51.100.7", "1.2.3.4", "fe80::1",
              "00:00:5e:00:53:01", "ro", "ext4", "subvol=@zorro", "rootflags=", "root=", "-5", "12",
              "0x1f", "Ana", "…", "sda1", "http://nas/x", "/media/unidad2/x", "/", "'", '"',
              "/home/ana/x", "/swapfile",
              _uuid(1), _uuid(2).replace("-", r"\x2d"), _uuid(3).replace("-", ""))
    JOINS = (" ", " ", " ", ": ", ", ", " - ", "=", "'", '"', "(", ") ", ":", ",", ".", "")

    def test_it_settles(self):
        rules = FreeText({"/mnt/Zorro": "/media/unidad1"}, user="ana")
        dice = random.Random(20261222)
        for _turn in range(8000):
            text = "".join(dice.choice(self.PIECES) + dice.choice(self.JOINS)
                           for _piece in range(dice.randint(1, 6)))
            once = rules.unit(text)
            self.assertEqual(rules.unit(once), once, text)
            line = " ".join(rules.command_line(text))
            self.assertEqual(" ".join(rules.command_line(line)), line, text)


class TestTheDumpsTextsStay(unittest.TestCase):
    pass


def _check(self, folder):
    """What the machines of the suite really said names nobody: none of it
    is touched."""
    answers = json.loads((folder / "grabado.json").read_text())
    rules = FreeText()
    for unit in (answers.get("systemd") or {}).get("fallidos") or ():
        self.assertEqual(rules.unit(unit), unit)
    swaps = folder / "proc/swaps"
    for swap in swaps.read_text().splitlines()[1:] if swaps.is_file() else ():
        self.assertEqual(rules.path(swap.split()[0]), swap.split()[0])


def _check_names(self, folder):
    """A dump kept from before a rule still has what it covers: no disk,
    volume or subvolume by a name somebody gave it, nor the kernel's line."""
    rules = FreeText()
    line = folder / "proc/cmdline"
    if line.is_file():
        given = " ".join(line.read_text().split())
        self.assertEqual(" ".join(rules.command_line(given)), given)
    mounts = folder / "proc/self/mounts"
    for mount in mounts.read_text().splitlines() if mounts.is_file() else ():
        source, point, _kind, options = mount.split()[:4]
        self.assertEqual((rules.path(source), rules.path(point), rules.mount_options(options)),
                         (source, point, options))
    for name in folder.glob("sys/devices/virtual/block/*/dm/name"):
        self.assertEqual(rules.volume(name.read_text().strip()), name.read_text().strip())
    for block in folder.glob("sys/devices/virtual/block/md*"):
        self.assertEqual(rules.array(block.name), block.name)


per_dump(TestTheDumpsTextsStay, "texts", _check)
per_dump(TestTheDumpsTextsStay, "names", _check_names)


if __name__ == "__main__":
    unittest.main()
