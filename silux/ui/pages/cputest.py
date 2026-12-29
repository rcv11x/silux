"""The processor test, at the top of Performance → Processor: what to run,
the picture as it renders with a frame on the tile of each CPU, the cores
beside it, and the result in their place when it ends.

The test lives apart from the tab (`CpuTestRun`): the window rebuilds its
pages when the theme, the font or the language change, and the test, in a
child process, carries on. The new tab picks it up with its picture, which
is in the shared memory.
"""

from __future__ import annotations

import dataclasses
import functools
import math
import pathlib
import re
import threading
import time
from typing import NamedTuple, Optional, Sequence

from PySide6.QtCore import (
    QEvent,
    QLineF,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QShortcut,
)
from PySide6.QtWidgets import (
    QBoxLayout,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from ... import cpu_ranking, cputest, inhibit, render
from ...i18n import _
from ...settings import Preferences
from .. import theme
from ..labels import Label
from ..renderview import PAINT_MS, RenderView, on_screen
from ..tarjeta import draw_cpu_test
from ..theme import Palette, ui_font, value_font
from ..widgets import (
    Button,
    Card,
    Divider,
    ElidingComboBox,
    ElidingLabel,
    FoldingRow,
    HelpMark,
    Notice,
    PageRoot,
    ProgressLine,
    ScrollPage,
    Table,
    paint_level,
    same_height,
)

TEASER = pathlib.Path(__file__).resolve().parent.parent / "assets" / "render-teaser.jpg"
# The picture beside the panel only if it is at least this many times as
# wide as the panel; otherwise the panel goes under it.
PICTURE_TO_PANEL = 2
# Beside the picture, the panel takes this share of the width at least: on a
# large window both grow, not the picture alone.
PANEL_SHARE = 0.24
# Placing the picture and the panel may ask to place them again (the panel
# rewrapping at its new width); at most this many times in a row.
MAX_ARRANGE_PASSES = 3
# How long the keys' caption stays over the large view after the pointer
# last moved.
HINT_MS = 3000
# How many earlier tests the list shows.
HISTORY_ROWS = 5
# Beside the picture, the mosaic of cores takes at most this share of its
# height: the package, the rate and the curve have to fit under it.
MOSAIC_SHARE = 0.45
# The column beside the picture is as wide as this many of the mosaic's
# largest squares: room for the earlier tests' three columns with the
# widest letter, without scrolling.
SIDE_SQUARES = 11
# Over the picture while the second run of «Todos y uno» fills it again.
NEXT_RUN_NOTES = {cputest.ONE: "cputest.phase.now.one"}


@functools.lru_cache(maxsize=1)
def teaser_image() -> QImage:
    """The finished scene, shown dimmed before a test."""
    return QImage(str(TEASER))


class CpuTestRun(QObject):
    """A processor test under way, apart from the tab that shows it: one
    run, or two one after the other (`cputest.BOTH`)."""

    # A test starts, with its picture cleared.
    started = Signal()
    # The tiles finished since the last report.
    progressed = Signal(object)
    # The next run of the test starts, by its index.
    phase_started = Signal(int)
    # Every result, when the last run ends.
    finished = Signal(object)
    # From the thread that runs the child, to this one.
    _message = Signal(object)
    _phase = Signal(int)
    _part = Signal(object)
    _done = Signal()

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self.plans: tuple[cputest.Plan, ...] = ()
        self.phase = 0
        self.live: Optional[cputest.Live] = None
        # One picture for the window's whole life: the views' images are
        # over its memory, so it is cleared for a new test, never replaced.
        self.picture: Optional[cputest.Picture] = None
        self.tile = 0
        self._tiles = 0
        self.results: list[cputest.Result] = []
        # The rate of each second of each run, for the result's curve.
        self.histories: list[list[float]] = []
        # The latest of the window's snapshots, and the conditions of the
        # run under way, which follow them.
        self._snapshot = None
        self._watch: Optional[cputest.Watch] = None
        # Stopped because the processor reached its critical temperature.
        self._too_hot = False
        self._inhibition = inhibit.Inhibition()
        self._message.connect(self._on_message)
        self._phase.connect(self._begin)
        self._part.connect(self._on_part)
        self._done.connect(self._on_done)

    @property
    def running(self) -> bool:
        # Until its end is handled here, not until its thread is gone: in
        # between, another test could start and that end would be taken
        # for the new one's.
        return self._thread is not None

    @property
    def cancelling(self) -> bool:
        return self.running and self._stop.is_set()

    @property
    def plan(self) -> Optional[cputest.Plan]:
        """The run under way, or the last one."""
        return self.plans[self.phase] if self.phase < len(self.plans) else None

    @property
    def result(self) -> Optional[cputest.Result]:
        """The last result."""
        return self.results[-1] if self.results else None

    @property
    def arrived(self) -> Optional[set[int]]:
        """The tiles finished since the picture started, while a test runs;
        None, all of them, when none does."""
        return set(self.live.shown) if self.running and self.live is not None else None

    def next_run_note(self) -> str:
        """«Ahora con un hilo» while a second run fills its picture again,
        from black; nothing otherwise."""
        live, plan = self.live, self.plan
        if not self.running or self.phase == 0 or live is None or plan is None or live.filled:
            return ""
        key = NEXT_RUN_NOTES.get(plan.threads)
        return _(key) if key else ""

    def start(self, plans: Sequence[cputest.Plan]) -> bool:
        plans = tuple(plans)
        if self.running or not plans:
            return False
        self._stop.clear()
        self._too_hot = False
        self.plans = plans
        self.results = []
        self.histories = []
        # Neither sleep nor a locked screen while it runs: a long test for
        # stability would end with the machine asleep.
        self._inhibition.hold(_("cputest.inhibit.why"))
        module = cputest.native_module()
        picture = None
        if module is not None:
            info = module.cpu_info()
            self.tile = info["tile"]
            self._prepare_picture(info["width"], info["height"])
            self._tiles = -(-info["width"] // self.tile) * -(-info["height"] // self.tile)
            picture = self.picture
        self._begin(0, announce=False)

        def work() -> None:
            try:
                for index, plan in enumerate(plans):
                    if index:
                        if self._stop.is_set():
                            break
                        # Before the next child paints: a picture of one
                        # thread starts from nothing, as it would alone.
                        if picture is not None:
                            picture.clear()
                        self._phase.emit(index)
                    self._part.emit(cputest.run(plan, self._message.emit, self._stop, picture))
            finally:
                # Whatever happened, the test ends: or it would stay running.
                self._done.emit()

        self._thread = threading.Thread(target=work, daemon=True)
        self._thread.start()
        self.started.emit()
        return True

    def _prepare_picture(self, width: int, height: int) -> None:
        if self.picture is not None and (self.picture.width, self.picture.height) == (width, height):
            self.picture.clear()
            return
        try:
            self.picture = cputest.Picture(width, height)
        except OSError:
            # The test runs all the same: there is just nothing to see.
            self.picture = None

    def _begin(self, index: int, announce: bool = True) -> None:
        self.phase = index
        plan = self.plans[index]
        self.live = cputest.Live(plan.cpus, self._tiles) if self._tiles else None
        self._watch = cputest.Watch(self._snapshot, plan)
        if announce:
            self.phase_started.emit(index)

    def cancel(self) -> None:
        self._stop.set()

    @property
    def snapshot(self):
        """The latest of the window's snapshots."""
        return self._snapshot

    def take(self, snapshot) -> None:
        """One of the window's snapshots, whatever page is open: what the
        test ran in comes from them."""
        self._snapshot = snapshot
        if self._watch is not None:
            self._watch.take(snapshot)
        # Hot is said and the test goes on; at the critical temperature its
        # sensor declares, it stops.
        if self.running and not self._stop.is_set() and cputest.critical(snapshot):
            self._too_hot = True
            self.cancel()

    def _on_message(self, message: dict) -> None:
        if self.live is not None:
            self.progressed.emit(self.live.take(message))

    def _on_part(self, result: cputest.Result) -> None:
        if self._watch is not None:
            result = self._watch.apply(result)
            self._watch = None
        if self._too_hot:
            result = dataclasses.replace(result, reason="critical_temperature", rate=None,
                                         rays_per_s=None)
        self.results.append(result)
        self.histories.append(list(self.live.history) if self.live is not None else [])
        if result.measured:
            cputest.append_history(result)

    def _on_done(self) -> None:
        self._thread = None
        self._inhibition.release()
        self.finished.emit(tuple(self.results))

    # -- how far it has got --------------------------------------------------

    def fraction(self) -> float:
        """How much of every run is done, from 0 to 1."""
        lengths = [plan.warmup + plan.seconds for plan in self.plans]
        if not lengths:
            return 0.0
        elapsed = self.live.elapsed_s if self.live is not None else 0.0
        done = sum(lengths[:self.phase]) + min(elapsed, lengths[self.phase])
        return done / sum(lengths)


class CoreMosaic(QWidget):
    """A small square for each logical CPU, with its number, as full of the
    accent as it is busy, and in amber when it runs well under the clock of
    the others (`cputest.slow_threads`). A hundred and twenty-eight fit
    where sixteen cards didn't, the squares smaller when there are many.
    Under the pointer, what it is doing, in its tooltip."""

    # The CPU under the pointer, or None when it leaves.
    hovered = Signal(object)
    # The numbers shrink to this share of the small letter to fit «127» in
    # a square, still readable; below it, the squares go without them (the
    # number is in each one's tooltip too).
    NUMBER_FLOOR = 2 / 3

    def __init__(self, palette: Palette, prefs: Preferences, parent=None):
        super().__init__(parent)
        self._p = palette
        self._prefs = prefs
        self._cpus: list = []
        self._preferred: set[int] = set()
        # The slow threads, each with the median clock of the others.
        self.slow: dict[int, int] = {}
        self._font = ui_font(theme.METRICS.small_pt, QFont.Weight.DemiBold)
        line = QFontMetrics(self._font).height()
        # About two lines of the small letter, some 28 px at its size; with
        # many threads, down to one line (`number_font` says whether their
        # numbers still fit).
        self.largest = round(line * 1.7)
        self.smallest = line
        self.side = self.largest
        self.gap = max(2, self.side // 9)
        self._room: Optional[int] = None
        self._under: Optional[int] = None
        # The square whose tooltip is open, and where Qt opened it.
        self._tip_at: Optional[tuple[int, QPoint]] = None
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.setMouseTracking(True)

    def set_cpus(self, snapshot) -> None:
        cpus = list(snapshot.cpu.logical)
        changed = len(cpus) != len(self._cpus)
        self._cpus = cpus
        self._preferred = render.best_core_ids(cpus)
        self.slow = cputest.slow_threads(cpus)
        if changed:
            self._fit()
            self.updateGeometry()
        self.update()
        self._refresh_tip()

    def _refresh_tip(self) -> None:
        """The tooltip open over a square says what it does now: with the
        pointer still, Qt doesn't ask again."""
        if self._tip_at is None:
            return
        index, where = self._tip_at
        if not QToolTip.isVisible() or index >= len(self._cpus):
            self._tip_at = None
            return
        QToolTip.showText(where, self.tip(index), self, self._cell(index).toRect())

    def _show_tip(self, index: Optional[int], where: QPoint) -> None:
        if index is None:
            self._tip_at = None
            QToolTip.hideText()
            return
        self._tip_at = (index, where)
        QToolTip.showText(where, self.tip(index), self, self._cell(index).toRect())

    def set_room(self, height: Optional[int]) -> None:
        """How tall it may be; None for as tall as its squares make it."""
        if height != self._room:
            self._room = height
            self._fit()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        """The largest squares whose rows fit in the room it has."""
        side = self.largest
        while (self._room is not None and side > self.smallest
               and self._height(self.width(), side) > self._room):
            side -= 1
        if side != self.side:
            self.side = side
            self.gap = max(2, side // 9)
            self.updateGeometry()
            self.update()

    def _height(self, width: int, side: int) -> int:
        gap = max(2, side // 9)
        columns = max(1, (width + gap) // (side + gap))
        rows = math.ceil(len(self._cpus) / columns) if self._cpus else 1
        return rows * side + (rows - 1) * gap

    def number_font(self) -> Optional[QFont]:
        """One letter for every square's number, small enough for the
        widest; None when even `NUMBER_FLOOR` of the usual one is too big,
        and then no square has its number: one without it read as a gap."""
        if not self._cpus:
            return None
        widest = str(max(logical.index for logical in self._cpus))
        room = self.side - 2
        advance = QFontMetrics(self._font).horizontalAdvance(widest)
        if advance <= room:
            return self._font
        floor = self._font.pointSizeF() * self.NUMBER_FLOOR
        font = QFont(self._font)
        font.setPointSizeF(self._font.pointSizeF() * room / advance)
        if font.pointSizeF() < floor:
            return None
        # Rounding of the letter's sizes can leave it a pixel too wide.
        while QFontMetrics(font).horizontalAdvance(widest) > room and font.pointSizeF() > floor:
            font.setPointSizeF(font.pointSizeF() - 0.25)
        return font if QFontMetrics(font).horizontalAdvance(widest) <= room else None

    @staticmethod
    def fill(logical) -> float:
        """How full of colour its square is, from 0 to 1: how busy it is. At
        rest a core's clock can read high all the same."""
        return max(0.0, min(1.0, (logical.usage_percent or 0.0) / 100))

    def tip(self, index: int) -> str:
        """What a square says under the pointer."""
        logical = self._cpus[index]
        return render.cpu_test_cell(logical, logical.core_id in self._preferred,
                                    self._prefs.fahrenheit, self.slow.get(logical.index))

    def event(self, event) -> bool:
        """The square under the pointer gives the tooltip, as any widget's:
        shown where and when Qt shows them, and gone when the pointer leaves
        its square. Moved by hand once shown, on Wayland it stayed half
        faded, elsewhere and with the first square's words."""
        if event.type() == QEvent.Type.ToolTip:
            index = self._at(event.pos())
            self._show_tip(index, event.globalPos())
            if index is None:
                event.ignore()
            return True
        return super().event(event)

    def columns(self, width: Optional[int] = None) -> int:
        width = self.width() if width is None else width
        return max(1, (width + self.gap) // (self.side + self.gap))

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        rows = math.ceil(len(self._cpus) / self.columns(width)) if self._cpus else 1
        return rows * self.side + (rows - 1) * self.gap

    def sizeHint(self) -> QSize:  # noqa: N802
        width = 8 * (self.side + self.gap)
        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.side, self.heightForWidth(self.side))

    def _cell(self, index: int) -> QRectF:
        columns = self.columns()
        row, column = divmod(index, columns)
        step = self.side + self.gap
        return QRectF(column * step, row * step, self.side, self.side)

    def _at(self, point) -> Optional[int]:
        step = self.side + self.gap
        column, row = int(point.x() // step), int(point.y() // step)
        index = row * self.columns() + column
        if column >= self.columns() or not 0 <= index < len(self._cpus):
            return None
        return index if self._cell(index).contains(point) else None

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        index = self._at(event.position())
        cpu = self._cpus[index].index if index is not None else None
        if cpu != self._under:
            self._under = cpu
            self.hovered.emit(cpu)
            self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._tip_at = None
        if self._under is not None:
            self._under = None
            self.hovered.emit(None)
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self._cpus:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        numbers = self.number_font()
        if numbers is not None:
            painter.setFont(numbers)
        radius = self.side / 6
        accent, amber = self._p.q("accent"), self._p.q("warn")
        for index, logical in enumerate(self._cpus):
            cell = self._cell(index)
            full = self.fill(logical)
            painter.setPen(QPen(self._p.q("ink") if logical.index == self._under
                                else self._p.q("line_soft"), 1))
            painter.setBrush(self._p.q("surface_alt"))
            painter.drawRoundedRect(cell.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
            if full > 0:
                fill = QColor(amber if logical.index in self.slow else accent)
                fill.setAlphaF(0.15 + 0.85 * full)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(fill)
                painter.drawRoundedRect(cell.adjusted(1, 1, -1, -1), radius, radius)
            if numbers is not None:
                painter.setPen(self._p.q("bg") if full > 0.6 else self._p.q("ink"))
                painter.drawText(cell, int(Qt.AlignmentFlag.AlignCenter), str(logical.index))
            if logical.core_id in self._preferred:
                self._paint_preferred(painter, cell, full)
        painter.end()

    # Over a square this full of the accent, the dot of a preferred core
    # takes the text's colour, and over a fuller one the background's, as
    # its number does: in the accent, it went into the square.
    DOT_ON_TEXT = 0.25
    DOT_ON_BACKGROUND = 0.6

    def dot_colour(self, full: float) -> QColor:
        if full > self.DOT_ON_BACKGROUND:
            return self._p.q("bg")
        return self._p.q("ink") if full > self.DOT_ON_TEXT else self._p.q("accent")

    def _paint_preferred(self, painter: QPainter, cell: QRectF, full: float = 0.0) -> None:
        """The dot of a preferred core, in its square's top right corner."""
        radius = max(2.0, self.side * 0.09)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.dot_colour(full))
        painter.drawEllipse(QPointF(cell.right() - radius - 3, cell.top() + radius + 3),
                            radius, radius)


class RateCurve(QWidget):
    """The rate of every second of the test, from its start to its end, with
    the time under it and three rates beside it: how it went, at a glance.
    Its scale goes from a little under the lowest to a little over the
    highest: from zero, a steady test was a solid block."""

    # Where the scale starts, as a share of the lowest rate, and where it
    # ends, of the highest.
    FLOOR = 0.8
    CEILING = 1.05
    # The circles on the lowest and the highest, and how far apart their
    # centres have to be to be drawn: a diameter and a half, in pixels.
    EXTREME_RADIUS = 3.0
    EXTREMES_APART = 3 * EXTREME_RADIUS

    # The instant under the pointer, in seconds from the curve's start, or
    # None once it leaves: another curve of the same test marks it too.
    hovered = Signal(object)

    def __init__(self, palette: Palette, parent=None, ticks=render.rays_ticks,
                 widest: float = 888e6, reading=render.rays_per_second):
        """`ticks`: how the values of the scale are written beside it, all of
        them at once; `widest`, a value whose tick is as wide as any, so the
        curve doesn't move sideways as its scale changes; `reading`, how a
        value is written under the pointer."""
        super().__init__(parent)
        self._p = palette
        self._write_ticks = ticks
        self._widest = widest
        self._reading = reading
        self._values: list[float] = []
        self._total_s = 0.0
        self._warmup_s = 0.0
        self._step_s = 1.0
        # The point read, under the pointer or marked from another curve.
        self.hover: Optional[int] = None
        self._font = ui_font(theme.METRICS.small_pt)
        line = QFontMetrics(self._font).height()
        # Some 100 to 150 px at the usual letter: a line, not a wall.
        self.setMinimumHeight(line * 6)
        self.setMaximumHeight(line * 9)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def axis(self) -> tuple[str, ...]:
        """The counted time under the curve, at its start, middle and end;
        none while the test's length isn't known."""
        total = self._span_s()
        if total <= 0:
            return ()
        counted = max(0.0, total - self._warmup_s)
        return tuple(render.clock(counted * share) for share in (0.0, 0.5, 1.0))

    def _span_s(self) -> float:
        return max(self._total_s, len(self._values) * self._step_s)

    def scale(self) -> Optional[tuple[float, float]]:
        """The rates at the bottom and the top of the curve."""
        if not self._values:
            return None
        low, high = min(self._values) * self.FLOOR, max(self._values) * self.CEILING
        return (low, high) if high > low else (low, low + 1.0)

    def set_values(self, values: Sequence[float], total_s: float, warmup_s: float = 0.0,
                   step_s: float = 1.0) -> None:
        """A value every `step_s`, out of `total_s`, the first `warmup_s` of
        them before the time counts: the axis says the counted time."""
        if list(values) != self._values or (total_s, warmup_s, step_s) != (
                self._total_s, self._warmup_s, self._step_s):
            self._values = list(values)
            self._total_s, self._warmup_s, self._step_s = total_s, warmup_s, step_s
            if self.hover is not None and self.hover >= len(self._values):
                self.hover = None
            self.update()

    def _ticks(self) -> list[str]:
        scale = self.scale()
        return (self._write_ticks((scale[0], sum(scale) / 2, scale[1]))
                if scale is not None else [])

    def _plot(self) -> QRectF:
        """Where the curve goes: the values beside it on the left, the time
        under it. In one place, so that the pointer reads the point that is
        drawn under it."""
        metrics = QFontMetrics(self._font)
        line = metrics.height()
        widest = max(metrics.horizontalAdvance(tick)
                     for tick in (*self._ticks(), *self._write_ticks((self._widest,))))
        beside = widest + metrics.averageCharWidth()
        return QRectF(beside, line / 2, self.width() - beside, self.height() - 1.5 * line - 6)

    def _step_px(self, plot: QRectF) -> float:
        total = self._span_s()
        return plot.width() * self._step_s / total if total > 0 else 0.0

    def index_at(self, x: float) -> Optional[int]:
        """The point under `x`, or None where the curve has none yet."""
        if len(self._values) < 2:
            return None
        plot = self._plot()
        step = self._step_px(plot)
        if step <= 0 or not plot.left() <= x <= plot.right():
            return None
        index = max(0, round((x - plot.left()) / step) - 1)
        return index if index < len(self._values) else None

    def seconds_at(self, index: int) -> float:
        return (index + 1) * self._step_s

    def mark(self, seconds: Optional[float]) -> None:
        """Read the point of the instant another curve of the same test has
        under the pointer; None, none."""
        index = None
        if seconds is not None and self._values:
            index = max(0, round(seconds / self._step_s) - 1)
            index = index if index < len(self._values) else None
        if index != self.hover:
            self.hover = index
            self.update()

    def reading(self) -> str:
        """What the point read says: its counted time and its value."""
        if self.hover is None:
            return ""
        return render.cpu_test_curve_reading(self.seconds_at(self.hover) - self._warmup_s,
                                             self._reading(self._values[self.hover]))

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        index = self.index_at(event.position().x())
        if index != self.hover:
            self.hover = index
            self.update()
            self.hovered.emit(None if index is None else self.seconds_at(index))

    def leaveEvent(self, event) -> None:  # noqa: N802
        if self.hover is not None:
            self.hover = None
            self.update()
            self.hovered.emit(None)

    def extremes(self) -> tuple[int, ...]:
        """The lowest and the highest point, marked as the peak of the
        charts elsewhere; none on a flat curve."""
        if len(self._values) < 2 or max(self._values) <= min(self._values):
            return ()
        return (self._values.index(min(self._values)), self._values.index(max(self._values)))

    def points(self) -> list[QPointF]:
        """Where each value is drawn; none while the curve can't be."""
        scale, plot = self.scale(), self._plot()
        if scale is None:
            return []
        low, high = scale
        step = self._step_px(plot)
        return [QPointF(plot.left() + (i + 1) * step,
                        plot.bottom() - (value - low) / (high - low) * plot.height())
                for i, value in enumerate(self._values)]

    def marks(self, points: Sequence[QPointF]) -> list[QPointF]:
        """Those of `points` marked as the lowest and the highest; none while
        their circles touch: as a test starts they are one over the other,
        and read as an «8»."""
        found = [points[index] for index in self.extremes()]
        if len(found) == 2 and QLineF(*found).length() < self.EXTREMES_APART:
            return []
        return found

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(self._font)
        metrics = QFontMetrics(self._font)
        line = metrics.height()
        scale = self.scale()
        ticks = self._ticks()
        plot = self._plot()
        beside = plot.left()
        axis = self.axis()
        # Nothing until the test's length is known: an axis of nothing read
        # «0:00 · 0:00 · 0:01».
        if not axis:
            painter.end()
            return
        painter.setPen(QPen(self._p.q("line"), 1))
        painter.drawLine(plot.bottomLeft(), plot.bottomRight())
        total = self._span_s()
        counted = max(0.0, total - self._warmup_s)
        # The counted time under it: its start, its middle and its end.
        painter.setPen(self._p.q("muted"))
        for fraction, align, label in zip((0.0, 0.5, 1.0),
                                          (Qt.AlignmentFlag.AlignLeft,
                                           Qt.AlignmentFlag.AlignHCenter,
                                           Qt.AlignmentFlag.AlignRight), axis):
            x = plot.left() + plot.width() * (self._warmup_s + counted * fraction) / total
            width = plot.width() / 2
            left = {0.0: x, 0.5: x - width / 2, 1.0: x - width}[fraction]
            painter.drawText(QRectF(max(plot.left(), min(left, plot.right() - width)),
                                    plot.bottom() + 3, width, line),
                             int(align | Qt.AlignmentFlag.AlignTop), label)
        if len(self._values) < 2 or scale is None:
            painter.end()
            return
        low, high = scale

        def y(value: float) -> float:
            return plot.bottom() - (value - low) / (high - low) * plot.height()

        # Three values marked: the bottom, the middle and the top.
        for value, tick in zip((low, (low + high) / 2, high), ticks):
            mark = y(value)
            painter.setPen(QPen(self._p.q("line_soft"), 1, Qt.PenStyle.DotLine))
            painter.drawLine(QPointF(plot.left(), mark), QPointF(plot.right(), mark))
            painter.setPen(self._p.q("muted"))
            painter.drawText(QRectF(0, mark - line / 2, beside - metrics.averageCharWidth() / 2,
                                    line),
                             int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                             tick)
        points = self.points()
        # A line, with only a breath of the accent under it.
        area = QPainterPath(QPointF(points[0].x(), plot.bottom()))
        for point in points:
            area.lineTo(point)
        area.lineTo(points[-1].x(), plot.bottom())
        painter.fillPath(area, self._p.q("accent", 0.06))
        path = QPainterPath(points[0])
        for point in points[1:]:
            path.lineTo(point)
        painter.setPen(QPen(self._p.q("accent"), 2))
        painter.drawPath(path)
        for point in self.marks(points):
            self._paint_extreme(painter, point)
        if self.hover is not None:
            self._paint_reading(painter, plot, points[self.hover])
        painter.end()

    def _paint_extreme(self, painter: QPainter, point: QPointF) -> None:
        """Hollow, as the peak of the other charts: a filled dot is the point
        read."""
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._p.q("surface"))
        painter.drawEllipse(point, self.EXTREME_RADIUS, self.EXTREME_RADIUS)
        painter.setPen(QPen(self._p.q("accent", 0.75), 1.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(point, self.EXTREME_RADIUS, self.EXTREME_RADIUS)

    def _paint_reading(self, painter: QPainter, plot: QRectF, point: QPointF) -> None:
        """The guide, the point and what it says, as the other charts read
        theirs."""
        painter.setPen(QPen(self._p.q("muted", 0.55), 1.0, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(point.x(), plot.top()), QPointF(point.x(), plot.bottom()))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._p.q("surface"))
        painter.drawEllipse(point, 3.6, 3.6)
        painter.setBrush(self._p.q("accent"))
        painter.drawEllipse(point, 2.4, 2.4)
        text = self.reading()
        painter.setFont(ui_font(max(7, theme.METRICS.small_pt - 1)))
        metrics = painter.fontMetrics()
        width, height = metrics.horizontalAdvance(text) + 8, metrics.height() + 2
        # On the side with room, so that it stays inside, and in the half the
        # point isn't in: a steady test's curve runs along the top.
        left = point.x() + 6
        if left + width > plot.right():
            left = point.x() - 6 - width
        top = plot.bottom() - height - 2 if point.y() < plot.center().y() else plot.top()
        box = QRectF(max(plot.left(), left), top, width, height)
        painter.setBrush(self._p.q("surface", 0.92))
        painter.setPen(QPen(self._p.q("line"), 1.0))
        painter.drawRoundedRect(box, 3, 3)
        painter.setPen(self._p.q("ink"))
        painter.drawText(box, int(Qt.AlignmentFlag.AlignCenter), text)


class CoresPanel(Card):
    """The cores while the test runs: a line of their clocks, the mosaic,
    the package's temperature and power, and the rate with its curve."""

    def __init__(self, palette: Palette, prefs: Preferences, parent=None):
        super().__init__(_("cpu.card.cores"), parent)
        self._p = palette
        self._prefs = prefs
        m = theme.METRICS
        # On one line: cut with «…» before it breaks, the whole under the
        # pointer.
        self.summary = ElidingLabel("")
        self.summary.setObjectName("Muted")
        self.summary.setFont(ui_font(m.base_pt))
        self.body.addWidget(self.summary)
        self.mosaic = CoreMosaic(palette, prefs)
        self.body.addWidget(self.mosaic)

        # The cores' mean clock beside the package's temperature and power:
        # what a test holds is read there at a glance.
        self.package_clock = Label(render.DASH)
        self.package_clock.setToolTip(_("cputest.panel.clock.tip"))
        self.package_temp = Label(render.DASH)
        self.package_power = Label(render.DASH)
        # Each as wide as its widest figure from the start: grown a digit
        # under the test, the frame painted before the layout caught up
        # showed «111 \».
        for label, widest in ((self.package_clock, render.hz(8.88e9, 2)),
                              (self.package_temp, render.temperature_whole(100.0, True)),
                              (self.package_power, render.watts(888.0))):
            # A value, so that its temperature takes the colour of its level.
            label.setObjectName("FieldValue")
            label.setFont(value_font(m.mono_pt + 1))
            label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            label.setMinimumWidth(QFontMetrics(label.font()).horizontalAdvance(widest))
        package = QHBoxLayout()
        package.setSpacing(m.grid_hspace)
        package.addWidget(self._caption("cputest.panel.package"))
        package.addStretch(1)
        package.addWidget(self.package_clock)
        package.addWidget(self.package_temp)
        package.addWidget(self.package_power)
        self.body.addLayout(package)

        # The rate and its curve, only while a test runs.
        self.rate_part = QWidget()
        part = QVBoxLayout(self.rate_part)
        part.setContentsMargins(0, 0, 0, 0)
        part.setSpacing(self.body.spacing())
        self.rate = Label(render.DASH)
        self.rate.setFont(value_font(m.tile_value_pt, bold=True))
        self.rate.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        rate = QHBoxLayout()
        rate.addWidget(self._caption("cputest.panel.rate"), 0, Qt.AlignmentFlag.AlignBottom)
        rate.addStretch(1)
        rate.addWidget(self.rate)
        part.addLayout(rate)
        self.curve = RateCurve(palette)
        part.addWidget(self.curve)
        self.rate_part.hide()
        self.body.addWidget(self.rate_part)

    @staticmethod
    def _caption(key: str) -> QLabel:
        label = Label(_(key))
        label.setObjectName("Muted")
        label.setFont(ui_font(theme.METRICS.base_pt))
        return label

    def width_for(self, columns: int) -> int:
        """How wide it has to be for its mosaic to have `columns` of its
        largest squares a row."""
        if 0 < self.mosaic.width() < self.width():
            chrome = self.width() - self.mosaic.width()
        else:
            margins = self.layout().contentsMargins()
            chrome = margins.left() + margins.right() + 2 * self.frameWidth()
        side = self.mosaic.largest
        gap = max(2, side // 9)
        return columns * (side + gap) - gap + chrome

    def fit_beside(self, picture_height: Optional[int]) -> None:
        """Beside a picture this tall, the mosaic takes no more than its
        share of it; under it (None), as much as it needs."""
        self.mosaic.set_room(None if picture_height is None
                             else round(picture_height * MOSAIC_SHARE))

    def apply(self, snapshot) -> None:
        cpu = snapshot.cpu
        self.summary.set_full_text(render.cpu_test_cores(cpu))
        self.mosaic.set_cpus(snapshot)
        clock, temperature, power = render.cpu_test_package(cpu, self._prefs.fahrenheit)
        self.package_clock.setText(clock)
        self.package_temp.setText(temperature)
        self.package_power.setText(power)
        self.package_power.setVisible(not render.lacks_power(cpu))
        paint_level(self.package_temp, cpu.temp_level)

    def report_lines(self) -> list[str]:
        """Nothing: readings of the moment. The CPU page reports the cores,
        and «Prueba de procesador» what the test measured."""
        return []

    def show_rate(self, live: Optional[cputest.Live], total_s: float,
                  warmup_s: float = 0.0) -> None:
        """The rate of the moment, and its curve so far."""
        rate = live.rays_per_s if live is not None else None
        self._set_rate(rate)
        self.curve.set_values(live.history if live is not None else (), total_s, warmup_s)

    def _set_rate(self, rate: Optional[float]) -> None:
        """The figure in the big letter; until there is one, that it is
        being measured, in the usual one: a dash in the big letter read as a
        stray line. It changes five times a second, in a box that keeps its
        size while the figure keeps its number of digits: a label that
        changes width has the whole page laid out again."""
        m = theme.METRICS
        figure = value_font(m.tile_value_pt, bold=True)
        if rate is None:
            font, text = ui_font(m.base_pt), _("cputest.rate.pending")
            widest = text
        else:
            font, text = figure, render.rays_per_second(rate)
            widest = re.sub(r"\d", "8", text)
        if font != self.rate.font():
            self.rate.setFont(font)
        size = QSize(QFontMetrics(font).horizontalAdvance(widest), QFontMetrics(figure).height())
        if self.rate.minimumSize() != size or self.rate.maximumSize() != size:
            self.rate.setFixedSize(size)
        self.rate.setText(text)

    def set_running(self, running: bool, total_s: float = 0.0, warmup_s: float = 0.0) -> None:
        """A test of `total_s`, the first `warmup_s` of them uncounted,
        starts, or there is none: the rate and its curve go with it."""
        if running:
            self._set_rate(None)
            self.curve.set_values((), total_s, warmup_s)
        self.rate_part.setVisible(running)


class ResultPanel(Card):
    """A finished test, big and plain: what was checked, its figure (the
    score once there is a reference, its rays per second until then), what
    was measured and how it held."""

    # «Save image» was pressed.
    save_requested = Signal()

    def __init__(self, palette: Palette, prefs: Preferences, parent=None):
        super().__init__(_("memtest.card.result"), parent)
        self._prefs = prefs
        m = theme.METRICS
        # Green when every tile gave its fingerprint, red when one didn't.
        self.checked = Label("")
        self.checked.setObjectName("FieldValue")
        self.checked.setWordWrap(True)
        self.checked.setFont(ui_font(m.base_pt + 1, QFont.Weight.DemiBold))
        self.figure = Label("")
        self.figure.setWordWrap(True)
        self.figure.setFont(value_font(m.hero_pt, bold=True))
        self.secondary = Label("")
        self.secondary.setObjectName("Muted")
        self.versus = Label("")
        self.what = Label("")
        self.what.setObjectName("Muted")
        self.held = Label("")
        self.second = Label("")
        self.second.setFont(value_font(m.tile_value_pt, bold=True))
        self.scaling = Label("")
        self.scaling.setObjectName("Muted")
        for label in (self.secondary, self.versus, self.what, self.held, self.scaling):
            label.setWordWrap(True)
            label.setFont(ui_font(m.base_pt))
        self.second.setWordWrap(True)
        for label in (self.checked, self.figure, self.secondary, self.versus, self.what,
                      self.held, self.second, self.scaling):
            self.body.addWidget(label)
        self.save_button = Button(_("cputest.button.save"))
        self.save_button.setObjectName("GhostButton")
        self.save_button.clicked.connect(self.save_requested)
        self.saved = Label("")
        self.saved.setObjectName("Muted")
        self.saved.setWordWrap(True)
        row = QHBoxLayout()
        row.addWidget(self.save_button)
        row.addWidget(self.saved, 1)
        self.body.addLayout(row)
        # How the test went, second by second.
        self.curve = RateCurve(palette)
        self.body.addWidget(self.curve)

    def show_results(self, results: Sequence[cputest.Result],
                     history: Sequence[float] = (), plan: Optional[cputest.Plan] = None) -> None:
        """`history`: the first run's rate of each second, out of `plan`."""
        first = results[0]
        if plan is not None:
            self.curve.set_values(history, plan.seconds + plan.warmup, plan.warmup)
        self.curve.setVisible(first.measured and len(history) >= 2)
        self.checked.setText(render.cpu_test_outcome(first, self._prefs.fahrenheit))
        stopped_hot = first.reason == "critical_temperature"
        tone = "yes" if first.measured else ("no" if first.wrong or stopped_hot else "")
        if self.checked.property("tone") != tone:
            self.checked.setProperty("tone", tone)
            self.checked.style().unpolish(self.checked)
            self.checked.style().polish(self.checked)
        self.figure.setText(render.cpu_test_figure(first) if first.measured else "")
        self.figure.setVisible(first.measured)
        secondary = render.cpu_test_secondary(first) if first.measured else ""
        self.secondary.setText(secondary)
        self.secondary.setVisible(bool(secondary))
        versus = render.cpu_test_versus(first)
        self.versus.setText(versus)
        self.versus.setVisible(bool(versus))
        self.what.setText(render.cpu_test_what(first) if first.threads else "")
        self.what.setVisible(bool(first.threads))
        held = render.cpu_test_held(first, self._prefs.fahrenheit) if first.measured else ""
        self.held.setText(held)
        self.held.setVisible(bool(held))
        one = results[1] if len(results) > 1 else None
        if one is not None:
            self.second.setText(f"{_(render.CPU_TEST_RESULTS['one'])}: "
                                + (render.cpu_test_figure(one) if one.measured
                                   else render.cpu_test_outcome(one, self._prefs.fahrenheit)))
        self.second.setVisible(one is not None)
        scaling = render.cpu_test_scaling(first, one) if one is not None else ""
        self.scaling.setText(scaling)
        self.scaling.setVisible(bool(scaling))
        self.save_button.setVisible(first.measured)
        self.saved.setText("")


class LastResultCard(Card):
    """How the latest measured test went, under the picture: its rays per
    second and its clock from start to end, with when it was and how long.
    On screen its figures are in «Resultado» and the list of earlier tests;
    the report, whose window ran no test, writes them here."""

    def __init__(self, palette: Palette, prefs: Optional[Preferences] = None, parent=None):
        super().__init__(_("cputest.last.title"), parent)
        self._prefs = prefs or Preferences()
        self._latest: Optional[cputest.Result] = None
        m = theme.METRICS
        self.when = Label("")
        self.when.setObjectName("Muted")
        self.when.setFont(ui_font(m.base_pt))
        self.body.addWidget(self.when)
        curves = QHBoxLayout()
        curves.setSpacing(2 * m.grid_hspace)
        self.rays = RateCurve(palette)
        self.clock = RateCurve(palette, ticks=render.cpu_test_clock_ticks, widest=8888.0,
                               reading=render.cpu_test_clock_tick)
        # Each marks the instant read on the other.
        self.rays.hovered.connect(self.clock.mark)
        self.clock.hovered.connect(self.rays.mark)
        self.curve_captions = []
        for key, curve in (("cputest.last.rays", self.rays), ("cputest.last.clock", self.clock)):
            column = QVBoxLayout()
            column.setSpacing(2)
            caption = Label(_(key))
            caption.setObjectName("Muted")
            caption.setFont(ui_font(m.base_pt))
            self.curve_captions.append(caption)
            column.addWidget(caption)
            column.addWidget(curve)
            curves.addLayout(column, 1)
        self.body.addLayout(curves)

    def show_results(self, results: Sequence[cputest.Result]) -> bool:
        """The newest measured test of the history, `results`, that has its
        curves; whether there was one."""
        latest = next((result for result in results
                       if result.measured and len(result.curve) >= 2), None)
        self._latest = latest
        if latest is None:
            return False
        self.when.setText(render.cpu_test_last_when(latest))
        rays = cputest.rays_curve(latest)
        clocks = latest.clock_curve
        step = cputest.Curve.STEP_S
        self.rays.set_values(rays, len(rays) * step, step_s=step)
        self.clock.set_values(clocks, len(clocks) * step, step_s=step)
        for caption, values, curve in zip(self.curve_captions, (rays, clocks),
                                          (self.rays, self.clock)):
            caption.setVisible(len(values) >= 2)
            curve.setVisible(len(values) >= 2)
        return True

    def report_lines(self) -> list[str]:
        """When, its figure and how it held: the curves are only drawn."""
        latest = self._latest
        if latest is None:
            return []
        figure = " · ".join(part for part in (render.cpu_test_figure(latest),
                                              render.cpu_test_secondary(latest)) if part)
        return [line for line in (
            render.cpu_test_last_when(latest),
            figure,
            render.cpu_test_versus(latest),
            render.cpu_test_what(latest) if latest.threads else "",
            render.cpu_test_held(latest, self._prefs.fahrenheit),
        ) if line]


class RankingBars(QWidget):
    """Processors one under another, each on one line: its name, a bar as
    long as its figure, this one's in the accent, and the figure. One held
    down by the heat and a laptop's say so after the name. Empty until there
    are measured figures to set beside."""

    # The names' column, at most this share of the width: the bars keep the
    # rest.
    NAME_SHARE = 0.5

    def __init__(self, palette: Palette, parent=None):
        super().__init__(parent)
        self._p = palette
        # (name, figure, whether it is this machine's, whether a laptop's)
        self._rows: list[tuple[str, float, bool, bool]] = []
        # What each row says on hover, "" for none, and whether the heat held
        # it down.
        self._tips: list[str] = []
        self._braked: list[bool] = []
        self._font = ui_font(theme.METRICS.base_pt)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_rows(self, rows: Sequence[tuple]) -> None:
        """Each (name, figure, mine), and after them, as many as there are,
        whether it is a laptop's, what it says on hover and whether the heat
        held it down."""
        self._rows = [(row[0], row[1], row[2], bool(row[3]) if len(row) > 3 else False)
                      for row in rows]
        self._tips = [row[4] if len(row) > 4 else "" for row in rows]
        self._braked = [len(row) > 5 and bool(row[5]) for row in rows]
        self.setFixedHeight(self.sizeHint().height())
        self.update()

    def tip_at(self, y: float) -> str:
        """What the row at height `y` says on hover."""
        row = int(y // self._row_height()) if self._rows else -1
        if not 0 <= row < len(self._tips):
            return ""
        why = _("cputest.ranking.braked.tip") if self._braked[row] else ""
        return "\n".join(part for part in (why, self._tips[row]) if part)

    def event(self, event) -> bool:  # noqa: D102
        if event.type() == QEvent.Type.ToolTip:
            tip = self.tip_at(event.pos().y())
            if tip:
                QToolTip.showText(event.globalPos(), tip, self)
            else:
                QToolTip.hideText()
                event.ignore()
            return True
        return super().event(event)

    def _labels(self) -> list[str]:
        """Each row's name and what it says of itself. The heat first: a
        narrow window cuts the end."""
        return [" · ".join((name, *([_("cputest.ranking.braked")] if braked else []),
                            *([_("cputest.ranking.laptop")] if laptop else [])))
                for (name, _figure, _mine, laptop), braked in zip(self._rows, self._braked)]

    def report_lines(self) -> list[str]:
        """Each processor and its figure as its bar writes them, this
        machine's said, and what a row says on hover: painted by hand, the
        bars said nothing to the report."""
        this = _('cputest.ranking.this').lower()
        lines = []
        for label, (_name, figure, is_mine, _laptop), tip in zip(self._labels(), self._rows,
                                                                 self._tips):
            notes = "; ".join(note for note in (this if is_mine else "", tip) if note)
            lines.append(f"- {label}: {render.thousands(round(figure))}"
                         + (f" ({notes})" if notes else ""))
        return lines

    def _row_height(self) -> int:
        """A line of text and the gap to the next."""
        line = QFontMetrics(self._font).height()
        return line + line // 2

    def _bar_height(self) -> float:
        return QFontMetrics(self._font).height() * 0.55

    def sizeHint(self) -> QSize:  # noqa: N802
        line = QFontMetrics(self._font).height()
        return QSize(20 * line, len(self._rows) * self._row_height())

    def _bold_metrics(self) -> QFontMetrics:
        bold = QFont(self._font)
        bold.setWeight(QFont.Weight.DemiBold)
        return QFontMetrics(bold)

    def _names_width(self) -> int:
        """The names' column: one for every row, so the bars start together."""
        metrics = self._bold_metrics()
        names = max(map(metrics.horizontalAdvance, self._labels()))
        return min(names, round(self.width() * self.NAME_SHARE))

    def _track(self, row: int) -> QRectF:
        """Where `row`'s bar runs, between the names' column and the
        figures': the same for every row, so they end together too."""
        line = QFontMetrics(self._font).height()
        bar_height = self._bar_height()
        figures = max(self._bold_metrics().horizontalAdvance(render.thousands(round(figure)))
                      for _name, figure, _mine, _laptop in self._rows)
        gap = line // 2
        names = self._names_width()
        return QRectF(names + gap, row * self._row_height() + (line - bar_height) / 2,
                      max(bar_height, self.width() - names - figures - 2 * gap), bar_height)

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self._rows:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        line, step = QFontMetrics(self._font).height(), self._row_height()
        top = max(figure for _name, figure, _mine, _laptop in self._rows) or 1.0
        bold = QFont(self._font)
        bold.setWeight(QFont.Weight.DemiBold)
        bar_height = self._bar_height()
        names = self._names_width()
        for row, (label, (_name, figure, mine, _laptop)) in enumerate(
                zip(self._labels(), self._rows)):
            y = row * step
            painter.setFont(bold if mine else self._font)
            painter.setPen(self._p.q("ink") if mine else self._p.q("muted"))
            text_line = QRectF(0, y, self.width(), line)
            painter.drawText(text_line, int(Qt.AlignmentFlag.AlignRight
                                            | Qt.AlignmentFlag.AlignVCenter),
                             render.thousands(round(figure)))
            painter.drawText(QRectF(0, y, names, line),
                             int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                             painter.fontMetrics().elidedText(label, Qt.TextElideMode.ElideRight,
                                                              names))
            track = self._track(row)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._p.q("line_soft"))
            painter.drawRoundedRect(track, bar_height / 2, bar_height / 2)
            painter.setBrush(self._p.q("accent") if mine else self._p.q("line"))
            painter.drawRoundedRect(QRectF(track.left(), track.top(),
                                           max(bar_height, track.width() * figure / top),
                                           bar_height), bar_height / 2, bar_height / 2)
        painter.end()


class ChoiceRow(FoldingRow):
    """The test's choices, each a caption beside its list. The report writes
    them named, in a sentence, not each caption stuck to its list."""

    def __init__(self, threads_box: QComboBox, length_box: QComboBox, parent=None):
        super().__init__(parent, whole=True)
        self._threads_box = threads_box
        self._length_box = length_box
        # How many threads «all» is here, which the section keeps.
        self.count = 0

    def report_lines(self) -> list[str]:
        return [render.cpu_test_choices(self._threads_box.currentData(), self.count,
                                        self._length_box.currentData())]


class ChoicesAndButtons(QWidget):
    """The choices and the buttons on one line while all of it fits at its
    natural width; narrower, the buttons go to a line of their own, on the
    right as on one line, so that «Empezar» stays where it was, and the
    choices fold into a column only if they don't fit either. A list never
    cuts its choice, nor a button breaks its words."""

    def __init__(self, choices: ChoiceRow, buttons: QWidget, spacing: int, parent=None):
        super().__init__(parent)
        self._choices = choices
        self._buttons = buttons
        self._box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self._box.setContentsMargins(0, 0, 0, 0)
        self._box.setSpacing(spacing)
        self._box.addWidget(choices, 1)
        self._box.addWidget(buttons, 0, Qt.AlignmentFlag.AlignRight)

    def arrange(self) -> None:
        """One line or two, for its width now: also when a choice's text
        changes its width."""
        row = self.width() >= (self._choices.row_width() + self._box.spacing()
                               + self._buttons.sizeHint().width())
        direction = (QBoxLayout.Direction.LeftToRight if row
                     else QBoxLayout.Direction.TopToBottom)
        if self._box.direction() != direction:
            self._box.setDirection(direction)
            self.updateGeometry()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.arrange()

    @property
    def folded(self) -> bool:
        return self._box.direction() == QBoxLayout.Direction.TopToBottom


def _height_at(widget: QWidget, width: int) -> int:
    """How tall `widget` is at `width`, its words wrapped to it."""
    layout = widget.layout()
    if layout is not None and layout.hasHeightForWidth():
        return layout.totalHeightForWidth(width)
    return widget.sizeHint().height()


class NameAndButtons(QWidget):
    """A name and its buttons on one line while the whole name fits beside
    them; narrower, the buttons go together to a line of their own and the
    name keeps the whole width, on two lines if it needs them. Never cut."""

    def __init__(self, buttons: Sequence[QWidget], spacing: int, parent=None):
        super().__init__(parent)
        self.name = Label("")
        self.name.setWordWrap(True)
        self._buttons = QWidget()
        pair = QHBoxLayout(self._buttons)
        pair.setContentsMargins(0, 0, 0, 0)
        pair.setSpacing(spacing)
        for button in buttons:
            pair.addWidget(button)
        self._box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self._box.setContentsMargins(0, 0, 0, 0)
        self._box.setSpacing(spacing)
        self._box.addWidget(self.name, 1)
        self._box.addWidget(self._buttons, 0, Qt.AlignmentFlag.AlignRight)

    def set_name(self, text: str) -> None:
        if text != self.name.text():
            self.name.setText(text)
            self._arrange()

    def _row_width(self) -> int:
        name = QFontMetrics(self.name.font()).horizontalAdvance(self.name.text()) + 2
        return name + self._box.spacing() + self._buttons.sizeHint().width()

    def _arrange(self) -> None:
        row = self.width() >= self._row_width()
        direction = (QBoxLayout.Direction.LeftToRight if row
                     else QBoxLayout.Direction.TopToBottom)
        if self._box.direction() != direction:
            self._box.setDirection(direction)
            self._box.setAlignment(self._buttons, Qt.AlignmentFlag.AlignRight if row
                                   else Qt.AlignmentFlag.AlignLeft)
            self.updateGeometry()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._arrange()

    @property
    def folded(self) -> bool:
        return self._box.direction() == QBoxLayout.Direction.TopToBottom


class StageLayout(NamedTuple):
    """Where a `Stage` puts each thing at one width."""
    wide: bool
    picture: QSize
    view: QRect
    side: QRect
    below: Optional[QRect]
    total: int


class Stage(QWidget):
    """The picture and the panel beside it, or under it when there isn't
    room for both. The picture never gets taller than `set_room` says, so
    it fits in the window without scrolling; beside it, the panel is as
    tall as the picture at least."""

    def __init__(self, view: RenderView, side: QWidget, panel_width, parent=None,
                 on_room=None, below: Optional[QWidget] = None):
        """`panel_width`: how wide the panel beside the picture has to be.
        `on_room`: told the picture's height and the panel's width when the
        panel is beside it, and None and its width when it is under it.
        `below`: what goes under the picture, as wide as it; under the
        panel when the panel is under the picture."""
        super().__init__(parent)
        self.view = view
        self.side = side
        self.below = below
        self.panel_width = panel_width
        self.on_room = on_room
        self._room = 10_000
        self.wide = True
        self._total = 0
        self._arranging = False
        self._again = False
        # Its height follows its width, and it says so: the page's scroll
        # area then decides on its bar knowing that the picture shrinks
        # with it. With the height fixed afterwards, the bar coming shrank
        # the picture until it fit, the bar went, the picture grew back, and
        # again.
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        # Placed by hand: a layout would make the picture's width a minimum,
        # and the page could never narrow enough to put the panel under it.
        for child in self.report_children():
            child.setParent(self)
            child.installEventFilter(self)

    def report_children(self) -> tuple[QWidget, ...]:
        return tuple(child for child in (self.view, self.side, self.below) if child is not None)

    def _below_height(self, width: int) -> int:
        """How tall what goes under the picture is at `width`, with the gap
        above it; nothing while it is hidden."""
        if self.below is None or self.below.isHidden():
            return 0
        return theme.METRICS.section_gap + _height_at(self.below, width)

    def set_room(self, height: int) -> None:
        if height != self._room:
            self._room = max(1, height)
            self._arrange(self.width())

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._arrange(event.size().width())

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        # The panel changed what it holds (the cores for the result, a
        # notice), or what is under the picture came or went.
        if event.type() in (QEvent.Type.LayoutRequest, QEvent.Type.ShowToParent,
                            QEvent.Type.HideToParent) and watched is not self.view:
            self._arrange(self.width())
        return False

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._layout(width).total if width > 0 else 0

    def sizeHint(self) -> QSize:  # noqa: N802
        width = self.view.sizeHint().width()
        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        # No height: `heightForWidth` says it at each width. The height at
        # the narrowest width (the panel under the picture) taken as the
        # minimum showed the scroll bar for a sample on a wide window; the
        # height at the current width brought back the bar coming and going.
        return QSize(self.view.minimumSizeHint().width(), 0)

    def _side_height(self, width: int) -> int:
        layout = self.side.layout()
        if layout.hasHeightForWidth():
            return layout.totalHeightForWidth(width)
        return layout.totalSizeHint().height()

    def _arrange(self, width: int) -> None:
        """Place the picture and the panel. Placing them sends events that
        ask for it again: those wait until this one ends, so it never runs
        inside itself (a long chain of them overflowed the stack)."""
        if self._arranging:
            self._again = True
            return
        self._arranging = True
        try:
            for _pass in range(MAX_ARRANGE_PASSES):
                self._again = False
                self._place(width)
                if not self._again:
                    break
                width = self.width()
        finally:
            self._arranging = False

    def _layout(self, width: int) -> StageLayout:
        """Where everything goes at `width`, and how tall that is. Worked
        out without moving anything, so it can answer `heightForWidth`."""
        gap = theme.METRICS.section_gap
        panel = self.panel_width()
        wide = width - panel - gap >= PICTURE_TO_PANEL * panel
        panel = max(panel, round(width * PANEL_SHARE))
        across = width - panel - gap if wide else width
        height = min(self.view.heightForWidth(across), self._room)
        picture = QSize(self.view.widthForHeight(height), height)
        below_rect = None
        if wide:
            view_rect = QRect(0, 0, picture.width(), picture.height())
            side_width = width - picture.width() - gap
            # As tall as the picture: what it holds grows to fill it.
            side_height = max(self._side_height(side_width), picture.height())
            side_rect = QRect(picture.width() + gap, 0, side_width, side_height)
            below = self._below_height(picture.width())
            if below:
                below_rect = QRect(0, picture.height() + gap, picture.width(), below - gap)
            total = max(side_height, picture.height() + below)
        else:
            view_rect = QRect((width - picture.width()) // 2, 0, picture.width(), picture.height())
            side_height = self._side_height(width)
            side_rect = QRect(0, picture.height() + gap, width, side_height)
            total = picture.height() + gap + side_height
            below = self._below_height(width)
            if below:
                below_rect = QRect(0, total + gap, width, below - gap)
            total += below
        return StageLayout(wide, picture, view_rect, side_rect, below_rect, total)

    def _place(self, width: int) -> None:
        if width <= 0:
            return
        layout = self._layout(width)
        self.wide = layout.wide
        if self.on_room is not None:
            if layout.wide:
                self.on_room(layout.picture.height(), layout.side.width())
            else:
                self.on_room(None, width)
        self.view.setGeometry(layout.view)
        self.side.setGeometry(layout.side)
        if layout.below is not None:
            self.below.setGeometry(layout.below)
        if layout.total != self._total:
            self._total = layout.total
            self.updateGeometry()


class RenderWindow(QWidget):
    """The picture alone, in a window of its own or full screen (F11), on
    black, with the time, the figure and the cores over it, small: for
    recording. H takes the frames and the words off; Esc leaves full screen,
    or closes it. The keys' words go a moment after the pointer stops."""

    def __init__(self, palette: Palette, run: CpuTestRun, captions):
        """`captions`: what to write over the picture now, top and bottom."""
        super().__init__(None, Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(_("cputest.big.title"))
        self._run = run
        self._captions = captions
        self.view = RenderView(palette)
        self.view.set_backdrop(theme.PICTURE_BACKDROP)
        self.view.setMouseTracking(True)
        self.view.installEventFilter(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)
        self.view.set_teaser(teaser_image(), render.cpu_test_teaser())
        if run.picture is not None:
            self.view.set_picture(run.picture, run.tile, run.arrived)
        self.hint_shown = True
        self._hint = QTimer(self)
        self._hint.setSingleShot(True)
        self._hint.setInterval(HINT_MS)
        self._hint.timeout.connect(self._hide_hint)
        self._hint.start()
        for key, action in ((Qt.Key.Key_F11, self.toggle_full_screen),
                            (Qt.Key.Key_Escape, self.leave),
                            (Qt.Key.Key_H, self.toggle_overlays)):
            QShortcut(QKeySequence(key), self).activated.connect(action)
        run.started.connect(self._on_started)
        run.progressed.connect(self._on_progress)
        run.phase_started.connect(self._on_phase)
        run.finished.connect(self._on_finished)
        self.refresh()

    def toggle_full_screen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()
        self.show_hint()

    def toggle_overlays(self) -> None:
        self.view.set_overlays(not self.view.overlays)

    def leave(self) -> None:
        """Out of full screen, or closed if it wasn't."""
        if self.isFullScreen():
            self.showNormal()
            self.show_hint()
        else:
            self.close()

    def show_hint(self) -> None:
        self.hint_shown = True
        self._hint.start()
        self.refresh()

    def _hide_hint(self) -> None:
        self.hint_shown = False
        self.refresh()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.MouseMove and not self.hint_shown:
            self.show_hint()
        return False

    def refresh(self) -> None:
        top, bottom = self._captions()
        if self.hint_shown:
            top = f"{top} · {_('cputest.big.hint')}" if top else _("cputest.big.hint")
        self.view.set_captions(top, bottom)

    def _on_started(self) -> None:
        if self._run.picture is not None:
            self.view.set_picture(self._run.picture, self._run.tile, self._run.arrived)
        self.refresh()

    def _on_phase(self, _index: int) -> None:
        self._on_started()

    def _on_progress(self, finished) -> None:
        # Hidden or minimised, it follows nothing; seen again, its view reads
        # the whole picture and the next report says the rest.
        if not on_screen(self):
            return
        live = self._run.live
        if live is not None:
            self.view.show_progress(finished, live.active, live.wrong)
        self.refresh()

    def _on_finished(self, _results) -> None:
        self.view.show_progress((), {})
        self.refresh()


class CpuTestSection(QWidget):
    """The test's header (the processor, what to run, Start, what it will
    do), and under it the picture with the cores or the result beside it.
    While a test runs, the header folds to one bar and the picture takes
    its height."""

    # Whether a test is under way: the other tests wait for it.
    running_changed = Signal(bool)
    # «Enviar mi informe», where the comparison will be.
    send_report_requested = Signal()

    def __init__(self, palette: Palette, prefs: Preferences, parent=None,
                 run: Optional[CpuTestRun] = None):
        """`run`: the window's, which outlives this section; without one,
        its own."""
        super().__init__(parent)
        self._p = palette
        self._prefs = prefs
        self._run = run if run is not None else CpuTestRun(self)
        self._allowed: tuple[int, ...] = ()
        self._types: tuple = ()
        # How many processors this machine has.
        self._processors = 1
        self._busy = cputest.Busy()
        self._blocked: Optional[str] = None
        self._after: Optional[Notice] = None
        self._scroll = None
        self.big: Optional[RenderWindow] = None
        # The line, the rate and its curve follow the reports at most every
        # `PAINT_MS`, like the picture: the first at once, the rest at the
        # end of that wait.
        self._lines = QTimer(self)
        self._lines.setSingleShot(True)
        self._lines.setInterval(PAINT_MS)
        self._lines.timeout.connect(self._lines_due)
        self._lines_pending = False
        # Snapshots or reports came while it couldn't be seen.
        self._behind = False

        m = theme.METRICS
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(m.section_gap)
        self.header = self._build_header()
        column.addWidget(self.header)

        self.view = RenderView(palette)
        self.view.set_teaser(teaser_image(), render.cpu_test_teaser())
        side = QWidget()
        inside = QVBoxLayout(side)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(m.section_gap)
        self.cores_panel = CoresPanel(palette, prefs)
        self.cores_panel.mosaic.hovered.connect(self.view.highlight)
        self.result_panel = ResultPanel(palette, prefs)
        self.result_panel.save_requested.connect(self.save_image)
        self.result_panel.hide()
        self._after_box = QVBoxLayout()
        self._after_box.setSpacing(6)
        self.history_card = Card(_("cputest.history.title"))
        # Three columns: beside the picture there is room for no more.
        # The test gives way, cut with «…», before the list needs scrolling:
        # the figure is what is compared.
        self.history = Table([_("cputest.history.col.when"), _("cputest.option.test"),
                              _("cputest.history.col.figure")],
                             numeric=(False, False, True), cede=(1,), roomy=1)
        self.history_empty = Label(_("cputest.history.empty"))
        self.history_empty.setObjectName("Muted")
        self.history_empty.setWordWrap(True)
        self.history_empty.setFont(ui_font(m.base_pt))
        self.history_card.body.addWidget(self.history)
        self.history_card.body.addWidget(self.history_empty)
        self.ranking_card = Card(_("cputest.ranking.title"))
        self.ranking = RankingBars(palette)
        # Until the table has enough processors: when the comparison comes,
        # and the report that fills it.
        self.ranking_empty = Label(render.counted("cputest.ranking.empty",
                                                   cpu_ranking.MIN_PROCESSORS))
        self.ranking_empty.setObjectName("Muted")
        self.ranking_empty.setWordWrap(True)
        self.ranking_empty.setFont(ui_font(m.base_pt))
        self.send_report = Button(_("settings.report.send"))
        self.send_report.clicked.connect(self.send_report_requested)
        self.ranking_card.body.addWidget(self.ranking)
        self.ranking_card.body.addWidget(self.ranking_empty)
        self.ranking_card.body.addWidget(self.send_report, 0, Qt.AlignmentFlag.AlignLeft)
        # Whether there are other processors' figures to set beside
        # (`_fill_ranking`).
        self._has_ranking = False
        inside.addWidget(self.cores_panel)
        inside.addWidget(self.result_panel)
        inside.addLayout(self._after_box)
        inside.addWidget(self.history_card)
        inside.addWidget(self.ranking_card)
        # The height beside the picture that nothing needs goes under the
        # cards, not into them.
        inside.addStretch(1)
        self._side_spacing = inside.spacing()
        # The picture's height and the column's width while the column is
        # beside it (`_room_beside`).
        self._beside: tuple[Optional[int], int] = (None, 0)
        self.last_card = LastResultCard(palette, prefs)
        self.last_card.hide()
        # Beside the picture, the column is SIDE_SQUARES of the mosaic wide.
        self.stage = Stage(self.view, side,
                           functools.partial(self.cores_panel.width_for, SIDE_SQUARES),
                           on_room=self._room_beside, below=self.last_card)
        column.addWidget(self.stage)
        self.header.installEventFilter(self)

        self._run.progressed.connect(self._on_progress)
        self._run.phase_started.connect(self._on_phase)
        self._run.finished.connect(self._on_finished)
        self._fill_history()
        self._describe()
        if self._run.picture is not None:
            self.view.set_picture(self._run.picture, self._run.tile, self._run.arrived)
        if self._run.running:
            self._show_running()
            if self._run.cancelling:
                self._cancel()
            else:
                self._on_progress(())
        elif self._run.results:
            self._show_results(tuple(self._run.results))

    # -- building ------------------------------------------------------------

    def _build_header(self) -> Card:
        card = Card()
        m = theme.METRICS
        self.captions: list[QLabel] = []
        # Everything, before and after a test.
        self.full = QWidget()
        full = QVBoxLayout(self.full)
        full.setContentsMargins(0, 0, 0, 0)
        full.setSpacing(card.body.spacing())
        self.machine = Label(render.DASH)
        self.machine.setObjectName("Headline")
        self.machine.setWordWrap(True)
        intro = Label(_("cputest.intro"))
        intro.setObjectName("Subhead")
        intro.setWordWrap(True)

        self.test_box = ElidingComboBox()
        self.test_box.addItem(_("cputest.test.render"), "render")
        self.threads_box = ElidingComboBox()
        for kind in (cputest.ALL, cputest.ONE, cputest.BOTH):
            self.threads_box.addItem(render.cpu_test_threads(kind), kind)
        self.length_box = ElidingComboBox()
        for seconds in cputest.DURATIONS:
            self.length_box.addItem(render.cpu_test_length(seconds), seconds)
        self.length_box.setCurrentIndex(cputest.DURATIONS.index(cputest.STANDARD_S))
        for box in (self.threads_box, self.length_box):
            box.activated.connect(self._describe)

        self.options = options = ChoiceRow(self.threads_box, self.length_box)
        self.test_help = HelpMark(self._p, _("cputest.help.test"))
        self.length_help = HelpMark(self._p, _("cputest.help.length"))
        for caption, box, help_mark in (
                ("cputest.option.test", self.test_box, self.test_help),
                ("cputest.option.threads", self.threads_box, None),
                ("cputest.option.length", self.length_box, self.length_help)):
            pair = QWidget()
            inside = QHBoxLayout(pair)
            inside.setContentsMargins(0, 0, 8, 0)
            inside.setSpacing(6)
            inside.addWidget(self._caption(caption))
            inside.addWidget(box)
            if help_mark is not None:
                inside.addWidget(help_mark)
            options.add_widget(pair)
        options.add_stretch(1)
        options.folded_changed.connect(self._align_captions)
        self.big_button = Button(_("cputest.button.big"))
        self.big_button.setObjectName("GhostButton")
        self.big_button.clicked.connect(self.show_big)
        self.run_button = Button(_("cputest.button.run"))
        self.run_button.setObjectName("Primary")
        self.run_button.clicked.connect(self.start)
        # The two buttons fold together, on one line.
        buttons = QWidget()
        pair = QHBoxLayout(buttons)
        pair.setContentsMargins(0, 0, 0, 0)
        pair.setSpacing(6)
        pair.addWidget(self.big_button)
        pair.addWidget(self.run_button)
        self.choice_line = ChoicesAndButtons(options, buttons, m.grid_hspace)

        self.about = Label("")
        self.about.setObjectName("Muted")
        self.about.setWordWrap(True)
        self.about.setFont(ui_font(m.base_pt))
        # What would spoil a test, on one line in amber, always there so that
        # nothing moves when it comes or goes: the whole of it under the
        # pointer.
        self.warning = ElidingLabel("")
        self.warning.setObjectName("WarnText")
        self.warning.setFont(ui_font(m.base_pt))
        self.blocked_note = Label("")
        self.blocked_note.setObjectName("Muted")
        self.blocked_note.setWordWrap(True)
        self.blocked_note.hide()
        full.addWidget(self.machine)
        rows = QVBoxLayout()
        rows.setSpacing(2 * card.body.spacing())
        rows.addWidget(intro)
        rows.addWidget(self.choice_line)
        full.addLayout(rows)
        full.addSpacing(m.card_gap)
        full.addWidget(Divider())
        full.addSpacing(m.card_gap)
        full.addWidget(self.about)
        full.addWidget(self.warning)
        full.addWidget(self.blocked_note)

        # While a test runs: one bar with what runs, how far, and Cancel.
        self.focus = QWidget()
        bar = QVBoxLayout(self.focus)
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(card.body.spacing())
        self.focus_big = Button(_("cputest.button.big"))
        self.focus_big.setObjectName("GhostButton")
        self.focus_big.clicked.connect(self.show_big)
        self.cancel_button = Button(_("bench.button.cancel"))
        self.cancel_button.setObjectName("Danger")
        self.cancel_button.clicked.connect(self._cancel)
        self.focus_row = NameAndButtons((self.focus_big, self.cancel_button), m.grid_hspace)
        self.focus_what = self.focus_row.name
        self.focus_what.setFont(ui_font(m.base_pt, QFont.Weight.DemiBold))
        bar.addWidget(self.focus_row)
        self.progress = ProgressLine()
        self.progress.label.setFont(ui_font(m.base_pt))
        bar.addWidget(self.progress)
        # Past the high limit its sensor declares: said, in amber, and the
        # test goes on. Always there, empty when it isn't, so nothing moves.
        self.hot = ElidingLabel("")
        self.hot.setObjectName("WarnText")
        self.hot.setFont(ui_font(m.base_pt))
        bar.addWidget(self.hot)
        self.focus.hide()
        same_height(self.test_box, self.threads_box, self.length_box, self.big_button,
                    self.run_button, self.focus_big, self.cancel_button)

        card.body.addWidget(self.full)
        card.body.addWidget(self.focus)
        return card

    def _caption(self, key: str) -> QLabel:
        label = Label(_(key))
        label.setObjectName("Muted")
        label.setFont(ui_font(theme.METRICS.base_pt))
        self.captions.append(label)
        return label

    def _align_captions(self, *_folded) -> None:
        """In a column, every choice starts at the same place."""
        widest = (max(c.sizeHint().width() for c in self.captions)
                  if self.options.folded else 0)
        for caption in self.captions:
            caption.setMinimumWidth(widest)

    # -- fitting the window --------------------------------------------------

    def follow(self, scroll) -> None:
        """Keep the picture within the height `scroll`'s viewport shows."""
        self._scroll = scroll
        scroll.viewport().installEventFilter(self)
        self._fit()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.Resize:
            self._fit()
        return False

    def _fit(self) -> None:
        if self._scroll is None:
            return
        m = theme.METRICS
        room = (self._scroll.viewport().height() - 2 * m.page_margin
                - self.header.height() - m.section_gap)
        self.stage.set_room(max(room, self.view.minimumSizeHint().height()))

    # -- choosing ------------------------------------------------------------

    def plans(self, allowed: Optional[Sequence[int]] = None) -> tuple[cputest.Plan, ...]:
        """The runs the choices make, on the CPUs this process may use, or
        on `allowed`."""
        if allowed is None:
            module = cputest.native_module()
            allowed = tuple(module.allowed_cpus()) if module is not None else self._allowed
        return cputest.make_plans(allowed, self.threads_box.currentData(),
                                  self.length_box.currentData(), types=self._types)

    def choices(self) -> tuple:
        """What is chosen in the lists, for the page that replaces this one
        when the window rebuilds it (`set_choices`)."""
        return tuple(box.currentData() for box in (self.threads_box, self.length_box))

    def set_choices(self, choices: tuple) -> None:
        for box, value in zip((self.threads_box, self.length_box), choices):
            box.choose(value)
        self._describe()

    def _describe(self, *_index) -> None:
        """What the choices will do, in a line, and what would spoil it. Of
        the CPUs the snapshot has: the machine it describes."""
        plans = self.plans(self._allowed) if self._allowed else self.plans()
        count = len(plans[0].cpus) if plans else 0
        self.options.count = count
        one = next((plan.cpus[0] for plan in plans if plan.threads == cputest.ONE and plan.cpus),
                   None)
        for index in range(self.threads_box.count()):
            self.threads_box.setItemText(index, render.cpu_test_threads(
                self.threads_box.itemData(index), count))
        # Its width is of its longest choice, which just changed.
        self.threads_box.updateGeometry()
        self.choice_line.arrange()
        self.about.setText(render.cpu_test_about(self.threads_box.currentData(),
                                                 self.length_box.currentData(), count, one))
        self._warn_before()

    def _warn_before(self) -> None:
        """One amber line with what would spoil a test now; what the result
        on screen already says of how it was measured isn't repeated."""
        codes = () if self.running else cputest.warnings_before(self._run.snapshot,
                                                                self._busy.others())
        result = self._run.result
        if result is not None and not self.running:
            said = cputest.warnings_after(result)
            codes = tuple(code for code in codes if code not in said)
        text = " · ".join(render.cpu_test_warning(code, self._busy.others()) for code in codes)
        self.warning.set_full_text(f"⚠ {text}" if text else "")

    # -- running -------------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._run.running

    def set_blocked(self, by: Optional[str]) -> None:
        """Another test is under way, called `by`, or none is."""
        self._blocked = by
        why = render.test_blocked(by)
        self.run_button.setEnabled(why is None and not self.running)
        self.blocked_note.setText(why or "")
        self.blocked_note.setVisible(why is not None)

    def start(self) -> None:
        if self.running or not self.run_button.isEnabled():
            return
        if not self._run.start(self.plans()):
            return
        if self._run.picture is not None:
            self.view.set_picture(self._run.picture, self._run.tile, self._run.arrived)
        self._show_running()
        self.running_changed.emit(True)

    def _show_running(self) -> None:
        """The header folds to its bar, and the cores take the panel, over
        the earlier tests and the comparison: the rate now, beside yours."""
        plan = self._run.plan
        if plan is not None:
            snapshot = self._run.snapshot
            cpu = snapshot.cpu if snapshot is not None else None
            self.focus_row.set_name(render.cpu_test_focus(cpu, plan))
        self.full.hide()
        self.focus.show()
        self.cancel_button.setEnabled(True)
        self.progress.begin(_("bench.state.preparing"))
        self.result_panel.hide()
        self._clear_after()
        self._start_rate()
        self.cores_panel.show()
        if self._run.snapshot is not None:
            self.cores_panel.apply(self._run.snapshot)
        self._fit_extras()

    def _cancel(self) -> None:
        self._run.cancel()
        self.cancel_button.setEnabled(False)
        self.progress.set_state(_("bench.state.cancelling"))

    def _on_phase(self, _index: int) -> None:
        if self._run.picture is not None:
            self.view.set_picture(self._run.picture, self._run.tile, self._run.arrived)
        self._start_rate()

    def _start_rate(self) -> None:
        """The rate's place for the run starting, with its length under
        the curve from the first moment."""
        plan = self._run.plan
        if plan is None:
            self.cores_panel.set_running(True)
        else:
            self.cores_panel.set_running(True, plan.seconds + plan.warmup, plan.warmup)

    def _on_progress(self, finished) -> None:
        live, plan = self._run.live, self._run.plan
        if live is None or plan is None:
            return
        # Out of sight nothing follows it: it is all put right when it is
        # seen again.
        if not on_screen(self):
            self._behind = True
            return
        if self._behind:
            self._catch_up()
        self.view.show_progress(finished, live.active, live.wrong)
        if self._lines.isActive():
            self._lines_pending = True
        else:
            self._show_lines()
            self._lines.start()

    def _lines_due(self) -> None:
        if self._lines_pending:
            self._lines_pending = False
            self._show_lines()
            self._lines.start()

    def _show_lines(self) -> None:
        """The line of how far it has got, and the rate with its curve."""
        live, plan = self._run.live, self._run.plan
        if live is None or plan is None or not self._run.running:
            return
        if not self._run.cancelling:
            phase = plan.threads if len(self._run.plans) > 1 else None
            self.progress.set_state(render.cpu_test_progress(live, plan, phase),
                                    self._run.fraction(), percent=False)
        self.view.set_captions(self._run.next_run_note(), "")
        if self.cores_panel.isVisible():
            self.cores_panel.show_rate(live, plan.seconds + plan.warmup, plan.warmup)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._catch_up()
        live = self._run.live
        if self._run.running and live is not None:
            self.view.show_progress((), live.active, live.wrong)
            self._show_lines()

    def _catch_up(self) -> None:
        """What it didn't follow out of sight: the cores of the latest
        snapshot."""
        self._behind = False
        if self._run.snapshot is not None:
            self._show_hot(self._run.snapshot)
            self.cores_panel.apply(self._run.snapshot)

    def _on_finished(self, results) -> None:
        self.hot.set_full_text("")
        self.focus.hide()
        self.full.show()
        self._fit_extras()
        self.run_button.setEnabled(self._blocked is None)
        self.cores_panel.set_running(False)
        self.view.show_progress((), {}, self._run.live.wrong if self._run.live else {})
        if results:
            self._show_results(tuple(results))
        self._describe()
        self.running_changed.emit(False)

    def _show_results(self, results: tuple) -> None:
        histories = self._run.histories
        history = histories[0] if histories else ()
        self.result_panel.show_results(results, history,
                                       self._run.plans[0] if self._run.plans else None)
        self.cores_panel.hide()
        self.result_panel.show()
        self._clear_after()
        first = results[0]
        lines = [render.cpu_test_after(code, first, self._prefs.fahrenheit)
                 for code in cputest.warnings_after(first)]
        if unranked := render.cpu_test_unranked(first):
            lines.append(unranked)
        if lines:
            self._after = Notice(_("cputest.after.title"), "\n".join(lines), fold=False)
            self._after_box.addWidget(self._after)
        self._fill_history()
        self.history_card.show()
        self.ranking_card.show()

    def _room_beside(self, height: Optional[int], width: int) -> None:
        """The stage's room for the column: the mosaic takes its share of
        the picture's height, and what goes under it, what is left."""
        self._beside = (height, width)
        self.cores_panel.fit_beside(height)
        self._fit_extras()

    def _fit_extras(self) -> None:
        """While a test runs, the earlier tests and the comparison go under
        the cores only if they fit beside the picture, the comparison the
        first to go: taller, the column left a gap under the picture.
        Under the picture, or with no test running, both are there."""
        cards = (self.history_card, self.ranking_card)
        height, width = self._beside
        if not self.full.isHidden() or height is None or width <= 0:
            shown = cards
        else:
            used = _height_at(self.cores_panel, width)
            shown = []
            for card in cards:
                used += self._side_spacing + _height_at(card, width)
                if used > height:
                    break
                shown.append(card)
        for card in cards:
            if card.isHidden() == (card in shown):
                card.setVisible(card in shown)

    def _clear_after(self) -> None:
        if self._after is not None:
            self._after.deleteLater()
            self._after = None

    def _fill_history(self) -> None:
        results = [result for result in cputest.load_history() if result.measured]
        self.last_card.setVisible(self.last_card.show_results(results))
        self._fill_ranking(results)
        results = results[:HISTORY_ROWS]
        rows = [render.cpu_test_history_row(result) for result in results]
        self.history.set_rows(rows)
        for row, result in enumerate(results):
            self.history.set_cell_tooltip(row, 2, render.cpu_test_history_tip(
                result, self._prefs.fahrenheit))
        self.history.setVisible(bool(rows))
        self.history_empty.setVisible(not rows)

    def _fill_ranking(self, results: Sequence[cputest.Result]) -> None:
        """Other processors' standard tests with every thread, this
        machine's latest comparable one among them. While the table has too
        few processors, when it will come and the report that fills it."""
        # On the scale of this machine's latest comparable test: a quick one
        # made later isn't set beside anyone's, and doesn't choose.
        entries = cpu_ranking.load()
        latest = cputest.latest_comparable(results, cputest.ALL)
        scale = (cpu_ranking.default_scale(entries, cputest.ALL) if latest is None
                 else latest.scale)
        mine = mine_day = None
        if latest is not None:
            mine = (latest.brand or _("cputest.ranking.this"), cputest.score(latest))
            # The day as a report dates it, to know the table's entry that
            # came from this very test.
            mine_day = time.strftime("%Y-%m-%d", time.localtime(latest.timestamp))
        braked = latest is not None and cputest.braked_by_heat(cputest.warnings_after(latest))
        # A test saved before it kept how many there were ran on this machine's.
        count = (latest.processors if latest is not None else None) or self._processors
        rows = [(render.many_processors(render.cpu_short_name(row.brand), row.processors),
                 row.score, row.mine, row.laptop,
                 render.cpu_ranking_in_table(row.table_score, row.table_tests), row.braked)
                for row in cpu_ranking.rows(entries, cputest.ALL, scale, mine, mine_day, braked,
                                            count)]
        self._has_ranking = bool(rows)
        self.ranking.set_rows(rows)
        self.ranking.setVisible(self._has_ranking)
        self.ranking_empty.setVisible(not self._has_ranking)
        self.send_report.setVisible(not self._has_ranking)

    # -- sharing -------------------------------------------------------------

    def share_image(self) -> Optional[QImage]:
        """The finished picture with what it was, for sharing."""
        picture, result = self._run.picture, self._run.result
        if picture is None or picture.memory.closed or result is None or not result.measured:
            return None
        image = QImage(picture.memory, picture.width, picture.height, picture.width * 4,
                       QImage.Format.Format_RGB32).copy()
        return draw_cpu_test(image, render.cpu_test_share_lines(result, self.machine.text()))

    def save_image(self) -> None:
        image = self.share_image()
        if image is None:
            return
        name = time.strftime("silux-render-%Y%m%d-%H%M.png",
                             time.localtime(self._run.result.timestamp))
        path, _filter = QFileDialog.getSaveFileName(
            self, _("cputest.save.title"), str(pathlib.Path.home() / name),
            _("cputest.save.filter"))
        if not path:
            return
        if image.save(path, "PNG"):
            self.result_panel.saved.setText(
                _("cputest.save.done").format(path=render.home_path(path)))
        else:
            self.result_panel.saved.setText(_("cputest.save.failed").format(error=path))

    # -- the big picture -----------------------------------------------------

    def show_big(self) -> None:
        if self.big is None:
            self.big = RenderWindow(self._p, self._run, self.captions_now)
            self.big.destroyed.connect(self._big_gone)
            # It writes what this section says: it goes when this does.
            self.destroyed.connect(self.big.close)
            self.big.resize(self.window().size())
        self.big.show()
        self.big.raise_()
        self.big.activateWindow()

    def _big_gone(self, *_args) -> None:
        self.big = None

    def captions_now(self) -> tuple[str, str]:
        """What the big picture says over it: the test and the machine, top
        left; the time, the rate and the temperature, or the result, at the
        bottom."""
        plan, live = self._run.plan, self._run.live
        # The machine with its cores and threads, and the test's choice
        # without them: each said once.
        snapshot = self._run.snapshot
        machine = self.machine.text() if snapshot is not None else ""
        top = " · ".join(part for part in (_("cputest.big.title"), machine) if part)
        if plan is not None:
            top = f"{top} · {render.cpu_test_threads(plan.threads)}"
        if (note := self._run.next_run_note()):
            top = f"{top} · {note}"
        if self._run.running and live is not None and plan is not None:
            parts = [render.cpu_test_progress(live, plan), render.rays_per_second(live.rays_per_s)]
            if snapshot is not None and snapshot.cpu.temperature_c is not None:
                parts.append(render.temperature_whole(snapshot.cpu.temperature_c,
                                                      self._prefs.fahrenheit))
            return top, " · ".join(parts)
        result = self._run.result
        if result is not None:
            bottom = render.cpu_test_outcome(result, self._prefs.fahrenheit)
            if result.measured:
                bottom = f"{bottom} · {render.cpu_test_figure(result)}"
            return top, bottom
        return top, ""

    # -- the window's snapshots ----------------------------------------------

    def apply(self, snapshot) -> None:
        # The run keeps the latest snapshot, not the section: out of sight it
        # isn't applied, and an older one kept here stayed alive. The window
        # hands each to the run first; without a window, it is handed here.
        if self._run.snapshot is not snapshot:
            self._run.take(snapshot)
        if self.running:
            self._busy.forget()
        else:
            self._busy.take(snapshot)
        self.machine.setText(render.cpu_test_machine(snapshot.cpu))
        if snapshot.cpu.processors != self._processors:
            self._processors = snapshot.cpu.processors
            self._fill_history()
        self._types = tuple(snapshot.cpu.types)
        allowed = tuple(sorted(cpu for core_type in self._types for cpu in core_type.cpus))
        if allowed != self._allowed:
            self._allowed = allowed
            self._describe()
        else:
            self._warn_before()
        if self.big is not None:
            self.big.refresh()
        # Out of sight, the cores wait for it to be seen again.
        if on_screen(self):
            self._show_hot(snapshot)
            self.cores_panel.apply(snapshot)
        else:
            self._behind = True

    def _show_hot(self, snapshot) -> None:
        hot = render.cpu_test_hot_now(snapshot.cpu, self._prefs.fahrenheit) if self.running else ""
        self.hot.set_full_text(f"⚠ {hot}" if hot else "")

    def stop(self) -> None:
        self._run.cancel()
        if self.big is not None:
            self.big.close()


class CpuTestTab(ScrollPage):
    """Performance's processor tab: the test, in a page that scrolls when
    the window is shorter than it."""

    def __init__(self, section: CpuTestSection, parent=None):
        super().__init__(parent)
        self.section = section
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root = PageRoot()
        self.setWidget(root)
        root.column.addWidget(section)
        root.column.addStretch(1)
        section.follow(self)
