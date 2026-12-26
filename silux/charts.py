"""What the charts draw, kept apart from the widgets that draw it.

The window keeps one `ChartHistory` for the whole session: the pages and
their charts can be rebuilt or let go, and their curves are still there. A
point comes with its sample's time and only ever goes at the end, so a writer
could take them to a file in batches.
"""

from __future__ import annotations

import functools
import math
import time
import weakref
from collections import deque
from typing import Callable, NamedTuple, Optional

from .model import plausible

# The widest chart's ninety points and the one going out by the left while
# it glides.
POINTS_KEPT = 91
# How far the clock moves against the monotonic one before a point's time is
# worked out anew: less is the clock being kept in step.
CLOCK_MOVED_S = 0.5


# Where the axis of a chart with guides can end, times a power of ten: figures
# read at a glance whose half is another one.
GUIDE_STEPS = (1.0, 1.2, 1.5, 2.0, 2.4, 3.0, 4.0, 5.0, 6.0, 8.0)


def guide_top(high: float) -> float:
    """The lowest round figure an axis from zero can end at with `high` in
    it: 100 % is itself, and 44.5 W goes in one of 50 W."""
    if not (high > 0 and math.isfinite(high)):
        return 1.0
    decade = 10.0 ** math.floor(math.log10(high))
    # Written in six figures: 0.3 and not 0.30000000000000004.
    return next(top for step in (*GUIDE_STEPS, 10.0)
                if (top := float(f"{step * decade:.6g}")) >= high * (1 - 1e-9))


# The least an axis with guides reaches, by unit: a tenth of a watt of noise
# filled the height, with guides at hundredths no reading of ours has.
LEAST_TOP = {"W": 1.0, "Hz": 100e6}
# An axis of its own points shrinks once they ask for less than this share of
# it: a peak that has gone lets it down, and a figure that comes and goes
# doesn't move it.
GUIDED_SHRINK = 0.4
# How far under the top of its own axis the highest point stays, so that a
# round figure isn't taken for the part's maximum.
OPEN_ROOM = 1.05
# An axis that went past its usual end (a limit, 100 °C) comes back to it once
# its points are under this share of it. A card that works at its limit goes
# a watt over and under all the time, and the scale jumped with it.
PAST_STAYS = 0.95


def guided_ends(unit: str, low: float, high: float, limit: Optional[float] = None,
                before: Optional[float] = None,
                shown: tuple[float, float] = (1.0, 0.0)) -> Optional[tuple[float, float]]:
    """Where the axis of a chart on its part's page starts and ends, with
    points from `low` to `high` in it, in the unit they are kept in. Always
    from the zero that is read, and with an end whose half reads well too.

    - A usage: 100 %.
    - A temperature: 100 °C, or 200 °F. `shown` is what is read of a value
      kept, by how much and plus how much (`render.shown_unit`).
    - A power with a limit in force (`limit`): that one.
    - A clock, and a power with no limit: the first round figure over what was
      measured, never a maximum that a driver or a table gives.

    Past its end the axis grows at once to hold the point. `before`, the end
    it has now, stays while the points still ask for a good part of it, and
    past a usual end, until they are well under that one (`PAST_STAYS`).

    None with a point under zero (a card in the frost): half of the axis
    wouldn't be half of anything, and it goes without guides."""
    factor, plus = shown if unit == "°C" else (1.0, 0.0)
    zero = (0.0 - plus) / factor
    if low < zero:
        return None
    if unit == "%":
        return 0.0, max(100.0, high)
    if unit == "°C":
        usual = 200.0 if plus else 100.0
    else:
        usual = limit if unit == "W" and limit and limit > 0 else None
    need = high * factor + plus
    had = before * factor + plus if before is not None else 0.0
    if not math.isclose(guide_top(had), had):
        # Not a round one: a limit, which has changed since if it isn't this.
        had = 0.0
    if usual is not None and need <= usual * (PAST_STAYS if had > usual else 1.0):
        top = usual
    else:
        # Of one still close under its limit, the first round figure past it.
        top = guide_top(max(need, usual * (1 + 1e-6)) if usual is not None
                        else max(need * OPEN_ROOM, LEAST_TOP.get(unit, 0.0)))
        if had and need <= had and top > had * GUIDED_SHRINK:
            top = had
    return zero, (top - plus) / factor


def home_end(unit: str, high: float, ceiling: Optional[float] = None,
             before: Optional[float] = None) -> float:
    """Where the axis of one of Home's two big charts ends, from zero: a round
    figure over the range's own end when its card gives one (a usage's 100 %,
    a clock's maximum), or over its points, kept as in `guided_ends`."""
    if ceiling is not None:
        return guide_top(ceiling)
    need = max(LEAST_TOP.get(unit, 0.0), high)
    if before is not None and need <= before and guide_top(need) > before * GUIDED_SHRINK:
        return before
    return guide_top(need)


# What the figures of a big view go by, times a power of ten.
MARK_STEPS = (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 7.5, 8.0)
# How far under its end the figure before it stays, as a share of the axis:
# closer, one is written on the other.
MARKS_APART = 0.06


def five_marks(top: float, ends_there: bool = False) -> tuple[float, ...]:
    """The five figures of a big view from zero, all round.

    With an end that means something (`ends_there`: a usage's 100 %, a power's
    limit) the axis ends at it: 0, 25, 50, 75 and 100 %, and where its quarter
    isn't round, four round ones and the limit: 0, 100, 200, 300 and 340 W.
    Otherwise the four steps are even and the axis ends at the last, the
    first that holds `top`: 0, 1.5, 3, 4.5 and 6 GHz for one of 5."""
    decade = 10.0 ** math.floor(math.log10(top / 4))
    steps = [float(f"{step * scale:.6g}") for scale in (decade, decade * 10) for step in MARK_STEPS]
    if not ends_there:
        # Not by 0.75: «2.25 GHz» isn't read at a glance.
        step = next(step for step in steps if 4 * step >= top * (1 - 1e-9)
                    and f"{step:.1e}"[:3] != "7.5")
        return tuple(float(f"{step * n:.6g}") for n in range(5))
    step = next((step for step in steps if math.isclose(4 * step, top)), None)
    if step is None:
        least, most = top / 4, top * (1 - MARKS_APART) / 3
        # The roundest that fits: tens before fives, and those before units.
        step = next(first for unit in (decade * 10, decade * 5, decade, decade / 2, decade / 10)
                    if (first := math.ceil(least / unit - 1e-9) * unit) <= most)
    return (*(float(f"{step * n:.6g}") for n in range(4)), top)


class Guides(NamedTuple):
    """A chart's scale for whoever draws the same thing bigger: `ends(low,
    high, before)`, as `guided_ends` gives them, `marks(top)`, the figures of
    an axis that ends there, and `figure(value, top)`, how one is written."""

    ends: Callable[[float, float, Optional[float]], Optional[tuple[float, float]]]
    marks: Callable[[float], tuple[float, ...]]
    figure: Callable[[float, float], str]


class Series(NamedTuple):
    """What a chart draws: one quantity, of one thing, in one unit.

    `key` says what and of what, raw ("gpu:0000:00:02.0/power"); `unit` is
    one of `model.PLAUSIBLE`, always the base one (°C, not the °F shown:
    converting is for the text), and `ceiling` lowers its top where the thing
    itself says it (a link's speed). A chart never draws one series over
    another: megahertz after percentages would be one line meaning nothing.
    """

    key: str
    unit: str
    ceiling: Optional[float] = None


class Shown(NamedTuple):
    """What a chart shows: its series, the range it is drawn in (None: its
    own points'), and from when (`since`, None: all its history)."""

    series: Series
    limits: Optional[tuple] = None
    since: Optional[int] = None


class ChartHistory:
    """Every series' recent points, with their time, and what each chart
    shows of them.

    A chart is a name ("home/cpu"): whoever draws it asks for its points,
    and is told when new ones come (`watch`), held weakly, so a chart that
    is let go doesn't stay alive through this.
    """

    def __init__(self, sink: Optional[Callable[[str, str, float, int], None]] = None) -> None:
        self._points: dict[Series, deque[tuple[int, float]]] = {}
        self._shown: dict[str, Shown] = {}
        self._watchers: dict[str, weakref.WeakMethod] = {}
        # Where each kept point goes besides memory: the history on disk
        # (`history_store.HistoryStore.record_monotonic`), as (key, unit,
        # value, monotonic ns).
        self._sink = sink
        # What turns a point's time into the clock's, each from when it holds
        # (monotonic ns, seconds to add): it changes when the machine is
        # suspended, which the monotonic clock doesn't count, and when the
        # clock is set.
        self._clock_offsets: deque[tuple[int, float]] = deque(maxlen=POINTS_KEPT)

    def add(self, chart: str, series: Series, value: Optional[float],
            limits: Optional[tuple] = None, at: Optional[int] = None) -> None:
        """A point of `series` for `chart`. A series other than the one it
        showed starts the chart over. A missing value adds nothing, and one
        its unit can't hold (`model.plausible`) is left out."""
        at = time.monotonic_ns() if at is None else at
        before = self._shown.get(chart)
        shown = before
        if shown is None or shown.series != series:
            shown = Shown(series, shown.limits if shown else None, since=at)
        if limits is not None:
            shown = shown._replace(limits=limits)
        self._shown[chart] = shown
        if self._keep(series, value, at):
            self._tell_showing(series, new_point=True)
        elif shown != before:
            self._tell(chart, new_point=False)

    def record(self, series: Series, value: Optional[float], at: Optional[int] = None) -> None:
        """A point of `series`, whether or not a chart shows it now."""
        if self._keep(series, value, time.monotonic_ns() if at is None else at):
            self._tell_showing(series, new_point=True)

    def _keep(self, series: Series, value: Optional[float], at: int) -> bool:
        if value is None or not plausible(value, series.unit, series.ceiling):
            return False
        points = self._points.get(series)
        if points is None:
            # One series per thing: the points it had under another ceiling
            # (a link that changed speed) would come back with a gap in time.
            for old in [s for s in self._points if s.key == series.key]:
                del self._points[old]
            points = self._points[series] = deque(maxlen=POINTS_KEPT)
        if points and points[-1][0] == at:
            # The same sample through another chart (Home's and CPU's usage):
            # already handed to the sink.
            points[-1] = (at, float(value))
            return True
        points.append((at, float(value)))
        offset = time.time() - time.monotonic()
        if not self._clock_offsets or abs(offset - self._clock_offsets[-1][1]) > CLOCK_MOVED_S:
            self._clock_offsets.append((at, offset))
        if self._sink is not None:
            self._sink(series.key, series.unit, float(value), at)
        return True

    def set_sink(self, sink: Optional[Callable[[str, str, float, int], None]]) -> None:
        """Where each point goes from now on besides memory (see `__init__`)."""
        self._sink = sink

    def recent(self, series: Series) -> list[tuple[float, float]]:
        """The points of `series` kept in memory, (seconds since the epoch,
        value), oldest first: the last ones, which the history on disk may
        not have. Each at the time it was when it came: with today's offset,
        those from before a suspension landed where the machine slept."""
        found = []
        offsets = list(self._clock_offsets)
        for at, value in self._points.get(series, ()):
            while len(offsets) > 1 and offsets[1][0] <= at:
                offsets.pop(0)
            found.append((at / 1e9 + offsets[0][1], value))
        return found

    def show(self, chart: str, series: Series) -> None:
        """`chart` shows `series` with all the history it has: a series kept
        whether or not it is the one shown (each disk's)."""
        shown = self._shown.get(chart)
        if shown is None or shown.series != series or shown.since is not None:
            self._shown[chart] = Shown(series, shown.limits if shown else None)
            self._tell(chart, new_point=False)

    def set_limits(self, chart: str, limits: Optional[tuple]) -> None:
        shown = self._shown.get(chart)
        if shown is not None and shown.limits != limits:
            self._shown[chart] = shown._replace(limits=limits)
            self._tell(chart, new_point=False)

    def drop(self, key: str) -> None:
        """Let go of the points of the thing `key` is (a disk that left)."""
        for series in [s for s in self._points if s.key == key]:
            del self._points[series]

    def shown(self, chart: str) -> Optional[Shown]:
        return self._shown.get(chart)

    def values(self, chart: str, count: int) -> list[float]:
        """The last `count` values `chart` shows, oldest first."""
        shown = self._shown.get(chart)
        if shown is None:
            return []
        points = self._points.get(shown.series, ())
        values = [value for at, value in points if shown.since is None or at >= shown.since]
        return values[-count:]

    def watch(self, chart: str, told: Callable[[bool], None]) -> Callable[[], None]:
        """`told(new_point)` whenever what `chart` shows changes. A bound
        method, held weakly. Returns what stops it, for when its widget is
        destroyed: the Python object can outlive the C++ one."""
        watcher = self._watchers[chart] = weakref.WeakMethod(told)
        return functools.partial(self._unwatch, chart, watcher)

    def _unwatch(self, chart: str, watcher: weakref.WeakMethod) -> None:
        # A chart built again under the same name may have taken over.
        if self._watchers.get(chart) is watcher:
            del self._watchers[chart]

    def _tell(self, chart: str, new_point: bool) -> None:
        watcher = self._watchers.get(chart)
        told = watcher() if watcher is not None else None
        if told is not None:
            told(new_point)

    def _tell_showing(self, series: Series, new_point: bool) -> None:
        for chart in [c for c, shown in self._shown.items() if shown.series == series]:
            self._tell(chart, new_point)
