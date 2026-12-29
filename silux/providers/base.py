"""What every provider shares.

A provider reads one source (CPUID, sysfs, hwmon…) and writes into a
`Draft`, mutable because collecting is; at the end it freezes into an
immutable `Snapshot`, the only thing that leaves the data layer.

Each provider says what it needs to work. When it can't, it doesn't vanish
silently: it leaves a `Note` saying why, which the interface shows instead
of an unexplained gap.
"""

from __future__ import annotations

import dataclasses
import os
import pathlib
import re
import time
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from .. import sysroot
from ..model import (
    Board,
    Clocks,
    CpuInfo,
    CpuType,
    DriverHint,
    Gpu,
    LogicalCpu,
    MemoryArray,
    MemoryModule,
    MemoryTraffic,
    Need,
    Note,
    PiFirmware,
    Platform,
    Power,
    PrivilegedState,
    Sensor,
    Snapshot,
    SupplyAlarm,
    System,
)


def frozen_gpu(raw: dict[str, Any]) -> Gpu:
    """A GPU's draft as the snapshot will hold it. What isn't a field of the
    model (`_is_apu`) stays behind.

    An APU whose driver reads the whole chip's register (`temp_is_the_chips`)
    measures the package, the processor's part too, whatever its hwmon label
    says: amdgpu calls a Raven's «edge», and it isn't the GPU's edge."""
    gpu = Gpu(**{k: v for k, v in raw.items() if k in Gpu.__dataclass_fields__})
    if gpu.temp_is_the_chips and gpu.temp_sensor != "package":
        gpu = dataclasses.replace(gpu, temp_sensor="package")
    return gpu


@dataclass
class Draft:
    """Mutable state during one collection. It never leaves the collector."""

    monotonic_ns: int = field(default_factory=time.monotonic_ns)
    # The sampling interval: a window shorter than half of it gives no rate
    # (`counters.window_s`).
    interval_s: float = 1.0
    sockets: int = 1
    hybrid: bool = False
    types: dict[str, dict[str, Any]] = field(default_factory=dict)
    logical: dict[int, dict[str, Any]] = field(default_factory=dict)
    # Each CPU's package and die, which with its core id say which core it is.
    dies: dict[int, tuple[int, int]] = field(default_factory=dict)
    # Each processor's name, where there are several and they aren't alike.
    brands: tuple[str, ...] = ()
    cpu_extra: dict[str, Any] = field(default_factory=dict)
    board: Board = field(default_factory=Board)
    system: System = field(default_factory=System)
    modules: list[MemoryModule] = field(default_factory=list)
    spd: list = field(default_factory=list)
    memory_array: Optional[MemoryArray] = None
    memory_traffic: Optional[MemoryTraffic] = None
    gpus: list[dict[str, Any]] = field(default_factory=list)
    network: list = field(default_factory=list)
    disks: list = field(default_factory=list)
    batteries: list = field(default_factory=list)
    pci_devices: list = field(default_factory=list)
    platform: Platform = field(default_factory=Platform)
    usb_devices: list = field(default_factory=list)
    usb_display_outputs: list = field(default_factory=list)
    sound_cards: list = field(default_factory=list)
    cameras: list = field(default_factory=list)
    bluetooth: list = field(default_factory=list)
    # PCI address → slot name, from the firmware's table (permissions).
    pci_slot_names: dict = field(default_factory=dict)
    privileged: PrivilegedState = field(default_factory=PrivilegedState)
    sensors: list[Sensor] = field(default_factory=list)
    supply: Optional[SupplyAlarm] = None
    pi_firmware: Optional[PiFirmware] = None
    driver_hints: list[DriverHint] = field(default_factory=list)
    capabilities: set[str] = field(default_factory=set)
    notes: list[Note] = field(default_factory=list)
    # The hwmon files already read in this sample (`read_hwmon_once`).
    hwmon_reads: dict[str, Optional[int]] = field(default_factory=dict)
    # The static data was read while something was asleep and has since woken:
    # a suspended card isn't read in full so as not to wake it, and the rest is
    # fetched once it wakes. The collector checks this after the pass.
    static_stale: bool = False

    # -- writing helpers ----------------------------------------------------

    def type_for(self, key: str) -> dict[str, Any]:
        return self.types.setdefault(key, {"key": key, "label": key, "cpus": []})

    def cpu(self, index: int) -> dict[str, Any]:
        return self.logical.setdefault(index, {"index": index, "core_id": -1, "package_id": 0})

    def gpu(self, index: int) -> dict[str, Any]:
        """Card number N, created the first time it is named.

        Dicts rather than `Gpu`: several providers fill them in turn (the
        kernel first, the graphics APIs after), and rebuilding a frozen
        dataclass at each step would lose fields another one just set.
        """
        while len(self.gpus) <= index:
            self.gpus.append({"index": len(self.gpus)})
        return self.gpus[index]

    def note(self, path: str, need: Need, message: str, hint: str = "",
             what: str = "", detail: str = "", key: str = "", title: str = "") -> None:
        self.notes.append(Note(path=path, need=need, message=message, hint=hint,
                               what=what, detail=detail, key=key, title=title))

    def resolve(self, path: str) -> None:
        """Drop the notes on a value another provider did get.

        Providers don't know each other, but several can reach the same value
        by different routes, and the first may have said it couldn't: on ARM
        the processor's identity showed as missing («CPUID is an x86
        instruction») right under the core's name.
        """
        self.notes = [n for n in self.notes if n.path != path]

    # -- freezing -----------------------------------------------------------

    def freeze(self) -> Snapshot:
        types: list[CpuType] = []
        for raw in self.types.values():
            data = dict(raw)
            data["cpus"] = tuple(sorted(data.get("cpus", ())))
            data["caches"] = tuple(data.get("caches", ()))
            data["features"] = tuple(data.get("features", ()))
            data.setdefault("clocks", Clocks())
            # Drop keys that aren't model fields: a provider writing too much
            # mustn't break the freeze.
            valid = {f for f in CpuType.__dataclass_fields__}
            types.append(CpuType(**{k: v for k, v in data.items() if k in valid}))

        logical = tuple(
            LogicalCpu(**{k: v for k, v in raw.items() if k in LogicalCpu.__dataclass_fields__})
            for _index, raw in sorted(self.logical.items())
        )

        cpu = CpuInfo(
            sockets=self.sockets,
            brands=self.brands,
            hybrid=self.hybrid,
            types=tuple(types),
            logical=logical,
            usage_percent=self.cpu_extra.get("usage_percent"),
            package_temp_c=self.cpu_extra.get("package_temp_c"),
            temp_high_c=self.cpu_extra.get("temp_high_c"),
            temp_critical_c=self.cpu_extra.get("temp_critical_c"),
            temp_high_is_fans=bool(self.cpu_extra.get("temp_high_is_fans")),
            temp_acpi_zones=self.cpu_extra.get("temp_acpi_zones"),
            temp_sheet_high_c=self.cpu_extra.get("temp_sheet_high_c"),
            power=self.cpu_extra.get("power") or Power(),
            load_average=tuple(self.cpu_extra.get("load_average") or ()),
            idle_states=tuple(self.cpu_extra.get("idle_states") or ()),
            thermal_throttle=self.cpu_extra.get("thermal_throttle"),
            platform_profile=self.cpu_extra.get("platform_profile"),
            temp_zones=tuple(self.cpu_extra.get("temp_zones") or ()),
            heat_brake=self.cpu_extra.get("heat_brake"),
        )

        return Snapshot(
            monotonic_ns=self.monotonic_ns,
            cpu=cpu,
            board=self.board,
            system=self.system,
            modules=tuple(self.modules),
            spd=tuple(self.spd),
            memory_array=self.memory_array,
            memory_traffic=self.memory_traffic,
            network=tuple(self.network),
            disks=tuple(self.disks),
            batteries=tuple(self.batteries),
            pci_devices=tuple(self.pci_devices),
            platform=self.platform,
            usb_devices=tuple(self.usb_devices),
            usb_display_outputs=tuple(self.usb_display_outputs),
            sound_cards=tuple(self.sound_cards),
            cameras=tuple(self.cameras),
            bluetooth=tuple(self.bluetooth),
            gpus=tuple(frozen_gpu(raw) for raw in self.gpus),
            privileged=self.privileged,
            sensors=tuple(self.sensors),
            supply=self.supply,
            pi_firmware=self.pi_firmware,
            driver_hints=tuple(self.driver_hints),
            capabilities=frozenset(self.capabilities),
            notes=tuple(self.notes),
        )


class Provider:
    """The base of every provider.

    `static` separates what is read once (identity, topology, caches) from
    what is refreshed every sample (clocks, temperatures, usage).
    """

    name: str = "unnamed"
    provides: str = ""
    static: bool = False

    def available(self) -> bool:
        return True

    def unavailable_reason(self) -> Optional[tuple]:
        """(path, need, message, hint) if it can't be used; None if it can.

        A fifth item, a few words on what is missing, when it is a matter of
        permissions the helper can solve (`Note.what`).
        """
        return None

    def unavailable_reason_for(self, draft) -> Optional[tuple]:
        """The same, for a provider whose reason depends on what the ones
        before it read this sample (`draft`); by default, the above."""
        return self.unavailable_reason()

    def collect(self, draft: Draft) -> None:
        raise NotImplementedError

    def wants_between_samples(self) -> bool:
        """Whether it also reads between samples (`between_samples`). Almost
        none do: each reading wakes the thread."""
        return False

    def between_samples(self) -> None:
        """A reading between samples, for what the hardware reports as an
        instant but is shown as the interval's mean."""


# --------------------------------------------------------------------------
# reading sysfs and procfs, tolerating missing files
# --------------------------------------------------------------------------

# A sysfs value is at most a page; /proc/cpuinfo runs to hundreds of KB.
READ_CHUNK = 64 * 1024


def read_text(path: str) -> Optional[str]:
    """A file's text, stripped, or None if it can't be read. With `os.read`
    and not `open()`: hundreds of small files a sample, and a text file is
    three objects to build and drop for each."""
    try:
        fd = os.open(sysroot.path(path), os.O_RDONLY | os.O_CLOEXEC)
    except (OSError, ValueError):
        return None
    try:
        chunks = []
        while chunk := os.read(fd, READ_CHUNK):
            chunks.append(chunk)
    except OSError:
        return None
    finally:
        os.close(fd)
    return b"".join(chunks).decode("utf-8", errors="replace").strip()


# The first block of each /proc/cpuinfo read, by its path and stat.
_FIRST_CPUINFO: dict[tuple, dict[str, str]] = {}


def first_cpuinfo() -> dict[str, str]:
    """The first processor's block of /proc/cpuinfo, by field name.

    Read once: the file holds a block per thread, and the kernel works out
    each one's MHz on reading; what's asked of it (vendor, family, model,
    flags) doesn't change. Kept by its path and stat, so a dump mounted
    after another is read anew.
    """
    path = sysroot.path("/proc/cpuinfo")
    try:
        stat = os.stat(path)
        key = (str(path), stat.st_dev, stat.st_ino, stat.st_mtime_ns)
    except OSError:
        key = None
    if key is not None and key in _FIRST_CPUINFO:
        return dict(_FIRST_CPUINFO[key])
    fields: dict[str, str] = {}
    for line in (read_text("/proc/cpuinfo") or "").splitlines():
        key_text, sep, value = line.partition(":")
        if not sep:
            if fields:
                break
            continue
        fields.setdefault(key_text.strip(), value.strip())
    if key is not None and fields:
        _FIRST_CPUINFO[key] = fields
    return dict(fields)


def is_suspended(device) -> bool:
    """Whether runtime PM has the device suspended (D3).

    `power/runtime_status` is published by the PM core, not the driver:
    `runtime_status_show` (drivers/base/power/sysfs.c) returns the stored
    state without waking the device. Nearly everything else wakes it: the
    PCIe link since Linux 6.18, hwmon, amdgpu's ioctls, opening the render
    node, NVML. Asking would wake the card and then measure it awake.
    """
    return read_text(f"{device}/power/runtime_status") in ("suspended", "suspending")


def on_its_own(draft: "Draft", path: str, function, *args):
    """One value read on its own: if it fails, the notice is that value's,
    not the whole provider's, which would lose everything else it reads."""
    try:
        return function(*args)
    except Exception as exc:                                  # noqa: BLE001
        from ..i18n import _
        draft.note(path, Need.ERROR, _("prov.crashed").format(nombre=path, error=exc),
                   _("prov.crashed.hint"))
        return None


def is_virtual_machine(draft: "Draft") -> bool:
    """Whether CPUID, read earlier in the sample, says this is a guest."""
    return any(t.get("in_virtual_machine") for t in draft.types.values())


def several_processors(draft: "Draft") -> bool:
    """Whether the machine has more than one, as `CpuInfo.processors` counts
    them: a guest's sockets are the hypervisor's."""
    return draft.sockets > 1 and not is_virtual_machine(draft)


def read_int(path: str) -> Optional[int]:
    raw = read_text(path)
    if raw is None:
        return None
    try:
        return int(raw, 0)
    except ValueError:
        return None


def read_hex(path) -> Optional[int]:
    """A sysfs file holding a number in hexadecimal (a PCI or USB id, a
    class), with or without its 0x; None where it can't be read."""
    raw = read_text(str(path))
    if not raw:
        return None
    try:
        return int(raw, 16)
    except ValueError:
        return None


def read_hwmon_once(reads: Optional[dict[str, Optional[int]]], path: str) -> Optional[int]:
    """A hwmon file, read once per sample when given the sample's `reads`.

    The graphics page and the sensor tree show the same GPU power from the
    same file, and a card's reading moves from one millisecond to the next:
    read twice, one report said 15 W and 32 W. Keyed by `hwmonN/file`, the
    same whether reached through /sys/class/hwmon or the device.
    """
    if reads is None:
        return read_int(path)
    key = "/".join(pathlib.PurePath(path).parts[-2:])
    if key not in reads:
        reads[key] = read_int(path)
    return reads[key]


def set_hwmon_once(reads: Optional[dict[str, Optional[int]]], path: str, value: int) -> None:
    """What the rest of the sample reads from a hwmon file instead of the
    file: a Radeon's power over the interval (`GpuState._amd_power`), which
    the sensor tree then shows as the graphics page does."""
    if reads is not None:
        reads["/".join(pathlib.PurePath(path).parts[-2:])] = value


# hwmon channels a driver publishes without a label, named as its source
# says: radeon's `freq1` is the engine clock and `in0` the core's VDDC
# (`radeon_hwmon_show_sclk` and `_vddc` in radeon_pm.c, Linux 6.18); i915's
# one voltage, `in0`, is the graphics core's, read from the GT's status
# register (`hwm_in_read` reads GEN12_RPSTAT1 in i915_hwmon.c, Linux 7.3).
# Given amdgpu's names, which the rest already knows.
UNLABELLED_CHANNELS = {"radeon": {"freq1": "sclk", "in0": "vddgfx"},
                       "i915": {"in0": "vddgfx"}}


def hwmon_label(path: pathlib.Path, chip: str) -> Optional[str]:
    """A hwmon channel's label: its `_label` file, or what its driver's
    source calls a channel it publishes without one."""
    suffix = "_average" if path.name.endswith("_average") else "_input"
    label = read_text(str(path).replace(suffix, "_label"))
    if label is None:
        label = UNLABELLED_CHANNELS.get(chip, {}).get(path.name[:-len(suffix)])
    return label


def voltages_left_at_zero(hwmon: pathlib.Path, reads: Optional[dict] = None) -> bool:
    """Whether a GPU's hwmon gives every voltage as 0 with its clock running:
    a field the driver fills with 0, not a reading (Strix Point's in Linux
    6.18, `smu_v14_0_0_ppt.c`). A core really at rest has no clock either."""
    voltages = [read_hwmon_once(reads, str(path)) for path in sorted(hwmon.glob("in*_input"))]
    clock = read_hwmon_once(reads, str(hwmon / "freq1_input"))
    return bool(voltages) and all(v == 0 for v in voltages) and bool(clock)


def ata_port(device: pathlib.Path) -> Optional[pathlib.Path]:
    """The `ataN` folder of the port a disk's device hangs from, or None."""
    try:
        real = device.resolve()
    except OSError:
        return None
    return next((p for p in (real, *real.parents) if re.fullmatch(r"ata\d+", p.name)), None)


def ata_identify(port: pathlib.Path) -> Optional[list[int]]:
    """The disk's ATA IDENTIFY, as the kernel publishes it in hex words,
    readable by anyone."""
    for path in sorted(port.glob("link*/dev*/ata_device/dev*/id")):
        try:
            words = [int(p, 16) for p in (read_text(str(path)) or "").split()]
        except ValueError:
            continue
        if len(words) >= 78:
            return words
    return None


def ata_identity(device: pathlib.Path) -> tuple[Optional[str], Optional[str]]:
    """A SATA disk's whole model and firmware, from its IDENTIFY.

    sysfs has the SCSI ones, cut to 16 and 4 characters («KINGSTON
    SA400S3», «B1E1» of «SBFKB1E1»). smartmontools' patterns need the whole
    model, and the firmware tells a model's controllers apart. The firmware
    is words 23 to 26 and the model 27 to 46, two characters each.
    """
    port = ata_port(device)
    words = ata_identify(port) if port is not None else None
    if words is None:
        return None, None

    def text(first: int, last: int) -> Optional[str]:
        raw = b"".join(w.to_bytes(2, "big") for w in words[first:last])
        return " ".join(raw.decode("ascii", "replace").replace("\x00", " ").split()) or None

    return text(27, 47), text(23, 27)


def parse_cpu_list(raw: Optional[str]) -> tuple[int, ...]:
    """"0-3,8,10-11" → (0, 1, 2, 3, 8, 10, 11)."""
    if not raw:
        return ()
    out: list[int] = []
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" in chunk:
            start, _sep, end = chunk.partition("-")
            try:
                out.extend(range(int(start), int(end) + 1))
            except ValueError:
                continue
        else:
            try:
                out.append(int(chunk))
            except ValueError:
                continue
    return tuple(out)


def parse_size(raw: Optional[str]) -> Optional[int]:
    """"32K", "12288K", "8M" → bytes."""
    if not raw:
        return None
    raw = raw.strip()
    multipliers = {"K": 1024, "M": 1024**2, "G": 1024**3}
    if raw[-1].upper() in multipliers:
        try:
            return int(raw[:-1]) * multipliers[raw[-1].upper()]
        except ValueError:
            return None
    try:
        return int(raw)
    except ValueError:
        return None


def mean(values: Iterable[Optional[float]]) -> Optional[float]:
    real = [v for v in values if v is not None]
    return sum(real) / len(real) if real else None
