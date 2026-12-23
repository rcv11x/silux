"""The big charts' past stands still, and what isn't known is said.

Asked by the author: the stretches fixed to the clock, so that only the last
one changes; the mean as a line and a band from the minimum to the maximum;
the scale on round steps that don't move with each sample; and a stretch
without data, shaded and named.
"""

import os
import pathlib
import tempfile
import time
import unittest
from unittest import mock

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QWheelEvent
from PySide6.QtWidgets import QApplication

from silux import render
from silux.charts import ChartHistory, Series
from silux.history_store import (
    FILE_TIERS,
    WIDTHS,
    HistoryStore,
    fixed_width,
    runs,
)
from silux.i18n import _
from silux.ui.history_view import PERCENT_SCALE, SPANS, next_scale, round_scale
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

# Not on a round time: a view opens whenever.
NOW = 1_800_000_000.0 + 7 * 3600 + 23 * 60 + 41.3
USAGE = Series("cpu/usage", "%")
HEAT = Series("cpu/temp", "°C")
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
        return runs(read.buckets, interval_s)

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

    def test_an_interval_changed_is_not_a_gap(self):
        """From ten seconds to one and back, with either in use: judged by
        the median of all the view, fifty gaps came out of nothing."""
        for before, after in ((10.0, 1.0), (1.0, 10.0)):
            self.folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-interval-"))
            store = self.store()
            self.fill(store, USAGE, 900, 400, every=before)
            self.fill(store, USAGE, 400, 0, every=after)
            for interval_s in (1.0, 10.0):
                for span in (91, 840, 850, 895):
                    with self.subTest(before=before, interval_s=interval_s, span=span):
                        self.assertEqual(len(self.lines(store, span, interval_s)), 1)

    def test_a_real_gap_stays_one_beside_slower_samples(self):
        """Twenty seconds asleep: a gap among samples a second apart, even
        with a slower stretch in the view and a slower interval in use."""
        store = self.store()
        self.fill(store, USAGE, 900, 600, every=10)
        self.fill(store, USAGE, 600, 300)
        self.fill(store, USAGE, 280, 0)
        for interval_s in (1.0, 10.0):
            with self.subTest(interval_s=interval_s):
                self.assertEqual(len(self.lines(store, 895, interval_s)), 2)

    def test_a_clock_set_back_keeps_what_comes_after(self):
        """Two systems on a machine, each with its own idea of the clock: it
        opens an hour ahead and is set right a minute later. All the hour
        was measured, and all of it was dropped, in memory and in the file."""
        for minutes_ahead in (1, 12):
            with self.subTest(minutes_ahead=minutes_ahead):
                self.folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-back-"))
                store = self.store()
                for second in range(minutes_ahead * MINUTE):
                    # After twelve minutes, batches of it are in the file.
                    self.clock.now = NOW - 40 * MINUTE + second + HOUR
                    store.record(USAGE.key, USAGE.unit, 90.0, self.clock.now)
                    if second % 300 == 0:
                        self.assertTrue(store.flush_now())
                self.assertTrue(store.flush_now())
                self.fill(store, USAGE, 20 * MINUTE, 0, lambda back: 40.0)
                [line] = self.lines(store, 19 * MINUTE)
                self.assertEqual({bucket.mean for bucket in line}, {40.0})
                # A view of the minutes, written and waiting, has each once.
                read = store.read(USAGE.key, USAGE.unit, NOW - DAY, NOW, 450)
                self.assertEqual(sum(bucket.n for bucket in read.buckets), 20 * MINUTE)
                store.close()
                again = self.store()
                read = again.read(USAGE.key, USAGE.unit, NOW - DAY, NOW, 450)
                self.assertEqual(sum(bucket.n for bucket in read.buckets), 20 * MINUTE)

    def test_a_clock_set_back_past_what_memory_holds(self):
        store = self.store()
        store.set_keeps({"seconds": HOUR})
        store.record(USAGE.key, USAGE.unit, 90.0, NOW + DAY)
        self.fill(store, USAGE, 10 * MINUTE, 0)
        self.assertEqual(sum(b.n for line in self.lines(store, 15 * MINUTE) for b in line),
                         10 * MINUTE)

    def test_closed_for_a_moment_isnt_a_minute_without_data(self):
        """Closed five seconds at the end of a minute, and the whole minute
        was missing; once the new session's part of it is written, none of
        its samples counts twice."""
        first = HistoryStore(self.folder, clock=self.clock)
        # A round minute is NOW - 41: closed 10 s before one ends.
        opened = 5 * MINUTE + 41 + 5
        self.fill(first, USAGE, 20 * MINUTE + 41, opened + 5, lambda back: 20.0)
        first.close()
        store = self.store()
        self.fill(store, USAGE, opened, 0, lambda back: 30.0)
        total = 20 * MINUTE + 41 - 5
        for name in ("waiting", "written"):
            with self.subTest(minute=name):
                [line] = self.lines(store, 21 * MINUTE)
                self.assertEqual(sum(bucket.n for bucket in line), total)
                straddling = next(b for b in line if b.at <= NOW - opened - 5 < b.at + b.span)
                self.assertEqual((straddling.low, straddling.mean, straddling.high),
                                 (20.0, 20.0, 20.0))
                self.assertLessEqual(straddling.at + straddling.span, NOW - opened + 1)
            self.assertTrue(store.flush_now())

    def test_the_hour_whose_first_minutes_are_gone_has_the_rest(self):
        """At the edge of the seven days the minutes go by age and their
        hour stays: its first minutes read «sin datos»."""
        store = self.store()
        self.fill(store, USAGE, 7 * DAY + 3 * HOUR, 7 * DAY - 2 * HOUR,
                  lambda back: 90.0 if back % HOUR < 60 else 20.0, every=15)
        self.clock.now = NOW
        store.close()
        store = self.store()
        store.close()           # Closing sweeps: the old minutes go.
        store = self.store()
        edge = store.oldest()["minutes"]
        self.assertTrue(edge % HOUR)
        read = store.read(USAGE.key, USAGE.unit, NOW - 7 * DAY - 30 * MINUTE,
                          NOW - 7 * DAY + HOUR, 450)
        [_line] = runs(read.buckets, 1.0)
        inside = edge // HOUR * HOUR
        found = next(bucket for bucket in read.buckets if bucket.at == inside)
        self.assertEqual(found.at + found.span, edge)
        self.assertEqual(sum(b.n for b in read.buckets if inside <= b.at < inside + HOUR),
                         HOUR // 15)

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


class TestTheScale(unittest.TestCase):

    def test_round_ends_with_room_and_a_few_marks(self):
        for low, high, unit in ((45.2, 61.7, "°C"), (0, 9e6, "B/s"), (3.6e9, 4.4e9, "Hz"),
                                (29.0, 55.0, "W"), (-12.0, 4.0, "°C"), (0.4, 0.9, "W"),
                                (1.02e6, 1.09e6, "B/s")):
            with self.subTest(low=low, high=high, unit=unit):
                scale = round_scale(low, high, unit)
                self.assertLess(scale.low, low)
                self.assertGreater(scale.high, high)
                self.assertTrue(3 <= len(scale.marks) <= 9, scale.marks)
                self.assertEqual((scale.marks[0], scale.marks[-1]), (scale.low, scale.high))
                step = scale.marks[1] - scale.marks[0]
                self.assertIn(float(f"{step:.6e}"[0:8]), (1.0, 2.0, 5.0))
                self.assertLess(abs(scale.low / step - round(scale.low / step)), 1e-6)

    def test_every_mark_reads_differently(self):
        for low, high, unit, text in ((1.02e6, 1.09e6, "B/s", render.rate),
                                      (46.0, 46.1, "°C", render.temperature),
                                      (12.0, 12.4, "W", render.watts),
                                      (4.41e9, 4.42e9, "Hz", render.hz),
                                      (0.0, 0.0, "W", render.watts)):
            with self.subTest(low=low, unit=unit):
                figures = [text(mark) for mark in round_scale(low, high, unit).marks]
                self.assertEqual(len(figures), len(set(figures)), figures)

    def test_a_constant_and_a_zero_have_height(self):
        for value in (0.0, 47.0, -3.0, 1e9):
            for unit in ("°C", "W", "B/s", "Hz", ""):
                with self.subTest(value=value, unit=unit):
                    scale = round_scale(value, value, unit)
                    self.assertGreater(scale.high, scale.low)
                    self.assertTrue(scale.low <= value <= scale.high)

    def test_nothing_past_what_the_unit_can_hold(self):
        scale = round_scale(0.0, 118e6, "B/s", (0.0, 125e6))
        self.assertEqual((scale.low, scale.high), (0.0, 125e6))
        self.assertTrue(all(0 <= mark <= 125e6 for mark in scale.marks))

    def test_what_was_kept_is_never_cut(self):
        """The bound is the link's speed of now: with the Wi-Fi gone from
        866 to 200 Mb/s, the 80 MB/s of before were a block cut at 27.5."""
        for low, high, unit, bounds in ((10e6, 80e6, "B/s", (0.0, 27.5e6)),
                                        (1e9, 5.7e9, "Hz", (0.0, 4.5e9)),
                                        (-70.0, 20.0, "°C", (-60.0, 250.0)),
                                        (80.0, 130.0, "%", (0.0, 100.0))):
            with self.subTest(unit=unit):
                scale = round_scale(low, high, unit, bounds)
                self.assertLessEqual(scale.low, low)
                self.assertGreater(scale.high, high)

    def test_round_as_it_is_read(self):
        """20 °C is 68 °F: a scale round in what is kept isn't in what is
        read. The same with the network's bits."""
        for unit, options in (("°C", {"fahrenheit": True}), ("B/s", {"bits": True})):
            factor, plus = render.shown_unit(unit, **options)
            low, high = (45.0, 62.0) if unit == "°C" else (0.0, 9e6)
            shown = [mark * factor + plus for mark in
                     round_scale(low, high, unit, None, (factor, plus)).marks]
            step = shown[1] - shown[0]
            with self.subTest(unit=unit):
                self.assertTrue(all(abs(mark / step - round(mark / step)) < 1e-6
                                    for mark in shown), shown)
        self.assertEqual(render.shown_unit("°C"), (1.0, 0.0))
        self.assertEqual(render.shown_unit("W", True, True), (1.0, 0.0))

    def after(self, before, low, high):
        return next_scale(before, round_scale(low, high, "°C"), low, high)

    def test_it_stays_while_the_curve_fits(self):
        scale = self.after(None, 45.0, 62.0)
        for high in (62.4, 61.0, 58.0, 63.0, 57.5):
            self.assertEqual(self.after(scale, 45.5, high), scale)

    def test_it_grows_at_once_and_shrinks_only_when_far_too_large(self):
        quiet = self.after(None, 45.0, 52.0)
        peak = self.after(quiet, 45.0, 88.0)
        self.assertGreater(peak.high, 88.0)
        # Half its height is still in use: it stays.
        self.assertEqual(self.after(peak, 45.0, 70.0), peak)
        # The peak out of sight: the scale of before.
        self.assertEqual(self.after(peak, 45.0, 52.0), quiet)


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
        # The room its scale's figures take is known after the first one.
        view.refresh()

    def drawn(self, plot) -> list[str]:
        """The texts a paint writes."""
        from PySide6.QtGui import QPainter

        written = []
        write = QPainter.drawText

        def noted(painter, *args):
            written.append(args[-1])
            return write(painter, *args)

        with mock.patch.object(QPainter, "drawText", noted):
            plot.grab()
        return written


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

    def test_its_scale_doesnt_move_with_each_sample(self):
        store = self.store()
        self.fill(store, HEAT, 40 * MINUTE, 0, lambda back: 46 + int(back * 13) % 60 / 10)
        view = self.view(store, HEAT, render.temperature)
        self.show(view, "history.span.15m")
        scales = set()
        for later in range(1, 60):
            self.clock.now = NOW + later
            store.record(HEAT.key, HEAT.unit, 46 + later * 13 % 63 / 10, self.clock.now)
            view.refresh()
            scales.add(view.plot._range())
        self.assertEqual(len(scales), 1)

    def test_a_percentage_is_seen_whole(self):
        store = self.store()
        self.fill(store, USAGE, 10 * MINUTE, 0, lambda back: 2 + back % 3)
        view = self.view(store)
        self.assertEqual(view.plot._range(), (0.0, 100.0))
        self.assertEqual(view.plot._scale, PERCENT_SCALE)

    def test_a_link_that_got_slower_keeps_its_past_in_sight(self):
        store = self.store()
        fast = Series("net:wlan0/down", "B/s", 119e6)
        self.fill(store, fast, 25 * MINUTE, 10 * MINUTE, lambda back: 80e6)
        slow = fast._replace(ceiling=27.5e6)
        self.fill(store, slow, 10 * MINUTE, 0, lambda back: 10e6)
        view = self.view(store, slow, render.rate)
        self.show(view, "history.span.30m")
        self.assertGreater(view.plot._range()[1], 80e6)
        # Only what fits under it in sight: the link's speed is the top.
        self.show(view, "history.span.live")
        self.assertLessEqual(view.plot._range()[1], 27.5e6)

    def test_a_clock_s_scale_starts_at_a_plain_zero(self):
        """A card at rest reads «0 MHz (en reposo)»: said of a reading, not
        of the foot of the scale."""
        clock = Series("gpu/clock", "Hz")
        store = self.store()
        self.fill(store, clock, 10 * MINUTE, 0, lambda back: 0.0 if back % 2 else 500e6)
        view = self.view(store, clock, render.gpu_clock)
        figures = [view.plot._figure_on_scale(mark) for mark in view.plot._scale.marks]
        self.assertEqual(figures[0], render.hz(0))

    def test_another_unit_makes_its_own_scale(self):
        """°F chosen in Settings with the view open."""
        unit = {"shown": (1.0, 0.0)}
        store = self.store()
        self.fill(store, HEAT, 10 * MINUTE, 0, lambda back: 45 + back % 17)
        view = self.view(store, HEAT, render.temperature, shown=lambda: unit["shown"])
        unit["shown"] = render.shown_unit("°C", fahrenheit=True)
        view.refresh()
        shown = [mark * 9 / 5 + 32 for mark in view.plot._scale.marks]
        self.assertAlmostEqual(shown[1] - shown[0], 10)
        self.assertAlmostEqual(shown[0] % 10, 0)


class TestWhatIsNotKnownIsSaid(ViewTest):

    def back(self, view) -> list[tuple[int, int]]:
        """The gaps in minutes before now, from and to."""
        return [(round((NOW - start) / 60), round((NOW - end) / 60))
                for start, end in view.plot.gaps]

    def test_a_gap_is_shaded_and_named(self):
        for theme_name in ("light", "dark"):
            with self.subTest(theme=theme_name):
                self.folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-gap-"))
                store = self.store()
                self.fill(store, USAGE, 40 * MINUTE, 20 * MINUTE)
                self.fill(store, USAGE, 10 * MINUTE, 0)
                view = self.view(store, theme_name=theme_name)
                self.show(view, "history.span.30m")
                self.assertEqual(self.back(view), [(20, 10)])
                self.assertIn(_("history.gap"), self.drawn(view.plot))
                plot, area = view.plot, view.plot._area()
                image = plot.grab().toImage()
                row = int(area.top()) + 6
                inside, outside = (QColor(image.pixel(int(plot._x(NOW - back * 60, area)), row))
                                   for back in (16.3, 6.3))
                self.assertNotEqual(inside, outside)
                view.close()

    def test_one_too_narrow_for_the_words_is_only_shaded(self):
        store = self.store()
        self.fill(store, USAGE, 40 * MINUTE, 6 * MINUTE)
        self.fill(store, USAGE, 5 * MINUTE, 0)
        view = self.view(store)
        self.show(view, "history.span.30m")
        self.assertEqual(self.back(view), [(6, 5)])
        self.assertNotIn(_("history.gap"), self.drawn(view.plot))

    def test_just_opened_the_rest_is_without_data(self):
        store = self.store()
        self.fill(store, USAGE, 20, 0)
        view = self.view(store)
        self.show(view, "history.span.15m")
        self.assertEqual(self.back(view), [(15, 0)])
        self.assertLess(view.plot.gaps[0][1], NOW - 15)

    def test_with_nothing_kept_it_says_there_is_no_history(self):
        view = self.view(self.store())
        self.show(view, "history.span.1h")
        self.assertEqual(self.back(view), [(60, 0)])
        written = self.drawn(view.plot)
        self.assertIn(_("history.empty"), written)
        self.assertNotIn(_("history.gap"), written)

    def test_a_sensor_that_is_gone_ends_where_it_did(self):
        store = self.store()
        self.fill(store, USAGE, 40 * MINUTE, 10 * MINUTE)
        view = self.view(store)
        self.show(view, "history.span.30m")
        self.assertEqual(self.back(view), [(10, 0)])

    def test_up_to_now_there_is_no_gap(self):
        store = self.store()
        self.fill(store, USAGE, 40 * MINUTE, 0)
        view = self.view(store)
        for key in ("history.span.live", "history.span.15m", "history.span.30m"):
            self.show(view, key)
            self.assertEqual(self.back(view), [], key)

    def test_a_short_one_beside_the_minutes_of_before(self):
        """With minutes in the view, two minutes asleep were joined."""
        first = HistoryStore(self.folder, clock=self.clock)
        self.fill(first, USAGE, 20 * MINUTE, 10 * MINUTE + NOW % 60)
        first.close()
        store = self.store()
        self.fill(store, USAGE, 10 * MINUTE + NOW % 60, 5 * MINUTE)
        self.fill(store, USAGE, 3 * MINUTE, 0)
        view = self.view(store)
        self.show(view, "history.span.15m")
        self.assertEqual({bucket.span for bucket in view.plot._buckets}, {60, 3})
        self.assertEqual(self.back(view), [(5, 3)])

    def test_dragged_and_zoomed_into_a_gap(self):
        store = self.store()
        self.fill(store, USAGE, 3 * HOUR, 2 * HOUR)
        self.fill(store, USAGE, HOUR, 0)
        view = self.view(store)
        self.show(view, "history.span.1h")
        view._drag(-HOUR)
        self.assertEqual(self.back(view), [(120, 60)])
        view._zoom(1.5, NOW - 1.5 * HOUR)
        self.assertEqual(self.back(view), [(120, 60)])
        self.assertEqual(len(view.plot._runs), 2)

    def test_what_another_silux_writes_and_this_one_s_last_points(self):
        """Two windows: this one reads the other's file and draws its own
        last points, where they were."""
        writer = self.store()
        self.fill(writer, USAGE, HOUR, 20 * MINUTE)
        self.assertTrue(writer.flush_now())
        reader = self.store()
        self.assertEqual(reader.mode, "read")
        charts = ChartHistory()
        with mock.patch("silux.charts.time") as clock:
            for back in range(60, 0, -1):
                clock.time.return_value = NOW - back
                clock.monotonic.return_value = 5000.0 - back
                charts.record(USAGE, 30.0, at=(5000 - back) * 10**9)
        view = self.view(reader, charts=charts)
        self.show(view, "history.span.30m")
        self.assertEqual(self.back(view), [(20, 12)])
        self.assertEqual(sum(b.n for b in view.plot._runs[-1]), 60)

    def test_what_another_silux_hasnt_written_yet_isnt_said_missing(self):
        """The window that writes puts its points in the file by batches of
        up to ten minutes: this one can't say of them that nothing was
        measured. Of what is older, it can."""
        for last_written, said in ((6, []), (20, [(20, 12)])):
            with self.subTest(last_written=last_written):
                self.folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-reader-"))
                writer = self.store()
                self.fill(writer, USAGE, 40 * MINUTE, last_written * MINUTE)
                self.assertTrue(writer.flush_now())
                reader = self.store()
                self.assertEqual(reader.mode, "read")
                view = self.view(reader)
                self.show(view, "history.span.30m")
                self.assertEqual(self.back(view), said)

    def test_a_history_that_failed_says_nothing_is_missing(self):
        """A full disk stops the writer: what was measured before can't be
        read, and that isn't that it wasn't measured."""
        store = self.store()
        self.fill(store, USAGE, 20 * MINUTE, 0)
        view = self.view(store)
        store._stop_writing()
        self.show(view, "history.span.15m")
        self.assertEqual(self.back(view), [])

    def test_the_interval_changed_with_the_view_open(self):
        """Every second to every ten: before the second point came, the end
        of the view was shaded, and the timer still went by the old one."""
        store = self.store()
        self.fill(store, USAGE, 20 * MINUTE, 0)
        view = self.view(store)
        self.show(view, "history.span.15m")
        view.set_interval(10.0)
        self.assertEqual(view._timer.interval(), 10_000)
        self.clock.now = NOW + 9
        view.refresh()
        self.assertEqual(self.back(view), [])
        # «En vivo» is so many samples: it is longer with a slower one.
        self.show(view, "history.span.live")
        self.assertAlmostEqual(view.window_shown()[1] - view.window_shown()[0], 910)

    def test_the_time_marks_dont_cross_the_words(self):
        """«sin datos» with a line of the clock through it."""
        store = self.store()
        self.fill(store, USAGE, 3 * HOUR, 2 * HOUR)
        self.fill(store, USAGE, 40 * MINUTE, 0)
        view = self.view(store)
        self.show(view, "history.span.4h")
        plot = view.plot
        lines = []
        for _step in range(80):
            # Dragged a little at a time, a mark goes under the words.
            view._drag(-30)
            words = plot._words(plot._area())
            self.assertTrue(words)
            lines = self.vertical_lines(plot)
            for place, _text in words:
                self.assertFalse([line for line in lines
                                  if place.left() < line.x1() < place.right()
                                  and line.y1() < place.center().y() < line.y2()])
        self.assertTrue(lines)

    def vertical_lines(self, plot) -> list:
        from PySide6.QtCore import QLineF
        from PySide6.QtGui import QPainter

        drawn = []
        draw = QPainter.drawLine

        def noted(painter, first, last):
            if first.x() == last.x():
                drawn.append(QLineF(first, last))
            return draw(painter, first, last)

        with mock.patch.object(QPainter, "drawLine", noted):
            plot.grab()
        return drawn

    def test_a_peak_of_a_second_is_seen(self):
        """Thirty minutes at 5 %, a second at 95: the mean of its stretch
        hardly rises, and the band's tint alone was barely there."""
        store = self.store()
        self.fill(store, USAGE, 30 * MINUTE, 0, lambda back: 95.0 if back == 700 else 5.0)
        view = self.view(store)
        self.show(view, "history.span.30m")
        plot, area = view.plot, view.plot._area()
        peak = max(plot._buckets, key=lambda b: b.high)
        self.assertLess(peak.mean, 60.0)
        image = plot.grab().toImage()
        x = round(plot._middle(peak, area))
        row = int(area.bottom() - 0.85 * area.height())
        background = QColor(image.pixel(x + 40, row)).getRgb()
        contrast = max(abs(one - other) for d in (-2, -1, 0, 1, 2)
                       for one, other in zip(QColor(image.pixel(x + d, row)).getRgb(), background))
        self.assertGreater(contrast, 40)

    def test_a_very_narrow_view_paints(self):
        store = self.store()
        self.fill(store, USAGE, 20 * MINUTE, 10 * MINUTE)
        self.fill(store, USAGE, 5 * MINUTE, 0)
        view = self.view(store, size=(260, 260))
        for button in view._pills.buttons():
            button.click()
            self.assertFalse(view.plot.grab().isNull())


class TestTheReading(ViewTest):
    """What is said of the stretch under the pointer, and where."""

    def reading(self, view, back: float) -> str:
        view.plot._hover = NOW - back
        return view.plot.readout()

    def test_it_says_from_when_to_when(self):
        """It said when the stretch began, with the line at its middle: a
        quarter of an hour off in «7 días»."""
        store = self.store()
        self.fill(store, USAGE, 8 * DAY, 5 * HOUR, every=30)
        self.fill(store, USAGE, 5 * HOUR, 0)
        view = self.view(store)
        for key, back, width in (("history.span.live", 40, 1), ("history.span.30m", 600, 5),
                                 ("history.span.4h", 2 * HOUR, MINUTE),
                                 ("history.span.24h", 2 * HOUR, 4 * MINUTE),
                                 ("history.span.7d", 3 * DAY, 30 * MINUTE)):
            with self.subTest(span=key):
                self.show(view, key)
                start = (NOW - back) // width * width
                with_day = key in ("history.span.24h", "history.span.7d")
                self.assertIn(f" · {render.stretch(start, start + width, with_day)}",
                              self.reading(view, back))
        # The last one is still filling: up to now, no further.
        start = NOW // (30 * MINUTE) * 30 * MINUTE
        self.assertIn(render.stretch(start, NOW, True), self.reading(view, 1))

    def test_its_words(self):
        from silux import i18n

        self.addCleanup(i18n.set_language, i18n.current())
        start = time.mktime((2026, 12, 13, 14, 0, 0, 0, 0, -1))
        for language, expected in (
                ("es", ("14:00:00", "de 14:00:00 a 14:00:05", "de 14:00 a 14:15",
                        "13/12 · de 14:00 a 14:15", "de 13/12 14:00 a 14/12 02:00",
                        "13/12 · 14:00:00")),
                ("en", ("14:00:00", "from 14:00:00 to 14:00:05", "from 14:00 to 14:15",
                        "13 Dec · from 14:00 to 14:15", "from 13 Dec 14:00 to 14 Dec 02:00",
                        "13 Dec · 14:00:00"))):
            i18n.set_language(language)
            with self.subTest(language=language):
                self.assertEqual(expected, (
                    render.stretch(start, start + 1), render.stretch(start, start + 5),
                    render.stretch(start, start + 900), render.stretch(start, start + 900, True),
                    render.stretch(start, start + 12 * HOUR, True),
                    render.stretch(start, start + 1, True)))

    def test_the_hour_the_clocks_go_back_doesnt_read_backwards(self):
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
        change = 1_792_890_000      # 25 October 2026, 3:00 is 2:00 again.
        self.assertEqual(render.stretch(change - 900, change), "02:45")
        self.assertEqual(render.stretch(change - 1800, change + 1800), "02:30")
        self.assertTrue(render.stretch(change - 900, change, True).endswith(" · 02:45"))
        self.assertEqual(render.stretch(change, change + 900),
                         _("history.stretch").format(start="02:00", end="02:15"))

    def test_zoomed_into_an_hour_its_line_is_in_sight(self):
        """A minute of what only the hours keep: the middle of the stretch
        was eight thousand pixels to the left."""
        store = self.store()
        self.fill(store, USAGE, 9 * DAY, 8 * DAY, every=30)
        store.close()
        view = self.view(self.store())
        view._span = 60.0
        view._set_end(NOW - 8.5 * DAY)
        plot, area = view.plot, view.plot._area()
        plot._hover = plot._time_at(area.center().x())
        x = plot._middle_in_sight(plot._nearest(), area)
        self.assertTrue(area.left() <= x <= area.right(), x)
        place = plot.readout_rect()
        self.assertTrue(8 <= place.left() and place.right() <= plot.width() - 7, place)
        start = (NOW - 8.5 * DAY) // HOUR * HOUR
        self.assertIn(render.stretch(start, start + HOUR, True), plot.readout())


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
                # Of what the scale's figures leave it.
                left = chart._guide_room
                self.assertLess(points[0].x(), left + (chart.width() - left) * 0.1)
                index = chart._index_at(left + (chart.width() - left) / 3)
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
                left = chart._guide_room
                self.assertAlmostEqual(last, left + (chart.width() - left) * 2 / 3, delta=8)
                self.assertIsNone(chart._index_at(chart.width() - 3))
                QApplication.sendEvent(chart, QEvent(QEvent.Type.Leave))
                self.assertIsNone(chart.span_s)


class TestAsTheWindowOpensIt(unittest.TestCase):

    def test_settings_tells_it_the_new_interval(self):
        import dataclasses

        folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-still-interval-"))
        app = qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            window.keep_history(HistoryStore(folder))
            window.select_section("CPU")
            app.processEvents()
            window.open_history(window.cpu_page.live.tile_usage.chart)
            view = window._history_view
            window._on_settings_changed(dataclasses.replace(window.prefs, interval_s=5.0))
            self.assertEqual(view._interval_s, 5.0)
            view.close()

    def test_its_scale_is_in_the_unit_chosen(self):
        import dataclasses

        folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-still-window-"))
        app = qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            window.keep_history(HistoryStore(folder))
            for page, chart, options in (
                    ("CPU", lambda: window.cpu_page.live.tile_temp.chart, {"fahrenheit": True}),
                    ("Red", lambda: window.network_page.tile_down.chart, {"bits": True}),
                    ("Almacenamiento", lambda: window.storage_page.tile_read.chart, {})):
                window.select_section(page)
                app.processEvents()
                window.prefs = dataclasses.replace(window.prefs, temperature_unit="f",
                                                   network_unit="bits")
                window.open_history(chart())
                with self.subTest(page=page):
                    view = window._history_view
                    self.assertEqual(view.plot._shown(),
                                     render.shown_unit(view._series.unit, **options))
                view.close()


if __name__ == "__main__":
    unittest.main()
