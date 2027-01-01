"""The processor test: the native module renders a picture in a child
process, on the CPUs it is told, for a time, and says how much it got done.

Every unit of the picture is checked against a table built into the module,
and every result says which table that was (`table`), and what the machine
was doing meanwhile. No score comes of it yet: what is here is the plan, the
child, stopping it, the result with its conditions and this machine's
earlier tests.
"""

from __future__ import annotations

import collections
import dataclasses
import functools
import json
import math
import mmap
import os
import pathlib
import struct
import sys
import threading
import time
from dataclasses import dataclass
from typing import Callable, NamedTuple, Optional, Sequence

from . import __version__, childrun, features, saved
from .model import UNLIKE_PROCESSORS

# What a test may take besides what it was asked to run for: starting the
# child, building the scene and answering.
MARGIN_S = 60
# The most the child takes, its picture included and with a little to spare:
# the scene is one for every thread, so as much with one as with all of them.
RUN_BYTES = 176 << 20
# How long a child asked to stop has to answer before it is killed.
GRACE_S = 2.0
# From the terminal, a snapshot this often while a test runs, as the window
# takes: what it ran in, its hottest moment included.
WATCH_EVERY_S = 1.0
HISTORY_VERSION = 1
MAX_ENTRIES = 60

ALL, ONE = "all", "one"
# Every thread and then one, each its whole length.
BOTH = "both"

# How long a test runs. The quick one keeps a laptop's whole turbo; the
# standard one is the one compared with other machines; the long ones are
# for stability.
QUICK_S = 60.0
STANDARD_S = 300.0
STABILITY_S = (600.0, 1200.0, 1800.0)
DURATIONS = (QUICK_S, STANDARD_S, *STABILITY_S)
# What runs before the time counts. The quick test warms up a moment and
# keeps the turbo; the others warm up past the window of a higher power
# limit (Intel's lasts 28 s at most) and a heat-soaked cooler, so what they
# count is what the machine holds.
WARMUP_S = 3.0
HEAT_S = 60.0


def warmup_for(seconds: float) -> float:
    """How long a test of `seconds` warms up before it counts."""
    return HEAT_S if seconds >= STANDARD_S else WARMUP_S


# A clock that ends this much under where the counted stretch began is said
# to have dropped: twice the spread of repeating a test with every thread.
# Only from the standard test up: the quick one warms up for seconds, and a
# turbo running out of its power window is what it is meant to show.
CLOCK_DROP = 0.02
# One that came back up is said only if it fell this much, and it came up if it
# rose as much: a power limit moves a clock a few percent all along a test.
CLOCK_FALL = 0.1

# Under this share of its best, a test wasn't steady; one at rest keeps 97 %.
STEADY = 0.9
# What a stretch needs to be compared with the others. The work comes in whole
# units, some six times larger than the mean and each eight times in a row: a
# steady board that finishes 40 in ten seconds seemed to fall to 78 %.
STRETCH_UNITS = 400

# Other programs using more than this share of the machine on average take
# enough off a figure to mention it: before a test, and afterwards for the
# time it ran. One line for both, or the result warns of what the tab didn't.
BUSY_PCT = 10.0
# Over this, on average, the test isn't set beside other machines': each
# point the others take is about a point off the score, and processors in
# the table are a few points apart. The reference was measured under 2 %, and
# a standard test with the desktop open stays around 1 %.
RANKED_BUSY_PCT = 3.0
# What a test can warn of (`warnings_after`) and still be set beside other
# machines': a processor at the temperature or the power limit it was made
# with does what it does every day. Any other warning keeps it out: the
# machine was held back by how it was set or by what it was given.
RANKED_WARNINGS = ("throttled", "firmware", "clock_dropped", "hot")
# Of those, the ones that say the heat held it down, by the processor's own
# word or its board's firmware's: the comparison marks them. Not a clock that
# dropped, which a power limit does too, nor being hot, which may cost nothing.
HEAT_BRAKES = ("throttled", "firmware")
# A thread this busy runs at the clock it can: at rest a core clocks down,
# and that says nothing.
WORKING_PCT = 50.0
# Under this share of the median clock of the busy threads of its kind, a
# busy thread is slow: the usual spread between cores is a few percent.
SLOW_SHARE = 0.9
# The energy preference someone sets to save. Not «balance_power»: it is
# what many laptops come with, and how they work every day.
SAVING_PREFERENCES = ("power",)
# The firmware's power profile that saves (the kernel's platform_profile).
# «quiet» and «cool» are asked for the noise and the heat.
SAVING_PROFILES = ("low-power",)
# Drivers that run the clock themselves: under them, «powersave» is the
# normal governor and gives the whole turbo. Under any other, it sets the
# lowest clock.
SELF_CLOCKED = ("intel_pstate", "amd-pstate-epp")

# How many passes of a tile a thread renders in a row before it takes
# another: the picture fills tile by tile on black, grainy, in a few seconds,
# and keeps coming clean. It has to divide the table's passes. With 8 the
# figure is the one a pass at a time over the whole picture gives; with 64,
# a tile stays in the thread's cache and one thread gains a few percent.
DEPTH = 8

# The reference machine's rates, by scale (`scale_of`) and threads, once it
# is measured: 5800X3D = 1000. Until the file exists there is no score.
REFERENCE = pathlib.Path(__file__).resolve().parent / "db" / "cpu_bench.json"
REFERENCE_SCORE = 1000.0

# The version of the engine that made the results saved before they carried
# it: those of every Silux up to 2026.12.17 count as one.
FIRST_ENGINE = 1


def scale_of(table: Optional[str], engine: Optional[int]) -> Optional[str]:
    """What two figures have to share to be set side by side, as the files
    name it: the table (another is another picture, or another way of
    counting its work) and the engine's version, since a faster engine gives
    more from the same processor. The first engine's is the table's own key,
    which is what the files had before there were versions."""
    if table is None or engine in (None, FIRST_ENGINE):
        return table
    return f"{table}-{engine}"


@dataclass(frozen=True)
class Thread:
    cpu: int
    units: int
    # Work per second.
    rate: float
    # The frequency it ran at while it was measured, where it could be read.
    mhz: Optional[float] = None


@dataclass(frozen=True)
class Plan:
    seconds: float
    cpus: tuple[int, ...]
    # ALL or ONE: what was asked for, whatever `cpus` came of it.
    threads: str = ALL
    # The instruction tier, or None for the widest the processor runs.
    isa: Optional[str] = None
    warmup: float = WARMUP_S
    # Passes of a tile a thread takes in a row.
    depth: int = DEPTH


@dataclass(frozen=True)
class Result:
    timestamp: float
    threads_asked: str = ALL
    seconds_asked: float = 0.0
    # The plan's depth; None in a test saved before it had one, which was 1.
    depth: Optional[int] = None
    isa: Optional[str] = None
    # Work per second, of every thread together.
    rate: Optional[float] = None
    rays_per_s: Optional[float] = None
    units: int = 0
    measured_seconds: Optional[float] = None
    threads: tuple[Thread, ...] = ()
    # The key of the table the units were checked against, which is of its
    # contents. How many units were checked, and how many didn't give what
    # the table says.
    table: Optional[str] = None
    checked: int = 0
    wrong: int = 0
    # The engine's version (`silux_bench.CPU_ENGINE_VERSION`); None in a test
    # saved before it had one, which is `FIRST_ENGINE`.
    engine_version: Optional[int] = None
    # Why there is no figure: "no_module", "no_memory" (`fits`),
    # "not_started", "cancelled",
    # "failed", "wrong_units" (the processor miscalculated) or the native
    # module's own key.
    reason: Optional[str] = None
    detail: str = ""
    # Stopped before its time. It has no figure, but the units it rendered,
    # checked and got wrong until then are kept.
    interrupted: bool = False
    # What it ran in, from the snapshots taken around it (`Watch`): the
    # frequency driver's settings, whether a laptop was on its battery, the
    # processor's temperature and whether it throttled for it, which only
    # Intel counts (None elsewhere).
    governor: Optional[str] = None
    driver: Optional[str] = None
    energy_preference: Optional[str] = None
    turbo: Optional[bool] = None
    on_battery: Optional[bool] = None
    temperature_start_c: Optional[float] = None
    temperature_peak_c: Optional[float] = None
    temperature_end_c: Optional[float] = None
    # The limits the processor's sensor declares, as checked by `thermal`;
    # the high one may be the maker's sheet's where the sensor has none.
    temperature_high_c: Optional[float] = None
    temperature_critical_c: Optional[float] = None
    throttled: Optional[bool] = None
    throttled_ms: Optional[int] = None
    # What a Raspberry Pi's firmware said it was doing about the heat or the
    # voltage while it ran, by `pi_firmware.STATES`.
    firmware_brakes: tuple[str, ...] = ()
    platform_profile: Optional[str] = None
    # Inside a virtual machine (its hypervisor, or "unknown") or a container,
    # and how many CPUs the test could use when the machine has more: what
    # this machine gives isn't what the processor gives.
    virtual: Optional[str] = None
    container: bool = False
    cpus_allowed: Optional[int] = None
    # A CPU quota of the process's control group, in CPUs, where it has one.
    cpu_quota: Optional[float] = None
    # The share of the machine other programs took while it ran, as the
    # child saw it (`Load`): over the whole run, and the most in a second.
    background_pct: Optional[float] = None
    background_peak_pct: Optional[float] = None
    # What the Silux that started it took meanwhile, its window most of all:
    # not another program, but the processor's time all the same. None in a
    # test saved before it was told apart, where it is in `background_pct`.
    silux_pct: Optional[float] = None
    # Work per second over every `Curve.STEP_S` of the counted stretch.
    curve: tuple[float, ...] = ()
    # The test's threads' mean clock, in MHz, over every `Curve.STEP_S` of
    # the counted stretch, from the snapshots taken meanwhile (`Watch`).
    clock_curve: tuple[float, ...] = ()
    # The machine, as its snapshot said, and the Silux that measured: what
    # setting this test beside others' takes.
    brand: Optional[str] = None
    cores: Optional[int] = None
    logical: Optional[int] = None
    # How many processors gave the figure together; None in a test saved
    # before it was kept.
    processors: Optional[int] = None
    version: str = ""

    @property
    def measured(self) -> bool:
        return self.reason is None and self.rate is not None

    @property
    def scale(self) -> Optional[str]:
        """What its figure is measured in (`scale_of`)."""
        return scale_of(self.table, self.engine_version)

    def comparable_with(self, other: "Result") -> bool:
        """Whether the two figures can be set side by side: both measured,
        and on the same scale."""
        return (self.measured and other.measured
                and self.scale is not None and self.scale == other.scale)


class Picture:
    """The picture as it is rendered: a file in memory, with no name, that
    the child paints and whoever holds this reads. Four bytes a pixel, blue,
    green, red and 255, row after row (Qt's RGB32), and after them a word
    this side counts up to have the picture start again (`restart`)."""

    # The native module's `frame::CONTROL_BYTES`.
    CONTROL_BYTES = 4

    def __init__(self, width: int, height: int):
        self.width, self.height = width, height
        self._pixels = width * height * 4
        size = self._pixels + self.CONTROL_BYTES
        self.fd = os.memfd_create("silux-cpu-test")
        try:
            os.ftruncate(self.fd, size)
            self.memory = mmap.mmap(self.fd, size)
        except (OSError, ValueError):
            os.close(self.fd)
            raise

    def clear(self) -> None:
        """Black, for a test that starts again."""
        self.memory[:] = bytes(len(self.memory))

    def restarts(self) -> int:
        """How many times it was asked to start again."""
        return struct.unpack_from("=I", self.memory, self._pixels)[0]

    def restart(self) -> None:
        """Have what is shown start again from the next unit of each tile:
        only the picture, never the units, their checks or their work. Each
        tile keeps what it showed until its next unit comes."""
        struct.pack_into("=I", self.memory, self._pixels, (self.restarts() + 1) & 0xFFFFFFFF)

    def close(self) -> None:
        self.memory.close()
        os.close(self.fd)


class Live:
    """What a test under way has done so far, from what the child reports as
    it goes (`run`'s `on_message`): the units finished, the tile each CPU
    has in hand, the pass it is on, the rate of the moment and of each
    second before, and the tiles of the units that came out wrong."""

    # The rate of the moment is the rays of about this long.
    WINDOW_NS = 2_000_000_000
    # Less than this is a handful of units: no rate yet.
    SHORTEST_NS = 500_000_000

    def __init__(self, cpus: Sequence[int], tiles: int):
        """`cpus`: one thread for each, in the plan's order; `tiles`: how
        many the picture has."""
        self.cpus = tuple(cpus)
        self.tiles = tiles
        self.units = 0
        # The pass of the last unit told, from 0.
        self.pass_number = 0
        # The tile each CPU has in hand.
        self.active: dict[int, int] = {}
        self.elapsed_s = 0.0
        self.rays_per_s: Optional[float] = None
        # The rate of the moment at each whole second, for its curve.
        self.history: list[float] = []
        # The tile of each unit that came out wrong, with the CPU that did it.
        self.wrong: dict[int, int] = {}
        # The tiles finished since the picture started: with several passes
        # of a tile in a row, it fills tile by tile.
        self.shown: set[int] = set()
        # Every tile had a unit at least once.
        self.filled = False
        self._second = 0
        self._marks: collections.deque[tuple[int, int]] = collections.deque()

    def take(self, message: dict) -> tuple[int, ...]:
        """Read one of the child's reports. Returns the tiles it finished."""
        finished = []
        for entry in message.get("done", ()):
            if len(entry) == 3:
                self.pass_number, tile, _worker = entry
                finished.append(tile)
        self.units += len(finished)
        self.shown.update(finished)
        if self.tiles and len(self.shown) >= self.tiles:
            self.filled = True
        self.active = {self._cpu(worker): unit % self.tiles
                       for worker, unit in message.get("active", ()) if self.tiles}
        for entry in message.get("wrong", ()):
            if len(entry) == 3:
                _pass, tile, worker = entry
                self.wrong[tile] = self._cpu(worker)
        ns, rays = message.get("ns"), message.get("rays")
        if isinstance(ns, int) and isinstance(rays, int) and ns > 0:
            self.elapsed_s = ns / 1e9
            self._marks.append((ns, rays))
            # Keep one mark older than the window: the rate spans all of it.
            while len(self._marks) > 2 and ns - self._marks[1][0] >= self.WINDOW_NS:
                self._marks.popleft()
            first_ns, first_rays = self._marks[0]
            if ns - first_ns >= self.SHORTEST_NS:
                self.rays_per_s = (rays - first_rays) / ((ns - first_ns) / 1e9)
            second = ns // 1_000_000_000
            if second > self._second and self.rays_per_s is not None:
                self.history.append(self.rays_per_s)
                self._second = second
        return tuple(finished)

    def _cpu(self, worker: int) -> int:
        return self.cpus[worker] if 0 <= worker < len(self.cpus) else worker


class Curve:
    """The work per second of every `STEP_S` of a test's counted stretch,
    from the child's reports: whether it held its rate or dropped."""

    STEP_S = 10.0

    def __init__(self, warmup_s: float):
        self._from_ns = round(warmup_s * 1e9)
        # (ns, work) where each step began, and the latest report.
        self._marks: list[tuple[int, int]] = []
        self._last: Optional[tuple[int, int]] = None

    def take(self, message: dict) -> None:
        ns, work = message.get("ns"), message.get("work")
        if not (isinstance(ns, int) and isinstance(work, int)) or ns < self._from_ns:
            return
        step = round(self.STEP_S * 1e9)
        if not self._marks or ns - self._marks[-1][0] >= step:
            self._marks.append((ns, work))
        self._last = (ns, work)

    def points(self) -> tuple[float, ...]:
        """One for each whole step, and for the last stretch if it is at
        least half of one."""
        marks = list(self._marks)
        if self._last is not None and marks and self._last[0] - marks[-1][0] >= self.STEP_S * 5e8:
            marks.append(self._last)
        return tuple((work - earlier) / ((ns - before) / 1e9)
                     for (before, earlier), (ns, work) in zip(marks, marks[1:]) if ns > before)


def sustained(curve: Sequence[float]) -> Optional[float]:
    """How much of its first rate a test kept at the end, as a percentage:
    a laptop that starts at 1 180 and settles at 870 kept 74 %. Ending
    faster than it began (something else let go of the machine) is keeping
    all of it, not more."""
    if len(curve) < 2 or curve[0] <= 0:
        return None
    return min(100.0, curve[-1] / curve[0] * 100)


class Held(NamedTuple):
    """What a test did with its rate: "steady", "fell" or "rose", and the
    least of it there was as a share of the best. Of one that fell, the
    least after that best, even if it came back."""

    how: str
    share: float


def evened(curve: Sequence[float], units_per_s: float) -> tuple[float, ...]:
    """A `Curve` in stretches long enough to be compared: with
    `STRETCH_UNITS` in each, for a processor that does so many a second. What
    is left over goes with the last."""
    many = 1
    if units_per_s > 0:
        many = max(1, math.ceil(STRETCH_UNITS / (units_per_s * Curve.STEP_S)))
    starts = range(0, max(1, len(curve) // many) * many, many)
    ends = [*starts[1:], len(curve)]
    return tuple(sum(curve[start:end]) / (end - start) for start, end in zip(starts, ends) if end > start)


def held(curve: Sequence[float]) -> Optional[Held]:
    """None before there are two stretches to compare."""
    if len(curve) < 2 or max(curve) <= 0:
        return None
    best, least = 0.0, 1.0
    for rate in curve:
        best = max(best, rate)
        if best > 0:
            least = min(least, rate / best)
    if least < STEADY:
        return Held("fell", least)
    lowest = min(curve) / best
    return Held("steady" if lowest >= STEADY else "rose", lowest)


class ClockDrop(NamedTuple):
    """What the clock of a test's threads did. `how`: "stayed" (down from
    `minute` of the counted stretch on), "partly" (up from its lowest, in
    `minute`, but not to where it was), "back" (up again after its lowest,
    in `minute`) or "often" (it fell `times`, and rose in between)."""

    from_mhz: float
    to_mhz: float
    minute: int
    lowest_mhz: float
    how: str = "stayed"
    times: int = 1


def _falls(values: Sequence[float]) -> list[tuple[float, int]]:
    """Each fall of `CLOCK_FALL` or more, of a test's clock or of its rate:
    what it fell from, and the step it was there last. There is a new one
    once it rose as much from its lowest, wherever that left it."""
    falls: list[tuple[float, int]] = []
    high, at, low, falling = values[0], 0, values[0], False
    for step, value in enumerate(values):
        if falling:
            low = min(low, value)
            if value >= low + high * CLOCK_FALL:
                falling, high, at = False, value, step
        elif value >= high:
            high, at = value, step
        elif value <= high * (1 - CLOCK_FALL):
            falling, low = True, value
            falls.append((high, at))
    return falls


def sank_to(result: "Result") -> Optional[float]:
    """The lowest rate of a test, as a percentage of its best until then,
    where it sank and came back up, whole or in part, once at least: how it
    ended (`sustained`) says nothing of that. None in one that held, and in
    one that went down and stayed there."""
    seconds = result.measured_seconds or result.seconds_asked or 1
    curve = evened(result.curve, result.units / seconds)
    did = held(curve)
    if did is None or did.how != "fell":
        return None
    came_back = len(_falls(curve)) > 1 or curve[-1] / max(curve) >= did.share + CLOCK_FALL
    return did.share * 100 if came_back else None


def clock_dropped(result: "Result") -> Optional[ClockDrop]:
    """Whether the clock, in a standard or stability test, fell `CLOCK_FALL`
    or more, or ended `CLOCK_DROP` or more under where the counted stretch
    began. Each step is the mean of `Curve.STEP_S`, so there may be more
    falls than those seen. It says nothing of why: only Intel's counter says
    it throttled for heat (`throttled`)."""
    clocks = result.clock_curve
    if result.seconds_asked < STANDARD_S or len(clocks) < 2 or clocks[0] <= 0:
        return None

    def minute(step: int) -> int:
        return int(step * Curve.STEP_S // 60) + 1

    end, falls = clocks[-1], _falls(clocks)
    if not falls and end > clocks[0] * (1 - CLOCK_DROP):
        return None
    if len(falls) > 1:
        return ClockDrop(max(high for high, _at in falls), end, 0, min(clocks[falls[0][1]:]),
                         "often", len(falls))
    high, at = falls[0] if falls else (clocks[0], 0)
    lowest = min(range(at, len(clocks)), key=clocks.__getitem__)
    if end > high * (1 - CLOCK_DROP):
        return ClockDrop(high, end, minute(lowest), clocks[lowest], "back")
    # Since when it is down for good, and not the first time it dipped.
    up = max(step for step, mhz in enumerate(clocks) if mhz > high * (1 - CLOCK_DROP / 2))
    under = next(step for step in range(up, len(clocks)) if clocks[step] <= high * (1 - CLOCK_DROP))
    if end - clocks[lowest] >= high * CLOCK_FALL / 2:
        return ClockDrop(high, end, minute(lowest), clocks[lowest], "partly")
    return ClockDrop(high, end, minute(under), clocks[lowest])


def mean_mhz(result: "Result") -> Optional[float]:
    """The mean of the frequencies its threads ran at, where they could be
    read."""
    known = [thread.mhz for thread in result.threads if thread.mhz is not None]
    return sum(known) / len(known) if known else None


def clocks_now(cpu) -> list[int]:
    """The clock of each logical CPU that has one read, in Hz."""
    return [logical.freq_hz for logical in cpu.logical if logical.freq_hz]


def mean_clock_hz(cpu) -> Optional[float]:
    """The mean clock of the logical CPUs now, where it could be read."""
    clocks = clocks_now(cpu)
    return sum(clocks) / len(clocks) if clocks else None


# -- what it ran in --------------------------------------------------------------

class Watch:
    """The conditions of a test, from the snapshots the window or the
    terminal takes anyway: the one from before it starts, and those that
    come while it runs and after it ends. Nothing here reads the machine."""

    def __init__(self, before, plan: Optional[Plan] = None):
        """`before`: the latest snapshot when the test starts, or None.
        With its `plan`, it also keeps the clock of the test's threads once
        the warm-up is over."""
        self._before = before
        self._last = before
        self._peak = _temperature(before)
        self._plan = plan
        # The counted stretch: a snapshot after it, with the cores at rest,
        # would make any test's clock drop at the end.
        self._counting_from_ns = time.monotonic_ns() + round((plan.warmup if plan else 0) * 1e9)
        self._counting_to_ns = self._counting_from_ns + round((plan.seconds if plan else 0) * 1e9)
        # (ns, mean MHz of the test's threads) from each snapshot that counts.
        self._clocks: list[tuple[int, float]] = []
        # In the order they came, each once.
        self._brakes: dict[str, None] = {}

    def take(self, snapshot) -> None:
        self._last = snapshot
        if snapshot.pi_firmware is not None:
            self._brakes.update(dict.fromkeys(snapshot.pi_firmware.now or ()))
        degrees = _temperature(snapshot)
        if degrees is not None and (self._peak is None or degrees > self._peak):
            self._peak = degrees
        if (self._plan is not None
                and self._counting_from_ns <= snapshot.monotonic_ns <= self._counting_to_ns):
            cpus = set(self._plan.cpus)
            clocks = [cpu.freq_hz for cpu in snapshot.cpu.logical
                      if cpu.index in cpus and cpu.freq_hz]
            if clocks:
                self._clocks.append((snapshot.monotonic_ns, sum(clocks) / len(clocks) / 1e6))

    def clock_curve(self) -> tuple[float, ...]:
        """The mean clock over each whole `Curve.STEP_S` since the warm-up,
        and over the last stretch if it is at least half of one."""
        if not self._clocks:
            return ()
        step_ns = Curve.STEP_S * 1e9
        start = self._clocks[0][0]
        steps: dict[int, list[float]] = {}
        for ns, mhz in self._clocks:
            steps.setdefault(int((ns - start) // step_ns), []).append(mhz)
        last = max(steps)
        if last and (self._clocks[-1][0] - start) - last * step_ns < step_ns / 2:
            del steps[last]
        return tuple(sum(values) / len(values) for _n, values in sorted(steps.items()))

    def conditions(self) -> dict:
        """The `Result` fields they give."""
        before, after = self._before, self._last
        types = before.cpu.types if before is not None else ()
        # cpufreq sets them for each policy; in practice every CPU has the
        # same, and a type without a driver says nothing.
        clocks = [kind.clocks for kind in types]

        def first(name: str):
            return next((value for value in (getattr(c, name) for c in clocks)
                         if value is not None), None)

        batteries = before.batteries if before is not None else ()
        throttled, throttled_ms = _throttling(before, after)
        high, critical = (temperature_limits(before.cpu) if before is not None
                          else (None, None))
        virtual = None
        if before is not None and before.cpu.in_virtual_machine:
            virtual = next((kind.hypervisor for kind in types if kind.hypervisor), "unknown")
        return {
            # Two that differ are neither one's result nor the other's.
            "brand": (UNLIKE_PROCESSORS.join(before.cpu.brands) or types[0].brand) if types else None,
            "cores": sum(kind.cores for kind in types) if types else None,
            "logical": sum(kind.threads for kind in types) if types else None,
            "processors": before.cpu.processors if types else None,
            "governor": first("governor"),
            "driver": first("driver"),
            "energy_preference": first("energy_preference"),
            "turbo": first("turbo_enabled"),
            "on_battery": (any(battery.discharging for battery in batteries)
                           if batteries else None),
            "temperature_start_c": _temperature(before),
            "temperature_peak_c": self._peak,
            "temperature_end_c": _temperature(after),
            "temperature_high_c": high,
            "temperature_critical_c": critical,
            "throttled": throttled,
            "throttled_ms": throttled_ms,
            "firmware_brakes": tuple(self._brakes),
            "platform_profile": before.cpu.platform_profile if before is not None else None,
            "virtual": virtual,
            "clock_curve": self.clock_curve(),
        }

    def apply(self, result: Result) -> Result:
        return dataclasses.replace(result, **self.conditions())


class Busy:
    """How busy the rest of the machine is before a test: the snapshots'
    usage less what this process used meanwhile, over about `SPAN_S`, so
    that one busy second doesn't count."""

    SPAN_S = 3.0

    def __init__(self, own: Optional[Callable[[], float]] = None):
        """`own`: the seconds of processor this process has used."""
        self._own = own or _own_seconds
        self._last: Optional[tuple[float, float]] = None
        # (seconds, the others' share) of each snapshot, latest last.
        self._shares: collections.deque[tuple[float, float]] = collections.deque()

    def take(self, snapshot) -> None:
        at, own = snapshot.monotonic_ns / 1e9, self._own()
        last, self._last = self._last, (at, own)
        usage = snapshot.cpu.usage_percent
        cpus = len(snapshot.cpu.logical) or os.cpu_count() or 1
        if last is None or usage is None or at <= last[0]:
            return
        mine = (own - last[1]) / ((at - last[0]) * cpus) * 100
        self._shares.append((at, max(0.0, usage - mine)))
        while self._shares and at - self._shares[0][0] >= self.SPAN_S:
            self._shares.popleft()

    def forget(self) -> None:
        """Start over: while a test runs, its child isn't this process's
        own time until it has been waited for."""
        self._last = None
        self._shares.clear()

    def others(self) -> Optional[float]:
        """The others' mean share, as a percentage, or None before
        `SPAN_S` of snapshots."""
        if not self._shares or self._last is None:
            return None
        if self._last[0] - self._shares[0][0] < self.SPAN_S - 1.0 - 1e-6:
            return None
        return sum(share for _at, share in self._shares) / len(self._shares)


def _own_seconds() -> float:
    """This process's processor time and that of the children it has waited
    for, such as a finished test."""
    times = os.times()
    return times.user + times.system + times.children_user + times.children_system


def slow_threads(logical: Sequence) -> dict[int, int]:
    """The busy threads clocked well under the other busy threads of their
    kind of core right now, each with those threads' median clock. Each
    kind against its own: an efficient core always runs below a fast one."""
    kinds: dict[str, list] = collections.defaultdict(list)
    for cpu in logical:
        if cpu.freq_hz and (cpu.usage_percent or 0.0) >= WORKING_PCT:
            kinds[cpu.type_key].append(cpu)
    slow = {}
    for busy in kinds.values():
        if len(busy) < 2:
            continue
        clocks = sorted(cpu.freq_hz for cpu in busy)
        middle = len(clocks) // 2
        median = (clocks[middle] if len(clocks) % 2
                  else round((clocks[middle - 1] + clocks[middle]) / 2))
        slow.update({cpu.index: median for cpu in busy if cpu.freq_hz < median * SLOW_SHARE})
    return slow


def warnings_before(snapshot, others: Optional[float] = None) -> tuple[str, ...]:
    """What would take from a test started now, as codes: "battery",
    "saving", "turbo_off" and "busy", this one from `others`, the rest of
    the machine's share (`Busy`)."""
    if snapshot is None:
        return ()
    found = []
    if any(battery.discharging for battery in snapshot.batteries):
        found.append("battery")
    clocks = [kind.clocks for kind in snapshot.cpu.types]
    if (snapshot.cpu.platform_profile in SAVING_PROFILES
            or any(_saving(c.energy_preference, c.governor, c.driver) for c in clocks)):
        found.append("saving")
    if any(c.turbo_supported and c.turbo_enabled is False for c in clocks):
        found.append("turbo_off")
    if others is not None and others > BUSY_PCT:
        found.append("busy")
    return tuple(found)


def _reference() -> dict:
    try:
        reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return reference if isinstance(reference, dict) else {}


def reference_scales() -> tuple[str, ...]:
    """The scales the reference machine was measured on, the newest last."""
    tables = _reference().get("tables")
    return tuple(tables) if isinstance(tables, dict) else ()


def reference_machine(scale: Optional[str]) -> Optional[str]:
    """The processor that scores `REFERENCE_SCORE` on `scale`, as its brand
    string says."""
    measured = _reference().get("measured")
    if not isinstance(measured, dict) or not isinstance(measured.get(scale), dict):
        return None
    machine = measured[scale].get("machine")
    return machine if isinstance(machine, str) and machine else None


def rays_curve(result: Result) -> tuple[float, ...]:
    """Its curve in rays per second, the unit its figure is shown in: the
    same work, counted another way."""
    if not result.rate or not result.rays_per_s:
        return ()
    return tuple(value * result.rays_per_s / result.rate for value in result.curve)


def score(result: Result) -> Optional[float]:
    """The result against the reference machine's, which is 1000, on the
    same scale and with the same threads; None until the reference is
    measured there."""
    if not result.measured or result.scale is None:
        return None
    return points(result.rate, result.scale, result.threads_asked)


def points(rate: float, scale: str, threads: str) -> Optional[float]:
    """The score of that work per second on `scale`, with `threads` (ALL or
    ONE); None where the reference machine wasn't measured."""
    tables = _reference().get("tables")
    if not isinstance(tables, dict):
        return None
    reference = tables.get(scale, {}).get(threads)
    if not isinstance(reference, (int, float)) or reference <= 0:
        return None
    return rate / reference * REFERENCE_SCORE


def left_out(result: Result) -> tuple[str, ...]:
    """Why a test isn't one to set beside other machines', as codes; none if
    it is: "length" (only the standard one is), those of `unranked` and
    "no_score" (no reference to score it against). Without a figure, only
    that, and whether it calculated wrong: the rest says nothing of it."""
    if not result.measured:
        return ("unmeasured", "wrong") if result.wrong else ("unmeasured",)
    found = [] if result.seconds_asked == STANDARD_S else ["length"]
    found += unranked(result)
    if score(result) is None:
        found.append("no_score")
    return tuple(found)


def comparable(result: Result) -> bool:
    """Whether a test is one to set beside other machines' (`left_out`)."""
    return not left_out(result)


def latest_comparable(results: Sequence[Result], threads: str) -> Optional[Result]:
    """The newest comparable test of `results` with `threads` (ALL or ONE)."""
    return max((result for result in results
                if result.threads_asked == threads and comparable(result)),
               key=lambda result: result.timestamp, default=None)


def warnings_after(result: Result) -> tuple[str, ...]:
    """What a finished test has to be read with, as codes: those of
    `warnings_before` as it ran, "throttled", "undervoltage" (a Raspberry Pi's
    firmware says it was short of it), "firmware" (or that it held it down for
    the heat), "clock_dropped" (`clock_dropped`), "hot" (it reached the high
    limit its sensor declares), "virtual" and "limited" (fewer CPUs than
    the machine has, or a quota)."""
    found = []
    if result.on_battery:
        found.append("battery")
    if (result.platform_profile in SAVING_PROFILES
            or _saving(result.energy_preference, result.governor, result.driver)):
        found.append("saving")
    if result.turbo is False:
        found.append("turbo_off")
    if result.background_pct is not None and result.background_pct > BUSY_PCT:
        found.append("busy")
    if result.throttled:
        found.append("throttled")
    if "undervoltage" in result.firmware_brakes:
        found.append("undervoltage")
    elif result.firmware_brakes:
        found.append("firmware")
    if clock_dropped(result) is not None:
        found.append("clock_dropped")
    if reached_high(result):
        found.append("hot")
    if result.virtual or result.container:
        found.append("virtual")
    if limited(result):
        found.append("limited")
    return tuple(found)


def braked_by_heat(warnings: Sequence[str]) -> bool:
    """Whether a test with these `warnings_after` was held down by the heat."""
    return any(code in HEAT_BRAKES for code in warnings)


def reached_high(result: Result) -> bool:
    """Whether the processor got to the high limit its sensor declares."""
    return (result.temperature_peak_c is not None and result.temperature_high_c is not None
            and result.temperature_peak_c >= result.temperature_high_c)


def limited(result: Result) -> bool:
    """Whether the test had less of the processor than the machine has:
    fewer CPUs to run on, or a quota of them."""
    if result.threads_asked != ALL:
        return False
    fewer = (result.cpus_allowed is not None and result.logical is not None
             and result.cpus_allowed < result.logical)
    quota = (result.cpu_quota is not None and result.cpus_allowed is not None
             and result.cpu_quota < result.cpus_allowed)
    return fewer or quota


def unranked(result: Result) -> tuple[str, ...]:
    """Why the result isn't set beside other machines', as codes; none if it
    is. It stays in this machine's history all the same. "unmeasured" (no
    figure), "wrong" (units that didn't give their fingerprint: never
    ranked) and those of `unranked_by`."""
    found = []
    if not result.measured:
        found.append("unmeasured")
    if result.wrong:
        found.append("wrong")
    return (*found, *unranked_by(warnings_after(result), result.background_pct))


def unranked_by(warnings: Sequence[str], background_pct: Optional[float]) -> tuple[str, ...]:
    """The part of `unranked` that a report says too, for the window and for
    `tools/add_cpu_result.py`, which reads reports: of a test's `warnings`
    (`warnings_after`), those out of `RANKED_WARNINGS`; "busy" (other
    programs over `RANKED_BUSY_PCT`, under what "busy" warns of) and
    "others_unknown" (saved before that was measured)."""
    found = [code for code in warnings if code not in RANKED_WARNINGS and code != "busy"]
    if background_pct is None:
        found.append("others_unknown")
    elif background_pct > RANKED_BUSY_PCT:
        found.append("busy")
    return tuple(found)


def temperature_limits(cpu) -> tuple[Optional[float], Optional[float]]:
    """The high and critical limits of the processor's temperature, as
    `thermal` takes them: the high one from the maker's sheet only where the
    sensor declares neither. Where the high one is where the firmware asks
    for every fan (coretemp's), the test's is the critical one: an i5-4570
    at 83 °C was said to be above its maximum, 80 °C."""
    from . import thermal

    high, critical = thermal.limits(cpu.temp_high_c, cpu.temp_critical_c)
    if high is None and critical is None:
        high = thermal.limit(cpu.temp_sheet_high_c)
    if cpu.temp_high_is_fans and critical is not None:
        high = critical
    return high, critical


def critical(snapshot) -> bool:
    """Whether the processor is at the critical temperature its sensor
    declares: the one case a test stops by itself."""
    from . import thermal

    return snapshot is not None and snapshot.cpu.temp_level == thermal.CRITICAL


def _saving(preference: Optional[str], governor: Optional[str], driver: Optional[str]) -> bool:
    if preference in SAVING_PREFERENCES:
        return True
    # Without its driver it isn't known which «powersave» it is.
    return governor == "powersave" and driver is not None and driver not in SELF_CLOCKED


def _temperature(snapshot) -> Optional[float]:
    return snapshot.cpu.temperature_c if snapshot is not None else None


def _throttling(before, after) -> tuple[Optional[bool], Optional[int]]:
    """Whether the processor throttled for temperature between the two
    snapshots, and for how long: what Intel's counters since boot say."""
    from .providers.counters import increase

    if before is None or after is None:
        return None, None
    first, last = before.cpu.thermal_throttle, after.cpu.thermal_throttle
    if first is None or last is None:
        return None, None
    times = (increase(first.package_count, last.package_count),
             increase(first.core_count, last.core_count))
    if None in times:
        return None, None
    return any(times), increase(first.package_ms, last.package_ms)


class Load:
    """What other programs take of the machine while this process works:
    the whole machine's busy jiffies less this process's own and those of
    the Silux that started it, read at the same moment. Called in the test's
    child, which is the process; its parent is the window that paints the
    test, or the terminal's Silux."""

    # The most the others took is looked for in windows about this long.
    WINDOW_S = 1.0

    def __init__(self, read: Optional[Callable[[], Optional["Reading"]]] = None):
        # The parent of the start: were it to die, another process would
        # take its place.
        self._read = read or functools.partial(_times, os.getppid())
        self._first = self._last = self._read()
        self.peak: Optional[float] = None

    def take(self) -> None:
        now = self._read()
        share, _silux = _shares(self._last, now, self.WINDOW_S)
        if share is not None:
            self.peak = share if self.peak is None else max(self.peak, share)
        # Whatever came of it, this is where the next window starts.
        self._last = now

    def whole(self) -> Optional[float]:
        """Over everything since it was made."""
        return _shares(self._first, self._read(), 0.0)[0]

    def silux(self) -> Optional[float]:
        """What the Silux that started the test took meanwhile, over
        everything since it was made; None if it couldn't be read."""
        return _shares(self._first, self._read(), 0.0)[1]


class Reading(NamedTuple):
    at: float
    # The whole machine's jiffies, and this process's own.
    total: int
    idle: int
    own: int
    # Those of the Silux that started it; None if they couldn't be read.
    silux: Optional[int] = None


def _times(silux: int) -> Optional[Reading]:
    """Now: the whole machine's total and idle jiffies, this process's own,
    every thread's, and those of the process `silux`."""
    from .providers import procfs

    machine = procfs.times().get("cpu")
    if machine is None:
        return None
    own = os.times()
    ticks = os.sysconf("SC_CLK_TCK")
    return Reading(time.monotonic(), machine[0], machine[1],
                   round((own.user + own.system) * ticks), _jiffies_of(silux))


def _jiffies_of(pid: int) -> Optional[int]:
    """The processor time of every thread of a process, in jiffies, without
    its children's (proc_pid_stat(5), utime and stime); None if it is gone,
    or if /proc is another PID namespace's, where that number is someone
    else (a sandbox that doesn't mount its own)."""
    try:
        if os.readlink("/proc/self") != str(os.getpid()):
            return None
        with open(f"/proc/{pid}/stat", encoding="utf-8", errors="replace") as handle:
            # The name goes in parentheses and can have its own, and spaces.
            fields = handle.read().rpartition(")")[2].split()
        return int(fields[11]) + int(fields[12])
    except (OSError, ValueError, IndexError):
        return None


def _shares(before: Optional[Reading], after: Optional[Reading],
            interval_s: float) -> tuple[Optional[float], Optional[float]]:
    """The share of the machine between two readings that others took, and
    Silux, as percentages."""
    from .providers.counters import increase, window_s

    if before is None or after is None:
        return None, None
    if window_s(before.at, after.at, interval_s) is None:
        return None, None
    total, idle, own = (increase(a, b) for a, b in zip(before[1:4], after[1:4]))
    if not total or idle is None or own is None:
        return None, None
    silux = (None if before.silux is None or after.silux is None
             else increase(before.silux, after.silux))
    # Ticks counted a little apart can leave the others a hair below zero.
    others = max(0.0, (total - idle - own - (silux or 0)) / total * 100)
    return round(others, 1), None if silux is None else round(silux / total * 100, 1)


def make_plan(allowed: Sequence[int], threads: str = ALL, seconds: float = 60.0,
              types=None, isa: Optional[str] = None) -> Plan:
    """The plan for every CPU in `allowed`, or for one: a CPU of the fast
    core type where the model's `types` say which that is."""
    from . import memtest

    cpus = tuple(allowed)
    if threads == ONE:
        one, _caches = memtest.pick_cpu(types, cpus)
        cpus = () if one is None else (one,)
    return Plan(seconds=float(seconds), cpus=cpus, threads=threads, isa=isa,
                warmup=warmup_for(seconds))


def make_plans(allowed: Sequence[int], threads: str = ALL, seconds: float = STANDARD_S,
               types=None, isa: Optional[str] = None) -> tuple[Plan, ...]:
    """The tests to run one after another: BOTH is every CPU and then one."""
    kinds = (ALL, ONE) if threads == BOTH else (threads,)
    return tuple(make_plan(allowed, kind, seconds, types, isa) for kind in kinds)


# -- running it --------------------------------------------------------------

def native_module():
    """`silux_bench` if it is installed and has this test, or None."""
    try:
        import silux_bench
    except ImportError:
        return None
    return silux_bench if hasattr(silux_bench, "render_run") else None


def fits(machine: Optional[str] = None, available: Optional[int] = None) -> bool:
    """Whether a test fits in the memory that is free now. Not asked on an
    x86, which starts it as it always has: a board may have 1 GB in all."""
    if features.is_x86(machine or os.uname().machine):
        return True
    if available is None:
        from . import membench

        available = membench._available_memory()
    return available is None or available >= RUN_BYTES


def run(plan: Plan, on_message: Optional[Callable[[dict], None]] = None,
        stop: Optional[threading.Event] = None,
        picture: Optional[Picture] = None) -> Result:
    """Run the test in a child process and wait for it. Call from a thread.

    `on_message` gets what the child says as it goes, some fifteen times a
    second (`Live` reads it); the result keeps its rate every ten seconds
    (`Curve`). Setting `stop` asks the child to stop, and kills it if it
    doesn't: a test that was stopped has no figure, but keeps what it
    checked until then if the child answered. The child paints every tile
    it finishes in `picture`.
    """
    started = time.time()
    asked = {"timestamp": started, "threads_asked": plan.threads,
             "seconds_asked": plan.seconds, "depth": plan.depth, "version": __version__,
             "container": in_container(), "cpu_quota": cpu_quota(),
             "cpus_allowed": len(plan.cpus) if plan.threads == ALL else None}
    if native_module() is None:
        return Result(reason="no_module", **asked)
    if not fits():
        return Result(reason="no_memory", **asked)
    if not plan.cpus:
        return Result(reason="failed", detail="no CPU to run on", **asked)
    for_child = dataclasses.asdict(plan)
    if picture is not None:
        for_child["frame_fd"] = picture.fd
    curve = Curve(plan.warmup)

    def heard(message: dict) -> None:
        curve.take(message)
        if on_message is not None:
            on_message(message)

    outcome = childrun.run("silux.cputest", json.dumps(for_child),
                           heard, stop, plan.seconds + plan.warmup + MARGIN_S,
                           pass_fds=() if picture is None else (picture.fd,),
                           grace_s=GRACE_S)
    if outcome.not_started is not None:
        return Result(reason="not_started", detail=outcome.not_started, **asked)
    if outcome.cancelled and outcome.answer is None:
        return Result(reason="cancelled", interrupted=True, **asked)
    if outcome.answer is None:
        return Result(reason="failed", detail=outcome.detail, **asked)
    return _result(outcome.answer, asked, stopped=outcome.cancelled, curve=curve.points())


def run_watched(collector, allowed: Sequence[int], threads: str, seconds: float,
                follow: Optional[Callable[[Plan], Optional[Callable]]] = None,
                see: Optional[Callable] = None) -> Result:
    """The test on the CPUs `allowed`, with what it ran in from snapshots of
    `collector`: one before it, one every `WATCH_EVERY_S` while it runs and
    one after. Nothing is saved. `follow` gets the plan as it starts, and
    gives what hears the child as it goes (`run`'s `on_message`); `see` gets
    each of those snapshots but the last."""
    snapshot = collector.snapshot()
    if see is not None:
        see(snapshot)
    plan = make_plan(allowed, threads, seconds,
                     types=snapshot.cpu.types if snapshot.cpu else None)
    watch = Watch(snapshot, plan)
    done = threading.Event()

    def watching() -> None:
        while not done.wait(WATCH_EVERY_S):
            taken = collector.snapshot()
            watch.take(taken)
            if see is not None:
                see(taken)

    watcher = threading.Thread(target=watching, daemon=True)
    watcher.start()
    try:
        result = run(plan, None if follow is None else follow(plan))
    finally:
        done.set()
        watcher.join()
    watch.take(collector.snapshot())
    return watch.apply(result)


def in_container() -> bool:
    """Whether this process runs in a container that says so: the marks
    Docker and Podman leave, as the package power's notice reads them."""
    from .providers.rapl import _in_a_container

    return _in_a_container()


def cpu_quota() -> Optional[float]:
    """The tightest CPU quota of this process's control group and those
    above it, in CPUs (cgroup v2's `cpu.max`); None without one."""
    from . import sysroot

    try:
        with open(sysroot.path("/proc/self/cgroup"), encoding="utf-8") as handle:
            line = next((line for line in handle if line.startswith("0::")), "")
    except OSError:
        return None
    group = pathlib.PurePosixPath(line[3:].strip() or "/")
    tightest = None
    for folder in (group, *group.parents):
        try:
            with open(sysroot.path(f"/sys/fs/cgroup{folder}/cpu.max".replace("//", "/")),
                      encoding="utf-8") as handle:
                quota, period = handle.read().split()[:2]
        except (OSError, ValueError):
            continue
        if quota == "max" or not period.isdigit() or int(period) <= 0:
            continue
        try:
            cpus = int(quota) / int(period)
        except ValueError:
            continue
        tightest = cpus if tightest is None else min(tightest, cpus)
    return tightest


def _result(answer: dict, asked: dict, stopped: bool = False,
            curve: tuple[float, ...] = ()) -> Result:
    threads = tuple(Thread(**saved.known(Thread, t)) for t in answer.get("threads", ()))
    wrong = answer.get("wrong", ())
    reason = answer.get("reason")
    detail = answer.get("detail", "")
    interrupted = stopped or bool(answer.get("interrupted"))
    if wrong and reason is None:
        # A unit that doesn't give its fingerprint is a wrong calculation:
        # there is no figure, and the result says which CPUs. That a test
        # was stopped matters less.
        reason = "wrong_units"
        detail = json.dumps(list(wrong)[:50])
    elif interrupted and reason is None:
        reason = "cancelled"
    figure = reason is None
    return Result(
        isa=answer.get("isa"), rate=answer.get("rate") if figure else None,
        rays_per_s=answer.get("rays_per_s") if figure else None,
        units=int(answer.get("units", 0)),
        measured_seconds=answer.get("measured_seconds"), threads=threads,
        table=answer.get("table"), checked=int(answer.get("checked", 0)),
        # The module lists some wrong units and counts the rest (`wrong_more`).
        wrong=len(wrong) + int(answer.get("wrong_more", 0)), reason=reason, detail=detail,
        interrupted=interrupted, engine_version=answer.get("engine_version"),
        background_pct=answer.get("background_pct"),
        background_peak_pct=answer.get("background_peak_pct"),
        silux_pct=answer.get("silux_pct"), curve=curve, **asked)


# -- the child ---------------------------------------------------------------

def _measure(plan: dict, module, control) -> dict:
    return module.render_run(
        seconds=plan["seconds"], cpus=list(plan["cpus"]), isa=plan.get("isa"),
        warmup=plan.get("warmup", 3.0), depth=plan.get("depth", 1),
        report_fd=sys.stdout.fileno(),
        frame_fd=plan.get("frame_fd"), control=control)


def main() -> int:
    # What it holds goes with this process, whatever the window died of.
    childrun.die_with_parent()
    plan = json.loads(sys.argv[1])

    def emit(message: dict) -> None:
        sys.stdout.write(json.dumps(message) + "\n")
        sys.stdout.flush()

    module = native_module()
    if module is None:
        emit({"result": {"reason": "no_module"}})
        return 0
    control = module.Control()
    # The parent closes this process's input to ask it to stop.
    childrun.when_input_closes(control.cancel)
    load = Load()
    done = threading.Event()

    def follow() -> None:
        while not done.wait(Load.WINDOW_S):
            load.take()

    follower = threading.Thread(target=follow, daemon=True)
    follower.start()
    try:
        answer = _measure(plan, module, control)
    except Exception as error:  # whatever it was, the parent says it
        key = error.args[0] if len(error.args) == 2 else "failed"
        answer = {"reason": str(key), "detail": str(error.args[-1] if error.args else error)}
    done.set()
    follower.join(timeout=2 * Load.WINDOW_S)
    answer = dict(answer, background_pct=load.whole(), background_peak_pct=load.peak,
                  silux_pct=load.silux(),
                  engine_version=getattr(module, "CPU_ENGINE_VERSION", None))
    emit({"result": answer})
    return 0


# -- this machine's earlier tests --------------------------------------------

def history_path() -> pathlib.Path:
    from . import history

    return history.data_dir() / "cpu-tests.json"


# The part of a saved test that is a list of rows of its own, and the field
# that tells one row from another.
PARTS = (("threads", Thread, ("cpu",), ()),)


def _from_dict(row: dict) -> Result:
    # JSON gives the curves back as lists.
    row = dict(row, curve=tuple(row.get("curve") or ()),
               clock_curve=tuple(row.get("clock_curve") or ()),
               firmware_brakes=tuple(row.get("firmware_brakes") or ()))
    return saved.from_dict(Result, row, PARTS)


def load_history() -> list[Result]:
    """Saved tests, newest first."""
    return saved.load(history_path(), HISTORY_VERSION, _from_dict)


def save_history(results: Sequence[Result]) -> bool:
    return saved.save(history_path(), HISTORY_VERSION, results[:MAX_ENTRIES], PARTS)


def append_history(result: Result) -> list[Result]:
    results = [result] + load_history()
    save_history(results)
    return results[:MAX_ENTRIES]


def clear_history() -> None:
    try:
        history_path().unlink()
    except OSError:
        pass


if __name__ == "__main__":
    raise SystemExit(main())
