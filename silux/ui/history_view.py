"""A chart seen big, back in time, from its history on disk.

A click on a chart opens it over the window (`MainWindow.open_history`):

- **The stretch**, by pills: «En vivo» (what the small chart shows, the last
  minute and a half, following now), 15 min, 30 min, 1 h and 4 h.
- **Dragging** goes back in time and **the wheel** zooms in and out around
  the pointer; either leaves now behind, and «En vivo» comes back to it.
- **The minimum, the mean and the maximum** of what is in sight.
- **No peak is lost**: when a stretch holds several points it draws their
  mean, and the band from their minimum to their maximum.
- **The past stays still**: the stretches are fixed to the clock
  (`history_store.fixed_width`), so from one refresh to the next only the
  last one changes and the curve just slides.
- **The scale stays too** (`next_scale`), on round values; of a chart that
  starts at zero, but for a temperature, it does too, with five figures
  (`charts.five_marks`).
- **A gap cuts the line** (Silux closed, the machine asleep) and is shaded,
  with «sin datos» where it fits: nothing is filled in nor drawn across it.

It reads the file (`history_store.HistoryStore.read`) and adds the last
points still in memory (`charts.ChartHistory.recent`), which the writer
takes to the file every few seconds.
"""

from __future__ import annotations

import datetime
import math
import time
from typing import Callable, NamedTuple, Optional, Sequence

from PySide6.QtCore import QLineF, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QGridLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .. import render
from ..charts import POINTS_KEPT, ChartHistory, Guides, Series
from ..history_store import Bucket, HistoryStore, runs, silence_allowed
from ..i18n import _
from ..model import PLAUSIBLE
from . import theme
from .labels import Label
from .theme import Palette
from .widgets import FlowLayout

# The pills, in seconds; None is «En vivo»: the small chart's stretch.
SPANS = (None, 15 * 60, 30 * 60, 3600, 4 * 3600, 24 * 3600, 7 * 24 * 3600)
SPAN_KEYS = {None: "history.span.live", 15 * 60: "history.span.15m",
             30 * 60: "history.span.30m", 3600: "history.span.1h",
             4 * 3600: "history.span.4h", 24 * 3600: "history.span.24h",
             7 * 24 * 3600: "history.span.7d"}
# How close and how far the wheel goes: a minute, and the year the file keeps.
NARROWEST_S = 60
DAY_S = 24 * 3600
WIDEST_S = 365 * 24 * 3600
# Each notch of the wheel.
ZOOM_STEP = 1.25
# A pixel column per stretch read, every two pixels.
PIXELS_PER_BUCKET = 2


# What the time marks under the curve go by, in seconds: round times of the
# clock (the author: 15 min by five minutes, 1 h by quarters, 4 h by hours).
MARK_STEPS = (10, 15, 30, 60, 5 * 60, 15 * 60, 3600, 3 * 3600, 6 * 3600, 12 * 3600,
              24 * 3600, 2 * 24 * 3600, 7 * 24 * 3600)
# Never more marks than this, so they never crowd.
MOST_MARKS = 8


class Scale(NamedTuple):
    """The height of the curve: its two ends, and the round values between
    them that carry a line and a figure."""

    low: float
    high: float
    marks: tuple[float, ...]


# A percentage is always seen whole: 3 % looks like little beside its 100.
PERCENT_SCALE = Scale(0.0, 100.0, (0.0, 25.0, 50.0, 75.0, 100.0))
# The least a scale covers, by unit: closer than this, a sensor's noise would
# look like a rise, and two marks would read the same.
LEAST_COVERED = {"°C": 5.0, "W": 5.0, "Hz": 200e6, "B/s": 100e3}
# And the least share of its highest value, so that the marks of «1.1 MB/s»
# differ in the decimal it is written with.
LEAST_SHARE = {"B/s": 0.4}
# The room left between the curve and the ends, as a share of what it covers.
SCALE_ROOM = 0.06
# Into how many steps a scale is divided, about.
SCALE_STEPS = 5
# A scale shrinks once it covers this many times what it would now.
TOO_LARGE = 2.5


def _round_step(least: float) -> float:
    """The first of 1, 2 and 5 by a power of ten that is at least `least`."""
    power = 10.0 ** math.floor(math.log10(least))
    return next((multiple * power for multiple in (1, 2, 5)
                 if multiple * power >= least * (1 - 1e-9)), 10 * power)


def round_scale(low: float, high: float, unit: str = "",
                bounds: Optional[tuple[float, float]] = None,
                shown: tuple[float, float] = (1.0, 0.0)) -> Scale:
    """A scale with `low` and `high` inside, on round values with some room,
    and within `bounds`, what the unit can hold. Round as they are read:
    `shown` is what the figure on screen is of the value kept, by how much
    and plus how much (`render.shown_unit`)."""
    factor, plus = shown
    covered = max(high - low, LEAST_COVERED.get(unit, 0.0),
                  LEAST_SHARE.get(unit, 0.0) * high) * factor
    if covered <= 0:
        covered = abs(low * factor) * 0.1 or 1.0
    middle = (low + high) / 2 * factor + plus
    step = _round_step(covered * (1 + 2 * SCALE_ROOM) / SCALE_STEPS)
    reach = covered * (0.5 + SCALE_ROOM)
    first, last = math.floor((middle - reach) / step), math.ceil((middle + reach) / step)
    marks = [(n * step - plus) / factor for n in range(first, last + 1)]
    bottom, top = marks[0], marks[-1]
    if bounds is not None:
        # A bound is of now (a link's speed, which changes); what was kept
        # past it was real, and is never cut.
        if bounds[0] <= low:
            bottom = max(bottom, bounds[0])
        if high <= bounds[1]:
            top = min(top, bounds[1])
        marks = [mark for mark in marks if bottom <= mark <= top]
    return Scale(bottom, top, tuple(marks))


def next_scale(before: Optional[Scale], needed: Scale, low: float, high: float) -> Scale:
    """The scale after `before`, now that the curve goes from `low` to
    `high` and would take `needed`. It stays while the curve fits, grows at
    once when it doesn't, and shrinks only when it covers much more than it
    needs: a scale that moves with each sample moves the whole curve."""
    if before is None:
        return needed
    fits = before.low <= low and high <= before.high
    if fits and before.high - before.low <= TOO_LARGE * (needed.high - needed.low):
        return before
    return needed


def device_name(key: str, snapshot) -> Optional[str]:
    """What a series is of, for the big view's title («Procesador»), from
    its key and the last snapshot (a card's or a disk's name). None where
    the chart's own title says it: Home's temperature."""
    head = key.split("/", 1)[0]
    if head == "cpu":
        return _("history.device.cpu")
    if head == "disks":
        return _("history.device.disks")
    if head.startswith("net:"):
        return _("history.device.network")
    if head.startswith("disk:"):
        name = head[len("disk:"):]
        disk = next((d for d in snapshot.disks if d.name == name), None) if snapshot else None
        return disk.display_name if disk else _("history.device.disk").format(name=name)
    if head == "temp":
        return None
    gpu = next((g for g in snapshot.gpus if (g.pci_slot or f"gpu{g.index}") == head),
               None) if snapshot else None
    if gpu is not None:
        return gpu.display_name or _("history.device.gpu")
    return None


def view_title(measure: str, device: Optional[str]) -> str:
    """«Procesador · Frecuencia»: the measure alone when there is no device,
    or when the chart's title already is it (Home's cards)."""
    if not device or device == measure:
        return measure
    return _("history.view.title").format(device=device, measure=measure)


def time_marks(start: float, end: float, most: int = MOST_MARKS) -> list[tuple[float, str]]:
    """Where the time marks go between `start` and `end`, on round times of
    the local clock, and what each says: the finest step that gives no more
    than `most`."""
    span = end - start
    if span <= 0:
        return []
    step = next((s for s in MARK_STEPS if span / s <= most), MARK_STEPS[-1])
    first = datetime.datetime.fromtimestamp(start)
    midnight = first.replace(hour=0, minute=0, second=0, microsecond=0)
    if step >= 24 * 3600:
        moment = midnight if midnight.timestamp() >= start else midnight + datetime.timedelta(days=1)
    else:
        since = (first - midnight).total_seconds()
        moment = midnight + datetime.timedelta(seconds=math.ceil(since / step) * step)
    marks = []
    while moment.timestamp() <= end:
        marks.append((moment.timestamp(), render.time_mark(moment.timestamp(), step)))
        moment += datetime.timedelta(seconds=step)
    return marks


class HistoryPlot(QWidget):
    """The curve: the band and the mean of each stretch, the time under it,
    and the reading under the pointer. Dragging and the wheel are told to
    its view."""

    def __init__(self, palette: Palette, formatter: Callable[[float], str],
                 bounds: Optional[tuple[float, float]] = None,
                 parent: Optional[QWidget] = None, unit: str = "",
                 shown: Callable[[], tuple[float, float]] = lambda: (1.0, 0.0),
                 guides: Optional[Guides] = None) -> None:
        super().__init__(parent)
        self._p = palette
        self._formatter = formatter
        # The scale from zero of the chart it was opened from, where it has
        # one (`widgets.Sparkline.big_guides`), and where that one ends now:
        # None while it isn't in use.
        self._guides = guides
        self._guided_end: Optional[float] = None
        # What the unit can hold (`model.PLAUSIBLE`): the room around the
        # curve stays inside it, so no edge reads «108 %».
        self._bounds = bounds
        self._unit = unit
        # What the figures shown are of the values kept (`render.shown_unit`),
        # asked each time: the unit can be changed with the view open.
        self._shown = shown
        self._scale: Optional[Scale] = None
        self._scale_shown = shown()
        self._buckets: list[Bucket] = []
        self._runs: list[list[Bucket]] = []
        self._gaps: list[tuple[float, float]] = []
        self._start = 0.0
        self._end = 1.0
        self._hover: Optional[float] = None
        self._drag_from: Optional[float] = None
        self.dragged: Optional[Callable[[float], None]] = None
        self.zoomed: Optional[Callable[[float, float], None]] = None
        # Six small charts tall: the density sets it, as everywhere.
        self.setMinimumHeight(theme.METRICS.chart_height * 6)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def set_data(self, lines: list[list[Bucket]], start: float, end: float,
                 gaps: Sequence[tuple[float, float]] = ()) -> None:
        """What to draw between `start` and `end`: each run of stretches is a
        line, and each of `gaps`, from when to when, is without data."""
        self._runs, self._start, self._end, self._gaps = lines, start, end, list(gaps)
        self._buckets = [bucket for line in lines for bucket in line]
        self._set_scale()
        self.update()

    @property
    def gaps(self) -> list[tuple[float, float]]:
        """The stretches without data, from when to when."""
        return list(self._gaps)

    def forget_scale(self) -> None:
        """Another stretch was asked for: its scale starts afresh."""
        self._scale = None

    def _set_scale(self) -> None:
        if not self._buckets:
            return
        low, high = self._extremes()
        before = self._guided_end if self._scale is not None else None
        ends = self._guides.ends(low, high, before) if self._guides is not None else None
        self._guided_end = ends[1] if ends is not None else None
        if ends is not None:
            marks = self._guides.marks(ends[1])
            self._scale = Scale(marks[0], marks[-1], marks)
            return
        if self._unit == "%" and PERCENT_SCALE.low <= low and high <= PERCENT_SCALE.high:
            self._scale = PERCENT_SCALE
            return
        shown = self._shown()
        if shown != self._scale_shown:
            # Round in the unit of before, not in this one.
            self._scale, self._scale_shown = None, shown
        self._scale = next_scale(
            self._scale, round_scale(low, high, self._unit, self._bounds, shown), low, high)

    # -- geometry -------------------------------------------------------------

    def _small_font(self) -> QFont:
        font = QFont(self.font())
        font.setPointSizeF(theme.METRICS.small_pt)
        return font

    def _area(self) -> QRectF:
        """Where the curve goes: under a line kept for the reading under the
        pointer, so it never covers the curve, and over the time marks."""
        m = theme.METRICS
        top = 8 + QFontMetrics(self._small_font()).height() + 4
        return QRectF(8, top, max(1, self.width() - 16 - self._figures_width()),
                      max(1, self.height() - top - 8 - 2 * m.small_pt - 6))

    def _figures_width(self) -> int:
        """The room at the right for the scale's figures: over the curve,
        neither could be read where it was busy, which is now."""
        if self._scale is None:
            return 0
        metrics = QFontMetrics(self._small_font())
        return 6 + max((metrics.horizontalAdvance(self._figure_on_scale(value))
                        for value in self._scale.marks), default=0)

    def pixels_across(self) -> float:
        """How many of the screen's own pixels the curve is wide."""
        return self._area().width() * self.devicePixelRatioF()

    def _x(self, at: float, area: QRectF) -> float:
        return area.left() + (at - self._start) / (self._end - self._start) * area.width()

    def _time_at(self, x: float) -> float:
        area = self._area()
        return self._start + (x - area.left()) / area.width() * (self._end - self._start)

    def _extremes(self) -> tuple[float, float]:
        """The lowest and the highest that was, in sight."""
        return min(b.low for b in self._buckets), max(b.high for b in self._buckets)

    def _range(self) -> tuple[float, float]:
        """The height drawn (`Scale`): only with something to draw."""
        return self._scale.low, self._scale.high

    def _until(self, bucket: Bucket) -> float:
        """Where a stretch ends in sight: the last one is still filling."""
        return max(bucket.at, min(bucket.at + bucket.span, self._end))

    def _middle(self, bucket: Bucket, area: QRectF) -> float:
        """The x of a stretch's point."""
        return self._x((bucket.at + self._until(bucket)) / 2, area)

    def _middle_in_sight(self, bucket: Bucket, area: QRectF) -> float:
        """The middle of what is seen of a stretch: zoomed into an hour that
        is one stretch, its middle can be far out of the view."""
        return self._x((max(bucket.at, self._start) + self._until(bucket)) / 2, area)

    def _outline(self, run: list[Bucket], area: QRectF) -> list[tuple[float, Bucket]]:
        """Where a run's line goes through, by its x: the middle of each
        stretch, and level to its two ends, since a stretch's mean is of all
        of it. So the line covers just the time it has data of."""
        points = [(self._middle(bucket, area), bucket) for bucket in run]
        first, last = self._x(run[0].at, area), self._x(self._until(run[-1]), area)
        if first < points[0][0]:
            points.insert(0, (first, run[0]))
        if last > points[-1][0]:
            points.append((last, run[-1]))
        return points

    # -- painting -------------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = self._area()
        p = self._p
        painter.setFont(self._small_font())
        for gap in self._gaps:
            painter.fillRect(self._gap_rect(gap, area), p.q("muted", self.SHADE))
        marks = time_marks(self._start, self._end,
                           max(2, min(MOST_MARKS, int(area.width() // 80))))
        words = self._words(area)
        painter.setPen(QPen(QColor(p.line_soft), 1))
        for at, _text in marks:
            # Broken around the words it would go through.
            x, top = self._x(at, area), area.top()
            for place, _said in words:
                if place.left() - 4 <= x <= place.right() + 4:
                    painter.drawLine(QPointF(x, top), QPointF(x, place.top()))
                    top = place.bottom()
            painter.drawLine(QPointF(x, top), QPointF(x, area.bottom()))
        painter.drawLine(QPointF(area.left(), area.bottom()), QPointF(area.right(), area.bottom()))

        painter.setPen(QColor(p.muted))
        for at, text in marks:
            x = self._x(at, area)
            width = painter.fontMetrics().horizontalAdvance(text)
            left = min(max(x - width / 2, area.left()), area.right() - width)
            painter.drawText(QPointF(left, area.bottom() + painter.fontMetrics().ascent() + 4),
                             text)

        for place, text in words:
            painter.drawText(place, Qt.AlignmentFlag.AlignCenter, text)
        if not self._buckets:
            return
        low, high = self._range()

        def y(value: float) -> float:
            return area.bottom() - (value - low) / (high - low) * area.height()

        # The scale: a few round values with their lines, so a rise of a few
        # tenths isn't read as a peak for want of knowing what the height is.
        # Their figures at the right; the real extremes are in the line
        # under the curve.
        scale = self._scale.marks
        painter.setPen(QPen(QColor(p.line_soft), 1))
        for value in scale:
            painter.drawLine(QPointF(area.left(), y(value)), QPointF(area.right(), y(value)))
        painter.setPen(QColor(p.muted))
        for value in scale:
            text = self._figure_on_scale(value)
            width = painter.fontMetrics().horizontalAdvance(text)
            middle = y(value) + (painter.fontMetrics().ascent()
                                 - painter.fontMetrics().descent()) / 2
            painter.drawText(QPointF(self.width() - 8 - width, middle), text)

        # The first stretch can start before what is in sight.
        painter.setClipRect(area.adjusted(-0.5, -2, 2, 1))
        accent = QColor(p.accent)
        # The soft fill under the curve, as the small charts have it.
        fill = QLinearGradient(0, area.top(), 0, area.bottom())
        fill.setColorAt(0.0, p.q("accent", 0.22))
        fill.setColorAt(1.0, p.q("accent", 0.02))
        band = QColor(p.accent)
        band.setAlphaF(0.18)
        lone_band = QColor(p.accent)
        lone_band.setAlphaF(0.45)
        for run in self._runs:
            points = self._outline(run, area)
            left, right = points[0][0], points[-1][0]
            # A lone stretch with hardly any width to fill: its band is a
            # line up and down, stronger than a band because it is only a few
            # pixels wide, and its mean a dot.
            lone = right - left < self.LONE_WIDTH
            means = [QPointF(x, y(b.mean)) for x, b in points]
            if not lone:
                self._fill_between(painter, means,
                                   [QPointF(x, area.bottom()) for x, _b in points], QBrush(fill))
            # The band, where a stretch holds more than one point.
            if any(b.n > 1 and b.high > b.low for b in run):
                if lone:
                    x = (left + right) / 2
                    painter.setPen(QPen(lone_band, 4))
                    painter.drawLine(QPointF(x, y(max(b.high for b in run))),
                                     QPointF(x, y(min(b.low for b in run))))
                else:
                    highs = [QPointF(x, y(b.high)) for x, b in points]
                    self._fill_between(painter, highs, [QPointF(x, y(b.low)) for x, b in points],
                                       QBrush(band))
                    # A peak of a second in a long stretch is a needle, and
                    # the band's tint alone hardly showed it.
                    top = QPainterPath(highs[0])
                    for point in highs[1:]:
                        top.lineTo(point)
                    painter.setPen(QPen(p.q("accent", 0.4), 1))
                    painter.drawPath(top)
            # Piece by piece: Qt works out the outline of a line wider than a
            # pixel against all of itself, and a noisy one took a tenth of a
            # second to draw.
            painter.setPen(QPen(accent, 1.6))
            painter.drawLines([QLineF(a, b) for a, b in zip(means, means[1:])])
            if lone:
                painter.setBrush(accent)
                painter.drawEllipse(QPointF((left + right) / 2, y(run[0].mean)), 2, 2)
                painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setClipping(False)

        if self._hover is not None:
            self._paint_hover(painter, area)

    @staticmethod
    def _fill_between(painter: QPainter, above: list[QPointF], below: list[QPointF],
                      brush: QBrush) -> None:
        """Fills between two lines with the same x's, a few points at a time:
        whole, a noisy one costs fifty times more. Without antialiasing, so
        that no seam shows between two pieces."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(brush)
        for n in range(0, len(above) - 1, 16):
            painter.drawPolygon(QPolygonF(above[n:n + 17] + below[n:n + 17][::-1]))
        painter.restore()

    # Under this many pixels a run is a dot, not a line.
    LONE_WIDTH = 3.0
    # How strong a stretch without data is shaded.
    SHADE = 0.10

    def _figure_on_scale(self, value: float) -> str:
        if self._guided_end is not None:
            return self._guides.figure(value, self._scale.high)
        if self._unit == "°C":
            # Round ones, without the decimal a reading has.
            return render.temperature_whole(value, self._shown()[1] != 0)
        # A clock's own formatter says «0 MHz (en reposo)»: true of a
        # reading, not of the scale.
        return render.hz(value) if self._unit == "Hz" else self._formatter(value)

    def _gap_rect(self, gap: tuple[float, float], area: QRectF) -> QRectF:
        left = max(area.left(), self._x(gap[0], area))
        right = min(area.right(), self._x(gap[1], area))
        return QRectF(left, area.top(), max(0.0, right - left), area.height())

    def _words(self, area: QRectF) -> list[tuple[QRectF, str]]:
        """What is written over the curve's room, and where: «sin datos» in
        each gap it fits in, between two of the scale's lines; or, with
        nothing at all, that there is no history."""
        metrics = QFontMetrics(self._small_font())
        height = metrics.height()
        if not self._buckets:
            width = metrics.horizontalAdvance(_("history.empty"))
            center = area.center()
            return [(QRectF(center.x() - width / 2, center.y() - height / 2, width, height),
                     _("history.empty"))]
        marks = self._scale.marks
        middle = area.center().y()
        if len(marks) > 1:
            step = area.height() * (marks[1] - marks[0]) / (self._scale.high - self._scale.low)
            above = math.floor((area.bottom() - middle) / step) if step > 0 else 0
            middle = area.bottom() - (above + 0.5) * step
        text = _("history.gap")
        width = metrics.horizontalAdvance(text)
        rects = [self._gap_rect(gap, area) for gap in self._gaps]
        return [(QRectF(rect.center().x() - width / 2, middle - height / 2, width, height), text)
                for rect in rects if rect.width() >= width + 12]

    def _nearest(self) -> Optional[Bucket]:
        """The stretch under the pointer, or the nearest one in the same
        line, and none over a gap; beside a lone one, a few pixels away."""
        if self._hover is None or not self._buckets:
            return None

        def away(bucket: Bucket) -> float:
            return max(bucket.at - self._hover, self._hover - bucket.at - bucket.span, 0.0)

        nearest = min(self._buckets, key=away)
        near = 3 * (self._end - self._start) / self._area().width()
        if away(nearest) <= near:
            return nearest
        lines = [(line[0].at, line[-1].at + line[-1].span) for line in self._runs]
        return nearest if any(since <= self._hover < until for since, until in lines) else None

    def readout(self) -> Optional[str]:
        """What the reading under the pointer says: the value, from when to
        when (with the day where more than one is seen, or could be: from 24
        hours up, or looking further back than that), and the band when its
        stretch holds several points. None when it isn't shown."""
        nearest = self._nearest()
        if nearest is None:
            return None
        now = time.time()
        text = f"{self._formatter(nearest.mean)} · " + render.stretch(
            nearest.at, max(nearest.at, min(nearest.at + nearest.span, now)),
            with_day=now - self._start >= DAY_S * 0.999)
        if nearest.n > 1 and nearest.high > nearest.low:
            text += " · " + render.between(self._formatter(nearest.low),
                                           self._formatter(nearest.high))
        return text

    def readout_rect(self) -> Optional[QRectF]:
        """Where the reading goes: on the line kept above the curve, centred
        on the pointer's point as far as the edges let it. None when it
        isn't shown."""
        nearest, text = self._nearest(), self.readout()
        if nearest is None or text is None:
            return None
        area = self._area()
        metrics = QFontMetrics(self._small_font())
        width = metrics.horizontalAdvance(text)
        x = self._middle_in_sight(nearest, area)
        left = max(min(x - width / 2, self.width() - 8 - width), area.left())
        return QRectF(left, 8, width, metrics.height())

    def _paint_hover(self, painter: QPainter, area: QRectF) -> None:
        nearest, place, text = self._nearest(), self.readout_rect(), self.readout()
        if nearest is None or place is None or text is None:
            return
        x = self._middle_in_sight(nearest, area)
        painter.setPen(QPen(QColor(self._p.ink_dim), 1, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
        # Plain text, like the extremes' figures: no box over the curve.
        painter.setPen(QColor(self._p.ink))
        painter.drawText(place, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)

    # -- the mouse ------------------------------------------------------------

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_from = event.position().x()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        x = event.position().x()
        if self._drag_from is not None and self.dragged is not None:
            seconds = (self._drag_from - x) / self._area().width() * (self._end - self._start)
            self._drag_from = x
            self.dragged(seconds)
        self._hover = self._time_at(x)
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_from = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = None
        self.update()

    def wheelEvent(self, event) -> None:  # noqa: N802
        notches = event.angleDelta().y() / 120
        if notches and self.zoomed is not None:
            self.zoomed(ZOOM_STEP ** -notches, self._time_at(event.position().x()))


class HistoryHeader(QWidget):
    """The title, the pills and «Ahora»: on one line while they fit. With
    little room the pills go to a line of their own under the title, where
    they wrap again if they must, so the big view always fits the window
    (the author, 13 December 2026); in one line it asked up to 100 px more
    than the narrowest window had."""

    def __init__(self, title: QLabel, pills: QWidget, back: QPushButton,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._title, self._pills, self._back = title, pills, back
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setColumnStretch(1, 1)
        self._one_line: Optional[bool] = None
        self._place(True)

    def _gap(self) -> int:
        return max(0, self._grid.horizontalSpacing())

    def one_line_width(self) -> int:
        """How wide it has to be for all of it on one line. «Ahora» counts
        while hidden too: showing it doesn't send the pills down."""
        return (self._title.sizeHint().width() + self._pills.sizeHint().width()
                + self._back.sizeHint().width() + 3 * self._gap())

    @property
    def one_line(self) -> bool:
        return bool(self._one_line)

    def _place(self, one_line: bool) -> None:
        if one_line == self._one_line:
            return
        self._one_line = one_line
        for widget in (self._title, self._pills, self._back):
            self._grid.removeWidget(widget)
        self._grid.addWidget(self._title, 0, 0)
        self._grid.addWidget(self._back, 0, 3)
        if one_line:
            self._grid.addWidget(self._pills, 0, 2)
        else:
            self._grid.addWidget(self._pills, 1, 0, 1, 4)
        self.updateGeometry()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._place(self.width() >= self.one_line_width())

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        """As narrow as its narrowest arrangement: the window sets the width,
        not the header."""
        first = self._title.minimumSizeHint().width() + self._back.sizeHint().width() + self._gap()
        width = max(first, self._pills.minimumSizeHint().width())
        return QSize(width, super().minimumSizeHint().height())


class HistoryView(QDialog):
    """One chart's history, over the window."""

    def __init__(self, store: HistoryStore, charts: ChartHistory, series: Series, title: str,
                 formatter: Optional[Callable[[float], str]], palette: Palette,
                 interval_s: float = 1.0, parent: Optional[QWidget] = None,
                 shown: Callable[[], tuple[float, float]] = lambda: (1.0, 0.0),
                 guides: Optional[Guides] = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(title)
        self._store, self._charts, self._series = store, charts, series
        self._formatter = formatter or (lambda value: f"{value:g} {series.unit}")
        self._interval_s = max(0.1, interval_s)
        # The pill chosen (None: «En vivo»), the stretch's width, and where
        # it ends: None while it follows now.
        self._pill: Optional[int] = None
        self._span = self._live_span()
        self._end: Optional[float] = None

        layout = QVBoxLayout(self)
        heading = Label(title)
        heading.setObjectName("CardTitle")
        pills = QWidget()
        flow = FlowLayout(pills)
        flow.setContentsMargins(0, 0, 0, 0)
        self._pills = QButtonGroup(self)
        self._pills.setExclusive(True)
        for span in SPANS:
            button = QPushButton(_(SPAN_KEYS[span]))
            button.setObjectName("Pill")
            # As tall as its letter and a little air: Qt's button keeps a
            # height of its own whatever the style sheet's padding.
            button.ensurePolished()
            button.setFixedHeight(button.fontMetrics().height() + 6)
            button.setCheckable(True)
            button.setChecked(span is None)
            self._pills.addButton(button)
            button.clicked.connect(self._pill_clicked)
            button.setProperty("span", span)
            flow.addWidget(button)
        self.back = QPushButton(_("history.back"))
        self.back.setObjectName("Primary")
        self.back.clicked.connect(self.go_live)
        # As tall as the pills beside it, and with its place kept while it is
        # hidden: taller, it pushed the chart down as it came, and it went back
        # up as it left.
        self.back.setFixedHeight(button.height())
        policy = self.back.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.back.setSizePolicy(policy)
        self.back.hide()
        self.header = HistoryHeader(heading, pills, self.back)
        layout.addWidget(self.header)

        bounds = PLAUSIBLE.get(series.unit)
        if bounds is not None and series.ceiling is not None:
            bounds = (bounds[0], min(bounds[1], series.ceiling))
        self.plot = HistoryPlot(palette, self._formatter, bounds, unit=series.unit, shown=shown,
                                guides=guides)
        self.plot.dragged = self._drag
        self.plot.zoomed = self._zoom
        layout.addWidget(self.plot, 1)
        self.stats = Label("")
        self.stats.setObjectName("Muted")
        # In a narrow window it takes two lines rather than widen the view.
        self.stats.setWordWrap(True)
        layout.addWidget(self.stats)

        if parent is not None:
            self.resize(int(parent.width() * 0.85), int(parent.height() * 0.7))
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(max(250, int(self._interval_s * 1000)))
        self.refresh()

    # -- what is in sight -----------------------------------------------------

    def _live_span(self) -> float:
        return POINTS_KEPT * self._interval_s

    @property
    def following(self) -> bool:
        return self._end is None

    def window_shown(self) -> tuple[float, float]:
        end = time.time() if self._end is None else self._end
        return end - self._span, end

    def _pill_clicked(self) -> None:
        button = self.sender()
        self._pill = button.property("span")
        self._span = self._live_span() if self._pill is None else float(self._pill)
        self._end = None
        self.plot.forget_scale()
        self.refresh()

    def go_live(self) -> None:
        """Back to now, with the pill chosen."""
        self._end = None
        self.refresh()

    def _drag(self, seconds: float) -> None:
        start, end = self.window_shown()
        self._set_end(end + seconds)

    def _zoom(self, factor: float, around: float) -> None:
        start, end = self.window_shown()
        span = min(max(self._span * factor, NARROWEST_S), WIDEST_S)
        share = (around - start) / (end - start) if end > start else 1.0
        new_end = around + (1 - share) * span
        self._span = span
        self._pills.setExclusive(False)
        for button in self._pills.buttons():
            button.setChecked(False)
        self._pills.setExclusive(True)
        self._set_end(new_end)

    def _set_end(self, end: float) -> None:
        now = time.time()
        # Past now it follows now again: there is nothing ahead to see.
        self._end = None if end >= now else end
        self.refresh()

    def _tick(self) -> None:
        if self.following:
            self.refresh()

    def refresh(self) -> None:
        start, now = self.window_shown()
        end = now
        if self.following:
            # Following now, the curve slides by whole pixels: in between it
            # would be smoothed anew each time, and shimmer.
            pixel = self._span / self.plot.pixels_across()
            end = math.ceil(now / pixel) * pixel
            start = end - self._span
        buckets = max(10, self.plot.width() // PIXELS_PER_BUCKET)
        read = self._store.read(self._series.key, self._series.unit, start, end, buckets)
        found = list(read.buckets)
        # What another Silux writes, this one only reads: its own last points
        # are only in the charts.
        last = found[-1].at + found[-1].span if found else start
        recent: dict[int, list[float]] = {}
        for at, value in self._charts.recent(self._series):
            if last <= at <= end:
                recent.setdefault(int(at // read.width), []).append(value)
        found += [Bucket(b * read.width, min(values), sum(values) / len(values), max(values),
                         len(values), read.width) for b, values in sorted(recent.items())]
        lines = runs(found, self._interval_s)
        written = read.buckets[-1].at + read.buckets[-1].span if read.buckets else -math.inf
        self.plot.set_data(lines, start, end, self._gaps(found, lines, start, end, now, written))
        self.back.setVisible(not self.following)
        self._show_stats(found)

    def _gaps(self, found: list[Bucket], lines: list[list[Bucket]], start: float, end: float,
              now: float, written: float) -> list[tuple[float, float]]:
        """The stretches in sight with no data, each from when to when: before
        the first line, between two, and after the last one. After `written`,
        the last point read, only up to what the history can know: another
        Silux may be measuring what it hasn't written yet."""
        ends = [(line[0].at, line[-1].at + line[-1].span) for line in lines]
        if not ends:
            gaps = [(start, end)]
        else:
            gaps = [(before[1], after[0]) for before, after in zip(ends, ends[1:])]
            if ends[0][0] - start > silence_allowed(found, 0, self._interval_s):
                gaps.insert(0, (start, ends[0][0]))
            if now - ends[-1][1] > silence_allowed(found, len(found), self._interval_s):
                gaps.append((ends[-1][1], end))
        known = self._store.known_until()
        if known < now:
            gaps = [(since, until if since < written else min(until, known))
                    for since, until in gaps]
        return [(since, until) for since, until in gaps if until > since]

    def set_interval(self, seconds: float) -> None:
        """How often a sample is taken, changed with the view open."""
        self._interval_s = max(0.1, seconds)
        if self._pill is None and self._pills.checkedButton() is not None:
            self._span = self._live_span()
        self._timer.start(max(250, int(self._interval_s * 1000)))
        self.refresh()

    def _show_stats(self, found: list[Bucket]) -> None:
        if not found:
            self.stats.setText("")
            return
        count = sum(b.n for b in found)
        mean = sum(b.mean * b.n for b in found) / count
        self.stats.setText(_("history.stats").format(
            low=self._formatter(min(b.low for b in found)),
            mean=self._formatter(mean),
            high=self._formatter(max(b.high for b in found))))

    def closeEvent(self, event) -> None:  # noqa: N802
        self._timer.stop()
        super().closeEvent(event)
