"""Topology, caches and clocks from /sys/devices/system/cpu.

The most reliable source there is: the kernel writes it, it needs no
permissions and works the same on x86, ARM and RISC-V. It covers nearly all
of the CPU page except the processor's identity, which only CPUID knows.
"""

from __future__ import annotations

import dataclasses
import glob
import os
import pathlib
import re
from typing import Optional

from .. import features, kernel, rawcpuid, sysroot
from ..i18n import _
from ..model import Cache, Clocks, Need
from . import armcpu, devicetree
from .base import Draft, Provider, mean, parse_cpu_list, parse_size, read_int, read_text
from .turbo import policies_boost

SYS_CPU = "/sys/devices/system/cpu"
PLATFORM_PROFILE = "/sys/firmware/acpi/platform_profile"
OLD_MICROCODE = f"{SYS_CPU}/vulnerabilities/old_microcode"

# Intel's hybrid CPUs get one PMU per core type from the kernel: the cleanest
# way to tell which logical CPU is a P core and which an E core. An Arrow
# Lake-H's low-power E cores have their own since Linux 6.13 («perf/x86/intel:
# Add PMU support for ArrowLake-H», `cpu_lowpower`); before it they went with
# the E cores, as a Meteor Lake's still do.
HYBRID_PMUS = (
    ("/sys/devices/cpu_core", "performance"),
    ("/sys/devices/cpu_atom", "efficiency"),
    ("/sys/devices/cpu_lowpower", "low_power"),
)

_CACHE_KINDS = {"data": "data", "instruction": "instruction", "unified": "unified"}


def online_cpus() -> tuple[int, ...]:
    cpus = parse_cpu_list(read_text(f"{SYS_CPU}/online"))
    if cpus:
        return cpus
    # Fallback: without `online`, count the cpuN folders.
    found = []
    for entry in pathlib.Path(sysroot.path(SYS_CPU)).glob("cpu[0-9]*"):
        if entry.name[3:].isdigit():
            found.append(int(entry.name[3:]))
    return tuple(sorted(found)) or (0,)


def brands_by_package() -> dict[int, str]:
    """Each package's name, as /proc/cpuinfo writes its first thread's."""
    brands: dict[int, str] = {}
    name = None
    for line in (read_text("/proc/cpuinfo") or "").splitlines():
        field, _sep, value = (part.strip() for part in line.partition(":"))
        if field == "model name":
            name = value
        elif field == "physical id" and value.isdecimal() and name:
            brands.setdefault(int(value), name)
    return brands


# AMD's heterogeneous cores (Zen 5 and Zen 5c on Strix Point) as the kernel
# tells them apart in Linux 7.0: leaf 0x80000026 sets EAX bit 30 when the
# cores differ (X86_FEATURE_AMD_HTR_CORES, scattered.c) and gives each core's
# type in EBX bits 31:28, 0 for performance and 1 for efficiency
# (`amd_type` in processor.h, read by topology_amd.c). The kernel shows it
# only in debugfs, to root.
AMD_TOPOLOGY_LEAF = 0x8000_0026
AMD_HETEROGENEOUS = 1 << 30
AMD_CORE_TYPES = {0: "performance", 1: "efficiency"}


def _amd_cores(cpus: tuple[int, ...]) -> dict[str, list[int]]:
    """Split an AMD's CPUs by the core type each one reports.

    Empty unless the processor says its cores differ and every CPU answers a
    known type: an unknown one is not guessed. Asked of each CPU pinned to
    it, so a dump records each answer.
    """
    from ..rawcpuid import CpuidError, CpuidReader, is_supported, pinned

    if not is_supported():
        return {}
    try:
        reader = CpuidReader()
    except CpuidError:
        return {}
    try:
        if reader.vendor_id != "AuthenticAMD" or not reader.supports(AMD_TOPOLOGY_LEAF):
            return {}
        groups: dict[str, list[int]] = {}
        for cpu in cpus:
            with pinned(cpu):
                eax, ebx, _ecx, _edx = reader(AMD_TOPOLOGY_LEAF)
            if not eax & AMD_HETEROGENEOUS:
                return {}
            kind = AMD_CORE_TYPES.get((ebx >> 28) & 0xF)
            if kind is None:
                return {}
            groups.setdefault(kind, []).append(cpu)
    except CpuidError:
        return {}
    finally:
        reader.close()
    return groups if len(groups) == 2 else {}


def _l3_sharers(cpu: int) -> set[int]:
    """The CPUs that share this one's L3; none where it has no L3."""
    for entry in pathlib.Path(sysroot.path(f"{SYS_CPU}/cpu{cpu}/cache")).glob("index*"):
        if read_int(f"{entry}/level") == 3:
            return set(parse_cpu_list(read_text(f"{entry}/shared_cpu_list")))
    return set()


# The first kernel whose list tells apart the platforms of one signature
# (7989c3934134). Before, it asked every processor for the newest revision of
# any of them, and called old some that were up to date.
MICROCODE_BY_PLATFORM = (7, 1)
# A revision with it is a debug one, which the kernel calls old whatever its
# list says (`cpu_has_old_microcode`, arch/x86/kernel/cpu/common.c).
DEBUG_MICROCODE = 1 << 31


def newer_microcode(revision: Optional[str]) -> bool:
    """Whether the kernel knows of a newer microcode than `revision`, the one
    loaded, in its list of Intel's releases (Documentation/admin-guide/
    hw-vuln/old_microcode.rst). False says nothing: it is also every
    processor not on the list, a virtual machine («Unknown») and a kernel
    that can't be trusted on it."""
    version = kernel.running()
    if version is None or version < MICROCODE_BY_PLATFORM:
        return False
    if not (read_text(OLD_MICROCODE) or "").startswith("Vulnerable"):
        return False
    try:
        return not int(revision or "", 16) & DEBUG_MICROCODE
    except ValueError:
        return False


def core_of(cpu: int) -> int:
    """Which physical core a CPU is a thread of: its `core_id`; where CPUID
    doesn't number them, the first of its threads.

    With a device tree the kernel counts the cores of each cluster from 0
    (`parse_cluster`, drivers/base/arch_topology.c, Linux 7.4): a Snapdragon
    of 4 + 3 + 3 has three cores 0, and big and little ones repeat theirs. Which
    CPUs are threads of one core it says apart (`core_cpus_list`, before 5.3
    `thread_siblings_list`), and few ARM cores have more than one: where
    neither is there, as in a dump from before they were read, it is taken
    for a core."""
    here = f"{SYS_CPU}/cpu{cpu}/topology"
    if features.is_x86(rawcpuid.machine()):
        core = read_int(f"{here}/core_id")
        return core if core is not None else cpu
    return min((*(parse_cpu_list(read_text(f"{here}/core_cpus_list"))
                  or parse_cpu_list(read_text(f"{here}/thread_siblings_list"))), cpu))


class SysfsTopology(Provider):
    """CPUs by core type and socket, and the cache hierarchy."""

    name = "sysfs-topology"
    provides = "cpu.topology"
    static = True

    def available(self) -> bool:
        return os.path.isdir(sysroot.path(SYS_CPU))

    def unavailable_reason(self):
        if self.available():
            return None
        return ("cpu.topology", Need.PLATFORM,
                _("prov.cpu.nosysfs"), _("prov.cpu.nosysfs.hint"), "",
                _("prov.missing.detail").format(ruta="/sys/devices/system/cpu"))

    def collect(self, draft: Draft) -> None:
        draft.capabilities.add("sysfs-cpu")
        cpus = online_cpus()

        by_type, disagreement = self._classify(cpus)
        if disagreement:
            draft.note("report.cpu.lowpower", Need.HARDWARE, _("prov.cpu.lowpower.disagree"),
                       "", detail=disagreement, key="prov.cpu.lowpower.disagree")
        draft.hybrid = len(by_type) > 1

        address_bits = physical_address_bits()
        level = features.x86_64_level(common_flags())
        packages: set[int] = set()
        without_size = False
        for key, members in by_type.items():
            entry = draft.type_for(key)
            entry["x86_64_level"] = level
            entry["physical_address_bits"] = address_bits
            entry["cpus"] = list(members)
            entry["threads"] = len(members)

            # A physical core is its package, die and core_id: the PMUs list
            # threads, and core_id alone may repeat on another die.
            cores: set[tuple[int, int, int]] = set()
            for index in members:
                package_id = read_int(f"{SYS_CPU}/cpu{index}/topology/physical_package_id") or 0
                die_id = read_int(f"{SYS_CPU}/cpu{index}/topology/die_id") or 0
                core_id = core_of(index)
                packages.add(package_id)
                cores.add((package_id, die_id, core_id))
                draft.dies[index] = (package_id, die_id)

                cpu = draft.cpu(index)
                cpu["core_id"] = core_id
                cpu["package_id"] = package_id
                cpu["type_key"] = key

            entry["cores"] = len(cores) or len(members)
            entry["smt"] = entry["threads"] > entry["cores"]
            entry["caches"] = self._caches_for(members)
            if not entry["caches"] and glob.glob(
                    sysroot.path(f"{SYS_CPU}/cpu{members[0]}/cache/index*/level")):
                # The levels there are and not their size: an ARM core says
                # the first, and the second is the firmware's to say, in the
                # device tree or the ACPI's PPTT (arch/arm64/kernel/cacheinfo.c).
                without_size = True
            entry["microcode"] = self._microcode(members[0])
            entry["microcode_old"] = newer_microcode(entry["microcode"])
            entry["clocks"] = self._static_clocks(members[0])

        draft.sockets = devicetree.sockets() or len(packages) or 1
        if draft.sockets > 1:
            brands = brands_by_package()
            if len(set(brands.values())) > 1:
                draft.brands = tuple(brands[package] for package in sorted(brands))
        if without_size:
            draft.note("cpu.caches", Need.HARDWARE, _("prov.caches.nosize"),
                       _("prov.caches.nosize.hint"))

    # -- internals ----------------------------------------------------------

    @staticmethod
    def _classify(cpus: tuple[int, ...]) -> tuple[dict[str, list[int]], Optional[str]]:
        """The CPUs by core type, and where the PMU and the caches disagree
        on the LP-E cores, what each said."""
        buckets: dict[str, list[int]] = {}
        for path, key in HYBRID_PMUS:
            members = [c for c in parse_cpu_list(read_text(f"{path}/cpus")) if c in cpus]
            if members:
                buckets[key] = members

        disagreement = SysfsTopology._low_power_by_cache(buckets)
        assigned = {c for members in buckets.values() for c in members}
        leftover = [c for c in cpus if c not in assigned]
        if leftover:
            # Without per-type PMUs there is one type. With them this shouldn't
            # happen, but a CPU the kernel left out mustn't get lost.
            buckets["general" if not buckets else "other"] = leftover

        if len(buckets) == 1 and "general" in buckets:
            # An ARM big.LITTLE is as hybrid as a 12th-gen Intel, but the kernel
            # publishes no PMU per type. It does say which core each CPU is,
            # which splits them just the same.
            if split := armcpu.core_types(tuple(buckets["general"])):
                return split, None
            # AMD publishes no PMU per type either: each core says which it is.
            if split := _amd_cores(tuple(buckets["general"])):
                return split, None
        return buckets or {"general": list(cpus)}, disagreement

    @staticmethod
    def _low_power_by_cache(buckets: dict[str, list[int]]) -> Optional[str]:
        """An Intel's low-power E cores, by its caches: the E cores that
        share no L3 with the P cores. They sit on another tile (Meteor
        Lake's and Arrow Lake-U/H's SoC tile, Lunar Lake's low-power
        island) and have no L3, or their own; Intel's sheets call them LP
        E-cores. Before Linux 6.13 the kernel gives them no PMU of their
        own (`cpu_lowpower`, Arrow Lake-H only), and they came out as E.

        With that PMU, both have to agree; where they don't, no core is
        called LP-E, and what each said is returned for the report."""
        p_cores = set(buckets.get("performance", ()))
        e_cores = buckets.get("efficiency", [])
        # Without the P cores' L3 in sysfs there is nothing to compare with.
        if not p_cores or not e_cores or not _l3_sharers(min(p_cores)):
            return None
        by_cache = sorted(c for c in e_cores + buckets.get("low_power", [])
                          if not p_cores & _l3_sharers(c))
        by_pmu = sorted(buckets.get("low_power", []))
        if "low_power" not in buckets:
            if by_cache:
                # On a Lunar Lake that is every E core: 4 P + 4 LP-E.
                if e_cores := [c for c in e_cores if c not in by_cache]:
                    buckets["efficiency"] = e_cores
                else:
                    del buckets["efficiency"]
                buckets["low_power"] = by_cache
        elif by_cache != by_pmu:
            buckets["efficiency"] = sorted(e_cores + buckets.pop("low_power"))
            return (f"cpu_lowpower: {','.join(map(str, by_pmu))}; "
                    f"without the P cores' L3: {','.join(map(str, by_cache)) or 'none'}")
        return None

    @staticmethod
    def _caches_for(cpus: list[int]) -> list[Cache]:
        # A shared cache shows up in every CPU sharing it, so caches are
        # deduplicated by that set of CPUs.
        seen: dict[tuple, set[frozenset[int]]] = {}
        for index in cpus:
            cache_dir = pathlib.Path(sysroot.path(f"{SYS_CPU}/cpu{index}/cache"))
            if not cache_dir.is_dir():
                continue
            for entry in sorted(cache_dir.glob("index*")):
                level = read_int(f"{entry}/level")
                kind_raw = (read_text(f"{entry}/type") or "").lower()
                size = parse_size(read_text(f"{entry}/size"))
                if level is None or size is None:
                    continue
                shared = frozenset(parse_cpu_list(read_text(f"{entry}/shared_cpu_list")) or (index,))
                key = (
                    level,
                    _CACHE_KINDS.get(kind_raw, kind_raw or "unified"),
                    size,
                    read_int(f"{entry}/ways_of_associativity"),
                    read_int(f"{entry}/coherency_line_size"),
                    read_int(f"{entry}/number_of_sets"),
                )
                seen.setdefault(key, set()).add(shared)

        caches = []
        own = set(cpus)
        for (level, kind, size, ways, line, sets), shared_sets in seen.items():
            groups = sorted((tuple(sorted(g)) for g in shared_sets), key=lambda g: g[0])
            # An L1 or L2 belongs to a core or a module, which is of one type:
            # a hand-built 6.18 had a 225H's P core share its L1 with an E
            # core. What it says is shared isn't, and how much is unknown.
            if level <= 2 and any(not own.issuperset(g) for g in groups):
                caches.append(Cache(level=level, kind=kind, size_bytes=size, ways=ways,
                                    line_bytes=line, sets=sets, instances=len(groups),
                                    shared_by=None))
                continue
            caches.append(Cache(
                level=level,
                kind=kind,
                size_bytes=size,
                ways=ways,
                line_bytes=line,
                sets=sets,
                instances=len(groups),
                shared_by=len(groups[0]) if groups else 1,
                instance_cpus=tuple(groups),
            ))
        caches.sort(key=lambda c: (c.level, c.kind))
        return caches

    @staticmethod
    def _microcode(cpu_index: int) -> str | None:
        raw = read_text(f"{SYS_CPU}/cpu{cpu_index}/microcode/version")
        return raw or None

    @staticmethod
    def _static_clocks(cpu_index: int) -> Clocks:
        freq = f"{SYS_CPU}/cpu{cpu_index}/cpufreq"
        khz = lambda name: (lambda v: v * 1000 if v else None)(read_int(f"{freq}/{name}"))
        # Only what truly doesn't change. The effective ceiling and the
        # governor are reread every sample: desktop power profiles change them
        # without notice.
        return Clocks(
            min_hz=khz("cpuinfo_min_freq"),
            base_configured_hz=khz("base_frequency"),
            driver=read_text(f"{freq}/scaling_driver"),
        )


# Where each thread's frequency comes from, most reliable first, per
# Documentation/admin-guide/pm/cpufreq.rst:
#
# - `cpuinfo_avg_freq`: the average the hardware measures over a few
#   milliseconds (APERF/MPERF on x86, AMU on ARM). Missing where it can't be
#   measured. On ARM it fails on a long-idle thread (EAGAIN), and then the
#   next source is tried; on x86 it doesn't fail but gives the same fill-in
#   as `scaling_cur_freq` (`rest_fill_in_khz`).
# - `scaling_cur_freq`: «in most cases, the last P-state the driver asked
#   for», not necessarily what it runs at. On Intel the kernel keeps it close
#   to the real figure, and the two agree to within a few kHz; on AMD that
#   hasn't been checked.
# - `cpuinfo_cur_freq`: the hardware's, but nearly always root-only.
FREQUENCY_SOURCES = ("cpuinfo_avg_freq", "scaling_cur_freq", "cpuinfo_cur_freq")


def rest_fill_in_khz(cpu: int) -> Optional[int]:
    """What the kernel gives for a thread idle for over 20 ms instead of a
    measurement, when that is a fixed number.

    On x86 both sources fall back to `cpufreq_quick_get()` for a sample older
    than `MAX_SAMPLE_AGE` (arch/x86/kernel/cpu/aperfmperf.c), which, for a
    driver with `setpolicy` and no `.get`, is `policy->cur`. amd-pstate-epp
    sets it to the policy's minimum, and active intel_pstate to the
    processor's (drivers/cpufreq/amd-pstate.c, intel_pstate.c; Linux 7.3).
    APERF/MPERF never lands on that exact kHz. Passive drivers keep the last
    request there, which has no fixed value, but under two governors: on
    passive amd-pstate the request stays as asked (`amd_pstate_update_freq`),
    and performance always asks for the policy's maximum and powersave for
    its minimum (cpufreq_performance.c, cpufreq_powersave.c). Other passive
    drivers round the request to their own steps: None.
    """
    freq = f"{SYS_CPU}/cpu{cpu}/cpufreq"
    driver = read_text(f"{freq}/scaling_driver")
    if driver == "amd-pstate-epp":
        return read_int(f"{freq}/scaling_min_freq")
    if driver == "intel_pstate":
        return read_int(f"{freq}/cpuinfo_min_freq")
    if driver == "amd-pstate":
        governor = read_text(f"{freq}/scaling_governor")
        if governor == "performance":
            return read_int(f"{freq}/scaling_max_freq")
        if governor == "powersave":
            return read_int(f"{freq}/scaling_min_freq")
    return None


CPUINFO = "/proc/cpuinfo"


def common_flags() -> frozenset[str]:
    """The `flags` of /proc/cpuinfo every processor has: a program may run on
    any of them. They are the ones the kernel leaves usable, not all CPUID
    declares: one started with AVX turned off doesn't list it."""
    common: Optional[set[str]] = None
    for line in (read_text(CPUINFO) or "").splitlines():
        key, _sep, value = line.partition(":")
        if key.strip() == "flags":
            flags = set(value.split())
            common = flags if common is None else common & flags
    return frozenset(common or ())


_VENDOR_ID = re.compile(r"^vendor_id\s*:\s*(\S+)", re.M)


def cpu_vendor_id() -> Optional[str]:
    """The processor's maker as x86's /proc/cpuinfo names it («AuthenticAMD»);
    None on the architectures that don't."""
    found = _VENDOR_ID.search(read_text(CPUINFO) or "")
    return found.group(1) if found else None


_ADDRESS_SIZES = re.compile(r"^address sizes\s*:\s*(\d+) bits physical", re.M)


def physical_address_bits() -> Optional[int]:
    """From «address sizes : 48 bits physical, 48 bits virtual», x86's: CPUID
    0x80000008, less the bits memory encryption takes where the BIOS turned
    it on (`early_detect_mem_encrypt` on AMD, `detect_tme_early` on Intel).
    A guest's is its hypervisor's, not the processor's: None."""
    if "hypervisor" in common_flags():
        return None
    found = _ADDRESS_SIZES.search(read_text(CPUINFO) or "")
    return int(found.group(1)) if found else None


def cpuinfo_mhz() -> dict[int, float]:
    """Each processor's `cpu MHz` from /proc/cpuinfo.

    Present even without a frequency driver: on x86 the kernel gives a busy
    thread's APERF/MPERF measurement, and the TSC frequency otherwise
    (`arch_freq_get_on_cpu`).
    """
    found: dict[int, float] = {}
    processor = None
    for line in (read_text(CPUINFO) or "").splitlines():
        key, _sep, value = line.partition(":")
        key = key.strip()
        try:
            if key == "processor":
                processor = int(value)
            elif key == "cpu MHz" and processor is not None:
                found[processor] = float(value)
        except ValueError:
            continue
    return found


def _kernel_ceiling_khz(cpu: int) -> Optional[int]:
    """The ceiling the kernel applies to a CPU: the hardware's
    (`cpuinfo_max_freq`) or, lower, the policy's (`scaling_max_freq`), which
    TLP, cpupower or the kernel's cooling lower.

    Not with acpi-cpufreq and turbo on, when the policy's maximum is at or
    above the top state the driver lists: the driver only asks for a
    listed state, and turbo runs above the top one in the hardware. A BIOS
    limit (`bios_limit`) at the top state is the usual case; a Ryzen 5
    4600H laptop ran at 3.99 GHz with its policies held at 3.00."""
    hardware = read_int(f"{SYS_CPU}/cpu{cpu}/cpufreq/cpuinfo_max_freq")
    policy = read_int(f"{SYS_CPU}/cpu{cpu}/cpufreq/scaling_max_freq")
    if policy is not None and _turbo_above_the_top_state(cpu, policy):
        policy = None
    return min(filter(None, (hardware, policy)), default=None)


def _turbo_above_the_top_state(cpu: int, policy_khz: int) -> bool:
    """Whether acpi-cpufreq, with turbo on for this CPU, can still turbo
    under a policy maximum of `policy_khz`: it is at or above the top
    listed state."""
    if (read_text(f"{SYS_CPU}/cpu{cpu}/cpufreq/scaling_driver") != "acpi-cpufreq"
            or read_int(f"{SYS_CPU}/cpufreq/boost") != 1
            or policies_boost((cpu,)) is False):
        return False
    listed = read_text(f"{SYS_CPU}/cpu{cpu}/cpufreq/scaling_available_frequencies") or ""
    top = max((int(khz) for khz in listed.split() if khz.isdigit()), default=None)
    return top is not None and policy_khz >= top


def _boosted_maximum(cpu: int) -> bool:
    """Whether acpi-cpufreq's `cpuinfo_max_freq` is above every state it
    lists: since Linux 5.12, where CPPC gives the ratio, it is the maximum
    with boost (`get_max_boost_ratio` in `drivers/cpufreq/acpi-cpufreq.c`),
    a ceiling; without, it is the top state without boost. Without the list,
    it can't be told."""
    listed = read_text(f"{SYS_CPU}/cpu{cpu}/cpufreq/scaling_available_frequencies") or ""
    top = max((int(khz) for khz in listed.split() if khz.isdigit()), default=None)
    hardware = read_int(f"{SYS_CPU}/cpu{cpu}/cpufreq/cpuinfo_max_freq")
    return top is not None and hardware is not None and hardware > top


class SysfsClocks(Provider):
    """Each logical CPU's current frequency, and the ceiling in effect."""

    name = "sysfs-clocks"
    provides = "cpu.clocks.current_hz"

    def __init__(self) -> None:
        # The last clock measured on each thread, and the last mean of each
        # type: what an idle one keeps showing.
        self._last_clocks: dict[int, int] = {}
        self._last_means: dict[str, int] = {}

    def available(self) -> bool:
        return os.path.isdir(sysroot.path(SYS_CPU))

    def collect(self, draft: Draft) -> None:
        any_read = False
        for index, cpu in draft.logical.items():
            khz = None
            for source_file in FREQUENCY_SOURCES:
                if (khz := read_int(f"{SYS_CPU}/cpu{index}/cpufreq/{source_file}")) is not None:
                    break
            if khz is None:
                # Switched off: back on, it starts with none.
                self._last_clocks.pop(index, None)
                continue
            any_read = True
            at_rest = source_file != "cpuinfo_cur_freq" and khz == rest_fill_in_khz(index)
            cpu["clock_at_rest"] = at_rest
            cpu["freq_hz"] = None if at_rest else khz * 1000
            if at_rest:
                cpu["last_clock_hz"] = self._last_clocks.get(index)
            else:
                self._last_clocks[index] = khz * 1000
        source = "cpufreq" if any_read else None
        # Without a frequency driver /proc/cpuinfo still has it, except in a
        # virtual machine, where it's the host's clock, not the guest's.
        virtual = any(t.get("in_virtual_machine") for t in draft.types.values())
        if not any_read and not virtual:
            for index, mhz in cpuinfo_mhz().items():
                if index in draft.logical and mhz > 0:
                    draft.logical[index]["freq_hz"] = int(mhz * 1_000_000)
                    source = "cpuinfo"

        for key, entry in draft.types.items():
            freqs = [draft.logical[i].get("freq_hz") for i in entry.get("cpus", ())]
            average = mean(freqs)
            if average is not None:
                self._last_means[key] = int(average)
            at_rest = bool(entry.get("cpus")) and all(
                draft.logical[i].get("clock_at_rest") for i in entry["cpus"])
            if average is None and not at_rest:
                continue
            clocks: Clocks = entry.get("clocks") or Clocks()
            leader = entry["cpus"][0]
            # Every CPU's, not the first one's: favoured cores have a higher
            # ceiling than the rest of their type.
            ceilings = {i: khz for i in entry["cpus"] if (khz := _kernel_ceiling_khz(i))}
            ceiling = max(ceilings.values(), default=None)
            lowest = min(ceilings.values(), default=None)
            # acpi-cpufreq doesn't list the boost states: with boost on, the
            # cores run above cpuinfo_max_freq, which is then the top without
            # boost and not a ceiling. Unless boost is off in the type's
            # policies, or cpuinfo_max_freq is already the boosted maximum.
            if (read_text(f"{SYS_CPU}/cpu{leader}/cpufreq/scaling_driver") == "acpi-cpufreq"
                    and read_int(f"{SYS_CPU}/cpufreq/boost") == 1
                    and policies_boost(entry["cpus"]) is not False
                    and not _boosted_maximum(leader)):
                ceiling = lowest = None
                if not any(n.path == "cpu.clocks.max_hz" for n in draft.notes):
                    draft.note("cpu.clocks.max_hz", Need.HARDWARE,
                               _("prov.cpu.boosthidden"), _("prov.cpu.boosthidden.hint"))
            governor = read_text(f"{SYS_CPU}/cpu{leader}/cpufreq/scaling_governor")
            preference = read_text(
                f"{SYS_CPU}/cpu{leader}/cpufreq/energy_performance_preference"
            )
            # `replace` rather than field by field, so a new Clocks field isn't
            # silently dropped here.
            entry["clocks"] = dataclasses.replace(
                clocks,
                current_hz=int(average) if average is not None else None,
                at_rest=at_rest,
                last_hz=self._last_means.get(key) if at_rest else None,
                current_from=source,
                max_hz=ceiling * 1000 if ceiling else clocks.max_hz,
                favoured_cpus=(tuple(sorted(i for i, khz in ceilings.items() if khz == ceiling))
                               if ceiling and lowest != ceiling else ()),
                others_max_hz=lowest * 1000 if ceiling and lowest != ceiling else None,
                governor=governor or clocks.governor,
                energy_preference=preference or clocks.energy_preference,
            )

        # The firmware's power profile: a laptop's «low-power» holds the
        # processor down whatever its governor and EPP say.
        if profile := read_text(PLATFORM_PROFILE):
            draft.cpu_extra["platform_profile"] = profile

        # No frequency driver isn't «a kernel module is missing»: the firmware
        # may not hand the system its frequency states (Cool'n'Quiet off in
        # the BIOS) or the driver may have failed to load, and from here they
        # look the same. The notice says that much and no more.
        if source == "cpuinfo":
            draft.note("cpu.clocks.driver", Need.HARDWARE,
                       _("prov.cpu.nocpufreq"), _("prov.cpu.nocpufreq.hint"))
        elif source is None:
            # A virtual machine has no module to load: the hypervisor exposes
            # no cpufreq because it doesn't govern the clock.
            if virtual:
                draft.note(
                    "cpu.clocks.current_hz", Need.HARDWARE,
                    _("prov.cpu.nofreq.vm"), _("prov.cpu.nofreq.vm.hint"),
                )
            else:
                draft.note(
                    "cpu.clocks.current_hz", Need.HARDWARE,
                    _("prov.cpu.nofreq"), _("prov.cpu.nocpufreq.hint"),
                )
        # Nor a temperature: there is no sensor under a virtual processor.
        if virtual:
            draft.note("cpu.temp_c", Need.HARDWARE, _("prov.cpu.notemp.vm"))
