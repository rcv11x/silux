"""What sits on the PCI bus, and what the board has enabled.

Two providers. `PlatformInfo` runs once: IOMMU, virtualization, the sensor
chip, the sound codec. `PciDevices` runs every sample, since a device's
link changes on its own: an idle graphics card drops it to save power.

A part Silux already names elsewhere keeps that name instead of pci.ids's
raw one (the disk as on Storage, the card as on Graphics, the NIC as on
Network), so `PciDevices` runs after those three in `collector.py`.
"""

from __future__ import annotations

import dataclasses
import glob
import os
import pathlib
import re
from typing import Optional

from .. import pciids, sysroot
from ..model import PciDevice, PcieLink, Platform
from ..pci_address import PCI_NAME, is_pci_name
from ..uevents import DeviceChanges, Discovery
from . import hdaudio
from .base import (
    Draft,
    Provider,
    is_suspended,
    is_virtual_machine,
    read_hex,
    read_text,
)
from .drm import VENDORS, _aer, _link, _pcie_chain
from .storage import _link as storage_link
from .sysfs_cpu import common_flags

DEVICES = "/sys/bus/pci/devices"

# PCI classes shown, by their first four digits. Bridges and the like are
# not devices anyone looks for by name.
CLASSES = {
    "0300": "gpu", "0302": "gpu", "0380": "gpu",
    "0108": "nvme", "0106": "sata", "0104": "sata",
    "0200": "ethernet", "0280": "wifi",
    "0c03": "usb", "0403": "audio", "0401": "audio",
}
# Order: what goes in a slot first, the board's controllers after.
IN_A_SLOT = ("gpu", "nvme", "ethernet", "wifi")
ORDER = ("gpu", "nvme", "ethernet", "wifi", "sata", "usb", "audio")

_ADDRESS = PCI_NAME


# A board's own sensor chips: Super I/Os and the LM family.
SENSOR_CHIP = re.compile(r"^(nct\d+|it\d+|w836\d+|f71\d+|smsc|lm\d+|nzxt)")

# Devices whose only driver doesn't come with the kernel, by PCI ID, and
# that driver. Broadcom's `wl` (broadcom-sta) lists the BCM43142, for which
# the kernel has none.
OUT_OF_TREE_DRIVERS = {(0x14E4, 0x4365): "wl"}


_HDA_CODEC = re.compile(r"hdaudioC(\d+)D\d+")


def _supplier(node: pathlib.Path) -> Optional[str]:
    """The PCI device this one depends on, by the device link the kernel
    publishes in it (`supplier:pci:<address>`,
    Documentation/driver-api/device_link.rst): a graphics card's sound points
    to its GPU. An Arc's sound sits behind its own switch port, at another
    address than the GPU, and only this says whose it is. None without one,
    or with more than one."""
    try:
        found = [child.name.split("supplier:pci:", 1)[1] for child in node.iterdir()
                 if child.name.startswith("supplier:pci:")]
    except OSError:
        return None
    return found[0] if len(found) == 1 and _ADDRESS.fullmatch(found[0]) else None


def _hdmi_audio(node: pathlib.Path) -> bool:
    """Whether this sound controller's codecs are all HDMI or DisplayPort,
    as Devices tells a graphics card's sound. Named without waking them
    (`hdaudio`); an old dump's, by the ALSA cards of the `hdaudioC<card>D<n>`
    under its node."""
    try:
        cards = sorted({m.group(1) for child in node.iterdir()
                        if (m := _HDA_CODEC.fullmatch(child.name))})
    except OSError:
        return False
    codecs = hdaudio.under(node, cards)
    return bool(codecs) and all("HDMI" in codec for codec in codecs)


def _driver(node: pathlib.Path) -> Optional[str]:
    """The driver bound to a device, by the name its link points to."""
    try:
        link = node / "driver"
        return link.resolve().name if link.exists() else None
    except OSError:
        return None


class PciDevices(Provider):
    """The PCI devices with their name, driver and link."""

    name = "pci"
    provides = "pci_devices"

    def __init__(self, changes: Optional[DeviceChanges] = None) -> None:
        # The devices don't change while Silux runs; their links do.
        self._fixed: Optional[list[dict]] = None
        # The driver each one has: a driver installed or loaded binds with an
        # event of the device's, seen at the next sample.
        self._drivers = Discovery(changes, ("pci",), self._find_drivers)
        # Each slot's last link. Its maximum doesn't change and isn't reread.
        self._links: dict[str, PcieLink] = {}

    def available(self) -> bool:
        return os.path.isdir(sysroot.path(DEVICES))

    def collect(self, draft: Draft) -> None:
        if self._fixed is None:
            self._fixed = self._enumerate()
        own = self._own_names(draft)
        drivers = self._drivers.get()
        out = []
        for fixed in self._fixed:
            # Without its device id and without a name of its own (a disk's
            # model, a card's), nothing can name it nor say what it lacks:
            # «— · SATA · —» under «No driver» was a VMD's controller whose
            # id a dump didn't keep. A device that can't be identified isn't
            # listed.
            if fixed["ids"][1] is None and not own.get(fixed["slot"]):
                continue
            node = pathlib.Path(sysroot.path(f"{DEVICES}/{fixed['slot']}"))
            # A link only means something for what goes in a slot. USB, SATA
            # and sound controllers live inside the chipset or the processor,
            # and their node reports the chipset's internal link, which would
            # read as a slot at half speed. A suspended card isn't asked:
            # reading its link wakes it since Linux 6.18 (`is_suspended`).
            suspended = fixed["kind"] in IN_A_SLOT and is_suspended(node)
            previous = self._links.get(fixed["slot"])
            if fixed["kind"] not in IN_A_SLOT or suspended:
                link = None
            elif (fixed["kind"] == "nvme"
                    and (drive_link := storage_link(fixed["slot"], previous)) is not None):
                # Its own, as on Storage: two pages can't differ on one drive.
                link = dataclasses.replace(drive_link, **_aer(node))
            else:
                link = _link(node, previous, is_virtual_machine(draft))
            if link is not None:
                self._links[fixed["slot"]] = link
            # Intel's integrated GPU reports no link because it hangs from
            # none, being inside the processor: a link with no figures at all
            # is not unknown, it doesn't exist.
            if link is not None and not any((link.current_speed_gts, link.max_speed_gts,
                                               link.current_width, link.max_width)):
                link = None
            if fixed["kind"] == "audio" and "hdmi_audio" not in fixed:
                fixed["hdmi_audio"] = _hdmi_audio(node)
                fixed["supplier"] = _supplier(node)
            out.append(PciDevice(
                slot=fixed["slot"], kind=fixed["kind"],
                name=own.get(fixed["slot"]) or _bare_name(fixed),
                vendor=fixed["vendor"], driver=drivers.get(fixed["slot"]),
                link=link,
                # One in the processor or the chipset, straight under the
                # root, has no link to wait for: it says where it is.
                asleep=suspended and is_pci_name(node.resolve().parent.name),
                slot_name=self._slot_name(node, draft.pci_slot_names),
                vendor_id=fixed["ids"][0], device_id=fixed["ids"][1], pci_class=fixed["class_code"],
                hdmi_audio=fixed.get("hdmi_audio", False), supplier=fixed.get("supplier")))
        out.sort(key=lambda d: (ORDER.index(d.kind), d.slot))
        draft.pci_devices = out

    def _find_drivers(self) -> dict[str, Optional[str]]:
        return {fixed["slot"]: _driver(pathlib.Path(sysroot.path(f"{DEVICES}/{fixed['slot']}")))
                for fixed in self._fixed or ()}

    @staticmethod
    def _enumerate() -> list[dict]:
        raws = []
        for path in sorted(glob.glob(os.path.join(sysroot.path(DEVICES), "*"))):
            slot = os.path.basename(path)
            if not _ADDRESS.fullmatch(slot):
                continue
            base = sysroot.unrooted(path)
            code = (read_text(f"{base}/class") or "")[2:6]
            kind = CLASSES.get(code)
            if kind is None:
                continue
            if kind == "ethernet" and os.path.isdir(os.path.join(path, "ieee80211")):
                # Some wireless cards declare the Ethernet class (an Atheros
                # AR242x): the wireless stack hangs its radio from them.
                kind = "wifi"
            raws.append({"slot": slot, "kind": kind, "class_code": code,
                           "ids": (read_hex(f"{base}/vendor"), read_hex(f"{base}/device"))})
        pairs = [c["ids"] for c in raws if None not in c["ids"]]
        names = pciids.lookup(pairs) if pairs else {}
        for raw in raws:
            vendor, model = names.get(raw["ids"], (None, None))
            # A device pci.ids doesn't know yet still has a vendor id.
            raw["vendor"] = vendor or VENDORS.get(raw["ids"][0])
            raw["name"] = model
        return raws

    @staticmethod
    def _own_names(draft: Draft) -> dict[str, str]:
        """The name each part already has on its page, by address."""
        own: dict[str, str] = {}
        for gpu in draft.gpus:
            if gpu.get("pci_slot") and gpu.get("name"):
                own[gpu["pci_slot"]] = gpu["name"]
        for disk in draft.disks:
            if getattr(disk, "pci_slot", None) and disk.model:
                own[disk.pci_slot] = disk.model
        for interface in draft.network:
            slot = getattr(interface, "pci_slot", None)
            name = getattr(interface, "display_name", None)
            if slot and name and name != interface.name:
                own[slot] = name
        return own

    @staticmethod
    def _slot_name(node: pathlib.Path, names: dict) -> Optional[str]:
        """The slot's name, if the firmware's table points to this device or
        to a bridge above it (a graphics card brings its own)."""
        if not names:
            return None
        for hop in _pcie_chain(node):
            if (name := names.get(hop.name)):
                return name
        return None


def _bare_name(raw: dict) -> Optional[str]:
    """A device's name when no page names it. A GPU no driver here describes
    goes by what it's sold as, as on Graphics: Mesa's name for an Intel
    («HD Graphics 530»), the bracketed one of pci.ids for the rest, not
    «Skylake-S GT2 [HD Graphics 530]»."""
    name = raw["name"]
    if raw["kind"] != "gpu":
        return name
    from .. import db

    vendor_id, device_id = raw["ids"]
    if vendor_id == 0x8086 and device_id is not None:
        if commercial := db.intel_gpu_name(device_id):
            return commercial
    return pciids.split_name(name)[1] if name else None


VIRTUALIZATION_FLAGS = {"VT-x": "vmx", "AMD-V": "svm"}


def virtualization_state(declared: Optional[str], cpuid_read: bool, flags: frozenset[str],
                         kvm: bool, guest: bool,
                         xen: bool = False) -> tuple[Optional[str], Optional[str]]:
    """The kind of virtualization and how it is (`Platform.virtualization`):
    decided here only, for every page and the report.

    `declared` is what CPUID says («VT-x», «AMD-V»), `flags` what the kernel
    lists in /proc/cpuinfo and `kvm` whether /dev/kvm exists: KVM's module
    only loads with it on. The kernel takes the flag off when it can't be
    used: on AMD, turned off by the BIOS (`init_amd`, since Linux 6.7); on
    Intel, that or left off by a kernel built without KVM
    (`init_ia32_feat_ctl`, since 5.6). An older kernel lists it either way.
    Under `xen`, the system that manages its guests isn't shown the flag,
    which Xen itself is using: nothing is said.
    """
    kind = declared or next((k for k, flag in VIRTUALIZATION_FLAGS.items() if flag in flags), None)
    listed = kind is not None and (not flags or VIRTUALIZATION_FLAGS[kind] in flags)
    if listed and kvm:
        return kind, "active"
    if guest:
        # What a guest has is up to its hypervisor, not to a BIOS.
        return kind, "guest"
    if xen and not listed:
        return None, None
    if kind is None:
        # Not read isn't «not supported»: an ARM has no CPUID to ask.
        return None, "unsupported" if cpuid_read else None
    return kind, "present" if listed else "off"


class PlatformInfo(Provider):
    """IOMMU, virtualization, above-4G decoding and the board's chips, once."""

    name = "platform"
    provides = "platform"
    static = True

    def collect(self, draft: Draft) -> None:
        kind, state = self._virtualization(draft)
        draft.platform = Platform(
            iommu_groups=self._iommu(),
            virtualization=state, virtualization_kind=kind,
            above_4g_devices=self._above_4g(),
            sensor_chip=self._sensor_chip(),
            audio_codec=self._codec(),
        )

    @staticmethod
    def _iommu() -> Optional[int]:
        groups = glob.glob(os.path.join(sysroot.path("/sys/kernel/iommu_groups"), "*"))
        return len(groups) or None

    @staticmethod
    def _virtualization(draft: Draft) -> tuple[Optional[str], Optional[str]]:
        # `/dev/kvm` isn't under /sys or /proc: asked through `recorded` so a
        # dump keeps its machine's answer.
        kvm = sysroot.recorded("plataforma", "kvm", lambda: os.path.exists("/dev/kvm"))
        cpu = next(iter(draft.types.values()), {})
        return virtualization_state(cpu.get("virtualization"), cpu.get("signature") is not None,
                                    common_flags(), bool(kvm), is_virtual_machine(draft),
                                    xen=read_text("/sys/hypervisor/type") == "xen")

    @staticmethod
    def _above_4g() -> int:
        count = 0
        for path in glob.glob(os.path.join(sysroot.path(DEVICES), "*", "resource")):
            for line in (read_text(sysroot.unrooted(path)) or "").splitlines():
                fields = line.split()
                try:
                    if len(fields) >= 2 and int(fields[1], 16) and int(fields[0], 16) >= 1 << 32:
                        count += 1
                        break
                except ValueError:
                    continue
        return count

    @staticmethod
    def _sensor_chip() -> Optional[str]:
        """The board's sensor chip: a Super I/O or a sensor of its own. Not
        a maker's firmware interface (asus, dell_smm, thinkpad, the `*_wmi`),
        which reads another driver's chip or none."""
        for path in sorted(glob.glob(os.path.join(sysroot.path("/sys/class/hwmon"), "*", "name"))):
            name = read_text(sysroot.unrooted(path)) or ""
            if SENSOR_CHIP.match(name):
                return name
        return None

    @staticmethod
    def _codec() -> Optional[str]:
        """The board's sound codec. HDMI codecs belong to the graphics card."""
        return next((name for name in hdaudio.all_codecs() if "HDMI" not in name), None)
