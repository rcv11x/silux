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
