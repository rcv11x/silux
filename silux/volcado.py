"""Dumps what this machine's providers read, for the test suite.

Run by `tools/volcar_equipo.py NAME`, which leaves it in
`tests/fixtures/equipos/NAME/`: a copy of what the Collector reads from
`/sys`, `/proc` and `/etc` (and nothing else), and in `grabado.json` what
doesn't come from a file: each core type's CPUID, the graphics ioctls, what
OpenGL and Vulkan answer, each mount's space, the addresses. With
`SILUX_SYSROOT` pointing there, the Collector gives this machine on any
other.

It only reads. No permissions, no helper: the dump is that of a machine
without permissions, which is how most people open it.

**The Collector itself decides what is copied**, not a list written here: it
runs for real while every file it opens, every folder it walks, every `stat`
and every link is noted. A hand list would go stale the day a provider read
a new file, and the dump would say the machine lacks it.

**What identifies someone is replaced** with what `privacidad.anonymize`
writes (the machine's name, addresses, serial numbers, interfaces named by
hand, mount points that aren't the system's, the user), and before the dump
is accepted two things are checked: that `privacidad.anonymize` finds
nothing more to cover in the snapshot it gives, and that none of this
machine's identifiers that `tools/comprobar_privacidad.py` looks for appears
in any byte. If anything fails, nothing is written.
"""

from __future__ import annotations

import builtins
import contextlib
import dataclasses
import errno
import glob
import io
import itertools
import json
import os
import pathlib
import re
import shutil
import tempfile
import time
from typing import Optional

from . import annex, chip_turn, container, kernel_log, privacidad, spd, sysroot
from .free_text import DISK, HIDDEN, VOLUME, FreeText
from .model import is_row_of_codes
from .pci_address import is_pci_name
from .providers.devices import UDEV_CAPABILITIES
from .providers.hwmon import is_board_chip
from .providers.storage import PROC_MOUNTS, UDEV_DATA, UDEV_KEYS, device_mounts, usage
from .providers.sysfs_cpu import FREQUENCY_SOURCES
from .providers.system import checked_unit_results, is_dump_line

# What is copied is what the mounted dump answers: one list for both.
WATCHED_TREES = sysroot.PREFIXES
# The drivers of keyboards, mice and the like, one folder each.
HID_DRIVERS = "/sys/bus/hid/drivers/"
# The most of one file that goes into a dump, by what it takes written in the
# annex, where a byte that isn't text takes five characters: half of what a
# report may weigh to be sent (`report_send.MAX_BYTES`), so one alone never
# keeps a report from going. It is a /proc/cpuinfo of some 270 threads.
MAX_WRITTEN = 512 * 1024
IN_HEXADECIMAL = 5
# Between a dump's two readings of its counters: the Collector's interval,
# which is what the tests' clock moves between two snapshots.
COUNTER_INTERVAL_S = 1.0
MANIFEST = "manifiesto.json"
# The manifest's lists of paths that mounting the dump makes or locks: the
# folders that were empty, and the files that couldn't be read.
MANIFEST_FOLDERS = ("vacios", "sin_leer")
MANIFEST_UNREADABLE = "ilegibles"


class DumpError(ValueError):
    """A dump that isn't mounted: its manifest names something that isn't a
    path inside it."""


# Files whose content identifies one specific part and says nothing about
# the model: replaced with zeros of the same length.
SERIAL_FILES = {"serial", "serial_number", "serial-number", "wwid", "vpd_pg80", "vpd_pg83",
            "unique_id", "product_uuid", "product_serial", "board_serial",
            "chassis_serial", "uuid", "eui", "nguid", "perm_addr"}
ADDRESS_FILES = {"address", "perm_address"}
# The boot loader's variables that name an entry: with systemd-boot, after
# the machine-id or the entry token.
_BOOT_ENTRY_VARIABLE = re.compile(r"/sys/firmware/efi/efivars/LoaderEntr\w*-[0-9a-f-]{36}")
# Not bounded by \b: after «_» there is no word boundary, and hid-playstation
# writes «ps_controller_battery_<MAC>».
MAC = re.compile(r"(?<![0-9a-f:])(?:[0-9a-f]{2}:){5}[0-9a-f]{2}(?![0-9a-f:])", re.I)
EMAIL_SUBSTITUTE = "usuario@example.org"
UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)


# -- sleeping graphics cards ------------------------------------------------------

SYS_DRM = "/sys/class/drm"
SYS_PCI = "/sys/bus/pci/devices"

# What can be read from a sleeping card without waking it:
# - `power/runtime_status` and `power/control` are the PM core's and return
#   what the kernel already holds (`drivers/base/power/sysfs.c`;
#   `Documentation/ABI/testing/sysfs-devices-power`).
# - `power_state` is `pdev->current_state`, also held
#   (`drivers/pci/pci-sysfs.c`; `Documentation/ABI/testing/sysfs-bus-pci`,
#   since 5.11).
# - The identity: `pci_config_attr` (`drivers/pci/pci-sysfs.c`) prints the
#   `struct pci_dev` fields read when the bus was enumerated, without going
#   back to config space. `driver` is a link: it isn't opened.
# Everything else is taken as dangerous. The link (`current_link_*`) calls
# `pci_config_pm_runtime_get()` since 6.18 and takes the card out of D3cold;
# amdgpu's hwmon woke it before `amdgpu_pm_get_access_if_active()`; NVML,
# per NVIDIA's README (ch. 22, RTD3), makes it active when opened.
IDENTITY_FILES = ("vendor", "device", "subsystem_vendor", "subsystem_device",
             "revision", "class")
POWER_FILES = ("power/runtime_status", "power_state", "power/control")
NO_WAKE_FILES = IDENTITY_FILES + POWER_FILES
# And an HD Audio codec's name, under the card's HDMI function: the codec's
# structure holds it, and `CODEC_ATTR_STR` (sound/hda/core/sysfs.c) prints it
# without talking to the codec, which stays asleep (checked on a Radeon's
# HDMI codec, December 2026). The window reads it (`providers/hdaudio.py`).
CODEC_NAME_FILES = ("vendor_name", "chip_name")


def _codec_name(real_path: str) -> bool:
    """Whether a path is the name of a codec: a device on the HD Audio bus
    by its `subsystem` link, never by its folder's name."""
    folder, _, name = real_path.rpartition("/")
    if name not in CODEC_NAME_FILES:
        return False
    try:
        return os.path.basename(os.readlink(sysroot.path(f"{folder}/subsystem"))) == "hdaudio"
    except OSError:
        return False
# `runtime_status` and `power_state` while the card sleeps.
SUSPENDED = ("suspended",)
POWERED_OFF = ("D3hot", "D3cold")

def _read(path) -> str | None:
    try:
        return pathlib.Path(sysroot.path(str(path))).read_text(
            encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def _resolved(path) -> pathlib.Path:
    """The path without links, as the system would see it."""
    return pathlib.Path(sysroot.unrooted(pathlib.Path(sysroot.path(str(path))).resolve()))


def power_state(device) -> dict[str, str]:
    """A PCI device's power state. Doesn't wake it."""
    return {name: value for name in POWER_FILES
            if (value := _read(f"{device}/{name}")) is not None}


def is_asleep(state: dict[str, str]) -> bool:
    return (state.get("power/runtime_status") in SUSPENDED
            or state.get("power_state") in POWERED_OFF)


# Drivers that hold a device for a virtual machine: the system doesn't use it.
VIRTUAL_MACHINE_DRIVERS = ("vfio-pci", "pci-stub")


def passed_through(device) -> bool:
    """Whether the system handed the device to a virtual machine. Bound to
    vfio-pci it has no graphics node here, and nothing that reads the other
    cards wakes it."""
    try:
        driver = os.readlink(sysroot.path(f"{device}/driver"))
    except OSError:
        return False
    return os.path.basename(driver) in VIRTUAL_MACHINE_DRIVERS


def gpu_devices() -> list[str]:
    """The graphics cards on the PCI bus (class 0x03), with a driver or not."""
    try:
        names = sorted(p.name for p in pathlib.Path(sysroot.path(SYS_PCI)).iterdir())
    except OSError:
        return []
    return [f"{SYS_PCI}/{n}" for n in names
            if (_read(f"{SYS_PCI}/{n}/class") or "").startswith("0x03")]


def bridge_chain(device) -> list[pathlib.Path]:
    """The bridges the device goes through to the root, without itself.

    The same walk as `providers.drm._pcie_chain`: up while the folder looks
    like a PCI address.
    """
    current = _resolved(device).parent
    links = []
    while is_pci_name(current.name):
        links.append(current)
        current = current.parent
    return links


# -- what the Collector reads --------------------------------------------------

def _watched(path) -> str | None:
    try:
        text = os.fspath(path)
    except TypeError:
        return None
    if isinstance(text, bytes):
        text = text.decode(errors="replace")
    # With a root set (the tests), the path is noted as the system would see
    # it: that's the one copied afterwards.
    text = sysroot.unrooted(text)
    return text if text.startswith(WATCHED_TREES) else None


# Where Python 3.10's pathlib keeps its own copy of these: it took them from
# os and io when imported (`_NormalAccessor`) and, unlike 3.11, does not look
# them up again. Patching os and io alone missed everything the providers
# read, list and look at with pathlib, and let it past the sleeping card's
# guard.
_VIA_PATHLIB = {"open": (io, builtins), "listdir": (os,), "scandir": (os,),
                "stat": (os,), "lstat": (os,), "readlink": (os,)}


def _with_pathlib(patches: dict) -> dict:
    """The same patches, also in 3.10's `_NormalAccessor` and in 3.13's
    `glob._StringGlobber`, which keeps `os.scandir` for `Path.glob`. In 3.14
    that one has a function of its own by the same name, which looks os's up:
    only what is os's is replaced."""
    accessor = getattr(pathlib, "_NormalAccessor", None)
    globber = getattr(glob, "_StringGlobber", None)
    every = dict(patches)
    for name, modules in _VIA_PATHLIB.items():
        module = next((m for m in modules if (m, name) in patches), None)
        if module is None:
            continue
        function = staticmethod(patches[(module, name)])
        if accessor is not None and name in vars(accessor):
            every[(accessor, name)] = function
        if globber is not None and name in vars(globber) \
                and getattr(globber, name) is getattr(module, name):
            every[(globber, name)] = function
    return every


@contextlib.contextmanager
def _patching(patches: dict):
    """Put each function in place and leave everything as it was. From a
    class, what it really holds is kept (a `staticmethod`, a builtin), not
    what `getattr` gives."""
    def original(owner, name):
        return vars(owner)[name] if isinstance(owner, type) else getattr(owner, name)

    patches = _with_pathlib(patches)
    originals = {key: original(*key) for key in patches}
    try:
        for (owner, name), function in patches.items():
            setattr(owner, name, function)
        yield
    finally:
        for (owner, name), function in originals.items():
            setattr(owner, name, function)


@contextlib.contextmanager
def _noting():
    """Note what the Collector touches: files, folders, `stat` and links."""
    read_paths: set[str] = set()
    listed: set[str] = set()
    checked: set[str] = set()

    def note(bucket, function):
        def wrapped(path, *args, **kwargs):
            if (text := _watched(path)) is not None:
                bucket.add(text)
            return function(path, *args, **kwargs)
        return wrapped

    patches = {
        (builtins, "open"): note(read_paths, builtins.open),
        (io, "open"): note(read_paths, io.open),
        # `providers.base.read_text` reads through os.open.
        (os, "open"): note(read_paths, os.open),
        (os, "listdir"): note(listed, os.listdir),
        (os, "scandir"): note(listed, os.scandir),
        (os, "stat"): note(checked, os.stat),
        (os, "lstat"): note(checked, os.lstat),
        (os, "readlink"): note(checked, os.readlink),
    }
    with _patching(patches):
        yield read_paths, listed, checked


class _SleepingCards:
    """The cards the system has asleep, and what isn't touched on them.

    Dumping a laptop with its discrete card asleep must not wake it: an
    awake card would be recorded only because the tool woke it, which is
    exactly what the dump has to show. From each sleeping card only
    `NO_WAKE_FILES` is read; the same from the other functions of its slot
    (the HDMI audio sleeps with it) and from the bridges of its chain, which
    in D3cold have the slot unpowered. Nor are its `/dev/dri` nodes opened
    (the ioctls), nor NVML if it's an NVIDIA, nor the graphics APIs, which
    enumerate every card.
    """

    def __init__(self) -> None:
        self.states: dict[str, dict[str, str]] = {}
        self.asleep: list[str] = []
        self.nodes: list[str] = []
        self.dev: set[str] = set()
        self.nvidia = False
        # A card kept for a virtual machine sits in D3 too, and isn't asleep.
        self.passed_through: list[str] = []
        for gpu in gpu_devices():
            state = power_state(gpu)
            slot = gpu.rsplit("/", 1)[1]
            self.states[slot] = state
            if passed_through(gpu):
                self.passed_through.append(slot)
                continue
            if not is_asleep(state):
                continue
            self.asleep.append(slot)
            real_path = _resolved(gpu)
            siblings = [f"{real_path.parent}/{h.name}"
                        for h in pathlib.Path(sysroot.path(str(real_path.parent))).iterdir()
                        if h.name.rsplit(".", 1)[0] == slot.rsplit(".", 1)[0]]
            self.nodes += siblings + [str(p) for p in bridge_chain(gpu)]
            drm = pathlib.Path(sysroot.path(f"{real_path}/drm"))
            if drm.is_dir():
                self.dev.update(f"/dev/dri/{n.name}" for n in drm.iterdir()
                                if n.name.startswith(("card", "renderD")))
            if _read(f"{gpu}/vendor") == "0x10de":
                self.nvidia = True
        # Longest first: the card hangs from its bridges.
        self.nodes = sorted(set(self.nodes), key=len, reverse=True)

    def __bool__(self) -> bool:
        return bool(self.asleep)

    def power_files(self) -> set[str]:
        """Each card's power files, asleep or not, for the dump."""
        return {f"{SYS_PCI}/{slot}/{name}"
                for slot, state in self.states.items() for name in state}

    def forbidden(self, path) -> bool:
        # A number is a file already open: `subprocess` opens its pipes so.
        if not self or isinstance(path, int):
            return False
        text = os.fspath(path)
        if isinstance(text, bytes):
            text = text.decode(errors="replace")
        text = sysroot.unrooted(text)
        if text in self.dev:
            return True
        if not text.startswith("/sys/"):
            return False
        real_path = sysroot.unrooted(os.path.realpath(sysroot.path(text)))
        for node in self.nodes:
            if real_path.startswith(node + "/"):
                return (real_path[len(node) + 1:] not in NO_WAKE_FILES
                        and not _codec_name(real_path))
        return False

    def not_recorded(self) -> list[str]:
        if not self:
            return []
        lines = [f"de las gráficas dormidas ({', '.join(self.asleep)}), todo menos "
                  "su identidad y su estado de energía, y lo mismo de las otras "
                  "funciones de su ranura y de sus puentes: leerlo las despierta",
                  "lo que contestan OpenGL, Vulkan, OpenCL y VA-API: enumeran todas "
                  "las tarjetas, también la dormida"]
        if self.nvidia:
            lines.append("NVML: abrirla despierta la NVIDIA dormida")
        return lines


@contextlib.contextmanager
def _without_waking(sleeping: _SleepingCards | None):
    """Keep the Collector from reading what wakes a sleeping card.

    What it's denied comes back as a file that doesn't exist, which is how
    it will see it reading the dump.
    """
    if not sleeping:
        yield
        return
    from silux import gpuapi, nvml

    def guard(function):
        def wrapped(path, *args, **kwargs):
            if sleeping.forbidden(path):
                raise FileNotFoundError(errno.ENOENT, "gráfica dormida: no se lee",
                                        os.fspath(path))
            return function(path, *args, **kwargs)
        return wrapped

    patches = {
        (builtins, "open"): guard(builtins.open),
        (io, "open"): guard(io.open),
        (os, "open"): guard(os.open),
        (gpuapi, "query"): lambda *a, **k: {},
    }
    if sleeping.nvidia:
        patches[(nvml.Nvml, "open")] = lambda self: False
    with _patching(patches):
        yield


# Read while dumping, but its answer is recorded (`system_deps.present`,
# under «paquetes»), so a dump never reads it back. On a distribution with
# many libraries it is a few hundred kilobytes: most of a report's annex.
RECORDED_ELSEWHERE = frozenset({"/etc/ld.so.cache"})
# Raw firmware tables, readable only by root: run as root, the Collector reads
# the SMBIOS table itself, and it carries every serial number of the machine
# and its modules (an ACPI table can carry a licence key). Parsed, what
# Silux shows of them leaves those out; raw, they never go into a dump.
NEVER_COPIED = ("/sys/firmware/dmi/tables/", "/sys/firmware/dmi/entries/",
                "/sys/firmware/acpi/tables/", "/sys/firmware/fdt",
                # Debian's links to the program chosen for each thing. Some
                # firmware hangs from one: which chip it is for is recorded
                # (`board_net._broadcom_chip`), and its neighbours only say
                # what is installed.
                "/etc/alternatives")
# Links whose name is all that is asked. As root, or in a container, where
# this one leads can be read: the program that starts the system, whole.
LINK_IS_ENOUGH = frozenset({"/proc/1/exe"})
# A device tree is readable by all, and carries the board's serial number, its
# network addresses (`local-mac-address`) and what the firmware hands the
# kernel (`chosen`: the command line, random seeds), under names that depend
# on the board. So only the properties that name the model, whatever is read.
DEVICE_TREES = ("/proc/device-tree/", "/sys/firmware/devicetree/")
DEVICE_TREE_KEPT = frozenset({"model", "compatible", "chassis-type"})
# Files Silux looks at only for being there, whose content says who uses the
# machine: Podman's mark holds the container's name, id and image. A dump
# keeps them, empty, so that they are still there.
ONLY_THERE = frozenset(mark for mark, _manager in container.MARKS + container.TOOLS)


def never_copied(path: str) -> bool:
    if path.startswith(DEVICE_TREES):
        return os.path.basename(path) not in DEVICE_TREE_KEPT
    return path in RECORDED_ELSEWHERE or path.startswith(NEVER_COPIED)


def _to_copy(read_paths: set[str], sleeping: _SleepingCards) -> set[str]:
    """What was read that goes into the dump. Copying is reading too: what's
    on a sleeping card doesn't even pass here."""
    return {path for path in read_paths
            if not never_copied(path) and not sleeping.forbidden(path)}


def _collect(sleeping: _SleepingCards | None = None):
    """Run the real Collector, noting and recording what it asks for."""
    from silux.collector import Collector

    sysroot.start_recording()
    with _noting() as (read_paths, listed, checked), _without_waking(sleeping):
        collector = Collector()
        try:
            collector.snapshot()
            snapshot = collector.snapshot()
        finally:
            collector.close()
        # The space of every device's mount, not only of those the Collector
        # measures: a root on a device-mapper is one it doesn't yet.
        for mountpoint in device_mounts(_read(PROC_MOUNTS) or ""):
            usage(mountpoint)
    # The chosen mounts as the report's body numbers them, for the annex to
    # number them the same (M7).
    mounts = privacidad.mount_substitutes(snapshot)
    return read_paths, listed, checked, sysroot.recorded_data(), mounts


def _alternatives(read_paths: set[str]) -> set[str]:
    """The other sources of a datum the provider read from the first.

    The one exception to the Collector deciding what's copied: for each
    thread's frequency it keeps the first source that answers and doesn't
    open the rest. Without them, the dump of a kernel that has
    `cpuinfo_avg_freq` can't show what one without it gives. The list is the
    provider's, not one written here.
    """
    return {os.path.join(os.path.dirname(path), source)
            for path in read_paths if os.path.basename(path) in FREQUENCY_SOURCES
            for source in FREQUENCY_SOURCES}


# What's copied from each awake card even if the Collector doesn't read it
# yet: without it the fixes for `xe`, the Arc cards and the counters can't be
# written.
#
# - With `xe`, the frequencies and idle state hang from the PCI node, not the
#   DRM one (`tile*/gt*/freq0/`, with its `throttle/`, and `gtidle/`), and
#   its hwmon has named channels (`pkg`, `vram`) not read today: the whole
#   hwmon.
# - From each bridge of its chain up to the root, the link and who it is: an
#   Arc carries a switch inside and the link that counts is the outer one.
# - From `/sys/bus/event_source/devices`, each PMU's type, format and
#   events: an Arc's on i915 and xe's events. None of it identifies anyone.
GPU_EXTRAS = ("tile*/gt*/freq0/*", "tile*/gt*/freq0/throttle/*",
                     "tile*/gt*/gtidle/*", "hwmon/hwmon*/*")
BRIDGE_EXTRAS = ("vendor", "device", "class", "current_link_speed",
                    "current_link_width", "max_link_speed", "max_link_width")
EVENT_SOURCE = "/sys/bus/event_source/devices"


def _partition_starts(paths: set[str]) -> set[str]:
    """Where each partition read starts on its disk. The disk test places its
    file on a platter from it, and the Collector doesn't read it."""
    starts = set()
    for path in paths:
        if path.endswith("/partition"):
            start = path[: -len("partition")] + "start"
            if os.path.isfile(sysroot.path(start)):
                starts.add(start)
    return starts


# Each block device's chain and what is on it, recorded whether the Collector
# reads it yet or not. An encrypted or LVM root is a device-mapper over a
# partition: without the partition's `holders`, the device-mapper's `slaves`
# and its `dm/` folder, a dump can't tell where the root is.
BLOCK = "/sys/class/block"
BLOCK_FILES = ("dev", "size", "ro", "removable", "partition", "dm/name", "dm/uuid")
BLOCK_FOLDERS = ("holders", "slaves")

# An eMMC's or an SD card's identity hangs from its card, not from the disk:
# its kind, name, maker and, from eMMC 5.0, its wear (the attributes of
# drivers/mmc/core/mmc.c and sd.c). `serial`, and `cid`, which carries it,
# stay out.
MMC_FILES = ("type", "name", "manfid", "oemid", "date", "fwrev", "hwrev", "rev",
             "prv", "life_time", "pre_eol_info", "csd", "scr", "ocr",
             "erase_size", "preferred_erase_size")
# A disk behind USB: who made the adapter, and how it talks to it (Bulk-Only
# or UAS, in its interface), which decides whether SMART gets through.
USB_DEVICE_FILES = ("idVendor", "idProduct", "manufacturer", "product",
                    "bcdDevice", "speed", "version")
USB_INTERFACE_FILES = ("bInterfaceClass", "bInterfaceSubClass", "bInterfaceProtocol")
_USB_DEVICE_NAME = re.compile(r"\d+-[\d.]+")
_USB_INTERFACE_NAME = re.compile(r"\d+-[\d.]+:\d+\.\d+")


def _existing(base: str, items) -> set[str]:
    return {f"{base}/{item}" for item in items
            if os.path.isfile(sysroot.path(f"{base}/{item}"))}


def _card_and_adapter(base: str) -> set[str]:
    """The `MMC_FILES` of the card a block device is, or the USB adapter's
    and its interface's files of one behind USB."""
    device = f"{base}/device"
    subsystem = os.path.realpath(sysroot.path(f"{device}/subsystem"))
    if os.path.basename(subsystem) == "mmc":
        return _existing(device, MMC_FILES)
    try:
        real = pathlib.Path(sysroot.path(device)).resolve(strict=True)
    except OSError:
        return set()
    files: set[str] = set()
    for folder in (real, *real.parents):
        here = sysroot.unrooted(str(folder))
        if _USB_INTERFACE_NAME.fullmatch(folder.name):
            files |= _existing(here, USB_INTERFACE_FILES)
        elif _USB_DEVICE_NAME.fullmatch(folder.name) and (folder / "speed").is_file():
            # The nearest device up the path is the adapter, not a hub.
            return files | _existing(here, USB_DEVICE_FILES)
    return set()


def _memory_record() -> set[str]:
    """systemd's record of the firmware, for how the memory is fitted
    (`spd.how_fitted`): read only where the SPD can't be, and copied always,
    with only the memory's keys (`UDEV_MEMORY_KEYS`)."""
    from .spd import UDEV_DMI

    return {UDEV_DMI} if os.path.isfile(sysroot.path(UDEV_DMI)) else set()


def _block_extras() -> tuple[set[str], set[str]]:
    """The files and the folders of `BLOCK_FILES` and `BLOCK_FOLDERS` of every
    block device, each one's udev record, and the card or USB adapter it
    is."""
    files: set[str] = set()
    folders: set[str] = set()
    try:
        names = sorted(os.listdir(sysroot.path(BLOCK)))
    except OSError:
        return files, folders
    for name in names:
        base = f"{BLOCK}/{name}"
        files |= _existing(base, BLOCK_FILES) | _card_and_adapter(base)
        folders |= {f"{base}/{item}" for item in BLOCK_FOLDERS
                    if os.path.isdir(sysroot.path(f"{base}/{item}"))}
        number = _read(f"{base}/dev")
        if number and os.path.isfile(sysroot.path(f"{UDEV_DATA}/b{number}")):
            files.add(f"{UDEV_DATA}/b{number}")
    return files, folders


# Each frequency policy whole, not only what the Collector reads: an idle
# thread's clock is the policy's floor (`scaling_min_freq`, amd-pstate's
# `amd_pstate_lowest_nonlinear_freq`), and without it a dump can't tell a
# thread at rest from one held there. None of it identifies anyone.
CPUFREQ = "/sys/devices/system/cpu/cpufreq"


def _cpufreq_extras() -> set[str]:
    try:
        policies = sorted(os.listdir(sysroot.path(CPUFREQ)))
    except OSError:
        return set()
    files: set[str] = set()
    for policy in policies:
        base = f"{CPUFREQ}/{policy}"
        try:
            names = os.listdir(sysroot.path(base))
        except OSError:
            continue
        files |= _existing(base, names)
    return files


SYS_USB = "/sys/bus/usb/devices"


def _subsystem(folder: pathlib.Path) -> str:
    """The bus a device's folder is on, by its `subsystem` link."""
    return os.path.basename(os.path.realpath(folder / "subsystem"))


def _usb_root_extras() -> set[str]:
    """Each USB root hub's `version`: a chip on USB is keyed by where it's
    plugged with its root hub's USB version («usbv2», as udev's
    ID_PATH_WITH_USB_REVISION; `hwmon._usb_path`), and the Collector only
    reads it for the chips there are. A root hub is the USB device whose
    parent isn't on USB, by their `subsystem` links, not by its name
    («usb6»)."""
    try:
        names = os.listdir(sysroot.path(SYS_USB))
    except OSError:
        return set()
    files: set[str] = set()
    for name in names:
        try:
            real = pathlib.Path(sysroot.path(f"{SYS_USB}/{name}")).resolve(strict=True)
        except OSError:
            continue
        if (_subsystem(real) == "usb" and _subsystem(real.parent) != "usb"
                and (real / "version").is_file()):
            files.add(sysroot.unrooted(str(real / "version")))
    return files


# The HID devices on USB (bus 3) and on I2C (0x18), a laptop's touchpad. Never
# a paired one's, on Bluetooth (bus 5) or on a receiver, whose devices hang
# from its own and say its bus: what is paired is somebody's.
SYS_HID = "/sys/bus/hid/devices"
_HID_BUSES = ("0003:", "0018:")


def _hid_extras() -> set[str]:
    """Every HID device's report descriptor, which says what it is: the
    Collector reads only those of the ones their USB class doesn't tell."""
    try:
        names = os.listdir(sysroot.path(SYS_HID))
    except OSError:
        return set()
    found = set()
    for name in names:
        if name.startswith(_HID_BUSES):
            path = os.path.realpath(sysroot.path(f"{SYS_HID}/{name}/report_descriptor"))
            parent = os.path.basename(os.path.dirname(os.path.dirname(path)))
            if os.path.isfile(path) and not os.path.exists(sysroot.path(f"{SYS_HID}/{parent}")):
                found.add(sysroot.unrooted(path))
    return found


# What Silux doesn't show yet and a machine with several processors or ECC
# memory would need: which memory and CPUs are near each other (NUMA), the
# errors the memory controller has corrected (EDAC), and on which CPUs each
# one's counters are opened. By their names, one by one: what these folders
# have beside is left out, also `dimm_label`, which whoever runs the machine
# may have written, and `reset_counters`, which is for writing
# (Documentation/ABI/stable/sysfs-devices-node and testing/sysfs-devices-edac,
# Linux 6.18).
MEMORY_LAYOUT = (
    "/sys/devices/system/node/online",
    *(f"/sys/devices/system/node/node[0-9]*/{name}" for name in ("cpulist", "distance", "meminfo")),
    *(f"/sys/devices/system/edac/mc/mc[0-9]*/{name}" for name in (
        "mc_name", "size_mb", "seconds_since_reset",
        "ce_count", "ce_noinfo_count", "ue_count", "ue_noinfo_count")),
    *(f"/sys/devices/system/edac/mc/mc[0-9]*/{kind}[0-9]*/{name}" for kind in ("dimm", "rank")
      for name in ("size", "dimm_location", "dimm_mem_type", "dimm_dev_type", "dimm_edac_mode",
                   "dimm_ce_count", "dimm_ue_count")),
    "/sys/bus/event_source/devices/uncore_imc*/cpumask",
)
# Nor this: which of a Ryzen X3D's two chiplets goes first, «frequency» or
# «cache» (Documentation/ABI/testing/sysfs-bus-platform-drivers-amd_x3d_vcache,
# Linux 7.0).
X3D_MODE = "/sys/devices/platform/AMDI0101:*/amd_x3d_mode"


def _x3d_mode(text: str) -> str:
    """The file with one of its two words; empty with anything else."""
    return text if text.strip() in ("frequency", "cache") else ""


def _not_shown_yet() -> set[str]:
    """The files of `MEMORY_LAYOUT` and `X3D_MODE` that there are."""
    import glob

    return {sysroot.unrooted(path) for pattern in (*MEMORY_LAYOUT, X3D_MODE)
            for path in glob.glob(sysroot.path(pattern)) if os.path.isfile(path)}


def _gpu_extras() -> set[str]:
    """The paths of `GPU_EXTRAS`, of the bridges and of event_source."""
    import glob

    def existing(pattern: str) -> set[str]:
        return {sysroot.unrooted(c) for c in glob.glob(sysroot.path(pattern))
                if os.path.isfile(c)}

    paths: set[str] = set()
    for gpu in gpu_devices():
        if is_asleep(power_state(gpu)):
            continue
        real_path = str(_resolved(gpu))
        for pattern in GPU_EXTRAS:
            paths |= existing(f"{real_path}/{pattern}")
        for bridge in bridge_chain(gpu):
            for name in BRIDGE_EXTRAS:
                paths |= existing(f"{sysroot.unrooted(str(bridge))}/{name}")
    for pattern in ("*/type", "*/format/*", "*/events/*"):
        paths |= existing(f"{EVENT_SOURCE}/{pattern}")
    return paths


# -- copying --------------------------------------------------------------------

# What every dump leaves out, as its manifest says it. A USB device's
# names, a camera's and a USB sound card's stay since f841c7eb: they name
# the model, and only the serial number goes.
NOT_RECORDED = (
    "de NVML, el número de serie de cada tarjeta",
    "todo lo que lee el ayudante privilegiado",
    "el consumo (RAPL): su contador de energía solo lo lee root, y el "
    "volcado guarda lo que se lee sin permisos",
    "de lo enchufado por USB, su número de serie. Quedan sus identificadores "
    "(vendor:product), lo que escribe de sí mismo, la clase, la velocidad y de "
    "qué cuelga cada cosa",
    "las variables del cargador de arranque que no se leen "
    "(LoaderDevicePartUUID, LoaderSystemToken)",
)


# UTC's zoneinfo file (TZif, RFC 8536), as tzdata 2026f writes it: 114 bytes.
UTC_ZONE = bytes.fromhex(
    "545a69663200000000000000000000000000000000000000000000000000000000000000"
    "000000010000000400000000000055544300545a69663200000000000000000000000000"
    "0000000000000000000000000000000000000000000100000004000000000000555443000a"
    "555443300a")


# The temporary folders where a dump is made, and only there is anything of it
# taken out: `dump`'s and `tools/importar_informe.py`'s.
WORK_PREFIXES = ("silux-volcado-", "silux-importar-")


def _drop_folder(folder: pathlib.Path) -> None:
    """Removes a folder of the dump being made with what is in it. The only
    place in Silux that can, so it makes sure of where: inside one of those
    temporary folders, the links on the way followed, and never one of them
    itself nor a link."""
    if folder.is_symlink() or not folder.is_dir():
        return
    temporary = pathlib.Path(os.path.realpath(tempfile.gettempdir()))
    real = pathlib.Path(os.path.realpath(folder))
    inside = real.relative_to(temporary).parts if real.is_relative_to(temporary) else ()
    if len(inside) < 2 or not inside[0].startswith(WORK_PREFIXES):
        raise PermissionError(f"{folder} isn't in a dump's temporary folder")
    shutil.rmtree(real)


def utc_time_zone(folder: pathlib.Path) -> None:
    """The dump's time zone, UTC whatever the machine's: its zoneinfo file
    says where its owner lives, which the report covers. Each `localtime`
    becomes UTC's file, and the zones copied with it go."""
    for name in ("etc/localtime", ".host-etc/localtime"):
        path = folder / name
        if path.is_symlink() or path.exists():
            path.unlink()
            path.write_bytes(UTC_ZONE)
    _drop_folder(folder / "etc" / "zoneinfo")
    _drop_folder(folder / "usr" / "share" / "zoneinfo")


def link_inside(path: str, target: str) -> str:
    """Where the link at `path` leads, written so that it leads there inside
    the dump too: an absolute target, NixOS's `/etc/localtime ->
    /etc/zoneinfo/…`, relative to the link's folder. The annex writes no
    link that leaves the dump, and this one would have led to the machine
    that reads it."""
    if not target.startswith("/"):
        return target
    return os.path.relpath(target, os.path.dirname(path))


# A chip's folder: «…/it87.2624/hwmon/hwmon3», and «…/thermal_zone0/hwmon0»
# for the firmware's thermal zones.
HWMON_FOLDER = re.compile(r"/hwmon\d+$")


def _what_fits(data: bytes) -> bytes | None:
    """What goes into a dump of a file with this in it: all of it, or the
    whole lines that fit in `MAX_WRITTEN`; None if nothing does, as of one
    that isn't text, where a piece says nothing."""
    if len(data) <= MAX_WRITTEN and (annex.is_text(data)
                                     or len(data) * IN_HEXADECIMAL <= MAX_WRITTEN):
        return data
    lines = data[:data.rfind(b"\n", 0, MAX_WRITTEN) + 1]
    return lines if lines and annex.is_text(lines) else None


class _Copy:
    """Reproduce caminos del sistema dentro del volcado, con sus enlaces.

    Through `sysroot`: with a dump mounted, it dumps that one. That is how the
    dumper is tested on machines that are not this one, and on the dumps of
    the suite, whose values are already the substitutes.
    """

    def __init__(self, target: pathlib.Path):
        self.target = target
        self.unreadable: set[str] = set()
        # What didn't go whole, and how much of it did.
        self.cut: dict[str, int] = {}
        # When each counter file was copied, for its second reading.
        self.counters: dict[str, float] = {}
        # The folders whose entries were all recorded. Any other folder in
        # the dump is there, but what it holds wasn't read.
        self.walked: set[str] = set()
        # Whether each hwmon folder is a board's chip.
        self._board_chips: dict[str, bool] = {}

    def _inside(self, path: str) -> pathlib.Path:
        return self.target / path.lstrip("/")

    def _link(self, path: str) -> None:
        inside = self._inside(path)
        if inside.is_symlink() or inside.exists():
            return
        try:
            target = os.readlink(sysroot.path(path))
        except OSError:
            # `/proc/1/exe` without permissions: left out, and whoever reads
            # it gets an error just as on the real machine.
            return
        inside.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(link_inside(path, target), inside)

    def resolve(self, path: str) -> str | None:
        """Recreate each link of the path and return where it really is."""
        current = "/"
        for part in pathlib.PurePosixPath(path).parts[1:]:
            following = os.path.join(current, part)
            hops = 0
            while os.path.islink(sysroot.path(following)) and hops < 40:
                self._link(following)
                try:
                    target = os.readlink(sysroot.path(following))
                except OSError:
                    return None
                following = os.path.normpath(os.path.join(os.path.dirname(following), target))
                hops += 1
            if not os.path.lexists(sysroot.path(following)):
                return None
            if not (following.startswith(WATCHED_TREES)
                    or any(tree.startswith(following + "/") for tree in WATCHED_TREES)):
                # A link leaving the system (`/proc/1/exe`): the link is enough.
                return None
            current = following
        return current

    def copy_file(self, path: str) -> None:
        real_path = self.resolve(path)
        if real_path is None:
            self._from_outside(path)
            return
        inside = self._inside(real_path)
        if os.path.isdir(sysroot.path(real_path)):
            inside.mkdir(parents=True, exist_ok=True)
            return
        if inside.exists():
            return
        inside.parent.mkdir(parents=True, exist_ok=True)
        if real_path in ONLY_THERE:
            inside.write_bytes(b"")
            return
        try:
            if os.path.basename(real_path) == "eeprom":
                # An SPD chip may read only page by page: what read goes, up
                # to the first page that didn't, and those are recorded.
                pages, _error = spd.read_pages(sysroot.path(real_path))
                data = b"".join(itertools.takewhile(lambda page: page is not None, pages))
            else:
                with (chip_turn.turn(self._of_a_board_chip(real_path)),
                      open(sysroot.path(real_path), "rb") as source):
                    data = source.read(MAX_WRITTEN + 1)
        except PermissionError:
            # The file is left and noted: when the dump is mounted it loses
            # its permissions, so reading it fails the same way as here.
            inside.write_bytes(b"")
            self.unreadable.add(real_path)
            return
        except OSError:
            return
        if not self._write(real_path, inside, data):
            return
        if sysroot.is_counter_file(real_path):
            self.counters[real_path] = time.monotonic()

    def _write(self, path: str, inside: pathlib.Path, data: bytes) -> bool:
        """Write what fits of a file, noting what doesn't; whether any did."""
        kept = _what_fits(data)
        if kept != data:
            self.cut[path] = len(kept or b"")
        if kept is None:
            return False
        if inside.is_symlink():
            inside.unlink()
        inside.parent.mkdir(parents=True, exist_ok=True)
        inside.write_bytes(kept)
        return True

    def _of_a_board_chip(self, real_path: str) -> bool:
        """Whether reading this file reads a board's sensor chip, which the
        window may be reading too (`chip_turn`)."""
        folder, _slash, name = real_path.rpartition("/")
        if name == "name" or not HWMON_FOLDER.search(folder):
            return False
        if folder not in self._board_chips:
            self._board_chips[folder] = is_board_chip(_read(f"{folder}/name") or "")
        return self._board_chips[folder]

    def second_reading(self, interval: float) -> dict[str, str]:
        """Each counter file read again `interval` after it was copied: the
        second snapshot of a mounted dump finds what a machine shows an
        interval later. Printable counters only."""
        readings = {}
        for real_path, copied in sorted(self.counters.items(), key=lambda item: item[1]):
            wait = copied + interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            try:
                with (chip_turn.turn(self._of_a_board_chip(real_path)),
                      open(sysroot.path(real_path), "rb") as source):
                    text = source.read(MAX_WRITTEN).decode("ascii")
            except (OSError, UnicodeDecodeError):
                continue
            if sysroot.is_counter_text(text):
                readings[real_path] = text
        return readings

    def _from_outside(self, path: str) -> None:
        """A link that leaves the dumped trees and ends in a file.

        `/etc/os-release` points to `../usr/lib/os-release`. Copying `/usr`
        makes no sense, so the file goes where the link was.
        """
        if path in LINK_IS_ENOUGH:
            return
        try:
            real_path = sysroot.unrooted(os.path.realpath(sysroot.path(path)))
        except OSError:
            # Python 3.10 lets out the error of reading an unreadable link
            # (`/proc/1/exe`); later versions swallow it.
            return
        if real_path.startswith(WATCHED_TREES) or not os.path.isfile(sysroot.path(real_path)):
            return
        try:
            with open(sysroot.path(real_path), "rb") as source:
                data = source.read(MAX_WRITTEN + 1)
        except OSError:
            return
        self._write(path, self._inside(path), data)

    def directory(self, path: str) -> None:
        real_path = self.resolve(path)
        if real_path is None or not os.path.isdir(sysroot.path(real_path)):
            return
        inside = self._inside(real_path)
        inside.mkdir(parents=True, exist_ok=True)
        # A device's `driver` link leads here, and its name is all that is
        # wanted. Its folder lists every device it has: a paired Bluetooth
        # keyboard's or mouse's maker and model among them, which the dump
        # says it doesn't keep.
        if real_path.startswith(HID_DRIVERS):
            return
        try:
            entries = os.listdir(sysroot.path(real_path))
        except OSError:
            return
        self.walked.add(real_path)
        for name in entries:
            child = os.path.join(real_path, name)
            if os.path.islink(sysroot.path(child)):
                self._link(child)
            elif os.path.isdir(sysroot.path(child)):
                (inside / name).mkdir(exist_ok=True)
            # Files of a walked folder that weren't read aren't copied: nobody
            # looks at them, and in /proc there would be thousands.


# -- anonymizing ----------------------------------------------------------------

def _text_of(path: pathlib.Path) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _edid_serial_text(data: bytes) -> str | None:
    """The serial number a display writes in its 0xFF descriptor, if any."""
    for start in range(54, 126, 18):
        chunk = data[start:start + 18]
        if len(chunk) == 18 and chunk[:3] == b"\x00\x00\x00" and chunk[3] == 0xFF:
            text = chunk[5:].split(b"\n", 1)[0].decode("ascii", "replace").strip()
            return text if len(text) >= 4 else None
    return None


EDID_HEADER = b"\x00\xff\xff\xff\xff\xff\xff\x00"
# What displays write in the serial's four bytes for «no number»: zero, 1,
# 01 01 01 01, which is also every unused standard timing, and all ones. They
# identify nobody, and as raw bytes they are in SPD and zoneinfo files by
# chance; as text, all ones is a mask in `/proc/net/route`.
EDID_NO_SERIAL = (bytes(4), b"\x01\x00\x00\x00", b"\x01" * 4, b"\xff" * 4)


def _in_an_edid(content: bytes, serial: bytes) -> bool:
    """Whether `serial` is the serial of an EDID within `content`, at any
    offset: a DDC EEPROM's copy, or an EDID inside another blob. Four bytes
    found anywhere else are chance."""
    start = content.find(EDID_HEADER)
    while start != -1:
        edid = content[start:start + 128 * 256]
        if edid[12:16] == serial or any(edid[first:last] == serial for first, last
                                        in privacidad.edid_extension_serials(edid)):
            return True
        start = content.find(EDID_HEADER, start + 1)
    return False


def _edid_serial_forms(serial: bytes) -> list[str]:
    """The EDID's four-byte serial as text says it: its number in decimal
    and in hex, as `edid-decode` and display logs write it."""
    number = int.from_bytes(serial, "little")
    return [str(number), f"{number:08x}", f"{number:08X}", f"0x{number:08x}", f"0x{number:08X}"]


def _edid_extensions_without_serial(data: bytes) -> bytes:
    covered = bytearray(data)
    for start, end in privacidad.edid_extension_serials(data):
        covered[start:end] = bytes(end - start)
        base = start - start % 128
        if covered[base] == 0x70 and (last := base + 5 + covered[base + 2]) < base + 127:
            # A DisplayID's section has a checksum of its own.
            covered[last] = -sum(covered[base + 1:last]) % 256
        covered[base + 127] = -sum(covered[base:base + 127]) % 256
    return bytes(covered)


def _edid_without_serial(data: bytes) -> bytes:
    """The EDID with its serial numbers zeroed and their checksums updated:
    the base block's two, and its extensions'."""
    if len(data) < 128 or data[:8] != EDID_HEADER:
        return data
    data = _edid_extensions_without_serial(data)
    block = bytearray(data[:128])
    block[12:16] = b"\x00\x00\x00\x00"
    for start in range(54, 126, 18):
        if block[start:start + 3] == b"\x00\x00\x00" and block[start + 3] == 0xFF:
            block[start + 5:start + 18] = b"0" * 13
    block[127] = (-sum(block[:127])) % 256
    return bytes(block) + data[128:]


# Where the SPD keeps the module's serial number, by memory type (byte 2):
# DDR2, DDR3, DDR4 and DDR5. silux doesn't decode it, so neither the snapshot
# nor the checker would see it: it's erased here, by position. DDR4's and
# DDR5's checksums end before it; DDR3's covers it only when byte 0's top bit
# is clear, and silux doesn't check that one.
SPD_SERIAL = {0x08: (95, 99), 0x0B: (122, 126), 0x0C: (325, 329), 0x12: (517, 521)}


def _spd_without_serial(data: bytes) -> tuple[bytes, bytes]:
    """The SPD with its serial number zeroed, and the number taken out."""
    if len(data) < 3 or data[2] not in SPD_SERIAL:
        return data, b""
    start, end = SPD_SERIAL[data[2]]
    if len(data) < end:
        return data, b""
    return data[:start] + bytes(end - start) + data[end:], data[start:end]


# From here to its end, a DDR5 module's SPD is for whoever makes it and
# whoever uses it (illumos, libjedec's spd_ddr5.h): Intel's XMP 3.0, with a
# header, three profiles of the maker's and two of the user's, 64 bytes each;
# and AMD's EXPO, over the third and the user's first. The header has the
# profiles' names, sixteen letters each, that a program can write.
SPD_DDR5, SPD_FREE, SPD_END = 0x12, 640, 1024
XMP3_NAMES, XMP3_HEADER_CRC, XMP3_USERS = slice(654, 702), 702, 896
EXPO_BLOCK = slice(832, 960)


def spd_crc(data: bytes) -> int:
    """CRC-16 with polynomial 0x1021, from zero: what protects each part of
    an SPD (JESD400-5)."""
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _bit in range(8):
            crc = (crc << 1 ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return crc


def _spd_without_names(data: bytes) -> bytes:
    """A DDR5 SPD with nothing a person can have written: the names of its
    XMP profiles at zero, with their block's checksum made again if it was
    right, and of the rest of that part only the maker's profiles."""
    if len(data) <= SPD_FREE or data[2] != SPD_DDR5:
        return data
    clean = bytearray(data[:SPD_FREE] + bytes(len(data) - SPD_FREE))
    if data[SPD_FREE:SPD_FREE + 2] == b"\x0c\x4a":
        clean[SPD_FREE:XMP3_USERS] = data[SPD_FREE:XMP3_USERS]
        names = clean[XMP3_NAMES]
        clean[XMP3_NAMES] = bytes(len(names))
        crc = slice(XMP3_HEADER_CRC, XMP3_HEADER_CRC + 2)
        if len(data) >= crc.stop and data[crc] == spd_crc(
                data[SPD_FREE:XMP3_HEADER_CRC]).to_bytes(2, "little"):
            clean[crc] = spd_crc(clean[SPD_FREE:XMP3_HEADER_CRC]).to_bytes(2, "little")
    if data[EXPO_BLOCK.start:EXPO_BLOCK.start + 4] == b"EXPO":
        clean[EXPO_BLOCK] = data[EXPO_BLOCK]
    return bytes(clean)


# NVML's throttle reasons as 0.4-prueba7 and earlier recorded them, written
# in Spanish, and the key each is now.
OLD_NVML_REASONS = {
    "en reposo": "gpu.throttle.nv.idle",
    "relojes fijados por la aplicación": "gpu.throttle.nv.appclocks",
    "límite de potencia del driver": "gpu.throttle.nv.swpower",
    "protección del hardware": "gpu.throttle.nv.hwslowdown",
    "sincronización entre tarjetas": "gpu.throttle.nv.sync",
    "temperatura (driver)": "gpu.throttle.nv.swthermal",
    "temperatura (hardware)": "gpu.throttle.nv.hwthermal",
    "freno de potencia del hardware": "gpu.throttle.nv.hwpower",
    "relojes fijados por la pantalla": "gpu.throttle.nv.display",
}


# The most of a unit's name or of the kernel's command line that is read from
# somebody else's annex: the first is of 256 characters at most (systemd,
# UNIT_NAME_MAX) and the second of 2048 or 4096, and with one made up on
# purpose the rules take a time that grows with its square.
LONGEST_TEXT = 4096
# What the recording holds that anybody can have written, and the field of the
# snapshot's system each one ends in.
FREE_TEXT_FIELDS = {("systemd", "fallidos"): "failed_units",
                    ("kernel", "errores"): "kernel_errors"}


def _nvml_reasons_as_keys(folder: pathlib.Path) -> None:
    """The recorded NVML cards' throttle reasons, as keys."""
    recording = folder / "grabado.json"
    if not recording.is_file():
        return
    data = json.loads(recording.read_text(encoding="utf-8"))
    cards = (data.get("nvml") or {}).get("tarjetas") or []
    changed = False
    for card in cards:
        reasons = card.get("throttle_reasons") or []
        keys = [OLD_NVML_REASONS.get(r, r) for r in reasons]
        if keys != reasons:
            card["throttle_reasons"] = keys
            changed = True
    if changed:
        recording.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                             encoding="utf-8")


SOUND_CARDS = "/proc/asound/cards"


def _dmi_versions(folder: pathlib.Path) -> tuple[str, ...]:
    """The versions the DMI of the dump in `folder` gives, as they are now."""
    return tuple(path.read_text(errors="replace").strip() for name in
                 sorted(privacidad.DMI_VERSION_FILES)
                 for path in (folder / "sys/devices/virtual/dmi/id" / name,) if path.is_file())


def bring_up_to_date(folder: pathlib.Path) -> None:
    """Do to a dump already written what the dumper does today, for an annex
    made by an older version: zero the serial numbers it erases by position,
    which the privacy check can't see (they're bytes, not text), drop what is
    recorded elsewhere, and turn texts it recorded into today's keys. Its time
    zone becomes UTC, and its kernel line and every name of a disk or a
    volume are covered again: an older version kept the owner's zone and
    covered fewer."""
    utc_time_zone(folder)
    cmdline = folder / "proc" / "cmdline"
    if cmdline.is_file() and not cmdline.is_symlink():
        cmdline.write_text(" ".join(privacidad.hide_cmdline_identifiers(
            cmdline.read_text(errors="replace")[:LONGEST_TEXT])) + "\n")
    for path in RECORDED_ELSEWHERE:
        (folder / path.lstrip("/")).unlink(missing_ok=True)
    for prefix in NEVER_COPIED:
        _drop_folder(folder / prefix.strip("/"))
    _nvml_reasons_as_keys(folder)
    recording = folder / sysroot.RECORDING_FILE
    if recording.is_file():
        _Anonymizer(folder, json.loads(recording.read_text(encoding="utf-8"))).cover_names_again()
    cards = folder / SOUND_CARDS.lstrip("/")
    if cards.is_file():
        text = cards.read_text(errors="replace")
        for version in _dmi_versions(folder):
            text, _covered = privacidad.without_version(text, version)
        cards.write_text(text)
    for top, _dirs, files in os.walk(folder):
        for name in files:
            path = pathlib.Path(top) / name
            if path.is_symlink():
                continue
            if name == "eeprom":
                path.write_bytes(_spd_without_names(_spd_without_serial(path.read_bytes())[0]))
            elif name == "edid":
                path.write_bytes(_edid_without_serial(path.read_bytes()))
            elif name == "id" and "/ata_device/" in path.as_posix():
                path.write_text(_identify_without_serial(path.read_text(errors="replace"))[0])
            elif name == "amd_x3d_mode":
                path.write_text(_x3d_mode(path.read_text(errors="replace")))
            elif name in privacidad.DMI_VERSION_FILES and "/dmi/id/" in path.as_posix():
                path.write_text(privacidad.version_without_serial(
                    path.read_text(errors="replace")))


# The interfaces a tool creates in series: Docker, a bridge per network and a
# `veth` per running container; Proxmox VE, a tap or a veth per guest's card
# and, with its firewall, a bridge and a veth pair more, or an Open vSwitch
# internal port (`privacidad`, the names). They say how much runs on the
# machine and add nothing to the dump: one of each family stays.
IN_SERIES = tuple(re.compile(pattern, re.ASCII) for pattern in (
    r"br-[0-9a-f]{12}", r"veth[0-9a-f]+", r"tap\d+i\d+", r"veth\d+i\d+", r"fwbr\d+i\d+",
    r"fwln\d+i\d+", r"fwln\d+o\d+", r"fwpr\d+p\d+"))


# An ATA IDENTIFY's words that identify the piece: serial number, WWN and
# media serial number.
IDENTIFY_SERIAL = (*range(10, 20), *range(108, 112), *range(176, 206))


# In a udev record, what identifies the disk or its bridge: looked for in the
# rest of the dump once the record keeps only `UDEV_KEYS`.
UDEV_IDENTIFIERS = re.compile(r"ID_(USB_)?SERIAL(_SHORT)?|ID_WWN(_WITH_EXTENSION)?")


# Of a block device's udev record, besides `UDEV_KEYS`: what is on it, for
# what isn't mounted and for a device-mapper's chain. The volumes' names stay
# only if they are an installer's, and are numbered if not
# (`free_text.FreeText.volume`); the file systems' UUIDs and labels, and the
# partitions' names, go.
UDEV_BLOCK_KEYS = frozenset({
    "DEVTYPE", "ID_FS_TYPE", "ID_FS_USAGE", "ID_FS_VERSION", "ID_PART_TABLE_TYPE",
    "ID_PART_ENTRY_NUMBER", "DM_NAME", "DM_UUID", "DM_VG_NAME", "DM_LV_NAME",
})
# Of the firmware's memory devices systemd publishes (`+dmi:id`), what says
# how the memory is fitted (`spd.how_fitted`): each one's type, form factor,
# place, size and whether it is there. Never its serial number, asset tag,
# part number or maker, nor the record's other keys (the machine's UUID,
# serials and names).
UDEV_MEMORY_KEYS = re.compile(r"MEMORY_DEVICE_\d+_(TYPE|FORM_FACTOR|LOCATOR|SIZE|PRESENT)")
# In a device-mapper's identifier, the volume's own: cryptsetup writes
# «CRYPT-LUKS2-<its UUID, no dashes>-<name>», LVM «LVM-<VG's id><LV's id>».
DM_IDS = re.compile(r"[0-9A-Za-z]{16,}")
# The other tools that write one: multipath-tools, kpartx, dmraid, VDO, Stratis.
DM_KINDS = re.compile(r"mpath|part\d+|DMRAID|VDO|stratis")


def dm_uuid_without_ids(value: str, rules: FreeText = FreeText()) -> str:
    """A device-mapper's identifier with its volume's ids at zero and its
    name by `rules`: what kind it is (CRYPT-LUKS2, LVM) stays."""
    if not value.strip("0"):                                # an older dump's, whole at zero
        return value
    kind, sep, rest = value.partition("-")
    if kind == "CRYPT":
        version, sep2, rest = rest.partition("-")
        identifier, dash, name = rest.partition("-")
        if not DM_IDS.fullmatch(identifier) or not dash:
            identifier, dash, name = "", "", rest           # CRYPT-PLAIN has no UUID
        return (f"{kind}{sep}{version}{sep2}{'0' * len(identifier)}{dash}{rules.volume(name)}")
    rest = DM_IDS.sub(lambda m: "0" * len(m.group()), rest)
    if kind != "LVM":                                       # any other tool's, or somebody's
        kind = kind if DM_KINDS.fullmatch(kind) else rules.volume(kind)
        return f"{kind}{sep}{rules.volume(rest) if rest.strip('0-') else rest}"
    identifier, dash, layer = rest.partition("-")
    return f"{kind}{sep}{identifier}{dash}{rules.part(layer)}"


def _udev_record_kept(text: str, rules: FreeText = FreeText()) -> tuple[str, list[str]]:
    """A udev record, a disk's or a video device's, with only the keys Silux
    reads and those of `UDEV_BLOCK_KEYS`, with its volume's names by `rules`,
    and the identifiers it had: serial numbers, the bridge's, the WWN. The
    rest (the partition table's UUID, the by-id links named after the serial)
    just goes."""
    kept, secrets = [], []
    for line in text.splitlines():
        key, sep, value = line.removeprefix("E:").partition("=")
        if not (line.startswith("E:") and sep):
            continue
        if key == "DM_UUID":
            kept.append(f"E:{key}={dm_uuid_without_ids(value, rules)}")
        elif key == "DM_NAME":
            kept.append(f"E:{key}={rules.volume(value)}")
        elif key in ("DM_VG_NAME", "DM_LV_NAME"):
            kept.append(f"E:{key}={rules.part(value)}")
        elif (key in UDEV_KEYS or key in UDEV_BLOCK_KEYS or key == UDEV_CAPABILITIES
                or UDEV_MEMORY_KEYS.fullmatch(key)):
            kept.append(line)
        elif UDEV_IDENTIFIERS.fullmatch(key) and len(value) >= 4:
            secrets.append(value)
    return "".join(f"{line}\n" for line in kept), secrets


def covered_errors(lines: list) -> list[str]:
    """The kernel's error lines as the anonymous report leaves them, one by
    one, for `group_errors` to count them again. The lines of a kernel dump,
    which it leaves out, hold programs' names and memory: they don't go."""
    return [kernel_log.covered(line) for line in map(str, lines) if not is_dump_line(line)]


def swaps_without_names(text: str, rules: FreeText) -> str:
    """/proc/swaps with each file or device by `rules`: its first line is the
    columns' names."""
    head, *lines = text.splitlines(keepends=True) or [""]
    return head + "".join(re.sub(r"^\S+", lambda m: rules.table_path(m.group()), line)
                          for line in lines)


def _identify_without_serial(text: str) -> tuple[str, str]:
    """`ata_device/*/id` with its serial words at zero, and the serial.

    The model stays: it is what says the unit of the disk's counters.
    """
    try:
        words = [int(p, 16) for p in text.split()]
    except ValueError:
        return re.sub(r"[0-9a-fA-F]", "0", text), ""
    # Words already at zero (a dump dumped again) are no serial: as NULs,
    # «found» in every EDID and EEPROM, they were taken out of them.
    serial = b"".join(words[i].to_bytes(2, "big") for i in range(10, 20)
                     if i < len(words)).decode("ascii", "replace").strip(" \x00")
    for i in IDENTIFY_SERIAL:
        if i < len(words):
            words[i] = 0
    lines = [" ".join(f"{p:04x}" for p in words[i:i + 8]) for i in range(0, len(words), 8)]
    return "\n".join(lines) + "\n", serial


def _extra_in_series(names) -> set[str]:
    """Of each family of interfaces in series, all but the first."""
    names = list(names)
    extra: set[str] = set()
    for pattern in IN_SERIES:
        extra.update(sorted(n for n in names if pattern.fullmatch(n))[1:])
    return extra


def _ipv4_hex(ip: str) -> str:
    """An address as /proc/net/route writes it: hexadecimal, reversed."""
    return "".join(f"{int(x):02X}" for x in reversed(ip.split(".")))


# What the dumper itself writes in place of something, as it writes it: the
# router and its network in /proc/net/route, the IPv6 in if_inet6.
HEX_SUBSTITUTES = frozenset(s.lower() for s in (
    _ipv4_hex(privacidad.GATEWAY), _ipv4_hex(privacidad.GATEWAY.rsplit(".", 1)[0] + ".0"),
    "20010db8" + "0" * 20 + "0011", EMAIL_SUBSTITUTE))


class _Anonymizer:
    def __init__(self, target: pathlib.Path, recording: dict,
                 mounts: Optional[dict[str, str]] = None):
        self.target = target
        self.recording = recording
        # What was taken out, by kind (`render.ANNEX_WHAT`), to look for it at
        # the end.
        self.secrets: dict[str, str] = {}
        # What was taken out of a binary file, not looked for as text.
        self.raw_secrets: dict[bytes, str] = {}
        # The boot entry token this machine set, as the dump has it, else as
        # the machine has it; looked for at the end like any secret.
        self.entry_token = (privacidad.custom_entry_token(str(target))
                            or privacidad.custom_entry_token())
        if self.entry_token:
            self._secret(self.entry_token, "machine")
        name = pathlib.Path(sysroot.path("/proc/sys/kernel/hostname"))
        self.host = name.read_text().strip() if name.is_file() else ""
        # A machine named as everyone's (the distribution, the brand): it is
        # neither replaced in the texts nor looked for.
        self.words = privacidad.machine_words(str(target))
        if privacidad.is_common_host_name(self.host, self.words):
            self.host = ""
        # The person behind the dump, root's too (`privacidad.person`): root
        # itself is nobody, and «root» was being replaced by «usuario».
        self.user = privacidad.person_login() or ""
        self.home = privacidad.person_home() or ""
        self.interfaces = self._interfaces()
        # Numbered once the interfaces in series are gone (`clean_contents`),
        # as the snapshot read back lists them.
        self.macs: dict[str, str] = {}
        # Each distinct UUID its own substitute, numbered as they're found
        # (`_uuid`).
        self.uuids: dict[str, str] = {}
        # Each device mounted by a name somebody gave it (`_disk_link`).
        self.disk_links: dict[str, int] = {}
        # Each volume, volume group and RAID somebody named (`_volume`), and
        # the RAIDs' names in sysfs, which are folders too.
        self.volumes: dict[str, str] = {}
        self.arrays: dict[str, str] = {}
        # The name someone gave an interface is theirs: besides replacing it
        # where it's known to appear, it's looked for in every byte at the end.
        for old in self.interfaces:
            self._secret(old, "mac" if privacidad.MAC_IN_NAME.fullmatch(old)
                          else "interface")
        # The report's body numbers the disks' partitions
        # (`privacidad.mount_substitutes`); the annex starts from those
        # numbers and goes on, by /proc/mounts' order, with the mounts the
        # body doesn't name (a live system's squashfs). Otherwise one report
        # called the same folder «unidad1» and «unidad2».
        self.mounts: dict[str, str] = dict(mounts or {})
        for folder in ("sys/block", "sys/class/block", "sys/devices/virtual/block"):
            for entry in sorted((target / folder).glob("md_*")):
                if (new := self._rules().array(entry.name)) != entry.name:
                    self.arrays[entry.name] = new

    def _rules(self) -> FreeText:
        """`free_text`'s, with this dump's own numbers for the mounts it has
        so far and for each volume."""
        return privacidad.free_text_rules(self.mounts, self.words, self._volume)

    def _volume(self, name: str) -> str:
        """The number of a volume's name, the same wherever it is."""
        return self.volumes.setdefault(name, VOLUME.format(len(self.volumes) + 1))

    def _secret(self, value: Optional[str], kind: str) -> None:
        """What was taken out, to look for later in every byte. Not what's a
        substitute: a real gateway can be 192.168.1.1, and finding it at the
        end was finding the substitute."""
        value = (value or "").strip()
        if len(value) >= 4 and not privacidad.is_substitute(value) \
                and value.lower() not in HEX_SUBSTITUTES:
            self.secrets.setdefault(value, kind)

    def _displays_secret(self, value: str, kind: str) -> None:
        """A display's number, unless it is one of four digits: «0001» and
        «1000» tell no display from another, and are in `/proc/net/route` and a
        network card's `speed`, which went from the dump with them."""
        if not (value.isdigit() and int(value) < 10_000):
            self._secret(value, kind)

    def _interfaces(self) -> dict[str, str]:
        names = {}
        net_dir = self.target / "sys" / "class" / "net"
        entries = sorted(e.name for e in net_dir.iterdir()) if net_dir.is_dir() else []
        for entry in entries:
            if not privacidad.is_system_name(entry):
                names[entry] = privacidad.INTERFACE.format(len(names) + 1)
        # A USB adapter's name carries its MAC: the same substitute the report
        # gives it, in the same order.
        with_mac = [e for e in entries if privacidad.MAC_IN_NAME.fullmatch(e)]
        for index, entry in enumerate(with_mac):
            if (new := privacidad.name_without_mac(entry, index)) != entry:
                names[entry] = new
        # A ZeroTier interface's name carries its network, and Docker makes
        # its own up: the report's substitutes, in the same order.
        names.update(privacidad.made_up_substitutes(entries))
        return names

    def _macs(self) -> dict[str, str]:
        """Each interface's real address and its substitute, numbered as the
        report numbers them: by interface name, one per distinct address.
        Any other address found in the files takes the next number."""
        macs: dict[str, str] = {}
        net_dir = self.target / "sys" / "class" / "net"
        entries = sorted(e.name for e in net_dir.iterdir()) if net_dir.is_dir() else []
        for entry in entries:
            path = net_dir / entry / "address"
            real = path.read_text(errors="replace").strip().lower() if path.is_file() else ""
            if MAC.fullmatch(real) and real != privacidad.NO_MAC:
                macs.setdefault(real, privacidad.fake_mac(len(macs)))
        return macs

    def renumber_addresses(self) -> None:
        """The cards' substitute addresses, numbered again by the cards left.

        What couldn't be covered is taken out whole (`_without_found`), and a
        card can go with it: one on USB, for its controller's name. The next
        one kept the number it had with that card there, `anonymize` counts
        without it, and the two differing refused the dump. Only substitutes
        are changed for substitutes, never a real address: one that got here
        isn't touched, and the checks that follow find it.
        """
        written: list[str] = []
        net_dir = self.target / "sys" / "class" / "net"
        for entry in sorted(e.name for e in net_dir.iterdir()) if net_dir.is_dir() else ():
            path = net_dir / entry / "address"
            address = path.read_text(errors="replace").strip().lower() if path.is_file() else ""
            if address and address != privacidad.NO_MAC and address not in written:
                written.append(address)
        # From the first: each takes a number the one before it has just left.
        for number, old in enumerate(written):
            new = privacidad.fake_mac(number)
            if old == new or not privacidad.is_substitute(old):
                continue
            self._rename_all({old: new, **{
                name: privacidad.name_with_mac(name, new)
                for name in (prefix + old.replace(":", "") for prefix in ("enx", "wlx", "wwx"))}})

    def _uuid(self, match: re.Match) -> str:
        """A UUID's substitute: zeros, and its number in the last digits, the
        same for every place it appears. With one substitute for all, two LUKS
        volumes named «luks-<UUID>» came out with the same name, and both
        volumes' mounts on one partition."""
        real = match.group(0).lower()
        return self.uuids.setdefault(real, f"00000000-0000-0000-0000-{len(self.uuids):012x}")

    def _mac(self, real: str) -> str:
        if real.lower() in ("00:00:00:00:00:00", "ff:ff:ff:ff:ff:ff"):
            return real
        # Looked for at the end like any secret, in both cases: wherever it
        # was missed, a name or a file no rule reaches, it's found.
        for form in (real.lower(), real.upper()):
            self._secret(form, "mac")
        return self.macs.setdefault(real.lower(), privacidad.fake_mac(len(self.macs)))

    def drop_serial_interfaces(self) -> int:
        """Remove the surplus interfaces in series and say how many there were.

        From everywhere: their folder, their link, their lines in the
        `/proc/net` tables and what was recorded of them.
        """
        net_dir = self.target / "sys" / "class" / "net"
        if not net_dir.is_dir():
            return 0
        extra = _extra_in_series(e.name for e in net_dir.iterdir())
        for name in extra:
            link = net_dir / name
            folder = link.resolve()
            if link.is_symlink():
                link.unlink()
            # Resolved both: the temporary folder may be behind a link.
            if folder.is_dir() and self.target.resolve() in folder.parents:
                _drop_folder(folder)
        for table in ("route", "if_inet6"):
            for path in (self.target / "proc").glob(f"*/net/{table}"):
                if path.is_symlink() or not path.is_file():
                    continue
                lines = path.read_text().splitlines()
                path.write_text("".join(
                    line + "\n" for line in lines if not extra.intersection(line.split())))
        addresses = self.recording.get("ioctl_red")
        if isinstance(addresses, dict):
            for key in [c for c in addresses if c.partition(":")[0] in extra]:
                del addresses[key]
        return len(extra)

    def drop_absent_traffic(self) -> None:
        """The lines of /proc/net/dev, read twice, of interfaces no longer in
        the dump: a line each, with the name of every container's."""
        net_dir = self.target / "sys" / "class" / "net"
        if not net_dir.is_dir():
            return
        there = {entry.name for entry in net_dir.iterdir()}

        def kept(text: str) -> str:
            # The two of the heading have no «name:».
            return "".join(line for line in text.splitlines(keepends=True)
                           if ":" not in line or line.partition(":")[0].strip() in there)

        for path in (self.target / "proc").glob("*/net/dev"):
            if path.is_file() and not path.is_symlink() \
                    and (clean := kept(text := path.read_text())) != text:
                path.write_text(clean)
        again = self.recording.get(sysroot.SECOND_READING)
        if isinstance(again, dict):
            for path, text in again.items():
                if path.endswith("/net/dev") and isinstance(text, str):
                    again[path] = kept(text)

    def cover_port_links(self) -> None:
        """A bridge has a link to each of its ports, `lower_<name>`, and each
        port one to its bridge, `upper_<name>` (net/core/dev.c): the name is
        inside another, where a whole name isn't looked for. Each gets its
        interface's substitute, and those to an interface no longer in the
        dump go, a port's `master` among them."""
        net_dir = self.target / "sys" / "class" / "net"
        there = {entry.name for entry in net_dir.iterdir()} if net_dir.is_dir() else set()
        for folder in (self.target / "sys" / "devices").rglob("net"):
            for link in sorted(folder.glob("*/master")):
                if link.is_symlink() and os.path.basename(os.readlink(link)) not in there:
                    link.unlink()
            for link in sorted(folder.glob("*/*er_*")):
                side, _sep, name = link.name.partition("_")
                if side not in ("lower", "upper") or not link.is_symlink():
                    continue
                if name not in there:
                    link.unlink()
                elif name in self.interfaces:
                    link.rename(link.with_name(f"{side}_{self.interfaces[name]}"))

    def _replace_text(self, text: str) -> str:
        for old, new in (*self.interfaces.items(), *self.arrays.items()):
            text = re.sub(rf"(?<![\w.-]){re.escape(old)}(?![\w.-])", new, text)
        text = privacidad.without_host(text, self.host) or text
        if self.home:
            text = text.replace(self.home, "/home/usuario")
        if len(self.user) >= 3:
            text = re.sub(rf"(?<![\w.-]){re.escape(self.user)}(?![\w.-])", "usuario", text)
        text = MAC.sub(lambda m: self._mac(m.group(0)), text)
        text = UUID.sub(self._uuid, text)
        # An address, wherever it is: /proc/version names whoever built the
        # kernel, and a kernel compiled at home names its owner. The same
        # rule as the checker that runs before publishing.
        def email(m: re.Match) -> str:
            if privacidad.ALLOWED_EMAILS.search(m.group()):
                return m.group()
            self._secret(m.group(), "email")
            return EMAIL_SUBSTITUTE
        return privacidad.EMAIL.sub(email, text)

    def _mount(self, mount_point: str) -> str:
        if privacidad.is_system_mount(mount_point):
            return mount_point
        return self.mounts.setdefault(mount_point, privacidad.MOUNT.format(len(self.mounts) + 1))

    def clean_contents(self) -> None:
        self.macs = self._macs()
        # Before they are covered: a sound card's long name has one of them.
        versions = _dmi_versions(self.target)
        # An adapter named after its MAC carries its own address's
        # substitute, as the report gives it: the name and the address agree.
        net_dir = self.target / "sys" / "class" / "net"
        for entry in list(self.interfaces):
            address = net_dir / entry / "address"
            real = address.read_text(errors="replace").strip().lower() if address.is_file() else ""
            if privacidad.MAC_IN_NAME.fullmatch(entry) and real in self.macs:
                self.interfaces[entry] = privacidad.name_with_mac(entry, self.macs[real])
        for path in sorted(self.target.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            name = path.name
            relative = "/" + str(path.relative_to(self.target))
            data = path.read_bytes()
            if relative.endswith("/dm/uuid"):
                # Before the rest of the «uuid» files, at zero whole: this one
                # says what kind of layer it is.
                value = data.decode(errors="replace").strip()
                for identifier in DM_IDS.findall(value):
                    self._secret(identifier, "disk_serial")
                path.write_text(self._replace_text(
                    dm_uuid_without_ids(value, self._rules())) + "\n")
                continue
            if name in SERIAL_FILES and data.strip():
                # Without the NUL bytes a USB bridge pads its SCSI serial with:
                # the number is looked for as it's written elsewhere, and zeros
                # already put there aren't taken for one.
                self._secret(data.strip().strip(b"\x00").decode(errors="replace"), "serial")
                path.write_bytes(re.sub(rb"[^\n\x00]", b"0", data))
                continue
            if name == "amd_x3d_mode":
                path.write_text(_x3d_mode(data.decode(errors="replace")))
                continue
            if name in privacidad.DMI_VERSION_FILES and "/dmi/id/" in relative:
                text = data.decode(errors="replace")
                for number in ([text] if is_row_of_codes(text) else
                               privacidad.SERIAL_IN_VERSION.findall(text)):
                    self._secret(number, "serial")
                path.write_text(privacidad.version_without_serial(text))
                continue
            if relative == SOUND_CARDS:
                text = self._replace_text(data.decode(errors="replace"))
                for version in versions:
                    text, covered = privacidad.without_version(text, version)
                    self._secret(covered, "serial")
                path.write_text(text)
                continue
            if relative.startswith(UDEV_DATA + "/"):
                clean, identifiers = _udev_record_kept(data.decode(errors="replace"),
                                                       self._rules())
                for identifier in identifiers:
                    self._secret(identifier, "disk_serial")
                # A LUKS volume's name carries its UUID.
                path.write_text(self._replace_text(clean))
                continue
            if relative.endswith("/dm/name"):
                path.write_text(self._replace_text(
                    self._rules().volume(data.decode(errors="replace").strip())) + "\n")
                continue
            if name == "id" and "/ata_device/" in relative:
                clean, serial = _identify_without_serial(data.decode(errors="replace"))
                if serial:
                    self._secret(serial, "disk_serial")
                path.write_text(clean)
                continue
            if name == "edid":
                # Its number is covered where it is, and looked for anywhere
                # else: its four bytes inside any other EDID (`found_in`),
                # and its number as text. Filler is no number (EDID_NO_SERIAL):
                # as a secret 01 01 01 01 took a TV's whole EDID out of the
                # annex, and 01 00 00 00 an all-in-one's SPD and localtime.
                if len(data) >= 16 and data[12:16] not in EDID_NO_SERIAL:
                    self.raw_secrets[data[12:16]] = "monitor_serial"
                    for form in _edid_serial_forms(data[12:16]):
                        self._displays_secret(form, "monitor_serial_number")
                if text := _edid_serial_text(data):
                    self._displays_secret(text, "monitor_serial")
                for start, end in privacidad.edid_extension_serials(data):
                    number = data[start:end]
                    if number in EDID_NO_SERIAL:
                        continue
                    text = number.split(b"\n", 1)[0].decode("ascii", "replace").strip("\0 ")
                    if text.isprintable() and "\ufffd" not in text:
                        self._displays_secret(text, "monitor_serial")
                    # Four bytes are a number, even where they read as
                    # letters, and a ContainerID is sixteen.
                    if len(number) in (4, 16):
                        self.raw_secrets[number] = "monitor_serial"
                    if len(number) == 4:
                        for form in _edid_serial_forms(number):
                            self._displays_secret(form, "monitor_serial_number")
                path.write_bytes(_edid_without_serial(data))
                continue
            if name == "eeprom":
                clean, serial = _spd_without_serial(data)
                if any(serial):
                    self.raw_secrets[serial] = "memory_serial"
                path.write_bytes(_spd_without_names(clean))
                continue
            if name in ADDRESS_FILES and "/net/" in relative:
                if data.strip() and data.strip() not in (b"00:00:00:00:00:00",):
                    real = data.strip().decode(errors="replace")
                    self._secret(real, "mac")
                    path.write_text((self._mac(real) if MAC.fullmatch(real)
                                     else privacidad.MAC) + "\n")
                continue
            # What's plugged in keeps its ids and the names it writes, which
            # name the model (the author's decision): without them a
            # fingerprint reader or an infrared camera can't be told apart.
            # Its serial is zeroed with every other (`SERIAL_FILES`).
            if relative == "/proc/sys/kernel/hostname":
                path.write_text(privacidad.HOST_NAME + "\n")
                continue
            if relative == "/proc/cpuinfo":
                # A board's serial (a Raspberry Pi's, a 32-bit ARM board's):
                # always zeroed, and looked for in every other file, as the
                # disks' and USB devices' are, when long enough not to turn
                # up by chance in some other number.
                text = data.decode(errors="replace")
                for serial in privacidad.cpuinfo_serials(text):
                    if len(serial) >= 8:
                        for form in privacidad.board_serial_forms(serial):
                            self._secret(form, "serial")
                path.write_text(self._replace_text(privacidad.cpuinfo_without_serial(text)))
                continue
            if relative == "/proc/cmdline":
                # The disks' UUIDs, an encrypted volume, the machine's name,
                # its machine-id or entry token in systemd-boot's paths.
                line = privacidad.without_host(data.decode(errors="replace"), self.host) or ""
                path.write_text(" ".join(privacidad.hide_cmdline_identifiers(
                    line, self.entry_token)) + "\n")
                continue
            if relative == privacidad.ENTRY_TOKEN:
                if self.entry_token:
                    path.write_text("…\n")
                continue
            if _BOOT_ENTRY_VARIABLE.fullmatch(relative) and len(data) > 4:
                # «<machine-id>-6.12.1-arch1-1.conf», in UTF-16 after four
                # bytes of attributes.
                name_text = data[4:].decode("utf-16-le", "replace")
                path.write_bytes(data[:4] + privacidad.hide_boot_identifiers(
                    name_text, self.entry_token).encode("utf-16-le"))
                continue
            # /proc/net is a link to self/net: the real file ends up in
            # /proc/<pid>/net/, so it's recognized by how it ends.
            if relative.startswith("/proc/") and relative.endswith("/net/route"):
                path.write_text(self._replace_text(self._network_path(data.decode())))
                continue
            if relative.startswith("/proc/") and relative.endswith("/net/if_inet6"):
                path.write_text(self._replace_text(self._ipv6(data.decode())))
                continue
            if relative.startswith("/proc/") and relative.endswith("/mounts"):
                path.write_text(self._replace_text(self._mounts(data.decode())))
                continue
            if relative == "/proc/swaps":
                # Read after /proc/self/mounts: each swap file by its disk's
                # number there.
                path.write_text(self._replace_text(
                    swaps_without_names(data.decode(errors="replace"), self._rules())))
                continue
            text = _text_of(path)
            if text is not None:
                changed = self._replace_text(text)
                if changed != text:
                    path.write_text(changed)

    def _network_path(self, text: str) -> str:
        lines = text.splitlines()
        out = lines[:1]
        for line in lines[1:]:
            fields = line.split("\t")
            if len(fields) > 2:
                if fields[1] != "00000000":
                    fields[1] = _ipv4_hex(privacidad.GATEWAY.rsplit(".", 1)[0] + ".0")
                if fields[2] != "00000000":
                    self._secret(fields[2], "router")
                    fields[2] = _ipv4_hex(privacidad.GATEWAY)
            out.append("\t".join(fields))
        return "\n".join(out) + "\n"

    def _ipv6(self, text: str) -> str:
        # privacidad.IPV6, 2001:db8::11, in the 32 digits of /proc/net/if_inet6.
        substitute = "20010db8" + "0" * 20 + "0011"
        out = []
        for line in text.splitlines():
            fields = line.split()
            if fields and fields[0] != "0" * 31 + "1":
                self._secret(fields[0], "ipv6")
                line = line.replace(fields[0], substitute, 1)
            out.append(line)
        return "\n".join(out) + "\n"

    def _mounts(self, text: str) -> str:
        """The disks' mounts, with the mount points someone set covered.

        Only a device's lines stay, the ones the provider reads. The rest
        describe the session, not the machine: the open AppImage, the
        containers, the user's folder.
        """
        out = []
        for line in text.splitlines():
            fields = line.split(" ")
            if not fields[0].startswith("/dev/"):
                continue
            fields[0] = self._disk_link(fields[0])
            if len(fields) > 1:
                mount_point = sysroot.unescape_mount(fields[1])
                new = self._mount(mount_point)
                if new != mount_point:
                    fields[1] = new
            if len(fields) > 3:
                fields[3] = self._rules().mount_options(fields[3])
            out.append(" ".join(fields))
        return "\n".join(out) + "\n"

    def _disk_link(self, source: str) -> str:
        """A mounted device, by the volume's number if it is one somebody
        named; or by one of udev's links to it (`/dev/disk/by-label/…`):
        where the link's name is somebody's or one disk's, it gets a number.
        A UUID goes with all others, but not a FAT volume's, an NTFS' or an
        MBR partition's, which have another form."""
        found = re.fullmatch(r"(/dev/(?:disk/by-[\w-]+/)?)(.+)", source, re.S)
        clean = self._rules().table_path(source)
        if (not found or clean == source or UUID.fullmatch(found.group(2))
                or re.fullmatch(r"disco\d+", found.group(2))):
            return source
        if HIDDEN not in clean:
            return clean
        number = self.disk_links.setdefault(source, len(self.disk_links) + 1)
        return found.group(1) + DISK.format(number)

    def rename_interfaces(self) -> None:
        """The interfaces with names of their own, and any name with a MAC in
        it, also in folders and links: hid-playstation names a Bluetooth
        controller's battery «ps-controller-battery-<MAC>». A link's target
        changes as folders do, only by those names: the final search reads
        every target, and whatever else is left in one is found there.

        In two steps, all the names of a depth before any gets its own: in a
        dump made from another, one's new name may be the one its neighbour
        still has."""
        deepest_first = sorted(self.target.rglob("*"), key=lambda r: -len(r.parts))
        for _depth, paths in itertools.groupby(deepest_first, key=lambda r: len(r.parts)):
            waiting = []
            for path in paths:
                if path.is_symlink():
                    target = os.readlink(path)
                    new = self.renamed_path(target)
                    if new != target:
                        path.unlink()
                        os.symlink(new, path)
                name = path.name
                if path.parent == self.target / "sys/fs/btrfs":
                    name = self._btrfs(name)
                if (name := self._renamed(name)) != path.name:
                    step = path.with_name(f".renaming-{len(waiting)}")
                    path.rename(step)
                    waiting.append((step, path.with_name(name)))
            for step, final in waiting:
                step.rename(final)

    def _renamed(self, part: str) -> str:
        """A folder's or file's name, with its interface's substitute, its
        RAID's and each MAC's, the same one its contents got."""
        return MAC.sub(lambda m: self._mac(m.group(0)),
                       self.interfaces.get(part) or self.arrays.get(part, part))

    def renamed_path(self, path: str) -> str:
        """`path` as `rename_interfaces` leaves it in the tree. Not
        `_replace_text`: that zeroes a UUID, and a folder keeps its own (an
        EFI variable's is the standard's), but for a btrfs'."""
        path = re.sub(r"(?<=/fs/btrfs/)[^/]+", lambda m: self._btrfs(m.group(0)), path)
        return "/".join(self._renamed(part) for part in path.split("/"))

    def _btrfs(self, name: str) -> str:
        """The folder of a mounted btrfs in sysfs is named after its UUID:
        the substitute its contents get. Looked for at the end as a secret."""
        if UUID.fullmatch(name) and not name.startswith("00000000-0000-0000-"):
            self._secret(name.lower(), "disk_serial")
        return UUID.sub(self._uuid, name)

    def _replace_in(self, value):
        """`_replace_text` on every string, keys too, as it is and not as JSON
        writes it: there a recorded file's line break is «\\n», and the name
        that starts the next line no longer stands as a word."""
        if isinstance(value, str):
            return self._replace_text(value)
        if isinstance(value, dict):
            return {self._replace_in(k): self._replace_in(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self._replace_in(v) for v in value]
        return value

    def clean_recording(self) -> dict:
        # NVML's UUID («GPU-» and a UUID) names the card. The rule for UUIDs
        # zeroed the UUID and left «GPU-», which anonymize still covered. It
        # goes as anonymize leaves it, and the real one is looked for in
        # every byte.
        for card in (self.recording.get("nvml") or {}).get("tarjetas") or ():
            if isinstance(card, dict) and card.get("uuid"):
                self._secret(card["uuid"], "gpu_id")
                self._secret(card["uuid"].removeprefix("GPU-"), "gpu_id")
        # Mount points are numbered by their real path, as in /proc/mounts:
        # covered first, a path holding the user's name became another one.
        mounted_points = {space: {self._mount(p): v for p, v in (self.recording.get(space) or {}).items()}
                          for space in ("statvfs", "statfs", "mount_device")}
        # What each mount's device is, asked by the name the mount has.
        if isinstance(asked := self.recording.get("realpath"), dict):
            self.recording["realpath"] = {self._disk_link(k): v for k, v in asked.items()}
        # As it is, and not after the rest is replaced: a unit's instance
        # reads as an email.
        units = (self.recording.get("systemd") or {}).get("fallidos")
        errors = (self.recording.get("kernel") or {}).get("errores")
        # What an error names isn't left, but it is looked for at the end.
        for text in errors or ():
            MAC.sub(lambda m: self._mac(m.group(0)), text)
        clean = self._replace_in(self.recording)
        if isinstance(units, list):
            clean["systemd"]["fallidos"] = [self._unit(unit) for unit in units]
        if isinstance(errors, list):
            clean["kernel"]["errores"] = covered_errors(errors)
        for card in (clean.get("nvml") or {}).get("tarjetas") or ():
            if isinstance(card, dict) and card.get("uuid"):
                card["uuid"] = privacidad.mask(card["uuid"])
        for key in list(clean.get("ioctl_red", {})):
            value = clean["ioctl_red"][key]
            name, _sep, code = key.partition(":")
            if value and code == "0x8915" and not value.startswith("127."):
                self._secret(value, "ip")
                clean["ioctl_red"][key] = privacidad.IPV4
        for space, points in mounted_points.items():
            if space in clean:
                clean[space] = points
        env = clean.get("plataforma", {}).get("uname")
        if isinstance(env, dict) and env.get("node"):
            env["node"] = privacidad.HOST_NAME
        # As the anonymous report leaves it (`privacidad.anonymize`): the city.
        clean.get("plataforma", {}).pop("zona_horaria", None)
        return clean

    def cover_names_again(self) -> None:
        """In a dump already written, what an older version left of its
        disks' and volumes' names, and nothing else: its mounts, its
        addresses and its UUIDs have their numbers."""
        for path in sorted((self.target / "proc").rglob("*")):
            if path.is_symlink() or path.name not in ("mounts", "swaps"):
                continue
            text = path.read_text(errors="replace")
            clean = (swaps_without_names(text, self._rules()) if path.name == "swaps" else
                     re.sub(r"^(/dev/\S+)( \S+ \S+ )(\S+)", lambda m: self._disk_link(m.group(1))
                            + m.group(2) + self._rules().mount_options(m.group(3)),
                            text, flags=re.M))
            if clean != text:
                path.write_text(clean)
        layers = [*self.target.glob("sys/devices/virtual/block/*/dm/*"),
                  *(self.target / UDEV_DATA.lstrip("/")).glob("[bc]*")]
        for path in sorted(layers):
            text = path.read_text(errors="replace")
            clean = (self._rules().volume(text.strip()) + "\n" if path.name == "name" else
                     dm_uuid_without_ids(text.strip(), self._rules()) + "\n"
                     if path.name == "uuid" else _udev_record_kept(text, self._rules())[0])
            if clean.strip() != text.strip():
                path.write_text(clean)
        before = json.dumps(self.recording, sort_keys=True)
        self.drop_absent_traffic()
        if isinstance(asked := self.recording.get("realpath"), dict):
            self.recording["realpath"] = {self._disk_link(k): v for k, v in asked.items()}
        if isinstance(units := (self.recording.get("systemd") or {}).get("fallidos"), list):
            self.recording["systemd"]["fallidos"] = [privacidad.covered_text(
                str(unit)[:LONGEST_TEXT], self._rules().unit, None, {}) for unit in units]
        if "resultados" in (self.recording.get("systemd") or {}):
            self.recording["systemd"]["resultados"] = checked_unit_results(
                self.recording["systemd"]["resultados"])
        if isinstance(errors := (self.recording.get("kernel") or {}).get("errores"), list):
            self.recording["kernel"]["errores"] = covered_errors(errors)
        if json.dumps(self.recording, sort_keys=True) != before:
            (self.target / sysroot.RECORDING_FILE).write_text(
                json.dumps(self.recording, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                encoding="utf-8")
        self.cover_port_links()
        made_up = privacidad.made_up_substitutes(self.interfaces)
        if known := {**self.arrays, **made_up}:
            self._rename_all(known)

    def _rename_all(self, known: dict[str, str]) -> None:
        """The RAIDs somebody named and the interfaces Docker made up, in a
        dump already written: their folders, the links to them and wherever a
        file names one."""
        names = re.compile(r"(?<![\w.-])(" + "|".join(
            re.escape(name) for name in sorted(known, key=len, reverse=True)) + r")(?![\w.-])")

        def renamed(text: str) -> str:
            return names.sub(lambda found: known[found.group()], text)

        def renamed_in(value):
            if isinstance(value, dict):
                return {renamed(key): renamed_in(item) for key, item in value.items()}
            if isinstance(value, list):
                return [renamed_in(item) for item in value]
            return renamed(value) if isinstance(value, str) else value

        # What was recorded, by its strings and not by the file's text: there
        # a line break is «\n», and the name after it is stuck to that «n».
        recording = self.target / sysroot.RECORDING_FILE
        recorded = json.loads(recording.read_text(encoding="utf-8"))
        if (clean := renamed_in(recorded)) != recorded:
            recording.write_text(json.dumps(clean, ensure_ascii=False, indent=1, sort_keys=True)
                                 + "\n", encoding="utf-8")
        for path in sorted(self.target.rglob("*"), key=lambda entry: -len(entry.parts)):
            if path.is_symlink():
                target = os.readlink(path)
                if renamed(target) != target:
                    path.unlink()
                    os.symlink(renamed(target), path)
            elif path.is_file() and (text := _text_of(path)) is not None:
                if renamed(text) != text:
                    path.write_text(renamed(text))
            if path.name in known:
                path.rename(path.with_name(known[path.name]))

    def _unit(self, unit: str) -> str:
        """A unit's name as the anonymous report leaves it
        (`privacidad.covered_text`), with the names this dump gives, and
        settled: `anonymize`, read from the dump, finds nothing to cover, or
        there would be no annex (`_what_anonymize_would_cover`)."""
        unit = self._replace_text(privacidad.covered_text(
            unit, self._rules().unit, self.host, self.interfaces))
        settled = privacidad.free_text_rules({}, self.words)
        return privacidad.covered_text(unit, settled.unit, None, {})


# -- checking -------------------------------------------------------------------

# Looked for as a word and not inside another: a machine's or a
# connection's name is part of driver names (a «thinkpad» in thinkpad_hwmon),
# and an IP is the start of a longer one, as a monitor's serial written as a
# number is of a longer number. A serial number is otherwise looked for
# anywhere; an EDID's raw one only inside an EDID (`_in_an_edid`).
AS_WORD = frozenset({"machine_name", "interface", "usb", "ip", "monitor_serial_number"})
_AROUND = rb"[A-Za-z0-9_.-]"
# An IPv6 address or a part of it, as a hexadecimal word: inside a longer run
# of hexadecimal it is someone else's number. A «:» may be beside it, as the
# global prefix is inside the whole address.
_HEX_AROUND = rb"[0-9A-Fa-f]"
# A serial number of hexadecimal digits only («00000001»): inside a longer
# run of hexadecimal it is another number, as an IPv6 address is. A dumper
# took out a Ryzen AI 9 HX 370's PCI `resource` files, hexadecimal through
# and through, for holding one. Anywhere not glued to another hexadecimal
# digit it is still found, also stuck to a «_» or a «-» in a `by-id` name.
# Its UTF-16 form is still looked for anywhere.
_ALL_HEX = re.compile(rb"[0-9A-Fa-f]+")


def _as_word(wanted: bytes, around: bytes, flags: int = 0) -> re.Pattern:
    """`wanted` with none of `around` on either side."""
    return re.compile(rb"(?<!" + around + rb")" + re.escape(wanted) + rb"(?!" + around + rb")",
                      flags)


def _own_class(description: str) -> str:
    """The kind of one of `privacidad.of_this_machine`'s identifiers."""
    if description == "el nombre de este equipo":
        return "machine_name"
    # By the whole description: a card's carries its name, which may say «IPv6».
    if description in privacidad.IPV6_DESCRIPTIONS:
        return "ipv6"
    if "interfaz" in description:
        return "interface"
    if "IPv4" in description:
        return "ip"
    return "machine"


def _json_or_none(content: bytes):
    try:
        return json.loads(content)
    except ValueError:
        return None


def _strings_of(value):
    """Every string in a JSON value, its keys too."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _strings_of(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings_of(item)


def found_in(target: pathlib.Path, secrets, raw_secrets=(),
                own: dict[str, str] | None = None) -> list[tuple[str, str]]:
    """Where something of this machine is in the dump: (path, kind), the
    kinds of `render.ANNEX_WHAT`. Empty if nothing.

    `secrets` and `raw_secrets`, what the dumper took away (a dict by kind,
    or any collection); `own`, what identifies this machine, without which
    `privacidad.of_this_machine`'s. A substitute is never looked for.
    """
    if own is None:
        own = privacidad.of_this_machine()
    by_kind = lambda group, kind: (group.items() if isinstance(group, dict)
                                      else ((g, kind) for g in group))
    # (what, its kind, whether it is looked for as loose text)
    wanted: list[tuple[bytes, str, bool]] = []
    for value, kind in [*((d, _own_class(q)) for d, q in own.items()),
                         *by_kind(secrets, "machine")]:
        if value and len(value) >= 4 and not privacidad.is_substitute(value):
            wanted.append((value.encode(), kind, False))
            # EFI variables keep their text in UTF-16: a boot entry named
            # after the machine-id hid it from a search in UTF-8.
            wanted.append((value.encode("utf-16-le"),
                           "machine" if kind in AS_WORD else kind, True))
    raw_wanted = [(c, kind) for c, kind in by_kind(raw_secrets, "serial") if any(c)]
    patterns = [(None if loose else _as_word(b, _AROUND) if kind in AS_WORD
                 else _as_word(b, _HEX_AROUND, re.IGNORECASE)
                 if kind == "ipv6" or _ALL_HEX.fullmatch(b) else None,
                 b, kind, False)
                for b, kind, loose in wanted]
    # A monitor's four raw bytes are its serial only inside an EDID.
    patterns += [(None, b, kind, kind == "monitor_serial") for b, kind in raw_wanted]
    findings = []
    for path in sorted(target.rglob("*")):
        if path.is_symlink():
            content = os.readlink(path).encode()
        elif path.is_file():
            content = path.read_bytes()
        else:
            content = b""
        relative = str(path.relative_to(target))
        places = [content, relative.encode()]
        if path.suffix == ".json" and path.is_file() and not path.is_symlink():
            # Its strings as they read: in the JSON a line break is «\n», and
            # a name after it is no word to look for.
            places.append("\n".join(_strings_of(_json_or_none(content))).encode())
        lowered = [where.lower() for where in places]
        for pattern, raw, kind, only_in_edids in patterns:
            for where, low in zip(places, lowered):
                # The bytes first, which is cheap; the word around them only
                # where they are (a regex starting with a look-behind is
                # tried at every position).
                if (_in_an_edid(where, raw) if only_in_edids
                        else raw in where if pattern is None
                        else ((raw.lower() in low) if pattern.flags & re.IGNORECASE
                              else (raw in where)) and pattern.search(where)):
                    findings.append((relative, kind, pattern or raw))
                    break
    return findings


def check(target: pathlib.Path, secrets, raw_secrets=(),
              own: dict[str, str] | None = None) -> list[str]:
    """What gives this machine away in the dump, in words: the annex's, so
    every kind has them. Empty if nothing."""
    from .render import annex_what

    return [f"{path}: {annex_what(kind)}"
            for path, kind, _wanted in found_in(target, secrets, raw_secrets, own)]


class Refusal(SystemExit):
    """Nothing is written: anonymize would still cover these fields of the
    snapshot. Named by position («gpus[1].unique_id»), never by value, with
    the dump's files that hold each one (`files`)."""

    def __init__(self, fields: list[str], files: dict[str, list[str]] | None = None):
        self.fields = list(fields)
        self.files = dict(files or {})
        where = sorted({path for paths in self.files.values() for path in paths})
        super().__init__("anonimizar todavía encuentra qué tapar: "
                         + "; ".join(self.fields[:10])
                         + (f" (en {', '.join(where[:5])})" if where else "")
                         + ". No se escribe nada.")


_FIELD_STEP = re.compile(r"\.?([A-Za-z_]\w*)|\[(\d+)\]")


def _value_at(snapshot, field: str):
    """The value at a field path («disks[5].serial»), or None."""
    value = snapshot
    for name, index in _FIELD_STEP.findall(field):
        try:
            value = value[int(index)] if index else getattr(value, name)
        except (AttributeError, IndexError, TypeError):
            return None
    return value


def _where_in_dump(work: pathlib.Path, snapshot, fields: list[str]) -> dict[str, list[str]]:
    """The dump's files that hold each field's value, with the value covered
    if it is in the path itself: where to look next time, never what it was.
    Values shorter than four characters would be found everywhere."""
    contents = {"/" + str(path.relative_to(work)): path.read_bytes()
                for path in sorted(work.rglob("*")) if path.is_file() and not path.is_symlink()}
    where: dict[str, list[str]] = {}
    for field in fields:
        value = _value_at(snapshot, field)
        wanted = [v.encode() for v in (value if isinstance(value, tuple) else (value,))
                  if isinstance(v, str) and len(v) >= 4]
        found = []
        for path, content in contents.items():
            hit = next((w for w in wanted if w in content or w in path.encode()), None)
            if hit is not None:
                found.append(_covered(path, hit))
            if len(found) == 3:
                break
        if found:
            where[field] = found
    return where


def _contains(wanted, text: str) -> bool:
    data = text.encode()
    return bool(wanted.search(data)) if isinstance(wanted, re.Pattern) else wanted in data


def _json_without(datum, wanted, path: str = "") -> tuple[object, list[str]]:
    """The JSON without what holds `wanted`: a string goes to None, a key or
    a list item goes. And where it was, as a path of keys."""
    if isinstance(datum, dict):
        out, removed = {}, []
        for key, value in datum.items():
            key_path = f"{path}.{key}" if path else str(key)
            if _contains(wanted, str(key)):
                removed.append(key_path)
                continue
            out[key], inside = _json_without(value, wanted, key_path)
            removed += inside
        return out, removed
    if isinstance(datum, list):
        out, removed = [], []
        for i, value in enumerate(datum):
            if isinstance(value, str) and _contains(wanted, value):
                removed.append(f"{path}[{i}]")
                continue
            clean, inside = _json_without(value, wanted, f"{path}[{i}]")
            out.append(clean)
            removed += inside
        return out, removed
    if isinstance(datum, str) and _contains(wanted, datum):
        return None, [path]
    return datum, []


def _covered(text: str, wanted) -> str:
    """The path as the annex says it, with what was found covered: it can
    be in the name of a folder (it was, on the CI's machine)."""
    data = text.encode()
    data = (wanted.sub(b"\xe2\x80\xa6", data) if isinstance(wanted, re.Pattern)
             else data.replace(wanted, "…".encode()))
    return data.decode(errors="replace")


def _without_found(work: pathlib.Path, findings) -> list[dict]:
    """Takes away what could not be covered safely, instead of writing
    nothing: the file, or in the two JSON files the answer that holds it.
    Says what each was, by kind, and where, with it covered."""
    removed: list[dict] = []
    for relative, kind, wanted in findings:
        path = work / relative
        if relative in (sysroot.RECORDING_FILE, MANIFEST) and path.is_file():
            clean, paths = _json_without(json.loads(path.read_text()), wanted)
            path.write_text(json.dumps(clean, ensure_ascii=False, indent=1,
                                       sort_keys=relative == sysroot.RECORDING_FILE) + "\n")
            removed += [{"ruta": _covered(f"{relative}: {c}", wanted), "dato": kind}
                         for c in paths]
            continue
        if path.is_symlink() or path.is_file():
            path.unlink()
        elif path.is_dir():
            _drop_folder(path)
        else:
            continue
        removed.append({"ruta": _covered("/" + relative, wanted), "dato": kind})
    return removed


def _without_free_texts(work: pathlib.Path, fields: list[str]) -> list[dict]:
    """Takes out of the recording the kernel's errors or the failed units
    when `anonymize` would still cover something in them (`fields`, as
    `_what_anonymize_would_cover` names them), and says so. Anybody can have
    written them, so one nobody foresaw will come: without them an annex is
    still an annex, and refused there is none."""
    path = work / sysroot.RECORDING_FILE
    recording = json.loads(path.read_text())
    removed = []
    for (space, key), name in FREE_TEXT_FIELDS.items():
        if (any(re.match(rf"system\.{name}\b", field) for field in fields)
                and (recording.get(space) or {}).pop(key, None) is not None):
            removed.append({"ruta": f"{sysroot.RECORDING_FILE}: {space}.{key}",
                            "dato": "free_text"})
    if removed:
        path.write_text(json.dumps(recording, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    return removed


def _second_reading_of_what_is_left(work: pathlib.Path) -> None:
    """The second reading of the files the dump still has, and no other."""
    path = work / sysroot.RECORDING_FILE
    recording = json.loads(path.read_text())
    readings = recording.get(sysroot.SECOND_READING)
    if not isinstance(readings, dict):
        return
    kept = {location: text for location, text in readings.items()
            if (work / location.lstrip("/")).is_file()}
    if kept != readings:
        recording[sysroot.SECOND_READING] = kept
        path.write_text(json.dumps(recording, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


def manifest_paths(copy: pathlib.Path, manifest) -> tuple[list[pathlib.Path], list[pathlib.Path]]:
    """The folders to make and the files to lock in `copy`, from its manifest.

    The manifest comes with the annex, from someone else's report: each path
    has to be one Silux reads (`sysroot.PREFIXES`), without «.», «..» or an
    empty part, and lead to itself inside the copy, with no link on the way.
    One that doesn't refuses the whole dump: a folder made or a file locked
    outside it would be the reader's.
    """
    if not isinstance(manifest, dict):
        raise DumpError("the manifest isn't an object")
    real = os.path.realpath(copy)
    found: dict[str, list[pathlib.Path]] = {}
    for key in (*MANIFEST_FOLDERS, MANIFEST_UNREADABLE):
        entries = manifest.get(key, [])
        if not isinstance(entries, list):
            raise DumpError(f"{key}: not a list")
        found[key] = []
        for entry in entries:
            if (not isinstance(entry, str) or not entry.startswith(sysroot.PREFIXES)
                    or "\x00" in entry
                    or any(part in ("", ".", "..") for part in entry.split("/")[1:])):
                raise DumpError(f"{key}: not a path of the dump: {entry!r}")
            relative = entry.lstrip("/")
            path = copy / relative
            if path.is_symlink() or os.path.realpath(path) != os.path.join(real, relative):
                raise DumpError(f"{key}: a path through a link: {entry}")
            found[key].append(path)
    folders = [path for key in MANIFEST_FOLDERS for path in found[key]]
    return folders, found[MANIFEST_UNREADABLE]


@contextlib.contextmanager
def mounted(folder: pathlib.Path):
    """The dump ready to read: a copy with the unreadable files unreadable."""
    with tempfile.TemporaryDirectory(prefix="silux-equipo-") as tmp:
        copy = pathlib.Path(tmp) / "raiz"
        shutil.copytree(folder, copy, symlinks=True)
        folders, unreadable = manifest_paths(copy, json.loads((copy / MANIFEST).read_text()))
        for empty_dir in folders:
            empty_dir.mkdir(parents=True, exist_ok=True)
        for path in unreadable:
            if path.exists():
                path.chmod(0)
        previous = os.environ.get(sysroot.VARIABLE)
        os.environ[sysroot.VARIABLE] = str(copy)
        sysroot.forget()
        try:
            yield copy
        finally:
            for path in unreadable:
                if path.exists():
                    path.chmod(0o600)
            if previous is None:
                os.environ.pop(sysroot.VARIABLE, None)
            else:
                os.environ[sysroot.VARIABLE] = previous
            sysroot.forget()


def describe(folder: pathlib.Path, snapshot) -> None:
    """What the dump's manifest says it shows: its processor, kernel, cards
    and sources, which the suite checks every mount against."""
    manifest = json.loads((folder / MANIFEST).read_text())
    cpu = snapshot.cpu.types[0].brand if snapshot.cpu.types else None
    manifest.update(cpu=cpu, kernel=snapshot.system.kernel if snapshot.system else None,
                    gpus=[g.name for g in snapshot.gpus], fuentes=sorted(snapshot.capabilities))
    (folder / MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")


def snapshot_of(folder: pathlib.Path):
    """The snapshot the Collector gives reading the dump: the second, one
    counter interval after the first, as the dump took its second reading.
    Back to back, every rate fell short of a valid window and was left out."""
    from silux.collector import Collector

    with mounted(folder):
        collector = Collector()
        try:
            collector.snapshot()
            time.sleep(COUNTER_INTERVAL_S)
            return collector.snapshot()
        finally:
            collector.close()


# -- main -----------------------------------------------------------------------

def _empty_folders(work: pathlib.Path, walked: set[str],
                   clean: "_Anonymizer") -> tuple[list[str], list[str]]:
    """The dump's empty folders: those read and empty, and those only there.

    Git doesn't keep empty folders, and some count: /proc's processes, or a
    /sys/firmware/efi only checked for existence. They're noted and
    recreated when mounting.
    """
    empty = sorted("/" + str(d.relative_to(work)) for d in work.rglob("*")
                   if d.is_dir() and not d.is_symlink() and not any(d.iterdir()))
    read = {clean.renamed_path(path) for path in walked}
    return [path for path in empty if path in read], [path for path in empty if path not in read]


def dump(name: str, base: pathlib.Path,
           own: dict[str, str] | None = None) -> pathlib.Path:
    target = base / name
    if target.exists():
        raise SystemExit(f"ya existe {target}: bórralo antes para volcar otra vez")

    # First, before anything wakes it: how each card is.
    sleeping = _SleepingCards()
    read_paths, listed, checked, recording, mounts = _collect(sleeping)
    block_files, block_folders = _block_extras()
    read_paths |= (_alternatives(read_paths) | sleeping.power_files() | _gpu_extras()
                   | _partition_starts(read_paths | checked) | block_files
                   | _cpufreq_extras() | _usb_root_extras() | _hid_extras()
                   | _memory_record() | _not_shown_yet())
    read_paths = _to_copy(read_paths, sleeping)
    checked = {c for c in checked if not sleeping.forbidden(c) and not never_copied(c)}
    with tempfile.TemporaryDirectory(prefix="silux-volcado-") as tmp:
        work = pathlib.Path(tmp) / name
        work.mkdir()
        copy = _Copy(work)
        for path in sorted(listed | block_folders):
            copy.directory(path)
        for path in sorted(read_paths):
            copy.copy_file(path)
        for path in sorted(checked - read_paths - listed):
            # An `exists()` or `is_dir()` that said yes: let it keep saying so.
            if os.path.lexists(sysroot.path(path)):
                (copy.directory(path) if os.path.isdir(sysroot.path(path))
                 else copy.copy_file(path))

        # The counters again, an interval later: usage, rates and rests come
        # from the difference, and one reading has none.
        recording[sysroot.SECOND_READING] = copy.second_reading(COUNTER_INTERVAL_S)

        clean = _Anonymizer(work, recording, mounts)
        dropped = clean.drop_serial_interfaces()
        clean.drop_absent_traffic()
        clean.clean_contents()
        utc_time_zone(work)
        clean.cover_port_links()
        clean.rename_interfaces()
        (work / sysroot.RECORDING_FILE).write_text(
            json.dumps(clean.clean_recording(), ensure_ascii=False, indent=1, sort_keys=True)
            + "\n")
        # Of what was left out (the interfaces in series), nothing goes.
        _second_reading_of_what_is_left(work)

        # «vacios» were read and are empty; «sin_leer» are there, but what
        # they hold wasn't recorded.
        read_empty, unread_empty = _empty_folders(work, copy.walked, clean)
        cut = [{"ruta": clean._replace_text(path), "van": kept}
               for path, kept in sorted(copy.cut.items())]
        (work / MANIFEST).write_text(json.dumps({
            "herramienta": 1,
            "vacios": read_empty,
            "sin_leer": unread_empty,
            "ilegibles": sorted(clean._replace_text(c) for c in copy.unreadable),
            # How each card was before anything was read, by its slot.
            "energia_de_las_graficas": sleeping.states,
            # The cards the system handed to a virtual machine.
            "de_una_maquina_virtual": sleeping.passed_through,
            "sin_grabar": [*NOT_RECORDED] + sleeping.not_recorded() + ([f"{dropped} interfaces de red en serie (de Docker o de "
                  "Proxmox): queda una de cada"] if dropped else []),
            **({"recortados": cut} if cut else {}),
        }, ensure_ascii=False, indent=1) + "\n")

        # What wasn't covered goes, file by file, and the annex says so: a
        # dump missing a file is still a dump, and with nothing written there
        # would be no annex at all.
        def findings():
            return found_in(work, clean.secrets, clean.raw_secrets, own)

        # The files first; the second reading of a file that went goes with it,
        # unsaid; then what is still found in the two JSON files.
        found = findings()
        removed = _without_found(work, [f for f in found if f[0] not in (
            sysroot.RECORDING_FILE, MANIFEST)])
        _second_reading_of_what_is_left(work)
        removed += _without_found(work, findings())
        clean.renumber_addresses()
        snapshot = snapshot_of(work)
        left = _what_anonymize_would_cover(snapshot)
        if dropped := _without_free_texts(work, left):
            removed += dropped
            snapshot = snapshot_of(work)
            left = _what_anonymize_would_cover(snapshot)
        if removed:
            manifest = json.loads((work / MANIFEST).read_text())
            manifest["quitados"] = removed
            (work / MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")
        if left:
            raise Refusal(left, _where_in_dump(work, snapshot, left))
        if findings := check(work, clean.secrets, clean.raw_secrets, own):
            raise SystemExit("El volcado delata a esta máquina; no se escribe nada:\n  "
                             + "\n  ".join(findings[:20]))

        describe(work, snapshot)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(work, target, symlinks=True)
    return target


# What `anonymize` replaces though it identifies nobody: the loopback and an
# all-zero MAC. That it changes them doesn't mean the dump left them.
HARMLESS = {"127.0.0.1", "::1", "00:00:00:00:00:00", None, ()}
ALREADY_SUBSTITUTED = re.compile(re.escape(privacidad.MOUNT).replace(r"\{\}", r"\d+"))


def _unnumbered(disks):
    """The disks with already replaced mounts, without their number.

    `anonymize` numbers by disk order, and so does the dump since M7, but
    the dump goes on with the other mounts by `/proc/mounts`' order, and a
    dump of a dump renumbers: a `/media/unidad3` becoming `/media/unidad1`
    isn't a datum left to cover.
    """
    return tuple(
        dataclasses.replace(d, partitions=tuple(
            dataclasses.replace(p, mountpoint=privacidad.MOUNT.format(""))
            if p.mountpoint and ALREADY_SUBSTITUTED.fullmatch(p.mountpoint) else p
            for p in d.partitions))
        for d in disks)


def _differences(before, after, path: str) -> list[str]:
    """Where two values differ, as field paths («gpus[1].unique_id»): what
    the refusal says, without the value, which is what it protects."""
    if before == after:
        return []
    if (dataclasses.is_dataclass(before) and type(before) is type(after)):
        return [d for field in dataclasses.fields(before)
                for d in _differences(getattr(before, field.name), getattr(after, field.name),
                                      f"{path}.{field.name}")]
    if isinstance(before, tuple) and isinstance(after, tuple) and len(before) == len(after):
        return [d for i, (a, b) in enumerate(zip(before, after))
                for d in _differences(a, b, f"{path}[{i}]")]
    return [path]


def _what_anonymize_would_cover(snapshot) -> list[str]:
    """What `privacidad.anonymize` would change in the dump's snapshot.

    If it changes anything, the dump left a datum that identifies someone.
    Only what anonymize covers by rule without it being anyone's is
    accepted, such as `127.0.0.1`.
    """
    covered = privacidad.anonymize(snapshot)
    left = []
    for field in dataclasses.fields(snapshot):
        before, after = getattr(snapshot, field.name), getattr(covered, field.name)
        if before == after:
            continue
        if field.name == "network":
            for i, j in zip(before, after):
                for sub in dataclasses.fields(i):
                    a, b = getattr(i, sub.name), getattr(j, sub.name)
                    leftovers = [x for x in (a if isinstance(a, tuple) else (a,))
                              if x not in HARMLESS and x not in privacidad.OLD_SUBSTITUTES]
                    if a != b and leftovers:
                        # By position: the name may be what is protected.
                        left.append(f"network[{before.index(i)}].{sub.name}")
            continue
        if field.name == "disks":
            # The numbers may differ (`_unnumbered`): only what differs
            # without the number is left.
            left += _differences(_unnumbered(before), _unnumbered(after), field.name)
            continue
        if (field.name == "system" and before.hostname in privacidad.OLD_SUBSTITUTES
                and dataclasses.replace(before, hostname=after.hostname) == after):
            continue
        left += _differences(before, after, field.name)
    return left
