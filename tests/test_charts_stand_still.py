"""The big charts' past stands still, and what isn't known is said.

Asked by the author: the stretches fixed to the clock, so that only the last
one changes; and the mean as a line and a band from the minimum to the
maximum.
"""

import os
import pathlib
import tempfile
import time
import unittest
from unittest import mock

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication

from silux import render
from silux.charts import ChartHistory, Series
from silux.history_store import (
    FILE_TIERS,
    WIDTHS,
    HistoryStore,
    fixed_width,
    runs,
    silence_allowed,
)
from silux.i18n import _
from silux.ui.history_view import SPANS
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

# Not on a round time: a view opens whenever.
NOW = 1_800_000_000.0 + 7 * 3600 + 23 * 60 + 41.3
USAGE = Series("cpu/usage", "%")
MINUTE, HOUR, DAY = 60, 3600, 24 * 3600


class Clock:
    def __init__(self, now: float = NOW) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


class ClockedTest(unittest.TestCase):
    """A store in a folder of its own, on a clock the test moves."""

    def setUp(self):
        self.folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-still-"))
        self.clock = Clock()

    def store(self) -> HistoryStore:
        store = HistoryStore(self.folder, clock=self.clock)
        self.addCleanup(store.close)
        return store

    def fill(self, store: HistoryStore, series: Series, back_from: float, back_to: float,
             value=lambda back: 50.0, every: float = 1.0) -> None:
        """`value` each `every` seconds from `back_from` to `back_to` seconds
        before now, written as the program does: a batch every five minutes."""
        back = back_from
        last = None
        while back > back_to:
            self.clock.now = NOW - back
            store.record(series.key, series.unit, value(back), NOW - back)
            if last is None or last - back >= 300:
                self.assertTrue(store.flush_now())
                last = back
            back -= every
        self.clock.now = NOW


class TestFixedWidths(unittest.TestCase):

    def test_they_divide_the_day_the_hour_and_the_minute(self):
        """So a minute or an hour kept falls whole in one stretch."""
        for width in WIDTHS:
            with self.subTest(width=width):
                self.assertEqual(DAY % width, 0)
                self.assertEqual((width if width >= HOUR else HOUR) % min(width, HOUR), 0)
                self.assertEqual((width if width >= MINUTE else MINUTE) % min(width, MINUTE), 0)

    def test_a_width_holds_whole_points_of_its_tier(self):
        for tier in FILE_TIERS:
            for least in (0.2, 1, 45, 61, 1344, 3599, 5000, 40 * 3600, 36 * DAY):
                with self.subTest(tier=tier.table, least=least):
                    width = fixed_width(least, tier.step)
                    self.assertGreaterEqual(width, least * 0.999)
                    self.assertEqual(width % tier.step, 0)

    def test_the_clock_s_noise_doesnt_change_it(self):
        """A span worked out from two clock readings is a hair off: 4 s
        became 5 every other refresh."""
        self.assertEqual({fixed_width(least, 1) for least in (3.9999998, 4.0, 4.0000002)}, {4})


class TestOnlyTheLastStretchChanges(ClockedTest):

    def test_in_every_pill(self):
        """Between two refreshes the view slides, and every stretch but the
        last is the one it was, to the last digit."""
        store = self.store()
        self.fill(store, USAGE, 8 * DAY, 5 * HOUR, lambda back: 20 + back * 7 % 31, every=30)
        self.fill(store, USAGE, 5 * HOUR, 0, lambda back: 20 + int(back) * 7 % 31)
        for span in (span or 91 for span in SPANS):
            seen = None
            for later in (0, 1, 2, 7, 60):
                now = NOW + later
                read = store.read(USAGE.key, USAGE.unit, now - span, now, 450)
                past = {bucket.at: bucket for bucket in read.buckets[:-1]}
                self.assertGreater(len(past), 25)
                self.assertTrue(all(bucket.at % read.width == 0 for bucket in read.buckets))
                if seen is not None:
                    both = seen.keys() & past.keys()
                    with self.subTest(span=span, later=later):
                        self.assertGreater(len(both), len(past) / 3)
                        self.assertEqual({at: seen[at] for at in both},
                                         {at: past[at] for at in both})
                seen = past

    def test_a_peak_of_a_second_is_in_every_view(self):
        store = self.store()
        self.fill(store, USAGE, 20 * MINUTE, 0, lambda back: 97.0 if back == 300 else 5.0)
        for span in (15 * MINUTE, HOUR, 4 * HOUR, DAY, 7 * DAY):
            with self.subTest(span=span):
                read = store.read(USAGE.key, USAGE.unit, NOW - span, NOW, 450)
                self.assertAlmostEqual(max(bucket.high for bucket in read.buckets), 97.0)


class TestWhatIsAGap(ClockedTest):

    def lines(self, store: HistoryStore, span: float, interval_s: float = 1.0) -> list[list]:
        read = store.read(USAGE.key, USAGE.unit, NOW - span, NOW, 450)
        return runs(read.buckets, silence_allowed(read.buckets, interval_s))

    def test_minutes_and_then_seconds_are_one_line(self):
        """Silux closed and opened at once: minutes before, seconds after."""
        first = HistoryStore(self.folder, clock=self.clock)
        self.fill(first, USAGE, 20 * MINUTE, 5 * MINUTE + NOW % 60)
        first.close()
        store = self.store()
        self.fill(store, USAGE, 5 * MINUTE + NOW % 60, 0)
        [line] = self.lines(store, 15 * MINUTE)
        self.assertEqual({bucket.span for bucket in line}, {60, 2})

    def test_a_gap_among_the_seconds_isnt_hidden_by_the_minutes_before(self):
        """With minutes in the view, a gap was only one past two and a half
        of them: a suspension of two minutes was joined by a line."""
        first = HistoryStore(self.folder, clock=self.clock)
        self.fill(first, USAGE, 20 * MINUTE, 10 * MINUTE + NOW % 60)
        first.close()
        store = self.store()
        self.fill(store, USAGE, 10 * MINUTE + NOW % 60, 5 * MINUTE)
        self.fill(store, USAGE, 3 * MINUTE, 0)
        lines = self.lines(store, 15 * MINUTE)
        self.assertEqual(len(lines), 2)
        before, after = lines[0][-1], lines[1][0]
        self.assertAlmostEqual(after.at - before.at - before.span, 2 * MINUTE, delta=4)

    def test_a_lone_sample_between_two_gaps_is_its_own_line(self):
        store = self.store()
        self.fill(store, USAGE, 20 * MINUTE, 15 * MINUTE)
        store.record(USAGE.key, USAGE.unit, 80.0, NOW - 10 * MINUTE)
        self.fill(store, USAGE, 5 * MINUTE, 0)
        lines = self.lines(store, 30 * MINUTE)
        self.assertEqual([len(line) == 1 for line in lines], [False, True, False])

    def test_sampling_slower_is_not_a_gap(self):
        """Every ten seconds, the slowest in Settings; and kept like that,
        seen after going back to every second."""
        store = self.store()
        self.fill(store, USAGE, 10 * MINUTE, 0, every=10)
        for interval_s in (10.0, 1.0):
            for span in (91, 15 * MINUTE, 30 * MINUTE):
                with self.subTest(interval_s=interval_s, span=span):
                    self.assertEqual(len(self.lines(store, span, interval_s)), 1)

    def test_a_clock_set_ahead_is_a_gap_and_set_back_makes_no_future(self):
        store = self.store()
        self.fill(store, USAGE, 2 * HOUR, HOUR)
        self.fill(store, USAGE, 5 * MINUTE, 0)
        self.assertEqual(len(self.lines(store, 4 * HOUR)), 2)
        # Set back five minutes: what was ahead isn't seen until its time.
        read = store.read(USAGE.key, USAGE.unit, NOW - 35 * MINUTE, NOW - 5 * MINUTE, 450)
        self.assertTrue(all(bucket.at < NOW - 5 * MINUTE for bucket in read.buckets))

    def test_the_hour_the_clocks_change_is_like_any_other(self):
        """The stretches go by the time since the epoch: the hour repeated
        in October isn't two hours in one, nor March's a gap."""
        def restore():
            if before is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = before
            time.tzset()

        before = os.environ.get("TZ")
        self.addCleanup(restore)
        os.environ["TZ"] = "Europe/Madrid"
        time.tzset()
        for name, change in (("back", 1_792_890_000), ("ahead", 1_774_746_000)):
            with self.subTest(clocks=name):
                self.assertNotEqual(time.localtime(change - 1).tm_isdst,
                                    time.localtime(change).tm_isdst)
                store = HistoryStore(pathlib.Path(tempfile.mkdtemp(prefix="silux-dst-")),
                                     clock=Clock(change + HOUR))
                self.addCleanup(store.close)
                for second in range(-HOUR, HOUR):
                    store.record(USAGE.key, USAGE.unit, 10.0, change + second)
                read = store.read(USAGE.key, USAGE.unit, change - HOUR, change + HOUR, 450)
                self.assertEqual(len(runs(read.buckets, 5.0)), 1)
                self.assertEqual({bucket.n for bucket in read.buckets}, {read.width})


class TestTheLastPointsInMemory(unittest.TestCase):

    def test_a_suspension_doesnt_move_the_ones_before(self):
        """The charts' clock stops while the machine sleeps. Worked out with
        today's offset, the last minute before sleeping was drawn just
        before now, where the machine was asleep."""
        charts = ChartHistory()
        with mock.patch("silux.charts.time") as clock:
            clock.time.return_value, clock.monotonic.return_value = NOW, 1000.0
            charts.record(USAGE, 10.0, at=1000 * 10**9)
            clock.time.return_value, clock.monotonic.return_value = NOW + 1, 1001.0
            charts.record(USAGE, 11.0, at=1001 * 10**9)
            # An hour asleep.
            clock.time.return_value, clock.monotonic.return_value = NOW + 3602, 1002.0
            charts.record(USAGE, 12.0, at=1002 * 10**9)
            found = charts.recent(USAGE)
        self.assertEqual([value for _at, value in found], [10.0, 11.0, 12.0])
        for (at, _value), expected in zip(found, (NOW, NOW + 1, NOW + 3602)):
            self.assertAlmostEqual(at, expected, places=3)


class ViewTest(ClockedTest):
    """The big view on the test's clock."""

    def view(self, store: HistoryStore, series: Series = USAGE, formatter=render.percent,
             size=(900, 500), charts=None, theme_name="dark", **options):
        from silux.ui import theme
        from silux.ui.history_view import HistoryView

        self.app = qt.app()
        patched = mock.patch.object(time, "time", self.clock)
        patched.start()
        self.addCleanup(patched.stop)
        view = HistoryView(store, charts or ChartHistory(), series, "Uso", formatter,
                           theme.palette_for(self.app, theme_name), 1.0, **options)
        view._timer.stop()
        self.addCleanup(lambda: qt.close_and_delete(view))
        view.resize(*size)
        view.show()
        self.app.processEvents()
        view.refresh()
        return view

    def show(self, view, key: str) -> None:
        next(b for b in view._pills.buttons() if b.text() == _(key)).click()
        self.app.processEvents()



class TestTheViewSlides(ViewTest):

    def test_by_whole_pixels_with_the_past_as_it_was(self):
        store = self.store()
        self.fill(store, USAGE, 40 * MINUTE, 0, lambda back: 20 + int(back) * 7 % 31)
        view = self.view(store)
        for scale in (1.0, 1.25, 1.5):
            with mock.patch.object(type(view.plot), "devicePixelRatioF", lambda _plot: scale):
                self.clock.now = NOW
                self.show(view, "history.span.30m")
                plot = view.plot
                before = {b.at: (b, plot._middle(b, plot._area())) for b in plot._buckets[:-1]}
                for later in (1, 2, 3, 11):
                    self.clock.now = NOW + later
                    view.refresh()
                    moved = set()
                    for bucket in plot._buckets[:-1]:
                        if bucket.at in before and bucket.at != max(before):
                            old, x = before[bucket.at]
                            self.assertEqual(bucket, old)
                            moved.add(round((x - plot._middle(bucket, plot._area())) * scale, 3))
                    with self.subTest(scale=scale, later=later):
                        # All the same way, and by whole pixels of the screen.
                        self.assertLess(max(moved) - min(moved), 0.01)
                        self.assertAlmostEqual(max(moved), round(max(moved)), places=2)



class TestTheWheelsStretches(ClockedTest):

    def chart(self, window, store: HistoryStore):
        window.select_section("CPU")
        window.keep_history(store)
        chart = window.cpu_page.live.tile_usage.chart
        chart.resize(400, 40)
        return chart

    @staticmethod
    def wheel(chart) -> None:
        QApplication.sendEvent(chart, QWheelEvent(
            QPointF(10, 10), chart.mapToGlobal(QPointF(10, 10)), QPoint(0, 0), QPoint(0, -120),
            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase, False))

    def test_the_past_stands_still(self):
        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            store = self.store()
            self.fill(store, USAGE, 40 * MINUTE, 0, lambda back: 20 + int(back) * 7 % 31)
            chart = self.chart(window, store)
            with mock.patch.object(time, "time", self.clock):
                for _notch in range(3):
                    self.wheel(chart)
                self.assertEqual(chart.span_s, 30 * MINUTE)
                before = list(chart._values)
                xs = [point.x() for point in chart._base()["points"]]
                width = chart._span_width
                # Until a new stretch starts, only the last one can change.
                self.clock.now = NOW - NOW % width + width - 0.5
                chart._told(new_point=True)
                self.assertEqual(chart._values[:-1], before[:-1])
                self.assertEqual([point.x() for point in chart._base()["points"]], xs)
                # And then the curve steps once, the rest as it was.
                self.clock.now += 1
                chart._told(new_point=True)
                self.assertEqual(chart._values[:len(before) - 2], before[1:-1])

    def test_each_point_goes_where_its_time_is(self):
        """From the minutes, fifteen points filled a third of the chart, and
        ten minutes ago read «hace 3 min»."""
        first = HistoryStore(self.folder, clock=self.clock)
        self.fill(first, USAGE, 28 * MINUTE, 0)
        first.close()
        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            chart = self.chart(window, self.store())
            with mock.patch.object(time, "time", self.clock):
                for _notch in range(2):
                    self.wheel(chart)
                self.assertLess(chart._span_width, MINUTE)
                points = chart._base()["points"]
                self.assertLess(points[0].x(), chart.width() * 0.1)
                index = chart._index_at(chart.width() / 3)
                self.assertEqual(chart._hover_text(50.0, index), _("chart.ago.min").format(
                    cifra=render.percent(50.0), n="10"))
                # A minute takes as many places as it lasts.
                self.assertEqual(chart._span_back, list(range(chart._span_back[0],
                                                              chart._span_back[-1] - 1, -1)))

    def test_a_series_that_ended_isnt_drawn_as_now(self):
        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            store = self.store()
            self.fill(store, USAGE, 28 * MINUTE, 10 * MINUTE)
            chart = self.chart(window, store)
            with mock.patch.object(time, "time", self.clock):
                for _notch in range(3):
                    self.wheel(chart)
                last = chart._base()["points"][-1].x()
                self.assertAlmostEqual(last, chart.width() * 2 / 3, delta=8)
                self.assertIsNone(chart._index_at(chart.width() - 3))
                QApplication.sendEvent(chart, QEvent(QEvent.Type.Leave))
                self.assertIsNone(chart.span_s)


if __name__ == "__main__":
    unittest.main()
