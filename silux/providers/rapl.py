"""The package's power, broken down, through RAPL (powercap).

The kernel publishes ever-increasing energy counters in microjoules; watts
are their rate, so the previous reading is kept. The counter wraps at
`max_energy_range_uj`, which must be handled or absurd peaks appear.

The subdomains and the processor's declared limits are read too: «7 W» at
idle looks like a measuring error until the breakdown shows the cores in
deep idle, and the part's sustained limit at 65 W.
"""

from __future__ import annotations

import dataclasses
import pathlib
import re
import time
from typing import Optional

from .. import features, rawcpuid, render, sysroot
from ..i18n import _
from ..model import Need, Power, ProcessorPower
from ..privileged.client import HelperError, PrivilegedClient
from ..processors import numbers as processor_numbers
from ..uevents import DeviceChanges, Discovery
from .base import Draft, Provider, read_int, read_text, several_processors
from .counters import increase, window_s

POWERCAP = pathlib.Path("/sys/class/powercap")

# The kernel's subdomain name → the model's field.
SUBDOMAINS = {"core": "core_w", "uncore": "uncore_w", "dram": "dram_w"}


# Where the `core` domain isn't the sum of the cores. On Intel it is PP0, a
# package counter. On AMD the kernel reads `MSR_AMD_CORE_ENERGY_STATUS`,
# which is per core, on the package's first core only, so a load pinned to
# another core doesn't move it.
CORE_DOMAIN_ON_ONE_CORE = frozenset(("AuthenticAMD", "HygonGenuine"))


def _core_is_one_cores(draft: Draft) -> bool:
    return any(t.get("vendor_id") in CORE_DOMAIN_ON_ONE_CORE for t in draft.types.values())


# Podman and Docker leave these marks, and hide powercap since CVE-2020-8694:
# inside one, the counters missing is the container's doing, not the CPU's.
CONTAINER_MARKS = ("/run/.containerenv", "/.dockerenv")


def _in_a_container() -> bool:
    return any(pathlib.Path(sysroot.path(mark)).exists() for mark in CONTAINER_MARKS)


# The framework is named «intel-rapl» after its origin, but AMD uses it too
# and, depending on the kernel, it may show as «amd-rapl».
RAPL_ZONES = ("intel-rapl:*", "amd-rapl:*", "*-rapl:*")


def _packages() -> list[pathlib.Path]:
    if not sysroot.path(POWERCAP).is_dir():
        return []

    found: list[pathlib.Path] = []
    seen: set[str] = set()
    for pattern in RAPL_ZONES:
        for entry in sorted(sysroot.path(POWERCAP).glob(pattern)):
            if entry.name in seen:
                continue
            # Subdomains (core, uncore, dram) have a second «:».
            if entry.name.count(":") > 1:
                continue
            if (read_text(str(entry / "name")) or "").startswith("package"):
                seen.add(entry.name)
                found.append(entry)
    return found


# «package-0», and «package-0-die-1» where each die has a domain of its own: the
# number is the package's (`rapl_add_package_cpuslocked`, drivers/powercap/
# intel_rapl_common.c, Linux 6.18).
_PACKAGE_NAME = re.compile(r"^package-(\d+)(?:-die-\d+)?$")


def _package_id(zone: pathlib.Path) -> Optional[int]:
    match = _PACKAGE_NAME.match(read_text(str(zone / "name")) or "")
    return int(match.group(1)) if match else None


def _zones() -> list[tuple[pathlib.Path, tuple[tuple[pathlib.Path, str], ...]]]:
    """Each package, with its subdomains and the field each one fills."""
    zones = []
    for package in _packages():
        children = []
        for child in sorted(package.glob(f"{package.name}:*")):
            if field := SUBDOMAINS.get(read_text(str(child / "name")) or ""):
                children.append((child, field))
        zones.append((package, tuple(children)))
    return zones


# With no limit declared at all, no single package draws this for a second.
FALLBACK_CEILING_W = 1000.0
# A power limit is 15 bits in eighths of a watt (Intel's SDM, MSR_PKG_POWER_
# LIMIT), 4095.875 W at most. Firmware that sets no limit usually fills the
# field, but some boards write other values no package reaches (3408.25 and
# 4090 W). From the same kilowatt no package draws, a limit is left open.
OPEN_LIMIT_W = FALLBACK_CEILING_W


def leaves_it_open(watts: float) -> bool:
    """Whether a limit is the firmware's way of setting none."""
    return watts >= OPEN_LIMIT_W
# Where dropped readings are reported: the report's diagnosis, on no page.
DISCARDED_PATH = "report.power.discarded"


def package_ceiling_w() -> float:
    """The most a package can draw, from what RAPL declares: its PL4
    (`peak_power`) if declared, otherwise twice its highest limit (it exceeds
    PL2 briefly, never by double), or FALLBACK_CEILING_W with none. A limit
    left open caps nothing: the package may draw far more than twice the
    other one. With several packages, the one that may draw the most."""
    return max(map(_ceiling_of, _packages()), default=FALLBACK_CEILING_W)


def _ceiling_of(package: pathlib.Path) -> float:
    limits: dict[str, float] = {}
    for constraint in package.glob("constraint_*_name"):
        micro = read_int(str(constraint).replace("_name", "_power_limit_uw"))
        if micro:
            limits[(read_text(str(constraint)) or "").lower()] = micro / 1e6
    peak = limits.pop("peak_power", None)
    if peak is not None and not leaves_it_open(peak):
        return peak
    if not limits or any(leaves_it_open(watts) for watts in limits.values()):
        return FALLBACK_CEILING_W
    return 2 * max(limits.values())


class Discarded:
    """Readings dropped as impossible (a negative watt, or more than the part
    can draw), listed with their numbers in the report."""

    def __init__(self, source: str) -> None:
        self.source = source
        self.count = 0
        self.last = ""

    def check(self, watts: float, ceiling: float, before: int, after: int,
              seconds: float) -> bool:
        """Whether those watts are possible; if not, they are counted and kept."""
        if 0 <= watts <= ceiling:
            return True
        self.count += 1
        self.last = _("power.discarded.last").format(
            vatios=f"{watts:.1f}", techo=f"{ceiling:.0f}", antes=before, ahora=after,
            segundos=f"{seconds:.3f}")
        return False

    def note(self, draft: Draft) -> None:
        if self.count:
            draft.note(DISCARDED_PATH, Need.ERROR, render.counted(
                "power.discarded", self.count, fuente=self.source, ultima=self.last))


# Intel also keeps the package's limits in the memory controller's registers
# (MMIO), next to the MSR ones; the processor enforces the lower of the two.
MMIO_ZONES = "intel-rapl-mmio:*"


def _mmio_package(package: Optional[int] = None) -> Optional[pathlib.Path]:
    """The first one, or that package's."""
    if not sysroot.path(POWERCAP).is_dir():
        return None
    for entry in sorted(sysroot.path(POWERCAP).glob(MMIO_ZONES)):
        if (entry.name.count(":") == 1 and (read_text(str(entry / "name")) or "").startswith("package")
                and (package is None or _package_id(entry) == package)):
            return entry
    return None


def effective_limits(msr: dict, mmio: dict) -> dict:
    """Each limit as enforced: the lower of the MSR's and the MMIO's, with
    the other one kept when they differ, to say where it comes from. A copy
    left open gives way to one with watts; with none, the limit is open."""
    limits = dict(msr)
    for kind in ("long", "short"):
        a, b = msr.get(f"limit_{kind}_w"), mmio.get(f"limit_{kind}_w")
        if b is not None and (a is None or b < a):
            limits[f"limit_{kind}_w"] = b
            limits[f"window_{kind}_s"] = mmio.get(f"window_{kind}_s")
        if a is not None and b is not None and a != b:
            limits[f"limit_{kind}_other_w"] = max(a, b)
        unlimited = f"limit_{kind}_unlimited"
        if limits.get(f"limit_{kind}_w") is None and (msr.get(unlimited) or mmio.get(unlimited)):
            limits[unlimited] = True
        else:
            limits.pop(unlimited, None)
    return limits


def _constraints(zone: pathlib.Path) -> list[tuple[str, str, str]]:
    """PL1's and PL2's files in a zone: each one's kind, power limit and time
    window. PL4 (`peak_power`) has no window, and the kernel answers ENODATA
    when asked for one: it isn't read here."""
    found = []
    for constraint in sorted(zone.glob("constraint_*_name")):
        name = (read_text(str(constraint)) or "").lower()
        kind = "long" if "long" in name else "short" if "short" in name else None
        if kind:
            found.append((kind, str(constraint).replace("_name", "_power_limit_uw"),
                          str(constraint).replace("_name", "_time_window_us")))
    return found


def _read_limits(constraints: list[tuple[str, str, str]]) -> dict:
    """PL1 and PL2 in watts, with each one's time window in seconds, or
    marked open: the fields of `Power`."""
    limits: dict = {}
    for kind, power_file, window_file in constraints:
        micro = read_int(power_file)
        # No processor is held to 0 W: it's a copy nobody set, and as the
        # lower one it would hide the other's real limit.
        if not micro:
            continue
        if leaves_it_open(micro / 1e6):
            limits[f"limit_{kind}_unlimited"] = True
            continue
        window = read_int(window_file)
        limits[f"limit_{kind}_w"] = round(micro / 1e6, 1)
        limits[f"window_{kind}_s"] = window / 1e6 if window else None
    return limits


class PowerLimits(Provider):
    """PL1 and PL2: the limits the firmware set, available before any power.

    They sit next to the energy counters but differ: the kernel keeps the
    counters root-only, while the limits are readable by anyone. They are
    read every sample, since many laptops change them when the charger is
    plugged in or out. `RaplPower` runs after this and adds the watts to the
    same card.
    """

    name = "power-limits"
    provides = "cpu.power.limits"

    def __init__(self, changes: Optional[DeviceChanges] = None) -> None:
        self._packages = Discovery(changes, ("powercap",), _packages)
        # Which file is which doesn't change: found once, read every sample.
        self._zones: Optional[tuple[list, list]] = None
        # On a machine with several processors, every zone's: its package, and
        # its files.
        self._every_zone: Optional[list[tuple[Optional[int], list, list]]] = None

    def available(self) -> bool:
        return bool(self._packages.get())

    def collect(self, draft: Draft) -> None:
        if self._zones is None:
            mmio = _mmio_package()
            self._zones = (_constraints(self._packages.get()[0]),
                           _constraints(mmio) if mmio else [])
        msr, mmio = self._zones
        limits = effective_limits(_read_limits(msr), _read_limits(mmio))
        processors = self._each_ones(draft) if several_processors(draft) else ()
        if processors or any(limits.get(field) for field in (
                "limit_long_w", "limit_short_w", "limit_long_unlimited", "limit_short_unlimited")):
            draft.cpu_extra["power"] = Power(**limits, processors=processors)

    def _each_ones(self, draft: Draft) -> tuple[ProcessorPower, ...]:
        """Every processor's limits, None where one's isn't known; its dies'
        added up, where each has its own."""
        if self._every_zone is None:
            self._every_zone = []
            for zone in self._packages.get():
                package = _package_id(zone)
                mmio = _mmio_package(package) if package is not None else None
                self._every_zone.append((package, _constraints(zone),
                                         _constraints(mmio) if mmio else []))
        found: dict[int, dict[str, list]] = {}
        for package, msr, mmio in self._every_zone:
            if package is None:
                return ()                   # whose it is, nothing says
            limits = effective_limits(_read_limits(msr), _read_limits(mmio))
            own = found.setdefault(package, {})
            for field in ("limit_long_w", "limit_short_w",
                          "limit_long_unlimited", "limit_short_unlimited"):
                own.setdefault(field, []).append(limits.get(field))
        return tuple(
            ProcessorPower(number=number, **{
                field: (any(values) if field.endswith("unlimited")
                        else sum(values) if all(values) else None)
                for field, values in found.get(package, {}).items()})
            for package, number in processor_numbers(draft.dies).items())


class RaplPower(Provider):
    name = "rapl"
    provides = "cpu.power"

    def __init__(self, client: Optional[PrivilegedClient] = None,
                 changes: Optional[DeviceChanges] = None) -> None:
        # The packages and their subdomains, looked for again only when the
        # powercap zones change (a driver loaded).
        self._zones = Discovery(changes, ("powercap",), _zones)
        self._previous: dict[str, tuple[int, float]] = {}
        # The same helper the disks and memory use. Since kernel 5.10
        # `energy_uj` is root-only, and where that applies (above all AMD) the
        # processor's power was blank.
        self.client = client
        self._by_the_helper = False
        self._cache: dict[str, int] = {}
        # When the helper took its reading: it may wait up to 100 ms to keep
        # its pace, and timing from before the request skewed the watts.
        self._cache_instant = 0.0
        self._ceiling: Optional[float] = None
        self._discarded = Discarded("RAPL")
        # Samples in a row the helper, connected, gave no package reading,
        # and what it answered: without them the power was a dash and
        # nothing said why.
        self._helper_misses = 0
        self._helper_answer = ""
        # The first zone's reading `available` made, for `_read`: (zone,
        # microjoules, when).
        self._first: Optional[tuple[pathlib.Path, int, float]] = None
        # Each zone's package, with several processors, and how many samples in
        # a row one of them has given nothing.
        self._package_ids: dict[str, Optional[int]] = {}
        self._short_sums = 0

    def available(self) -> bool:
        self._first = None
        zones = self._zones.get()
        if not zones:
            return False
        microjoules = read_int(str(zones[0][0] / "energy_uj"))
        if microjoules is not None:
            # `collect` comes right after and uses it: each reading is an MSR
            # read on a core of the package, an interrupt if it rests.
            self._first = (zones[0][0], microjoules, time.monotonic())
            return True
        # Readable with the helper connected, even though the kernel refuses
        # this process.
        return bool(self.client and self.client.connected())

    def unavailable_reason(self):
        if self.available():
            return None
        if _packages():
            return ("cpu.power", Need.ROOT,
                    _("prov.rapl.denied"), "",
                    _("what.cpu.power"))
        if _in_a_container():
            return ("cpu.power", Need.HARDWARE,
                    _("prov.rapl.container"), _("prov.rapl.container.hint"))
        if not features.is_x86(rawcpuid.machine()):
            return ("cpu.power", Need.PLATFORM,
                    _("prov.rapl.notx86"), _("prov.rapl.notx86.hint"))
        return ("cpu.power", Need.HARDWARE,
                _("prov.rapl.none"), _("prov.rapl.none.hint"))

    def collect(self, draft: Draft) -> None:
        zones = self._zones.get()
        if not zones:
            return

        # One helper request per sample, not one per zone.
        self._cache: dict[str, int] = {}
        totals: dict[str, float] = {}
        each: list[tuple[pathlib.Path, dict[str, float]]] = []

        one_core = _core_is_one_cores(draft)
        no_cores = False
        last = {package.name: self._previous.get(package.name) for package, _children in zones}
        for package, children in zones:
            own: dict[str, float] = {}
            self._accumulate(package, "package_w", own, draft.interval_s)
            for child, field in children:
                if field == "core_w" and one_core:
                    no_cores = True
                else:
                    self._accumulate(child, field, own, draft.interval_s)
            each.append((package, own))
            for field, watts in own.items():
                totals[field] = totals.get(field, 0.0) + watts
        self._discarded.note(draft)
        unread = any(self._previous.get(name) is before for name, before in last.items())
        self._note_an_empty_helper(draft, unread)

        if "package_w" not in totals:
            return                          # the first pass only sets the baseline
        several = several_processors(draft)
        if several and not all("package_w" in own for _zone, own in each):
            # One of them gave nothing this time: the sum would be the others',
            # low and with every look of being all of it. If it goes on, said.
            self._short_sums += 1
            if self._short_sums >= self.HELPER_MISSES:
                draft.note("cpu.power", Need.HARDWARE, _("prov.rapl.oneshort"), key="prov.rapl.oneshort")
            return
        self._short_sums = 0
        if totals["package_w"] == 0 or (several
                                        and not all(own["package_w"] for _zone, own in each)):
            # A powered package always draws something: a counter that didn't
            # move in a whole sample is stuck, and 0 W would look like a value.
            # Subdomains can stand still (an integrated GPU that's off); the
            # package can't. In a dump that read the counter only once it
            # stands still by construction: no figure, and nothing said.
            if not any(sysroot.read_once(package / "energy_uj") for package, _c in zones):
                draft.note("cpu.power", Need.HARDWARE,
                           _("prov.rapl.frozen"), _("prov.rapl.frozen.hint"))
            return

        draft.capabilities.add("rapl")
        if no_cores:
            draft.note("cpu.power.core_w", Need.HARDWARE,
                       _("prov.rapl.onecore"), _("prov.rapl.onecore.hint"))
        uncore, graphics = self._rounded(totals.get("uncore_w")), None
        integrated = next((g for g in draft.gpus
                           if g.get("vendor") == "Intel" and g.get("integrated")), None)
        if integrated is not None and uncore is not None:
            # Intel's PP1 is its integrated GPU's plane: the GPU's power, the
            # same figure on its page as here.
            graphics, uncore = uncore, None
            integrated["power_w"] = graphics
        power = draft.cpu_extra.get("power") or Power()
        draft.cpu_extra["power"] = dataclasses.replace(
            power,
            processors=self._each_ones(draft, power, each) if several else (),
            package_w=round(totals["package_w"], 1),
            core_w=self._rounded(totals.get("core_w")),
            uncore_w=uncore,
            graphics_w=graphics,
            dram_w=self._rounded(totals.get("dram_w")),
        )

    # -- internals ----------------------------------------------------------

    def _each_ones(self, draft: Draft, power: Power,
                   each: list[tuple[pathlib.Path, dict[str, float]]]) -> tuple[ProcessorPower, ...]:
        """The processors with their watts, on their limits when those were
        read. None says none of them if a zone's package isn't known."""
        watts: dict[Optional[int], dict[str, float]] = {}
        for zone, own in each:
            if zone.name not in self._package_ids:
                self._package_ids[zone.name] = _package_id(zone)
            whose = watts.setdefault(self._package_ids[zone.name], {})
            for field, value in own.items():
                whose[field] = whose.get(field, 0.0) + value
        if None in watts:
            return ()
        limits = {processor.number: processor for processor in power.processors}
        return tuple(
            dataclasses.replace(
                limits.get(number) or ProcessorPower(number=number),
                **{field: self._rounded(watts.get(package, {}).get(field))
                   for field in ("package_w", "core_w", "dram_w")})
            for package, number in processor_numbers(draft.dies).items())

    # Samples in a row before an empty answer is said: one can be the
    # helper's pace, three are not.
    HELPER_MISSES = 3

    def _note_an_empty_helper(self, draft: Draft, unread: bool) -> None:
        """With the helper connected and no package reading, say it, with
        what the helper answered: the power was a dash with no reason."""
        if not (unread and self.client and self.client.connected()):
            self._helper_misses = 0
            return
        self._helper_misses += 1
        if self._helper_misses >= self.HELPER_MISSES:
            draft.note("cpu.power", Need.ERROR, _("prov.rapl.helper.empty"),
                       _("prov.rapl.helper.empty.hint"),
                       detail=self._helper_answer or "no answer",
                       key="prov.rapl.helper.empty")

    @staticmethod
    def _rounded(value: Optional[float]) -> Optional[float]:
        return None if value is None else round(value, 2)

    def _by_helper(self, zone: str) -> Optional[int]:
        """A zone's microjoules when the kernel won't let this process read
        them.

        All zones are asked for at once and cached: package, cores and DRAM
        would otherwise be four helper trips per sample.
        """
        if not (self.client and self.client.connected()):
            return None
        if not self._cache:
            try:
                self._cache = self.client.rapl()
                self._cache_instant = time.monotonic()
                self._by_the_helper = True
            except HelperError as exc:
                self._helper_answer = f"rapl: {exc}"
                return None
        if zone not in self._cache:
            self._helper_answer = (f"rapl: no {zone}; it gave "
                                   f"{', '.join(sorted(self._cache)) or 'nothing'}")
        return self._cache.get(zone)

    def _read(self, zone: pathlib.Path) -> tuple[Optional[int], str, float]:
        """The zone's microjoules, their source and when they were read."""
        if self._first is not None and self._first[0] == zone:
            first, self._first = self._first, None
            return first[1], "sysfs", first[2]
        microjoules = read_int(str(zone / "energy_uj"))
        if microjoules is not None:
            return microjoules, "sysfs", time.monotonic()
        microjoules = self._by_helper(zone.name)
        return microjoules, "helper", self._cache_instant

    def _accumulate(self, zone: pathlib.Path, field: str,
                    totals: dict[str, float], interval_s: float) -> None:
        microjoules, source, instant = self._read(zone)
        if microjoules is None:
            return

        key = zone.name
        before = self._previous.get(key)
        self._previous[key] = (microjoules, instant, source)
        # Not against a reading from the other source: same counter, read at
        # a different time.
        if before is None or before[2] != source:
            return

        elapsed = window_s(before[1], instant, interval_s)
        if elapsed is None:
            return
        delta = increase(before[0], microjoules)
        if delta is None:
            # It wrapped: only then is the range read.
            delta = increase(before[0], microjoules,
                             wrap=read_int(str(zone / "max_energy_range_uj")))
        if delta is None:
            return

        watts = delta / 1e6 / elapsed
        if self._ceiling is None:
            self._ceiling = package_ceiling_w()
        if self._discarded.check(watts, self._ceiling, before[0], microjoules, elapsed):
            totals[field] = totals.get(field, 0.0) + watts
