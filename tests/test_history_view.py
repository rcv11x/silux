"""A chart seen big, back in time (`silux.ui.history_view`).

What the design asks of it (notes, «Las gráficas: aspecto e histórico»):
a click on a chart opens it; pills «En vivo · 15 min · 30 min · 1 h · 4 h»;
dragging goes back, the wheel zooms, «En vivo» comes back; the minimum, the
mean and the maximum of what is in sight; a long stretch keeps its peaks in
a band; a gap cuts the line.
"""

import datetime
import pathlib
import tempfile
import time
import unittest
from typing import Optional
from unittest import mock

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from silux import render
from silux.charts import ChartHistory, Series
from silux.history_store import HistoryStore
from silux.i18n import _
from silux.ui import widgets
from silux.ui.history_view import SPAN_KEYS, time_marks
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

USAGE = Series("cpu/usage", "%")


def _in(card: QWidget, widget: QWidget) -> QRect:
    """Where `widget` is, in `card`'s coordinates."""
    return QRect(widget.mapTo(card, QPoint(0, 0)), widget.size())


def _filled_store(folder: pathlib.Path) -> None:
    """Two hours of a processor's usage, a point every 5 s, with a peak of
    99 % 90 minutes ago and nothing between 60 and 40 minutes ago (Silux
    closed)."""
    now = time.time()
    store = HistoryStore(folder)
    for back in range(2 * 3600, 0, -5):
        if 40 * 60 <= back < 60 * 60:
            continue
        store.record(USAGE.key, USAGE.unit, 99.0 if back == 90 * 60 else 20.0 + back % 7,
                     now - back)
    store.close()


class _ViewTest(unittest.TestCase):
    """A big view of `_filled_store`, 900 × 500."""

    @classmethod
    def setUpClass(cls):
        cls.folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-history-view-"))
        _filled_store(cls.folder)

    def setUp(self):
        from silux.ui import theme
        from silux.ui.history_view import HistoryView

        self.app = qt.app()
        self.store = HistoryStore(self.folder)
        self.addCleanup(self.store.close)
        self.view = HistoryView(self.store, ChartHistory(), USAGE, "Uso", render.percent,
                                theme.palette_for(self.app, "dark"), 1.0)
        self.addCleanup(lambda: qt.close_and_delete(self.view))
        self.view.resize(900, 500)
        self.view.show()
        self.app.processEvents()

    def pill(self, key: str):
        return next(b for b in self.view._pills.buttons() if b.text() == _(key))


class TestTheBigView(_ViewTest):

    def marked(self) -> list[str]:
        return [b.text() for b in self.view._pills.buttons() if b.isChecked()]

    def test_a_pill_shows_its_stretch_following_now(self):
        self.pill("history.span.1h").click()
        self.app.processEvents()
        start, end = self.view.window_shown()
        self.assertAlmostEqual(end - start, 3600)
        self.assertTrue(self.view.following)
        self.assertEqual(self.marked(), [_("history.span.1h")])
        self.assertFalse(self.view.back.isVisible())
        self.assertTrue(self.view.plot._buckets)

    def test_the_long_pills_show_a_day_and_a_week(self):
        # Decided by the author: the minutes and the hours had no pill.
        for key, span in (("history.span.24h", 24 * 3600), ("history.span.7d", 7 * 24 * 3600)):
            self.pill(key).click()
            self.app.processEvents()
            start, end = self.view.window_shown()
            self.assertAlmostEqual(end - start, span)
            self.assertTrue(self.view.following)
            self.assertTrue(self.view.plot._buckets)

    def test_the_button_back_to_now_isnt_named_as_a_pill(self):
        # Away from now, «En vivo» was twice: the pill (a stretch) and the
        # button that goes back to now. They do different things.
        self.assertNotIn(self.view.back.text(), [_(key) for key in SPAN_KEYS.values()])

    def test_the_chosen_pill_is_coloured(self):
        """Asked by the author on 16 December: the stretch chosen reads at
        a glance, as the pills of Rendimiento and Estabilidad. They were
        tabs, the chosen one only in bold."""
        from silux.ui import theme
        from silux.ui.theme import stylesheet

        self.assertEqual({b.objectName() for b in self.view._pills.buttons()}, {"Pill"})
        palette = theme.palette_for(self.app, "dark")
        sheet = stylesheet(palette)
        checked = sheet.split("QPushButton#Pill:checked")[1].split("}")[0]
        self.assertIn(palette.accent_wash, checked)

    def test_the_pills_are_as_small_as_the_title(self):
        """Decided by the author on 16 December: beside the title the pills
        looked big; less tall, in the title's letter."""
        heading = self.view.header._title
        for pill in self.view._pills.buttons():
            with self.subTest(pill=pill.text()):
                self.assertEqual(pill.fontMetrics().height(), heading.fontMetrics().height())
                self.assertLessEqual(pill.height(), heading.sizeHint().height() + 6)

    def test_the_figures_drawn_are_the_scale_s_alone(self):
        """Decided by the author on 16 December: the lowest and the highest
        at the left went, as the line under the curve says them."""
        drawn = []
        formatter = self.view.plot._formatter
        self.view.plot._formatter = lambda value: drawn.append(value) or formatter(value)
        self.pill("history.span.4h").click()
        self.view.plot.grab()
        self.assertEqual(sorted(set(drawn)), list(self.view.plot._scale.marks))

    def test_a_scale_says_what_the_height_is(self):
        """A rise of 0.3 GHz looked like a huge peak with no scale to read
        it by: a few round values, with their lines."""
        from silux.ui.history_view import round_scale

        self.assertEqual(round_scale(3.65e9, 4.35e9, "Hz").marks,
                         (3.6e9, 3.8e9, 4.0e9, 4.2e9, 4.4e9))
        for low, high in ((0, 100), (19.4, 27.3), (3.6e9, 3.9e9), (-5, 5), (0.001, 0.004)):
            with self.subTest(low=low, high=high):
                scale = round_scale(low, high)
                self.assertTrue(3 <= len(scale.marks) <= 9, scale)
                self.assertTrue(scale.low < low and high < scale.high, scale)
                steps = {round(b - a, 9) for a, b in zip(scale.marks, scale.marks[1:])}
                self.assertEqual(len(steps), 1, scale)

    def test_the_curve_has_its_fill(self):
        """The soft fill under the curve the small charts have: the column
        under a point is tinted, not the background."""
        self.pill("history.span.4h").click()
        self.app.processEvents()
        plot = self.view.plot
        image = plot.grab().toImage()
        area = plot._area()
        low, high = plot._range()
        # Half an hour ago: 20-26 % on a scale up to 99.
        bucket = min(plot._buckets, key=lambda b: abs(b.at - (time.time() - 1800)))
        x = int(plot._x(bucket.at, area))
        line = area.bottom() - (bucket.mean - low) / (high - low) * area.height()
        background = image.pixelColor(x, int(area.top()) + 2)
        under = [image.pixelColor(x, row) for row in range(int(line) + 3, int(area.bottom()) - 2)]
        self.assertTrue(under)
        tinted = [c for c in under if c != background]
        self.assertGreater(len(tinted), len(under) * 0.8)

    def test_in_english_its_footer_says_average(self):
        # The author: «Mean» reads as a statistics term; the footer says
        # «Average», as the rest of the English text.
        from silux import i18n

        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language("en")
        self.assertIn("Average", _("history.stats"))
        self.assertNotIn("Mean", _("history.stats"))

    def test_it_says_the_minimum_mean_and_maximum_in_sight(self):
        self.pill("history.span.4h").click()
        self.app.processEvents()
        found = self.view.plot._buckets
        count = sum(b.n for b in found)
        self.assertEqual(self.view.stats.text(), _("history.stats").format(
            low=render.percent(min(b.low for b in found)),
            mean=render.percent(sum(b.mean * b.n for b in found) / count),
            high=render.percent(max(b.high for b in found))))

    def test_a_long_stretch_keeps_its_peak_and_its_gap(self):
        self.pill("history.span.4h").click()
        self.app.processEvents()
        self.assertEqual(max(b.high for b in self.view.plot._buckets), 99.0)
        runs = self.view.plot._runs
        self.assertGreaterEqual(len(runs), 2)
        start, _end = self.view.window_shown()
        # The line stops before the gap and starts after it, never across.
        # Reopened, the store has minutes for it: within two of the gap.
        gap_start, gap_end = time.time() - 60 * 60, time.time() - 40 * 60
        for before, after in zip(runs, runs[1:]):
            if before[-1].at < gap_start + 120 and after[0].at > gap_end - 120:
                break
        else:
            self.fail("no run ends at the gap")

    def test_its_edges_are_never_what_the_unit_cant_hold(self):
        # The first capture read «108.0 %» and «-7.7 %» at its edges: the
        # extremes with their room, not what was.
        self.pill("history.span.4h").click()
        self.app.processEvents()
        low, high = self.view.plot._range()
        self.assertGreaterEqual(low, 0.0)
        self.assertLessEqual(high, 100.0)
        self.assertEqual(self.view.plot._extremes(),
                         (min(b.low for b in self.view.plot._buckets),
                          max(b.high for b in self.view.plot._buckets)))

    def test_dragging_goes_back_and_now_comes_back_with_the_same_stretch(self):
        self.pill("history.span.30m").click()
        self.view._drag(-1800)
        self.app.processEvents()
        self.assertFalse(self.view.following)
        self.assertTrue(self.view.back.isVisible())
        # The pill is a stretch: dragging doesn't change it.
        self.assertEqual(self.marked(), [_("history.span.30m")])
        _start, end = self.view.window_shown()
        self.assertAlmostEqual(end, time.time() - 1800, delta=5)
        self.view.back.click()
        self.app.processEvents()
        self.assertTrue(self.view.following)
        self.assertFalse(self.view.back.isVisible())
        start, end = self.view.window_shown()
        self.assertAlmostEqual(end - start, 1800)
        self.assertEqual(self.marked(), [_("history.span.30m")])

    def test_the_wheel_zooms_around_the_pointer(self):
        self.pill("history.span.1h").click()
        start, end = self.view.window_shown()
        around = start + (end - start) / 2
        self.view._zoom(0.5, around)
        new_start, new_end = self.view.window_shown()
        self.assertAlmostEqual(new_end - new_start, 1800, delta=1)
        self.assertAlmostEqual((new_start + new_end) / 2, around, delta=2)
        self.assertFalse(any(b.isChecked() for b in self.view._pills.buttons()))


class TestWithTheMouse(_ViewTest):
    """The view as the mouse reaches it: through the dialog's own window, as
    a compositor sends it. Without a screen, a move sent to the plot lands
    on whichever window is under that point first, which was the main one
    behind the dialog: the first captures never showed the reading."""

    def setUp(self):
        super().setUp()
        # Following now, the curve slides every second: two grabs taken a
        # tick apart differ with or without a reading.
        self.view._timer.stop()
        # Qt drops a move to where the pointer already is: start each test
        # away from where the one before may have left it.
        QTest.mouseMove(self.view.windowHandle(), QPoint(1, 1))
        self.app.processEvents()

    def at(self, fraction: float) -> QPoint:
        plot = self.view.plot
        return plot.mapTo(self.view, QPoint(int(plot.width() * fraction), plot.height() // 2))

    def move_to(self, point: QPoint) -> None:
        QTest.mouseMove(self.view.windowHandle(), point)
        self.app.processEvents()

    def test_the_reading_says_the_nearest_point_when_and_its_band(self):
        self.pill("history.span.1h").click()
        self.app.processEvents()
        plot = self.view.plot
        before = plot.grab().toImage()
        self.move_to(self.at(0.8))
        # 80 % of the last hour: twelve minutes ago, where there are points.
        pointer = plot._time_at(int(plot.width() * 0.8))
        nearest = next(b for b in plot._buckets if b.at <= pointer < b.at + b.span)
        reading = plot.readout()
        self.assertIsNotNone(reading)
        self.assertTrue(reading.startswith(render.percent(nearest.mean)))
        self.assertIn(render.stretch(nearest.at, nearest.at + nearest.span), reading)
        if nearest.n > 1 and nearest.high > nearest.low:
            self.assertIn(render.between(render.percent(nearest.low),
                                         render.percent(nearest.high)), reading)
        self.assertNotEqual(plot.grab().toImage(), before)

    def test_the_reading_goes_above_the_curve(self):
        # It was a box over the top of the curve, hiding the peak under it.
        self.pill("history.span.1h").click()
        self.app.processEvents()
        self.move_to(self.at(0.8))
        plot = self.view.plot
        place = plot.readout_rect()
        self.assertIsNotNone(place)
        self.assertLessEqual(place.bottom(), plot._area().top())
        self.assertGreaterEqual(place.top(), 0)

    def test_over_a_gap_it_says_nothing(self):
        self.pill("history.span.1h").click()
        self.app.processEvents()
        plot = self.view.plot
        before = plot.grab().toImage()
        # A quarter of the last hour: 45 minutes ago, while Silux was closed.
        self.move_to(self.at(0.25))
        self.assertIsNone(plot.readout())
        self.assertEqual(plot.grab().toImage(), before)

    def test_it_goes_when_the_pointer_leaves_the_curve(self):
        self.pill("history.span.1h").click()
        self.app.processEvents()
        self.move_to(self.at(0.8))
        self.assertIsNotNone(self.view.plot.readout())
        self.move_to(self.view.stats.geometry().center())
        self.assertIsNone(self.view.plot.readout())

    def test_dragging_goes_back_in_time(self):
        self.pill("history.span.1h").click()
        self.app.processEvents()
        window = self.view.windowHandle()
        _start, end = self.view.window_shown()
        QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                         self.at(0.5))
        self.move_to(self.at(0.75))
        QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                           self.at(0.75))
        self.app.processEvents()
        # A quarter of the curve's width to the right would be a quarter of
        # the hour back; the scale's figures are at its right.
        self.assertFalse(self.view.following)
        _new_start, new_end = self.view.window_shown()
        plot = self.view.plot
        self.assertAlmostEqual(end - new_end, 900 * plot.width() / plot._area().width(), delta=30)

    def test_a_notch_of_the_wheel_zooms_in_where_the_pointer_is(self):
        self.pill("history.span.1h").click()
        self.app.processEvents()
        plot = self.view.plot
        point = QPointF(plot.width() * 0.5, plot.height() / 2)
        under = plot._time_at(point.x())
        QApplication.sendEvent(plot, QWheelEvent(
            point, plot.mapToGlobal(point), QPoint(), QPoint(0, 120), Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
        self.app.processEvents()
        start, end = self.view.window_shown()
        self.assertAlmostEqual(end - start, 3600 / 1.25, delta=1)
        # What was under the pointer stays under it.
        self.assertAlmostEqual(plot._time_at(point.x()), under, delta=5)


class TestUpToNow(unittest.TestCase):

    def test_the_line_reaches_now_before_its_batch_is_written(self):
        # With the batch every minute or every ten, the last points are only
        # in memory: «15 min» still ends at the last one taken.
        from silux.ui import theme
        from silux.ui.history_view import HistoryView

        app = qt.app()
        store = HistoryStore(pathlib.Path(tempfile.mkdtemp(prefix="silux-history-now-")))
        self.addCleanup(store.close)
        now = time.time()
        for back in range(300, 0, -1):
            store.record(USAGE.key, USAGE.unit, 20.0, now - back)
        view = HistoryView(store, ChartHistory(), USAGE, "Uso", render.percent,
                           theme.palette_for(app, "dark"), 1.0)
        self.addCleanup(lambda: qt.close_and_delete(view))
        next(b for b in view._pills.buttons() if b.text() == _("history.span.15m")).click()
        app.processEvents()
        last = view.plot._buckets[-1]
        self.assertGreaterEqual(last.at + last.span, now - 1)
        self.assertEqual(sum(b.n for b in view.plot._buckets), 300)


class TestALoneStretch(unittest.TestCase):

    def test_its_band_is_a_vertical_line(self):
        # «7 días» with ten minutes of data: one stretch, drawn as a dot,
        # while the edges said 2.7 % and 40.2 %. Its band goes up and down.
        from silux.history_store import Bucket
        from silux.ui import theme
        from silux.ui.history_view import HistoryPlot

        app = qt.app()
        plot = HistoryPlot(theme.palette_for(app, "dark"), render.percent, (0.0, 100.0))
        self.addCleanup(lambda: qt.close_and_delete(plot))
        plot.resize(600, 300)
        plot.show()
        now = time.time()

        def grab(n: int):
            plot.set_data([[Bucket(now - 300, 10.0, 50.0, 90.0, n)]], now - 600, now)
            app.processEvents()
            return plot.grab().toImage()

        lone, banded = grab(1), grab(5)
        area = plot._area()
        low, high = plot._range()
        x = round(plot._x(now - 300, area))
        y = round(area.bottom() - (80.0 - low) / (high - low) * area.height())
        self.assertNotEqual(lone.pixel(x, y), banded.pixel(x, y))

    def test_its_line_stands_out_more_than_a_band(self):
        # The author, on the capture of «7 días»: the line was hard to see.
        # A band fills an area, so it can be faint; a line a few pixels wide
        # with the same tint is barely there.
        from PySide6.QtGui import QColor

        from silux.history_store import Bucket
        from silux.ui import theme
        from silux.ui.history_view import HistoryPlot

        app = qt.app()
        plot = HistoryPlot(theme.palette_for(app, "dark"), render.percent, (0.0, 100.0))
        self.addCleanup(lambda: qt.close_and_delete(plot))
        plot.resize(600, 300)
        plot.show()
        now = time.time()

        def tint(buckets: list, n: int) -> int:
            """How far the band moves the pixel at 80 %, over its middle,
            from what is there with no band."""
            def grab(points: int):
                plot.set_data([[Bucket(at, 10.0, 50.0, 90.0, points) for at in buckets]],
                              now - 600, now)
                app.processEvents()
                return plot.grab().toImage()
            bare, banded = grab(1), grab(n)
            area = plot._area()
            low, high = plot._range()
            x = round(plot._x(sum(buckets) / len(buckets), area))
            y = round(area.bottom() - (80.0 - low) / (high - low) * area.height())
            one, other = QColor(bare.pixel(x, y)), QColor(banded.pixel(x, y))
            return (abs(one.red() - other.red()) + abs(one.green() - other.green())
                    + abs(one.blue() - other.blue()))

        line = tint([now - 300], 5)
        band = tint([now - 400, now - 200], 5)
        self.assertGreater(band, 0)
        self.assertGreater(line, band * 1.5)


class TestTheFlowLayout(unittest.TestCase):
    """`widgets.FlowLayout`: one line while it fits, as many as the width
    asks when it doesn't, and as tall as that comes."""

    def test_one_line_when_it_fits_more_when_not(self):
        from PySide6.QtWidgets import QPushButton, QWidget

        from silux.ui.widgets import FlowLayout

        qt.app()
        box = QWidget()
        self.addCleanup(lambda: qt.close_and_delete(box))
        flow = FlowLayout(box)
        flow.setContentsMargins(0, 0, 0, 0)
        buttons = [QPushButton(f"Pill {n}") for n in range(6)]
        for button in buttons:
            flow.addWidget(button)
        one_line = flow.sizeHint().width()
        widest = max(b.sizeHint().width() for b in buttons)
        self.assertEqual(flow.minimumSize().width(), widest)
        self.assertGreater(flow.heightForWidth(widest), flow.heightForWidth(one_line))
        for width, lines in ((one_line, 1), (widest, len(buttons))):
            box.resize(width, flow.heightForWidth(width))
            flow.setGeometry(box.rect())
            self.assertEqual(len({b.y() for b in buttons}), lines, width)
            self.assertTrue(all(b.geometry().right() < width for b in buttons))


class TestThePillsInANarrowWindow(unittest.TestCase):
    """The title, the pills and «Ahora», in a window at the narrowest it
    allows, in every density and with the largest font: none on another,
    none narrower than its text, none out of the view, and the view no
    wider than the window. With little room the pills go to a line under
    the title (the author, 13 December 2026); with room, beside it."""

    def setUp(self):
        from PySide6.QtGui import QPalette

        from silux.ui import theme

        self.app = qt.app()
        saved = (theme.METRICS, self.app.styleSheet(), QPalette(self.app.palette()),
                 self.app.style().name())

        def restore():
            theme.METRICS = saved[0]
            self.app.setStyle(saved[3])
            self.app.setPalette(saved[2])
            self.app.setStyleSheet(saved[1])

        self.addCleanup(restore)
        self.store = HistoryStore(pathlib.Path(tempfile.mkdtemp(prefix="silux-history-pills-")))
        self.addCleanup(self.store.close)

    def view_at(self, density: str, scale: str, width: Optional[int] = None):
        from PySide6.QtWidgets import QWidget

        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.history_view import HistoryView

        metrics = theme.set_density(density, scale)
        prefs = Preferences(density=density, font_scale=scale).normalized()
        theme.apply(self.app, prefs.theme, prefs.density, prefs.font_scale)
        parent = QWidget()
        self.addCleanup(lambda: qt.close_and_delete(parent))
        parent.resize(width or metrics.min_window_w, metrics.min_window_h)
        self.parent = parent
        view = HistoryView(self.store, ChartHistory(), USAGE, "Uso", render.percent,
                           theme.palette_for(self.app, "dark"), 1.0, parent=parent)
        view.show()
        view._drag(-600)            # away from now, «Ahora» shows: the widest the row gets
        for _turn in range(3):
            self.app.processEvents()
        self.assertTrue(view.back.isVisible())
        return view

    @staticmethod
    def places(view) -> dict:
        """The title, the pills and «Ahora», each by its text, where it is
        in the view."""
        from PySide6.QtCore import QRect
        from PySide6.QtWidgets import QLabel, QPushButton

        return {w.text(): QRect(w.mapTo(view, QPoint(0, 0)), w.size())
                for w in (*view.findChildren(QPushButton), *view.findChildren(QLabel))
                if w.isVisibleTo(view) and w.mapTo(view, QPoint(0, 0)).y() < view.plot.y()}

    @classmethod
    def faults(cls, view) -> list[str]:
        """What is wrong in the lines above the curve."""
        from PySide6.QtWidgets import QPushButton

        places = cls.places(view)
        found = [f"«{b.text()}» narrower than its text" for b in view.findChildren(QPushButton)
                 if b.isVisibleTo(view) and b.width() < b.sizeHint().width()]
        texts = sorted(places)
        found += [f"«{a}» over «{b}»" for i, a in enumerate(texts) for b in texts[i + 1:]
                  if places[a].intersects(places[b])]
        found += [f"«{t}» out of the view" for t, rect in places.items()
                  if rect.left() < 0 or rect.right() >= view.width()
                  or rect.bottom() >= view.plot.y()]
        return found

    def test_now_comes_and_goes_and_nothing_moves(self):
        """It was 33 px beside pills of 25, and hidden it left no room: the
        chart went down 8 px as it came, and 10 on two lines (the author,
        December 2026)."""
        lines = set()
        for scale, width in (("normal", 1300), ("normal", None), ("máximo", 1300), ("máximo", None)):
            with self.subTest(scale=scale, width=width):
                view = self.view_at("normal", scale, width)
                pill = view._pills.buttons()[0]
                lines.add(view.header.one_line)
                self.assertEqual(view.back.height(), pill.height())
                self.assertGreaterEqual(view.back.height(), view.back.fontMetrics().height())
                away = {text: rect for text, rect in self.places(view).items()
                        if text != view.back.text()}
                chart = view.plot.geometry()
                view.back.click()
                self.app.processEvents()
                self.assertFalse(view.back.isVisible())
                self.assertEqual((self.places(view), view.plot.geometry()), (away, chart))
                view._drag(-600)
                self.app.processEvents()
                self.assertEqual(view.plot.geometry(), chart)
                if view.header.one_line:
                    self.assertEqual(view.back.y() + view.back.height() / 2,
                                     pill.mapTo(view.header, QPoint(0, 0)).y() + pill.height() / 2)
        self.assertEqual(lines, {True, False})

    def test_nothing_overlaps_is_cut_or_leaves_the_window(self):
        for density in ("normal", "compact", "spacious"):
            for scale in ("normal", "máximo"):
                with self.subTest(density=density, scale=scale):
                    view = self.view_at(density, scale)
                    self.assertEqual(self.faults(view), [])
                    self.assertLessEqual(view.width(), self.parent.width())

    def test_with_little_room_the_pills_go_under_the_title(self):
        view = self.view_at("compact", "normal")
        places = self.places(view)
        title = places["Uso"]
        for key in SPAN_KEYS.values():
            self.assertGreater(places[_(key)].top(), title.bottom(), _(key))

    def test_with_room_they_stay_beside_it(self):
        view = self.view_at("normal", "normal", width=1600)
        places = self.places(view)
        title = places["Uso"]
        for key in SPAN_KEYS.values():
            self.assertLess(places[_(key)].top(), title.bottom(), _(key))

    def test_the_check_sees_a_cut(self):
        # Narrower than its widest pill: nothing can fit, and it must say so.
        view = self.view_at("compact", "normal")
        view.setFixedWidth(40)
        for _turn in range(3):
            self.app.processEvents()
        self.assertTrue(self.faults(view))


class TestTheTimeMarks(unittest.TestCase):
    """The time under the curve, on round times of the clock (the author,
    13 December 2026): 15 min by five minutes, 1 h by quarters, 4 h by
    hours, and seconds only in «En vivo»."""

    END = datetime.datetime(2026, 12, 13, 21, 34, 30).timestamp()

    def marks(self, span: float) -> list[str]:
        return [text for _at, text in time_marks(self.END - span, self.END)]

    def test_15_minutes_by_five(self):
        self.assertEqual(self.marks(15 * 60), ["21:20", "21:25", "21:30"])

    def test_an_hour_by_quarters(self):
        self.assertEqual(self.marks(3600), ["20:45", "21:00", "21:15", "21:30"])

    def test_4_hours_by_hours(self):
        self.assertEqual(self.marks(4 * 3600), ["18:00", "19:00", "20:00", "21:00"])

    def test_a_day_on_round_hours(self):
        found = time_marks(self.END - 24 * 3600, self.END)
        self.assertLessEqual(len(found), 8)
        self.assertTrue(all(datetime.datetime.fromtimestamp(at).minute == 0
                            and datetime.datetime.fromtimestamp(at).hour % 3 == 0
                            for at, _text in found))

    def test_a_week_by_days(self):
        found = time_marks(self.END - 7 * 24 * 3600, self.END)
        self.assertEqual(len(found), 7)
        self.assertTrue(all(datetime.datetime.fromtimestamp(at).hour == 0 for at, _text in found))
        self.assertEqual(found[-1][1], render.time_mark(found[-1][0], 24 * 3600))

    def test_a_week_in_a_narrow_view_by_two_days(self):
        # 400 px have room for four marks: days are seven, and the next step
        # was a week, a single mark under the whole curve.
        found = time_marks(self.END - 7 * 24 * 3600, self.END, most=4)
        self.assertGreaterEqual(len(found), 3)
        self.assertTrue(all(datetime.datetime.fromtimestamp(at).hour == 0 for at, _text in found))
        self.assertEqual({b - a for (a, _x), (b, _y) in zip(found, found[1:])}, {2 * 24 * 3600})

    def test_a_week_names_the_month_in_english(self):
        # «07/12» is the 7th of December or the 12th of July, depending on
        # who reads it (the author): in English, «7 Dec».
        from silux import i18n

        before = i18n.current()
        self.addCleanup(i18n.set_language, before)
        i18n.set_language("en")
        self.assertEqual(self.marks(7 * 24 * 3600)[-1], "13 Dec")
        i18n.set_language("es")
        self.assertEqual(self.marks(7 * 24 * 3600)[-1], "13/12")

    def test_seconds_only_in_live(self):
        live = self.marks(90)
        self.assertEqual(live[0], "21:33:00")
        self.assertTrue(all(text.count(":") == 2 for text in live))
        self.assertTrue(all(text.count(":") == 1 for text in self.marks(15 * 60)))

    def test_every_mark_is_in_sight(self):
        for span in (90, 900, 1800, 3600, 4 * 3600, 24 * 3600, 7 * 24 * 3600):
            for at, _text in time_marks(self.END - span, self.END):
                self.assertTrue(self.END - span <= at <= self.END)


class TestTheReadingsWords(unittest.TestCase):
    """«45.2 % · 21:28:03 · entre 44.3 y 46.2 %»: the band with its unit
    said once (the author, 13 December 2026)."""

    def test_one_unit_is_said_once(self):
        self.assertEqual(render.between("44.3 %", "46.2 %"),
                         _("history.band").format(low="44.3", high="46.2 %"))
        self.assertEqual(render.between("3.41 GHz", "4.57 GHz"),
                         _("history.band").format(low="3.41", high="4.57 GHz"))

    def test_two_units_stay_whole(self):
        self.assertEqual(render.between("850 MHz", "1.2 GHz"),
                         _("history.band").format(low="850 MHz", high="1.2 GHz"))

    def test_in_spanish_it_reads_entre(self):
        from silux import i18n

        before = i18n.current()
        i18n.set_language("es")
        try:
            self.assertEqual(render.between("44.3 %", "46.2 %"), "entre 44.3 y 46.2 %")
        finally:
            i18n.set_language(before)


class TestAClickOnAChart(unittest.TestCase):

    def test_it_opens_big_where_there_is_a_history(self):
        folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-history-click-"))
        app = qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            window.select_section("CPU")
            app.processEvents()
            chart = window.cpu_page.live.tile_usage.chart
            QTest.mouseClick(chart, Qt.MouseButton.LeftButton)
            self.assertIsNone(getattr(window, "_history_view", None))
            window.keep_history(HistoryStore(folder))
            QTest.mouseClick(chart, Qt.MouseButton.LeftButton)
            app.processEvents()
            view = window._history_view
            self.assertEqual(view._series, USAGE)
            self.assertEqual(view.windowTitle(), _("history.view.title").format(
                device=_("history.device.cpu"), measure=chart.title()))
            self.assertTrue(chart.title())
            view.close()

    def test_a_chart_open_already_comes_to_the_front(self):
        """Asked by the author on 16 December: the same chart opened twice
        gave two views. Another chart's still opens beside it."""
        from silux.ui.history_view import HistoryView

        folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-history-once-"))
        app = qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            window.select_section("CPU")
            app.processEvents()
            window.keep_history(HistoryStore(folder))
            usage = window.cpu_page.live.tile_usage.chart
            clock = window.cpu_page.live.tile_freq.chart

            def views():
                return [v for v in window.findChildren(HistoryView) if v.isVisible()]

            window.open_history(usage)
            first = window._history_view
            window.open_history(usage)
            app.processEvents()
            self.assertEqual(views(), [first])
            self.assertIs(window._history_view, first)
            window.open_history(clock)
            app.processEvents()
            self.assertEqual(len(views()), 2)
            # Closed, it opens anew.
            first.close()
            app.processEvents()
            window.open_history(usage)
            app.processEvents()
            self.assertEqual(len(views()), 2)
            for view in views():
                view.close()


class TestASmallChartSaysItOpens(unittest.TestCase):
    """Asked by the author on 16 December, after trying it: nothing said a
    click opened a chart big, and only the thin strip of the curve did."""

    def test_the_hand_the_mark_the_tip_and_the_whole_card(self):
        from PySide6.QtWidgets import QLabel

        folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-history-opens-"))
        _filled_store(folder)
        app = qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            window.select_section("CPU")
            app.processEvents()
            tile = window.cpu_page.live.tile_freq
            chart = tile.chart
            mark = chart._mark
            # Without a history on disk a click opens nothing, and nothing
            # says it does.
            QApplication.sendEvent(tile, QEvent(QEvent.Type.Enter))
            self.assertFalse(mark.isVisible())
            QApplication.sendEvent(tile, QEvent(QEvent.Type.Leave))
            window.keep_history(HistoryStore(folder))
            # Only with the pointer over the card.
            self.assertFalse(mark.isVisible())
            QApplication.sendEvent(tile, QEvent(QEvent.Type.Enter))
            self.assertTrue(mark.isVisible())
            self._the_mark_is_at_the_corner(tile, mark, chart)
            self.assertEqual(tile.cursor().shape(), Qt.CursorShape.PointingHandCursor)
            self.assertEqual(chart.cursor().shape(), Qt.CursorShape.PointingHandCursor)
            self.assertEqual(chart.toolTip(), _("history.chart.tip"))
            # Its caption, far from the curve, opens it as well.
            caption = next(label for label in tile.findChildren(QLabel)
                           if label.text() == _("gpu.tile.clock"))
            QTest.mouseClick(caption, Qt.MouseButton.LeftButton)
            app.processEvents()
            view = window._history_view
            self.assertIsNotNone(view)
            # And says what the chart is of: seen apart from its page.
            self.assertEqual(view.windowTitle(), _("history.view.title").format(
                device=_("history.device.cpu"), measure=_("gpu.tile.clock")))
            view.close()
            QApplication.sendEvent(tile, QEvent(QEvent.Type.Leave))
            self.assertFalse(mark.isVisible())

    def _the_mark_is_at_the_corner(self, card, mark, chart):
        """Asked by the author on 16 December: on the chart it covered the
        end of the curve, what is happening now. At the card's top right,
        level with its big figure, and off the curve."""
        where = _in(card, mark)
        figure = _in(card, card.value)
        self.assertLessEqual(abs(where.center().y() - figure.center().y()), 1)
        right = card.width() - card.layout().contentsMargins().right()
        self.assertEqual(where.right() + 1, right)
        self.assertFalse(where.intersects(_in(card, chart)))

    def test_home_puts_it_level_with_the_title(self):
        folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-history-home-mark-"))
        app = qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            window.select_section(_("nav.home"))
            app.processEvents()
            window.keep_history(HistoryStore(folder))
            card = next(c for c in window.home_page.findChildren(QWidget)
                        if getattr(c, "grafica", None) is not None
                        and c.grafica.series is not None)
            QApplication.sendEvent(card, QEvent(QEvent.Type.Enter))
            mark = card.grafica._mark
            self.assertTrue(mark.isVisible())
            where = _in(card, mark)
            title = _in(card, card._title_label)
            self.assertLessEqual(abs(where.center().y() - title.center().y()), 1)
            self.assertFalse(where.intersects(_in(card, card.grafica)))
            QApplication.sendEvent(card, QEvent(QEvent.Type.Leave))
            self.assertFalse(mark.isVisible())

    def test_home_says_what_a_click_does(self):
        """«Ir a CPU» over a card whose click opened the history."""
        folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-history-home-tip-"))
        app = qt.app()

        def tip(card):
            QApplication.sendEvent(card, QEvent(QEvent.Type.Enter))
            QApplication.sendEvent(card, QEvent(QEvent.Type.Leave))
            return card.toolTip()

        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            home = window.home_page
            cards = {"nav.cpu": home.cpu, "nav.graphics": home.gpu, "nav.memory": home.memoria,
                     "nav.storage": home.discos, "nav.network": home.red}
            goes = {key: _("home.goto").format(seccion=_(key)) for key in cards}
            self.assertEqual({key: tip(card) for key, card in cards.items()}, goes)
            window.keep_history(HistoryStore(folder))
            said = {key: tip(card) for key, card in cards.items()}
            opens = _("history.chart.tip")
            # Memory has a bar, not a curve: it does go to its section.
            self.assertEqual(said, dict.fromkeys(goes, opens) | {"nav.memory": goes["nav.memory"]})
            for key, card in cards.items():
                with self.subTest(card=key):
                    window.select_section("nav.home")
                    app.processEvents()
                    window._history_view = None
                    QApplication.sendEvent(card, QEvent(QEvent.Type.Enter))
                    QTest.mouseClick(card._title_label, Qt.MouseButton.LeftButton)
                    QApplication.sendEvent(card, QEvent(QEvent.Type.Leave))
                    view = window._history_view
                    self.assertEqual(view is not None, said[key] == opens)
                    if view is not None:
                        view.close()
            # Turned off in Settings with the window open.
            window._turn_history(False)
            self.assertEqual({key: tip(card) for key, card in cards.items()}, goes)

    def test_a_title_names_the_device_once(self):
        from types import SimpleNamespace

        from silux.ui.history_view import device_name, view_title

        snapshot = SimpleNamespace(gpus=(), disks=(
            SimpleNamespace(name="nvme0n1", display_name="WD_BLACK SN850X"),))
        self.assertEqual(view_title(_("gpu.tile.clock"), device_name("cpu/clock", None)),
                         _("history.view.title").format(device=_("history.device.cpu"),
                                                        measure=_("gpu.tile.clock")))
        self.assertEqual(device_name("disk:nvme0n1/read", snapshot), "WD_BLACK SN850X")
        self.assertEqual(device_name("disk:sdb/read", snapshot),
                         _("history.device.disk").format(name="sdb"))
        # Home's cards are named for the device already, and its
        # temperature's title says what it is.
        self.assertEqual(view_title(_("history.device.cpu"), _("history.device.cpu")),
                         _("history.device.cpu"))
        self.assertEqual(view_title("Temperatura", device_name("temp/cpu", None)), "Temperatura")


class TestTheWheelOnASmallChart(unittest.TestCase):
    """Decided by the author on 13 December: the wheel over a small chart
    goes from live to 5, 15 and 30 minutes of the history on disk, each
    point the mean of its stretch and the peak marked with the highest
    sample; with the pointer away, live again."""

    def wheel(self, chart, down: bool = True):
        event = QWheelEvent(QPointF(10, 10), chart.mapToGlobal(QPointF(10, 10)), QPoint(0, 0),
                            QPoint(0, -120 if down else 120), Qt.MouseButton.NoButton,
                            Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(chart, event)
        return event.isAccepted()

    def test_its_stretches_and_back_to_live(self):
        folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-history-wheel-"))
        _filled_store(folder)
        app = qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            window.select_section("CPU")
            app.processEvents()
            chart = window.cpu_page.live.tile_usage.chart
            # Without a history on disk, the wheel is the page's.
            self.assertFalse(self.wheel(chart))
            store = HistoryStore(folder)
            window.keep_history(store)
            for span in (300, 900, 1800):
                self.assertTrue(self.wheel(chart))
                self.assertEqual(chart.span_s, span)
            # Past the longest it stays there, and the wheel with it.
            self.assertTrue(self.wheel(chart))
            self.assertEqual(chart.span_s, 1800)
            # Half an hour back: the stretch's means, the last run without a
            # gap (nothing between 60 and 40 minutes ago), never over 90.
            self.assertTrue(1 < chart.points <= chart.capacity)
            self.assertTrue(all(19.0 <= value <= 27.0 for value in chart._values))
            self.assertTrue(self.wheel(chart, down=False))
            self.assertEqual(chart.span_s, 900)
            QApplication.sendEvent(chart, QEvent(QEvent.Type.Leave))
            self.assertIsNone(chart.span_s)

    def _a_page_that_scrolls(self):
        """CPU in a low window, with a history on disk; the page, its bar and
        one of its charts, in sight."""
        folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-history-wheel-page-"))
        _filled_store(folder)
        ventana = pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d"))
        window = ventana.__enter__()
        self.addCleanup(ventana.__exit__, None, None, None)
        window.resize(1000, 500)
        window.select_section("CPU")
        window.keep_history(HistoryStore(folder))
        for _turn in range(5):
            qt.app().processEvents()
        page = window.cpu_page
        bar = page.verticalScrollBar()
        self.assertGreater(bar.maximum(), 100)
        return window, page, bar, window.cpu_page.live.tile_usage.chart

    def _notch(self, window, widget, down: bool = True) -> None:
        """One, as the system gives it: to whatever is under the pointer."""
        at = widget.mapTo(window, widget.rect().center())
        QTest.wheelEvent(window.windowHandle(), QPointF(at), QPoint(0, -120 if down else 120))
        qt.app().processEvents()

    def test_back_in_time_the_wheel_never_moves_the_page(self):
        window, _page, bar, chart = self._a_page_that_scrolls()
        for span in (300, 900, 1800, 1800, 1800, 1800):
            self._notch(window, chart)
            self.assertEqual((chart.span_s, bar.value()), (span, 0))
        # Back to live, and live the page's again.
        bar.setValue(60)
        for span in (900, 300, None):
            self._notch(window, chart, down=False)
            self.assertEqual((chart.span_s, bar.value()), (span, 60))
        self._notch(window, chart, down=False)
        self.assertIsNone(chart.span_s)
        self.assertLess(bar.value(), 60)

    def test_a_wheel_that_moves_nothing_up_or_down_changes_no_stretch(self):
        """Sideways, or a touchpad's gesture as it begins and ends: it was
        taken for one notch down, and the chart left live."""
        window, _page, bar, chart = self._a_page_that_scrolls()

        def still(sideways: int, phase) -> None:
            at = QPointF(chart.mapTo(window, chart.rect().center()))
            QTest.wheelEvent(window.windowHandle(), at, QPoint(sideways, 0), QPoint(0, 0),
                             Qt.KeyboardModifier.NoModifier, phase)
            qt.app().processEvents()

        def every_one() -> None:
            still(120, Qt.ScrollPhase.NoScrollPhase)
            still(-120, Qt.ScrollPhase.NoScrollPhase)
            still(0, Qt.ScrollPhase.ScrollBegin)
            still(0, Qt.ScrollPhase.ScrollEnd)

        def kept() -> bool:
            event = QWheelEvent(QPointF(10, 10), chart.mapToGlobal(QPointF(10, 10)), QPoint(0, 0),
                                QPoint(120, 0), Qt.MouseButton.NoButton,
                                Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
            chart.wheelEvent(event)
            return event.isAccepted()

        every_one()
        self.assertEqual((chart.span_s, bar.value()), (None, 0))
        self.assertFalse(kept())                         # live, the page's
        self._notch(window, chart)
        every_one()
        self.assertEqual((chart.span_s, bar.value()), (300, 0))
        self.assertTrue(kept())                          # back in time, the chart's

    def test_a_page_on_its_way_goes_on_over_a_live_chart(self):
        """With the wheel held at the longest stretch, scrolling down the page
        would have ended at the first chart that came under the pointer."""
        window, page, bar, chart = self._a_page_that_scrolls()
        clock = [100.0]
        with mock.patch.object(widgets.time, "monotonic", lambda: clock[0]):
            page._scrolled_at = clock[0]                 # a notch over the page
            for _n in range(3):
                clock[0] += 0.1
                before = bar.value()
                self.assertFalse(self.wheel(chart))
                page.wheelEvent(self._event(page))       # what it leaves reaches the page
                self.assertGreater(bar.value(), before)
                self.assertIsNone(chart.span_s)
            # Stopped over it, the wheel is the chart's, as always.
            clock[0] += 1.0
            self.assertTrue(self.wheel(chart))
            self.assertEqual(chart.span_s, 300)

    def test_a_page_with_nowhere_to_go_takes_no_wheel_from_it(self):
        _window, page, bar, chart = self._a_page_that_scrolls()
        bar.setValue(bar.maximum())
        page.wheelEvent(self._event(page))
        self.assertFalse(page.on_its_way())
        self.assertTrue(self.wheel(chart))

    @staticmethod
    def _event(widget, down: bool = True):
        return QWheelEvent(QPointF(10, 10), widget.mapToGlobal(QPointF(10, 10)), QPoint(0, 0),
                           QPoint(0, -120 if down else 120), Qt.MouseButton.NoButton,
                           Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)

    def test_its_peak_is_the_highest_sample(self):
        folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-history-wheel-peak-"))
        now = time.time()
        store = HistoryStore(folder)
        # Five minutes at 20 %, with one second at 95 % two minutes ago:
        # the means hide it, the mark doesn't.
        for back in range(300, 0, -1):
            store.record(USAGE.key, USAGE.unit, 95.0 if back == 120 else 20.0, now - back)
        store.close()
        app = qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            window.select_section("CPU")
            app.processEvents()
            chart = window.cpu_page.live.tile_usage.chart
            window.keep_history(HistoryStore(folder))
            self.assertTrue(self.wheel(chart))
            self.assertLess(max(chart._values), 95.0)
            index, value = chart._span_peak
            self.assertEqual(value, 95.0)
            self.assertEqual(chart._indice_del_pico(), index)


if __name__ == "__main__":
    unittest.main()
