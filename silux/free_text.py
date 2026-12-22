"""Take out of a free text the names somebody gave: their disks, volumes and
folders, their other machines, themselves.

A free text is what the kernel, systemd or whoever set the machine up wrote:
a kernel error, a failed unit's name, a path, the kernel's command line. The
anonymous snapshot (`privacidad.anonymize`) and the dump (`volcado`) clean it
here, both: with a rule each, what the dump left `anonymize` still covered,
and the report went without its annex.

The rule: what is known to be the system's stays, and the rest is «…», or its
number where there is one («/media/unidad1», «volumen2»). What failed, on
which kernel device and with what file system is always the system's, so an
error still says it. Cleaning twice gives the same as once.

Limits: a service somebody wrote goes by its name, which nothing tells from a
package's, less the user's name, a UUID or a path in it; and in a message, a
name nothing announces (no path, no «label», no quotes after «pool») is a word
like any other, as is what follows a «: » inside a name.
"""

from __future__ import annotations

import ipaddress
import re
from typing import Callable, Mapping, Optional

HIDDEN = "…"
# What goes in place of a mount point, a volume and a disk somebody named.
MOUNT = "/media/unidad{}"
VOLUME = "volumen{}"
DISK = "disco{}"
USER = "usuario"
_NUMBERED_MOUNT = re.compile(r"(/media/unidad\d+)(/.*)?", re.S)
_NUMBERED_VOLUME = re.compile(r"volumen\d+")

# The mount points the system sets, which say nothing about anyone. The rest
# carry the user's name or the label someone gave a disk:
# `/run/media/<user>/PHOTOS`, `/home/<user>/data`. The FHS 3.0's folders and
# what the distributions and their packages mount on their own: systemd's API
# file systems (units/*.mount), the Raspberry Pi's firmware, Snapper's
# snapshots, OSTree, and the containers', virtual machines' and Flatpak's.
_SYSTEM_MOUNTS = frozenset((
    "/", "/boot", "/boot/efi", "/boot/firmware", "/boot/grub", "/efi", "/home", "/root",
    "/usr", "/usr/local", "/var", "/var/log", "/var/log/audit", "/var/lib", "/var/cache",
    "/var/tmp", "/var/spool", "/var/crash", "/var/home", "/var/opt", "/var/swap",
    "/opt", "/srv", "/tmp", "/nix", "/nix/store", "/gnu", "/gnu/store", "/snap", "/swap",
    "/recovery", "/mnt", "/media", "/.snapshots", "/home/.snapshots", "/sysroot", "/ostree",
    "/run", "/run/lock", "/run/media", "/run/user", "/run/shm", "/run/initramfs",
    "/dev", "/dev/shm", "/dev/pts", "/dev/hugepages", "/dev/mqueue", "/dev/binderfs",
    "/proc", "/proc/sys/fs/binfmt_misc", "/sys",
    *(f"/var/lib/{name}" for name in (
        "docker", "containers", "containerd", "libvirt", "libvirt/images", "machines",
        "portables", "flatpak", "snapd", "snapd/snap", "lxc", "lxd", "incus", "waydroid",
        "pacman", "dpkg", "rpm", "postgresql", "mysql", "mongodb", "nfs/rpc_pipefs")),
))
# A snap is mounted at /snap/<package>/<revision>, on Fedora and Arch under
# /var/lib/snapd: a package's name is everyone's. And a session's own folder.
_SNAP_MOUNT = re.compile(r"(?:/var/lib/snapd)?/snap/[a-z0-9][a-z0-9-]*/(?:\d+|current|x\d+)"
                         r"|/run/user/\d+(?:/(?:doc|gvfs))?")


def is_system_mount(path: str) -> bool:
    """Whether the system set this mount point, which names nobody."""
    return path in _SYSTEM_MOUNTS or bool(_SNAP_MOUNT.fullmatch(path))


# Folders whose own name is the system's, and what is in them may not be.
_SYSTEM_FOLDERS = _SYSTEM_MOUNTS | {
    "/etc", "/etc/fstab", "/etc/crypttab", "/etc/mdadm.conf", "/etc/mdadm/mdadm.conf",
    "/etc/systemd", "/etc/systemd/system", "/etc/udev", "/etc/udev/rules.d",
    "/etc/modprobe.d", "/etc/modules-load.d", "/etc/NetworkManager", "/run/systemd",
    "/run/systemd/system", "/run/systemd/transient", "/run/systemd/generator",
    "/run/systemd/generator.early", "/run/systemd/generator.late", "/run/udev",
    "/run/udev/data", "/run/credentials", "/var/lib/systemd", "/var/log/journal",
}
# Trees only a package writes to, and the kernel's: whole. Android's too, as
# Waydroid logs its errors in the kernel's.
_PACKAGED = re.compile(r"/(?:usr(?!/local(?:/|$))|lib|lib32|lib64|libx32|bin|sbin|sys|proc|vendor"
                       r"|system|system_ext|product|odm|apex)(?=/|$)")
# The tree of devices a board's firmware gives, whose nodes the kernel writes as
# paths: the root nodes of the Devicetree Specification v0.4 (chapter 3), the
# ones its boards put the buses under, and any with an address.
_DEVICE_TREE = re.compile(r"/(?:soc|cpus|chosen|aliases|memory|reserved-memory|firmware|clocks"
                          r"|thermal-zones|axi|scb|[a-z][a-z-]*(?=@[0-9a-f]{6}))"
                          r"(?:@[0-9a-f]+)?(?=/|$)")
# A swap file by the names the installers and the guides give it, on any disk:
# Ubuntu's /swap.img, Debian's and Arch's /swapfile, btrfs' /swap/swapfile,
# Raspberry Pi OS' /var/swap.
_SWAP_LAST = re.compile(r"/(?:swap(?:file)?\d*|swap\.img|swapfile\.img)$")

# What the kernel and its drivers name in /dev (Linux 6.16,
# Documentation/admin-guide/devices.txt), with the links udev adds to them.
_KERNEL_DEVICE = re.compile(r"""
    (?:sd|hd|vd|xvd|ub)[a-z]{1,3}\d* | nvme\d+(?:c\d+)?(?:n\d+(?:p\d+)?)? | nvme-fabrics
  | ng\d+n\d+ | mmcblk\d+(?:boot\d+|rpmb|gp\d+)?(?:p\d+)? | mtd(?:block)?\d+(?:ro)?
  | (?:sr|scd|loop|zram|ram|nbd|bcache|zd|rbd|fd|sg|st|nst|pmem|ubi|drbd)\d+(?:p\d+|_\d+)?
  | (?:dm-|md|md_d)\d+(?:p\d+)?
  | root | nfs | cdrom | cdrw | dvd | dvdrw | (?:loop|btrfs|autofs|cuse|rtc|fuse)(?:-control)?
  | tty[A-Za-z]{0,4}\d* | console | ptmx | vcs\w* | hvc\d+ | lp\d+ | parport\d+
  | (?:hidraw|video|media|cec|i2c-|spidev|gpiochip|watchdog|rtc|ptp|pps|mei|tpm|tpmrm|ipmi|js|event
     |mouse|usblp|usbmon|vfio|fb|kfd|mcelog|cuse|snapshot|iio:device)[\d.]*
  | nvidia[\w-]* | kvm | null | zero | full | u?random | kmsg | mem | port | fuse | ntsync
  | uinput | uhid | rfkill | cpu_dma_latency | hpet | userfaultfd | udmabuf | sgx_\w+
  | (?:|hw|vnd)binder | ashmem | vhost-(?:net|vsock) | vsock | sev(?:-guest)? | tdx_guest
  | disco\d+
""", re.VERBOSE)
# The kernel's and udev's own folders in /dev.
_DEVICE_FOLDERS = frozenset((
    "input", "snd", "dri", "bus", "pts", "net", "vfio", "cpu", "block", "char", "dma_heap",
    "infiniband", "serial", "v4l", "media", "usb", "accel", "binderfs", "hugepages", "mqueue",
    "raw", "nvidia-caps"))
# Of udev's links to a disk, the ones that say only where it is plugged or
# what the system made of it: systemd v258's by-diskseq and by-designator,
# SteamOS' by-partsets. by-path too, unless the path is an address in a
# network or a WWN.
_DISK_PLACE = re.compile(r"by-diskseq/[\dp-]+|by-designator/[\w-]+"
                         r"|by-partsets/(?:self|other|shared|all|A|B)/[a-z]+(?:-[AB])?"
                         r"|by-path/(?!.*(?:ip-|iscsi|fc-|sas-|0x|eui\.|naa\.|nqn|iqn))[\w.:+-]+")

# Volumes' names that are an installer's or a tool's, whole. One missing here
# goes by its number, which says as much; none is told to be unknown.
_KNOWN_VOLUME = re.compile(r"""
    # udisks 2.12.1 (src/udiskslinuxblock.c) and blivet (blivet/formats/
    # luks.py), so Anaconda: the volume's own UUID, which goes by its
    # substitute.
    luks-(?:[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}|…)
    # Debian's: partman-crypto, lib/crypto-base.sh.
  | (?:(?:sd|hd|vd|xvd)[a-z]{1,2}\d+|nvme\d+n\d+p\d+|mmcblk\d+p\d+|md\d+(?:p\d+)?)_crypt
    # Ubuntu Server's, by curtin (curtin/block/lvm.py).
  | dm_crypt-\d+
    # openSUSE's, by yast-storage-ng (src/lib/y2storage/encryption.rb).
  | cr_(?:root|home|swap|var)|cr-auto-\d+
    # A live Fedora's, by dracut (dmsquash-live).
  | live-(?:base|rw|osimg-min|overlay-pool)
  | control|ventoy|VentoyPart|mpath[a-z]{1,3}
""", re.VERBOSE)
# And part by part: LVM writes «<group>-<volume>», a dash within either twice.
_KNOWN_PART = re.compile(r"""
    # Groups: subiquity 26.10's «ubuntu-vg» (server/controllers/storage.py)
    # and «lv-0», ubiquity's «vgubuntu», partman-auto-lvm's «<host>-vg»
    # (lib/auto-lvm.sh) with a distribution's name for host, Anaconda's
    # product (blivet/blivet.py) alone or with its live system's host name,
    # pve-installer's «pve» (Proxmox/Install.pm), archinstall 3.0.0's
    # «ArchinstallVg» (lib/disk/default_layouts.py), openSUSE's «system».
    ubuntu-vg(?:-\d+)? | vg(?:ubuntu|kubuntu|xubuntu|lubuntu|mint) | vg\d* | lv-?\d+
  | (?:debian|ubuntu|mint|kali|raspberrypi|fedora|rhel|centos|cs|rl|almalinux|ol|nobara
      |archlinux|gentoo|nixos|proxmox)(?:-vg)?
  | (?:fedora|rhel|centos|cs|rl|almalinux|ol)_(?:fedora|localhost(?:-live)?)(?:\d+)?
  | pve | system | ArchinstallVg | MyVolGroup
    # Volumes: named after what is mounted there.
  | root | home | swap(?:_?\d+)? | var(?:_(?:log|tmp|cache|lib|spool|crash))? | tmp | srv | opt
  | usr | boot | data | log | ubuntu-lv | pool\d+ | (?:vm|base)-\d+-(?:disk|cloudinit)(?:-\d+)?
    # LUKS': Pop!_OS' cryptdata and cryptswap (distinst 0.3.2), the guides' for
    # each distribution (ArchWiki «dm-crypt», the NixOS manual).
  | crypt(?:root|home|swap|data|lvm|boot|var|ed)? | luks | enc
    # ZFS pools and what holds the system in them: OpenZFS' root on ZFS
    # guides, Proxmox VE's, CachyOS' (cachyos-calamares, modules/zfs/zfs.conf).
  | rpool | bpool | zroot | zpool | zpcachyos | ROOT | BOOT | pve-1
    # The layers LVM puts under a volume (lvm2, lib/metadata).
  | real | cow | v?t?pool | [ct](?:data|meta) | cvol
""", re.VERBOSE)
_LAYER = re.compile(r"(.+?)(_(?:tdata|tmeta|cdata|cmeta|corig|cvol|vdata|wcorig|mlog"
                    r"|(?:rimage|rmeta|mimage)_\d+))", re.S)
_ONE_DASH = re.compile(r"(?<!-)-(?!-)")
# A RAID by its name (mdadm's «CREATE names=yes»): «md_photos», but not the
# kernel's own modules and functions.
_NAMED_ARRAY = re.compile(r"(?<![\w.-])md_(?!(?:mod|cluster|linear|multipath|faulty|bitmap|d\d+"
                          r"|import_device)\b|\w+(?:\+0x|\())([\w.-]*[\w-]|…)")
_ARRAY_PART = re.compile(r"(.*\d)(p\d+)")

# btrfs' subvolumes, piece by piece: the ones the installers make (Calamares',
# Anaconda's, archinstall's, YaST's, CachyOS', NixOS' and Snapper's), named
# after what is mounted there.
_SUBVOLUME_WORD = (r"root(?:fs)?|home|var|lib|log|cache|tmp|spool|crash|srv|opt|usr|local|nix|store"
                   r"|gnu|pkgs?|swap|boot|efi|grub2?|x86_64-efi|i386-pc|persist(?:ent)?|games|images"
                   r"|libvirt|docker|containers?|machines|portables|flatpak|waydroid|mysql|mariadb"
                   r"|pgsql|named|mailman|opensuse|ssh|sddm|gdm|plm|lightdm|snapshots?|\d+")
_SUBVOLUME = re.compile(rf"@|@?[._-]?(?:{_SUBVOLUME_WORD})(?:[_-](?:{_SUBVOLUME_WORD}))*")
# Where its name ends: in a message, at a sign; in a mount's field, where it is
# the last (Linux 6.16, fs/btrfs/super.c, btrfs_show_options), at its end,
# whatever signs it has; in `rootflags=`, at the comma of the next option.
_SUBVOLUME_OPTION = re.compile(r"\b(subvol=)([^\s,'\";)]+)")
_SUBVOLUME_LAST = re.compile(r"((?:^|,)subvol=)(.+)$", re.S)
_SUBVOLUME_FLAG = re.compile(r"\b(subvol=)([^,\"]+)")

# Names by themselves, whatever is around: UUIDs, also as systemd escapes
# them in a unit; a RAID's, an ID of 128 bits without dashes; a WWN.
_IDENTIFIERS = re.compile(r"""
    (?<![0-9a-fA-F])[0-9a-fA-F]{8}(?P<sep>-|_|\\+x2d)[0-9a-fA-F]{4}(?P=sep)[0-9a-fA-F]{4}
        (?P=sep)[0-9a-fA-F]{4}(?P=sep)[0-9a-fA-F]{12}(?![0-9a-fA-F])
  | (?<![0-9a-fA-F:])[0-9a-fA-F]{8}(?::[0-9a-fA-F]{8}){3}(?![0-9a-fA-F:])
  | (?<![0-9a-fA-F])[0-9a-fA-F]{32}(?![0-9a-fA-F])
  | (?<=naa\.)[0-9a-fA-F]{16,32}\b | (?<=eui\.)[0-9a-fA-F]{16,32}\b
  | (?<=iqn\.)[^\s'",;]+ | (?<=nqn\.)[^\s'",;]+
  | (?<=wwn-)0x[0-9a-fA-F]+ | \b0x5[0-9a-fA-F]{15}\b
""", re.VERBOSE)
_IPV4 = re.compile(r"(?<![\w.-])(?:\d{1,3}\.){3}\d{1,3}(?![\w-]|\.\d)")
_IPV6 = re.compile(r"(?<![\w:.])(?:[0-9a-fA-F]{0,4}:){2,7}[0-9a-fA-F]{0,4}(?![\w:])")
# Four numbers after one of these are a version's: «GuC firmware 70.13.1.0».
_VERSION_BEFORE = re.compile(r"(?i)(?:\b(?:ver|version|fw|firmware|rev|revision|build|driver|release"
                             r"|api|v)[\s:=.(]*)$")
_PUBLIC_SITES = re.compile(r"(?:[\w-]+\.)*(?:kernel\.org|freedesktop\.org|systemd\.io|debian\.org"
                           r"|ubuntu\.com|redhat\.com|github\.com|intel\.com|amd\.com|nvidia\.com)")

# systemd's units (systemd.unit(5)).
_UNIT_KINDS = r"(?:mount|automount|swap|device|service|socket|path|timer|target|slice|scope)"
_UNIT = rf"[\w…][\w…:.\\@+-]*\.{_UNIT_KINDS}(?![\w-])"
_UNIT_FOLDER = re.compile(rf"({_UNIT})(\.(?:wants|requires|upholds|d))?")
# The ones named after a path, and the services that carry one or a volume's
# name: lvm2 (udev/69-dm-lvm.rules.in), nixpkgs 25.05 (tasks/filesystems/
# zfs.nix and btrfs.nix, config/swap.nix).
_PATH_KINDS = frozenset(("mount", "automount", "swap", "device"))
_AFTER_A_VOLUME = re.compile(
    r"(lvm-activate-|zfs-(?:import|sync|load-key)-)(?!(?:cache|scan)$)(.+)", re.S)
_AFTER_A_PATH = re.compile(r"(btrfs-scrub-|mkswap-|.*?-(?=(?:mnt|run-media)-))(.+)", re.S)
_IS_A_PATH = re.compile(r"(?:mnt|run-media|var-home|dev-disk|dev-mapper)-")

# After a name somebody gave, there is no telling where it ends: a label can
# have spaces. So until the message goes on («: »), only the words the kernel
# and systemd use are left, and the kernel's names. None is a word to call a
# disk by.
_WORDS = frozenset("""
    a after already an and any are as at bad be because been before by can cannot can't could
    couldn't corrupt corrupted corruption delayed denied dependency device devid did does doesn't
    duplicate during entry error errors exist exists expected fail failed failing failure fallback
    find for found fs from fsck fstype generation had has have id ignored ignoring in inode input
    invalid is it its journal load logical lookup lost main missing mode mount mounted mounting
    no not of offline offset ok on online only open opened opening operation option options or
    out output out-of-range over permission physical point process read readonly read-only reading reason
    reconnecting recovery refused remount remounting replay required resolve respond responded
    responding response retry retrying return returned root scanned sector seconds seek send
    sesssetup shutdown skipped skipping specified starting stat still superblock support supported
    system that the there this timed timeout timer to too transid tree trying type umount unable
    unexpected unit unknown unknown-block unmount unmounted unrecognized unsupported until up use
    used using version waiting was were while will with without write writing wrong
    ext2 ext3 ext4 xfs btrfs bcachefs f2fs jfs reiserfs vfat fat msdos exfat ntfs ntfs3 fuseblk
    zfs zfs_member iso9660 udf squashfs erofs overlay tmpfs nfs nfs4 cifs smb3 9p virtiofs
    crypto_luks lvm2_member swapfs auto none hd live
    ro rw sync async atime noatime relatime nodiratime lazytime discard nodiscard nodev nosuid
    noexec suid exec dev nofail noauto user nouser defaults _netdev luks readahead allow-discards
    same-cpu-crypt no-read-workqueue no-write-workqueue tries timeout subvol subvolid compress
    zstd lzo
""".split())
# Words around which there are no spaces.
_KNOWN_TOKEN = re.compile(
    r"…|-?\d{4}(?:-\d\d){6}"           # an ISO 9660's «UUID», its date
    r"|ARCH_\d{6}"                     # archiso's label (configs/releng/profiledef.sh)
    r"|x-systemd\.[a-z.-]+")
_NUMBER = re.compile(r"[-+#]?(?:0x[0-9a-fA-F]{1,11}|\d{1,12})%?")
_IN_A_NAME = re.compile(rf"(?P<path>/[^\s'\",;()\[\]<>:]*)|(?P<unit>{_UNIT})"
                        r"|(?P<word>[^\s'\",;()\[\]<>=:]+)")
_TOKEN = re.compile(r"(?:[^\s'\"`,;()\[\]<>:]|:(?=[^\s'\"`,;()\[\]<>/]))+")
_PATH_ENDS = re.compile(r"(?=/|[.!?=]*(?:[\s'\"`,;()\[\]<>:]|$))")
_LINE_NUMBER = re.compile(r"(?::\d{1,5}){1,2}$")
# A sentence's own, after a name.
_AFTER_A_NAME = ".!?="
_QUOTES = "'\"`"
_OPENING = re.compile(r"(?<![\w'\"])['\"](?=\S)")
# What the substitutes look like: a text cleaned already is read the same.
_NUMBERED = re.compile(rf"{HIDDEN}|(?<!\w)media[/-]unidad\d+|volumen\d+")

# A file server goes by its name in every message that says «server», but where
# one of these follows, or its number: what the error formats of Linux 6.16
# write there that is no name.
_AFTER_SERVER = (r"(?i:a|addr(?:ess|s)?|and|are|as|at|by|can(?:not)?|certificate|closed|config\w*|did"
                 r"|does|error|failed|failure|for|from|had|has|hostname|if|in|inode|ip|is|key(?:ring)?"
                 r"|list|name|not|of|on|or|path|port|process|reported|reset|responded|response"
                 r"|returned|returns|sent|session|side|socket|state|supports?|that|thread|to|type"
                 r"|version|was|weight|will|with|work|\d+|0x[0-9a-f]+)")
# The messages of a file system, a share or a volume, by how their line begins:
# there, what is in quotes is a name: of a folder of the host (vboxsf), of a
# subvolume (btrfs), of a file.
_FILE_SYSTEM = re.compile(
    r"(?i)(?:[\w.-]+(?:\[\d+\])?: )?(?:btrfs|vboxsf|overlay(?:fs)?|ext[234](?:-fs)?|xfs|jfs|jbd2|f2fs"
    r"(?:-fs)?|bcachefs|ntfs3?(?:-fs)?|exfat(?:-fs)?|fat(?:-fs)?|vfat|udf(?:-fs)?|isofs|hfs(?:plus)?"
    r"|erofs|squashfs|nilfs2?|orangefs|cifs|smb3?|nfsv?4?|nfsd|pnfs|root-(?:nfs|cifs)|lockd|k?afs"
    r"|ceph|libceph|rbd|nbd\d*|9p(?:net\w*)?|virtio-?fs|fuse|netfs|cachefiles|fs-cache|zfs"
    r"|vfs|device-mapper|md)\b"
    # cryptsetup-generator's, of a volume (systemd v258).
    r"|.*\bcrypttab ['\"]")
# But after one of these, it is the message's own word.
_NOT_A_NAME = re.compile(r"(?i)\b(?:option|parameter|nls|not load|io ?charset|codepage|protocol|mode"
                         r"|algorithm|operation|message|type|feature|mapping|transform|tfm|compression"
                         r"|version|target|key|value|event|support for)s? $")
# device-mapper's answers to who names a volume (Linux 6.16,
# drivers/md/dm-ioctl.c): nearly every field is one, so only its own words stay.
_VOLUMES_NAMED = re.compile(r"device-mapper: ioctl: ")
_VOLUMES_WORDS = _WORDS | frozenset("""
    @cancel_deferred_remove adding aligned arguments beyond byte change cmd contain core creating
    data deferred dev dm empty end exceeds extends finding geometry immutable initial inside
    interface interpret ioctl kernel limits mapped message messages mismatch name new next
    no non-existent old one output outside parameters params queue range received remove removed
    rename replace sent set settings size spec split string structure supplied supply table target
    targets terminated type types uuid vs
""".split())

# Where a name may start.
_START = re.compile(rf"""
    (?P<url>\b[a-z][a-z0-9+.-]*://[^\s'",;()<>]*[^\s'",;()<>:.!?=])
  | (?P<server>(?<![\w:/\\])(?:\\\\|//)(?=[^\s\\/'"`,;()<>=:.!?]))
  | (?P<path>(?<![\w.…</])/(?=[^\s/'"])
        |/(?=(?:mnt|run/media|home|dev/(?:disk|mapper|md|zvol))/[^\s/'"]))
  | (?P<tag>(?i:\b\w*(?:uuid|label)=["']?
        |\blabel(?:\ is|:)?\s+["']? |\bserial\ ?(?:number|no\.?)\s*[:=]\s*|\bS/N\s*[:=]\s*
        |\(path:\s* |\bunable\ to\ resolve:?\s+
        |\b(?:pool|volume|volume\ group|dataset|subvolume)(?:\ name)?\s*[:=]?\s*["'](?=\S)
        |\b(?:part)?uuid(?::\s*|\s+)["']?
        |\bcannot\ \w+\ ["'](?=[^\s/]) |\bvolume\s+(?=\S+\s+(?:already|is|has)\b)
        |\bvolume\ group\s+(?=[^\s"']) |\bhostname\s+["']
        # A mount's or a swap's description, where systemd says it instead of
        # its name (v258, src/core/mount.c and swap.c); its own units', and
        # snapd's, say what they mount.
        |\b(?:failed|timed\ out)\ (?:to\ mount|(?:un)?mounting|to\ activate\ swap
            |(?:de)?activating\ swap)\s+(?!/|\S+\.(?:mount|swap)\b|kernel\ |huge\ pages
            |posix\ |fuse\ control|arbitrary\ executable|rpc\ pipe|nfsd\ |temporary\ directory
            |mount\ unit\ for\ )
        |\bmapped\ device\s+ |\bwaiting\ for\ device\s+(?!/|dev-) |\bvirtio-?fs:\ tag\s+<
        # A share of a distributed file system, with one backslash, and a
        # server's name where its address goes (fs/smb/client).
        |\bpath=(?=\\) |\breferral\s+(?=\\) |\bip=\ option\s*\())
  | (?P<host>\b[Ss]erver\s+(?!(?:{_AFTER_SERVER})(?!\w))[\w…][^\s'"`,;()<>=\[\]]*)
    # Of an encrypted volume and of dm-integrity's and dm-verity's.
  | (?P<crypt>(?<=(?:graphy|ection)\ Setup\ for\ )\S[^:]*?(?=\.?$|:\s))
    # «nas:/export», as NFS writes it.
  | (?P<remote>(?<![\w.…/:@-])[\w.@-]*\w(?=:/[^\s/'"]))
  | (?P<unit>(?<![\w./…\\-]){_UNIT})
""", re.VERBOSE)
_COMMAND_LINE = re.compile(r"(?i)(command line(?: parameters)?:? *\"?)(.+)", re.S)


# Kernel parameters whose value names this machine: a disk, an encrypted
# volume, the machine itself or its address, somebody or their password. A
# ZFS root names its pool and dataset, which its owner chose: `rpool`,
# `bootfs` and `zfs-bootfs` for OpenZFS's initramfs script (zfs-2.4.5,
# contrib/initramfs/scripts/zfs), `zfs` for Arch's hook (archzfs,
# src/zfs-utils/zfs-utils.initcpio.hook), and `root`'s own forms.
# `spl.spl_hostid` is the host id the pools are tied to. `ifname` names an
# interface by its address («eth0:b8:27:eb:…») and `BOOTIF` is the address
# PXE booted from («01-b8-27-eb-…»); those, and `rd.*`, `cifsuser` and the
# networks', in dracut.cmdline(7) (dracut-ng 107). `cryptdm` is Alpine's
# (mkinitfs 3.11.1, initramfs-init.in). A device or a label in any other
# parameter is covered by its look.
_IDENTIFYING_PARAMETERS = frozenset((
    "root", "resume", "cryptdevice", "cryptkey", "cryptdm", "rd.luks.uuid", "rd.luks.name",
    "luks.uuid", "luks.name", "rd.luks.key", "rd.luks.partuuid", "rd.luks.serial",
    "rd.md.uuid", "rd.dm.uuid", "rd.lvm.lv", "rd.lvm.vg", "ip", "hostname", "nfsaddrs",
    "systemd.hostname", "systemd.machine_id", "netroot", "nfsroot", "rd.nfs.domain",
    "rd.route", "nameserver", "vlan", "bond", "team", "bridge", "cifsuser", "cifspass",
    "systemd.set_credential", "systemd.set_credential_binary",
    "zfs", "rpool", "bootfs", "zfs-bootfs", "spl.spl_hostid", "ifname", "BOOTIF",
    "ks", "inst.ks", "inst.repo", "inst.stage2", "inst.addrepo"))
_IDENTIFYING_KEY = re.compile(
    r"rd\.(?:iscsi\.(?:initiator|target\.name|target\.ip|username|password|in\.\w+)"
    r"|nvmf\.(?:hostnqn|hostid|discover))|(?:.*[._-])?hostname")
# A person's name or secret, by how the parameter's ends: a live system's
# «username=mint» is everyone's.
_PERSON_KEY = re.compile(r"(?i)(?:.*[._-])?(?:user(?:name|-fullname)?|pass(?:word|wd|phrase)?|ssid|psk)")
# Where the boot loader finds what it starts, in its own file system: only a
# folder of a person's is anyone's there.
_BOOT_FILES = frozenset(("BOOT_IMAGE", "initrd", "init", "rdinit", "ostree"))
_PERSONS_FOLDER = re.compile(r"/(?:home|var/home|mnt|media|run/media|dev)/")
# Quotes keep a value with spaces together (kernel, lib/cmdline.c, next_arg).
_PARAMETER = re.compile(r'(?:[^\s"]|"[^"]*(?:"|$))+')

# The names a login has that are everyone's: a live system's, the first user
# some images come with.
COMMON_LOGINS = frozenset((
    "root", "user", USER, "admin", "administrator", "deck", "pi", "live", "liveuser", "guest",
    "debian", "ubuntu", "mint", "kali", "arch", "fedora", "nixos", "manjaro", "cachyos",
    "systemd", "kernel", "linux", "test", "server", "home", "desktop", "gamer", "steam"))


def _unescaped(text: str) -> str:
    """`\\x20` as the character it is, bytes of UTF-8 included."""
    if "\\x" not in text:
        return text
    return re.sub(rb"\\x([0-9a-fA-F]{2})", lambda m: bytes([int(m.group(1), 16)]),
                  text.encode(errors="replace")).decode(errors="replace")


def unit_path(name: str) -> str:
    """The path in a unit's name (systemd.unit(5): «/» is «-», the rest
    escaped)."""
    raw = re.sub(rb"\\x([0-9a-fA-F]{2})|-",
                 lambda m: bytes([int(m.group(1), 16)]) if m.group(1) else b"/",
                 name.encode(errors="replace"))
    return "/" + raw.decode(errors="replace").strip("/")


def _path_unit(path: str) -> str:
    """A path as a unit's name carries it; «…» stays readable."""
    name = "".join("-" if c == "/" else c if c == HIDDEN or re.fullmatch(r"[A-Za-z0-9:_.]", c)
                   else "".join(f"\\x{byte:02x}" for byte in c.encode(errors="replace"))
                   for c in path.strip("/"))
    return (r"\x2e" + name[1:] if name.startswith(".") else name) or "-"


def _together(text: str) -> str:
    """A name of several words is one «…»."""
    return re.sub(rf"{HIDDEN}(?: {HIDDEN})+(?=[.,;:'\")\]]*(?:\s|$))", HIDDEN, text)


def _closing(text: str, start: int, quote: str) -> Optional[int]:
    """Where the quote opened before `start` closes: a name may have quotes
    of its own, so it is the last one before the next that opens."""
    ends = re.compile(re.escape(quote) + r"(?!\w)")
    found = ends.search(text, start)
    if found is None:
        return None
    another = re.compile(rf"(?<=[\s(=,\[]){re.escape(quote)}(?=\S)").search(text, found.end())
    limit = another.start() if another else len(text)
    last = found.start()
    while (found := ends.search(text, last + 1, limit)) is not None:
        last = found.start()
    return last


class FreeText:
    """The rules, with what is already known of this machine: `mounts`, each
    mount point somebody chose and its substitute; `number`, which gives a
    volume's name its own («volumen1»), without which it is «…»; `user`, the
    person's login."""

    def __init__(self, mounts: Optional[Mapping[str, str]] = None,
                 number: Optional[Callable[[str], str]] = None,
                 user: Optional[str] = None) -> None:
        self.mounts = sorted((mounts or {}).items(), key=lambda item: -len(item[0]))
        self._number = number
        # The same person's, with nothing known of their disks (`_settled`).
        self._plain = FreeText(user=user) if mounts or number else self
        self._user = None
        if user and len(user) >= 3 and user.lower() not in COMMON_LOGINS:
            self._user = re.compile(rf"(?:(?<![0-9A-Za-z])|(?<=\\x[0-9a-fA-F]{{2}})){re.escape(user)}"
                                    r"(?![0-9A-Za-z])", re.I)

    # -- a volume --------------------------------------------------------------

    def part(self, name: str) -> str:
        """A volume group's name, a logical volume's or a pool's."""
        name = _unescaped(name)
        if not name or _KNOWN_PART.fullmatch(name) or _NUMBERED_VOLUME.fullmatch(name):
            return name
        if layer := _LAYER.fullmatch(name):
            return self.part(layer.group(1)) + layer.group(2)
        return self._number(name) if self._number and HIDDEN not in name else HIDDEN

    def volume(self, name: str) -> str:
        """A device-mapper's name, in /dev/mapper."""
        name = _unescaped(name)
        if _KNOWN_VOLUME.fullmatch(name):
            return name
        if _IDENTIFIERS.search(name):
            return self._number(name) if self._number else HIDDEN
        parts = [self.part(piece.replace("--", "-")).replace("-", "--")
                 for piece in _ONE_DASH.split(name)]
        return HIDDEN if self._number is None and set(parts) == {HIDDEN} else "-".join(parts)

    def array(self, name: str) -> str:
        """A block device's name in sysfs: a RAID's may be somebody's."""
        return _NAMED_ARRAY.sub(self._array, name)

    def _array(self, found: re.Match) -> str:
        name, partition = found.group(1), ""
        if split := _ARRAY_PART.fullmatch(name):
            name, partition = split.groups()
        return f"md_{self.part(name)}{partition}"

    def mount_options(self, field: str) -> str:
        """A mount's options, as /proc/mounts writes them, with the subvolume
        btrfs mounts there."""
        return self._subvolumes(_SUBVOLUME_LAST, field)

    def subvolume(self, path: str) -> str:
        """A btrfs' subvolume, by its path in it."""
        return "/".join(piece if not piece or _SUBVOLUME.fullmatch(piece) else self.part(piece)
                        for piece in path.split("/"))

    def _subvolumes(self, option: re.Pattern, text: str) -> str:
        return option.sub(lambda found: found.group(1) + self.subvolume(found.group(2)), text)

    # -- a path ----------------------------------------------------------------

    def path(self, path: str) -> str:
        """An absolute path: whole if it is the system's, and if not the part
        of it that is."""
        for real, new in self.mounts:
            if path == real or path.startswith(real + "/"):
                return new + self._within(path[len(real):])
        if found := _NUMBERED_MOUNT.fullmatch(path):
            return found.group(1) + self._within(found.group(2) or "")
        path = re.sub(r"/{2,}", "/", path)
        whole = path.rstrip("/") or "/"
        if is_system_mount(whole) or _DEVICE_TREE.match(whole):
            return path
        if whole.startswith("/dev/") and whole not in _SYSTEM_FOLDERS:
            return self._device(whole)
        if _PACKAGED.match(whole):
            return self._kernels(path)
        folder = whole
        while folder not in _SYSTEM_FOLDERS and not _SNAP_MOUNT.fullmatch(folder):
            folder = folder.rpartition("/")[0] or "/"
        folder = folder.rstrip("/")
        return folder + self._within(whole[len(folder):], systemd="/systemd" in folder) or "/"

    def table_path(self, field: str) -> str:
        """`path`, for one as /proc's tables write it: its spaces escaped,
        and «(deleted)» after a swap file that is no longer there."""
        from .sysroot import unescape_mount

        written = unescape_mount(field)
        real, deleted = written.removesuffix(" (deleted)"), written.endswith(" (deleted)")
        clean = self.path(real)
        return field if clean == real else clean + (r"\040(deleted)" if deleted else "")

    def _within(self, rest: str, systemd: bool = False) -> str:
        """What is under a folder: in systemd's, units by their own rule; a
        swap file by its name; and the rest covered."""
        if not rest.strip("/"):
            return rest
        parts = rest.strip("/").split("/")
        units = [_UNIT_FOLDER.fullmatch(part) for part in parts]
        if systemd and all(units):
            return "".join(f"/{self._unit(unit.group(1))}{unit.group(2) or ''}" for unit in units)
        if last := _SWAP_LAST.search(rest):
            return last.group() if len(parts) == 1 else f"/{HIDDEN}{last.group()}"
        return f"/{HIDDEN}"

    def _device(self, path: str) -> str:
        parts = path[len("/dev/"):].split("/")
        first, rest = parts[0], parts[1:]
        if not rest and first in ("disk", "mapper", "md", "zvol"):
            return path
        if first == "disk":
            place = "/".join(rest)
            if _DISK_PLACE.fullmatch(place) or not rest[1:]:
                return path
            if re.fullmatch(r"disco\d+", place.partition("/")[2]):
                return path
            kind = rest[0] if re.fullmatch(r"by-[a-z-]+", rest[0]) else HIDDEN
            return f"/dev/disk/{kind}/{HIDDEN}"
        if first == "mapper":
            return f"/dev/mapper/{self.volume('/'.join(rest))}"
        if first == "md":
            name = "/".join(rest)
            return path if re.fullmatch(r"(?:d?\d+|imsm\d+)(?:_\d+)?(?:p\d+)?", name) else (
                f"/dev/md/{self.part(name)}")
        if first == "zvol":
            return "/dev/zvol/" + "/".join(self.part(part) for part in rest)
        if first in _DEVICE_FOLDERS:
            named = next((i for i, part in enumerate(parts) if part in ("by-id", "by-uuid")), None)
            return path if named is None or len(parts) == named + 1 else (
                "/dev/" + "/".join(parts[:named + 1]) + f"/{HIDDEN}")
        if _KERNEL_DEVICE.fullmatch(first):
            return path if not rest else f"/dev/{first}/{HIDDEN}"
        if first == "shm":
            return f"/dev/shm/{HIDDEN}"
        if _NAMED_ARRAY.fullmatch(first) and not rest:
            return f"/dev/{self.array(first)}"
        if len(rest) == 1:                                # a volume group's folder
            return f"/dev/{self.part(first)}/{self.part(rest[0])}"
        return f"/dev/{HIDDEN}"

    def _kernels(self, path: str) -> str:
        """A path of the kernel's or a package's: only what sysfs and /proc
        name after somebody's name."""
        if not path.startswith(("/sys/", "/proc/")):
            return path
        from . import privacidad

        def interface(found: re.Match) -> str:
            name = found.group(2)
            known = name in ("devices", "all", "default") or privacidad.is_substitute(name) or (
                privacidad.is_system_name(name) and not privacidad.MAC_IN_NAME.fullmatch(name)
                and not privacidad.names_a_network(name))
            return found.group(1) + (name if known else HIDDEN)

        path = re.sub(r"^(/sys/(?:.*/)?net/(?:devices/)?|/proc/sys/net/\w+/(?:conf|neigh)/)([^/]+)",
                      interface, path)
        path = re.sub(r"(/kstat/zfs/)([^/]+)(?=/)",
                      lambda found: found.group(1) + self.part(found.group(2)), path)
        return "/".join(self.array(part) for part in path.split("/"))

    # -- a unit ----------------------------------------------------------------

    def unit(self, unit: str) -> str:
        """A systemd unit: without its instance, the name after its «@»,
        which can be a network, a VPN or somebody; and one named after a path
        or a volume, with only what of it is the system's."""
        return self._settled(lambda rules, text: rules._unit(rules._identifiers(text)), unit)

    def _settled(self, rule: Callable[["FreeText", str], str], text: str) -> str:
        """`rule`, until it finds nothing more: what a name leaves beside
        another can read as one. Once with what is known of this machine,
        whose substitutes may be names of its own (a dump of a dump gives
        its mounts new numbers), and then without."""
        text = rule(self, text)
        for _again in range(8):
            before, text = text, rule(self._plain, text)
            if text == before:
                break
        return text

    def _unit(self, unit: str) -> str:
        template, at, rest = unit.partition("@")
        if at:
            _instance, dot, kind = rest.rpartition(".")
            return f"{template}@{HIDDEN}{dot}{kind}" if dot else f"{template}@{HIDDEN}"
        name, dot, kind = unit.rpartition(".")
        if not dot:
            return unit
        if (kind in _PATH_KINDS or _IS_A_PATH.match(name)
                or kind == "path" and name.startswith(("home-", "media-"))):
            return f"{self._path_in_unit(name)}.{kind}"
        if found := _AFTER_A_VOLUME.fullmatch(name):
            return f"{found.group(1)}{self.part(found.group(2))}.{kind}"
        if found := _AFTER_A_PATH.fullmatch(name):
            return f"{found.group(1)}{self._path_in_unit(found.group(2))}.{kind}"
        return unit

    def _path_in_unit(self, name: str) -> str:
        path = unit_path(name)
        clean = self.path(path)
        return name if clean == path else _path_unit(clean)

    # -- a text ----------------------------------------------------------------

    def _identifiers(self, text: str) -> str:
        """What names something whatever is around it, and the person."""
        from . import privacidad

        text = self._subvolumes(_SUBVOLUME_OPTION, _IDENTIFIERS.sub(HIDDEN, text))

        def address(found: re.Match) -> str:
            try:
                value = ipaddress.ip_address(found.group())
            except ValueError:
                return found.group()
            if (value.is_loopback or value.is_unspecified or privacidad.is_substitute(str(value))
                    or value.version == 4 and _VERSION_BEFORE.search(text[:found.start()])):
                return found.group()
            return HIDDEN

        text = _IPV4.sub(address, text)
        text = _IPV6.sub(address, text)
        return self._user.sub(USER, text) if self._user else text

    def line(self, text: str) -> str:
        """A message of the kernel's, or of systemd's in the kernel's log."""
        return self._settled(FreeText._line, text)

    def _line(self, text: str) -> str:
        if found := _COMMAND_LINE.search(text):
            return (self._line(text[:found.start()]) + found.group(1)
                    + self._command_line(found.group(2)))
        text = self.array(self._identifiers(text))
        if found := _VOLUMES_NAMED.search(text):
            return text[:found.end()] + _together(
                self._only_known(text[found.end():], _VOLUMES_WORDS))
        return self._scan(self._quoted(text) if _FILE_SYSTEM.match(text) else text)

    def _quoted(self, text: str) -> str:
        """A file system's message, with what it has in quotes covered: a
        path, a server's share or a «LABEL=» by its own rule, later."""
        out, at = [], 0
        while opening := _OPENING.search(text, at):
            quote, start = opening.group(), opening.end()
            end = _closing(text, start, quote)
            if end is None:
                break
            name = text[start:end]
            out.append(text[at:start])
            if _NOT_A_NAME.search(text, 0, opening.start()):
                key, given, _value = name.partition("=")
                name = f"{key}={HIDDEN}" if given else name
            elif not re.match(r"/|\\\\|(?i:\w*(?:label|uuid)=)", name):
                name = self.subvolume(name) if "subvol" in text else (
                    name if self._only_known(name) == name else HIDDEN)
            out.append(name + quote)
            at = end + 1
        return "".join(out) + text[at:]

    def _scan(self, text: str, whole: bool = False) -> str:
        """`text` from name to name. After one that was covered, only known
        words until its message goes on, or until the end if `whole`."""
        out, at = [], 0
        while found := _START.search(text, at):
            start, end = found.span()
            out.append(text[at:start])
            quote = text[start - 1] if start and text[start - 1] in _QUOTES else ""
            covered = True
            if found["url"]:
                host = re.sub(r"^[^:]*://(?:[^/@]*@)?|[/:?#].*$", "", found["url"])
                covered = not _PUBLIC_SITES.fullmatch(host)
                new = f"{found['url'].partition('://')[0]}://{HIDDEN}" if covered else found["url"]
            elif found["server"]:
                end = re.compile(r"[^\s'\"`,;()<>=]*[^\s'\"`,;()<>=:.!?]").match(text, end).end()
                new = text[start:start + 2] + HIDDEN
            elif found["path"]:
                new, end = self._path_at(text, start)
                covered = new != text[start:end] or bool(_NUMBERED.search(new))
            elif found["tag"]:
                new = found["tag"]
                quote = new[-1] if new[-1] in _QUOTES else quote
            elif found["host"]:                        # one word: no host's name has spaces
                end = start + len(found["host"].rstrip(_AFTER_A_NAME + ":"))
                new = re.sub(r"\S+$", HIDDEN, text[start:end])
                covered = False
            elif found["remote"]:
                known = (found["remote"].lower() in _WORDS
                         or _KERNEL_DEVICE.fullmatch(found["remote"]))
                new, covered = found["remote"] if known else HIDDEN, not known
            elif found["crypt"]:
                new, covered = self.volume(found["crypt"]), False
            else:
                new = self._unit(found["unit"])
                # Its description is anybody's words, and says no more than
                # its name; a mount's is its path, which has its own rule.
                covered = new != found["unit"] or bool(
                    _NUMBERED.search(new) or re.match(r" - (?!/)", text[end:]))
            out.append(new)
            at = end
            if covered:
                at = self._where_it_goes_on(text, end, quote, whole)
                out.append(self._only_known(text[end:at]))
        out.append(text[at:])
        return _together("".join(out))

    def _path_at(self, text: str, start: int) -> tuple[str, int]:
        """The path that starts there, clean, and where it ends."""
        numbered = re.compile(r"/media/unidad\d+").match(text, start)
        for real, new in (*self.mounts, *([(numbered.group(),) * 2] if numbered else ())):
            if text.startswith(real, start) and _PATH_ENDS.match(text, start + len(real)):
                rest = re.match(r"(?:/[^\s'\"`,;()\[\]<>:]*)?", text[start + len(real):]).group()
                rest = rest.rstrip(_AFTER_A_NAME)
                return new + self._within(rest), start + len(real) + len(rest)
        end = _TOKEN.match(text, start).end()
        while end > start + 1 and text[end - 1] in _AFTER_A_NAME:
            end -= 1
        # A file with the number of its line: «/etc/fstab:9».
        line = _LINE_NUMBER.search(text, start, end)
        return (self.path(text[start:line.start()]) + line.group() if line
                else self.path(text[start:end])), end

    @staticmethod
    def _where_it_goes_on(text: str, start: int, quote: str, whole: bool) -> int:
        if whole:
            return len(text)
        if quote and (closing := _closing(text, start, quote)) is not None:
            return closing
        found = re.compile(r":(?=\s|$)").search(text, start)
        end = found.start() if found else len(text)
        # Inside a bracket, to the last that closes it: a name may have more.
        for opening, closing in ("()", "[]"):
            if text.rfind(opening, 0, start) > text.rfind(closing, 0, start):
                last = text.rfind(closing, start, end)
                end = last if last != -1 else end
        return end

    def _only_known(self, text: str, words: frozenset[str] = _WORDS) -> str:
        previous = False                     # whether the word before was known

        def token(found: re.Match) -> str:
            nonlocal previous
            if found["path"]:
                stripped = found["path"].rstrip(_AFTER_A_NAME)
                previous = False
                return (self.path(stripped) if len(stripped) > 1 else stripped) + (
                    found["path"][len(stripped):])
            if found["unit"]:
                previous = False
                return self._unit(found["unit"])
            word = found["word"].rstrip(".!?")
            end = found["word"][len(word):]
            known = (word.lower() in words or bool(_KNOWN_TOKEN.fullmatch(word))
                     or bool(_KERNEL_DEVICE.fullmatch(word)) or not re.search(r"\w", word)
                     or previous and bool(_NUMBER.fullmatch(word)))
            previous = known and word != HIDDEN and bool(word)
            return found["word"] if known else HIDDEN + end

        return _IN_A_NAME.sub(token, text)

    # -- the kernel's command line -----------------------------------------------

    def command_line(self, text: str) -> tuple[str, ...]:
        """Parameter by parameter, each with its name, and the value of the
        ones that name the machine covered."""
        return tuple(_PARAMETER.findall(self._settled(FreeText._command_line, text)))

    def _command_line(self, text: str) -> str:
        return " ".join(self._parameter(found) for found in _PARAMETER.findall(text))

    def _parameter(self, parameter: str) -> str:
        key, separator, value = parameter.partition("=")
        name = key.lstrip('"')
        if separator and value.strip('"'):
            if name in _IDENTIFYING_PARAMETERS or _IDENTIFYING_KEY.fullmatch(name):
                return f"{name}={HIDDEN}"
            if _PERSON_KEY.fullmatch(name):
                return parameter if value.strip('"').lower() in COMMON_LOGINS else (
                    f"{name}={HIDDEN}")
        if name in _BOOT_FILES and not _PERSONS_FOLDER.search(value):
            return self._identifiers(parameter)
        if name in ("rootflags", "real_rootflags"):
            return self._identifiers(self._subvolumes(_SUBVOLUME_FLAG, parameter))
        return self._scan(self.array(self._identifiers(parameter)), whole=True)
