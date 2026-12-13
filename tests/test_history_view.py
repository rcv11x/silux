"""A chart seen big, back in time (`silux.ui.history_view`).

What the design asks of it (notes, «Las gráficas: aspecto e histórico»):
a click on a chart opens it; pills «En vivo · 15 min · 30 min · 1 h · 4 h»;
dragging goes back, the wheel zooms, «En vivo» comes back; the minimum, the
mean and the maximum of what is in sight; a long stretch keeps its peaks in
a band; a gap cuts the line.
"""

import pathlib
import tempfile
import time
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from silux import render
from silux.charts import ChartHistory, Series
from silux.history_store import HistoryStore
from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

USAGE = Series("cpu/usage", "%")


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


class TestTheBigView(unittest.TestCase):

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

    def test_a_pill_shows_its_stretch_following_now(self):
        self.pill("history.span.1h").click()
        self.app.processEvents()
        start, end = self.view.window_shown()
        self.assertAlmostEqual(end - start, 3600)
        self.assertTrue(self.view.following)
        self.assertFalse(self.view.back.isVisible())
        self.assertTrue(self.view.plot._buckets)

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
        runs = self.view.plot._runs()
        self.assertGreaterEqual(len(runs), 2)
        start, _end = self.view.window_shown()
        # The line stops before the gap and starts after it, never across.
        gap_start, gap_end = time.time() - 60 * 60, time.time() - 40 * 60
        for before, after in zip(runs, runs[1:]):
            if before[-1].at < gap_start + 60 and after[0].at > gap_end - 60:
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

    def test_dragging_goes_back_and_live_comes_back(self):
        self.pill("history.span.30m").click()
        self.view._drag(-1800)
        self.app.processEvents()
        self.assertFalse(self.view.following)
        self.assertTrue(self.view.back.isVisible())
        _start, end = self.view.window_shown()
        self.assertAlmostEqual(end, time.time() - 1800, delta=5)
        self.view.back.click()
        self.app.processEvents()
        self.assertTrue(self.view.following)
        self.assertFalse(self.view.back.isVisible())

    def test_the_wheel_zooms_around_the_pointer(self):
        self.pill("history.span.1h").click()
        start, end = self.view.window_shown()
        around = start + (end - start) / 2
        self.view._zoom(0.5, around)
        new_start, new_end = self.view.window_shown()
        self.assertAlmostEqual(new_end - new_start, 1800, delta=1)
        self.assertAlmostEqual((new_start + new_end) / 2, around, delta=2)
        self.assertFalse(any(b.isChecked() for b in self.view._pills.buttons()))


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
            self.assertEqual(view.windowTitle(), chart.title())
            self.assertTrue(chart.title())
            view.close()


if __name__ == "__main__":
    unittest.main()
