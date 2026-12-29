"""The machine's disks, from /sys/block.

Almost everything is read without permissions: model, size, whether it
spins, how it is connected, its partitions and how full they are. What the
kernel keeps for the administrator are the SMART commands, the same ones
that can wipe a disk; that comes separately, through the privileged helper.

Harder than it looks: **what kind of disk it is**. No field says it. It comes
from whether the kernel considers it rotational and from its bus, as a SATA
SSD and an NVMe are both «not rotational» and alike in nothing.

What cannot be known, and so is not shown, is the form factor: whether an
NVMe is M.2, U.2 or a PCIe card is nowhere. Guessing it from the connection
would be right almost always and lie the rest.
"""

from __future__ import annotations

import dataclasses
import os
import pathlib
import re
import time
from typing import Iterator, NamedTuple, Optional

from .. import smart as smart_module
from .. import sysroot, thermal, usbids
from ..as_root import in_container
from ..i18n import _
from ..model import DISK_VENDOR_FILLERS, Disk, DiskHealth, DiskIo, Need, Partition, PcieLink
from ..pci_address import PCIE_WIDTHS, VIRTUAL_PORTS, is_pci_name
from ..privileged.client import HelperError, PrivilegedClient, already_root
from ..uevents import DeviceChanges, Discovery
from .base import (
    Draft,
    Provider,
    ata_identify,
    ata_identity,
    ata_port,
    is_virtual_machine,
    read_hwmon_once,
    read_int,
    read_text,
)
from .counters import rate

# How often a disk's diagnosis is asked again, in seconds. Hours and writes
# change slowly; temperature does not.
HEALTH_INTERVAL_S = 30.0
# How often a disk's temperature limits are read again, as Sensores reads its
# own (`hwmon.LIMITS_REFRESH_S`): on an NVMe, `temp1_max` is a command too.
LIMITS_REFRESH_S = 60.0

SYS_BLOCK = pathlib.Path("/sys/block")
PROC_MOUNTS = "/proc/mounts"

# A sector is 512 bytes in the kernel's statistics, always, even if the disk
# uses 4 KB sectors inside.
SECTOR = 512

# What is not a disk: RAM disks, loops, the distribution's boot devices and
# compressed memory.
NOT_DISKS = re.compile(r"^(ram|loop|zram|dm-|md|sr|fd)\d*")

# File systems that do not live on a disk and only clutter the list.
VIRTUAL_FILESYSTEMS = {
    "proc", "sysfs", "devtmpfs", "tmpfs", "devpts", "cgroup", "cgroup2",
    "securityfs", "debugfs", "tracefs", "configfs", "fusectl", "pstore",
    "bpf", "mqueue", "hugetlbfs", "autofs", "efivarfs", "nsfs", "overlay",
    "squashfs", "ramfs", "binfmt_misc",
}


@dataclasses.dataclass(frozen=True)
class _Identity:
    """What doesn't change of a drive while it is there: read when it comes
    (`Disks._find_disks`), not every sample. Its fields are `Disk`'s."""
    model: Optional[str]
    vendor: Optional[str]
    firmware: Optional[str]
    serial: Optional[str]
    kind: Optional[str]
    usb_bridge: Optional[str]
    rotation_rpm: Optional[int]
    transport: Optional[str]
    rotational: Optional[bool]
    logical_sector: Optional[int]
    physical_sector: Optional[int]
    scheduler: Optional[str]
    removable: bool
    pci_slot: Optional[str]
    discard: Optional[bool]


class Disks(Provider):
    """Each drive's identity, partitions and read and write rates."""

    name = "storage"
    provides = "disks"

    def __init__(self, client: Optional[PrivilegedClient] = None,
                 changes: Optional[DeviceChanges] = None) -> None:
        # The drives and what each is, looked for again when a block device
        # comes, goes or changes (a card in a reader).
        self._disks = Discovery(changes, ("block",), self._find_disks)
        # Each disk's hwmon folder: looked for again when a block or hwmon
        # device changes (loading drivetemp adds one).
        self._folders = Discovery(changes, ("block", "hwmon"), self._find_temperature_folders)
        # Each folder's limits, and when they were read: (when, max, crit).
        self._limits: dict[pathlib.Path, tuple[float, Optional[float], Optional[float]]] = {}
        # The previous pass's counters, to subtract for the rate.
        self._previous: dict[str, tuple[float, int, int]] = {}
        self._interval_s = 1.0
        self.client = client or PrivilegedClient()
        # The diagnosis does not change from one second to the next: power-on
        # hours and terabytes written. Read and kept.
        self._health: dict[str, object] = {}
        self._no_health: set[str] = set()
        # The temperature that came with the diagnosis, kept apart. The disk
        # is rebuilt from sysfs on every sample: without keeping it, it showed
        # for an instant on unlocking and went back to «—».
        self._temperatures: dict[str, float] = {}
        # When each disk's last diagnosis was asked.
        self._read_at: dict[str, float] = {}
        # The collector sets it when the user presses the button. Without it
        # the diagnosis is read only if permissions were given for another thing.
        self.requested = False

    def available(self) -> bool:
        return sysroot.path(SYS_BLOCK).is_dir()

    def collect(self, draft: Draft) -> None:
        self._interval_s = draft.interval_s
        any_drive, identities = self._disks.get()
        if not any_drive:
            return

        draft.capabilities.add("storage")
        mounted = _mounted()
        draft.disks = [self._read(name, identity, mounted, draft.hwmon_reads)
                       for name, identity in identities.items()]
        # A virtual machine's port is one its hypervisor made up.
        if not is_virtual_machine(draft):
            draft.disks = [dataclasses.replace(disk, port_link=_port_link(disk.pci_slot, disk.link))
                           if disk.link else disk for disk in draft.disks]
        self._diagnosis(draft)

    @staticmethod
    def _find_disks() -> tuple[bool, dict[str, _Identity]]:
        """Whether there is any drive, and what each one with a medium is."""
        names = [p.name for p in sorted(sysroot.path(SYS_BLOCK).iterdir())
                 if not NOT_DISKS.match(p.name) and not _area_of_a_disk(p)
                 and not _virtual(p)]
        return bool(names), {name: _identity(name) for name in names if not no_medium(name)}

    def _diagnosis(self, draft: Draft) -> None:
        """Ask each disk's SMART, if there are permissions for it.

        Only with the helper already connected: connecting opens an
        authentication window, and doing it on its own to show some power-on
        hours would be asking a password of someone who did not ask.
        """
        # Nothing to unlock where no disk keeps a diagnosis worth asking for
        # (`asks_for_smart`): a virtual one's is the hypervisor's invention,
        # an eMMC has none, and a USB flash drive answers none.
        if draft.disks and not any(d.asks_for_smart for d in draft.disks):
            return
        if already_root() and in_container():
            # Its disks are the host's: the door won't ask them (`client`).
            # Said once, not promised to --report.
            draft.note("disks.health", Need.PLATFORM, _("prov.disk.health.container"),
                       _("prov.disk.health.container.why"), _("what.disks.health"))
            return
        if not self.client.reads_disks() and self.requested:
            self.requested = False
            try:
                self.client.connect()
            except Exception:                          # noqa: BLE001
                pass
        if not self.client.reads_disks():
            # As root nothing is missing for want of permissions: it is read
            # when asked (--report), and the terminal's view says so.
            if already_root():
                return
            # Without this note the status bar counted one value needing
            # permissions where there were two: the memory detail and the
            # disks' diagnosis. A cancelled window keeps it too.
            draft.note(
                "disks.health", Need.ROOT,
                _("prov.disk.health"), _("prov.disk.health.hint"),
                _("what.disks.health"),
            )
            return

        for index, disk in enumerate(draft.disks):
            name = disk.name
            if name in self._no_health or not disk.keeps_smart:
                continue
            if self._due_for_reading(name):
                try:
                    data, family = self.client.read_smart(name)
                except (HelperError, OSError):
                    data = None
                # Behind a USB bridge that didn't pass the disk's identity,
                # the model and maker are the bridge's: no unit can be known.
                bridge_only = (disk.transport == "usb"
                               and _udev_ata(sysroot.path(SYS_BLOCK) / name) is None)
                health = (smart_module.parse(
                    data, family, vendor=None if bridge_only else disk.vendor,
                    model=None if bridge_only else (
                        _ata_model(sysroot.path(SYS_BLOCK) / name) or disk.model),
                    firmware=disk.firmware)
                         if data is not None else None)
                health = _within_the_link(_fits_what_is_used(health, disk), disk)
                self._read_at[name] = time.monotonic()

                if health is None:
                    # A failed refresh does not erase what was known: the
                    # previous value stays and it is tried again later. A disk is
                    # taken as silent only if it never answered.
                    if name not in self._health:
                        self._no_health.add(name)
                        continue
                else:
                    self._health[name] = health
                    # And the temperature of disks that do not publish it in
                    # hwmon: SATA ones without `drivetemp` loaded bring it here.
                    degrees = (smart_module.nvme_temperature(data)
                              if family == "nvme"
                              else smart_module.ata_temperature(data))
                    if degrees is not None:
                        self._temperatures[name] = degrees

            # What hwmon publishes wins, as it is reread every sample; the
            # diagnosis's only fills the gap when there is no other.
            if disk.temp_c is None and name in self._temperatures:
                disk = dataclasses.replace(disk, temp_c=self._temperatures[name])
            draft.disks[index] = dataclasses.replace(
                disk, health=self._health[name])

    def _due_for_reading(self, name: str) -> bool:
        """Whether to ask this disk's diagnosis again.

        Read from time to time, not once: hours and terabytes written change
        slowly, but temperature does not, and a frozen number labelled
        «Temperature» misleads more than a gap. The interval is long on
        purpose: each reading is a trip to the privileged process and a
        command to the disk, and the disk updates those counters slowly.
        """
        previous = self._read_at.get(name)
        return previous is None or (time.monotonic() - previous) >= HEALTH_INTERVAL_S

    # -- internals ----------------------------------------------------------

    def _find_temperature_folders(self) -> dict[str, Optional[pathlib.Path]]:
        _any_drive, identities = self._disks.get()
        return {name: _temperature_folder(sysroot.path(SYS_BLOCK) / name)
                for name in identities}

    def _temperature(self, name: str, reads: dict) -> tuple[
            Optional[float], Optional[float], Optional[float]]:
        """The disk's temperature and the limits it declares: (°C, max, crit).

        The temperature is the sample's hwmon reading, shared with Sensores:
        on an NVMe each one is a command to the disk. The limits (an NVMe's
        WCTEMP and CCTEMP, a SATA disk's SCT ones, checked by
        `thermal.limits`) are read at the start and every LIMITS_REFRESH_S.
        """
        folder = self._folders.get().get(name)
        if folder is None:
            return None, None, None
        millidegrees = read_hwmon_once(reads, str(folder / "temp1_input"))
        if millidegrees is None:
            return None, None, None
        now = time.monotonic()
        kept = self._limits.get(folder)
        if kept is None or now - kept[0] >= LIMITS_REFRESH_S:
            celsius = lambda file: (lambda v: v / 1000 if v is not None else None)(
                read_int(str(folder / file)))
            kept = (now, *thermal.limits(celsius("temp1_max"), celsius("temp1_crit")))
            self._limits[folder] = kept
        # Three decimals, as the sensors: an NVMe's come from kelvin (358 K
        # is 84.85 °C) and one decimal put it under its own crit.
        return round(millidegrees / 1000, 3), kept[1], kept[2]

    def _read(self, name: str, identity: _Identity, mounted: _Mounted,
              reads: Optional[dict] = None) -> Disk:
        base = sysroot.path(SYS_BLOCK) / name
        sectors = read_int(str(base / "size")) or 0
        temp_c, temp_high_c, temp_critical_c = self._temperature(name, reads)
        return Disk(
            name=name,
            size_bytes=sectors * SECTOR,
            **dataclasses.asdict(identity),
            link=_link(identity.pci_slot) if identity.transport == "nvme" else None,
            **_sata_or_usb(base, identity.transport),
            temp_c=temp_c,
            temp_high_c=temp_high_c,
            temp_critical_c=temp_critical_c,
            discard_mounted=any(partition.startswith(name) for partition in mounted.with_discard),
            fstrim_timer=mounted.fstrim_timer,
            partitions=tuple(partitions := list(_partitions(base, name, mounted.where))),
            mounted_elsewhere=(name in mounted.where or name in mounted.members
                               or any(p.name in mounted.members for p in partitions)),
            io=self._traffic(name, base),
        )

    def _traffic(self, name: str, base: pathlib.Path) -> DiskIo:
        raw = read_text(str(base / "stat"))
        if not raw:
            return DiskIo()
        fields = raw.split()
        if len(fields) < 8:
            return DiskIo()

        read_total = int(fields[2]) * SECTOR
        written_total = int(fields[6]) * SECTOR
        now = time.monotonic()
        read_rate = write_rate = None

        previous = self._previous.get(name)
        if previous is not None:
            before, rx, tx = previous
            # The counters restart when an external disk is reconnected; a
            # negative delta is that, not a negative rate.
            read_rate = rate(rx, before, read_total, now, self._interval_s)
            write_rate = rate(tx, before, written_total, now, self._interval_s)
            if read_rate is None or write_rate is None:
                read_rate = write_rate = None
        self._previous[name] = (now, read_total, written_total)

        return DiskIo(
            read_bytes=read_total, write_bytes=written_total,
            read_ops=int(fields[0]), write_ops=int(fields[4]),
            read_rate_bps=read_rate, write_rate_bps=write_rate,
        )


def _identity(name: str) -> _Identity:
    base = sysroot.path(SYS_BLOCK) / name
    rotational = read_int(str(base / "queue" / "rotational"))
    transport = _transport(base, name)
    removable = read_int(str(base / "removable")) == 1

    model = _clean(read_text(str(base / "device" / "model")))
    if not model and transport == "mmc":
        # An eMMC's or SD card's product name is its CID's, `name`
        # (MMC_DEV_ATTR(name, …cid.prod_name) in drivers/mmc/core/mmc.c and
        # sd.c, Linux 6.x): MMC publishes no `model`.
        model = _clean(read_text(str(base / "device" / "name")))
    virtual = is_virtual(name, model, read_text(str(base / "device" / "vendor")))
    # An eMMC's or SD card's maker is a number in its CID (`manfid`), not
    # named here without a source that says whose it is (`_sd_maker`). Its
    # product name isn't an ATA one: the makers read from ATA names would
    # take «CT64G» for Crucial's.
    vendor = None if transport == "mmc" else _vendor(base, model)
    firmware = _clean(read_text(str(base / "device" / "firmware_rev"))
                      or read_text(str(base / "device" / "rev")))
    if transport == "mmc" and firmware is None and _in_a_boards_slot(base / "device"):
        firmware = _mmc_firmware(base / "device")
    bridge = rotation_rpm = None
    if transport == "sata":
        whole_model, whole_firmware = ata_identity(base / "device")
        model, firmware = whole_model or model, whole_firmware or firmware
    if transport == "usb" and (ata := _udev_ata(base)) is not None:
        # sysfs has the bridge's INQUIRY; the disk's own answer is udev's.
        bridge, model = _bridge_maker(base), ata.get("model") or model
        vendor = _maker_from_model(model)
        firmware = ata.get("firmware") or firmware
        rotation_rpm = ata.get("rpm")
    elif transport == "usb" and _split_name(read_text(str(base / "device" / "vendor"))):
        # The bridge copied the disk's ATA name over the two fields.
        model = _clean(f"{read_text(str(base / 'device' / 'vendor'))}"
                       f"{read_text(str(base / 'device' / 'model')) or ''}")
        vendor = _maker_from_model(model)
    kind = _kind(rotational, transport, virtual, removable, model, rotation_rpm,
                 in_a_case=transport == "usb" and removable and bool(_in_a_disks_case(base)))
    if transport == "mmc" and read_text(str(base / "device" / "type")) == "SD":
        # The card says it is one (`type_show`, drivers/mmc/core/bus.c). Not
        # whether it is a microSD: that is its size, which nobody publishes.
        kind = "SD"
        vendor = _sd_maker(base / "device")
    return _Identity(
        model=model,
        vendor=vendor,
        firmware=firmware,
        serial=_clean(read_text(str(base / "device" / "serial"))),
        kind=kind,
        usb_bridge=bridge,
        rotation_rpm=rotation_rpm,
        transport=transport,
        rotational=None if rotational is None else bool(rotational),
        logical_sector=read_int(str(base / "queue" / "logical_block_size")),
        physical_sector=read_int(str(base / "queue" / "physical_block_size")),
        scheduler=_scheduler(base),
        removable=removable,
        pci_slot=_pci_slot(base) if transport == "nvme" else None,
        discard=_supports_discard(base),
    )


# -- single readings --------------------------------------------------------

def _ata_model(base: pathlib.Path) -> Optional[str]:
    """The whole model, from the ATA IDENTIFY (`ata_identity`)."""
    return ata_identity(base / "device")[0]


# A SATA generation's speed, in Gb/s, by its bit in IDENTIFY's word 76 and
# its code in word 77 (ATA8-ACS).
SATA_GENERATIONS = {1: 1.5, 2: 3.0, 3: 6.0}


def _sata_link(base: pathlib.Path) -> tuple[Optional[float], Optional[float]]:
    """The speed a SATA disk's link negotiated and the fastest the disk
    supports, in Gb/s. Each port has its own link: `sata_spd` says what it
    runs at, and the disk's IDENTIFY what it could."""
    port = ata_port(base / "device")
    if port is None:
        return None, None
    current = None
    for path in sorted(port.glob("link*/ata_link/link*/sata_spd")):
        found = re.match(r"([\d.]+)\s*Gbps", read_text(str(path)) or "")
        if found:
            current = float(found.group(1))
            break
    words = ata_identify(port)
    maximum = None
    # 0 and 0xFFFF: a word nobody filled, not a disk that supports nothing.
    if words is not None and words[76] not in (0, 0xFFFF):
        supported = [gbps for bit, gbps in SATA_GENERATIONS.items() if words[76] >> bit & 1]
        maximum = max(supported, default=None)
        if current is None and words[77] not in (0, 0xFFFF):
            current = SATA_GENERATIONS.get(words[77] >> 1 & 0b111)
    return current, maximum


_USB_DEVICE = re.compile(r"\d+-[\d.]+")


def _usb_device(base: pathlib.Path) -> Optional[pathlib.Path]:
    """The USB device a disk hangs from: the nearest up its path, the bridge
    and not the hub."""
    try:
        real = (base / "device").resolve()
    except OSError:
        return None
    for folder in (real, *real.parents):
        # A device is named by its bus and ports («2-2», «1-9.4»): not an
        # interface of it («2-2:1.0»), nor the root hub («usb2»).
        if _USB_DEVICE.fullmatch(folder.name) and (folder / "speed").is_file():
            return folder
    return None


def _usb_link(base: pathlib.Path) -> dict:
    """The speed in Mb/s of the USB port a disk behind a bridge runs at, and
    the USB version the bridge declares."""
    folder = _usb_device(base)
    if folder is None:
        return {}
    return {"usb_mbps": _number(read_text(str(folder / "speed"))),
            "usb_version": _number(read_text(str(folder / "version")))}


# A mass storage interface that takes many commands at once, USB Attached
# SCSI, by its class, subclass and protocol (`USB_SC_SCSI` and `USB_PR_UAS`,
# include/linux/usb/storage.h, Linux 7.4).
_UAS = (0x08, 0x06, 0x62)


def _speaks_uas(descriptors: bytes) -> bool:
    """Whether a USB device offers UAS, in use or not: its interfaces, one
    after another in what it says of itself (USB 2.0, table 9-12)."""
    at = 0
    while at + 2 <= len(descriptors):
        length, kind = descriptors[at], descriptors[at + 1]
        if length < 2:
            return False
        if kind == 4 and tuple(descriptors[at + 5:at + 8]) == _UAS:
            return True
        at += length
    return False


def _in_a_disks_case(base: pathlib.Path) -> Optional[bool]:
    """Whether a USB disk is behind a disk enclosure's bridge, which speaks
    UAS; a pen drive or a card reader hardly ever does. None if it can't be
    read. From the kernel's copy: the device isn't asked."""
    folder = _usb_device(base)
    if folder is None:
        return None

    def ask() -> Optional[bool]:
        try:
            return _speaks_uas((folder / "descriptors").read_bytes())
        except OSError:
            return None

    return sysroot.recorded("usbuas", folder.name, ask)


def _bridge_maker(base: pathlib.Path) -> Optional[str]:
    """Who made the USB adapter a disk is behind, as the devices page names
    it: what the device writes of itself, else usb.ids' name for its ids.
    Not the vendor in the disk's SCSI identity: many adapters write the
    disk's own name there («KINGSTON», «SanDisk»)."""
    folder = _usb_device(base)
    if folder is None:
        return None
    if maker := usbids.maker_string(read_text(str(folder / "manufacturer"))):
        return maker
    try:
        listed = usbids.lookup(int(read_text(str(folder / "idVendor")) or "", 16),
                               int(read_text(str(folder / "idProduct")) or "", 16))
    except ValueError:
        return None
    return listed[0] if listed else None


def _number(text: Optional[str]) -> Optional[float]:
    try:
        return float(text or "")
    except ValueError:
        return None


# udev's database: what it learnt from each device when it appeared. For a
# disk behind a USB bridge that passes ATA commands (SAT), udev's ata_id asked
# the disk itself for its IDENTIFY, so the disk's model, firmware and
# rotation are there while sysfs only has the bridge's. Readable by anyone.
UDEV_DATA = "/run/udev/data"

# The keys read. A dump keeps these and what is on each device
# (`volcado.UDEV_BLOCK_KEYS`): the record also carries the disk's and the
# bridge's serial numbers, the WWN and the partition table's UUID.
UDEV_KEYS = frozenset({"ID_ATA", "ID_MODEL_ENC", "ID_REVISION", "ID_ATA_ROTATION_RATE_RPM",
                       "ID_FS_TYPE"})


def _udev_record(base: pathlib.Path) -> dict[str, str]:
    """The keys of `UDEV_KEYS` in udev's record of a block device, {} when
    there is none."""
    dev = (read_text(str(base / "dev")) or "").strip()
    if not re.fullmatch(r"\d+:\d+", dev):
        return {}
    values = {}
    for line in (read_text(f"{UDEV_DATA}/b{dev}") or "").splitlines():
        key, sep, value = line.removeprefix("E:").partition("=")
        if line.startswith("E:") and sep and key in UDEV_KEYS:
            values[key] = value
    return values


def _udev_ata(base: pathlib.Path) -> Optional[dict]:
    """What the disk behind a USB bridge said of itself, through udev: its
    model, firmware and rotation (0 is «doesn't spin»). None when udev has
    no ATA answer for it: no udev, or a bridge that doesn't pass it."""
    values = _udev_record(base)
    if values.get("ID_ATA") != "1":
        return None
    # `_ENC` keeps the spaces udev turns into «_» elsewhere, as \x20.
    model = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)),
                   values.get("ID_MODEL_ENC", ""))
    rpm = values.get("ID_ATA_ROTATION_RATE_RPM", "")
    return {"model": _clean(model), "firmware": _clean(values.get("ID_REVISION")),
            "rpm": int(rpm) if rpm.isdigit() else None}


def _fits_what_is_used(health: Optional[DiskHealth], disk: Disk) -> Optional[DiskHealth]:
    """No counter shown that says less was ever written than the disk holds.

    A unit nobody knows looks like a believable figure: 33 MB written by a
    disk with 316 GB on it. Whatever the unit, what is stored was written.
    """
    used = disk.used_bytes
    if health is None or health.written_bytes is None:
        return health
    if not used:
        # Nothing to check it against: a unit that is only a guess (an
        # unbranded SATA disk, not mounted, said 2.4 MB in 8 561 hours) isn't
        # shown. One that is known needs no check.
        if not health.written_unit_guessed:
            return _read_checked(health, by_the_written=False)
        return dataclasses.replace(health, written_bytes=None, read_bytes=None,
                                   counters_unchecked=True)
    if health.written_bytes >= used:
        return _read_checked(health, by_the_written=health.written_unit_guessed)
    return dataclasses.replace(health, written_bytes=None, read_bytes=None,
                               counters_unit_unknown=True)


def _read_checked(health: DiskHealth, by_the_written: bool) -> DiskHealth:
    """What was read in a guessed unit, shown only where what was written in
    that same guess passed the check: on its own nothing checks it. A
    Crucial MX500's 247 is no read total at all."""
    if not health.read_unit_guessed or health.read_bytes is None or by_the_written:
        return health
    return dataclasses.replace(health, read_bytes=None, read_unchecked=True)


# The most a SATA link carries: 6 Gb/s, 600 MB/s of data after 8b/10b. A USB
# enclosure has a SATA disk behind it, so the same.
SATA_MAX_BYTES_S = 600_000_000


def _within_the_link(health: Optional[DiskHealth], disk: Disk) -> Optional[DiskHealth]:
    """No counter shown that says more was written than the link could carry
    in the hours the disk was on: that is a unit misread, not a figure."""
    if (health is None or health.written_bytes is None or not health.power_on_hours
            or disk.transport == "nvme"):
        return health
    if health.written_bytes <= health.power_on_hours * 3600 * SATA_MAX_BYTES_S:
        return health
    return dataclasses.replace(health, written_bytes=None, read_bytes=None,
                               counters_unit_unknown=True)


def _clean(text: Optional[str]) -> Optional[str]:
    """A disk's fields come padded to their fixed length: with spaces, or
    with NUL bytes from some USB bridges' serial."""
    return " ".join(text.replace("\x00", " ").split()) if text else None


# How each maker's model starts, and its real name. Disks do not publish who
# made them: sysfs's `vendor` says «ATA» on SATA and nothing on NVMe, so the
# name is only inside the model.
MAKERS = {
    "samsung": "Samsung", "kingston": "Kingston", "crucial": "Crucial",
    "wdc": "Western Digital", "wd_black": "Western Digital",
    "wd_blue": "Western Digital", "wd_green": "Western Digital",
    "wd_red": "Western Digital", "wd ": "Western Digital",
    "seagate": "Seagate", "st1": "Seagate", "st2": "Seagate",
    "st3": "Seagate", "st4": "Seagate", "st5": "Seagate", "st6": "Seagate",
    "st8": "Seagate", "kioxia": "Kioxia", "toshiba": "Toshiba",
    "intel": "Intel", "micron": "Micron", "sandisk": "SanDisk",
    "adata": "ADATA", "xpg": "ADATA", "corsair": "Corsair",
    "sk hynix": "SK hynix", "skhynix": "SK hynix", "hynix": "SK hynix",
    "patriot": "Patriot",
    "pny": "PNY", "team": "Team Group", "transcend": "Transcend",
    "lexar": "Lexar", "intenso": "Intenso", "netac": "Netac",
    "silicon power": "Silicon Power", "sabrent": "Sabrent",
    "gigabyte": "Gigabyte", "hgst": "HGST", "hitachi": "Hitachi",
    "apacer": "Apacer", "verbatim": "Verbatim", "goodram": "GOODRAM",
    "solidigm": "Solidigm", "phison": "Phison", "ct": "Crucial",
    "asgard": "Asgard", "hs-ssd": "Hikvision", "emtec": "EMTEC",
}


def _maker_from_model(model: Optional[str]) -> Optional[str]:
    """Who makes a disk, from how its model starts."""
    if not model:
        return None
    lower = model.strip().lower()
    # Longest first: «wd_black» before «wd », «sk hynix» before «hynix», or
    # the short prefix takes the match.
    for prefix in sorted(MAKERS, key=len, reverse=True):
        if lower.startswith(prefix):
            return MAKERS[prefix]
    return None


# SCSI INQUIRY's vendor field is eight characters (SPC, «T10 VENDOR
# IDENTIFICATION»), and a SAT bridge fills it with «ATA».
SCSI_VENDOR_LENGTH = 8


def _split_name(vendor: Optional[str]) -> bool:
    """Whether a USB disk's vendor field is the start of its name: some
    bridges copy the disk's ATA name over vendor and model. A maker that
    fills the field («Kingston») has no space inside; the start of a name
    cut at eight characters («EMTEC X1» of «EMTEC X150 240GB») may."""
    return bool(vendor) and len(vendor) == SCSI_VENDOR_LENGTH and " " in vendor


# An SD card's `manfid` and `oemid`, the numbers of its maker, where the
# kernel says whose they are for every card that has them: CID_MANFID_SANDISK_SD
# with «SD» and any name (drivers/mmc/core/card.h and quirks.h, Linux 7.4).
# The others it lists go with one card's name, and say nothing of the rest.
SD_MAKERS = {(0x03, 0x5344): "SanDisk"}


def _in_a_boards_slot(card: pathlib.Path) -> bool:
    """Whether a card, or a soldered eMMC, is in a slot the machine's device
    tree describes: `of_node` hangs from the slot's controller."""
    slot = pathlib.Path(os.path.realpath(card)).parent
    return os.path.exists(slot / "device" / "of_node")


def _sd_maker(card: pathlib.Path) -> Optional[str]:
    """The maker of the card in a board's own slot."""
    if not _in_a_boards_slot(card):
        return None
    return SD_MAKERS.get((read_int(str(card / "manfid")), read_int(str(card / "oemid"))))


def _mmc_firmware(card: pathlib.Path) -> Optional[str]:
    """The firmware's revision, which the kernel gives as «0x6»: four bits of
    an SD card's CID. An eMMC of version 5 on gives eight bytes, its maker's to
    use, zeros after them (`mmc_fwrev_show`, drivers/mmc/core/mmc.c, 7.4)."""
    raw = (read_text(str(card / "fwrev")) or "").lower()
    if not re.fullmatch(r"0x[0-9a-f]+", raw):
        return None
    if len(raw) <= len("0xf"):
        return str(int(raw, 16))
    digits = raw[2:]
    while digits.endswith("00"):
        digits = digits[:-2]
    return f"0x{digits}" if digits else None


def _vendor(base: pathlib.Path, model: Optional[str] = None) -> Optional[str]:
    """A SATA disk's `vendor` field says «ATA», which is no maker."""
    value = _clean(read_text(str(base / "device" / "vendor")))
    if value is not None and value not in DISK_VENDOR_FILLERS:
        return value
    return _maker_from_model(model)


def _sata_or_usb(base: pathlib.Path, transport: Optional[str]) -> dict:
    """The link fields of a disk that isn't NVMe."""
    if transport == "sata":
        current, maximum = _sata_link(base)
        return {"sata_gbps": current, "sata_max_gbps": maximum}
    if transport == "usb":
        return _usb_link(base)
    return {}


def _transport(base: pathlib.Path, name: str) -> Optional[str]:
    if name.startswith("nvme"):
        return "nvme"
    try:
        path = str((base / "device").resolve())
    except OSError:
        return None
    for marker, bus in (("/usb", "usb"), ("/ata", "sata"),
                              ("/nvme", "nvme"), ("/mmc", "mmc")):
        if marker in path:
            return bus
    return _virtio_transport(pathlib.Path(path))


# A hypervisor's disk on the virtio bus, by the driver of the virtio device
# above it: SCSI over virtio, or virtio's own block device.
_VIRTIO_DRIVERS = {"virtio_scsi": "virtio-scsi", "virtio_blk": "virtio-blk"}


def _virtio_transport(device: pathlib.Path) -> Optional[str]:
    """«virtio-scsi» or «virtio-blk»: the nearest device up the chain on the
    virtio bus (its `subsystem` link), and the driver bound to it."""
    for node in (device, *device.parents):
        try:
            if os.path.basename(os.readlink(node / "subsystem")) != "virtio":
                continue
            return _VIRTIO_DRIVERS.get(os.path.basename(os.readlink(node / "driver")))
        except OSError:
            continue
    return None


# The disks a hypervisor makes up: their model, their vendor or their name
# says so. QEMU's say they spin (rotational 1) unless told otherwise, and
# with discard on they admit TRIM: it read «HDD» and «disco SMR».
_VIRTUAL_MODELS = re.compile(r"^(QEMU |VBOX |VMware|Virtual (disk|HD)|Msft Virtual)", re.I)


def no_medium(name: str) -> bool:
    """A removable device with nothing in it: a card reader's empty slot
    (the kernel lists one per slot) or a drive without its disk. It is no
    drive until something goes in, and then its size is no longer 0."""
    base = sysroot.path(SYS_BLOCK) / name
    return read_int(str(base / "removable")) == 1 and not read_int(str(base / "size"))


def _virtual(entry: pathlib.Path) -> bool:
    """A block device the kernel made without hardware below: it lives in
    /sys/devices/virtual/block. ZFS's volumes (zd0, zd16) were counted as two
    more SSDs beside the pool's own disks; loop, zram, device-mapper and RAID
    are there too, and `NOT_DISKS` names them for machines without a sysfs
    link."""
    try:
        parent = entry.resolve().parent
    except OSError:
        return False
    return parent.name == "block" and parent.parent.name == "virtual"


def _area_of_a_disk(entry: pathlib.Path) -> bool:
    """An eMMC's boot areas (mmcblk0boot0, mmcblk0boot1) are in /sys/block
    beside the disks, but the kernel registers them with the eMMC's own disk
    as their parent (`mmc_blk_alloc_part`, drivers/mmc/core/block.c): part
    of that drive, not another one. A drive's parent is a `block` folder."""
    try:
        parent = entry.resolve().parent
    except OSError:
        return False
    return parent.name != "block" and parent.parent.name == "block"


def is_virtual(name: str, model: Optional[str], vendor: Optional[str]) -> bool:
    return (name.startswith(("vd", "xvd"))
            or bool(model and _VIRTUAL_MODELS.match(model))
            or (vendor or "").strip().upper() in ("QEMU", "VBOX", "VMWARE", "MSFT"))


def _kind(rotational: Optional[int], transport: Optional[str],
          virtual: bool = False, removable: bool = False,
          model: Optional[str] = None, rotation_rpm: Optional[int] = None,
          in_a_case: bool = False) -> Optional[str]:
    """HDD, SSD, NVMe, Flash or Virtual.

    No field says it. «Not rotational» covers a SATA SSD and an NVMe, alike
    in neither speed nor connection, so the bus decides between them. The
    disk's own word (its IDENTIFY's rotation, through udev) wins.
    """
    if virtual:
        return "Virtual"
    if rotation_rpm is not None and transport != "nvme":
        return "HDD" if rotation_rpm > 0 else "SSD"
    if rotational is None:
        return None
    if transport == "usb" and rotational:
        # Over USB the kernel marks nearly everything as rotational, so it
        # says nothing. One sold as an SSD says so in its name. A removable
        # device is flash (a pen drive, a card in a reader), but for a disk's
        # case set to say so, as some for an NVMe are. Any other may spin or
        # not, and that isn't known.
        if re.search(r"\bSSD\b", model or "", re.I):
            return "SSD"
        return "Flash" if removable and not in_a_case else None
    if rotational:
        return "HDD"
    return "NVMe" if transport == "nvme" else "SSD"


def _scheduler(base: pathlib.Path) -> Optional[str]:
    """The active one is in brackets: «none mq-deadline kyber [bfq]»."""
    raw = read_text(str(base / "queue" / "scheduler"))
    if not raw:
        return None
    match = re.search(r"\[([^\]]+)\]", raw)
    return match.group(1) if match else None


def _pci_slot(base: pathlib.Path) -> Optional[str]:
    try:
        current = (base / "device").resolve()
    except OSError:
        return None
    for _level in range(6):
        if is_pci_name(current.name):
            return current.name
        if current.parent == current:
            break
        current = current.parent
    return None


def _link(slot: Optional[str], previous: Optional[PcieLink] = None) -> Optional[PcieLink]:
    """An NVMe's PCIe link, worked out as a graphics card's, from its slot
    (`_pci_slot`).

    Only for NVMe. A SATA disk does not negotiate PCIe: its controller does,
    shared with the other disks. Climbing the tree to a PCI address gave the
    chipset controller's link and showed it as the disk's.
    """
    if not slot:
        return None
    node = pathlib.Path(sysroot.path("/sys/bus/pci/devices")) / slot
    if not node.is_dir():
        return None

    def speed(field: str) -> Optional[float]:
        raw = read_text(str(node / field))
        match = re.search(r"([\d.]+)\s*GT/s", raw or "")
        return float(match.group(1)) if match else None

    def width(field: str) -> Optional[int]:
        lanes = read_int(str(node / field))
        return lanes if lanes in PCIE_WIDTHS else None

    current = speed("current_link_speed")
    if current is None:
        return None
    # The maximum doesn't change: once both figures are read, they stay.
    if previous is not None and previous.device_max_speed_gts and previous.device_max_width:
        most, lanes = previous.device_max_speed_gts, previous.device_max_width
    else:
        most, lanes = speed("max_link_speed"), width("max_link_width")
    return PcieLink(
        current_speed_gts=current,
        current_width=width("current_link_width"),
        max_speed_gts=most, max_width=lanes,
        device_max_speed_gts=most, device_max_width=lanes,
    )


def _port_link(slot: str, own: PcieLink) -> Optional[PcieLink]:
    """The link of the port an NVMe goes in: the bridge right above it, a
    root port or a chipset's, which is the other end of the disk's own link.
    What runs further up is another link and says nothing of this one.

    None when it isn't clear that it is that end: it isn't a PCI bridge or is
    a hypervisor's, one of the two doesn't publish its four figures, or they
    don't fit. The two ends of a link run at the same speed and with the same
    lanes.
    """
    if None in (own.current_width, own.max_speed_gts, own.max_width):
        return None
    try:
        above = (pathlib.Path(sysroot.path("/sys/bus/pci/devices")) / slot).resolve().parent
    except OSError:
        return None
    # Class 0604: a PCI-to-PCI bridge.
    bridge = (read_text(str(above / "class")) or "").startswith("0x0604")
    if (not is_pci_name(above.name) or not bridge
            or (read_text(str(above / "vendor")) or "").lower() in VIRTUAL_PORTS):
        return None
    port = _link(above.name)
    if (port is None or port.max_speed_gts is None or port.max_width is None
            or (port.current_speed_gts, port.current_width)
            != (own.current_speed_gts, own.current_width)
            or port.max_speed_gts < own.current_speed_gts or port.max_width < own.current_width):
        return None
    # A port is no device: its figures are only the link's.
    return dataclasses.replace(port, device_max_speed_gts=None, device_max_width=None)


def disk_temperature(base: pathlib.Path) -> Optional[float]:
    """The disk's temperature now, found and read on the spot: for the disk
    test's child, which reads a few times and keeps nothing."""
    folder = _temperature_folder(base)
    millidegrees = read_int(str(folder / "temp1_input")) if folder is not None else None
    return round(millidegrees / 1000, 3) if millidegrees is not None else None


def _temperature_folder(base: pathlib.Path) -> Optional[pathlib.Path]:
    """The hwmon folder with the disk's temperature, if a driver publishes it.

    Each kind hangs it somewhere else: NVMe disks carry it under their own
    controller, and SATA ones only with `drivetemp` loaded, which almost no
    distribution does by default. So the tree is searched rather than
    assuming a path.
    """
    try:
        root = (base / "device").resolve()
    except OSError:
        return None
    for _step in range(4):
        for hwmon in sorted(root.glob("hwmon*")) + sorted(root.glob("hwmon/hwmon*")):
            if read_int(str(hwmon / "temp1_input")) is not None:
                return hwmon
        if root.parent == root:
            break
        root = root.parent
    return None


def _partitions(base: pathlib.Path, disk: str,
                 mounts: dict[str, tuple[str, str]]) -> Iterator[Partition]:
    for entry in sorted(base.iterdir()):
        if not entry.name.startswith(disk) or not (entry / "partition").exists():
            continue
        sectors = read_int(str(entry / "size")) or 0
        filesystem, mountpoint = mounts.get(entry.name, (None, None))
        used = free = None
        if mountpoint:
            used, free = usage(mountpoint)
        # What an unmounted one holds, only to know if a ZFS pool uses it.
        zfs = (not mountpoint
               and _udev_record(entry).get("ID_FS_TYPE") == "zfs_member")
        yield Partition(
            name=entry.name,
            size_bytes=sectors * SECTOR,
            filesystem=filesystem,
            mountpoint=mountpoint,
            used_bytes=used,
            free_bytes=free,
            zfs_member=zfs,
        )


def usage(mountpoint: str) -> tuple[Optional[int], Optional[int]]:
    """How much a mounted file system uses, and how much it has free.

    Used is what is free to nobody (f_blocks − f_bfree) and free what anyone
    can use (f_bavail), as `df` counts them. What ext4 keeps for root (5 %
    by default) is neither: it stays out with the tables, and `render.space`
    calls it «Reserved». Counted as used, it read as several times the data.

    A dump records statvfs's own fields, so what they mean is decided when
    they are read. Older dumps kept the pair already worked out, and those
    before 20 November 2026 counted root's reserve as used.
    """
    def measure() -> Optional[list[int]]:
        try:
            st = os.statvfs(mountpoint)
        except OSError:
            return None
        return [st.f_blocks, st.f_bfree, st.f_bavail, st.f_frsize]

    if sysroot.active() and not sysroot.did_record("statfs"):
        return sysroot.recorded("statvfs", mountpoint, measure) or (None, None)
    fields = sysroot.recorded("statfs", mountpoint, measure)
    if not fields:
        return None, None
    blocks, free_blocks, available, block = fields
    return (blocks - free_blocks) * block, available * block


def _supports_discard(base: pathlib.Path) -> Optional[bool]:
    """Whether the drive accepts being told which blocks are unused (TRIM)."""
    maximum = read_int(str(base / "queue" / "discard_max_bytes"))
    return None if maximum is None else maximum > 0


class _Mounted(NamedTuple):
    """What is mounted, read once a sample for every drive."""
    where: dict[str, tuple[str, str]]
    with_discard: set[str]
    fstrim_timer: bool
    # What holds a part of something mounted, and isn't what `where` names.
    members: set[str]


def _mounted() -> _Mounted:
    table = read_text(PROC_MOUNTS) or ""
    where = _mounts(table)
    return _Mounted(where, _mounted_with_discard(table), _fstrim_enabled(), _members(where))


# Each mounted btrfs, with its devices by name (Documentation/ABI/testing/
# sysfs-fs-btrfs, Linux 7.3): /proc/mounts names only one of them.
SYS_BTRFS = pathlib.Path("/sys/fs/btrfs")


def _members(where: dict[str, tuple[str, str]]) -> set[str]:
    """The partitions and disks under what is mounted from several: a RAID, a
    volume group, a btrfs."""
    names = set(where)
    if any(filesystem == "btrfs" for filesystem, _mountpoint in where.values()):
        for devices in sysroot.path(SYS_BTRFS).glob("*/devices"):
            try:
                names.update(os.listdir(devices))
            except OSError:
                pass
    found, left, block = set(), list(names), sysroot.path(SYS_BLOCK)
    while left:
        name = left.pop()
        if name in found:
            continue
        found.add(name)
        # A partition of a RAID (md126p1) or of a bcache is in the folder of
        # what it is a part of, and what is under is under that.
        for folder in (block / name, *(p.parent for p in block.glob(f"*/{name}"))):
            try:
                left.extend(os.listdir(folder / "slaves"))
            except OSError:
                pass
    return found - set(where)


def _mounted_with_discard(table: str) -> set[str]:
    """The partitions mounted with the `discard` option, from `/proc/mounts`."""
    found: set[str] = set()
    for line in table.splitlines():
        fields = line.split()
        if len(fields) >= 4 and fields[0].startswith("/dev/") \
                and "discard" in fields[3].replace("=", ",").split(","):
            found.add(fields[0][len("/dev/"):])
    return found


# Where systemd leaves the link of an enabled timer.
FSTRIM_ENABLED = "/etc/systemd/system/timers.target.wants/fstrim.timer"


def _fstrim_enabled() -> bool:
    return os.path.lexists(sysroot.path(FSTRIM_ENABLED))


def _mounts(table: str) -> dict[str, tuple[str, str]]:
    """Which partition is mounted where, and with what file system, from
    `/proc/mounts`."""
    found: dict[str, tuple[str, str]] = {}
    for line in table.splitlines():
        fields = line.split()
        if len(fields) < 3:
            continue
        source, mountpoint, filesystem = fields[0], fields[1], fields[2]
        if filesystem in VIRTUAL_FILESYSTEMS or not source.startswith("/dev/"):
            continue
        mountpoint = sysroot.unescape_mount(mountpoint)
        name = sysroot.block_device(source, mountpoint)
        name = below_device_mapper(name) or name
        # The first mount wins: with btrfs subvolumes the same partition
        # shows many times, and the root is the one that matters. On an image
        # system (OSTree, bootc) the root is an overlay and the partition's
        # first is /etc, a corner of it: any other says more.
        known = found.get(name)
        if known is None or _root_rank(mountpoint) < _root_rank(known[1]):
            found[name] = (filesystem, mountpoint)
    return found


# Of a partition's mounts, the one shown: the root, OSTree's /sysroot (the
# whole of the system's partition), any other, and /etc the last.
_ROOT_RANK = {"/": 0, "/sysroot": 1, "/etc": 3}


def _root_rank(mountpoint: str) -> int:
    return _ROOT_RANK.get(mountpoint, 2)


def below_device_mapper(name: str) -> Optional[str]:
    """The partition under a device-mapper (LUKS, LVM, or LVM on LUKS), by
    each one's `slaves`: what is mounted from /dev/mapper lives there. None
    where it isn't one, or where it spans more than one device (a volume
    group on two disks, a RAID): that space is no single partition's."""
    if not name.startswith("dm-"):
        return None
    seen = set()
    while name.startswith("dm-") and name not in seen:
        seen.add(name)
        try:
            below = sorted(os.listdir(sysroot.path(SYS_BLOCK) / name / "slaves"))
        except OSError:
            return None
        if len(below) != 1:
            return None
        name = below[0]
    return None if name.startswith("dm-") else name


def device_mounts(table: str) -> list[str]:
    """Every mount point of a device in `/proc/mounts`, a btrfs subvolume's
    too: `_mounts` keeps one per partition."""
    points = []
    for line in table.splitlines():
        fields = line.split()
        if len(fields) >= 3 and fields[0].startswith("/dev/") \
                and fields[2] not in VIRTUAL_FILESYSTEMS:
            points.append(sysroot.unescape_mount(fields[1]))
    return points
