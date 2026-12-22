"""The names somebody gave are covered in a free text, and the system's stay:
the report has to say what failed. Both sides, case by case, and that
cleaning twice gives the same as once: the dump cleans with these rules what
`anonymize` cleans again when it is read, and what changed then left the
report without its annex.

`test_storage_identifiers` follows the names all the way out.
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

# Lines whose every word is needed to know what failed.
SYSTEM_LINES = (
    "BTRFS error (device sda3): devid 2 uuid … is missing",
    "EXT4-fs error (device nvme0n1p2): ext4_lookup:1855: inode #2: comm rsync: bad entry",
    "I/O error, dev sda, sector 5 op 0x0:(READ) flags 0x0 phys_seg 1 prio class 2",
    "XFS (dm-0): log mount/recovery failed: error -117",
    "/dev/sda1: Can't open blockdev",
    "/dev/mapper/cryptroot: Can't lookup blockdev",
    "/dev/mapper/ubuntu--vg-ubuntu--lv: Can't lookup blockdev",
    "Failed to mount dev-binderfs.mount - /dev/binderfs.",
    "Failed to mount boot-efi.mount - /boot/efi.",
    "Failed to mount Kernel Configuration File System.",
    "FAT-fs (sdb1): Volume was not properly unmounted. Some data may be corrupt.",
    "Failed to open /sys/fs/cgroup/system/uid_0/pid_195/cgroup.procs: No such file or directory",
    "write 1 to /proc/sys/net/core/bpf_jit_enable FAILED",
    "Could not start service 'x' as part of class 'hal': Cannot find "
    "'/vendor/bin/hw/android.hardware.audio@2.0-service': No such file or directory",
    "iwlwifi 0000:01:00.0: firmware version 1.2.3.4 failed to load",
    "ACPI BIOS Error (bug): Could not resolve symbol [\\_SB.PCI0.SBRG.EC0], AE_NOT_FOUND "
    "(20251212/psargs-365)",
    "md: md_import_device returned -22", "md/raid1:md127: Disk failure on sda1",
    "Hardware name: Gigabyte Technology Co., Ltd. B550M AORUS ELITE/B550M AORUS ELITE",
    "usb 5-2.2.4.4: can't set config #1, error -32", "nvme0n1: 127.0.0.1:4420 failed",
    "See https://docs.kernel.org/admin-guide/bug-hunting.html",
    # A device of the tree a board's firmware gives, as the kernel names it.
    "/soc/mmc@7e300000: could not find phandle",
    "OF: /axi/pcie@1000110000/pcie@0,0: Missing device_node",
    "/cpus/cpu@0: missing enable-method property", "/reserved-memory/linux,cma: no size",
    # What a file system's message has in quotes, and no name.
    "BTRFS error (device sda3): subvol '@home' does not match subvolid 257",
    "BTRFS error (device sda3): '@/.snapshots' is not a valid subvolume",
    "BTRFS error: unrecognized mount option 'nospace_cash'",
    "vboxsf: Count not load 'utf8' nls",
    "libceph: auth protocol 'cephx' msgr authentication failed: -1",
    "device-mapper: ioctl: Unable to remove open device dm-3",
    "device-mapper: ioctl: only supply one of name or uuid, cmd(3)",
    # A server that isn't somebody's, or without its name.
    "NFS: v4 server returned a bad sequence-id error!",
    "CIFS: VFS: Autodisabling the use of server inode numbers",
    "Bluetooth: server not found", "PDM: error adding server 7",
    "Timed out mounting FUSE Control File System.",
    "Failed to mount POSIX Message Queue File System.",
    "Failed unmounting boot-efi.mount - /boot/efi.",
    # A file with the number of its line.
    "/etc/fstab:9: Failed to parse mount option.",
    "Failed to parse /etc/crypttab:3, ignoring.",
    "/etc/systemd/system/docker.service:12: Unknown key 'Limit' in section [Service]")

PRIVATE_LINES = {
    "/etc/systemd/system/mnt-Zorro.mount:7: Unknown key": "/etc/systemd/system/mnt-….mount:7: "
                                                          "Unknown key",
    "/mnt/zorro/fstab:9: bad line": "/mnt/…:9: bad line",
    # Linux 6.16's, with the file each is in; systemd v258's, at the end.
    "vboxsf: Host rejected mount of 'Fotos de Zorro' with error -71":          # fs/vboxsf/super.c
        "vboxsf: Host rejected mount of '…' with error -71",
    "vboxsf: Host rejected mount of 'L'Zorro 'uno' dos' with error -71":
        "vboxsf: Host rejected mount of '…' with error -71",
    "NFS: Server nas-zorro reports our clientid is in use":                    # fs/nfs/nfs4state.c
        "NFS: Server … reports our clientid is in use",
    "NFS: migration recovery failed (server nas-zorro)":
        "NFS: migration recovery failed (server …)",
    "NFS: volatile file handles not supported (server nas.zorro)":
        "NFS: volatile file handles not supported (server …)",
    "NFS: Broken NFSv4 server nas-zorro is returning a delegation":            # fs/nfs/nfs4proc.c
        "NFS: Broken NFSv4 server … is returning a delegation",
    "NFS: state manager failed on NFSv4 server zorro with error 13":
        "NFS: state manager failed on NFSv4 server … with error 13",
    "BTRFS error (device sda3): subvol '@zorro' does not match subvolid 257":  # fs/btrfs/super.c
        "BTRFS error (device sda3): subvol '…' does not match subvolid 257",
    "BTRFS error (device sda3): 'Mis fotos' is not a valid subvolume":
        "BTRFS error (device sda3): '…' is not a valid subvolume",
    "BTRFS error: unrecognized mount option 'subvolume=zorro'":
        "BTRFS error: unrecognized mount option 'subvolume=…'",
    "overlayfs: failed to resolve 'zorro/upper': -2":                          # fs/overlayfs
        "overlayfs: failed to resolve '…': -2",
    r"CIFS: VFS: parse_dfs_referrals: [path=\nas\zorro uno] num_referrals must be at least > 0, "
    "but we got 0":                                                            # fs/smb/client/misc.c
        "CIFS: VFS: parse_dfs_referrals: [path=…] num_referrals must be at least > 0, but we got 0",
    r"CIFS: VFS: \\nas\IPC$ smb2_get_dfs_refer: failed to parse DFS referral \nas\zorro: -2":
        r"CIFS: VFS: \\…: failed to parse DFS referral …: -2",                  # smb2ops.c
    "CIFS: bad ip= option (nas-zorro)": "CIFS: bad ip= option (…)",            # fs_context.c
    "device-mapper: ioctl: Unable to rename non-existent device, zorro to mi fotos":
        "device-mapper: ioctl: Unable to rename non-existent device, … to …",  # drivers/md/dm-ioctl.c
    "device-mapper: ioctl: Unable to change name on mapped device zorro to one that already "
    "exists: fotos": "device-mapper: ioctl: Unable to change name on mapped device … to one that "
                     "already exists: …",
    "device-mapper: ioctl: Invalid ioctl structure: uuid CRYPT-PLAIN-zorro, name zorro, dev fd05":
        "device-mapper: ioctl: Invalid ioctl structure: uuid …, name …, dev fd05",
    'VFS: Cannot open root device "zorro" or unknown-block(0,0): error -6':    # init/do_mounts.c
        'VFS: Cannot open root device "…" or unknown-block(0,0): error -6',
    "CIFS: VFS: \\\\🦊zorro\\fotos BAD_NETWORK_NAME": "CIFS: VFS: \\\\…",
    "Device '/dev/sda3' matches both crypttab 'zorro' and 'mi zorro'":         # cryptsetup-generator
        "Device '/dev/sda3' matches both crypttab '…' and '…'",
    "Timed out mounting Disco Zorro.": "Timed out mounting ….",                # src/core/mount.c
    "Failed unmounting Disco Zorro.": "Failed unmounting ….",
    "Timed out unmounting Disco Zorro.": "Timed out unmounting ….",
    "Failed to activate swap Disco Zorro.": "Failed to activate swap ….",      # src/core/swap.c
    "Failed to start Integrity Protection Setup for zorro.":                   # integritysetup
        "Failed to start Integrity Protection Setup for ….",
    "Failed to start Verity Integrity Protection Setup for zorro.":
        "Failed to start Verity Integrity Protection Setup for ….",
    # Where a path ends there is no telling: the words after it stay only
    # if they are the message's.
    "/mnt/Mis fotos is not a mount point": "/mnt/… is not a mount point",
    "mount /mnt/Fotos de Ana to /media/x failed: Permission denied":
        "mount /mnt/… to /media/… failed: Permission denied",
    "open('/run/media/ana/Mis fotos/a', O_RDONLY) -> No such file or directory":
        "open('/run/media/…', O_RDONLY) -> No such file or directory",
    r"CIFS: VFS: \\nas-de-ana\Fotos has not responded in 180 seconds. Reconnecting...":
        r"CIFS: VFS: \\… has not responded in 180 seconds. Reconnecting...",
    "CIFS: Attempting to mount //nas-de-ana/Fotos": "CIFS: Attempting to mount //…",
    "nfs: server zorro not responding, still trying":
        "nfs: server … not responding, still trying",
    "nfs: server 198.51.100.4 not responding, timed out":
        "nfs: server … not responding, timed out",
    "connection to 2001:db8::7 lost": "connection to … lost",
    "EXT4-fs error (device sda1): ext4_x:18: inode #2: comm rsync: path /mnt/A/Fotos de Ana/y: "
    "bad entry": "EXT4-fs error (device sda1): ext4_x:18: inode #2: comm rsync: path /mnt/…: "
                 "bad entry",
    "BTRFS warning (device sda3): checksum error at logical 12 on dev /dev/sda3, physical 1, "
    "links 1 (path: Fotos/de Ana/x.jpg)":
        "BTRFS warning (device sda3): checksum error at logical 12 on dev /dev/sda3, physical 1, "
        "links 1 (path: …)",
    f"Failed to start wg-quick{AT}casa.service - WireGuard via wg-quick(8) for casa.":
        "Failed to start wg-quick@….service - … …(…) for ….",
    "Failed to start copia.service - Copia de las fotos de Ana.":
        "Failed to start copia.service - ….",
    "Dependency failed for Cryptography Setup for Zorro.":
        "Dependency failed for Cryptography Setup for ….",
    "md/raid1:md_zorro: Disk failure on sda1": "md/raid1:md_…: Disk failure on sda1",
    "mpt3sas_cm0: sas_address(0x5" + "000c500a1b2c3d4), phy(0)": "mpt3sas_cm0: sas_address(…), phy(0)",
    "Timed out waiting for device SAMSUNG_SSD Zorro.": "Timed out waiting for device ….",
    "Failed to mount Disco Zorro.": "Failed to mount ….",
    "Volume group zorro not found": "Volume group … not found",
    "bad PARTUUID 9c7e41d2-03 in table": "bad PARTUUID … in …",
    "cannot import 'zorro': no such pool": "cannot import '…': no such pool",
    "NFS: nas.casa:/export/fotos: permission denied": "NFS: …:/…: permission denied",
    "virtio-fs: tag <zorro> not found": "virtio-fs: tag <…> not found",
    "BTRFS error (device sda3): mount failed, subvol=/@fotos":
        "BTRFS error (device sda3): mount failed, subvol=/…",
    "/dev/fotos_ana: Can't open blockdev": "/dev/…: Can't open blockdev",
    "Unknown volume 'Mis fotos' in table": "Unknown volume '…' in table",
    "Kernel command line: quiet root=/dev/sda2 LABEL=Zorro":
        "Kernel command line: quiet root=… LABEL=…"}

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
    r"initrd=\EFI\Linux\initrd.img", "rootflags=subvol=/@", "rootfstype=btrfs", "resume_offset=1234",
    "mitigations=off", "amdgpu.ppfeaturemask=0xffffffff", "nvidia-drm.modeset=1", "vt.handoff=7",
    "archisosearchuuid=2026-11-23-00-22-34-00", "archisolabel=ARCH_202611", "username=mint",
    "console-setup/layoutcode=eu", "quiet,nova_core,nova_core", "rd.luks.options=discard",
    "systemd.unit=multi-user.target", 'dyndbg="file drivers/usb/* +p"', "rd.lvm=0", "root=")
PRIVATE_PARAMETERS = {
    "real_root=/dev/mapper/zorro": "real_root=/dev/mapper/…",
    "real_root=/dev/mapper/cryptroot": "real_root=/dev/mapper/cryptroot",
    "mount.usr=/dev/zorro/usr": "mount.usr=/dev/…/usr",
    "cow_label=Zorro": "cow_label=…", "label=Zorro": "label=…", "x=uuid=7A3C-9E1B": "x=uuid=…",
    "systemd.mount-extra=LABEL=Zorro:/mnt/Fotos:ext4:ro":
        "systemd.mount-extra=LABEL=…:/mnt/…:ext4:ro",
    "x=/dev/disk/by-label/Fotos,Zorro,ro": "x=/dev/disk/by-label/…,…,ro",
    'x="LABEL=Mi disco zorro"': 'x="LABEL=…"', '"root=LABEL=Mi disco"': "root=…",
    "rootflags=subvol=@fotos,noatime": "rootflags=subvol=…,noatime",
    "rootflags=noatime,subvol=L'zorro(2),compress=zstd":
        "rootflags=noatime,subvol=…,compress=zstd",
    'rootflags="subvol=Mi disco,ro" quiet': 'rootflags="subvol=…,ro" quiet',
    "init=/home/ana/init": "init=/home/…", "username=ana": "username=…",
    "url=http://nas.casa/x": "url=http://…", "iscsi=198.51.100.7": "iscsi=…"}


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

    def test_lines(self):
        self._check(self.rules.line, SYSTEM_LINES, PRIVATE_LINES)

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
        self.assertEqual(rules.line("error on /mnt/Mis fotos/a/b: bad"),
                         "error on /media/unidad1/…: bad")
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
              r"\\nas\Fotos", "//nas/x", "mnt-Zorro.mount", r"dev-disk-by\x2dlabel-Z.swap",
              "cups.service - CUPS", f"wg{AT}casa.service", "md_zorro",
              "server zorro not responding", "198.51.100.7", "version 1.2.3.4", "fe80::1", "00:00:5e:00:53:01", "label Zorro",
              "is", "failed", "to", "mount", "error", "-5", "12", "0x1f", "Ana", "…", "sda1", "(path: a b)",
              "http://nas/x", "command line: root=/dev/sda", "/media/unidad2/x", "Pool 'zorro'",
              "/", "'", '"', "/home/ana/x", "/swapfile", "Cryptography Setup for Zorro",
              _uuid(1), _uuid(2).replace("-", r"\x2d"), _uuid(3).replace("-", ""))
    JOINS = (" ", " ", " ", ": ", ", ", " - ", "=", "'", '"', "(", ") ", ":", ",", ".", "")

    def test_it_settles(self):
        rules = FreeText({"/mnt/Zorro": "/media/unidad1"}, user="ana")
        dice = random.Random(20261222)
        for _turn in range(6000):
            text = "".join(dice.choice(self.PIECES) + dice.choice(self.JOINS)
                           for _piece in range(dice.randint(1, 6)))
            for name in ("line", "unit", "command_line"):
                rule = getattr(rules, name)
                if name == "command_line":
                    rule = lambda t: " ".join(rules.command_line(t))  # noqa: E731
                once = rule(text)
                self.assertEqual(rule(once), once, (name, text))


class TestTheDumpsTextsStay(unittest.TestCase):
    pass


def _check(self, folder):
    """What the machines of the suite really said names nobody: none of it
    is touched."""
    answers = json.loads((folder / "grabado.json").read_text())
    rules = FreeText()
    for unit in (answers.get("systemd") or {}).get("fallidos") or ():
        self.assertEqual(rules.unit(unit), unit)
    zeros = "00000000-0000-0000-0000-000000000000"
    for line in (answers.get("kernel") or {}).get("errores") or ():
        self.assertEqual(rules.line(line), line.replace(zeros, "…"))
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
