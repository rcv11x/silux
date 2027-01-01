"""The data model: typed values, never already formatted text.

Everything here is immutable. A `Snapshot` is a complete photo of the
system at one instant; the interface compares two consecutive snapshots to
know what to repaint, and the JSON exporter serializes one with no extra
work.

Field names carry their unit (`freq_hz`, `size_bytes`, `temp_c`) so there's
no doubt what each holds.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, fields, is_dataclass, replace
from enum import Enum
from typing import Any, Optional

from . import harmless_errors, thermal
from .edid import Edid, VideoMode  # noqa: F401  (re-exported by the model)
from .spd import SpdInfo, Timings  # noqa: F401  (re-exported by the model)

# A field's metadata for what only the report writes: what the driver
# answered to each call, not data for other programs (`to_jsonable`).
REPORT_ONLY = {"report_only": True}
# A field's metadata for what only the window uses: neither the JSON nor the
# report writes it (a file's path on this machine, to paint it). An idle
# clock's last figure is also the terminal's: it is looked at live too.
WINDOW_ONLY = {"window_only": True}
# A field's metadata for what only some platforms have (a device tree, a MIDR):
# the JSON carries it where it is, and says nothing of it elsewhere.
WHERE_THERE_IS = {"where_there_is": True}


class Need(str, Enum):
    """Why a datum is missing. What the interface shows the user."""

    ROOT = "root"            # privileges must be elevated
    DATABASE = "database"    # the hardware isn't in the database
    HARDWARE = "hardware"    # this machine just doesn't expose it
    DRIVER = "driver"        # a kernel module would have to be loaded
    PLATFORM = "platform"    # doesn't apply to this architecture
    ERROR = "error"          # failed to read; that is our own failure
    KERNEL = "kernel"        # this machine's kernel predates the datum
    PACKAGE = "package"      # a package of the system is not installed (system_deps)


@dataclass(frozen=True, slots=True)
class Note:
    """Explains why one specific datum is missing, with its reason."""

    path: str          # e.g. "cpu.voltage_v"
    need: Need
    message: str
    hint: str = ""     # what the user can do about it
    # What's missing, in three words: «Disk health». The provider sets it on
    # the notes the privileged helper can resolve, and it lets them be listed
    # together without deducing anything from the path.
    what: str = ""
    # It needs permissions and the installed helper is from another version:
    # what fixes it is updating the helper, not giving permissions.
    helper_outdated: bool = False
    # Where it was looked for (a path, a driver's register, a PMU): for the
    # report, never on screen, where a message is said in plain words.
    detail: str = ""
    # The key of its message: what decides on a note looks at this, never at
    # the message, which is in the interface's language.
    key: str = ""
    # Its own heading, when the one of its kind doesn't say it: a card asleep
    # isn't one «this machine doesn't expose».
    title: str = ""


@dataclass(frozen=True, slots=True)
class Failure:
    """A failure of Silux's own code, with its traceback, for the report."""

    where: str         # the provider, or the provider and the step
    error: str         # «KeyError: 'temp1'»
    trace: str
    count: int = 1     # the same failure again only counts


@dataclass(frozen=True, slots=True)
class UpdateCheck:
    """The window's looking for a new version, for the report: the window
    knows it, the collector doesn't."""

    at_start: bool                     # whether it looks on opening
    runs: str                          # "appimage" | "readonly" | "source" | "trial"
    at_s: Optional[float] = None       # when it last looked; None if not yet
    # "newer", "current", "ahead" (this copy is newer than any published),
    # "none" (nothing published) or "error"
    found: Optional[str] = None
    version: Optional[str] = None      # the newest one published, as its tag says
    code: Optional[str] = None         # `UpdateError.code`, when it failed
    detail: Optional[str] = None       # what the exception said: the report's
    reset_at_s: Optional[float] = None
    status: Optional[int] = None


# --------------------------------------------------------------------------
# CPU
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Cache:
    level: int
    kind: str                       # "data" | "instruction" | "unified"
    size_bytes: int
    ways: Optional[int] = None
    line_bytes: Optional[int] = None
    sets: Optional[int] = None
    instances: int = 1              # how many there are for this core type
    # Logical CPUs sharing each instance; None where the kernel's sharing
    # can't be (an L1 or L2 across core types), and then no instance_cpus.
    shared_by: Optional[int] = 1
    # Which logical CPUs share each instance. It lets the hierarchy map be
    # drawn: without it only how many is known, not which.
    instance_cpus: tuple[tuple[int, ...], ...] = ()

    @property
    def total_bytes(self) -> int:
        return self.size_bytes * self.instances


# AMD's compute chiplet carries at most 32 MiB of L3 in Zen 3 and Zen 4
# (family 19h) and Zen 5 (1Ah); 3D V-Cache stacks 64 MiB more on it, which
# is how a 5800X3D's 96 MiB is read. A larger instance is the stacked one.
# Only the families known: a later one may bring more L3 of its own.
AMD_CHIPLET_L3_MAX = 32 * 1024 * 1024
AMD_FAMILIES_WITH_VCACHE = frozenset({0x19, 0x1A})


def stacked_l3(cpu_type) -> Optional[tuple[Cache, ...]]:
    """The L3 instances with 3D V-Cache on them, read from their size, every
    one of the type's and not only the first CPU's: empty on a processor
    that could have it and doesn't, None where it can't be told (not an
    AMD of a known family, a guest whose caches are the hypervisor's, or no
    L3 read)."""
    if (cpu_type.vendor != "AMD" or cpu_type.in_virtual_machine
            or cpu_type.disp_family not in AMD_FAMILIES_WITH_VCACHE):
        return None
    l3 = [cache for cache in cpu_type.caches if cache.level == 3]
    if not l3:
        return None
    return tuple(cache for cache in l3 if cache.size_bytes > AMD_CHIPLET_L3_MAX)


@dataclass(frozen=True, slots=True)
class Clocks:
    current_hz: Optional[int] = None      # mean of this type's working cores
    # Every thread of this type idle (`LogicalCpu.clock_at_rest`): no
    # current clock, and none is made up.
    at_rest: bool = False
    # The last mean there was, only while `at_rest`; None before any. Not in
    # the JSON (`LogicalCpu.last_clock_hz`).
    last_hz: Optional[int] = field(default=None, metadata=WINDOW_ONLY)
    min_hz: Optional[int] = None
    max_hz: Optional[int] = None          # the effective ceiling the kernel applies
    # When the type's CPUs don't share one ceiling (favoured cores: Turbo
    # Boost Max 3.0, AMD's preferred cores), the CPUs that reach `max_hz`
    # and the ceiling of the rest.
    favoured_cpus: tuple[int, ...] = ()
    others_max_hz: Optional[int] = None
    base_hz: Optional[int] = None
    # Where the base came from when it says so on screen: "cppc", the
    # firmware's nominal performance.
    base_from: Optional[str] = None
    # The base at the TDP the machine is configured to now (intel_pstate's
    # `base_frequency`, HWP's guaranteed performance). A laptop whose maker
    # sets a lower TDP gets a lower base than the specification's.
    base_configured_hz: Optional[int] = None
    max_turbo_hz: Optional[int] = None    # the silicon's ceiling, per CPUID 0x16
    # The maker's base and boost from its table, only where the firmware's
    # base isn't the maker's: set by hand in the BIOS.
    factory_base_hz: Optional[int] = None
    factory_boost_hz: Optional[int] = None
    bus_hz: Optional[int] = None          # BCLK / reference clock
    turbo_enabled: Optional[bool] = None
    # Whether the part has a turbo at all («cpb» on AMD, «ida» on Intel). Some
    # parts have none, and «Turbo: —» read as something unread.
    turbo_supported: Optional[bool] = None
    driver: Optional[str] = None
    governor: Optional[str] = None
    energy_preference: Optional[str] = None    # EPP: towards performance or towards saving
    # Where current_hz comes from: "cpufreq", or without a frequency driver
    # "cpuinfo" (/proc/cpuinfo) or "msr" (the processor's P-state).
    current_from: Optional[str] = None
    # Where the firmware measures it (a Raspberry Pi's): what it really runs
    # at. And the one the kernel gives, only where it is another: then the
    # measured one is `current_hz` too.
    measured_hz: Optional[int] = field(default=None, metadata=WHERE_THERE_IS)
    asked_hz: Optional[int] = field(default=None, metadata=WHERE_THERE_IS)

    def _mult(self, hz: Optional[int]) -> Optional[float]:
        if not hz or not self.bus_hz:
            return None
        return round(hz / self.bus_hz, 1)

    @property
    def multiplier(self) -> Optional[float]:
        return self._mult(self.current_hz)

    @property
    def base_multiplier(self) -> Optional[float]:
        return self._mult(self.base_hz)

    @property
    def min_multiplier(self) -> Optional[float]:
        return self._mult(self.min_hz)

    @property
    def max_multiplier(self) -> Optional[float]:
        return self._mult(self.max_hz)

    @property
    def max_turbo_multiplier(self) -> Optional[float]:
        return self._mult(self.max_turbo_hz)

    @property
    def turbo_headroom_hz(self) -> Optional[int]:
        """How much frequency the current ceiling leaves unused against the silicon's.

        Without turbo the silicon's ceiling is its base: a Core 2 Duo T5550
        held at 1.00 GHz by its policies (TLP, cpupower), with 1.83 GHz in
        hardware, said nothing. Only when it is known to have none: with
        turbo unknown, the base is no ceiling. And the base is the name's,
        which rounds: a Core 2 Duo E7400 is «@ 2.80GHz» and its top state
        2 793 MHz. Within 1 % of it, nothing is held back."""
        if self.max_turbo_hz:
            silicon, rounding = self.max_turbo_hz, 0
        elif self.turbo_supported is False and self.base_hz:
            silicon, rounding = self.base_hz, self.base_hz // 100
        else:
            return None
        if self.max_hz and silicon - self.max_hz > rounding:
            return silicon - self.max_hz
        return None


@dataclass(frozen=True, slots=True)
class ProcessorPower:
    """One processor's power and limits, on a machine with several."""

    number: int                                # «Processor 1»
    package_w: Optional[float] = None
    core_w: Optional[float] = None
    dram_w: Optional[float] = None
    limit_long_w: Optional[float] = None
    limit_short_w: Optional[float] = None
    limit_long_unlimited: bool = False
    limit_short_unlimited: bool = False


@dataclass(frozen=True, slots=True)
class Power:
    """The package's power, broken down, with the hardware's limits.

    A single number leaves the user not knowing whether it's fine. The
    breakdown by domain and the limit the processor itself declares turn
    "7 W" into "7 of 65 W, and nearly all of it the cores".
    """

    package_w: Optional[float] = None
    core_w: Optional[float] = None
    uncore_w: Optional[float] = None
    # The same plane when the processor carries a GPU: on Intel's client
    # parts the kernel's «uncore» (PP1) is the integrated GPU's.
    graphics_w: Optional[float] = None
    dram_w: Optional[float] = None
    limit_long_w: Optional[float] = None       # PL1: the sustained one, usually the TDP
    limit_short_w: Optional[float] = None      # PL2: the peak for a few seconds
    # The time window each one is averaged over (Intel's tau for PL1): how
    # long the package can stay above PL1 before PL1 holds it back.
    window_long_s: Optional[float] = None
    window_short_s: Optional[float] = None
    # The higher of the two copies of each limit (MSR and MMIO) when they
    # differ: the processor enforces the lower one, the one above.
    limit_long_other_w: Optional[float] = None
    limit_short_other_w: Optional[float] = None
    # The firmware left the limit at the most its register holds, its way of
    # setting none: no watts, and nothing held back there.
    limit_long_unlimited: bool = False
    limit_short_unlimited: bool = False
    # The TDP the processor declares: fam15h_power publishes it as its
    # power «crit», which turbo runs above for a while. A figure, no alarm.
    tdp_w: Optional[float] = None
    # Each processor's own, where there are several: the watts above are all
    # of them added up, and the limits are one's.
    processors: tuple[ProcessorPower, ...] = field(default=(), metadata=WHERE_THERE_IS)

    @property
    def sustained_limit_w(self) -> Optional[float]:
        """What the watts are measured against: the limit, or every
        processor's added up. None if one's isn't known."""
        if not self.processors:
            return self.limit_long_w
        limits = [processor.limit_long_w for processor in self.processors]
        return sum(limits) if all(limits) else None

    @property
    def load_percent(self) -> Optional[float]:
        """What fraction of the sustained limit is in use."""
        limit = self.sustained_limit_w
        if self.package_w is None or not limit:
            return None
        return round(100.0 * self.package_w / limit, 1)


@dataclass(frozen=True, slots=True)
class LogicalCpu:
    """A logical CPU: a thread, as the kernel sees it."""

    index: int
    core_id: int
    package_id: int
    type_key: str = "general"
    freq_hz: Optional[int] = None
    # True when the thread is idle and the kernel gave its driver's fill-in
    # (`sysfs_cpu.rest_fill_in_khz`: the policy's floor, or a fixed governor's
    # request) instead of a measurement: `freq_hz` is then None.
    clock_at_rest: bool = False
    # The last clock measured on it since Silux opened, only while it is at
    # rest; None before any. Shown in grey where the figure was, and kept out
    # of the JSON, where a program would take it for a reading of now.
    last_clock_hz: Optional[int] = field(default=None, metadata=WINDOW_ONLY)
    temp_c: Optional[float] = None
    usage_percent: Optional[float] = None
    # How well this core came out of the wafer, on ACPI CPPC's performance
    # scale. Not a frequency and can't be turned into one: a relative grade
    # among this part's cores. See `providers/cppc.py`.
    quality: Optional[int] = None


# AMD's Zen generation by family and model ranges, as the kernel sets
# X86_FEATURE_ZEN1…ZEN6 in `bsp_init_amd` (arch/x86/kernel/cpu/amd.c, Linux
# 7.3), copied as is. A model outside them has no generation here.
AMD_ZEN_GENERATIONS: dict[int, tuple[tuple[int, int, int], ...]] = {
    0x17: ((0x00, 0x2F, 1), (0x50, 0x5F, 1),
           (0x30, 0x4F, 2), (0x60, 0x7F, 2), (0x90, 0x91, 2), (0xA0, 0xAF, 2)),
    0x19: ((0x00, 0x0F, 3), (0x20, 0x5F, 3),
           (0x10, 0x1F, 4), (0x60, 0xAF, 4)),
    0x1A: ((0x00, 0x2F, 5), (0x40, 0x4F, 5), (0x60, 0x7F, 5), (0xD0, 0xD7, 5),
           (0x50, 0x5F, 6), (0x80, 0xAF, 6), (0xC0, 0xCF, 6), (0xD8, 0xEF, 6)),
}


@dataclass(frozen=True, slots=True)
class CpuType:
    """A core type. A homogeneous CPU has one; a hybrid, two.

    Modelling it as a list from the start is deliberate: changing it later
    means rewriting the whole model and the whole interface.
    """

    key: str                    # "general" | "performance" | "efficiency" | "low_power"
    label: str                  # `render` decides it; this is only an identifier
    vendor: str = ""            # "Intel", "AMD"…
    vendor_id: str = ""         # "GenuineIntel"
    brand: str = ""             # CPUID's raw brand string
    codename: Optional[str] = None
    # When its maker launched this exact model: «2022-04», or «2016-Q3» where
    # only the quarter is published. None where the maker doesn't say, or
    # Silux doesn't have its page.
    launched: Optional[str] = None
    technology: Optional[str] = None
    socket: Optional[str] = None
    architecture: str = ""
    # x86-64-v1 to v4: the group of instructions a distribution's packages
    # can ask for (`features.x86_64_level`). None on another architecture.
    x86_64_level: Optional[int] = None

    # CPUID splits family and model into a base and an extended field, for
    # historical reasons: when the base field's four bits ran out, the
    # extended ones were added and both must be recombined. The "disp" fields
    # are already the sum, which is what the maker publishes in its
    # datasheet; the others are the raw bits, only useful for debugging.
    # `signature` is leaf 1's whole EAX register.
    family: Optional[int] = None
    model: Optional[int] = None
    stepping: Optional[int] = None
    disp_family: Optional[int] = None
    disp_model: Optional[int] = None
    signature: Optional[int] = None
    # The same for a processor without CPUID: the whole MIDR_EL1 register.
    # With it, the family, the model and the rest of CPUID's don't exist here.
    midr: Optional[int] = field(default=None, metadata=WHERE_THERE_IS)
    # Each one there is with its CPUs, where cores of one design are of
    # several revisions: then `midr` is the first CPU's, and the brand names
    # none.
    midrs: tuple[tuple[int, tuple[int, ...]], ...] = field(default=(), metadata=WHERE_THERE_IS)
    # How many bits the system has left for physical addresses: memory
    # encryption, turned on in the BIOS, takes some. What they reach isn't
    # the memory its machine takes. None in a virtual machine.
    physical_address_bits: Optional[int] = None

    # "VT-x", "AMD-V" or nothing: what CPUID declares. Whether it can be
    # used is `Platform.virtualization`.
    virtualization: Optional[str] = None
    in_virtual_machine: bool = False
    hypervisor: Optional[str] = None           # "VMware", "KVM"…: who's underneath

    cores: int = 0
    threads: int = 0
    cpus: tuple[int, ...] = ()
    smt: bool = False

    caches: tuple[Cache, ...] = ()
    features: tuple[str, ...] = ()
    clocks: Clocks = field(default_factory=Clocks)

    temp_c: Optional[float] = None
    voltage_v: Optional[float] = None
    # Each processor's, in order, where there are several: `voltage_v` is the
    # one CPU 0 is in.
    voltages_v: tuple[Optional[float], ...] = field(default=(), metadata=WHERE_THERE_IS)
    # Not the cores' but the whole chip's, where only that is given: a
    # Raspberry Pi's firmware.
    chip_voltage_v: Optional[float] = field(default=None, metadata=WHERE_THERE_IS)
    microcode: Optional[str] = None
    # The kernel knows a newer microcode for this processor than the one
    # loaded. False says nothing: its list has only Intel's.
    microcode_old: bool = False

    @property
    def zen_generation(self) -> Optional[int]:
        """An AMD's Zen generation (`AMD_ZEN_GENERATIONS`), or None."""
        if self.vendor_id != "AuthenticAMD" or self.disp_model is None:
            return None
        for low, high, generation in AMD_ZEN_GENERATIONS.get(self.disp_family or -1, ()):
            if low <= self.disp_model <= high:
                return generation
        return None

    def cache_at(self, level: int, kind: str | None = None) -> Optional[Cache]:
        for c in self.caches:
            if c.level == level and (kind is None or c.kind == kind):
                return c
        return None


@dataclass(frozen=True, slots=True)
class IdleState:
    """How much of the last interval the threads spent in an idle state.

    A datum that comes from subtracting two readings, like usage. `percent`
    is all threads' mean; `low` and `high`, the least and the most. The names
    are the kernel's («C1», «C2», «C6», «C10»): they change between makers
    and aren't translated.
    """

    name: str
    description: Optional[str] = None        # "ACPI FFH MWAIT 0x0"
    percent: float = 0.0
    low: float = 0.0
    high: float = 0.0


@dataclass(frozen=True, slots=True)
class ThermalThrottle:
    """Since boot, how many times and for how long the processor slowed down
    for temperature: the package as a whole, and its cores added up."""

    package_count: int = 0
    package_ms: int = 0
    core_count: int = 0
    core_ms: int = 0


@dataclass(frozen=True, slots=True)
class HeatBrake:
    """Whether the kernel is lowering the processor's clock because of the
    heat, where the board leaves that to it."""

    now: bool
    seen: bool                         # in any reading since Silux was opened


@dataclass(frozen=True, slots=True)
class CpuInfo:
    sockets: int = 1
    # Each processor's name, only where there are several and they differ.
    brands: tuple[str, ...] = field(default=(), metadata=WHERE_THERE_IS)
    hybrid: bool = False
    types: tuple[CpuType, ...] = ()
    logical: tuple[LogicalCpu, ...] = ()
    usage_percent: Optional[float] = None
    package_temp_c: Optional[float] = None
    # The limits its sensor declares for `temperature_c`, or None.
    temp_high_c: Optional[float] = None
    temp_critical_c: Optional[float] = None
    # Whether that high one is where the firmware asks for every fan
    # (coretemp's, `thermal.max_is_fan_point`), not a limit: the processor's
    # is the critical one.
    temp_high_is_fans: bool = False
    # How many of the firmware's ACPI zones `temperature_c` was taken from,
    # the hottest of them, where no sensor of the processor's own reads
    # (`hwmon.CPU_CHIPS`'s last resort); None when its own sensor gives it.
    temp_acpi_zones: Optional[int] = None
    # The maximum on the maker's sheet (AMD's Tjmax on amd.com), only where
    # the sensor declares none and the sheet's figure is comparable with it.
    temp_sheet_high_c: Optional[float] = None
    power: Power = field(default_factory=Power)
    load_average: tuple[float, ...] = ()       # 1, 5 and 15 minutes
    idle_states: tuple[IdleState, ...] = ()
    thermal_throttle: Optional[ThermalThrottle] = None     # Intel only
    # The firmware's power profile as the kernel's platform_profile says it
    # ("low-power", "balanced", "performance"…), where the machine has one.
    platform_profile: Optional[str] = None
    # The board's thermal zones `temperature_c` comes from, the hottest of
    # them, as its device tree names them («cpu-thermal»). Then the limits
    # above are from where the kernel slows the processor down and where it
    # turns the machine off.
    temp_zones: tuple[str, ...] = field(default=(), metadata=WHERE_THERE_IS)
    heat_brake: Optional[HeatBrake] = field(default=None, metadata=WHERE_THERE_IS)

    @property
    def in_virtual_machine(self) -> bool:
        """Inside a virtual machine: CPUID's «hypervisor» bit."""
        return any(t.in_virtual_machine for t in self.types)

    @property
    def processors(self) -> int:
        """How many processors there are. A virtual machine's sockets are what
        the hypervisor made of one's cores: it has one."""
        return 1 if self.in_virtual_machine else self.sockets

    @property
    def package_power_w(self) -> Optional[float]:
        return self.power.package_w

    @property
    def temperature_c(self) -> Optional[float]:
        """The processor's temperature: the package's if there is one.

        It's the part's hottest point and the one fan control looks at; the
        cores' mean hides the hottest. Without a package sensor, the first
        core type's. Home and the CPU page ask for it here, so they can't
        disagree about the same snapshot.
        """
        if self.package_temp_c is not None:
            return self.package_temp_c
        return self.types[0].temp_c if self.types else None

    @property
    def temp_level(self) -> str:
        """`thermal.level` of `temperature_c`, by its sensor's limits."""
        return thermal.level(self.temperature_c, self.temp_high_c, self.temp_critical_c,
                             self.temp_sheet_high_c)

    @property
    def cores_temp_c(self) -> Optional[float]:
        """The cores' mean, every kind of core weighted by how many it has.

        On a hybrid, the P cores alone read far hotter than the whole
        processor: the E cores run cooler.
        """
        measured = [(t.temp_c, t.cores) for t in self.types if t.temp_c is not None and t.cores]
        if not measured:
            return None
        return sum(temp * n for temp, n in measured) / sum(n for _temp, n in measured)

    @property
    def total_cores(self) -> int:
        return sum(t.cores for t in self.types)

    @property
    def total_threads(self) -> int:
        return sum(t.threads for t in self.types)


# --------------------------------------------------------------------------
# System
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Memory:
    """How memory is split, as /proc/meminfo tells it.

    There are two legitimate ways to count used memory, best kept apart:

    * `used_bytes` = total − available. `free`'s definition and any system
      monitor's: «how much couldn't be recovered even if it wanted». It
      includes the part of the cache that can't be reclaimed, such as tmpfs
      and shared memory.
    * `apps_bytes` = total − free − buffers − reclaimable cache. It lets a
      bar be drawn whose pieces add up exactly to the total.

    The first always comes out somewhat larger than the second, and it's not
    an error: the difference is exactly the cache the kernel can't give back.
    """

    total_bytes: int = 0
    available_bytes: int = 0
    free_bytes: int = 0
    buffers_bytes: int = 0
    cached_bytes: int = 0
    shared_bytes: int = 0
    reclaimable_bytes: int = 0          # SReclaimable: slab that is given back
    swap_total_bytes: int = 0
    swap_free_bytes: int = 0

    @property
    def used_bytes(self) -> int:
        return max(0, self.total_bytes - self.available_bytes)

    @property
    def cache_bytes(self) -> int:
        """The cache the kernel can give back if someone asks for memory."""
        return max(0, self.cached_bytes + self.reclaimable_bytes - self.shared_bytes)

    @property
    def apps_bytes(self) -> int:
        """What's neither free, nor buffers, nor reclaimable cache."""
        return max(0, self.total_bytes - self.free_bytes
                   - self.buffers_bytes - self.cache_bytes)

    @property
    def used_percent(self) -> float:
        return round(100.0 * self.used_bytes / self.total_bytes, 1) if self.total_bytes else 0.0

    @property
    def swap_used_bytes(self) -> int:
        return max(0, self.swap_total_bytes - self.swap_free_bytes)

    @property
    def swap_used_percent(self) -> float:
        if not self.swap_total_bytes:
            return 0.0
        return round(100.0 * self.swap_used_bytes / self.swap_total_bytes, 1)


@dataclass(frozen=True, slots=True)
class PciDevice:
    """Something on the PCI bus worth naming: a graphics card, a disk, a
    network card, a USB, SATA or sound controller.

    `name` is what silux already calls that part on its page (the disk's
    model, the graphics card) when it has one; otherwise `pci.ids`'.
    """

    slot: str                                # "0000:01:00.0"
    kind: str                                # "gpu" | "nvme" | "sata" | "ethernet" | "wifi" | "usb" | "audio"
    name: Optional[str] = None
    vendor: Optional[str] = None
    driver: Optional[str] = None
    # The link with the system, measured as on the Graphics page: the slowest
    # link of the chain up to the root, not what the device's node says.
    # None for what doesn't sit in a slot (USB, SATA, the board's sound).
    link: Optional["PcieLink"] = None
    # It has a link and it isn't read because the device sleeps: reading it
    # would wake it.
    asleep: bool = False
    # What the slot is called on the board, per the firmware's table. Only
    # with permissions, and only if its address matches this device.
    slot_name: Optional[str] = None
    # What the device itself says: with them, what `pci.ids` doesn't have
    # yet gets a name («Intel, audio HD (8086:f0c8)»).
    vendor_id: Optional[int] = None
    device_id: Optional[int] = None
    pci_class: Optional[str] = None          # class and subclass: "0403"
    # A sound controller whose codecs are all HDMI or DisplayPort, as
    # Devices reads them: a graphics card's, wherever it sits (Haswell's
    # integrated one at 00:03.0, apart from its GPU at 00:02.0).
    hdmi_audio: bool = False
    # The PCI device a sound controller depends on, by the kernel's device
    # link: a graphics card's GPU, even at another address (an Arc's).
    supplier: Optional[str] = None

    @property
    def built_in(self) -> Optional[str]:
        """Where an Intel integrated GPU lives when no driver of this system
        describes it (bound to vfio-pci for a virtual machine): it is always
        at 00:02.0, as `Gpu.built_in` decides."""
        if self.kind != "gpu" or self.vendor_id != 0x8086 or not self.slot.endswith(":00:02.0"):
            return None
        return "chipset" if self.device_id in INTEL_CHIPSET_GRAPHICS else "cpu"


@dataclass(frozen=True, slots=True)
class Platform:
    """What the board and its firmware have enabled."""

    iommu_groups: Optional[int] = None       # None: no active IOMMU
    # `pci.virtualization_state` decides it. "active": KVM is loaded
    # (/dev/kvm exists). "present": the processor has it and KVM isn't
    # there. "off": it has it and the kernel can't use it. "guest": a virtual
    # machine, up to its hypervisor. "unsupported": it has none. None: not
    # known.
    virtualization: Optional[str] = None
    virtualization_kind: Optional[str] = None      # "AMD-V" | "VT-x"
    # How many devices have memory mapped above 4 GB. One is enough to say
    # the option is on; zero proves nothing.
    above_4g_devices: int = 0
    sensor_chip: Optional[str] = None        # "it8688"
    audio_codec: Optional[str] = None        # "Realtek ALCS1200A"


@dataclass(frozen=True, slots=True)
class UsbDevice:
    """Something plugged in by USB. No serial number: it's never read."""

    port: str                                # "5-4.1.4": bus 5, port 4, and two hubs
    vendor: Optional[str] = None
    product: Optional[str] = None
    usb_id: Optional[str] = None             # "046d:c54d"
    # What usb.ids calls its ids, for a device that writes no names of its
    # own (and for a dump made before they were kept). Not what it says.
    ids_vendor: Optional[str] = None
    ids_product: Optional[str] = None
    kind: str = "other"                      # see `providers/devices.py`, `_kind`
    speed_mbps: Optional[float] = None       # the negotiated one: 1.5, 12, 480, 5000…
    version: Optional[str] = None            # the one the device declares: "2.00", "3.20"
    # None of its interfaces has a kernel driver bound, and some needs one;
    # None when that isn't known (a dump made before the links were kept).
    without_driver: Optional[bool] = None
    # Every interface is the maker's own class (0xff): a program may drive
    # it without a kernel driver, as libfprint does a fingerprint reader.
    vendor_class_only: bool = False
    # A keyboard or a mouse by its boot protocol, with an interface of
    # another class beside it: a gamepad's own, a serial port. It may be
    # neither, and gets no icon.
    not_only_input: bool = field(default=False, metadata=WINDOW_ONLY)
    # The kernel's Bluetooth driver has it (`btusb`) and no other does: its
    # class is any radio's.
    bluetooth: bool = field(default=False, metadata=WINDOW_ONLY)
    # The kernel's driver for wireless receivers has it: it says it is a
    # keyboard and a mouse, whatever is paired with it.
    receiver: bool = field(default=False, metadata=WINDOW_ONLY)

    @property
    def parent(self) -> Optional[str]:
        """The hub it hangs from, or None if it goes to one of the machine's ports."""
        return self.port.rsplit(".", 1)[0] if "." in self.port else None

    @property
    def is_hub(self) -> bool:
        return self.kind == "hub"

    @property
    def slower_than_capable(self) -> bool:
        """A USB 3 device negotiating at 480 Mb/s or less: usually the cable or
        the port. A USB 2 one at 12 Mb/s is nothing: it does its own thing."""
        try:
            capable = float(self.version or 0) >= 3.0
        except ValueError:
            return False
        return bool(capable and self.speed_mbps and self.speed_mbps < 5000)


@dataclass(frozen=True, slots=True)
class SoundCard:
    name: Optional[str] = None               # the device's, if it's USB
    kind: str = "other"                      # "hdmi" | "board" | "usb" | "virtual" | "other"
    codec: Optional[str] = None              # "Realtek ALCS1200A"
    # The USB card is a camera's microphone: its device also has a video
    # interface. In the USB tree it shows as the camera, not as an audio
    # device, and without this the sound table had one too many.
    camera: bool = False
    # The board's audio controller with no codec behind it: no output and no
    # input («no codecs found»).
    no_codec: bool = False
    # An HDMI card's controller, by its PCI address («0000:03:00.1»): which
    # graphics card's sound it is (`render.sound_graphics`).
    pci_slot: Optional[str] = None


@dataclass(frozen=True, slots=True)
class Camera:
    name: Optional[str] = None
    nodes: int = 1                           # one device creates several /dev/video*
    virtual: bool = False                    # hangs from no bus


@dataclass(frozen=True, slots=True)
class BluetoothAdapter:
    name: str = "hci0"
    product: Optional[str] = None
    bus: Optional[str] = None                # "usb" | "board"
    powered: Optional[bool] = None


@dataclass(frozen=True, slots=True)
class Vulnerability:
    """A processor vulnerability per the running kernel.

    `status` is the kernel's text, untouched: it's what gets pasted into a
    search engine. `state` is what silux takes from it to count and warn.
    """

    name: str                    # "spectre_v2"
    status: str                  # "Mitigation: Retpolines; IBPB: conditional…"
    state: str                   # "unaffected" | "mitigated" | "vulnerable" | "unknown"


# What a zram has to hold for its compression to say something: 1 MiB.
RATIO_MIN_BYTES = 1024 ** 2


@dataclass(frozen=True, slots=True)
class Swap:
    """A swap space. If it's zram, with how it compresses."""

    device: str                              # "/dev/zram0", "/swapfile"
    kind: str                                # "partition" | "file"
    size_bytes: int = 0
    used_bytes: int = 0
    priority: Optional[int] = None
    zram: bool = False
    algorithm: Optional[str] = None          # "zstd"
    original_bytes: Optional[int] = None     # what was stored, before compressing
    compressed_bytes: Optional[int] = None   # what it takes compressed
    # The partition it lives on, below a device-mapper too: an encrypted
    # swap is «/dev/dm-1», and its space is nvme0n1p2's.
    partition: Optional[str] = None

    @property
    def ratio(self) -> Optional[float]:
        """How much what is stored shrinks. With next to nothing in it, none:
        an empty one holds its own header's page, and 4096 bytes of zeros
        that take 64 say «64 to 1» of nothing."""
        if not self.compressed_bytes or (self.original_bytes or 0) < RATIO_MIN_BYTES:
            return None
        return round(self.original_bytes / self.compressed_bytes, 1)


@dataclass(frozen=True, slots=True)
class Boot:
    """What the machine booted with and how long each phase took.

    The firmware's and loader's times are published by the boot managers
    that follow systemd's interface (systemd-boot, Limine) and, when the
    manager doesn't, by the firmware's FPDT table; the kernel's, initrd's
    and userspace's by systemd, with any manager.
    """

    loader: Optional[str] = None             # "Limine 12.10.0"
    entry: Optional[str] = None              # "CachyOS.linux-cachyos"
    firmware_s: Optional[float] = None       # from power-on to the loader
    loader_s: Optional[float] = None         # from the loader to the kernel
    kernel_s: Optional[float] = None         # from the kernel to the initrd (or to systemd)
    initrd_s: Optional[float] = None         # None if it booted without an initrd
    userspace_s: Optional[float] = None      # None while it hasn't finished
    # The kernel command line, parameter by parameter, with what identifies
    # the machine already hidden (privacidad.hide_cmdline_identifiers).
    cmdline: tuple[str, ...] = ()

    @property
    def total_s(self) -> Optional[float]:
        """From power-on: without the firmware and the loader there's no total."""
        if self.firmware_s is None or self.loader_s is None:
            return None
        return round(sum(f for f in (self.firmware_s, self.loader_s, self.kernel_s,
                                     self.initrd_s, self.userspace_s) if f is not None), 1)


@dataclass(frozen=True, slots=True)
class System:
    distribution: Optional[str] = None
    distribution_id: Optional[str] = None
    # The distributions it says it derives from, os-release's ID_LIKE.
    distribution_like: tuple[str, ...] = ()
    version_id: Optional[str] = None
    variant: Optional[str] = None
    # os-release's LOGO=: the name of the icon the system has for its
    # distribution (os-release(5), systemd 258).
    logo: Optional[str] = None
    # Where that icon was found, each variant it has («-dark», «-light»,
    # «-symbolic»), for the window to take the one that shows on its theme.
    # Paths of the system's own artwork: nothing for other programs.
    logo_files: tuple[str, ...] = field(default=(), metadata=WINDOW_ONLY)

    kernel: Optional[str] = None
    kernel_build: Optional[str] = None
    architecture: Optional[str] = None

    hostname: Optional[str] = None
    init: Optional[str] = None
    # The container Silux runs in, as systemd names its manager («docker»,
    # «podman», «lxc», «systemd-nspawn», «container-other»…), or the tool on
    # top («toolbx», «distrobox»); None outside one (`silux.container`). Its
    # distribution is its own; the kernel, hardware and sensors, the host's.
    container: Optional[str] = None
    desktop: Optional[str] = None
    session_type: Optional[str] = None
    shell: Optional[str] = None

    uptime_seconds: float = 0.0
    boot_time: Optional[str] = None

    processes: int = 0
    threads: int = 0
    open_files: int = 0
    # /proc/sys/kernel/tainted, the bit mask; None when it can't be read.
    tainted: Optional[int] = None
    # The modules that tainted it, with their letters from
    # /sys/module/<name>/taint: (("nvidia", "PO"),).
    tainting_modules: tuple[tuple[str, str], ...] = ()

    memory: Memory = field(default_factory=Memory)

    vulnerabilities: tuple[Vulnerability, ...] = ()
    swaps: tuple[Swap, ...] = ()
    boot: Boot = field(default_factory=Boot)

    # The desktop's own version, from its package: «6.8.3».
    desktop_version: Optional[str] = None
    # Installed packages per manager, in the order found: (("pacman", 1838),
    # ("flatpak", 11)).
    packages: tuple[tuple[str, int], ...] = ()
    # The mandatory access control the kernel runs, and its mode:
    # ("selinux", "enforcing"), ("apparmor", None); ("", None) for none and
    # None when unknown.
    access_control: Optional[tuple[str, Optional[str]]] = None
    timezone: Optional[str] = None             # «Europe/Madrid»
    locale: Optional[str] = None               # LANG: «es_ES.UTF-8»
    # Failed systemd units, by name; None when it couldn't be asked.
    failed_units: Optional[tuple[str, ...]] = None
    # The kernel's errors since boot, grouped as (first message, times);
    # None when the journal couldn't be read. All it wrote at that level,
    # what isn't a fault too: `harmless_kernel_errors` says which.
    kernel_errors: Optional[tuple[tuple[str, int], ...]] = None
    # The processor's maker as the kernel names it («AuthenticAMD»): one of
    # those messages is a fault or not depending on it.
    cpu_vendor_id: Optional[str] = field(default=None, metadata=WINDOW_ONLY)
    # Whether this user can read the system's journal; False is said, as no
    # lines from it mean nothing. None when unknown (no journal on disk).
    kernel_journal_readable: Optional[bool] = None

    @property
    def harmless_kernel_errors(self) -> Optional[tuple[tuple[str, int, str], ...]]:
        """Those of `kernel_errors` that aren't a fault, as (message, times,
        reason); None, as there, when the journal couldn't be read."""
        if self.kernel_errors is None:
            return None
        return harmless_errors.split(self.kernel_errors, self.cpu_vendor_id)[1]

    @property
    def fedora_family(self) -> bool:
        """Fedora or one made from it, where RPM Fusion's packages apply."""
        return "fedora" in (self.distribution_id, *self.distribution_like)


# How far a module's running speed may differ from its declared one without
# being a real underclock. It's the JEDEC grade's rounding and nothing else:
# some firmware writes 2666 and some 2667 for the same memory.
#
# 1 % can't confuse two grades: neighbours are at least 133 MT/s apart in
# DDR4 (2400, 2666, 2933) and 400 in DDR5. And it easily absorbs the
# rounding, at most one MT/s.
ROUNDING_MARGIN = 0.01


# SMBIOS type 17 form factors (DSP0134 table 75) of memory that is part of
# the board: Chip, Row of chips and Die. Codes, as the table gives them.
SOLDERED_FORM_FACTORS = (0x05, 0x0B, 0x10)
FORM_FACTOR_SODIMM = 0x0D
# And those of a module that carries its SPD chip whatever its memory, LPDDR
# included (LPCAMM2): CAMM, CUDIMM and CSODIMM (DSP0134 3.7.0, codes 11h to
# 13h, as dmidecode 3.7 decodes them).
MODULE_FORM_FACTORS = (0x11, 0x12, 0x13)


def is_lpddr(memory_type: Optional[str]) -> bool:
    """Whether a memory type is LPDDR, soldered on the board unless it is in
    a CAMM: SMBIOS names LPDDR to LPDDR5 (DSP0134 3.7.0, table 76)."""
    return bool(memory_type) and memory_type.upper().startswith("LPDDR")
# SMBIOS memory type 1Fh, the only one that is not a technology's name: said
# in the interface's language when painting (`render.memory_type`).
LOGICAL_NON_VOLATILE = "logical-non-volatile"


# The fastest JEDEC speed of each desktop memory type (JESD79-3, JESD79-4 and
# JESD79-5C); anything above is a maker's profile. Soldered LPDDR has no
# profiles and is left out.
JEDEC_TOP_MTS = {"DDR3": 2133, "DDR4": 3200, "DDR5": 8800}


def module_numbers(modules, addresses) -> dict[str, int]:
    """Which module («Módulo N», from 1, as the Memory page numbers the
    populated ones) each SPD chip's bus address belongs to.

    The module whose SPD reading came from that address; or else in order,
    slots only, as SPD readings are matched to modules: soldered memory has
    no SPD chip of its own on the bus.
    """
    populated = [m for m in modules if m.populated]
    numbers: dict[str, int] = {}
    for number, module in enumerate(populated, start=1):
        if module.spd is not None and module.spd.address in addresses:
            numbers[module.spd.address] = number
    taken = set(numbers.values())
    rest = [n for n, m in enumerate(populated, start=1) if n not in taken and m.in_a_slot]
    for address, number in zip(sorted(a for a in addresses if a not in numbers), rest):
        numbers[address] = number
    return numbers


@dataclass(frozen=True, slots=True)
class MemoryModule:
    """A memory slot, occupied or not.

    Empty slots show too: knowing two are free is half the reason someone
    opens this tab.
    """

    locator: Optional[str] = None            # "DIMM A1"
    bank: Optional[str] = None               # "P0 CHANNEL A"
    populated: bool = False
    size_bytes: int = 0
    type: Optional[str] = None               # "DDR4"
    # SMBIOS type 17 form factor code: 09h DIMM, 0Dh SODIMM, 0Bh row of chips.
    form_factor: Optional[int] = None
    # SMBIOS type 17 type detail bits that are set (DSP0134 table 77).
    details: tuple[int, ...] = ()
    speed_mts: Optional[int] = None          # what the module can do
    configured_mts: Optional[int] = None     # what it really runs at
    manufacturer: Optional[str] = None
    part_number: Optional[str] = None
    rank: Optional[int] = None
    data_width: Optional[int] = None
    total_width: Optional[int] = None
    voltage_min_mv: Optional[int] = None
    voltage_max_mv: Optional[int] = None
    voltage_configured_mv: Optional[int] = None

    @property
    def in_a_slot(self) -> bool:
        """In a slot and not soldered on the board, which has no SPD chip.

        A form factor of memory that is part of the board settles it, even
        where the place is called «ChannelA-DIMM0». No other one does: some
        laptops declare their soldered memory a SODIMM. Then the name SMBIOS
        gives its place: «…DIMM0», «DIMM_A1», HP's «Bottom-Slot 1» are slots;
        «Controller0-ChannelA» is not. LPDDR's type settles it before its
        place: a Steam Deck declares its soldered LPDDR5 «Other» in «DIMM 0».
        A CAMM, CUDIMM or CSODIMM is a module, LPDDR or not.
        """
        if self.form_factor in SOLDERED_FORM_FACTORS:
            return False
        if self.form_factor in MODULE_FORM_FACTORS:
            return True
        # Its own SPD read says it's in a module: a CAMM the firmware calls
        # «Other».
        if is_lpddr(self.type) and self.spd is None:
            return False
        place = (self.locator or "").lower()
        return "dimm" in place or "slot" in place

    @property
    def soldered_by(self) -> Optional[str]:
        """How it is known to be soldered: "form" (the firmware's form factor),
        "type" (LPDDR outside a CAMM) or "place" (its place names no slot);
        None in a slot."""
        if self.in_a_slot:
            return None
        if self.form_factor in SOLDERED_FORM_FACTORS:
            return "form"
        if is_lpddr(self.type) and self.spd is None:
            return "type"
        # Its own SPD chip, or no place at all to judge by: nothing says so.
        if self.spd is not None or not self.locator:
            return None
        return "place"

    @property
    def ranks(self) -> Optional[int]:
        """From the firmware's table, else from the module's own SPD."""
        return self.rank or (self.spd.ranks if self.spd is not None else None)

    @property
    def has_ecc(self) -> Optional[bool]:
        """If the total width is larger than the data width, the extra bits are ECC."""
        if self.total_width is None or self.data_width is None or not self.data_width:
            return None
        return self.total_width > self.data_width

    # Filled from the module's own SPD chip, when it can be read.
    spd: Optional[SpdInfo] = None

    @property
    def rated_mts(self) -> Optional[int]:
        """The speed the module can run at, not the one it was set to.

        The SPD really knows it; the SMBIOS table only repeats what the BIOS
        negotiated, which without XMP are JEDEC's conservative values.
        """
        if self.spd is not None and self.spd.rated_mts:
            return self.spd.rated_mts
        return self.speed_mts

    @property
    def stock_mts(self) -> Optional[int]:
        """The speed it should run at with nothing turned on in the BIOS: for
        a DDR5 with a fast profile, JEDEC's; for the rest, `rated_mts`."""
        rated = self.rated_mts
        if self.spd is None or not self.spd.fast_profiles:
            return rated
        # With JEDEC's part of the SPD unread, the firmware's figure, if it
        # isn't the profile's.
        listed = self.speed_mts
        return self.spd.stock_mts or (listed if listed and listed < rated else None)

    @property
    def running_mts(self) -> Optional[int]:
        """The speed it runs at: what the BIOS set it to, or failing that the
        one the firmware lists for it."""
        return self.configured_mts or self.speed_mts

    @property
    def maker(self) -> Optional[str]:
        """Its SPD's JEDEC maker first: the firmware's table writes it its own
        way («Crucial Technology»), and the same part would change name on
        giving permissions."""
        return (self.spd.manufacturer if self.spd is not None else None) or self.manufacturer

    @property
    def maker_from_firmware(self) -> bool:
        """Whether `maker` is only what the firmware's table says."""
        return not (self.spd is not None and self.spd.manufacturer) and bool(self.manufacturer)

    @property
    def part(self) -> Optional[str]:
        """Its part number, from its SPD first, like `maker`."""
        return (self.spd.part_number if self.spd is not None else None) or self.part_number

    @property
    def part_from_firmware(self) -> bool:
        """Whether `part` is only what the firmware's table says."""
        return not (self.spd is not None and self.spd.part_number) and bool(self.part_number)

    @property
    def rated_from_firmware(self) -> bool:
        """Whether `rated_mts` is only what the firmware's table says."""
        return not (self.spd is not None and self.spd.rated_mts) and bool(self.speed_mts)

    @property
    def voltage_mv(self) -> Optional[int]:
        """The voltage the firmware's table says it runs at."""
        return self.voltage_configured_mv or None

    @property
    def nominal_voltage_mv(self) -> Optional[int]:
        """The JEDEC voltage the module's SPD declares: what it's made for,
        not what it runs at."""
        if self.spd is not None and self.spd.jedec and self.spd.jedec.voltage_v:
            return round(self.spd.jedec.voltage_v * 1000)
        return None

    @property
    def voltage_from_firmware(self) -> bool:
        """Only the firmware says it: many BIOSes leave the configured voltage
        at its stock value while an XMP or EXPO profile raises the real one.
        The SPD declaring that voltage confirms it, up to its JEDEC speed:
        faster than that it runs on another profile, with its own voltage."""
        if not self.voltage_configured_mv:
            return False
        declared = ()
        if self.spd is not None:
            jedec, running = self.spd.jedec, self.running_mts
            # Each firmware rounds the speed its own way («2133», «2134»).
            if jedec is not None and running is not None and running > jedec.speed_mts + 1:
                return True
            declared = self.spd.voltages_v or ((jedec.voltage_v,) if jedec else ())
        return not any(v and abs(v * 1000 - self.voltage_configured_mv) < 10 for v in declared)

    @property
    def above_jedec(self) -> bool:
        """Running faster than any JEDEC speed of its type: a maker's profile
        (XMP, EXPO), with its own voltage."""
        top = JEDEC_TOP_MTS.get(self.type or "")
        running = self.running_mts
        return bool(top and running and running > top + 1)

    @property
    def underclocked(self) -> bool:
        """The module runs below what it can.

        With a margin, and not out of caution: JEDEC grades come from a clock
        that falls in thirds (DDR4-2666 is 1333.33 MHz, so 2666.67 MT/s) and
        each firmware rounds it its own way. A module the SPD rates at 2667
        and the BIOS sets to 2666 is the same grade, and a bare comparison lit
        the warning and its triangle over one MT/s.

        A DDR5's fast profile isn't what it should be running at: nobody has
        to turn it on.
        """
        current = self.running_mts
        rated = self.stock_mts
        if not (current and rated):
            return False
        return current < rated * (1 - ROUNDING_MARGIN)


# The SMBIOS form factors of a slot, by whether they are small outline: a
# board takes one or the other, never both.
SMALL_OUTLINE_FORM = {0x09: False, FORM_FACTOR_SODIMM: True}
FULL_SIZE_SPD_FORMS = ("RDIMM", "UDIMM", "LRDIMM")


def _small_outline(spd_form: Optional[str]) -> Optional[bool]:
    if not spd_form:
        return None
    if "SO" in spd_form.upper():
        return True
    return False if spd_form.upper() in FULL_SIZE_SPD_FORMS else None


def firmware_contradicted(module: "MemoryModule", modules) -> frozenset[str]:
    """What the firmware's table says of a module whose SPD wasn't read and
    the SPD of the others contradicts: "type", "form" and "running".

    A board doesn't mix generations or slot sizes, and its modules share one
    clock. With the module's own chip unread the firmware is the only source,
    and some write an older generation or the desktop form for it.
    """
    if module.spd is not None or not module.populated:
        return frozenset()
    read = [m for m in modules
            if m is not module and m.populated and m.spd is not None]
    found = set()
    types = {m.spd.dram_type for m in read if m.spd.dram_type}
    if module.type and types and module.type not in types:
        found.add("type")
    small = SMALL_OUTLINE_FORM.get(module.form_factor)
    forms = {_small_outline(m.spd.module_type) for m in read} - {None}
    if small is not None and forms and small not in forms:
        found.add("form")
    running = module.running_mts
    others = {m.running_mts for m in read} - {None, 0}
    if running and others and all(abs(running - o) > o * ROUNDING_MARGIN for o in others):
        found.add("running")
    return frozenset(found)


@dataclass(frozen=True, slots=True)
class MemoryArray:
    slots: Optional[int] = None
    max_capacity_bytes: int = 0
    # SMBIOS type 16 error correction code: 03h none, 05h single-bit ECC…
    error_correction: Optional[int] = None


@dataclass(frozen=True, slots=True)
class MemoryTraffic:
    """What the memory controller is moving right now.

    A sensor and not a benchmark: nobody causes it, it's the traffic there
    is. So it lives apart from the bandwidth `membench` measures, which says
    what memory *can* give and has to occupy the machine to know.

    In bytes per second, like the theoretical and the measured ones, so the
    page's three figures compare without converting anything. The kernel's
    counter counts cache lines and the conversion happens in the provider,
    which has the scale at hand.
    """

    read_bytes_s: int = 0
    write_bytes_s: int = 0
    # Of the total, what the cores ask for. The rest is moved by the
    # integrated graphics and the devices on their own, and those two can't be
    # told apart: their counters read the same idle as at full load.
    cpu_bytes_s: Optional[int] = None
    # On a machine with several processors, the only one it is of: «Processor
    # 1». The helper counts on CPU 0, and the kernel gives its processor's
    # memory controller there.
    processor: Optional[int] = field(default=None, metadata=WHERE_THERE_IS)

    @property
    def total_bytes_s(self) -> int:
        return self.read_bytes_s + self.write_bytes_s


@dataclass(frozen=True, slots=True)
class HelperFailure:
    """The helper ran, authorized, and exited without answering."""

    exit_code: int
    # The line of its error output that says why, as it wrote it.
    said: str = ""
    # The one installed in the system: it has to be reinstalled.
    installed: bool = False


@dataclass(frozen=True, slots=True)
class PrivilegedState:
    """What's known about the privileged helper, to be able to explain it."""

    supported: bool = False                  # there is pkexec and a helper
    connected: bool = False
    already_root: bool = False
    message: Optional[str] = None            # the last failure, if there was one
    # The helper installed in the system is not this version's: it is not
    # used, and it stays owned by root until it is replaced.
    outdated: bool = False
    failure: Optional[HelperFailure] = None
    # How the last request for permissions ended, for the report: a fixed
    # code, never what pkexec or the helper wrote (`ASKED`). None: never
    # asked this session.
    asked: Optional[str] = None


# How a request for permissions ended (`PrivilegedState.asked`); «granted»
# is one that connected, which says why if the helper is lost afterwards.
ASKED = ("denied", "no agent", "helper died", "failed", "sent without", "granted")


# --------------------------------------------------------------------------
# Motherboard
# --------------------------------------------------------------------------


# Makers identify themselves in DMI with their full legal name. Nobody calls
# an MSI "Micro-Star International Co., Ltd.".
VENDOR_ALIASES: dict[str, str] = {
    "micro-star international": "MSI",
    "asustek computer": "ASUS",
    "gigabyte technology": "Gigabyte",
    # As written in its monitors' EDID, hyphenated and in capitals.
    "giga-byte technology": "Gigabyte",
    "lg electronics": "LG",
    "vestel elektronik": "Vestel",
    "american megatrends": "AMI",
    "hewlett-packard": "HP",
    # As pnp.ids names it, in its monitors' EDID.
    "hewlett packard": "HP",
    "lenovo": "Lenovo",
    "positivo informatica": "Positivo",
    "dell inc.": "Dell",
    "asrock": "ASRock",
    "biostar": "Biostar",
    "supermicro": "Supermicro",
    "acer": "Acer",
    "sony corporation": "Sony",
    # Memory makers, as the firmware's table writes them. The SPD gives them
    # by JEDEC code («Crucial», «Micron», «SK Hynix»), and a module can't
    # change name when permissions are given.
    "crucial technology": "Crucial",
    "micron technology": "Micron",
    "kingston": "Kingston",
    "sk hynix": "SK Hynix",
    # «Hynix Semiconductor», «Hynix/Hyundai»: the same company, and before
    # 2001 «Hyundai Electronics».
    "hynix": "SK Hynix",
    "hyundai electronics": "SK Hynix",
    "samsung": "Samsung",
    "g skill": "G.Skill",
    "g.skill": "G.Skill",
    "corsair": "Corsair",
    # As JEP106 writes them (spd._vendor).
    "a-data technology": "ADATA",
    "nanya technology": "Nanya",
    # Network and sound makers, as `pci.ids` writes them: the brand on the
    # box is the first word.
    "realtek semiconductor": "Realtek",
    "motorcomm": "Motorcomm",
    "mediatek": "MediaTek",
    "qualcomm atheros": "Qualcomm Atheros",
    "broadcom inc": "Broadcom",
    # A device tree's makers, as the kernel writes them, whose boards start
    # with the brand or go by it (`db.device_tree_vendor`).
    "raspberry pi foundation": "Raspberry Pi",
    "broadcom corporation": "Broadcom",
    "rockchip electronics": "Rockchip",
    "notebook": "",
}


def short_vendor(name: Optional[str]) -> Optional[str]:
    if not name:
        return name
    lowered = name.lower()
    for needle, alias in VENDOR_ALIASES.items():
        if lowered.startswith(needle):
            return alias or name
    return name


# What a processor's brand string carries that tells no model from another:
# the marks, «8-Core Processor» and «Eight-Core», «@ 2.90GHz», Intel's
# generation in front («11th Gen», which the model number already says) and
# AMD's integrated GPU («w/ Radeon 890M», «APU with AMD Radeon R5
# Graphics»). The one rule for every page, the CPU test's comparison too.
BRAND_NOISE = re.compile(
    r"\s*(?:\d+-Core\s+Processor|Processor|CPU(?!\s+version)|\(R\)|\(TM\)|™|®"
    r"|\b(?:Dual|Triple|Quad|Six|Eight|Ten|Twelve|Sixteen)-Core\b"
    r"|@\s*[\d.]+\s*[GM]Hz|^\d+(?:st|nd|rd|th)\s+Gen\b"
    r"|(?:APU\s+)?with\s+(?:AMD\s+)?Radeon\b.*$"
    r"|w/\s+Radeon\b.*$)",
    re.IGNORECASE)


# Between the names of processors that aren't alike, on a machine and in a
# processor test's brand (`CpuInfo.brands`, `cputest.Watch.conditions`).
UNLIKE_PROCESSORS = " + "

# And two of Intel's server ones, which its sheets leave out: the «0» a first
# generation Xeon E5 has where the next say «v2», and the blank inside a Xeon
# E7's number («E7- 4870»). Only there: a lone 0 elsewhere may be the model's.
_XEON_NO_VERSION = re.compile(r"(\bE5-\d{4}[A-Z]?) 0$")
_XEON_SPLIT_NUMBER = re.compile(r"\bE7- (?=\d{4})")


def thread_name(index: int) -> str:
    """What a processor thread is called: «CPU 3».

    As the kernel numbers it, and the same on the CPU page's grid as in the
    sensor tree. A core with SMT is two of these.
    """
    return f"CPU {index}"


def short_brand(brand: Optional[str]) -> str:
    """"Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz" -> "Intel Core i5-10400"."""
    if not brand:
        return "Procesador"
    name = " ".join(BRAND_NOISE.sub("", brand).split()).strip(" -·")
    name = _XEON_SPLIT_NUMBER.sub("E7-", _XEON_NO_VERSION.sub(r"\1", name))
    return name or "Procesador"


# What a disk's SCSI `vendor` says that is no maker: libata writes «ATA» for
# every SATA disk, and NVMe «NVME».
DISK_VENDOR_FILLERS = frozenset({"ATA", "NVME"})

# The chipset's own temperature, one chip each: an Intel PCH, and each AMD
# Promontory 21 of a 600 or 800 series chipset, read through its USB
# controller (drivers/hwmon/prom21-xhci.c). An X670 chains two.
CHIPSET_CHIPS = re.compile(r"^(pch_\w+|prom21_xhci)$")

# Values makers leave unfilled in the SMBIOS table. Showing "Default string"
# as if it were data is worse than showing nothing.
DMI_PLACEHOLDERS = frozenset({
    "default string", "to be filled by o.e.m.", "to be filled by oem",
    "system manufacturer", "system product name", "system version",
    "not specified", "not applicable", "none", "n/a", "unknown",
    "oem", "o.e.m.", "chassis manufacturer", "chassis manufacture", "chassis version",
    "0123456789", "xxxxxxxx", "empty", "not set", "not available", "undefined",
    "not defined",
    "unspecified", "null", "bad index", "out of spec",
    # The template's own field names, left as their values.
    "base board product name", "base board version", "base board manufacturer",
    "type2 - board product name", "type2 - board version", "type2 - board vendor name",
    # The SKU's: Phoenix's «System SKUNumber» (a Samsung 300E) and «SKU».
    "system skunumber", "sku",
    # ASUS's, the SKU of its laptops (an X550JK).
    "asus-notebooksku",
    # HP's, in the system version of its consumer laptops.
    "type1productconfigid",
})
# Those of several words, wherever they are in a longer value: Gigabyte sticks
# a factory code to its own («Default string-WCP-ADO-XT2»). One of a single
# word fills the whole field or is a real datum («SKU-1234»).
_FILLER_INSIDE = re.compile(
    r"(?<!\w)(?:" + "|".join(re.escape(filler) for filler in sorted(DMI_PLACEHOLDERS)
                             if " " in filler) + r")(?!\w)", re.I)
# Templates with letters where the numbers go: Gigabyte's «x.x», ASUS's
# «Rev X.0x». Also a field of only dots, or of «0x0000».
# A lone «X» is a series letter, not a template.
_DMI_TEMPLATE = re.compile(r"(?:rev\.?\s*)?(?=[x0]*\.)(?=[0.]*x)[x0.]+|\.+|0x0+", re.I)


# «1.0», «Rev 1.0», «01». What a board sold on its own leaves in the system
# version, which isn't any machine's name. The fillers with letters
# («Default string», «System Product Name») are already caught by
# DMI_PLACEHOLDERS.
_ONLY_A_VERSION = re.compile(r"(?:(?:rev|ver(?:sion)?|v)\.?\s*)?[\d.,\s]+", re.I)
# The other two fillers that aren't a name: one word led by a dash or another
# sign as the system version («-CF», «-CF-WCP-IDO»: no commercial name starts
# so) and a family made of the chipset and «MB». With them the machine came
# out as «Gigabyte -CF».
_ONLY_A_SUFFIX = re.compile(r"[^0-9a-z]\S*", re.I)
_ONLY_THE_BOARD = re.compile(r".*\bMB", re.I)
# A code as the family, no name: Intel's platform as Acer writes it («BDW»,
# «SKL»), or a series letter («X» on an ASUS X550JK).
_ONLY_A_CODE = re.compile(r"[A-Z]{1,4}")
# A factory part code as the system's version: one word of capitals and
# digits, both, six or more («C6X02YN2»). A name has a lowercase letter or a
# space («ThinkPad X1 Yoga Gen 6»), and a model number is shorter («X570»).
_PART_CODE = re.compile(r"(?=\S*\d)(?=\S*[A-Z])[A-Z0-9]{6,}")
# A family that starts with a platform code, as HP writes it: its PCI vendor
# and the board's id, «103C_5335KV HP Notebook». The name is in the system's.
_PLATFORM_CODE = re.compile(r"[0-9A-F]{4}_[0-9A-Z]+(?:\s.*)?", re.I)
# A row of codes with a colon between them, as Microsoft writes the system's
# version of a Surface. What they say isn't published.
_ROW_OF_CODES = re.compile(r"[0-9A-Z]+(?::[0-9A-Z]+){3,}")
# A product name in words, «Aspire E5-473», not a part code («20W0S14X00»,
# «81HL») or a board's («MS-7D23»).
_IN_WORDS = re.compile(r"(?=.*[A-Za-z]{3}).*\S\s+\S.*")


def is_row_of_codes(value: Optional[str]) -> bool:
    return bool(value and _ROW_OF_CODES.fullmatch(value.strip()))


def _names_a_machine(value: str) -> bool:
    return not (_ONLY_A_VERSION.fullmatch(value) or _ONLY_A_SUFFIX.fullmatch(value)
                or _ONLY_THE_BOARD.fullmatch(value) or _ONLY_A_CODE.fullmatch(value)
                or _PLATFORM_CODE.fullmatch(value) or _PART_CODE.fullmatch(value)
                or _ROW_OF_CODES.fullmatch(value))


def is_dmi_filler(value: str) -> bool:
    """Whether the firmware's text is one of its template's, alone or with
    something behind."""
    return value.lower() in DMI_PLACEHOLDERS or _FILLER_INSIDE.search(value) is not None


def clean_dmi(value: Optional[str]) -> Optional[str]:
    """Drop the fillers unconfigured BIOSes leave."""
    if not value:
        return None
    # «N34ET64W (1.64 )»: spaces the firmware pads its fields with.
    value = re.sub(r"\s+\)", ")", re.sub(r"\(\s+", "(", " ".join(value.split())))
    if is_dmi_filler(value) or _DMI_TEMPLATE.fullmatch(value):
        return None
    return value


_KIND_OF_COMPANY = re.compile(r",?\s+(?:corporation|corp\.?|inc\.?|ltd\.?)$", re.IGNORECASE)


def _branded(brand: Optional[str], name: Optional[str]) -> Optional[str]:
    """The maker in front of the name, unless the name already starts with
    it: Lenovo writes «Lenovo B50-45» as the product, brand included, and
    putting it in front again gave «Lenovo Lenovo B50-45». With what kind of
    company it is or without: «Microsoft Corporation» makes the «Microsoft
    Surface Pro»."""
    if name and brand and re.match(
            re.escape(_KIND_OF_COMPANY.sub("", brand)) + r"\b", name, re.IGNORECASE):
        return name
    return " ".join(p for p in (brand, name) if p) or None


# The chassis types (as `providers.dmi` keys SMBIOS's numbers) that no one
# builds from a retail board.
MAKER_BUILT_CHASSIS = frozenset(("chassis.laptop", "chassis.notebook", "chassis.subnotebook",
                                 "chassis.handheld", "chassis.tablet", "chassis.convertible",
                                 "chassis.detachable", "chassis.aio"))

# What a machine whose firmware gives only its codenames is sold as, by its
# system's maker and name in the DMI. A Steam Deck says «Jupiter» and the
# family «Aerith», its processor's codename. The kernel names both boards
# (`drm_panel_orientation_quirks.c`, Linux 7.0), and that Galileo is the OLED
# model, Valve's own patch to it (26746ed40bb0) and a13f0c3c0e8f: «uniquely
# identified by vendor and product name (Galileo) DMI fields». An «AZW SER8»
# is the Beelink SER8 of Shenzhen AZW Technology, as its own shop has it
# (bee-link.com/products/beelink-ser8-8745hs, December 2026): model by model,
# as AZW has another brand too (Trigkey).
SOLD_AS = {("Valve", "Jupiter"): "Steam Deck", ("Valve", "Galileo"): "Steam Deck OLED",
           ("AZW", "SER8"): "Beelink SER8"}


@dataclass(frozen=True, slots=True)
class Board:
    vendor: Optional[str] = None
    name: Optional[str] = None
    version: Optional[str] = None

    bios_vendor: Optional[str] = None
    bios_version: Optional[str] = None
    bios_date: Optional[str] = None
    bios_release: Optional[str] = None

    firmware_uefi: Optional[bool] = None    # False: a legacy BIOS
    firmware_bits: Optional[int] = None     # UEFI's: 64 or 32
    secure_boot: Optional[bool] = None
    tpm_version: Optional[str] = None
    # A TPM 2.0 the firmware declares and the kernel doesn't offer: «unused»,
    # or «disabled» when the firmware says so. None with one in use, or with
    # none declared, which isn't that there is none.
    tpm_unused: Optional[str] = None
    # The kernel offers one, whether or not it says its version.
    tpm_offered: bool = field(default=False, metadata=WINDOW_ONLY)

    chipset: Optional[str] = None           # "Intel H510"
    chipset_full: Optional[str] = None      # pci.ids' full name
    # The chipset (the PCH) is a die inside the processor's package, as on
    # most Intel laptops since Tiger Lake: no separate chip on the board.
    chipset_on_package: bool = False
    host_bridge: Optional[str] = None

    system_vendor: Optional[str] = None
    system_name: Optional[str] = None
    system_version: Optional[str] = None
    system_family: Optional[str] = None
    system_sku: Optional[str] = None

    chassis_vendor: Optional[str] = None
    chassis: Optional[str] = None

    # A device tree's `compatible`, as written: the machine first, then what
    # it is built on. Empty where none describes the machine.
    device_tree: tuple[str, ...] = field(default=(), metadata=WHERE_THERE_IS)
    # Which of those is the SoC, «brcm,bcm2837», and who makes it.
    soc: Optional[str] = field(default=None, metadata=WHERE_THERE_IS)
    soc_vendor: Optional[str] = field(default=None, metadata=WHERE_THERE_IS)
    # `vendor` and `name` are the device tree's, as the DMI gives none.
    named_by_device_tree: bool = field(default=False, metadata=WHERE_THERE_IS)
    # `name` is a device tree's `model`, the board's whole name («Xunlong Orange
    # Pi 5»): the company's isn't put in front.
    whole_name: bool = field(default=False, metadata=WINDOW_ONLY)

    @property
    def legacy_bios(self) -> bool:
        """Whether it starts from a BIOS older than UEFI, which has no Secure
        Boot. A machine described by a device tree has no BIOS at all."""
        return (self.secure_boot is None and not self.firmware_uefi
                and not self.device_tree)

    @property
    def maker_built(self) -> bool:
        """Whether its chassis is one only a maker builds (SMBIOS's laptops,
        handhelds, tablets, convertibles and all-in-ones, DSP0134 7.4.1):
        there it is a computer, even when the firmware doesn't name it."""
        return self.chassis in MAKER_BUILT_CHASSIS

    def _sold_as(self) -> Optional[str]:
        return SOLD_AS.get((clean_dmi(self.system_vendor), clean_dmi(self.system_name)))

    @property
    def system_display_name(self) -> Optional[str]:
        """The machine's commercial name, if there is one.

        OEMs write it in the system's version or family; a board sold on its
        own leaves a version number or a factory filler there. The latter
        names nothing, and neither does a value repeating the BIOS's or the
        board's version.

        `system_name` comes last and only in words: on many OEMs it carries
        a product code («11DQS0KM00») and on a loose board the board's own
        («MS-7D23»), but some makers put the commercial name there and a
        version and a platform code in the other two.
        """
        if sold_as := self._sold_as():
            return sold_as
        versions = {clean_dmi(self.bios_version), clean_dmi(self.version)} - {None}
        system = clean_dmi(self.system_name)
        if system and is_row_of_codes(self.system_version):
            # A Surface: its family is only «Surface», and its name is here.
            return system
        for attribute in (self.system_version, self.system_family):
            name = clean_dmi(attribute)
            if not name or name in versions:
                continue
            if _names_a_machine(name):
                return name
            # A series letter as the family («X») and the model in it as the
            # system's name («X550JK»): the machine is that model.
            if _ONLY_A_CODE.fullmatch(name) and system and system.startswith(name) \
                    and system != name:
                return system
        # A loose board repeats its own name there: that's no machine.
        name = system
        board = clean_dmi(self.name)
        if (name and _IN_WORDS.fullmatch(name) and name not in versions
                and not (board and (board in name or name in board))):
            return name
        # A brand's machine on a board another maker built for it (an HP
        # all-in-one on a Pegatron board): the system's maker isn't the
        # board's, and its name is the model, even as a code («100-5010la»).
        # A loose board is signed by its own maker, or by a filler.
        maker, board_maker = (short_vendor(clean_dmi(v)) for v in
                              (self.system_vendor, self.vendor))
        if (name and maker and board_maker and maker.lower() != board_maker.lower()
                and name not in versions and not (board and (board in name or name in board))):
            return name
        return None

    @property
    def display_name(self) -> Optional[str]:
        """What this is called in one phrase: «MSI H510M PRO-E».

        The line isn't laptop against desktop, though it might seem so: it's
        a board with a commercial name against an internal code. An X570
        AORUS ELITE was bought by its name; nobody has seen a «316C» or an
        «LNVNB161216», and there the machine's name rules, the one on its
        sticker. The chassis type was an approximation of that and failed
        (a Mini PC came out as «Lenovo 316C»), so what really decides is
        asked: whether the machine has a commercial name. The signal is in
        the datum itself: on a loose board that field carries «1.0» or
        «Default string», and on a branded machine its name.
        """
        return self._named()[0]

    @property
    def named_vendor(self) -> Optional[str]:
        """The maker of what `display_name` names, as the firmware writes it:
        the machine's where the machine gives the name (an HP on a Pegatron
        board is HP's), the board's on a self-built computer."""
        return self._named()[1]

    def _named(self) -> tuple[Optional[str], Optional[str]]:
        """`display_name` and `named_vendor`, one rule for both."""
        if sold_as := self._sold_as():
            # As it is sold, with no maker in front.
            return sold_as, self.system_vendor
        if self.whole_name and self.name:
            return self.name, self.vendor
        if self.system_display_name:
            machine = _branded(short_vendor(self.system_vendor), self.system_display_name)
            # Only if it adds something: some makers repeat the board code there.
            if machine and (self.name or "") not in machine:
                return machine, self.system_vendor
        joined = _branded(short_vendor(self.vendor), self.name)
        if joined:
            return joined, self.vendor
        # No board at all (a virtual machine: QEMU declares no baseboard):
        # the machine as the firmware calls it, «QEMU Standard PC (i440FX +
        # PIIX, 1996)». And if not even that, `render.board_name` says so.
        machine = " ".join(p for p in (short_vendor(self.system_vendor),
                                      clean_dmi(self.system_name)) if p)
        return machine or None, self.system_vendor



# --------------------------------------------------------------------------
# Sensores
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class GpuMemory:
    """The card's VRAM, and the system RAM it borrows."""

    total_bytes: Optional[int] = None
    used_bytes: Optional[int] = None
    # The part of VRAM the CPU can address. With Resizable BAR it's all of it;
    # without, the usual 256 MB, which costs performance.
    visible_bytes: Optional[int] = None
    visible_used_bytes: Optional[int] = None
    # GTT: system memory the driver lends the GPU when VRAM runs short. Not
    # the card's memory, hence apart.
    gtt_total_bytes: Optional[int] = None
    gtt_used_bytes: Optional[int] = None
    vendor: Optional[str] = None
    kind: Optional[str] = None          # GDDR6, HBM2e…
    bus_bits: Optional[int] = None
    # The rate data travels at, which isn't the clock: a GDDR6 at 1258 MHz
    # moves 20 Gbps. The number on spec sheets.
    data_rate_hz: Optional[int] = None
    bandwidth_bytes: Optional[int] = None

    @property
    def used_percent(self) -> Optional[float]:
        if not self.total_bytes or self.used_bytes is None:
            return None
        return round(self.used_bytes / self.total_bytes * 100, 1)

    @property
    def resizable_bar(self) -> Optional[bool]:
        """Whether the CPU sees all of VRAM at once rather than through a window."""
        if not self.total_bytes or not self.visible_bytes:
            return None
        # A small margin: the firmware keeps a few megabytes for itself.
        return self.visible_bytes >= self.total_bytes * 0.95


@dataclass(frozen=True, slots=True)
class PcieLink:
    """A PCIe link: how fast it runs now and how fast it could.

    Used by the graphics card and NVMe disks alike. What counts is the
    slowest link of the chain up to the root port, not what the device at
    the end declares.
    """

    current_speed_gts: Optional[float] = None
    current_width: Optional[int] = None
    max_speed_gts: Optional[float] = None
    max_width: Optional[int] = None
    # What the device itself supports, wherever it is: a card's with the
    # switch it carries; None when it can't be told from the board's. The two
    # above are what a card reaches where it is, with the board's part counted
    # (None through a Thunderbolt tunnel, whose ports don't say), and on an
    # NVMe's link, the drive's own, or the port's on its port's.
    device_max_speed_gts: Optional[float] = None
    device_max_width: Optional[int] = None
    # What the device's own AER counted since boot; None without AER.
    correctable_errors: Optional[int] = None
    nonfatal_errors: Optional[int] = None
    fatal_errors: Optional[int] = None

    @staticmethod
    def _generation(gts: Optional[float]) -> Optional[int]:
        if not gts:
            return None
        # 2.5 · 5 · 8 · 16 · 32 · 64 GT/s are PCIe's six generations.
        for generation, speed in enumerate((2.5, 5.0, 8.0, 16.0, 32.0, 64.0), start=1):
            if abs(gts - speed) < 0.1:
                return generation
        return None

    @property
    def generation(self) -> Optional[int]:
        return self._generation(self.current_speed_gts)

    @property
    def max_generation(self) -> Optional[int]:
        return self._generation(self.max_speed_gts)

    @property
    def device_max_generation(self) -> Optional[int]:
        return self._generation(self.device_max_speed_gts)

    @property
    def fewer_lanes_at_full_speed(self) -> bool:
        """Running at its top speed with fewer lanes than both ends allow."""
        return bool(self.current_speed_gts and self.max_speed_gts
                    and self.current_speed_gts >= self.max_speed_gts - 0.1
                    and self.current_width and self.max_width
                    and self.current_width < self.max_width)

    @property
    def downgraded(self) -> bool:
        """The card runs below what it can.

        At idle that's normal (drivers lower the link to save power), so it's
        shown as a remark, not a warning.
        """
        if self.current_speed_gts and self.max_speed_gts:
            if self.current_speed_gts < self.max_speed_gts - 0.1:
                return True
        if self.current_width and self.max_width:
            return self.current_width < self.max_width
        return False


@dataclass(frozen=True, slots=True)
class GpuClockLevel:
    """A step of the DPM table: the GPU only runs at these frequencies."""

    index: int
    hz: int
    active: bool = False
    # AMD's «S» line: not a step, the clock now, under half the lowest step
    # (deep sleep). At 0 the core is switched off.
    deep_sleep: bool = False


@dataclass(frozen=True, slots=True)
class GpuClocks:
    core_hz: Optional[int] = None
    memory_hz: Optional[int] = None
    # The highest clock the driver gives for the core, and what it is:
    # «maximum», the core doesn't go past it; «game», a dedicated Radeon's
    # game clock, which it does; «top_step», one of the two and nothing says
    # which (`amdgpu.core_top_kind`). Without a kind, a maximum
    # (`core_ceiling_hz`).
    core_max_hz: Optional[int] = None
    core_max_kind: Optional[str] = None
    # An NVIDIA's boost clock as its maker declares it (NVML's customer boost).
    core_boost_hz: Optional[int] = None
    # Its default application clock, where the driver still gives it.
    core_default_app_hz: Optional[int] = None
    memory_max_hz: Optional[int] = None
    # The firmware's average of its memory clock over its last window
    # (`average_uclk_frequency`, filled from `AverageMemclkFrequency`), the
    # time asleep included. Not the data rate; on some cards twice the UCLK
    # `memory_hz` reads.
    memory_average_hz: Optional[int] = None
    soc_hz: Optional[int] = None
    # What the silicon allows, on an Intel: RPn, the minimum; RP1, the most
    # efficient; RP0, the maximum without going over. `core_max_hz` and
    # `core_min_hz` are the limits set now, equal to RP0 and RPn from the
    # factory and changeable by anyone.
    core_min_hz: Optional[int] = None
    silicon_min_hz: Optional[int] = None
    efficient_hz: Optional[int] = None
    silicon_max_hz: Optional[int] = None
    core_levels: tuple[GpuClockLevel, ...] = ()
    memory_levels: tuple[GpuClockLevel, ...] = ()
    performance_level: Optional[str] = None   # auto, low, high, manual…
    # An NVIDIA's current performance state, P0 (the fastest) to P15.
    performance_state: Optional[int] = None
    # The other DPM tables amdgpu publishes, by its file's name: fclk,
    # socclk, dcefclk, vclk, dclk.
    other_levels: tuple[tuple[str, tuple[GpuClockLevel, ...]], ...] = ()
    # The power profile in force, as amdgpu names it: BOOTUP_DEFAULT, COMPUTE…
    power_profile: Optional[str] = None
    # Whether amdgpu lets clocks or voltages be changed (OverDrive).
    overdrive: Optional[bool] = None
    # OverDrive's table in force (`pp_od_clk_voltage`): the core's and the
    # memory's lowest and highest clock, and the core voltage's offset. The
    # driver doesn't say whether they are the factory's or someone's.
    od_core_hz: Optional[tuple[int, int]] = None
    od_memory_hz: Optional[tuple[int, int]] = None
    od_voltage_offset_mv: Optional[int] = None
    # What that table has, and so what the driver lets be changed: «core» and
    # «memory», their clocks, and «voltage».
    od_lets: tuple[str, ...] = ()

    @property
    def core_ceiling_hz(self) -> Optional[int]:
        """`core_max_hz` where it is a maximum: what a reading can be «of»."""
        return self.core_max_hz if self.core_max_kind in (None, "maximum") else None


# The OpenCL platforms that are Mesa's. Another (ROCm's «AMD Accelerated
# Parallel Processing», «NVIDIA CUDA», Intel's compute runtime) is a driver
# of its own, and Mesa's version is not its.
MESA_OPENCL = ("rusticl", "Clover")


@dataclass(frozen=True, slots=True)
class GpuApi:
    """A graphics API and how far it goes on this machine."""

    name: str                       # OpenGL, Vulkan, OpenCL
    version: Optional[str] = None
    device: Optional[str] = None    # what the card calls itself there
    driver: Optional[str] = None
    # Mesa's driver (radv, radeonsi, rusticl…), or OpenCL's platform.
    implementation: Optional[str] = None
    extra: Optional[str] = None     # GLSL, compute units…

    @property
    def by_mesa(self) -> bool:
        """Whether Mesa's driver answers. Vulkan's and OpenGL's
        implementation is only read from Mesa's names; an OpenCL platform
        may be another maker's."""
        if self.name == "OpenCL":
            return self.implementation in MESA_OPENCL
        return self.implementation is not None


@dataclass(frozen=True, slots=True)
class Display:
    """One of the card's video outputs, plugged in or not."""

    connector: str                  # DP-1, HDMI-A-1…
    connected: bool = False
    # Careful: this is the kernel's modeset, not the session's. With a
    # Wayland compositor in charge it's False on displays that are on, so it
    # works on the console and X11 but can't say something is in use.
    enabled: bool = False
    # The preferred mode the monitor declares. Not always the one used: a TV
    # preferred 1360 × 768 and ran at 1920 × 1080.
    width: Optional[int] = None
    height: Optional[int] = None
    refresh_hz: Optional[float] = None
    monitor: Optional[Edid] = None
    # The mode it runs at, from the kernel's modesetting (`drmmode`); None
    # where the card couldn't be asked.
    active_width: Optional[int] = None
    active_height: Optional[int] = None
    active_refresh_hz: Optional[float] = None

    @property
    def resolution(self) -> Optional[str]:
        """The mode it runs at; None where it couldn't be asked."""
        if not (self.active_width and self.active_height):
            return None
        return f"{self.active_width} × {self.active_height}"

    @property
    def preferred_resolution(self) -> Optional[str]:
        if not (self.width and self.height):
            return None
        return f"{self.width} × {self.height}"


@dataclass(frozen=True, slots=True)
class VideoCodec:
    """A codec and what the card can do with it in hardware.

    Among the most useful things to know about a graphics card: it decides
    whether a video is decoded on the chip, spending a couple of watts, or
    on the CPU. And decoding versus encoding matters: nearly all read AV1
    and very few write it.
    """

    name: str                             # H.264, HEVC, AV1…
    decode: bool = False
    encode: bool = False
    max_bit_depth: Optional[int] = None   # 8, 10 or 12
    profiles: tuple[str, ...] = ()        # the driver's, untouched


@dataclass(frozen=True, slots=True)
class GpuEngine:
    """A graphics engine: what it can do and how busy it is.

    A modern card isn't one block «at 40 %»: it's several independent units
    (drawing, copying, video decoding), and knowing which one is loaded is
    the difference between «the card can't give more» and «the decoder is
    saturated and the rest sleeps».
    """

    name: str                       # rcs0, vcs0…, as the kernel names it
    kind: Optional[str] = None      # render, copy, video, video-enhance
    busy_percent: Optional[float] = None
    capabilities: tuple[str, ...] = ()


# Intel's graphics in the chipset, from the 830M to the G45 (the kernel's
# i915_pciids.h, gen 2 to 4 without Pineview). Every later one is in the
# processor.
INTEL_CHIPSET_GRAPHICS = frozenset({
    0x3577, 0x2562, 0x3582, 0x358E, 0x2572, 0x2582, 0x258A, 0x2592, 0x2772, 0x27A2,
    0x27AE, 0x2972, 0x2982, 0x2992, 0x29A2, 0x29B2, 0x29C2, 0x29D2, 0x2A02, 0x2A12,
    0x2A42, 0x2E02, 0x2E12, 0x2E22, 0x2E32, 0x2E42, 0x2E92,
})

# AMD APUs whose driver gives the chip's thermal register (THM_TCON_CUR_TMP,
# the same as the processor's Tctl) as the GPU's temperature, in Linux 6.18:
# Kaveri, Kabini and Mullins (`kv_get_temp` in radeon, kv_dpm in amdgpu),
# Carrizo and Stoney (smu8) and Raven to Pollock (smu10, CHIP_RAVEN). From
# Renoir on, the firmware's own graphics sensor (`GfxTemperature`) is read.
AMD_FAMILIES_READING_THE_CHIP = frozenset({125, 135})   # AMDGPU_FAMILY_KV, _CZ
AMD_RAVEN = frozenset({0x15DD, 0x15D8})                 # amdgpu's CHIP_RAVEN


def _amd_kv_device(device_id: Optional[int]) -> bool:
    """Kaveri, Kabini or Mullins, by radeon's PCI IDs (`drm_pciids.h`)."""
    return device_id is not None and (0x1304 <= device_id <= 0x131D
                                      or 0x9830 <= device_id <= 0x983F
                                      or 0x9850 <= device_id <= 0x985F)


# radeon's integrated GPUs, those `drm_pciids.h` flags RADEON_IS_IGP (Linux
# 6.18), as radeon publishes no ioctl that says so. In the processor: Palm,
# Sumo, Aruba, Kaveri, Kabini and Mullins.
RADEON_APUS = frozenset({
    0x1304, 0x1305, 0x1306, 0x1307, 0x1309, 0x130A, 0x130B, 0x130C, 0x130D, 0x130E,
    0x130F, 0x1310, 0x1311, 0x1312, 0x1313, 0x1315, 0x1316, 0x1317, 0x1318, 0x131B,
    0x131C, 0x131D, 0x9640, 0x9641, 0x9642, 0x9643, 0x9644, 0x9645, 0x9647, 0x9648,
    0x9649, 0x964A, 0x964B, 0x964C, 0x964E, 0x964F, 0x9802, 0x9803, 0x9804, 0x9805,
    0x9806, 0x9807, 0x9808, 0x9809, 0x980A, 0x9830, 0x9831, 0x9832, 0x9833, 0x9834,
    0x9835, 0x9836, 0x9837, 0x9838, 0x9839, 0x983A, 0x983B, 0x983C, 0x983D, 0x983E,
    0x983F, 0x9850, 0x9851, 0x9852, 0x9853, 0x9854, 0x9855, 0x9856, 0x9857, 0x9858,
    0x9859, 0x985A, 0x985B, 0x985C, 0x985D, 0x985E, 0x985F, 0x9900, 0x9901, 0x9903,
    0x9904, 0x9905, 0x9906, 0x9907, 0x9908, 0x9909, 0x990A, 0x990B, 0x990C, 0x990D,
    0x990E, 0x990F, 0x9910, 0x9913, 0x9917, 0x9918, 0x9919, 0x9990, 0x9991, 0x9992,
    0x9993, 0x9994, 0x9995, 0x9996, 0x9997, 0x9998, 0x9999, 0x999A, 0x999B, 0x999C,
    0x999D, 0x99A0, 0x99A2, 0x99A4,
})
# In the chipset: RS100 to RS880.
RADEON_CHIPSET_IGPS = frozenset({
    0x4136, 0x4137, 0x4237, 0x4336, 0x4337, 0x4437, 0x5834, 0x5835, 0x5954, 0x5955,
    0x5974, 0x5975, 0x5A41, 0x5A42, 0x5A61, 0x5A62, 0x7834, 0x7835, 0x791E, 0x791F,
    0x793F, 0x7941, 0x7942, 0x796C, 0x796D, 0x796E, 0x796F, 0x9610, 0x9611, 0x9612,
    0x9613, 0x9614, 0x9615, 0x9616, 0x9710, 0x9711, 0x9712, 0x9713, 0x9714, 0x9715,
})

# How GPU-Z and TechPowerUp's database give a card's memory clock: GDDR6's
# is its data rate over 8 (an RX 9070 XT's 20.1 Gbps, 2518 MHz). amdgpu gives
# GDDR6's over 16, half that figure; the other types as they do.
AMD_MEMORY_CLOCK_SCALE = {"GDDR6": 2}
# The firmware's average memory clock (`memory_average_hz`) is MEMCLK, as
# GPU-Z gives it, from SMU 13 on (RDNA 3 and 4: AverageMemclkFrequency in
# smu_v13_0_*_ppt.c and smu_v14_0_2_ppt.c); on SMU 11 (Navi 1x and 2x,
# AMDGPU_FAMILY_NV) it is UCLK, in the driver's units like the current one
# (AverageUclkFrequency in navi10_ppt.c and sienna_cichlid_ppt.c). Linux 6.18.
AMD_FAMILY_NV = 143


@dataclass(frozen=True, slots=True)
class Gpu:
    """A graphics card: what the kernel knows and what the APIs say."""

    index: int = 0
    name: Optional[str] = None
    vendor: Optional[str] = None
    codename: Optional[str] = None
    driver: Optional[str] = None
    driver_version: Optional[str] = None
    # «Mesa» when the version above is Mesa's, the userspace driver, and not
    # the kernel module's.
    userspace_driver: Optional[str] = None
    # The shader ISA Mesa and ROCm build for: «gfx1201».
    isa: Optional[str] = None
    # The family amdgpu's DEV_INFO ioctl answers (`AMDGPU_FAMILY_*`): the
    # generation where no library names the ISA. And its `external_rev`, the
    # chip's revision within the family.
    amd_family: Optional[int] = None
    amd_revision: Optional[int] = None
    # The `gpu_metrics` version when the firmware publishes one this program
    # can't read yet. Kept to be able to say so and to put it in the report,
    # which is where its offset table can come from without the part at hand.
    metrics_version: Optional[str] = None
    drm_node: Optional[str] = None      # card0, card1… not necessarily in order
    pci_slot: Optional[str] = None
    vendor_id: Optional[int] = None
    device_id: Optional[int] = None
    subsystem_vendor_id: Optional[int] = None
    subsystem_device_id: Optional[int] = None
    subsystem_name: Optional[str] = None
    revision: Optional[int] = None
    vbios: Optional[str] = None
    vbios_version: Optional[str] = None
    vbios_date: Optional[str] = None        # ISO, as the driver gives it
    unique_id: Optional[str] = None
    # None when it can't be decided. Not the same as not being one: nouveau
    # doesn't give the VRAM, and a dedicated card would otherwise end up as
    # integrated only because its memory couldn't be counted.
    integrated: Optional[bool] = None
    # Part of a SoC, described by the device tree and not on PCI (vc4,
    # panfrost, msm): no PCI identifiers, slot, link or video BIOS to give.
    on_soc: bool = field(default=False, metadata=WHERE_THERE_IS)
    # Of a SoC, the part that only puts the picture out, where what draws is
    # another device of its own (a Raspberry Pi 4's vc4 beside its v3d,
    # Amlogic's meson beside lima): without a render node or, in Rockchip's
    # kernel, with one and its GPU beside it.
    display_only: bool = field(default=False, metadata=WHERE_THERE_IS)
    # Of a SoC, whether its driver says how busy it is: from the second
    # reading on, as it is worked out between two.
    usage_published: bool = field(default=False, metadata=WHERE_THERE_IS)
    primary: bool = False
    # Suspended by the kernel's runtime PM (D3): a laptop's dedicated card
    # when nobody uses it. Reading almost anything wakes it, so nothing is
    # asked and what's below stays without data. The last thing known before
    # it slept: when (`time.time()`) and its temperature.
    suspended: bool = False
    last_awake_s: Optional[float] = None
    last_temp_c: Optional[float] = None
    # Awake and left alone on purpose: nothing else uses it, and an open NVML
    # session would keep it from sleeping (docs/nvml.md). Nothing is read.
    left_to_sleep: bool = False
    # The kernel's runtime PM state when it was read.
    runtime_status: Optional[str] = field(default=None, metadata=REPORT_ONLY)

    memory: GpuMemory = field(default_factory=GpuMemory)
    link: PcieLink = field(default_factory=PcieLink)
    clocks: GpuClocks = field(default_factory=GpuClocks)

    busy_percent: Optional[float] = None
    memory_busy_percent: Optional[float] = None
    # The whole video engine, encoding and decoding together: on AMD it's one
    # engine (VCN) with one figure (docs/motores-de-graficas.md).
    video_busy_percent: Optional[float] = None
    # Separately, where they're different engines the driver measures apart:
    # NVENC and NVDEC on NVIDIA.
    encode_busy_percent: Optional[float] = None
    decode_busy_percent: Optional[float] = None
    # How much of the interval the card spent fully asleep. Not «100 minus
    # usage»: between busy and deep idle there's a middle ground, on and
    # without work, which isn't the same in power.
    sleep_percent: Optional[float] = None
    # Whether the driver lets the card sleep (RC6 on Intel). Off, idle is
    # always 0 % and it draws power even doing nothing.
    sleep_enabled: Optional[bool] = None
    engines: tuple[GpuEngine, ...] = ()
    codecs: tuple[VideoCodec, ...] = ()
    # VA-API's name for the driver that gave `codecs`: «Mesa Gallium driver
    # 26.2.7 for AMD Radeon RX 7800 XT (radeonsi, …)».
    codecs_driver: Optional[str] = None
    temp_c: Optional[float] = None
    # Where on the card `temp_c` is measured, as its driver says it: «edge»
    # (amdgpu's label), «package» (xe's «pkg», i915's temp1, and an APU that
    # reads the whole chip, `temp_is_the_chips`, whatever its label) or «die»
    # (NVML's GPU sensor). None when the driver doesn't say.
    temp_sensor: Optional[str] = None
    # The limits its sensor declares for `temp_c`, or None.
    temp_high_c: Optional[float] = None
    temp_critical_c: Optional[float] = None
    # The card publishes its temperature by no means: Intel's. Not the same
    # as failing to read it, and painted differently: what doesn't exist is
    # hidden and named at the foot, not left with a dash.
    no_temperature_sensor: bool = False
    # The card has its sensor and its driver publishes no temperature for
    # it (nouveau without hwmon). Hidden too, and named as the driver's.
    temperature_unpublished: bool = False
    # Such a card inside the processor: the temperature of the package it
    # shares with the CPU. Never its own, and never shown as if it were.
    package_temp_c: Optional[float] = None
    # Emulated by a hypervisor (QEMU's VGA, virtio, VMware's SVGA…): no
    # silicon, memory, clocks or sensors of its own.
    virtual: bool = False
    hotspot_c: Optional[float] = None
    memory_temp_c: Optional[float] = None
    power_w: Optional[float] = None
    # An APU's graphics engine alone, from the firmware's telemetry, where
    # `power_w` would be the whole package's (gpu_metrics 3.0).
    graphics_power_w: Optional[float] = None
    power_cap_w: Optional[float] = None
    # The limit the card ships with, and the range the driver accepts.
    power_cap_default_w: Optional[float] = None
    power_cap_min_w: Optional[float] = None
    power_cap_max_w: Optional[float] = None
    # Which of NVML's ways gave `power_w` (docs/nvml.md). Not «AC or battery»,
    # which is what NVML calls its power source.
    power_source: Optional[str] = None
    # Where a dedicated Radeon's `power_w` comes from (`GpuState._amd_power`):
    # "counter", gpu_metrics' energy counter; "mean", hwmon's readings over
    # the interval; "one", a single reading of a card read between samples
    # (the first sample, or just woken); "per_sample", a card read once a
    # sample. And its energy counter's check: "agrees", "disagrees",
    # "checking", or "absent" when the card leaves it empty.
    power_origin: Optional[str] = None
    energy_counter: Optional[str] = None
    # False where the driver says the card has no power sensor; None where it
    # isn't known.
    power_sensor: Optional[bool] = None
    # The driver's estimate, on a card it measures no power on: the mean of
    # its power samples over the window. Never `power_w`, and never in
    # Sensors, Home or a chart.
    power_estimate_w: Optional[float] = None
    power_estimate_window_s: Optional[float] = None
    power_estimate_samples: Optional[int] = None
    # (way, answer) for each way NVML has of reading the power, the energy
    # counter included.
    power_answers: tuple[tuple[str, str], ...] = field(default=(), metadata=REPORT_ONLY)
    fan_rpm: Optional[int] = None
    fan_percent: Optional[float] = None
    # How many fans the card has, when its driver says (NVML).
    fan_count: Optional[int] = None
    # A laptop's dedicated card: its fans are the machine's, in its embedded
    # controller, and NVML gives none.
    fan_of_the_machine: bool = False
    voltage_v: Optional[float] = None
    voltage_soc_v: Optional[float] = None
    # The memory chips' voltage. RDNA 3's firmware gives instead its own
    # memory interface's (the PHY's), about 0.7 V: a figure of its own.
    voltage_memory_v: Optional[float] = None
    voltage_memory_phy_v: Optional[float] = None
    # The firmware gave a memory voltage whose rail is unknown for this
    # generation: not shown, and said so.
    memory_voltage_rail_unknown: bool = False
    # The card's own voltage regulators. Not in hwmon: the firmware's
    # microcontroller counts them.
    vr_gfx_c: Optional[float] = None
    vr_soc_c: Optional[float] = None
    vr_memory_c: Optional[float] = None
    # Whether the card is throttling, and why. The question anyone asks when
    # a game performs worse than it should.
    throttled: Optional[bool] = None
    throttle_reasons: tuple[str, ...] = ()
    # An APU's limits of the whole chip, processor and graphics together:
    # apart, since the graphics may not be the ones that reached them.
    chip_throttle_reasons: tuple[str, ...] = ()
    # An APU's firmware gives its package power in another unit than the one
    # its driver takes it in: its sensor isn't shown.
    package_power_invalid: bool = False
    compute_units: Optional[int] = None
    rops: Optional[int] = None
    shader_engines: Optional[int] = None
    l2_cache_bytes: Optional[int] = None
    infinity_cache_bytes: Optional[int] = None
    asic: Optional[str] = None

    displays: tuple[Display, ...] = ()
    apis: tuple[GpuApi, ...] = ()
    # (API, the driver's reason as it wrote it) for each graphics API whose
    # driver is installed and rejected this card; the reason may be empty.
    api_rejections: tuple[tuple[str, str], ...] = ()

    @property
    def display_name(self) -> Optional[str]:
        """Its name; `render.gpu_name` says it when there is none.

        A card without one goes by its chip's codename. An integrated GPU
        does not: its codename is the processor's («Raphael»).
        """
        return self.name or (None if self.integrated else self.codename)

    @property
    def resting(self) -> bool:
        """Nothing was asked of it: suspended, or left alone to fall asleep."""
        return self.suspended or self.left_to_sleep

    @property
    def temp_level(self) -> str:
        """`thermal.level` of `temp_c`, by its sensor's limits."""
        return thermal.level(self.temp_c, self.temp_high_c, self.temp_critical_c)

    @property
    def built_in(self) -> Optional[str]:
        """Where an integrated GPU lives: «cpu» or «chipset»; None for a card.

        An AMD integrated GPU is an APU's, but for the RS100 to RS880 in the
        chipset (`RADEON_CHIPSET_IGPS`). Intel's went into the processor
        with Clarkdale and Pineview; before, it was the chipset's
        (`INTEL_CHIPSET_GRAPHICS`). Another maker's integrated GPU is a
        chipset's (nForce, VIA, SiS).
        """
        if not self.integrated:
            return None
        if self.vendor_id == 0x1002 or (self.vendor_id is None and self.vendor == "AMD"):
            return "chipset" if self.device_id in RADEON_CHIPSET_IGPS else "cpu"
        if self.vendor_id == 0x8086 or (self.vendor_id is None and self.vendor == "Intel"):
            return "chipset" if self.device_id in INTEL_CHIPSET_GRAPHICS else "cpu"
        return "chipset"

    @property
    def codecs_decode_only(self) -> bool:
        """Whether VA-API's answer can't speak of encoding: NVIDIA's VA-API
        driver, nvidia-vaapi-driver, is NVDEC behind VA-API and does
        «Hardware decoding only, encoding is not supported» (its README,
        v0.0.19). It names itself «VA-API NVDEC driver [direct backend]» or
        «[egl backend]» (src/vabackend.c). The card encodes with NVENC, which
        VA-API doesn't see."""
        return (self.codecs_driver or "").startswith("VA-API NVDEC driver")

    @property
    def patented_codecs_left_out(self) -> bool:
        """Whether Mesa was built without the patented codecs (H.264, HEVC,
        VC-1), as Fedora and openSUSE ship it: an AMD's VA-API from Mesa lists
        codecs and not H.264, which every AMD with a video engine decodes."""
        return (self.vendor == "AMD" and bool(self.codecs)
                and (self.codecs_driver or "").startswith("Mesa")
                and not any(codec.name == "H.264" for codec in self.codecs))

    @property
    def memory_clock_scale(self) -> int:
        """How many times the driver's memory clock is the one GPU-Z and the
        makers quote: 2 for an AMD's GDDR6, 1 otherwise."""
        if self.vendor != "AMD":
            return 1
        return AMD_MEMORY_CLOCK_SCALE.get(self.memory.kind or "", 1)

    @property
    def memory_average_hz(self) -> Optional[int]:
        """The firmware's average memory clock as GPU-Z and the current one
        give it: on Navi 1x and 2x it comes in the driver's units
        (`AMD_FAMILY_NV`)."""
        average = self.clocks.memory_average_hz
        if average is None or self.amd_family != AMD_FAMILY_NV:
            return average
        return average * self.memory_clock_scale

    @property
    def is_renoir(self) -> bool:
        """Whether amdgpu gives it the Infinity Fabric's clock as its
        memory's (`amdgpu.is_renoir`)."""
        from .amdgpu import is_renoir

        return self.driver == "amdgpu" and is_renoir(self.amd_family, self.amd_revision,
                                                     self.device_id)

    @property
    def gives_vddcr_vdd(self) -> bool:
        """Whether what amdgpu gives as its voltage is another rail's
        (`amdgpu.gives_vddcr_vdd`)."""
        from .amdgpu import gives_vddcr_vdd

        return self.driver == "amdgpu" and gives_vddcr_vdd(self.amd_family, self.amd_revision,
                                                           self.device_id)

    @property
    def temp_is_the_chips(self) -> bool:
        """Whether its own temperature is the whole chip's, the processor's
        too: true only of the APUs whose driver reads the chip's register."""
        if self.temp_c is None or self.built_in != "cpu" or self.vendor_id != 0x1002:
            return False
        if self.driver == "radeon":
            return _amd_kv_device(self.device_id)
        return (self.amd_family in AMD_FAMILIES_READING_THE_CHIP
                or self.device_id in AMD_RAVEN)

    @property
    def pci_id(self) -> Optional[str]:
        if self.vendor_id is None or self.device_id is None:
            return None
        return f"{self.vendor_id:04X}:{self.device_id:04X}"

    @property
    def subsystem_id(self) -> Optional[str]:
        if self.subsystem_vendor_id is None or self.subsystem_device_id is None:
            return None
        return f"{self.subsystem_vendor_id:04X}:{self.subsystem_device_id:04X}"

    @property
    def connected_displays(self) -> tuple[Display, ...]:
        return tuple(d for d in self.displays if d.connected)


@dataclass(frozen=True, slots=True)
class WifiLink:
    """How a Wi-Fi card and its router talk (`providers.wifi`). Which network
    it is, and whose router, isn't here nor anywhere in Silux."""

    # The fastest seen each way in the last minute: what the kernel gives is
    # one packet's. None if nothing seen was of use. `speed_pending` says a
    # whole minute hasn't been seen yet: until then the download's is that of
    # the last few seconds, if any, and the upload's is None.
    rx_kbps: Optional[int] = None
    tx_kbps: Optional[int] = None
    freq_mhz: Optional[int] = None
    width_mhz: Optional[int] = None
    signal_dbm: Optional[int] = None
    speed_pending: bool = False

    @property
    def band_ghz(self) -> Optional[float]:
        """The band people know it by: 2.4, 5 or 6."""
        if not self.freq_mhz:
            return None
        for first, last, band in ((2400, 2500, 2.4), (5150, 5925, 5.0), (5926, 7125, 6.0)):
            if first <= self.freq_mhz <= last:
                return band
        return None

    @property
    def channel(self) -> Optional[int]:
        """The channel's number, by its centre (IEEE 802.11-2020, annex E;
        `ieee80211_freq_khz_to_channel`, net/wireless/util.c, Linux 7.4)."""
        band, freq = self.band_ghz, self.freq_mhz
        if band is None:
            return None
        if freq in (2484, 5935):
            return 14 if freq == 2484 else 2
        return (freq - {2.4: 2407, 5.0: 5000, 6.0: 5950}[band]) // 5


@dataclass(frozen=True, slots=True)
class NetworkTraffic:
    """What has gone through an interface, and at what rate now."""

    rx_bytes: int = 0
    tx_bytes: int = 0
    rx_packets: int = 0
    tx_packets: int = 0
    rx_errors: int = 0
    tx_errors: int = 0
    rx_dropped: int = 0
    tx_dropped: int = 0
    # Instant rate, computed between two samples. In bytes per second: the
    # model keeps numbers, and render decides whether to show them in bits.
    rx_rate_bps: Optional[float] = None
    tx_rate_bps: Optional[float] = None

    @property
    def total_bytes(self) -> int:
        return self.rx_bytes + self.tx_bytes

    @property
    def total_rate_bps(self) -> Optional[float]:
        if self.rx_rate_bps is None and self.tx_rate_bps is None:
            return None
        return (self.rx_rate_bps or 0.0) + (self.tx_rate_bps or 0.0)

    @property
    def problems(self) -> int:
        """Packets that didn't reach their destination, for whatever reason."""
        return self.rx_errors + self.tx_errors + self.rx_dropped + self.tx_dropped

    @property
    def dropped(self) -> int:
        """Packets the kernel discarded: mostly not lost on the wire."""
        return self.rx_dropped + self.tx_dropped

    @property
    def errors(self) -> int:
        """Packets that arrived or left damaged."""
        return self.rx_errors + self.tx_errors


# What a frame on the wire carries beyond its MTU: the Ethernet header, a
# VLAN tag and the checksum some drivers count (14 + 4 + 4 bytes).
FRAME_OVERHEAD = 22


@dataclass(frozen=True, slots=True)
class NetworkInterface:
    """A network interface: what it is, how it's connected and how much it moves."""

    name: str
    kind: str = "ethernet"          # ethernet, wifi, loopback, virtual, bridge
    up: bool = False
    carrier: Optional[bool] = None  # whether a cable is plugged in / wifi is associated
    mac: Optional[str] = None
    ipv4: Optional[str] = None
    netmask: Optional[str] = None
    ipv6: tuple[str, ...] = ()
    gateway: Optional[str] = None
    default_route: bool = False
    speed_mbps: Optional[int] = None
    duplex: Optional[str] = None
    wifi: Optional[WifiLink] = field(default=None, metadata=WHERE_THERE_IS)
    # The fastest a card with an RJ45 socket can go, where its driver says,
    # or a Wi-Fi one, by what it declares.
    card_max_mbps: Optional[int] = None
    # The bands a Wi-Fi one goes that fast in, in GHz, if it declares another
    # where it goes slower.
    card_max_bands: tuple[float, ...] = field(default=(), metadata=WHERE_THERE_IS)
    # The USB port a board's card is soldered to, where it goes slower than
    # the card can: all it gives has to fit through there.
    usb_mbps: Optional[int] = field(default=None, metadata=WHERE_THERE_IS)
    # That it isn't known because the card sleeps: asking would wake it.
    asleep: bool = False
    mtu: Optional[int] = None
    driver: Optional[str] = None
    model: Optional[str] = None
    vendor: Optional[str] = None
    # Where the model comes from, when it is neither the card's own word nor
    # the system's lists: «kernel», what the kernel's source calls its number;
    # «phy», the name of the driver of the chip its cable goes to; «firmware»,
    # the chip the firmware it runs is for. Or why there is none: «unsaid»,
    # its number is given to several chips and nothing says which.
    model_source: Optional[str] = field(default=None, metadata=WHERE_THERE_IS)
    pci_slot: Optional[str] = None
    usb_port: Optional[str] = None             # «1-3»: port 3 of USB bus 1
    traffic: NetworkTraffic = field(default_factory=NetworkTraffic)

    @property
    def display_name(self) -> str:
        return self.model or self.name

    @property
    def active(self) -> bool:
        """Plugged in and with an address: the one really serving."""
        return self.up and bool(self.ipv4 or self.ipv6)

    @property
    def received_packets_fit(self) -> bool:
        return self._packets_fit(self.traffic.rx_bytes, self.traffic.rx_packets)

    @property
    def sent_packets_fit(self) -> bool:
        return self._packets_fit(self.traffic.tx_bytes, self.traffic.tx_packets)

    def _packets_fit(self, size: int, packets: int) -> bool:
        """Whether a card's packet counter counts the frames of the wire: more
        bytes per packet than fit in its MTU is a driver that counts
        aggregated frames, or miscounts. A virtual interface carries the
        kernel's aggregated packets as they are."""
        if not self.mtu or self.kind not in ("ethernet", "wifi"):
            return True
        return size <= packets * (self.mtu + FRAME_OVERHEAD)



@dataclass(frozen=True, slots=True)
class Partition:
    """A partition, with what it takes if mounted."""

    name: str                                  # nvme0n1p2
    size_bytes: Optional[int] = None
    filesystem: Optional[str] = None
    mountpoint: Optional[str] = None
    used_bytes: Optional[int] = None
    free_bytes: Optional[int] = None
    # Part of a ZFS pool (udev's `ID_FS_TYPE=zfs_member`): in use, though
    # ZFS mounts its datasets and not its partitions.
    zfs_member: bool = False

    @property
    def used_percent(self) -> Optional[float]:
        if not self.size_bytes or self.used_bytes is None:
            return None
        return round(self.used_bytes / self.size_bytes * 100, 1)

    @property
    def mounted(self) -> bool:
        return bool(self.mountpoint)


@dataclass(frozen=True, slots=True)
class Battery:
    """A laptop's battery, the part that degrades most.

    Everything in watt-hours and watts, not milliamp-hours. The kernel uses
    two conventions depending on the firmware (`charge_*` in µAh and
    `energy_*` in µWh), and mAh can't be compared between machines without
    the cell's voltage: 4000 mAh at 7.6 V and 4000 mAh at 11.4 V are very
    different batteries. Normalized on the way in so the card doesn't have
    to choose.
    """

    name: str = ""
    present: bool = True
    # A key, not the kernel's text: «Discharging» is translated, and whoever
    # looks at the card needn't read English.
    status: Optional[str] = None
    percent: Optional[float] = None

    design_wh: Optional[float] = None
    full_wh: Optional[float] = None
    now_wh: Optional[float] = None

    voltage_v: Optional[float] = None
    design_voltage_v: Optional[float] = None
    # What the firmware gave as the voltage when a pack of that nominal can't
    # have it: dropped from `voltage_v`, kept to say so.
    impossible_voltage_v: Optional[float] = None
    # What the firmware gave as the design voltage when no computer's pack
    # can have it (above 60 V): dropped from `design_voltage_v`, kept to say
    # so on the page and in the report. Not for other programs: the raw
    # value is in a dump and the report's annex.
    impossible_design_voltage_v: Optional[float] = field(default=None, metadata=REPORT_ONLY)
    # Voltage and charge both read zero: the pack isn't answering, so the
    # kernel's percentage (that zero over the capacity) isn't kept.
    zeroed: bool = False
    # Always positive: whether it charges or discharges is `status`'s to say,
    # and a sign whose meaning depends on the firmware tells nothing.
    power_w: Optional[float] = None
    # What the firmware gave as the power when the pack can't move it: dropped
    # from `power_w`, kept to say so.
    impossible_power_w: Optional[float] = None
    # Measured from how fast `energy_now` moves, the firmware giving neither
    # `power_now` nor `current_now`.
    power_from_energy: bool = False
    cycles: Optional[int] = None

    manufacturer: Optional[str] = None
    model: Optional[str] = None
    technology: Optional[str] = None
    serial: Optional[str] = None

    # The charge thresholds ASUS, Lenovo and a few others have. Charging to
    # 60 % lengthens the cell's life a good deal and hardly anyone knows their
    # laptop allows it.
    charge_start_percent: Optional[int] = None
    charge_end_percent: Optional[int] = None
    # Lenovo's conservation mode (the kernel's Long_Life charge type): the
    # charge held around 60–80 %. None when the laptop doesn't say.
    conservation_mode: Optional[bool] = None

    @property
    def health_percent(self) -> Optional[float]:
        """What's left of the capacity it left the factory with.

        The datum this card is looked at for: «87 %» says more than any other
        figure here, being the only one answering «is it dying?».
        """
        if not self.design_wh or self.full_wh is None:
            return None
        return round(self.full_wh / self.design_wh * 100, 1)

    @property
    def without_data(self) -> bool:
        """Declared by the firmware with nothing in it: no capacity, charge or
        voltage, as a battery worn out or badly seated reports itself."""
        return (self.percent is None and not self.full_wh and not self.design_wh
                and not self.now_wh and not self.voltage_v)

    @property
    def discharging(self) -> bool:
        """The machine runs on this battery."""
        return self.status == "bat.status.discharging"

    @property
    def on_charger(self) -> bool:
        """Full or held at its charge limit: it does not run on itself."""
        return self.status in ("bat.status.full", "bat.status.held", "bat.status.paused",
                               "bat.status.conservation", "bat.status.notcharging")

    @property
    def power_settling(self) -> bool:
        """Charging or discharging at 0 W can't be: after the charger goes in
        or out, the embedded controller takes a few seconds to update
        `power_now`. Not unread, and not zero: coming. A power dropped as
        impossible isn't coming."""
        return (self.status in ("bat.status.charging", "bat.status.discharging")
                and not self.power_w and not self.impossible_power_w)

    @property
    def seconds_left(self) -> Optional[int]:
        """How long it lasts at the current rate, or how long until full.

        At the current rate and not «in general»: idle gives nine hours and
        compiling two, and both are true. So it's shown next to the power
        draw, not alone.
        """
        if not self.power_w or self.now_wh is None:
            return None
        if self.status == "bat.status.charging":
            remaining = (self.full_wh or self.design_wh or 0) - self.now_wh
            return int(remaining / self.power_w * 3600) if remaining > 0 else None
        if self.discharging:
            return int(self.now_wh / self.power_w * 3600)
        return None


@dataclass(frozen=True, slots=True)
class DiskIo:
    """What has gone through the disk, and at what rate now."""

    read_bytes: int = 0
    write_bytes: int = 0
    read_ops: int = 0
    write_ops: int = 0
    read_rate_bps: Optional[float] = None
    write_rate_bps: Optional[float] = None

    @property
    def total_rate_bps(self) -> Optional[float]:
        if self.read_rate_bps is None and self.write_rate_bps is None:
            return None
        return (self.read_rate_bps or 0.0) + (self.write_rate_bps or 0.0)


@dataclass(frozen=True, slots=True)
class DiskHealth:
    """The disk's state per its own SMART counters.

    Almost none of it reads without permissions: the kernel keeps the
    diagnostic commands for the administrator because they're the same ones
    that wipe a disk. So it comes apart and may be entirely empty.
    """

    power_on_hours: Optional[int] = None
    power_cycles: Optional[int] = None
    written_bytes: Optional[int] = None        # the well-known TBW
    read_bytes: Optional[int] = None
    # How much life the SSD has left per its own wear counter, from 0 to 100.
    # Spinning disks don't have it.
    percentage_used: Optional[int] = None
    # The life left by each half of a life attribute whose halves disagree,
    # the normalized one's and the raw one's (100 minus it where the raw half
    # counts the life used): no figure then.
    life_left_disputed: Optional[tuple[int, int]] = None
    # A SATA disk whose model smartmontools' drive database doesn't know:
    # which attribute holds its life can't be told, and none is shown.
    life_family_unknown: bool = False
    # Where its life came from: ("silux", revision) for the drivedb.h Silux
    # carries, ("system", revision) for the system's, when that one is newer.
    life_source: Optional[tuple[str, Optional[int]]] = None
    spare_percent: Optional[int] = None
    unsafe_shutdowns: Optional[int] = None
    # NVMe's «Media and Data Integrity Errors»: data it couldn't give back
    # intact, since it left the factory.
    media_errors: Optional[int] = None
    # SATA's attributes 5, 197 and 198: sectors replaced by a spare, sectors
    # that can't be read now and wait to be replaced, and sectors the
    # disk's own offline scan couldn't read.
    reallocated_sectors: Optional[int] = None
    pending_sectors: Optional[int] = None
    uncorrectable_sectors: Optional[int] = None
    critical_warning: Optional[int] = None
    # A SATA disk's whole attribute table: (number, normalized, raw). The
    # names depend on the maker; the number doesn't.
    attributes: tuple[tuple[int, int, int], ...] = ()
    # Those that count a fault on almost any disk (5, 197, 198, 199) and
    # something else on this one's family (`drivedb.NO_FAULT_NAMES`).
    no_fault_attributes: tuple[int, ...] = ()
    # The write counter came out below what the disk holds: it counts in a
    # unit nobody knows, so neither it nor the read one is shown.
    counters_unit_unknown: bool = False
    # The write counter goes by 512 bytes because nothing says its unit (not
    # measured, not in smartmontools' table for this family): it's shown
    # only where what the disk holds checks it (`storage._fits_what_is_used`).
    written_unit_guessed: bool = False
    # Guessed and with nothing mounted to check it: neither counter shown.
    counters_unchecked: bool = False
    # The same for the read counter: a Crucial MX500's family lists its 246
    # and not its 247, so what it read goes by a guess.
    read_unit_guessed: bool = False
    # Its unit guessed and nothing to check it with: not shown.
    read_unchecked: bool = False

    @property
    def life_left_percent(self) -> Optional[int]:
        if self.percentage_used is None:
            return None
        return max(0, 100 - self.percentage_used)

    @property
    def healthy(self) -> Optional[bool]:
        if self.critical_warning is None:
            return None
        return self.critical_warning == 0


# The kinds of disk, in the order the pages count them.
DISK_KINDS = ("NVMe", "SSD", "HDD", "Flash", "SD", "Virtual")


# The most PCIe lanes a drive's own slot has: M.2's M key and U.2 (SFF-8639).
DRIVE_SLOT_LANES = 4


@dataclass(frozen=True, slots=True)
class Disk:
    """A storage drive."""

    name: str                                  # sda, nvme0n1
    model: Optional[str] = None
    vendor: Optional[str] = None
    firmware: Optional[str] = None
    serial: Optional[str] = None
    size_bytes: Optional[int] = None
    # HDD, SSD or NVMe. The first thing one wants to know, and in no field:
    # it's deduced from whether the disk spins and how it's connected.
    kind: Optional[str] = None
    transport: Optional[str] = None            # sata, nvme, usb…
    rotational: Optional[bool] = None
    # Behind a USB bridge whose disk answered for itself: the bridge's maker
    # («JMicron»), and the disk's own rotation (0, it doesn't spin).
    usb_bridge: Optional[str] = None
    rotation_rpm: Optional[int] = None
    logical_sector: Optional[int] = None
    physical_sector: Optional[int] = None
    scheduler: Optional[str] = None
    removable: bool = False
    pci_slot: Optional[str] = None
    link: Optional[PcieLink] = None            # NVMe only
    # The same link as the port the disk goes in publishes it: what it could
    # run at. None where it can't be read or isn't clear.
    port_link: Optional[PcieLink] = None
    # A SATA disk's own link: the speed it negotiated and the fastest its
    # IDENTIFY says it supports, in Gb/s (1.5, 3, 6).
    sata_gbps: Optional[float] = None
    sata_max_gbps: Optional[float] = None
    # The speed of the USB port a disk behind a bridge runs at, in Mb/s, and
    # the USB version the bridge declares (2.0, 2.1, 3.2): a USB 3 device at
    # USB 2's speed declares 2.1.
    usb_mbps: Optional[float] = None
    usb_version: Optional[float] = None
    temp_c: Optional[float] = None
    # The limits the drive declares (an NVMe's WCTEMP and CCTEMP, a SATA
    # disk's SCT ones through drivetemp), or None.
    temp_high_c: Optional[float] = None
    temp_critical_c: Optional[float] = None
    # Whether the drive supports discards (TRIM) and what shows they happen:
    # a partition mounted with `discard`, or the `fstrim.timer` enabled. The
    # latter is a sign, not a guarantee.
    discard: Optional[bool] = None
    discard_mounted: bool = False
    fstrim_timer: bool = False
    partitions: tuple[Partition, ...] = ()
    # Something mounted lives here and in no single partition: the whole disk,
    # a RAID, a volume group or a btrfs on several. Its space isn't read, and
    # isn't unmounted either.
    mounted_elsewhere: bool = field(default=False, metadata=WINDOW_ONLY)
    io: DiskIo = field(default_factory=DiskIo)
    health: DiskHealth = field(default_factory=DiskHealth)

    @property
    def display_name(self) -> str:
        return self.model or self.name

    def port_at_its_slot(self) -> Optional[PcieLink]:
        """`port_link` with no more lanes than a drive's slot can have.

        A processor's port may declare eight or sixteen, and M.2 and U.2
        carry four: the rest never get to the drive. A drive with more of its
        own is on a card, whose slot has at least those.
        """
        port = self.port_link
        if port is None or not port.max_width or self.link is None:
            return port
        lanes = max(DRIVE_SLOT_LANES, self.link.max_width or 0)
        return replace(port, max_width=min(port.max_width, lanes))

    @property
    def link_limit(self) -> Optional[str]:
        """What keeps an NVMe's PCIe link from more, by its two ends' figures:

        - «port» or «disk», the end that supports less than the other, with
          the link at all it can do; «both», when each falls short of the
          other in something (a two-lane 4.0 disk in a four-lane 3.0 port);
        - «below», running slower than both support; «lanes», with fewer lanes,
          whatever its speed: that one may rise under load and lanes don't;
        - None: both alike and at their most, or not known.
        """
        link, port = self.link, self.port_at_its_slot()
        if link is None or port is None or not all((
                link.current_speed_gts, link.current_width, link.max_speed_gts, link.max_width,
                port.max_speed_gts, port.max_width)):
            return None
        if link.current_width < min(link.max_width, port.max_width):
            return "lanes"
        if link.current_speed_gts < min(link.max_speed_gts, port.max_speed_gts) - 0.1:
            return "below"
        port_short = (port.max_speed_gts < link.max_speed_gts - 0.1
                      or port.max_width < link.max_width)
        disk_short = (link.max_speed_gts < port.max_speed_gts - 0.1
                      or link.max_width < port.max_width)
        if port_short and disk_short:
            return "both"
        return "port" if port_short else "disk" if disk_short else None

    @property
    def keeps_smart(self) -> bool:
        """Whether it has a SMART diagnosis to read with permissions. A
        virtual disk's would be the hypervisor's invention, and an eMMC or
        an SD card answers none: the MMC bus has no SMART."""
        return self.kind != "Virtual" and self.transport != "mmc"

    @property
    def asks_for_smart(self) -> bool:
        """Whether permissions are asked for its diagnosis. Not a flash
        drive over USB, which keeps none to answer: a pen drive asked for
        four values that, with permissions, weren't there. It is still read
        when permissions were given for another disk."""
        return self.keeps_smart and self.kind != "Flash"

    @property
    def wears_fast(self) -> bool:
        """A pen drive, a card or an eMMC, and only when it is known to be
        one: over USB an external SSD or hard disk may not say what it is."""
        return self.kind in ("Flash", "SD") or self.transport == "mmc"

    @property
    def temp_level(self) -> str:
        """`thermal.level` of `temp_c`, by the drive's limits."""
        return thermal.level(self.temp_c, self.temp_high_c, self.temp_critical_c)

    @property
    def used_bytes(self) -> Optional[int]:
        """What's used, adding up the mounted partitions."""
        used = [p.used_bytes for p in self.partitions if p.used_bytes is not None]
        return sum(used) if used else None

    @property
    def mounted_partitions(self) -> tuple[Partition, ...]:
        return tuple(p for p in self.partitions if p.mounted)


# What a value can be in each unit. Outside it, it is not of its series: a raw
# counter, another quantity. A net behind the providers' own checks, for the
# charts (`Sparkline`, in base units) and the sensors' history (a clock in MHz,
# as `Sensor` holds it).
PLAUSIBLE = {
    "%": (0.0, 100.0), "W": (0.0, 5000.0), "Hz": (0.0, 20e9), "MHz": (0.0, 20_000.0),
    "°C": (-60.0, 250.0), "B/s": (0.0, 1e12),
    # The processor test's rate: a few hundred million on the biggest machines.
    "rays/s": (0.0, 1e11),
}


def plausible(value: float, unit: str, ceiling: Optional[float] = None) -> bool:
    """Whether a value can be of a series in that unit (and under `ceiling`)."""
    low, high = PLAUSIBLE[unit]
    if ceiling is not None:
        high = min(high, ceiling)
    return low <= value <= high


class SensorKind(str, Enum):
    TEMPERATURE = "temperature"
    VOLTAGE = "voltage"
    FAN = "fan"
    POWER = "power"
    CURRENT = "current"
    ENERGY = "energy"
    CLOCK = "clock"
    USAGE = "usage"
    MEMORY = "memory"
    NETWORK = "network"
    # A transfer rate that isn't network: today, what the memory controller
    # moves. Apart from NETWORK because they share a shape and not a meaning,
    # and together they'd fall into the same branch of the tree.
    BANDWIDTH = "bandwidth"
    # What has crossed a network interface, in decimal like its rates: apart
    # from MEMORY, which is binary.
    DATA = "data"
    OTHER = "other"


# The unit a sensor kind is read in, where that unit has a plausible range.
SENSOR_UNITS = {SensorKind.TEMPERATURE: "°C", SensorKind.POWER: "W",
                SensorKind.USAGE: "%", SensorKind.CLOCK: "MHz"}


UNITS: dict[str, str] = {
    SensorKind.TEMPERATURE: "°C",
    SensorKind.VOLTAGE: "V",
    SensorKind.FAN: "RPM",
    SensorKind.POWER: "W",
    SensorKind.CURRENT: "A",
    SensorKind.ENERGY: "J",
    SensorKind.CLOCK: "MHz",
    SensorKind.USAGE: "%",
    SensorKind.MEMORY: "MiB",
    SensorKind.NETWORK: "kB/s",
    SensorKind.BANDWIDTH: "MB/s",
    SensorKind.DATA: "MB",
    SensorKind.OTHER: "",
}

class DeviceKind(str, Enum):
    """Which kind of device publishes a sensor: processor, board, disk…

    Whoever reads it knows. Deducing it later by comparing the device's name
    with one built elsewhere didn't match («Intel Core i5-10400» against the
    whole CPUID string), and those names are interface text anyway: the
    memory device comes from `_("sensor.mem")`, so in English it says
    «Memory». An order isn't decided with strings that get translated.
    """

    CPU = "cpu"
    BOARD = "board"
    MEMORY = "memory"
    GPU = "gpu"
    DISK = "disk"
    NETWORK = "network"
    POWER = "power"          # battery, adapter, ports that supply power


# The order the tree's devices are drawn in: as they're looked for, not as
# the kernel numbered them, which is hwmon's folder order and changes
# between boots. The processor first, then the board (where fans and
# voltages are looked at), then the rest.
DEVICE_ORDER: dict[str, int] = {
    DeviceKind.CPU: 0,
    DeviceKind.BOARD: 1,
    DeviceKind.MEMORY: 2,
    DeviceKind.GPU: 3,
    DeviceKind.DISK: 4,
    DeviceKind.NETWORK: 5,
    DeviceKind.POWER: 6,
}


# The branch each kind falls into within the sensor tree. Keys, not text:
# the program makes these names up to group (the kernel doesn't give them),
# so they're interface and get translated when the tree is built.
CATEGORIES: dict[str, str] = {
    SensorKind.VOLTAGE: "cat.voltage",
    SensorKind.TEMPERATURE: "cat.temperature",
    SensorKind.FAN: "cat.fan",
    SensorKind.POWER: "cat.power",
    SensorKind.CURRENT: "cat.current",
    SensorKind.ENERGY: "cat.energy",
    SensorKind.CLOCK: "cat.clock",
    SensorKind.USAGE: "cat.usage",
    SensorKind.MEMORY: "cat.memory",
    SensorKind.NETWORK: "cat.network",
    SensorKind.BANDWIDTH: "cat.bandwidth",
    SensorKind.DATA: "cat.network",
    SensorKind.OTHER: "cat.other",
}

# The order branches are shown in, from what people come to look at to what
# they consult: what runs hot, how the fans spin and how much it draws,
# before voltages and a clock per thread. With voltages first, the board's
# branch opened with nine unnamed voltages.
CATEGORY_ORDER: tuple[str, ...] = (
    "cat.temperature", "cat.fan", "cat.power", "cat.usage",
    "cat.voltage", "cat.current", "cat.clock",
    "cat.memory", "cat.network", "cat.bandwidth", "cat.energy", "cat.other",
)


# How many samples in a row a named voltage has to stay beyond its limits
# before it alarms. Counted in samples, not seconds.
VOLTAGE_ALARM_SAMPLES = 3


# What a board chip's reading can be, by kind (`Sensor.plausible`).
# No board part works below -40 °C, the coldest an industrial-grade part is
# rated for, nor above 150 °C, the hottest junction of a board's MOSFETs.
# A fan can't turn backwards (it87 answers -1 RPM when its counter reads 0),
# nor past 30 000 RPM, beyond the fastest 40 mm server fans. A board's
# voltage inputs measure from 0 V, and none reaches 30 V.
BOARD_PLAUSIBLE = {SensorKind.TEMPERATURE: (-40.0, 150.0), SensorKind.FAN: (0.0, 30_000.0),
                   SensorKind.VOLTAGE: (0.0, 30.0)}
# The ends of a signed 8-bit temperature register (it87, gigabyte_wmi: the
# kernel multiplies it by 1000 as it is): a register saturated, not a reading.
BOARD_SENTINELS = {SensorKind.TEMPERATURE: (-128.0, 127.0)}


@dataclass(frozen=True, slots=True)
class Sensor:
    """One reading from a sensor chip.

    `key` must be stable between samples: it lets minimums and maximums be
    accumulated per sensor over the session, which is the point of a
    hardware monitor over a plain viewer of current values.
    """

    key: str                        # "coretemp/temp2"
    chip: str                       # the chip's raw name: "coretemp"
    device: str                     # the device: "MSI H510M PRO-E", "Core i5-10400"
    label: str                      # "Core 0", "Vcore", "CPU Fan"
    kind: SensorKind
    value: float
    low: Optional[float] = None     # the low threshold the chip declares
    high: Optional[float] = None    # the high threshold
    critical: Optional[float] = None
    order: int = 0                  # to keep the natural order within the branch
    # The decimals its value takes, where its kind's (`render.SENSOR_DECIMALS`)
    # don't fit what it reads: a power supply's mains input in whole volts.
    decimals: Optional[int] = None
    # True when the driver doesn't say what this channel measures and the
    # name is a number set here: «Voltage 3». On a Super I/O (it87, nct67xx)
    # what reaches each input was decided by the board's designer, and the
    # kernel doesn't know. Said in the window instead of making up a name.
    unnamed: bool = False
    # True when `label` is the board maker's name for the channel, from its
    # layout's table (`db.gigabyte_channel_name`), not the driver's.
    label_from_board_table: bool = False
    # True when what's read isn't a measurement but a fixed number nobody
    # measured: 16.8 or 27.8 °C stuck in many desktop boards' `acpitz`, or 0 °C
    # on a Super I/O input with no probe. The machine publishes it, so it's
    # shown; but it says what it is, carries no thresholds and doesn't count
    # as any part's temperature.
    placeholder: bool = False
    # The chip this reading repeats, or None. A Gigabyte board's WMI
    # interface publishes the same probes as its Super I/O: the same chip
    # read by two drivers. The reading stays in the snapshot (the CSV records
    # it, the JSON has it), but the tree shows it once, the chip's, and says
    # the other driver repeats it.
    mirror_of: Optional[str] = None
    # For what fits no kind with a fixed unit, such as a transfer rate. The
    # exception, not the rule: what recurs deserves its own SensorKind.
    unit_override: Optional[str] = None
    # What kind of device publishes it, to put it in its place in the tree.
    # The board by default, where whatever's unrecognized hangs: a Super I/O
    # on no list is still a board chip.
    device_kind: str = DeviceKind.BOARD
    # What device it is, raw ("cpu", "net:eno1", "gpu:0000:03:00.0"): the
    # tree groups by this and remembers the user's folds by it. `device` is
    # its name, in the interface's language, and is only painted.
    device_key: str = ""
    # The label the chip gives, as the kernel publishes it, or None: what
    # decides on a label («Package id 0», «Vcore») looks at this, never at
    # `label`, which may be one Silux made up in the interface's language.
    chip_label: Optional[str] = None
    # On a hybrid processor, the type of the core a per-core sensor reads:
    # «performance» or «efficiency», as `CpuType.key`.
    core_type: Optional[str] = None
    # And its place among that type's cores, from 0 by core id: coretemp's
    # number is the core id, «Core 28» on a processor with eight P cores.
    core_number: Optional[int] = None
    # A memory module's sensor: its SPD chip's device on the SMBus, «0-0050».
    bus_address: Optional[str] = None
    # The maximum on the maker's sheet for a chip that declares no limit
    # (`CpuInfo.temp_sheet_high_c`): it warns, never more.
    sheet_high: Optional[float] = None
    # How many samples in a row a voltage has been beyond its limits, counted
    # by the provider that reads it (`VOLTAGE_ALARM_SAMPLES`).
    out_of_range_samples: int = 0
    # A thread's clock while it is idle (`LogicalCpu.clock_at_rest`): no
    # measurement, `value` is 0 and means nothing. Said «at rest», and kept
    # out of the extremes and the chart.
    at_rest: bool = False
    # The last one measured, only then (`LogicalCpu.last_clock_hz`), in MHz.
    last_value: Optional[float] = field(default=None, metadata=WINDOW_ONLY)

    @property
    def unit(self) -> str:
        return self.unit_override or UNITS.get(self.kind, "")

    @property
    def plausible(self) -> bool:
        """Whether its value can be one of its kind: a raw counter is not,
        nor what no board part can read (`BOARD_PLAUSIBLE`). A chip that
        isn't the board's but only hangs there for want of another device
        («chip:corsairpsu», a power supply's 230 V input) isn't held to it."""
        unit = SENSOR_UNITS.get(self.kind)
        if unit is not None and not plausible(self.value, unit):
            return False
        if (self.device_kind == DeviceKind.BOARD and self.kind in BOARD_PLAUSIBLE
                and not self.device_key.startswith("chip:")):
            low, high = BOARD_PLAUSIBLE[self.kind]
            return low <= self.value <= high and self.value not in BOARD_SENTINELS.get(
                self.kind, ())
        return True

    @property
    def gpu_core_rail(self) -> bool:
        """Whether it is a GPU core's voltage («vddgfx», or «vddc», which
        hwmon names the core too), which reads a few millivolts with the core
        switched off at rest."""
        return (self.device_kind == DeviceKind.GPU and self.kind is SensorKind.VOLTAGE
                and (self.chip_label or "").lower() in ("vddgfx", "vddc"))

    @property
    def gpu_core_clock(self) -> bool:
        """Whether it is a GPU core's clock (hwmon's «sclk»), which reads 0
        with the core switched off."""
        return (self.device_kind == DeviceKind.GPU and self.kind is SensorKind.CLOCK
                and (self.chip_label or "").lower() == "sclk")

    @property
    def gpu_memory_clock(self) -> bool:
        """Whether it is a GPU memory's clock (hwmon's «mclk»)."""
        return (self.device_kind == DeviceKind.GPU and self.kind is SensorKind.CLOCK
                and (self.chip_label or "").lower() == "mclk")

    def is_the_cores_rail(self, gpus) -> bool:
        """Whether what amdgpu labels as an APU's graphics voltage is the
        rail of the processor's cores (`Gpu.gives_vddcr_vdd`)."""
        return self.gpu_core_rail and any(
            gpu.gives_vddcr_vdd and gpu.pci_slot and self.device_key == f"gpu:{gpu.pci_slot}"
            for gpu in gpus)

    def reads_the_whole_chip(self, gpus) -> bool:
        """Whether it is the temperature of an APU whose driver reads the
        whole chip's register (`Gpu.temp_is_the_chips`): its graphics' one
        channel, temp1, labelled «edge» by amdgpu, unlabelled by radeon or by
        an older amdgpu. By the channel, not the label."""
        if (self.kind is not SensorKind.TEMPERATURE or self.chip not in ("amdgpu", "radeon")
                or self.key.rpartition("/")[2] != "temp1"):
            return False
        return any(gpu.temp_is_the_chips and gpu.pci_slot
                   and self.device_key == f"gpu:{gpu.pci_slot}" for gpu in gpus)

    @property
    def group(self) -> str:
        """The device the tree hangs it from: its key, or its name without one."""
        return self.device_key or self.device

    @property
    def category(self) -> str:
        return CATEGORIES.get(self.kind, "Otros")

    @property
    def alarm(self) -> bool:
        """Whether the reading crossed a threshold the hardware itself declares."""
        return self.alarm_level != thermal.OK

    @property
    def alarm_level(self) -> str:
        """«ok», «alto» or «crítico», per what the hardware itself says.

        Two levels and not one because they differ: `max` is where the maker
        starts to worry and `crit` where the machine shuts down on its own.
        Painting both the same colour leaves the viewer not knowing whether
        to act now or just keep an eye.
        """
        if self.kind is SensorKind.TEMPERATURE:
            return thermal.level(self.value, self.high, self.critical, self.sheet_high)
        level = self.limits_level
        # A voltage alarms only with a name, and only once it has stayed
        # beyond its limits for VOLTAGE_ALARM_SAMPLES samples: «Voltage 3» on a
        # Super I/O measures what the board's designer wired there, which no
        # one can say is wrong, and one odd reading is not a fault.
        if level != thermal.OK and self.kind is SensorKind.VOLTAGE and (
                self.unnamed or self.out_of_range_samples < VOLTAGE_ALARM_SAMPLES):
            return thermal.OK
        return level

    @property
    def limits_level(self) -> str:
        """Where this reading alone stands against the limits the chip
        declares, without waiting for it to last (`alarm_level`)."""
        if self.value is None:
            return thermal.OK
        if self.critical is not None and self.value >= self.critical:
            return thermal.CRITICAL
        if self.high is not None and self.value > self.high:
            return thermal.HIGH
        if self.low is not None and self.value < self.low:
            return thermal.HIGH
        return thermal.OK


@dataclass(frozen=True, slots=True)
class DriverHint:
    """A kernel module that would give more sensors and isn't loaded.

    On Linux a hardware monitor isn't limited by what it can read but by the
    drivers that are loaded. Detecting and saying it beats any extra sensor.
    """

    module: str
    provides: str
    command: str
    caution: str = ""
    # What it gives is already read another way: its notice is no warning.
    already_read: bool = field(default=False, metadata=WINDOW_ONLY)


@dataclass(frozen=True, slots=True)
class SupplyAlarm:
    """Whether the board gets the voltage it needs, as its firmware says."""

    low: bool                          # now, since the kernel's last look
    seen: bool                         # in any reading since Silux was opened


@dataclass(frozen=True, slots=True)
class PiFirmware:
    """What a Raspberry Pi's firmware answers (`providers/pi_firmware.py`)."""

    installed_bytes: Optional[int] = None      # by the board's revision code
    arm_bytes: Optional[int] = None            # the part of it for Linux
    gpu_bytes: Optional[int] = None            # and what the graphics keep
    # What it is doing about the heat or the voltage, by `pi_firmware.STATES`;
    # None if it didn't say. Since it started, only what it remembers: the
    # kernel's driver asks it every two seconds to forget.
    now: Optional[tuple[str, ...]] = None
    since_boot: Optional[tuple[str, ...]] = None


# --------------------------------------------------------------------------
# Snapshot
# --------------------------------------------------------------------------


def spd_adds_up_to(spd, usable: Optional[int]) -> bool:
    """Whether these SPD chips' capacities add up to the usable memory at
    least, where it is known (`Snapshot.spd_accounts_for_all_memory`)."""
    return not usable or sum(i.capacity_bytes for i in spd if i.capacity_bytes) >= usable


@dataclass(frozen=True, slots=True)
class Snapshot:
    monotonic_ns: int
    cpu: CpuInfo
    board: Board = field(default_factory=Board)
    system: System = field(default_factory=System)
    modules: tuple[MemoryModule, ...] = ()
    spd: tuple[SpdInfo, ...] = ()
    memory_array: Optional[MemoryArray] = None
    memory_traffic: Optional[MemoryTraffic] = None
    gpus: tuple[Gpu, ...] = ()
    network: tuple[NetworkInterface, ...] = ()
    disks: tuple[Disk, ...] = ()
    batteries: tuple[Battery, ...] = ()
    pci_devices: tuple[PciDevice, ...] = ()
    platform: Platform = field(default_factory=Platform)
    usb_devices: tuple[UsbDevice, ...] = ()
    # The outputs of a USB display adapter (DisplayLink's evdi): a DRM card
    # each, but no graphics card. The working GPU draws what they show.
    usb_display_outputs: tuple[Display, ...] = ()
    sound_cards: tuple[SoundCard, ...] = ()
    cameras: tuple[Camera, ...] = ()
    bluetooth: tuple[BluetoothAdapter, ...] = ()
    privileged: PrivilegedState = field(default_factory=PrivilegedState)
    sensors: tuple[Sensor, ...] = ()
    supply: Optional[SupplyAlarm] = field(default=None, metadata=WHERE_THERE_IS)
    pi_firmware: Optional[PiFirmware] = field(default=None, metadata=WHERE_THERE_IS)
    driver_hints: tuple[DriverHint, ...] = ()
    capabilities: frozenset[str] = frozenset()
    notes: tuple[Note, ...] = ()
    failures: tuple[Failure, ...] = ()
    # Only in the window's report (`MainWindow.for_the_report`).
    update_check: Optional[UpdateCheck] = None
    # The collector's first snapshot: what comes from two readings (usage,
    # power, transfer rates) has only its baseline, and is still coming.
    first_reading: bool = False

    def sensor_tree(self) -> dict[str, dict[str, tuple[Sensor, ...]]]:
        """Device → category → sensors, in the order they're drawn.

        How HWMonitor and HWiNFO present the data, and not by chance:
        grouping by device and then by quantity lets one look at «what the
        board does» or «what temperatures there are» without reading it all.
        """
        tree: dict[str, dict[str, list[Sensor]]] = {}
        kinds: dict[str, str] = {}
        names: dict[str, str] = {}
        for sensor in self.sensors:
            if sensor.mirror_of:
                continue                # the same reading through another driver: once
            # By its raw key, not its name: names are in the interface's
            # language, and the user's folds are kept by this.
            tree.setdefault(sensor.group, {}).setdefault(sensor.category, []).append(sensor)
            kinds.setdefault(sensor.group, sensor.device_kind)
            names.setdefault(sensor.group, sensor.device)

        ordered: dict[str, dict[str, tuple[Sensor, ...]]] = {}
        # Ordered by name, which is painting: alphabetical in the reader's language.
        for device in sorted(tree, key=lambda d: self._device_order(names[d], kinds[d])):
            categories = tree[device]
            ordered[device] = {
                # By chip and, within it, in its order: a board publishing the
                # same probes two ways (its Super I/O and its WMI interface)
                # showed them interleaved. The filler ones go last.
                name: tuple(sorted(categories[name],
                                   key=lambda s: (s.placeholder, s.chip, s.order, s.label)))
                for name in CATEGORY_ORDER
                if name in categories
            }
        return ordered

    @staticmethod
    def _device_order(device: str, kind: str) -> tuple[int, str]:
        """The order each device of the sensor tree is drawn in.

        Without it they come in the kernel's order, hwmon's folders: an
        arbitrary number that changes between boots. They're sorted as
        they're looked for (processor first, then the board), not as the
        system numbered them. The kind comes with each sensor, since the
        provider already resolved it when reading.
        """
        return (DEVICE_ORDER.get(kind, DEVICE_ORDER[DeviceKind.BOARD]), device)

    @staticmethod
    def device_name(categories: dict) -> str:
        """The name of a `sensor_tree` device, whose key is raw: its sensors'."""
        return next(iter(categories.values()))[0].device

    def notes_for(self, prefix: str) -> tuple[Note, ...]:
        return tuple(n for n in self.notes if n.path.startswith(prefix))

    @property
    def permission_notes(self) -> tuple[Note, ...]:
        """What's missing and is fixed by giving permissions, in the snapshot's
        order.

        Only what the helper can read on this machine: a permission note
        without `what` is a file that won't open, which a password doesn't
        solve; and without a helper there's nobody to ask. Counting too many
        here puts up a button that doesn't fix what it announces.
        """
        if not self.privileged.supported:
            return ()
        return tuple(n for n in self.notes if n.need is Need.ROOT and n.what)

    @property
    def modules_unlisted(self) -> bool:
        """Whether the firmware's table lists memory slots and leaves every
        one empty on a machine that has memory: some old BIOSes give each a
        size of 0, which the specification reads as «no module». Then which
        modules there are isn't known, and «0 modules» would be false."""
        return (bool(self.modules) and not any(m.populated for m in self.modules)
                and bool(self.system.memory.total_bytes))

    @property
    def installed_memory_bytes(self) -> Optional[int]:
        """Installed memory: the modules' sum, not what the kernel sees.

        `system.memory.total_bytes` is the usable amount (`MemTotal`): what's
        installed minus what the firmware, the kernel and integrated graphics
        keep. It comes from the firmware's table (with permissions) or else
        the SPD. Without either it isn't known, and it isn't guessed: the
        memory by blocks in `/sys/devices/system/memory` leaves out what
        integrated graphics reserve.
        """
        modules = [m.size_bytes for m in self.modules if m.populated and m.size_bytes]
        if modules:
            return sum(modules)
        if self.pi_firmware is not None and self.pi_firmware.installed_bytes:
            return self.pi_firmware.installed_bytes
        spd = [i.capacity_bytes for i in self.spd if i.capacity_bytes]
        if not spd or not self.spd_accounts_for_all_memory:
            return None
        return sum(spd)

    @property
    def spd_accounts_for_all_memory(self) -> bool:
        """Whether the SPD chips add up to the usable memory at least. Memory
        soldered on the board has none, and installed is never less than
        usable."""
        return spd_adds_up_to(self.spd, self.system.memory.total_bytes)

    @property
    def working_gpu(self) -> Optional[int]:
        """The index of the working graphics card, the one summarized.

        Not the list's first: the order is `cardN`'s, and on a gaming laptop
        the integrated one is often `card0`, so Home said the machine «has»
        integrated graphics. Nor just `boot_vga`, the one the firmware booted
        with, which on a laptop is the integrated one.

        The awake dedicated card, if any: the one that draws on a desktop and
        is used when gaming. Of two, the one with a monitor connected, then
        the boot one: a second card can be kept for a virtual machine. If the
        dedicated card sleeps, the awake one, which is the one working. If all
        sleep or it isn't known, the boot one, and failing that the first. A
        card no driver talks to (on the bus, with no driver and no DRM node)
        does not work, awake or not.
        """
        if not self.gpus:
            return None
        awake = [i for i, g in enumerate(self.gpus)
                 if not g.resting and (g.driver or g.drm_node)]
        dedicated = [i for i in awake if self.gpus[i].integrated is False]
        if dedicated:
            # max() keeps the first of equals: the cardN order decides last.
            return max(dedicated, key=lambda i: (
                any(d.connected for d in self.gpus[i].displays), self.gpus[i].primary))
        for i in awake:
            if self.gpus[i].primary:
                return i
        if awake:
            return next((i for i in awake if not self.gpus[i].display_only), awake[0])
        for i, g in enumerate(self.gpus):
            if g.primary:
                return i
        return 0

    @property
    def driverless_usb(self) -> tuple["UsbDevice", ...]:
        """The USB devices none of whose interfaces has a driver bound."""
        return tuple(u for u in self.usb_devices if u.without_driver and not u.is_hub)

    @property
    def driverless_pci(self) -> tuple["PciDevice", ...]:
        """The PCI devices worth a driver that have none bound. A function
        of a device whose other function has its driver isn't one: a
        graphics card's second function needs none of its own."""
        def device(slot: str) -> str:
            return slot.rsplit(".", 1)[0]

        driven = {device(d.slot) for d in self.pci_devices if d.driver}
        return tuple(d for d in self.pci_devices
                     if not d.driver and device(d.slot) not in driven)

    def not_on_this_platform(self, path: str) -> bool:
        """Whether a note says `path` is something this kind of machine
        doesn't have: there is nothing to ask permissions for."""
        return any(note.path == path and note.need is Need.PLATFORM for note in self.notes)

    def permission_note(self, path: str) -> Optional[Note]:
        """The permission note that field holds, if any.

        To paint a padlock where the datum would go: the page asks for the
        field (`gpus.0.usage`), and the note can be its own or the whole
        part's, `gpus.0`. What's missing for another reason has no padlock.
        """
        for note in self.permission_notes:
            if path == note.path or path.startswith(note.path + "."):
                return note
        return None

    def gpu_power_lock(self, index: int) -> Optional[Note]:
        """The permission note a GPU's power waits for, or None.

        Only an Intel GPU in the processor's: its power is RAPL's PP1, which
        goes with the processor's permission (`providers/rapl.py`). Its
        usage's padlock said nothing of it: a chipset GPU's, with no RAPL to
        read, wore one too. Home and Graphics ask here.
        """
        gpu = self.gpus[index]
        if (gpu.power_w is not None or gpu.resting or gpu.built_in != "cpu"
                or gpu.vendor != "Intel"):
            return None
        return self.permission_note("cpu.power")


def without_last_clocks(snapshot: Snapshot) -> Snapshot:
    """`snapshot` without what its idle threads ran at before: a report is a
    photo, and a figure of another moment would read as one of that."""
    cpu = snapshot.cpu
    return replace(
        snapshot,
        cpu=replace(cpu,
                    types=tuple(replace(t, clocks=replace(t.clocks, last_hz=None))
                                for t in cpu.types),
                    logical=tuple(replace(c, last_clock_hz=None) for c in cpu.logical)),
        sensors=tuple(replace(s, last_value=None) if s.at_rest else s
                      for s in snapshot.sensors))


def to_jsonable(obj: Any) -> Any:
    """Turn the model into structures `json` can serialize.

    Written by hand instead of using `dataclasses.asdict` because the
    computed properties (multipliers, totals) must be included and the sets
    sorted so the output is stable between runs. What is only for the report
    (`REPORT_ONLY`) or only for the window (`WINDOW_ONLY`) is left out.
    """
    if is_dataclass(obj) and not isinstance(obj, type):
        out: dict[str, Any] = {}
        for f in fields(obj):
            if f.metadata.get("report_only") or f.metadata.get("window_only"):
                continue
            if f.metadata.get("where_there_is") and not getattr(obj, f.name):
                continue
            out[f.name] = to_jsonable(getattr(obj, f.name))
        for extra in _COMPUTED.get(type(obj).__name__, ()):
            out[extra] = to_jsonable(getattr(obj, extra))
        return out
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, (frozenset, set)):
        return sorted(obj)
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    return obj


_COMPUTED: dict[str, tuple[str, ...]] = {
    "Cache": ("total_bytes",),
    "Clocks": ("multiplier", "base_multiplier", "min_multiplier",
               "max_multiplier", "max_turbo_multiplier", "turbo_headroom_hz"),
    "Power": ("load_percent",),
    "GpuMemory": ("used_percent", "resizable_bar"),
    "PcieLink": ("fewer_lanes_at_full_speed", "generation", "max_generation",
                 "device_max_generation", "downgraded"),
    "Display": ("resolution", "preferred_resolution"),
    "Edid": ("diagonal_inches", "refresh_range",
             "refresh_summary", "best_mode"),
    "VideoMode": ("label",),
    "Gpu": ("display_name", "pci_id", "subsystem_id", "connected_displays", "temp_level",
            "built_in", "temp_is_the_chips", "codecs_decode_only",
            "patented_codecs_left_out", "memory_average_hz"),
    "WifiLink": ("band_ghz", "channel"),
    "NetworkTraffic": ("dropped", "errors", "total_bytes", "total_rate_bps", "problems"),
    "NetworkInterface": ("display_name", "active", "received_packets_fit",
                         "sent_packets_fit"),
    "Partition": ("used_percent", "mounted"),
    "DiskIo": ("total_rate_bps",),
    "DiskHealth": ("life_left_percent", "healthy"),
    "Disk": ("display_name", "used_bytes", "mounted_partitions", "temp_level", "link_limit"),
    "CpuInfo": ("total_cores", "total_threads", "package_power_w", "temperature_c",
                "cores_temp_c", "in_virtual_machine", "temp_level"),
    "Sensor": ("unit", "plausible", "group", "category", "alarm", "alarm_level",
               "limits_level"),
    "Board": ("display_name",),
    "MemoryModule": ("has_ecc", "underclocked", "rated_mts", "stock_mts", "running_mts", "in_a_slot",
                     "soldered_by", "maker", "maker_from_firmware", "part", "part_from_firmware",
                     "rated_from_firmware", "voltage_mv", "nominal_voltage_mv",
                     "voltage_from_firmware",
                     "above_jedec", "ranks"),
    "SpdInfo": ("rated_mts", "stock_mts"),
    "Timings": ("summary",),
    "System": ("harmless_kernel_errors",),
    "Memory": ("used_bytes", "used_percent", "cache_bytes", "apps_bytes",
               "swap_used_bytes", "swap_used_percent"),
}
