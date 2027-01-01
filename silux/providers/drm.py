"""Graphics cards, from /sys/class/drm.

There is no CPUID here: each driver publishes its own data where it sees
fit. Common to all are the PCI node (vendor, device, subsystem, link) and
the video connectors. From there:

- **amdgpu** says the most: VRAM, the DPM clock table, usage, VBIOS and a
  full hwmon. Almost everything GPU-Z shows comes from here.
- **i915 and xe** (Intel) give the graphics engine's clocks and little more,
  which is fair: an integrated GPU has no VRAM or VBIOS of its own.
- **nouveau** gives the PCI node and stops; NVIDIA's proprietary driver
  publishes nothing in sysfs and needs NVML. That is said instead of showing
  an empty card.

The marketing name comes from `pci.ids`, ambiguous on recent cards («Radeon
RX 9070/9070 XT/9070 GRE» is three models); the driver settles it through
Vulkan, in another provider. This one keeps the name it knows.
"""

from __future__ import annotations

import dataclasses
import os
import pathlib
import re
import time
from typing import Optional

from .. import amdgpu, drmmode, edid, gpumetrics, i915, kernel, pciids, sysroot, thermal, xe
from ..i18n import _
from ..model import (
    RADEON_APUS,
    RADEON_CHIPSET_IGPS,
    Display,
    GpuClockLevel,
    GpuClocks,
    GpuEngine,
    GpuMemory,
    Need,
    PcieLink,
)
from ..pci_address import PCIE_WIDTHS, VIRTUAL_PORTS, is_pci_name
from ..privileged.client import HelperError, PmuUnsupported, PrivilegedClient
from ..uevents import DeviceChanges, Discovery
from . import devicetree
from .base import (
    Draft,
    Provider,
    hwmon_label,
    is_suspended,
    is_virtual_machine,
    read_hex,
    read_hwmon_once,
    read_int,
    read_text,
    set_hwmon_once,
    voltages_left_at_zero,
)
from .counters import increase, window_s
from .dmi import PORTABLE_CHASSIS
from .rapl import Discarded, package_ceiling_w

SYS_DRM = "/sys/class/drm"
SYS_PCI = "/sys/bus/pci/devices"

# Who makes the chip, not always who sells the card.
VENDORS = {
    0x1002: "AMD",
    0x1022: "AMD",
    0x10DE: "NVIDIA",
    0x8086: "Intel",
    0x1AF4: "Red Hat",       # virtio-gpu
    0x15AD: "VMware",
    0x1234: "QEMU",
    0x1A03: "ASPEED",
    0x102B: "Matrox",
}

# A USB display adapter's driver: DisplayLink's evdi makes a DRM card per
# output, on a platform device (`platform/evdi.N`), with no GPU behind it.
# The working GPU renders what it shows.
USB_DISPLAY_DRIVERS = frozenset(("evdi",))
# The drivers of a graphics device a hypervisor emulates: no silicon below.
VIRTUAL_DRIVERS = frozenset(("bochs-drm", "bochs", "virtio_gpu", "virtio-gpu",
                               "qxl", "vmwgfx", "vboxvideo", "cirrus", "cirrus-qemu",
                               "hyperv_drm", "virtio-pci", "virtio-mmio"))
# virtio-gpu hangs its DRM device from the transport's (`drm_dev_alloc(&driver,
# vdev->dev.parent)` in virtgpu_drv.c, Linux 6.18), whose driver is the
# transport's: the GPU's own is the virtio child's.
VIRTIO_TRANSPORTS = frozenset(("virtio-pci", "virtio-mmio"))

# Those that publish almost nothing, and why is worth saying.
BLIND_DRIVERS = {
    "nvidia": ("prov.drm.nvidia", "prov.drm.nvidia.hint"),
    "nouveau": ("prov.drm.nouveau", "prov.drm.nouveau.hint"),
    # i915 and xe are not here on purpose: GpuState sets their notice, as it
    # depends on whether the user gave permissions, which changes mid-session.
    # A static provider reads this table, once.
}

# An Intel GPU has no hwmon on its DRM node and its PMU publishes no
# energy event, so it reports neither temperature nor watts by itself.
# Its power comes from RAPL's «uncore» domain (PP1, providers/rapl.py),
# which follows the GPU's actual clock, not the requested one
# (measured on a UHD 630 with glmark2).

# Usage and power do exist, but only as kernel counters, read by the
# privileged helper. The user is NOT told to lower
# /proc/sys/kernel/perf_event_paranoid: it is a system-wide lock (at 0 any
# unprivileged process can profile the whole machine), and the middle value,
# 1, does not help either.
#
# The temperature is not here: DerivedSensors says it, with the package's.
# With its counters read ("hardware") nothing is missing to say.
INTEL_NOTICES = {
    "root": ("prov.drm.intelroot", "prov.drm.intelroot.hint", ""),
    "driver": ("prov.drm.inteldriver", "prov.drm.inteldriver.hint",
               "prov.drm.inteldriver.detail"),
    "unopened": ("prov.drm.intelunopened", "prov.drm.intelunopened.hint",
                 "prov.drm.intelunopened.detail"),
}

# Where the kernel publishes each PMU and its events; readable without
# permissions, so it says whether a card has busy counters at all.
EVENT_SOURCE = "/sys/bus/event_source/devices"
BUSY_EVENT = re.compile(r"^[a-z]+\d+-busy$")

# How the kernel names each engine and what it does. The name's prefix is
# enough: rcs0 draws, vcs1 is the second decoder.
INTEL_ENGINES = {
    "rcs": "engine.render",
    "ccs": "engine.compute",
    "bcs": "engine.copy",
    "vcs": "engine.video",
    "vecs": "engine.videoenhance",
}

# The GPU's power plane in RAPL. It is the processor's integrated GPU's, so it
# is not given to a dedicated card even if it is Intel.
ENERGY_PMU = ("power", "energy-gpu")

# The smallest jump a reset counter taken for a wrap can make, in µJ: 2³²
# units at the finest unit an energy status register gives, 2⁻¹⁶ J (its
# shift is 14 on DG2: some 262 kJ there).
SMALLEST_WRAP_UJ = 2 ** 32 * 1_000_000 // 2 ** 16

# «0: 500Mhz », «1: 1150Mhz *»: the asterisk marks the clock in use. On older
# cards this is a real DPM table with eight steps. On RDNA3 and RDNA4 it is
# three lines (minimum, current and maximum), and the first may come with
# «S:» instead of a number: the GPU in deep idle, at 0 MHz. So the index is
# taken as text and dropped if not a number.
_DPM_LEVEL = re.compile(r"^\s*(\w+)\s*:\s*([\d.]+)\s*([MG])hz\s*(\*?)", re.IGNORECASE)
# «32.0 GT/s PCIe»
_SPEED = re.compile(r"([\d.]+)\s*GT/s")


# AMD writes the integrated GPU's name inside the processor's brand string:
# «AMD Ryzen 7 7445HS w/ Radeon 740M Graphics». Needed because pci.ids does
# not always carry the marketing name (it calls 1002:1901 just «HawkPoint2»,
# without the usual brackets).
_IGPU_IN_BRAND = re.compile(r"\bw/\s+(Radeon\s+[\w\s]*?)\s*Graphics\b",
                               re.IGNORECASE)


def _cpu_igpu(draft) -> Optional[str]:
    """The integrated GPU's marketing name, if the processor declares it."""
    for entry in draft.types.values():
        if match := _IGPU_IN_BRAND.search(entry.get("brand") or ""):
            return " ".join(match.group(1).split())
    return None


# pci.ids' names that say what a device is, not what it's sold as: an Intel
# integrated GPU by its processor's family, «(primary)» for the first PCI
# function of an old chipset's graphics.
_ONLY_A_FAMILY = re.compile(r"Graphics Controller|\((?:primary|secondary)\)")
INTEL = 0x8086
AMD = 0x1002


def _amd_commercial_name(name: Optional[str], vendor_id: int, device_id: int,
                         revision: Optional[int]) -> Optional[str]:
    """libdrm's name for an AMD card by device and revision, read without
    waking it: the one Mesa gives it, where pci.ids lists every product sold
    under the ID («Radeon 540X/550X/630 / RX 640 / E9171 MCM»). `name`
    otherwise: one product named already, maybe by the subsystem's line
    («HELLHOUND RX 7900 GRE»), says more than the table, and the table's
    own «RX 550 / 550 Series» no less."""
    if vendor_id != AMD or (name and "/" not in name):
        return name
    from .. import db

    libdrm = db.amdgpu_name(device_id, revision)
    return libdrm if libdrm and "/" not in libdrm else name


def _intel_commercial_name(name: Optional[str], vendor_id: int, device_id: int) -> Optional[str]:
    """«HD Graphics 4600» where pci.ids says «4th Gen Core Processor
    Integrated Graphics Controller», or where there is no pci.ids at all:
    Mesa's name for the device ID, which ships with Silux."""
    if vendor_id != INTEL or (name and not _ONLY_A_FAMILY.search(name)):
        return name
    from .. import db

    commercial = db.intel_gpu_name(device_id)
    if commercial or not name:
        return commercial
    # Older than Mesa names: «Mobile GM965/GL960 Integrated Graphics».
    name = re.sub(r"\s*\((?:primary|secondary)\)", "", name)
    return re.sub(r"\s+Controller$", "", name.strip())


def _intel_codename_only(gpu: dict, vendor_id: int) -> bool:
    """Whether an older pci.ids gave an Intel GPU only its codename:
    «AlderLake-S GT1», where newer files write «Alder Lake-S GT1 [UHD
    Graphics 770]». Every Intel GPU's marketing name says «Graphics»."""
    name = gpu.get("name") or ""
    return (vendor_id == INTEL and not gpu.get("codename") and bool(name)
            and "graphics" not in name.lower() and "/" not in name)


# Words that say nothing of which GPU it is.
_GENERIC_WORDS = frozenset(("graphics", "controller", "integrated", "series", "mobile",
                            "and", "with", "the"))


def _names_the_gpu(subsystem_model: str, device_name: Optional[str]) -> bool:
    """Whether a subsystem's name in pci.ids is the card's own («Radeon RX
    9070 XT» for «Radeon RX 9070/9070 XT/9070 GRE») and not the machine the
    GPU came in («EliteDesk 800 G1», «ThinkPad T14»), which pci.ids also
    writes there: it shares a word with the device's name."""
    def words(text: Optional[str]) -> set[str]:
        return set(re.findall(r"[a-z]{2,}", (text or "").lower())) - _GENERIC_WORDS

    return bool(words(subsystem_model) & words(device_name))


def cards() -> list[pathlib.Path]:
    """The cardN nodes, without their connectors (named cardN-DP-1)."""
    root = pathlib.Path(sysroot.path(SYS_DRM))
    if not root.is_dir():
        return []
    found = [p for p in root.glob("card*") if re.fullmatch(r"card\d+", p.name)]
    return sorted(found, key=lambda p: int(p.name[4:]))


class DrmGpus(Provider):
    """Identity, memory, link and video outputs: everything that does not change."""

    name = "drm-gpus"
    provides = "gpus"
    static = True

    def available(self) -> bool:
        # /sys/class/drm appears when drm.ko loads: a machine with it as a
        # module and no GPU never loads it, nor one booted with nomodeset.
        # The PCI bus still says whether there's a GPU (`collect`: none, or
        # one named without its driver); only with neither can't it be seen.
        return (os.path.isdir(sysroot.path(SYS_DRM))
                or os.path.isdir(sysroot.path(SYS_PCI)))

    def unavailable_reason(self):
        if self.available():
            return None
        return ("gpus", Need.PLATFORM,
                _("prov.drm.nosysfs"), _("prov.drm.nosysfs.hint"), "",
                _("prov.missing.detail").format(ruta=SYS_DRM))

    def collect(self, draft: Draft) -> None:
        nodes = []
        for node in cards():
            if _driver(node / "device") in USB_DISPLAY_DRIVERS:
                draft.usb_display_outputs.extend(_outputs(node.name))
            elif not _is_npu(node / "device"):
                nodes.append(node)
        drawing = _the_chips_gpus(nodes)
        # Listed once and handed out: with two cards and no driver, the first
        # card takes the first one on the bus.
        no_driver = _gpus_on_bus()
        if not nodes and not no_driver:
            if devicetree.is_described():
                # A machine described by a device tree (ARM's, most of them)
                # may have its GPU on the platform bus, not PCI (vc4,
                # panfrost, lima, msm, etnaviv): with its driver not loaded,
                # nothing lists it, and none being seen says nothing about
                # none.
                draft.note("gpus", Need.DRIVER, _("prov.drm.nogpu"),
                           _("prov.drm.nogpu.devicetree"), key="prov.drm.nogpu.devicetree")
            else:
                draft.note(
                    "gpus", Need.HARDWARE,
                    _("prov.drm.nogpu"), _("prov.drm.nogpu.hint"),
                )
            return

        if nodes:
            draft.capabilities.add("drm")
        for index, node in enumerate(nodes):
            device = node / "device"
            gpu = draft.gpu(index)
            gpu["drm_node"] = node.name
            gpu["pci_slot"] = _slot(device)
            if _in_the_chip(device):
                gpu["pci_slot"], gpu["on_soc"] = None, True
                gpu["display_only"] = not _has_render_node(device) or (
                    bool(drawing) and node.name not in drawing and any(node.glob("card*-*")))
            gpu["driver"] = _driver(device)
            gpu["primary"] = read_int(f"{device}/boot_vga") == 1
            # First, before touching anything that wakes it. The identity
            # (vendor, device, revision) is stored by the kernel at enumeration
            # and read without waking it; link, memory and driver are not.
            asleep = _left_asleep(device)
            gpu["suspended"] = asleep

            self._identity(gpu, device, draft, asleep)
            if gpu["driver"] in GENERIC_FRAMEBUFFER or not gpu.get("vendor_id"):
                self._bus_identity(gpu, draft, index, no_driver)
            if gpu["driver"] in ("i915", "xe"):
                gpu["engines"] = _intel_engines(node)
                # An Intel integrated GPU gives its temperature by no path: i915
                # and xe register hwmon only on dedicated cards
                # (i915_hwmon_register returns if !IS_DGFX; xe_hwmon too). An
                # Arc does, by hwmon. Whether there is something to read is
                # checked, not assumed from the driver: listing a folder wakes
                # nobody.
                hwmon = _hwmon(device)
                gpu["no_temperature_sensor"] = not (
                    hwmon is not None and any(hwmon.glob("temp*_input")))
            elif gpu["driver"] == "radeon" and not asleep:
                # radeon registers hwmon only for the internal sensors it reads
                # (radeon_hwmon_init, by int_thermal_type, Linux 6.x). Without
                # it the chip may still have one: an ADT7473's or an EMC2103's
                # with internal, an external one on the card's I2C bus, an old
                # BIOS table that names none. So not «it has no sensor», as
                # nouveau on a 3070: radeon doesn't publish its temperature. A
                # sleeping card decides nothing.
                hwmon = _hwmon(device)
                gpu["temperature_unpublished"] = not (
                    hwmon is not None and any(hwmon.glob("temp*_input")))
            gpu["displays"] = _outputs(node.name, ask_modes=not asleep)
            if asleep:
                _note_asleep(draft, index, gpu)
            else:
                gpu["link"] = _link(device, virtual=is_virtual_machine(draft))
                gpu["memory"] = _total_memory(device)
                self._ask_the_driver(gpu, device)
            gpu["integrated"] = _is_integrated(gpu, device)
            _apu_codename_apart(gpu)
            if gpu["driver"] in VIRTUAL_DRIVERS:
                gpu["virtual"] = True

            notice = BLIND_DRIVERS.get(gpu["driver"] or "")
            if gpu["driver"] == "nouveau" and not asleep:
                # Without the card's firmware path to its sensors (an Ampere
                # through GSP), nouveau registers no hwmon at all: not even
                # the temperature it gives on older cards. Looked at, not
                # assumed from the generation.
                hwmon = _hwmon(device)
                gpu["temperature_unpublished"] = not (
                    hwmon is not None and any(hwmon.glob("temp*_input")))
                if gpu["temperature_unpublished"]:
                    notice = ("prov.drm.nouveau", "prov.drm.nouveau.hint.nosensor")
            if notice:
                # It has a driver: it is the open one, and that is said.
                title = _("prov.drm.nouveau.title") if notice[0] == "prov.drm.nouveau" else ""
                draft.note(f"gpus.{index}", Need.DRIVER,
                           *(_(entry_key) for entry_key in notice), key=notice[0], title=title)

        self._without_a_node(draft, no_driver)
        _name_monitors(draft.gpus)

    def _without_a_node(self, draft: Draft, on_bus: list[pathlib.Path]) -> None:
        """The cards on the bus that no DRM node stands for, listed anyway.

        With no driver (nouveau blacklisted and NVIDIA's not installed), or
        with one that publishes no graphics (vfio-pci for a virtual machine,
        NVIDIA's without nvidia-drm), the card was missing from the list.
        """
        listed = {gpu.get("pci_slot") for gpu in draft.gpus}
        for device in on_bus:
            if device.name in listed:
                continue
            index = len(draft.gpus)
            gpu = draft.gpu(index)
            gpu["pci_slot"] = device.name
            gpu["driver"] = _driver(device)
            gpu["primary"] = read_int(f"{device}/boot_vga") == 1
            # Without a driver nothing can wake it, and the graphics APIs,
            # which wait for a sleeping card, have nothing to wait for.
            asleep = gpu["driver"] is not None and is_suspended(device)
            gpu["suspended"] = asleep
            self._identity(gpu, device, draft, asleep)
            if not asleep:
                gpu["link"] = _link(device, virtual=is_virtual_machine(draft))
            gpu["integrated"] = _is_integrated(gpu, device)
            card = gpu.get("name") or _("prov.drm.thiscard")
            if gpu["driver"] is None:
                draft.note(f"gpus.{index}", Need.DRIVER,
                           _("prov.drm.unbound").format(tarjeta=card),
                           _("prov.drm.unbound.hint"), key="prov.drm.unbound")
            elif asleep:
                _note_asleep(draft, index, gpu)
            else:
                draft.note(f"gpus.{index}", Need.DRIVER,
                           _("prov.drm.nodrm").format(tarjeta=card, driver=gpu["driver"]),
                           _("prov.drm.nodrm.hint"), key="prov.drm.nodrm")

    def _bus_identity(self, gpu: dict, draft: Draft, index: int,
                           candidate_cards: list) -> None:
        """Who the card is when the DRM node does not know.

        The fallback framebuffer hangs from a platform device, not PCI, so
        there is no `vendor` or `device` to read and the card came out all
        dashes, not even its name. The bus lists it, with a driver or without.
        """
        if not candidate_cards:
            return
        device = candidate_cards.pop(0)
        self._identity(gpu, device, draft)
        gpu["pci_slot"] = device.name
        # The DRM node is still the framebuffer's; link and memory are read
        # from the real device, which has them.
        if not is_suspended(device):
            gpu["link"] = _link(device, virtual=is_virtual_machine(draft))
        gpu["integrated"] = _is_integrated(gpu, device)
        draft.note(f"gpus.{index}", Need.DRIVER,
                   _("prov.drm.nodriver").format(
                       tarjeta=gpu.get("name") or _("prov.drm.thiscard")),
                   _("prov.drm.nodriver.hint"))

    @staticmethod
    def _ask_the_driver(gpu: dict, device: pathlib.Path) -> None:
        """What each driver only gives by ioctl.

        From amdgpu, memory, units and ROPs. From i915, the execution units,
        not in sysfs, which only OpenCL answered, counting something else.
        """
        if gpu.get("driver") == "i915":
            DrmGpus._ask_i915(gpu, device)
        if gpu.get("driver") == "xe":
            DrmGpus._ask_xe(gpu, device)
        if gpu.get("driver") != "amdgpu":
            return
        node = amdgpu.render_node(device)
        if not node:
            return
        info = sysroot.recorded("amdgpu", node, amdgpu.query, node,
                                expected_device_id=gpu.get("device_id"),
                                kind=amdgpu.DeviceInfo)
        if info is None:
            return

        gpu["memory"] = dataclasses.replace(
            gpu.get("memory") or GpuMemory(),
            kind=info.vram_type,
            bus_bits=info.vram_bits,
            data_rate_hz=info.memory_data_rate_hz,
            bandwidth_bytes=info.bandwidth_bytes,
        )
        gpu["compute_units"] = info.compute_units or gpu.get("compute_units")
        gpu["amd_family"], gpu["amd_revision"] = info.family, info.external_rev
        gpu["rops"] = info.rops
        gpu["shader_engines"] = info.shader_engines
        gpu["l2_cache_bytes"] = info.l2_cache_bytes
        gpu["infinity_cache_bytes"] = info.infinity_cache_bytes
        firmware = sysroot.recorded("amdgpu_vbios", node, amdgpu.vbios, node,
                                    kind=amdgpu.VbiosInfo)
        if firmware is not None:
            gpu["vbios_version"], gpu["vbios_date"] = firmware.version, firmware.date
        # With an underscore because it is not a model field: only
        # _is_integrated uses it, and freezing drops what it does not know.
        gpu["_is_apu"] = info.is_apu

    @staticmethod
    def _ask_xe(gpu: dict, device: pathlib.Path) -> None:
        """A dedicated card's memory, as xe manages it (`xe.query`).

        Asked only with the card awake (`collect` leaves a sleeping one
        alone): each xe ioctl takes a runtime PM reference, and would wake it.
        """
        node = i915.render_node(device)
        if not node:
            return
        info = sysroot.recorded("xe", node, xe.query, node, kind=xe.DeviceInfo)
        if info is None or not info.vram_bytes:
            return
        memory = gpu.get("memory") or GpuMemory()
        if not memory.total_bytes:
            gpu["memory"] = dataclasses.replace(memory, total_bytes=info.vram_bytes)

    @staticmethod
    def _ask_i915(gpu: dict, device: pathlib.Path) -> None:
        """An Intel GPU's execution units.

        The only place with the whole number. OpenCL answers subslices (five
        on an 80 EU Iris Xe G7), sixteen times smaller with the big ones'
        label.
        """
        node = i915.render_node(device)
        if not node:
            return
        info = sysroot.recorded("i915", node, i915.query, node,
                                expected_device_id=gpu.get("device_id"),
                                kind=i915.DeviceInfo)
        if info is None:
            return
        if info.local_memory_bytes:
            # A dedicated card's memory as the driver probed it, also where
            # no Vulkan driver is installed. Vulkan's heap, asked later,
            # leaves a known total alone; anv takes it from this figure.
            memory = gpu.get("memory") or GpuMemory()
            if not memory.total_bytes:
                gpu["memory"] = dataclasses.replace(memory,
                                                    total_bytes=info.local_memory_bytes)
        if info.eu_total is None:
            return
        gpu["compute_units"] = info.eu_total
        from .. import db

        # Some names in Mesa's table only get their number from the units.
        device_id = gpu.get("device_id")
        if device_id is not None and gpu.get("name") == db.intel_gpu_name(device_id):
            gpu["name"] = db.intel_gpu_name(device_id, info.eu_total)

    @staticmethod
    def _identity(gpu: dict, device: pathlib.Path, draft: Draft,
                   asleep: bool = False) -> None:
        # `draft` is needed at the end, to ask the processor's brand how its
        # integrated GPU is called.
        vendor_id = read_hex(device / "vendor")
        device_id = read_hex(device / "device")
        gpu["vendor_id"] = vendor_id
        gpu["device_id"] = device_id
        gpu["subsystem_vendor_id"] = read_hex(device / "subsystem_vendor")
        gpu["subsystem_device_id"] = read_hex(device / "subsystem_device")
        gpu["revision"] = read_hex(device / "revision")
        # The above is the PCI core's, stored at enumeration
        # (drivers/pci/pci-sysfs.c). This is the driver's, and may wake it:
        # with the card asleep, better no value than waking it.
        if not asleep:
            gpu["vbios"] = read_text(f"{device}/vbios_version")
            gpu["unique_id"] = read_text(f"{device}/unique_id")
        gpu["vendor"] = VENDORS.get(vendor_id or -1)

        if vendor_id is None or device_id is None:
            return
        sub = (gpu["subsystem_vendor_id"], gpu["subsystem_device_id"])
        subsystem = ()
        if all(v is not None for v in sub):
            subsystem = ((vendor_id, device_id, sub[0], sub[1]),)   # type: ignore[assignment]

        names = pciids.lookup([(vendor_id, device_id)], subsystems=subsystem)
        if found_one := names.get((vendor_id, device_id)):
            brand, model = found_one
            gpu["vendor"] = gpu["vendor"] or brand
            gpu["codename"], gpu["name"] = pciids.split_name(model)
        if _intel_codename_only(gpu, vendor_id):
            gpu["codename"], gpu["name"] = gpu["name"], None
        gpu["name"] = _intel_commercial_name(gpu.get("name"), vendor_id, device_id)

        if subsystem and (found_one := names.get(subsystem[0])):
            # Who built the card and what they called it: what turns «Radeon RX
            # 9070/9070 XT/9070 GRE» (three models) into the one it is.
            maker, model = found_one
            gpu["subsystem_name"] = maker or None
            entry_key, marketing_name = pciids.split_name(model)
            if marketing_name and _names_the_gpu(marketing_name, gpu.get("name")):
                gpu["name"] = marketing_name
            gpu["codename"] = gpu.get("codename") or entry_key

        # pci.ids only carries the full subsystem line for combinations someone
        # added, and a recent board seldom is. The vendor alone is: who built
        # the card is worth more than a dash.
        if not gpu.get("subsystem_name") and sub and sub[0] is not None:
            gpu["subsystem_name"] = pciids.vendor_name(sub[0])

        gpu["name"] = _amd_commercial_name(gpu.get("name"), vendor_id, device_id,
                                           gpu.get("revision"))

        # What pci.ids left without a marketing name. Only what is still called
        # by its codename is touched: one already saying «Radeon» came from
        # the database and is more specific.
        if (gpu.get("vendor") == "AMD"
                and "radeon" not in (gpu.get("name") or "").lower()
                and (integrated := _cpu_igpu(draft))):
            gpu["codename"] = gpu.get("codename") or gpu.get("name")
            gpu["name"] = integrated


def _apu_codename_apart(gpu: dict) -> None:
    """An AMD integrated GPU nobody names: pci.ids gives only its codename
    («Raphael», without brackets) and the processor's brand names no
    Radeon. The codename goes in its own field, and the GPU stays unnamed
    rather than titled by it."""
    name = gpu.get("name") or ""
    if (gpu.get("vendor") == "AMD" and gpu.get("integrated") and not gpu.get("codename")
            and name and "radeon" not in name.lower()):
        gpu["codename"], gpu["name"] = name, None


def _is_integrated(gpu: dict, device: Optional[pathlib.Path] = None) -> Optional[bool]:
    """Whether the GPU is built into the processor or a separate card.

    Not reading memory does not mean there is none (nouveau reads none), so
    VRAM does not decide: a GeForce GTX 1050 Mobile, a real dedicated card,
    showed as integrated; and an APU reserves system RAM, so it seemed to
    have its own and showed as dedicated. Each maker says it its own way, and
    what cannot be decided stays undecided instead of answering by
    elimination.
    """
    maker = gpu.get("vendor") or ""
    slot = gpu.get("pci_slot") or ""

    # AMD publishes it in the ioctl: the FUSION bit says the chip is fused
    # with the processor. Nothing is more reliable.
    if (apu := gpu.get("_is_apu")) is not None:
        return apu

    if gpu.get("driver") == "radeon" and gpu.get("device_id") is not None:
        # radeon has no such ioctl: its own PCI table flags each one.
        return gpu["device_id"] in RADEON_APUS | RADEON_CHIPSET_IGPS

    if maker == "Intel":
        # Intel's integrated GPU lives at device 2 of bus 0: function 0, and
        # its SR-IOV virtual functions at 1 to 7.
        if re.search(r":00:02\.[0-7]$", slot):
            return True
        # Elsewhere, i915 and xe register hwmon only on a dedicated card
        # (IS_DGFX in i915_hwmon_register and xe_hwmon_register, Linux 6.2).
        # Without it: an iGPU passed through to a virtual machine, or an Arc
        # on an older kernel, which can't be told apart. Unknown, not
        # dedicated by elimination.
        if device is not None and gpu.get("driver") in ("i915", "xe"):
            return False if _hwmon(device) is not None else None
        # A dedicated Arc is on another bus, behind a bridge.
        return False

    if maker == "NVIDIA":
        # NVIDIA's chipset GPUs (nForce, MCP7x, ION) use the system's RAM:
        # pci.ids names them by their chipset's codename, «C51» to «C79» or
        # «MCP89», where a card's is its GPU's («G96C», «GA104») (pci.ids of
        # hwdata 0.414). Those built into a processor are Tegra, which don't
        # use this driver.
        return NVIDIA_CHIPSET_CODENAME.fullmatch(gpu.get("codename") or "") is not None

    return None


# The codename pci.ids gives an NVIDIA chipset's GPU (`_is_integrated`):
# C51 to C79, and MCP79, MCP7A and MCP89, whose last digit is hexadecimal
# (hwdata 0.414).
NVIDIA_CHIPSET_CODENAME = re.compile(r"(C\d{2}|MCP[0-9A-F]{2})[A-Z]*")


def _note_asleep(draft: Draft, index: int, gpu: dict) -> None:
    """Card N sleeps. Optimus is NVIDIA's name for the switching, so only a
    GeForce's note uses it. A laptop's note speaks of its battery; anything
    else's (an all-in-one's said «a laptop» and «battery»), of neither."""
    if draft.board.chassis not in PORTABLE_CHASSIS:
        why, hint = _("prov.drm.asleep.why.desktop"), _("prov.drm.asleep.hint.desktop")
    else:
        why = (_("prov.drm.asleep.why.nvidia") if gpu.get("vendor") == "NVIDIA"
               else _("prov.drm.asleep.why"))
        hint = _("prov.drm.asleep.hint")
    # The message is the notice's one line; why, before what to do, in its hint.
    draft.note(f"gpus.{index}", Need.HARDWARE, _("prov.drm.asleep"), f"{why} {hint}",
               key="prov.drm.asleep", title=_("prov.drm.asleep.title"))


def say_asleep(draft: Draft, index: int) -> None:
    """Card N sleeps, said once, instead of what said a driver was missing.

    Read awake at the static pass, its driver's notice could say a driver was
    missing (NVIDIA's, before NVML answers). Asleep, NVML is closed on
    purpose: what is missing is that it sleeps.
    """
    path = f"gpus.{index}"
    draft.notes = [n for n in draft.notes
                   if not (n.path == path and n.need is Need.DRIVER)]
    if not any(n.path == path and n.need is Need.HARDWARE for n in draft.notes):
        _note_asleep(draft, index, draft.gpus[index])


class DisplayOutputs(Provider):
    """Each card's outputs, read again without the rest of what is static:
    a monitor plugged in or out (the kernel's drm event) or a mode changed,
    which sends no event and is looked at every REDISCOVER_S.

    Cheap: sysfs, which the kernel keeps, and the four ioctls of `drmmode`,
    which don't probe the monitor. A card asleep is not asked its modes, and
    the graphics libraries are not asked again."""

    name = "drm-outputs"
    provides = "gpus.displays"

    def __init__(self, changes: Optional[DeviceChanges] = None) -> None:
        self._outputs = Discovery(changes, ("drm",), self._find)
        # The monitors' makers already named: `pnp.ids` only for a new one.
        self._makers: dict[str, Optional[str]] = {}

    def available(self) -> bool:
        return os.path.isdir(sysroot.path(SYS_DRM))

    def collect(self, draft: Draft) -> None:
        found = self._outputs.get()
        for gpu in draft.gpus:
            if (displays := found.get(gpu.get("drm_node"))) is not None:
                gpu["displays"] = displays

    def _find(self) -> dict[str, tuple[Display, ...]]:
        found = {}
        for node in cards():
            device = node / "device"
            asleep = _driver(device) is not None and _left_asleep(device)
            found[node.name] = {"displays": _outputs(node.name, ask_modes=not asleep)}
        _name_monitors(list(found.values()), self._makers)
        return {card: gpu["displays"] for card, gpu in found.items()}


class GpuState(Provider):
    """What changes: usage, used VRAM, clocks and its own sensors."""

    name = "gpu-state"
    provides = "gpus.load"

    def __init__(self, client: Optional[PrivilegedClient] = None) -> None:
        # The collector shares one client among all who ask for it: two would
        # be two polkit windows for the same password. Without one, there are
        # no counters to read.
        self.client = client
        # (clock, counters) of the previous pass, to subtract. The PMU's are
        # cumulative: a single value says nothing.
        self._pmu_previous: Optional[tuple[int, dict]] = None
        self._pmu_ok = False
        self._pmu_silent = False
        # The PMUs whose counters the helper did return. Any counter is not
        # this card's: a UHD got only the package's energy-gpu, and its notice
        # said its engines' usage was already being read.
        self._pmu_read: set[str] = set()
        self._ceiling: Optional[float] = None
        self._discarded = Discarded("energy-gpu")
        # The idle counter is cumulative like the PMU's, but comes from sysfs
        # and costs no permissions.
        self._rc6: dict[str, tuple[float, int]] = {}
        # The last reading of each awake card: when, and its temperature, to
        # say it while it sleeps.
        self._awake: dict[str, tuple[float, Optional[float]]] = {}
        # What was read between samples of each instant counter, per card
        # (`between_samples`), and which awake cards to read it from.
        self._readings: dict[tuple[pathlib.Path, str], list[float]] = {}
        self._with_instants: list[pathlib.Path] = []
        # The Intel cards whose engine clock is read between samples too,
        # with their DRM node (`_intel_clock`).
        self._with_clock: list[tuple[pathlib.Path, pathlib.Path]] = []
        self._with_amd_clock: list[tuple[pathlib.Path, pathlib.Path]] = []
        # Each card's power profile and when it was read (`_profile`).
        self._profiles: dict[pathlib.Path, tuple[float, Optional[str]]] = {}
        # Each card's power caps and PWM scale, by hwmon folder (`_caps`).
        self._caps: dict[pathlib.Path, tuple[float, dict]] = {}
        # A dedicated Radeon's power (`_amd_power`): the hwmon file read
        # between samples while its energy counter isn't taken, the
        # counter's last reading, and how far the two agree.
        self._with_amd_power: list[tuple[pathlib.Path, pathlib.Path]] = []
        self._amd_energy: dict[pathlib.Path, tuple[int, int]] = {}
        self._amd_check: dict[pathlib.Path, list[float]] = {}
        self._amd_counter_agrees: dict[pathlib.Path, bool] = {}
        # Each Intel card's last energy reading, by device: when, and the
        # microjoules (`_energy_power`).
        self._energy: dict[pathlib.Path, tuple[float, int, float]] = {}

    def available(self) -> bool:
        return os.path.isdir(sysroot.path(SYS_DRM))

    def _profile(self, device: pathlib.Path) -> Optional[str]:
        """The card's power profile, read every `PROFILE_EVERY_S` and when
        the card wakes: amdgpu asks the SMU for each profile on every read
        (5.5 ms of CPU), and it changes only by hand or with video."""
        now = time.monotonic()
        kept = self._profiles.get(device)
        if kept is None or now - kept[0] >= PROFILE_EVERY_S:
            kept = (now, _power_profile(device))
            self._profiles[device] = kept
        return kept[1]

    def _energy_power(self, device: pathlib.Path, reads: Optional[dict],
                      cap_w: Optional[float] = None,
                      interval_s: float = 1.0) -> Optional[float]:
        """A dedicated Intel card's power, from its energy counter.

        i915 and xe give a dedicated card's energy and no power: `energy1_input`,
        in microjoules («Energy input of device», «Card energy input of
        device» in Documentation/ABI/testing/sysfs-driver-intel-i915-hwmon
        and sysfs-driver-intel-xe-hwmon, Linux 7.3). The power is what it
        grew between two samples over the time between them. The first
        sample has nothing to subtract, and a counter that didn't move gives
        nothing rather than 0 W: a card that is on always draws something.

        A counter can jump: one reset while the card slept, or while the
        machine was suspended, is taken by i915 for a wrap (`hwm_energy`),
        some 2³² units, ~262 kJ on DG2. The reading is forgotten when the
        card sleeps (`collect`); a sample is dropped when more than two
        intervals and a second went by, or the machine was suspended between
        the two readings (its boot clock went further than the monotonic
        one, which stops while suspended); and a figure over twice the card's
        limit `cap_w` (its sustained one, else its default: `power1_max` reads
        0 with PL1 turned off), which no card draws for a whole interval. With
        neither, a jump as big as the smallest wrap, 2³² units at the finest
        energy unit the hardware reports (2⁻¹⁶ J), some 65.5 kJ: no card
        spends that in the 21 s an interval of 10 s may last.
        """
        hwmon = _hwmon(device)
        microjoules = (read_hwmon_once(reads, f"{hwmon}/energy1_input")
                       if hwmon is not None else None)
        if microjoules is None:
            self._energy.pop(device, None)
            return None
        now, boot = time.monotonic(), time.clock_gettime(time.CLOCK_BOOTTIME)
        before = self._energy.get(device)
        self._energy[device] = (now, microjoules, boot)
        if before is None:
            return None
        elapsed, spent = now - before[0], microjoules - before[1]
        suspended = (boot - before[2]) - elapsed > 1
        if not 0 < elapsed <= 2 * interval_s + 1 or suspended or spent <= 0:
            return None
        watts = spent / elapsed / 1_000_000
        if cap_w and watts > 2 * cap_w:
            return None
        if not cap_w and spent >= SMALLEST_WRAP_UJ:
            return None
        return round(watts, 1)

    def wants_between_samples(self) -> bool:
        return bool(self._with_instants or self._with_clock or self._with_amd_clock
                    or self._with_amd_power)

    def between_samples(self) -> None:
        """Read the usage counters amdgpu gives as an instant.

        `gpu_busy_percent`, `mem_busy_percent` and `vcn_busy_percent` are what
        the firmware measured over its last milliseconds, not the last second:
        a single reading jumps between 59 and 100 with the GPU doing the same.
        MangoHud averages many readings; here, those of the whole interval
        (`_mean`). A sleeping card is not read: that would wake it.
        """
        for device in self._with_instants:
            if is_suspended(device):
                continue
            for field, file_name in INSTANT_USAGE:
                amount = _percent(device / file_name)
                if amount is not None:
                    self._readings.setdefault((device, field), []).append(amount)
        # An AMD core's clock in hwmon is an instant too.
        for device, path in self._with_amd_clock:
            if is_suspended(device):
                continue
            hz = read_int(str(path))
            if hz is not None:
                self._readings.setdefault((device, "core_hz"), []).append(hz)
        # A Radeon's power in hwmon too: its firmware's average over a few
        # milliseconds (`_amd_power`).
        for device, path in self._with_amd_power:
            if is_suspended(device):
                continue
            micro = read_int(str(path))
            if micro is not None:
                self._readings.setdefault((device, "power_w"), []).append(micro / 1_000_000)
        # Reading the actual frequency does not wake an Intel GPU (i915 reads
        # it only if the device is in use), but a suspended one is left alone.
        for device, root in self._with_clock:
            if is_suspended(device):
                continue
            hz = _intel_hz(device, root, "cur")
            if hz is not None:
                self._readings.setdefault((device, "core_hz"), []).append(hz)

    def _mean(self, device: pathlib.Path, field: str, file_name: str) -> Optional[float]:
        """The reading now together with those between samples, in a mean."""
        readings = self._readings.pop((device, field), [])
        now = _percent(device / file_name)
        if now is not None:
            readings.append(now)
        if not readings:
            return None
        return round(sum(readings) / len(readings), 1)

    def collect(self, draft: Draft) -> None:
        busy, watts = self._counters(draft.interval_s)
        self._discarded.note(draft)
        with_instants = []
        with_clock = []
        with_amd_clock = []
        with_amd_power = []
        for index, gpu in enumerate(draft.gpus):
            node = gpu.get("drm_node")
            if not node:
                continue
            root = pathlib.Path(sysroot.path(f"{SYS_DRM}/{node}"))
            device = root / "device"
            if not device.is_dir():
                continue
            if _left_asleep(device):
                self._asleep(gpu, node)
                say_asleep(draft, index)
                # Read again when it wakes. Its energy too: subtracted from a
                # reading before the sleep, it gave the sleep's mean as «now».
                self._profiles.pop(device, None)
                self._amd_energy.pop(device, None)
                self._energy.pop(device, None)
                continue
            if gpu.get("suspended"):
                # The static data was read with it asleep and half the card is missing.
                gpu["suspended"] = False
                draft.static_stale = True

            for field, file_name in INSTANT_USAGE:
                gpu[field] = self._mean(device, field, file_name)
            if (device / "gpu_busy_percent").exists():
                with_instants.append(device)
            gpu["memory"] = _used_memory(device, gpu.get("memory") or GpuMemory())
            gpu["link"] = _link(device, gpu.get("link") or PcieLink(),
                                is_virtual_machine(draft))
            gpu["clocks"] = _clocks(device, root, draft.hwmon_reads, self._profile(device),
                                    gpu.get("amd_family"))
            if gpu.get("driver") == "amdgpu" and (sclk := _sclk_file(device)) is not None:
                gpu["clocks"] = self._amd_clock(device, gpu["clocks"])
                with_amd_clock.append((device, sclk))
            _sensors(gpu, device, draft.hwmon_reads, self._caps)
            if gpu.get("driver") in ("i915", "xe") and gpu.get("power_w") is None:
                gpu["power_w"] = self._energy_power(
                    device, draft.hwmon_reads,
                    gpu.get("power_cap_w") or gpu.get("power_cap_default_w"), draft.interval_s)
            measures = _telemetry(gpu, device, draft, index)
            which = (gpu.get("amd_family"), gpu.get("amd_revision"), gpu.get("device_id"))
            if gpu.get("driver") == "amdgpu" and amdgpu.is_renoir(*which):
                # Not what its name says: it stays as the Infinity Fabric's
                # clock, among the others.
                gpu["clocks"] = dataclasses.replace(gpu["clocks"], memory_hz=None,
                                                    memory_max_hz=None, memory_levels=())
            if gpu.get("driver") == "amdgpu" and amdgpu.gives_vddcr_vdd(*which):
                # Nor is this one: it is in Sensors, with its rail's name.
                gpu["voltage_v"] = None
            if gpu.get("driver") == "amdgpu" and not gpu.get("integrated"):
                if (path := self._amd_power(gpu, device, measures, draft)) is not None:
                    with_amd_power.append((device, path))
            if gpu.get("vendor") == "AMD" and gpu.get("integrated"):
                # On an APU, hwmon's `power1` is the package's PPT: processor
                # and GPU together (amdgpu_pm.c labels it «PPT» and reads it from
                # AMDGPU_PP_SENSOR_GPU_INPUT_POWER, the SMU's SocketPower on
                # APUs). Its cap too. Not the GPU's power, and not shown as such.
                gpu["power_w"] = None
                gpu["power_cap_w"] = None
            self._awake[node] = (time.time(), gpu.get("temp_c"))

            if gpu.get("driver") in ("i915", "xe"):
                gpu["sleep_percent"] = self._idle(node, root, draft.interval_s)
                gpu["clocks"] = self._intel_clock(device, root, gpu["clocks"],
                                                  gpu["sleep_percent"])
                with_clock.append((device, root))
                rc6 = _first(read_int(f"{root}/gt/gt0/rc6_enable"),
                               read_int(f"{root}/power/rc6_enable"))
                gpu["sleep_enabled"] = None if rc6 is None else rc6 != 0
                gpu["throttled"], gpu["throttle_reasons"] = _intel_throttle(root)
                _intel_usage(gpu, busy)
                # Only to the integrated GPU: the power plane is the one the
                # processor keeps for its GPU, and giving it to a dedicated card
                # would credit it with another's power.
                if watts is not None and gpu.get("integrated"):
                    gpu["power_w"] = watts
                if gpu.get("integrated") is False:
                    # An Arc: the helper only opens the integrated GPU's
                    # counter, and Intel's notices speak of that one. What
                    # really happens with this one is said.
                    draft.note(f"gpus.{index}.usage", Need.HARDWARE,
                               _("prov.drm.arcusage"), _("prov.drm.arcusage.hint"))
                else:
                    self._intel_notices(draft, index, gpu)
        self._with_instants = with_instants
        self._with_clock = with_clock
        self._with_amd_clock = with_amd_clock
        self._with_amd_power = with_amd_power
        # Those of a card that went to sleep or vanished do not wait for it
        # to come back: they would be from another time.
        current_ones = (set(with_instants) | {pair[0] for pair in with_clock}
                        | {pair[0] for pair in with_amd_clock}
                        | {pair[0] for pair in with_amd_power})
        self._readings = {k: v for k, v in self._readings.items() if k[0] in current_ones}
        awake = {pathlib.Path(sysroot.path(f"{SYS_DRM}/{gpu['drm_node']}")) / "device"
                 for gpu in draft.gpus if gpu.get("drm_node") and not gpu.get("suspended")}
        self._amd_energy = {k: v for k, v in self._amd_energy.items() if k in awake}
        self._energy = {k: v for k, v in self._energy.items() if k in current_ones}
        self._forget_gone(draft)

    def _forget_gone(self, draft: Draft) -> None:
        """A card gone takes its counter's verdict with it: another in its
        place (an eGPU unplugged) checks its own."""
        present = {_card_key(gpu) for gpu in draft.gpus}
        self._amd_check = {k: v for k, v in self._amd_check.items() if k in present}
        self._amd_counter_agrees = {k: v for k, v in self._amd_counter_agrees.items()
                                    if k in present}

    def _amd_power(self, gpu: dict, device: pathlib.Path,
                   measures: Optional["gpumetrics.Metrics"], draft: Draft) -> Optional[pathlib.Path]:
        """A dedicated Radeon's power over the whole interval, not at an instant.

        hwmon's `power1_average` (else `power1_input`) is the firmware's
        average over a few milliseconds: one reading a second swung between
        300 and 427 W around a 340 W limit, while what the limit holds, and
        what MangoHud shows, was 336 W (an RX 9070 XT in a game, December
        2026). The figure is the mean of every reading of the interval
        (`between_samples`).

        `gpu_metrics`' energy counter gives the exact mean, the energy spent
        over the kernel's clock, without reading more. No header documents
        its unit in versions 1.1 to 1.3 (1.4's and later say 2⁻¹⁶ J), and on
        that card it was 1/64 J. So it is checked card by card against
        hwmon's mean, on samples with the card working (`ENERGY_LOADED` of
        its limit: at rest a few watts apart is a large share), until
        `ENERGY_CHECK_S` of them: within `ENERGY_AGREES` it is taken for
        good; otherwise the check starts again, up to `ENERGY_TRIES`
        windows, and then the mean stays for good. Until then, the mean:
        it never goes from one to the other and back. The verdict goes by the
        card, its PCI address and ids, not its DRM node: another card in its
        place checks its own.

        Read between samples only where the card has a table this module
        reads (1.1 to 1.3: swsmu, RDNA): there hwmon's power comes from the
        metrics table, cached a jiffy, that the usage's reading also asks
        for. On the older powerplay ones each reading is a message to the
        firmware, and on smu7 (Hawaii, Fiji, Tonga) `smu7_get_gpu_power`
        waits 500 ms per try holding amdgpu's pm mutex (smu7_hwmgr.c, Linux
        7.3): one reading a sample, as before. Vega12 and Vega20 have a 1.0
        table, which isn't read: one reading too.

        A mean, or the counter, goes in the sample's hwmon readings too, so
        that Sensors shows the same as Graphics (`read_hwmon_once`); a single
        reading stays as read, to the milliwatt.

        The file to keep reading between samples, or None.
        """
        hwmon = _hwmon(device)
        path = next((hwmon / name for name in ("power1_average", "power1_input")
                     if hwmon is not None and (hwmon / name).exists()), None)
        readings = self._readings.pop((device, "power_w"), [])
        if gpu.get("power_w") is not None:
            readings.append(gpu["power_w"])
        mean = sum(readings) / len(readings) if readings else None
        cap = gpu.get("power_cap_w")
        card = _card_key(gpu)
        counted = self._energy_watts(device, measures, cap, draft.interval_s)
        agrees = self._amd_counter_agrees.get(card)
        if (agrees is None and counted is not None and mean is not None
                and mean >= cap * ENERGY_LOADED):
            watts, seconds = counted
            check = self._amd_check.setdefault(card, [0.0, 0.0, 0.0, 0])
            check[0] += watts * seconds
            check[1] += mean * seconds
            check[2] += seconds
            if check[2] >= ENERGY_CHECK_S:
                if abs(check[0] / check[1] - 1) <= ENERGY_AGREES:
                    agrees = True
                else:
                    check[:3] = [0.0, 0.0, 0.0]
                    check[3] += 1
                    if check[3] >= ENERGY_TRIES:
                        agrees = False
                if agrees is not None:
                    self._amd_counter_agrees[card] = agrees
        taken = bool(agrees and counted is not None)
        figure = counted[0] if taken else mean
        gpu["power_w"] = round(figure, 1) if figure is not None else None
        averaged = measures is not None and path is not None
        if figure is not None:
            gpu["power_origin"] = ("counter" if taken else "mean" if len(readings) > 1
                                   else "one" if averaged else "per_sample")
        if measures is not None and cap:
            # Without a limit it isn't checked, and nothing is said of it.
            gpu["energy_counter"] = (
                "absent" if measures.energy_accumulator is None
                or measures.clock_counter_ns is None
                else {True: "agrees", False: "disagrees", None: "checking"}[agrees])
        # Only what isn't the file's own reading, and as it is: one reading
        # left as read, to the milliwatt Polaris gives it.
        if path is not None and figure is not None and (taken or len(readings) > 1):
            set_hwmon_once(draft.hwmon_reads, str(path), round(figure * 1_000_000))
        if taken or measures is None:
            return None
        return path

    def _energy_watts(self, device: pathlib.Path, measures: Optional["gpumetrics.Metrics"],
                      cap: Optional[float], interval_s: float) -> Optional[tuple[float, float]]:
        """The mean power since the last sample from `gpu_metrics`' energy
        counter, and over how many seconds. None on the first sample, when
        the counter or the clock is missing or went back, without a limit to
        check it against, when it says over twice the card's limit, which no
        card draws for a whole interval, and when more than two intervals
        and a second went by: the machine was suspended (the kernel's clock
        counts it, and the firmware's counter starts again on resuming) or
        the sample was held up.

        The firmware's counter is 32 bits (`uint32_t EnergyAccumulator` in
        smu11_driver_if_sienna_cichlid.h, smu13_driver_if_v13_0_7.h and
        smu14_driver_if_v14_0.h, Linux 7.3), copied into a 64-bit field: past
        2³² it starts again from 0. That is one turn only from its last
        stretch, what the card could spend in the interval at twice its
        limit; from anywhere else the count started again, as when the card
        is reset (a game that hangs it), and the sample is dropped.
        """
        if (measures is None or measures.energy_accumulator is None
                or measures.clock_counter_ns is None):
            self._amd_energy.pop(device, None)
            return None
        now = (measures.energy_accumulator, measures.clock_counter_ns)
        before = self._amd_energy.get(device)
        self._amd_energy[device] = now
        if before is None or not cap:
            return None
        seconds = (now[1] - before[1]) / 1e9
        if not 0 < seconds <= 2 * interval_s + 1:
            return None
        spent = now[0] - before[0]
        if spent < 0:
            room = 2 * cap * seconds / ENERGY_UNIT_J
            if not 2 ** 32 - room <= before[0] < 2 ** 32:
                return None
            spent += 2 ** 32
        watts = spent * ENERGY_UNIT_J / seconds
        if watts > 2 * cap:
            return None
        return watts, seconds

    def _asleep(self, gpu: dict, node: str) -> None:
        """A suspended card: nothing is asked of it.

        Not usage, clocks, hwmon or link: any of them wakes it, and every
        sample would keep it awake. The link read at startup is no longer the
        current one, so the current part goes and what the card supports stays.
        """
        gpu["suspended"] = True
        link = gpu.get("link") or PcieLink()
        gpu["link"] = dataclasses.replace(link, current_speed_gts=None,
                                          current_width=None)
        if (last := self._awake.get(node)) is not None:
            gpu["last_awake_s"], gpu["last_temp_c"] = last

    # -- the kernel's busy counter ------------------------------------------

    def _counters(self, interval_s: float) -> tuple[Optional[dict[str, dict[str, float]]],
                                                      Optional[float]]:
        """Each engine's busy share in percent, and the watts.

        The helper returns counters accumulated since it opened them; what
        matters comes from subtracting the previous pass and dividing by the
        window. The first reading only sets the base, like CPU usage.
        """
        helper_client = self.client
        if self._pmu_silent or helper_client is None or not helper_client.connected():
            return None, None

        try:
            clock, raw, scales = helper_client.gpu_pmu()
        except PmuUnsupported:
            # This machine has no GPU counters: not asked again every sample
            # for something that will not appear.
            self._pmu_silent = True
            return None, None
        except HelperError:
            # A single failure loses nothing: the pipe may have broken and the
            # user may authorize again.
            return None, None

        self._pmu_ok = True
        self._pmu_read = {pmu for pmu, events in raw.items()
                            if any(BUSY_EVENT.match(e) for e in events)}
        previous, self._pmu_previous = self._pmu_previous, (clock, raw)
        if previous is None:
            return None, None
        previous_clock, previous_raw = previous
        seconds = window_s(previous_clock / 1e9, clock / 1e9, interval_s)
        if seconds is None:
            return None, None
        window = seconds * 1e9

        out: dict[str, dict[str, float]] = {}
        watts = None
        for pmu, events in raw.items():
            before_counts = previous_raw.get(pmu, {})
            for event, amount in events.items():
                before = before_counts.get(event)
                grown = None if before is None else increase(before, amount)
                if grown is None:
                    continue                  # a new or restarted counter
                if (pmu, event) == ENERGY_PMU:
                    scale = scales.get(pmu, {}).get(event)
                    if scale:
                        # The counter is in joules once scaled, and a watt is
                        # a joule per second.
                        watts = grown * scale * 1e9 / window
                        # The integrated GPU is part of the package: it cannot
                        # draw more than the package can.
                        if self._ceiling is None:
                            self._ceiling = package_ceiling_w()
                        if not self._discarded.check(watts, self._ceiling, before, amount,
                                                     window / 1e9):
                            watts = None
                    continue
                # Capped at 100: in very short windows the counter and the clock
                # do not start aligned and a bit more comes out.
                percent = grown * 100.0 / window
                out.setdefault(pmu, {})[event] = min(100.0, max(0.0, percent))
        return out, watts

    def _intel_clock(self, device: pathlib.Path, root: pathlib.Path,
                     clocks: GpuClocks, asleep: Optional[float]) -> GpuClocks:
        """The engine's clock over the interval, not one reading.

        `act_freq` reads 0 whenever the GPU is in RC6, which during a video is
        most of the time: one reading a second went 0/1050/0/450/1100 MHz
        with a 4K60 video. RC6 is sleep, not a 0 MHz clock, so the figure is
        the mean of the readings that found it awake (one every 250 ms and
        this one). With none awake it is asleep (0), unless RC6 says it worked
        part of the interval unseen: then the frequency the driver asked for,
        the one it wakes up at.
        """
        readings = self._readings.pop((device, "core_hz"), [])
        if clocks.core_hz is not None:
            readings.append(clocks.core_hz)
        if not readings:
            return clocks
        awake = [hz for hz in readings if hz]
        if awake:
            hz = round(sum(awake) / len(awake) / 1e6) * 1_000_000
        elif asleep is not None and asleep < ASLEEP_ALL_THE_INTERVAL:
            hz = _intel_hz(device, root, "req") or 0
        else:
            hz = 0
        return dataclasses.replace(clocks, core_hz=hz)

    def _amd_clock(self, device: pathlib.Path, clocks: GpuClocks) -> GpuClocks:
        """The core's clock over the interval, not one reading.

        hwmon's `sclk` is an instant: a quarter of a second apart it read 731,
        645, 403 and 503 MHz, and 0 whenever the core switched off. Off is not
        a 0 MHz clock: the figure is the mean of the readings that found it
        on, and only off the whole interval is it at rest (0).
        """
        readings = self._readings.pop((device, "core_hz"), [])
        if clocks.core_hz is not None:
            readings.append(clocks.core_hz)
        if not readings:
            return clocks
        on = [hz for hz in readings if hz]
        hz = round(sum(on) / len(on) / 1e6) * 1_000_000 if on else 0
        return dataclasses.replace(clocks, core_hz=hz)

    def _idle(self, node: str, root: pathlib.Path, interval_s: float) -> Optional[float]:
        """How much of the interval the GPU slept entirely.

        Intel's RC6, from sysfs without permissions: a counter of accumulated
        milliseconds, subtracted from the previous pass. It is not «100 minus
        usage»: between working and sleeping there is a middle state (on and
        waiting) that costs power and does not count here.
        """
        accumulated = _first(read_int(f"{root}/gt/gt0/rc6_residency_ms"),
                             read_int(f"{root}/power/rc6_residency_ms"),
                             read_int(f"{root}/device/tile0/gt0/gtidle/idle_residency_ms"))
        if accumulated is None:
            return None
        now = time.monotonic()
        previous, self._rc6[node] = self._rc6.get(node), (now, accumulated)
        if previous is None:
            return None
        before, asleep_time = previous
        seconds = window_s(before, now, interval_s)
        grown = increase(asleep_time, accumulated)
        if seconds is None or grown is None:
            return None
        return min(100.0, max(0.0, grown * 100.0 / (seconds * 1000.0)))

    def _intel_notices(self, draft: Draft, index: int, gpu: dict) -> None:
        """Why that card has gaps, by what can be read today.

        With the helper running, what is said depends on this card: its
        counters came, the kernel does not publish them, or it does and they
        could not be opened (why is not known from here).
        """
        pmu = _pmu_of(gpu) or ""
        helper_client = self.client
        if helper_client is None or not helper_client.connected():
            # What was read before the helper went is not being read now:
            # the permissions are missing again.
            entry_key = "root"
        elif self._pmu_ok and pmu in self._pmu_read:
            return
        elif self._pmu_ok or self._pmu_silent:
            entry_key = "unopened" if _pmu_published(pmu) else "driver"
        else:
            entry_key = "root"
        message, hint, detail = (_(k) if k else "" for k in INTEL_NOTICES[entry_key])
        draft.note(f"gpus.{index}", NEED_INTEL[entry_key], message, hint,
                   what=_("what.gpu.usage") if entry_key == "root" else "",
                   detail=detail.format(pmu=pmu or "?"))


# The kernel not publishing a card's counters is not a module to load.
NEED_INTEL = {"root": Need.ROOT, "driver": Need.HARDWARE, "unopened": Need.ERROR}


def _pmu_published(item_name: str) -> bool:
    """Whether the kernel publishes busy counters for that PMU."""
    if not item_name:
        return False
    try:
        events = os.listdir(sysroot.path(f"{EVENT_SOURCE}/{item_name}/events"))
    except OSError:
        return False
    return any(BUSY_EVENT.match(e) for e in events)


def _intel_engines(root: pathlib.Path) -> tuple[GpuEngine, ...]:
    """Which engines the card has and what each can do.

    From `engine/` in the DRM node, without permissions: identity, not
    telemetry. The capabilities matter (`hevc` says it decodes H.265 in
    hardware, `sfc` that it has a scaler) and come out nowhere else.
    """
    folder = root / "engine"
    if not folder.is_dir():
        return ()
    engines = []
    for node in sorted(folder.iterdir()):
        item_name = node.name
        family = re.match(r"^([a-z]+)\d+$", item_name)
        capabilities = (read_text(f"{node}/capabilities") or "").split()
        engines.append(GpuEngine(
            name=item_name,
            kind=INTEL_ENGINES.get(family.group(1)) if family else None,
            capabilities=tuple(capabilities),
        ))
    return tuple(engines)


def _pmu_of(gpu: dict) -> Optional[str]:
    """The name the kernel publishes this GPU's PMU under.

    i915 registers the integrated GPU with a fixed name. xe appends the PCI
    slot, with the colons turned into underscores.
    """
    driver = gpu.get("driver")
    slot = gpu.get("pci_slot")
    if driver == "i915":
        # The short name is the integrated GPU's only; any other carries its
        # slot (i915_pmu.c: `is_igp` is 0000:00:02.0, otherwise «i915_» and
        # dev_name with colons as underscores). With «i915» for all, an Arc
        # showed the integrated GPU's usage.
        if slot in (None, "0000:00:02.0"):
            return "i915"
        return f"i915_{slot.replace(':', '_')}"
    if driver == "xe":
        return f"xe_{slot.replace(':', '_')}" if slot else None
    return None


def _intel_usage(gpu: dict, busy: Optional[dict]) -> None:
    """Spread the PMU's engines over the model's percentages.

    The summary takes the maximum, not the sum: with several engines of one
    kind, the sum would pass 100 % without the card being maxed out. The
    per-engine detail is kept apart, where «the GPU gives no more» and «only
    video is loaded» can be told apart.
    """
    engines = (busy or {}).get(_pmu_of(gpu) or "")
    if not engines:
        return
    render = [v for e, v in engines.items() if e.startswith(("rcs", "ccs"))]
    video = [v for e, v in engines.items() if e.startswith(("vcs", "vecs"))]
    if render:
        gpu["busy_percent"] = max(render)
    if video:
        gpu["video_busy_percent"] = max(video)

    gpu["engines"] = tuple(
        dataclasses.replace(engine, busy_percent=engines.get(f"{engine.name}-busy"))
        for engine in gpu.get("engines") or ()
    )


# -- reading fields ---------------------------------------------------------

# amdgpu's usage counters, which give an instant and not a mean: the model's
# field and its file in the PCI node.
INSTANT_USAGE = (("busy_percent", "gpu_busy_percent"),
                   ("memory_busy_percent", "mem_busy_percent"),
                   ("video_busy_percent", "vcn_busy_percent"))


def _percent(path: pathlib.Path) -> Optional[float]:
    amount = read_int(str(path))
    return float(amount) if amount is not None else None


def _slot(device: pathlib.Path) -> Optional[str]:
    try:
        return device.resolve().name          # 0000:0c:00.0
    except OSError:
        return None


def _in_the_chip(device: pathlib.Path) -> bool:
    """Whether the device tree describes this card, by the link the kernel
    gives each device it makes from a node (drivers/base/core.c)."""
    return not is_pci_name(_slot(device) or "") and (device / "of_node").exists()


# What a chip's devices are called in its device tree: «gpu@fb000000» or
# Rockchip's «gpu-panthor@fb000000», and «npu@fdab0000» or, by what it is
# compatible with, «rockchip,rk3588-rknpu». Not the «npu» of an «input».
_GPU_NODE = re.compile(r"gpu(?![a-z])")
_NPU_NODE = re.compile(r"npu(?![a-z])")


def _tree_node(device: pathlib.Path) -> str:
    """The name of a chip's device in the device tree."""
    return (device / "of_node").resolve().name


def _is_npu(device: pathlib.Path) -> bool:
    """Whether a card is a chip's neural processor. Linux's own drivers for
    them register an accelerator, in /sys/class/accel, but Rockchip's registers
    a graphics card with its render node (rknpu_drv.c, rockchip-linux/kernel,
    develop-6.1)."""
    return _in_the_chip(device) and any(
        _NPU_NODE.search(text) for text in (
            _tree_node(device), read_text(f"{device}/of_node/compatible") or ""))


def _has_render_node(device: pathlib.Path) -> bool:
    return any((device / "drm").glob("renderD*"))


def _the_chips_gpus(nodes: list[pathlib.Path]) -> frozenset[str]:
    """The cards of a chip that draw and that its device tree calls a GPU.
    Beside one, a card with the monitors only puts the picture out, even with
    a render node of its own, as in Rockchip's kernel. With none, that card is
    all there is: on a Snapdragon it is the graphics too."""
    return frozenset(node.name for node in nodes if _in_the_chip(node / "device")
                     and _has_render_node(node / "device")
                     and _GPU_NODE.match(_tree_node(node / "device")))


def _left_asleep(device: pathlib.Path) -> bool:
    """Whether a card sleeps and is to be let sleep: a laptop's, unused.

    Not a chip's own graphics, whose drivers suspend it between one frame and
    the next, 50 ms after the last (v3d_drv.c and panfrost_device.c, Linux
    7.4) or 200 (lima_drv.c). Taken for asleep, it lost its name and figures
    in the middle of being used; and what is read of it doesn't wake it."""
    return is_suspended(device) and not _in_the_chip(device)


# The drivers that belong to no card: the fallback the kernel sets up to have
# a picture when the real driver is not there. They read no sensors, give no
# clocks and do not know the chip below, so their card would be all dashes.
# They show when booting with `nomodeset`, with the driver not installed
# (typical with a new NVIDIA) or with a card newer than the kernel.
GENERIC_FRAMEBUFFER = frozenset({
    "simple-framebuffer", "simpledrm", "vesafb", "efifb", "offb", "vga16fb",
})

# A graphics card's PCI classes: VGA controller and 3D controller. The second
# is laptops' dedicated GPUs, which have no video output.
GRAPHICS_CLASSES = (0x030000, 0x030200)


def _gpus_on_bus() -> list[pathlib.Path]:
    """The cards on the PCI bus, with a driver loaded or not.

    It lets one say «you have a GeForce RTX 3050» on a machine where the
    kernel stayed on the fallback framebuffer: the bus lists the hardware even
    with nobody able to talk to it.
    """
    root = pathlib.Path(sysroot.path(SYS_PCI))
    found = []
    for device in sorted(root.glob("*")) if root.is_dir() else ():
        pci_class = read_hex(device / "class")
        if pci_class is not None and (pci_class & 0xFFFF00) in (
                c & 0xFFFF00 for c in GRAPHICS_CLASSES):
            found.append(device)
    return found


def _driver(device: pathlib.Path) -> Optional[str]:
    name = _driver_link(device)
    if name in VIRTIO_TRANSPORTS:
        for child in sorted(device.glob("virtio[0-9]*")):
            if (inner := _driver_link(child)) is not None:
                return inner
    return name


def _driver_link(device: pathlib.Path) -> Optional[str]:
    link = device / "driver"
    try:
        return link.resolve().name if link.exists() else None
    except OSError:
        return None


def _pcie_chain(device: pathlib.Path) -> list[pathlib.Path]:
    """The device and every bridge it goes through up to the root.

    The whole chain is needed because the link that counts is the slowest
    hop's. Modern cards carry a PCIe switch inside, whose inner side
    negotiates at the chip's speed even if the board's port cannot: an RX
    9070 XT says 32 GT/s inside while it talks to the system at 16. Showing
    the inside number tells the user they have PCIe 5.0 on a board without
    it.
    """
    # The device itself always goes in, address or not: a SoC's GPU hangs
    # from the platform tree, not a PCI bus, and only what it publishes is
    # there.
    current = device.resolve()
    hops = [current]
    current = current.parent
    while is_pci_name(current.name):
        hops.append(current)
        current = current.parent
    return hops


# The hops of a dedicated Intel card's own switch that say nothing of its
# link: the GPU and the downstream port right above it (`_card_switch_hops`).
CARD_SWITCH_INNER_HOPS = 2


def _is_root_port(bridge: pathlib.Path) -> bool:
    """A bridge hanging straight from a host bridge («pci0000:00»): a root
    port of the processor or the chipset, the board's, never a card's."""
    return bridge.parent.name.startswith("pci")


def _inner_port_link(node: pathlib.Path) -> bool:
    """Whether a device's own link tops out at 2.5 GT/s × 1."""
    match = _SPEED.search(read_text(f"{node}/max_link_speed") or "")
    return (match is not None and float(match.group(1)) == 2.5
            and read_int(f"{node}/max_link_width") == 1)


def _card_switch_hops(device: pathlib.Path) -> Optional[int]:
    """How many hops at the bottom of a card's chain to leave out of its link;
    None when its link can't be known.

    Arc A and B carry a PCIe switch inside, and the GPU and the switch's
    inner downstream port always publish 2.5 GT/s × 1 (Intel documents it in
    article 000094587, from the A380 to the B580). The link with the board
    starts at the switch's upstream port, the next bridge up: an A770 behind
    an AMD root port read 16 GT/s × 16 there, as the root port did. The two
    inner hops are left out and the rest counts as for any card, the
    slowest hop: through a chipset or a Thunderbolt enclosure, theirs.

    A switch is told by where the GPU hangs and what it publishes, not by
    its ids, which no `pci.ids` names: an Intel GPU whose own link tops out
    at 2.5 GT/s × 1, under an Intel bridge that isn't a root port; or, when
    the GPU publishes no link at all (an A770 on i915), the bridge's link
    tops out at it. The
    integrated GPU lives at 00:02.0, under the root with no bridge above. An
    Intel GPU that publishes a real link (a DG1, also in a Thunderbolt
    enclosure) keeps it whole. One that publishes the inner port's with no
    switch above has its switch out of sight, as when it is passed to a
    virtual machine under an emulated root port: the 2.5 GT/s × 1 is not its
    link, and there is no other to read.
    """
    node = device.resolve()
    if (read_text(f"{node}/vendor") or "").lower() != "0x8086":
        return 0
    if not (read_text(f"{node}/class") or "").startswith("0x03"):
        return 0
    parent = node.parent
    if not is_pci_name(parent.name):
        return 0
    own = read_text(f"{node}/max_link_speed") is not None
    if not (_inner_port_link(node) if own else _inner_port_link(parent)):
        return 0
    if (read_text(f"{parent}/vendor") or "").lower() != "0x8086" or _is_root_port(parent):
        return None
    return CARD_SWITCH_INNER_HOPS


def _card_s_own(chain: list[pathlib.Path]) -> list[pathlib.Path]:
    """The hops of a link that are the card's and not the board's: the
    device, and a Radeon's own switch above it. Its chip may have more lanes
    than the card (an RX 6600's sixteen, on a card of eight), and the
    switch's outer port says the card's."""
    device, *bridges = chain
    own = [device]
    if _vendor(device) == "0x1002" and _is_display(device):
        for bridge in bridges:
            # An old ATI chipset's root port has that maker too, and is the
            # board's.
            if _is_root_port(bridge) or _vendor(bridge) != "0x1002":
                break
            own.append(bridge)
    return own


def _vendor(node: pathlib.Path) -> str:
    return (read_text(f"{node}/vendor") or "").lower()


def _is_display(node: pathlib.Path) -> bool:
    return (read_text(f"{node}/class") or "").startswith("0x03")


def _somebody_else_s(device: pathlib.Path, above: list[pathlib.Path]) -> list[pathlib.Path]:
    """The bridges over a graphics or Ethernet card that may be on the card or
    on the board: not of the root port's maker, which the chipset's are. Cards
    with two GPUs or several ports carry one, and so do some boards, and
    nothing tells which."""
    if not (read_text(f"{device}/class") or "").startswith(("0x03", "0x0200")):
        return []
    return [bridge for bridge in above
            if not _is_root_port(bridge) and _vendor(bridge) != _vendor(above[-1])]


_AER_FILES = (("correctable_errors", "aer_dev_correctable", "TOTAL_ERR_COR"),
              ("nonfatal_errors", "aer_dev_nonfatal", "TOTAL_ERR_NONFATAL"),
              ("fatal_errors", "aer_dev_fatal", "TOTAL_ERR_FATAL"))


def _aer(device: pathlib.Path) -> dict[str, Optional[int]]:
    """The device's AER totals. Counters, so they are read on every sample:
    an error in the middle of a session has to show up then."""
    errors: dict[str, Optional[int]] = {}
    for key, name, total in _AER_FILES:
        errors[key] = None
        for line in (read_text(f"{device}/{name}") or "").splitlines():
            label, _space, value = line.partition(" ")
            if label == total and value.strip().isdigit():
                errors[key] = int(value)
    return errors


# What every port a Thunderbolt or USB4 tunnel goes through publishes, by the
# USB4 specification, whatever the tunnel carries: 2.5 GT/s × 4 (told by the
# kernel's developers in linux-pci, «Exclude PCIe ports used for virtual links
# in pcie_bandwidth_available()», v3). So it isn't what a card reaches there.
# A real slot at those figures, on a board from before PCIe 2.0, can't be told
# apart, and its card isn't said to be limited by it either.
_TUNNEL_PORT = (2.5, 4)


def _link(device: pathlib.Path, previous: Optional[PcieLink] = None,
          virtual: bool = False) -> PcieLink:
    """A card's link. `virtual`: in a virtual machine, whose ports are made up."""
    # Once per call and not once per figure: resolving sysfs links up to the
    # root is the costliest part of reading a link.
    hops = _card_switch_hops(device)
    if hops is None:
        # Its errors are still its own.
        return PcieLink(**_aer(device))
    chain = _pcie_chain(device)[hops:]

    def speed(node: pathlib.Path, item_name: str) -> Optional[float]:
        raw = read_text(f"{node}/{item_name}")
        if not raw:
            return None
        match = _SPEED.search(raw)
        return float(match.group(1)) if match else None

    def minimum(item_name: str, read_one, nodes=chain) -> Optional[float]:
        amounts = [v for node in nodes if (v := read_one(node, item_name)) is not None]
        return min(amounts) if amounts else None

    def width(node: pathlib.Path, item_name: str) -> Optional[int]:
        """The lane count, dropping what is not a lane count.

        A device not on a real PCIe bus (an integrated GPU) publishes the
        files anyway, with sentinels: 0 without a link and 255 (0xFF) when not
        known. Unfiltered, an integrated GPU declared a 255-lane link.
        """
        amount = read_int(f"{node}/{item_name}")
        return amount if amount in PCIE_WIDTHS else None

    def most(nodes) -> tuple[Optional[float], Optional[float]]:
        return minimum("max_link_speed", speed, nodes), minimum("max_link_width", width, nodes)

    # The ceilings don't change: once both figures are read, they stay.
    if previous is not None and previous.device_max_speed_gts and previous.device_max_width:
        max_seen, max_width = previous.max_speed_gts, previous.max_width
        device_speed, device_width = previous.device_max_speed_gts, previous.device_max_width
    else:
        max_seen = (previous.max_speed_gts if previous else None) or minimum("max_link_speed", speed)
        max_width = (previous.max_width if previous else None) or minimum("max_link_width", width)
        own = _card_s_own(chain)
        above = chain[len(own):]
        device_speed, device_width = most(own)
        tunnel = any(most([bridge]) == _TUNNEL_PORT for bridge in above)
        if virtual or not above or _vendor(above[0]) in VIRTUAL_PORTS:
            # With no bridge above, or in a virtual machine, the card's own
            # switch may have stayed outside.
            device_speed = device_width = None
        elif tunnel:
            max_seen = max_width = None
        else:
            speeds, lanes = most(_somebody_else_s(chain[0], above))
            if (speeds or device_speed or 0) < (device_speed or 0) or (
                    lanes or device_width or 0) < (device_width or 0):
                device_speed = device_width = None
    return PcieLink(
        current_speed_gts=minimum("current_link_speed", speed),
        current_width=(lambda v: int(v) if v is not None else None)(minimum("current_link_width", width)),
        max_speed_gts=max_seen,
        max_width=int(max_width) if max_width is not None else None,
        device_max_speed_gts=device_speed,
        device_max_width=int(device_width) if device_width is not None else None,
        **_aer(device),
    )


def _total_memory(device: pathlib.Path) -> GpuMemory:
    return GpuMemory(
        total_bytes=read_int(f"{device}/mem_info_vram_total"),
        visible_bytes=read_int(f"{device}/mem_info_vis_vram_total"),
        gtt_total_bytes=read_int(f"{device}/mem_info_gtt_total"),
        # «unknown» is amdgpu's default, not a maker.
        vendor=_known(read_text(f"{device}/mem_info_vram_vendor")),
    )


def _used_memory(device: pathlib.Path, previous_value: GpuMemory) -> GpuMemory:
    return dataclasses.replace(
        previous_value,
        used_bytes=read_int(f"{device}/mem_info_vram_used"),
        visible_used_bytes=read_int(f"{device}/mem_info_vis_vram_used"),
        gtt_used_bytes=read_int(f"{device}/mem_info_gtt_used"),
    )


def _known(text: Optional[str]) -> Optional[str]:
    return None if not text or text.lower() == "unknown" else text


def _levels(path: pathlib.Path) -> tuple[GpuClockLevel, ...]:
    """The DPM table: the GPU does not run at any clock, only at these."""
    raw = read_text(str(path))
    if not raw:
        return ()
    levels = []
    for text_line in raw.splitlines():
        match = _DPM_LEVEL.match(text_line)
        if not match:
            continue
        # «S: 68Mhz *»: the clock under half the lowest step, deep sleep;
        # «S: 0Mhz *», the core switched off (smu_cmn.c).
        deep_sleep = match.group(1).upper() == "S"
        if not (deep_sleep or match.group(1).isdigit()):
            continue
        scale = 1_000_000_000 if match.group(3).upper() == "G" else 1_000_000
        levels.append(GpuClockLevel(
            index=-1 if deep_sleep else int(match.group(1)),
            hz=int(float(match.group(2)) * scale),
            active=bool(match.group(4)),
            deep_sleep=deep_sleep,
        ))
    return tuple(levels)


def _first(*candidate_list: Optional[int]) -> Optional[int]:
    """The first that exists, even if zero.

    With `or` the most interesting reading was lost: a GPU really stopped
    reads 0 MHz, and that is not a missing value, it is the answer.
    """
    return next((c for c in candidate_list if c is not None), None)


def _clocks(device: pathlib.Path,
             node: Optional[pathlib.Path] = None, reads: Optional[dict] = None,
             profile: Optional[str] = None, family: Optional[int] = None) -> GpuClocks:
    """The card's clocks; `profile`, its power profile as `GpuState` keeps
    it, and `family`, a Radeon's (`Gpu.amd_family`)."""
    core = _levels(device / "pp_dpm_sclk")
    memory = _levels(device / "pp_dpm_mclk")
    hwmon = _hwmon(device)
    frequencies = _labelled(hwmon, "freq", reads)

    # hwmon gives the instant clock; the asterisked line is coarser but is
    # there without hwmon, as on Intel.
    active = lambda levels_list: next((n.hz for n in levels_list if n.active), None)
    return GpuClocks(
        core_hz=_first(frequencies.get("sclk"), active(core),
                         _intel_hz(device, node, "cur")),
        memory_hz=_first(frequencies.get("mclk"), active(memory)),
        **_core_top(core, family, _intel_hz(device, node, "max")),
        core_min_hz=_intel_hz(device, node, "min"),
        silicon_min_hz=_intel_hz(device, node, "RPn"),
        efficient_hz=_intel_hz(device, node, "RP1"),
        silicon_max_hz=_intel_hz(device, node, "RP0"),
        memory_max_hz=max((n.hz for n in memory), default=None),
        core_levels=core,
        memory_levels=memory,
        performance_level=read_text(f"{device}/power_dpm_force_performance_level"),
        other_levels=tuple((name, levels) for name in OTHER_DPM
                           if (levels := _levels(device / f"pp_dpm_{name}"))),
        power_profile=profile,
        overdrive=_overdrive(device) if core else None,
        **_overdrive_table(device),
    )


def _core_top(levels: tuple[GpuClockLevel, ...], family: Optional[int],
              intel_hz: Optional[int]) -> dict:
    """The highest clock the driver gives for the core and what it is: a
    Radeon's last step (`amdgpu.core_top_kind`), or an Intel's limit.

    The last and not the highest: a card with two steps gets a line between
    them with its clock of now, also when that is past the last one
    (smu_cmn_print_dpm_clk_levels, Linux 7.3)."""
    if levels:
        return {"core_max_hz": levels[-1].hz,
                "core_max_kind": amdgpu.core_top_kind(family, kernel.running())}
    return {"core_max_hz": intel_hz, "core_max_kind": "maximum" if intel_hz else None}


# How often a card's power profile is read again (`GpuState._profile`).
PROFILE_EVERY_S = 10.0
# How often its power caps are (`_caps`), as hwmon's limits are.
CAPS_EVERY_S = 60.0
# A Radeon's energy counter (`GpuState._amd_power`): the unit measured on an
# RX 9070 XT, none being documented; how many seconds of samples check it
# against hwmon's mean, and how far apart they may be.
ENERGY_UNIT_J = 1 / 64
ENERGY_CHECK_S = 30.0
ENERGY_AGREES = 0.10
# Below this share of its limit a sample doesn't count for the check: at
# rest a few watts apart is a large share. Windows that disagree before the
# counter is given up for good.
ENERGY_LOADED = 0.25
ENERGY_TRIES = 3

# The DPM tables beyond the core's and memory's, in the order shown.
OTHER_DPM = ("fclk", "socclk", "dcefclk", "vclk", "dclk")
# amdgpu.ppfeaturemask's PP_OVERDRIVE_MASK (amd_shared.h).
OVERDRIVE_BIT = 0x4000


def _power_profile(device: pathlib.Path) -> Optional[str]:
    """The profile marked with «*» in `pp_power_profile_mode`."""
    for line in (read_text(str(device / "pp_power_profile_mode")) or "").splitlines():
        match = re.match(r"\s*\d+\s+([A-Z0-9_]+)\s*\*", line)
        if match:
            return match.group(1)
    return None


_OD_SECTION = re.compile(r"^(OD_[A-Z_]+):$")
# «1: 2990Mhz», or with its voltage on older cards: «7: 1340Mhz 1150mV».
_OD_MHZ = re.compile(r"^\d+:\s*(\d+)\s*MHz", re.I)
_OD_MV = re.compile(r"^(-?\d+)\s*mV$", re.I)


# The sections of that table with a clock of the GPU's, as they begin: with
# their colon or without it (Renoir's and Cezanne's), whole or an offset. A
# Steam Deck's has the processor's too (CCLK), which isn't the GPU's to say.
_OD_CLOCKS = (("core", "OD_SCLK"), ("memory", "OD_MCLK"))
# A voltage, wherever it is: a state's own, a curve's or an offset.
_OD_ANY_MV = re.compile(r"\d\s*mV", re.I)


def _overdrive_lets(lines: list[str]) -> tuple[str, ...]:
    """What the table's lines have to change: an integrated one's, the core's
    clock alone."""
    lets = [what for what, section in _OD_CLOCKS
            if any(line.startswith(section) for line in lines)]
    if any(_OD_ANY_MV.search(line) for line in lines):
        lets.append("voltage")
    return tuple(lets)


def _overdrive_table(device: pathlib.Path) -> dict:
    """The clocks and core voltage offset OverDrive has in force, from
    `pp_od_clk_voltage`: each section's lowest and highest clock, and what it
    lets be changed. Its OD_RANGE (what may be set) isn't what is set, and
    isn't read."""
    section, clocks, offset = None, {}, None
    lines = [line.strip()
             for line in (read_text(f"{device}/pp_od_clk_voltage") or "").splitlines()]
    for line in lines:
        if match := _OD_SECTION.match(line):
            section = match.group(1)
        elif section in ("OD_SCLK", "OD_MCLK") and (match := _OD_MHZ.match(line)):
            clocks.setdefault(section, []).append(int(match.group(1)) * 1_000_000)
        elif section == "OD_VDDGFX_OFFSET" and (match := _OD_MV.match(line)):
            offset = int(match.group(1))
    span = lambda values: (min(values), max(values)) if values else None
    return {"od_core_hz": span(clocks.get("OD_SCLK")), "od_memory_hz": span(clocks.get("OD_MCLK")),
            "od_voltage_offset_mv": offset, "od_lets": _overdrive_lets(lines)}


def _overdrive(device: pathlib.Path) -> Optional[bool]:
    """On when the driver publishes its OverDrive table; off when its feature
    mask leaves it out. Unknown otherwise."""
    if os.path.exists(sysroot.path(f"{device}/pp_od_clk_voltage")):
        return True
    mask = read_text("/sys/module/amdgpu/parameters/ppfeaturemask")
    try:
        return bool(int(mask, 0) & OVERDRIVE_BIT) if mask else None
    except ValueError:
        return None


# Why an Intel GPU throttles, as i915 publishes it in `gt/gt0/`: one file per
# reason, 0 or 1. Only on recent generations; a Comet Lake has none. Silux
# names them, so they are translated.
INTEL_REASONS = (
    ("pl1", "gpu.throttle.intel.pl1"),
    ("pl2", "gpu.throttle.intel.pl2"),
    ("pl4", "gpu.throttle.intel.pl4"),
    ("thermal", "gpu.throttle.intel.thermal"),
    ("prochot", "gpu.throttle.intel.prochot"),
    ("ratl", "gpu.throttle.intel.ratl"),
    ("vr_thermalert", "gpu.throttle.intel.vrthermal"),
    ("vr_tdc", "gpu.throttle.intel.vrtdc"),
)


def _intel_throttle(node: pathlib.Path) -> tuple[Optional[bool], tuple[str, ...]]:
    """Whether the GPU is throttling and why, or (None, ()) if it does not say.

    `throttle_reason_status` is the summary; the others, each reason. Written
    from the kernel's documentation: a UHD 630 has none of them.
    """
    base = f"{node}/gt/gt0/throttle_reason"
    state = read_int(f"{base}_status")
    if state is None:
        return None, ()
    reasons = []
    for reason, entry_key in INTEL_REASONS:
        if read_int(f"{base}_{reason}"):
            reasons.append(entry_key)
    return bool(state) or bool(reasons), tuple(reasons)


# How xe names the silicon's clocks, which i915 calls RP0, RP1 and RPn.
# xe's `cur_freq` is the requested one, as i915's `cur`; the actual is `act_freq`.
_XE = {"RP0": "rp0", "RP1": "rpe", "RPn": "rpn", "cur": "act", "req": "cur"}
# RC6 above this share of the interval is having slept all of it.
ASLEEP_ALL_THE_INTERVAL = 99.0


def _intel_hz(device: pathlib.Path, node: Optional[pathlib.Path],
              which: str) -> Optional[int]:
    """An Intel graphics engine's clocks, whatever they are called.

    They moved twice and neither old path is fully gone, so all four are
    looked at:

    - classic i915 puts them loose in the DRM node, not the PCI node; looking
      in `device/`, the link to the PCI device, missed them.
    - i915 since kernel 5.19 puts them in `gt/gt0/` with the `rps_` prefix,
      to allow more than one graphics engine per card.
    - xe, the new driver, uses another hierarchy.

    A zero is returned as is when it is the current clock: an integrated GPU
    in deep idle turns its engine off and reads 0, which is the answer, not
    a missing one. In a maximum or minimum it is an unfilled field: nobody
    has a 0 MHz ceiling.
    """
    current = which in ("cur", "act")

    def scale_value(mhz: Optional[int]) -> Optional[int]:
        if mhz is None or (mhz == 0 and not current):
            return None
        return mhz * 1_000_000

    if node is not None:
        # `act` is the one it really runs at; `cur` is the requested one. The
        # maximum has no such distinction. `req` is the requested one by name.
        measure = {"cur": "act", "req": "cur"}.get(which, which)
        for path in (f"{node}/gt/gt0/rps_{measure}_freq_mhz",
                     f"{node}/gt/gt0/rps_{which}_freq_mhz",
                     f"{node}/gt_{measure}_freq_mhz",
                     f"{node}/gt_{which}_freq_mhz"):
            if (mhz := read_int(path)) is not None:
                return scale_value(mhz)

    mhz = read_int(f"{device}/gt_{which}_freq_mhz")
    if mhz is None:
        # xe, Intel's new driver, moves them inside the gt hierarchy.
        mhz = read_int(f"{device}/tile0/gt0/freq0/{_XE.get(which, which)}_freq")
    return scale_value(mhz)


# -- the card's own hwmon ---------------------------------------------------

def _card_key(gpu: dict) -> tuple:
    """A card by what it is and where it sits, not by its DRM node, which
    another card can take once it's gone (an eGPU unplugged)."""
    return gpu.get("pci_slot"), gpu.get("vendor_id"), gpu.get("device_id")


def _hwmon(device: pathlib.Path) -> Optional[pathlib.Path]:
    folder_path = device / "hwmon"
    if not folder_path.is_dir():
        return None
    return next(iter(sorted(folder_path.glob("hwmon*"))), None)


def _sclk_file(device: pathlib.Path) -> Optional[pathlib.Path]:
    """hwmon's file of an AMD core's clock, by its label."""
    hwmon = _hwmon(device)
    if hwmon is None:
        return None
    for label in sorted(hwmon.glob("freq*_label")):
        if (read_text(str(label)) or "").lower() == "sclk":
            return pathlib.Path(str(label).replace("_label", "_input"))
    return None


def _labelled(hwmon: Optional[pathlib.Path], prefix: str,
              reads: Optional[dict] = None) -> dict[str, int]:
    """The hwmon channels that carry a label, indexed by it.

    Cards do not order their temperatures the same, so looking them up by
    number (`temp1`, `temp2`) is a lottery; by label (`edge`, `junction`,
    `mem`) it always lands right.
    """
    if hwmon is None:
        return {}
    chip = (read_text(str(hwmon / "name")) or "").strip()
    amounts = {}
    for path in sorted(hwmon.glob(f"{prefix}*_input")):
        item_name = hwmon_label(path, chip)
        item = read_hwmon_once(reads, str(path)) if item_name else None
        if item_name and item is not None:
            amounts[item_name.lower()] = item
    return amounts


def _temperature_limits(hwmon: pathlib.Path) -> tuple[Optional[float], Optional[float]]:
    """The max and crit the card declares for the channel `temp_c` reads:
    «edge» or «pkg» by label, else the first."""
    channel = "temp1"
    for label_file in sorted(hwmon.glob("temp*_label")):
        if (read_text(str(label_file)) or "").strip().lower() in ("edge", "pkg"):
            channel = label_file.name[:-len("_label")]
            break
    chip = (read_text(str(hwmon / "name")) or "").strip()
    celsius = lambda name: (lambda v: v / 1000 if v is not None else None)(
        None if thermal.from_the_driver(chip, name) else read_int(f"{hwmon}/{channel}_{name}"))
    return thermal.limits(celsius("max"), celsius("crit"))


def _caps(hwmon: pathlib.Path, kept: Optional[dict], driver: Optional[str] = None) -> dict:
    """The power cap, its default and range, and the fan's PWM scale, read at
    the start and every CAPS_EVERY_S. `power1_cap` is another question to
    amdgpu's SMU; the range and the scale never change, the cap only when set
    by hand. `kept`: `GpuState`'s, by hwmon folder; without it, read now.

    i915 and xe name theirs otherwise (Documentation/ABI/testing/
    sysfs-driver-intel-i915-hwmon and sysfs-driver-intel-xe-hwmon, Linux
    7.3): the sustained limit (PL1) is `power1_max` and its default
    `power1_rated_max`, which reads 0 when the card doesn't say. A
    `power1_max` of 0 is a limit turned off («0 means disabled»), not one of
    0 W. xe's `power1_cap` is the burst limit (PL2), not the one amdgpu
    means."""
    now = time.monotonic()
    if kept is not None and (known := kept.get(hwmon)) and now - known[0] < CAPS_EVERY_S:
        return known[1]
    watts = lambda name: (lambda v: round(v / 1_000_000, 1) if v is not None else None)(
        read_int(f"{hwmon}/{name}"))
    if driver in ("i915", "xe"):
        caps = {"power_cap_w": watts("power1_max") or None,
                "power_cap_default_w": watts("power1_rated_max") or None,
                "power_cap_min_w": None, "power_cap_max_w": None}
    else:
        caps = {"power_cap_w": watts("power1_cap"),
                "power_cap_default_w": watts("power1_cap_default"),
                "power_cap_min_w": watts("power1_cap_min"),
                "power_cap_max_w": watts("power1_cap_max")}
    caps["pwm_max"] = read_int(f"{hwmon}/pwm1_max") or 255
    if kept is not None:
        kept[hwmon] = (now, caps)
    return caps


def _sensors(gpu: dict, device: pathlib.Path, reads: Optional[dict] = None,
             caps: Optional[dict] = None) -> None:
    """What the card's hwmon measures. `reads`: the sample's, so the sensor
    tree shows these same readings (`read_hwmon_once`); `caps`: the kept
    power caps (`_caps`)."""
    hwmon = _hwmon(device)
    if hwmon is None:
        return
    once = lambda name: read_hwmon_once(reads, f"{hwmon}/{name}")

    temperatures = _labelled(hwmon, "temp", reads)
    # A GPU never reads 0 °C: amdgpu gives 0 for a sensor the card lacks
    # (the memory's on some Navi 14).
    milli = lambda v: round(v / 1000, 1) if v is not None and v > 0 else None
    # «edge» on amdgpu; «pkg» on xe, the GPU package's (xe_hwmon.c labels the
    # package channel so, and «vram» the memory's).
    gpu["temp_c"], gpu["temp_sensor"] = None, None
    for label, sensor in (("edge", "edge"), ("pkg", "package")):
        if (celsius := milli(temperatures.get(label))) is not None:
            gpu["temp_c"], gpu["temp_sensor"] = celsius, sensor
            break
    gpu["hotspot_c"] = milli(_first(temperatures.get("junction"),
                                     temperatures.get("hotspot")))
    gpu["memory_temp_c"] = milli(_first(temperatures.get("mem"),
                                         temperatures.get("vram")))

    if gpu["temp_c"] is None:
        # Intel and virtual GPUs do not label: there the first channel is right.
        gpu["temp_c"] = milli(once("temp1_input"))
        # i915's only channel is the GPU package's: hwm_temp_read reads
        # PCU_PACKAGE_TEMPERATURE (drivers/gpu/drm/i915/i915_hwmon.c, «expose
        # package temperature», Linux 6.13). Any other driver's unlabelled
        # channel says nothing of where it measures.
        if gpu["temp_c"] is not None and gpu.get("driver") == "i915":
            gpu["temp_sensor"] = "package"
    gpu["temp_high_c"], gpu["temp_critical_c"] = _temperature_limits(hwmon)

    micro = _first(once("power1_average"), once("power1_input"))
    gpu["power_w"] = round(micro / 1_000_000, 1) if micro is not None else None
    limits = _caps(hwmon, caps, gpu.get("driver"))
    for key in ("power_cap_w", "power_cap_default_w", "power_cap_min_w", "power_cap_max_w"):
        gpu[key] = limits[key]

    gpu["fan_rpm"] = once("fan1_input")
    pwm = read_int(f"{hwmon}/pwm1")
    maximum = limits["pwm_max"]
    gpu["fan_percent"] = round(pwm / maximum * 100, 1) if pwm is not None else None

    voltages = {} if voltages_left_at_zero(hwmon, reads) else _labelled(hwmon, "in", reads)
    # nouveau labels its core's «GPU core» (nouveau_hwmon.c).
    millivolts = _first(voltages.get("vddgfx"), voltages.get("gpu core"),
                        voltages.get("vddnb"))
    gpu["voltage_v"] = round(millivolts / 1000, 3) if millivolts is not None else None


# Which rail gpu_metrics' `voltage_mem` is, by amdgpu family (Linux 6.18):
# RDNA 3 fills it with its memory PHY's (SVI_PLANE_VMEMP in smu_v13_0_0 and
# smu_v13_0_7, though SVI_PLANE_VDDIO_MEM exists), RDNA 4 with the memory
# chips' (SVI_PLANE_VDDIO_MEM in smu_v14_0_2). Navi 1x and 2x give a
# `CurrMemVidOffset` of a rail nobody here has seen named.
AMDGPU_FAMILY_GC_11_0_0 = 145
AMDGPU_FAMILY_GC_12_0_0 = 152


def _memory_voltage(gpu: dict, volts: Optional[float], draft: Draft, index: int) -> None:
    if volts is None:
        return
    family = gpu.get("amd_family")
    if family == AMDGPU_FAMILY_GC_11_0_0:
        gpu["voltage_memory_phy_v"] = volts
    elif family == AMDGPU_FAMILY_GC_12_0_0:
        gpu["voltage_memory_v"] = volts
    else:
        gpu["memory_voltage_rail_unknown"] = True
        draft.note(f"gpus.{index}.vmem", Need.DATABASE, _("prov.drm.vmem.unknown"),
                   _("prov.drm.vmem.unknown.why"), key="gpu.vmem.unknown")


def _telemetry(gpu: dict, device: pathlib.Path,
                draft: Draft, index: int) -> Optional[gpumetrics.Metrics]:
    """What only the firmware tells: why it throttles and how fast it really runs.

    Applied on top of what hwmon read, not instead: hwmon is on every card
    and this only on recent AMD ones, so it fills gaps and adds its own. The
    table read, or None: its energy counter is the caller's (`_amd_power`).
    """
    measures = gpumetrics.read(device, gpu.get("amd_family"))
    if measures is None:
        # A version that cannot be read is not the same as having no table,
        # and both ended in the same silence: the user saw empty throttle
        # reasons and voltages with nothing to explain them.
        if (new_value := gpumetrics.uninterpreted(device)) is not None:
            version, _size = new_value
            # An APU's (2.x) never have regulators, nor voltages but in 2.4.
            draft.note(f"gpus.{index}.metrics", Need.DATABASE,
                       _("prov.drm.metricsnew").format(version=version),
                       _("prov.drm.metricsnew.hint.apu" if version.startswith("2.")
                         else "prov.drm.metricsnew.hint"))
            gpu["metrics_version"] = version
        return None

    gpu["throttled"] = measures.throttled
    gpu["throttle_reasons"] = measures.throttle_reasons
    gpu["chip_throttle_reasons"] = measures.chip_throttle_reasons
    gpu["package_power_invalid"] = measures.package_power_valid is False
    gpu["vr_gfx_c"] = measures.temp_vr_gfx_c
    gpu["vr_soc_c"] = measures.temp_vr_soc_c
    gpu["vr_memory_c"] = measures.temp_vr_mem_c
    gpu["voltage_soc_v"] = measures.voltage_soc_v
    _memory_voltage(gpu, measures.voltage_memory_v, draft, index)
    gpu["graphics_power_w"] = measures.graphics_power_w

    clocks: GpuClocks = gpu.get("clocks") or GpuClocks()
    average, current = measures.memory_clock_average_hz, measures.memory_clock_hz
    if gpu.get("amd_family") in amdgpu.SMU13_APU_FAMILIES:
        # The current one again, read apart: with a clock that jumps between
        # two steps, Graphics said one and Sensors the other.
        average, current = None, _first(current, average)
    gpu["clocks"] = dataclasses.replace(
        clocks,
        memory_average_hz=average,
        soc_hz=measures.soc_clock_hz,
        core_hz=_first(clocks.core_hz, measures.gfx_clock_hz),
        memory_hz=_first(clocks.memory_hz, current),
    )
    _fill_gaps(gpu, measures)
    return measures


def _fill_gaps(gpu: dict, measures) -> None:
    """What hwmon and the driver's files left empty, from the firmware's
    telemetry."""
    for field, amount in (("busy_percent", measures.gfx_activity_percent),
                         ("memory_busy_percent", measures.memory_activity_percent),
                         ("video_busy_percent", measures.video_activity_percent),
                         ("temp_c", measures.temp_edge_c),
                         ("hotspot_c", measures.temp_hotspot_c),
                         ("memory_temp_c", measures.temp_memory_c),
                         ("power_w", measures.socket_power_w),
                         ("voltage_v", measures.voltage_gfx_v)):
        if gpu.get(field) is None and amount is not None:
            gpu[field] = amount
            # Only the dedicated cards' tables (1.x) give the edge; the APUs'
            # (2.1, 3.0) give `temperature_gfx` there, which says nothing of
            # where on the chip.
            if field == "temp_c" and measures.version.startswith("1."):
                gpu["temp_sensor"] = "edge"


def _outputs(card: str, ask_modes: bool = True) -> tuple[Display, ...]:
    """This card's video connectors, plugged in or not, with the mode each
    runs at when the card can be asked without waking it."""
    root = pathlib.Path(sysroot.path(SYS_DRM))
    plugged = any((read_text(f"{c}/status") or "").lower() == "connected"
                  for c in root.glob(f"{card}-*"))
    active = (drmmode.active_modes(card) if ask_modes and plugged else None) or {}
    outputs = []
    for connector in sorted(root.glob(f"{card}-*")):
        item_name = connector.name[len(card) + 1:]
        if item_name.startswith("Writeback"):
            continue                   # not an output, an internal target
        state = (read_text(f"{connector}/status") or "").lower()
        plate = edid.read(connector)
        width = high = None
        if plate and plate.native_width:
            # The EDID beats `modes`: it says the real native resolution.
            width, high = plate.native_width, plate.native_height
        elif modes := read_text(f"{connector}/modes"):
            # The first line is the monitor's preferred mode.
            first_one = modes.splitlines()[0].strip()
            if match := re.fullmatch(r"(\d+)x(\d+)\D*", first_one):
                width, high = int(match.group(1)), int(match.group(2))
        outputs.append(Display(
            connector=item_name,
            connected=state == "connected",
            enabled=(read_text(f"{connector}/enabled") or "").lower() == "enabled",
            width=width,
            height=high,
            refresh_hz=plate.native_refresh_hz if plate else None,
            monitor=plate,
            active_width=(active.get(item_name) or {}).get("width"),
            active_height=(active.get(item_name) or {}).get("height"),
            active_refresh_hz=(active.get(item_name) or {}).get("refresh_hz"),
        ))
    return tuple(outputs)


def _name_monitors(gpus: list[dict], known: Optional[dict[str, Optional[str]]] = None) -> None:
    """Turn the EDID's three letters into names, for every screen.

    Done at the end and at once: `pnp.ids` is 63 kB, not worth walking once
    per monitor. With `known`, the names found before: it is walked only for
    a maker not seen yet.
    """
    plates = [d.monitor for gpu in gpus for d in gpu.get("displays", ()) if d.monitor]
    if not plates:
        return
    names = {} if known is None else known
    missing = {p.manufacturer_id for p in plates if p.manufacturer_id} - names.keys()
    if missing:
        resolved = edid.resolve_vendors(p for p in plates if p.manufacturer_id in missing)
        names.update({code: resolved.get(code) for code in missing})
    if not any(names.get(p.manufacturer_id) for p in plates):
        return
    for gpu in gpus:
        gpu["displays"] = tuple(
            dataclasses.replace(out, monitor=dataclasses.replace(
                out.monitor,
                manufacturer=names.get(out.monitor.manufacturer_id)))
            if out.monitor else out
            for out in gpu.get("displays", ())
        )
