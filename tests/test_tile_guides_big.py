"""The big view of one of CPU's or Graphics' charts, and of Home's two big
ones, starts at zero as they do, with five round figures; a temperature's
keeps the scale of its own points.

The cases: the four quantities, in °C and °F; an end that means something (a
usage's 100 %, a power's limit) and one that doesn't; a peak past the limit in
a stretch of before; the limit that changes with the view open; its page let
go meanwhile; a drive's or the network's chart, as it was.
"""

import dataclasses
import pathlib
import tempfile
import time
import unittest

from silux import render
from silux.charts import GUIDE_STEPS, ChartHistory, Guides, Series, five_marks
from silux.history_store import Bucket, HistoryStore
from silux.ui import theme
from silux.ui.history_view import HistoryPlot
from tests import geometry, qt
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_tile_guides import _Windows, later


class _Opened(_Windows):
    def opened(self, dump, page, chart_of, **preferences):
        window = self.window(**preferences)
        store = HistoryStore(pathlib.Path(tempfile.mkdtemp(prefix="silux-tile-guides-")))
        self.addCleanup(store.close)
        window.keep_history(store)
        snapshot = dataclasses.replace(shared_snapshot(EQUIPOS / dump),
                                       monotonic_ns=time.monotonic_ns() - 5 * 10**9)
        window.select_section(page)
        for second in range(1, 5):
            window._on_sample(later(snapshot, second))
        geometry.settle(qt.app(), 4)
        chart = chart_of(window)
        window.open_history(chart)
        geometry.settle(qt.app(), 4)
        return window, chart, window._history_view.plot


def said(plot) -> list[str]:
    return [plot._figure_on_scale(value) for value in plot._scale.marks]


class TestFiveMarks(unittest.TestCase):

    @staticmethod
    def _said(top, unit, ends_there=False):
        marks = five_marks(top, ends_there)
        return [render.axis_figure(mark, unit, marks[-1]) for mark in marks]

    def test_up_to_a_limit(self):
        for limit, figures in ((340.0, ["0 W", "100 W", "200 W", "300 W", "340 W"]),
                               (300.0, ["0 W", "75 W", "150 W", "225 W", "300 W"]),
                               (142.0, ["0 W", "40 W", "80 W", "120 W", "142 W"]),
                               (65.0, ["0 W", "20 W", "40 W", "60 W", "65 W"]),
                               (15.0, ["0 W", "4 W", "8 W", "12 W", "15 W"])):
            with self.subTest(limit=limit):
                self.assertEqual(self._said(limit, "W", True), figures)
        self.assertEqual(self._said(100.0, "%", True), ["0 %", "25 %", "50 %", "75 %", "100 %"])

    def test_every_limit_has_five_with_room_between_them(self):
        for tenths in range(10, 12000):
            limit = tenths / 10
            marks = five_marks(limit, True)
            self.assertEqual((len(marks), marks[0], marks[-1]), (5, 0.0, limit))
            self.assertGreater(min(b - a for a, b in zip(marks, marks[1:])), 0.055 * limit, limit)

    def test_without_one_the_steps_are_even_and_all_in_one_unit(self):
        self.assertEqual(self._said(5e9, "Hz"), ["0 GHz", "1.5 GHz", "3 GHz", "4.5 GHz", "6 GHz"])
        self.assertEqual(self._said(3e9, "Hz"), ["0 GHz", "0.8 GHz", "1.6 GHz", "2.4 GHz", "3.2 GHz"])
        self.assertEqual(self._said(2e9, "Hz"), ["0 GHz", "0.5 GHz", "1 GHz", "1.5 GHz", "2 GHz"])
        for scale in (100e6, 1e9):
            for step in GUIDE_STEPS:
                marks = five_marks(step * scale)
                with self.subTest(top=step * scale):
                    self.assertEqual(len(marks), 5)
                    self.assertGreaterEqual(marks[-1], step * scale)
                    # Not much emptier than the small chart's.
                    self.assertLessEqual(marks[-1], step * scale * 1.35)
                    self.assertEqual(len({f.split()[1] for f in self._said(step * scale, "Hz")}), 1)


class TestItsScale(_Opened):
    def test_the_usage_the_power_and_the_clock(self):
        for tile, figures in (("tile_usage", ["0 %", "25 %", "50 %", "75 %", "100 %"]),
                              ("tile_power", ["0 W", "100 W", "200 W", "300 W", "340 W"])):
            with self.subTest(tile=tile):
                _window, _chart, plot = self.opened(
                    "5800x3d", "Gráficos",
                    lambda w: getattr(w.graphics_page._sections[0], tile).chart)
                self.assertEqual(said(plot), figures)
        _window, _chart, plot = self.opened(
            "5800x3d", "Gráficos", lambda w: w.graphics_page._sections[0].tile_clock.chart)
        self.assertEqual(len(said(plot)), 5)
        self.assertEqual(plot._scale.low, 0.0)

    def test_a_temperature_keeps_that_of_its_points(self):
        """From 0 to 100 °C nobody could see whether it goes up or down."""
        for preferences in ({}, {"temperature_unit": "f"}):
            with self.subTest(**preferences):
                _window, chart, plot = self.opened(
                    "5800x3d", "Gráficos",
                    lambda w: w.graphics_page._sections[0].tile_temp.chart, **preferences)
                # The small one still has its guides.
                self.assertIsNotNone(chart._guide_figure)
                self.assertIsNone(chart.big_guides())
                low, high = plot._extremes()
                self.assertGreater(plot._scale.low, 0.0)
                self.assertLess(plot._scale.high - plot._scale.low, 30.0)
                self.assertTrue(plot._scale.low <= low <= high <= plot._scale.high)
                # «80 °C», as the other scales, and not «80.0 °C».
                for mark in said(plot):
                    self.assertRegex(mark, r"^\d+ °[CF]$")
                self.assertEqual(len(set(said(plot))), len(said(plot)))

    def test_homes_too(self):
        """A usage, an Arc's power, and an Intel's clock, which ended at its
        maximum in the small one and at what it had measured in the big one."""
        for dump, figures in (
                ("5800x3d", ["0 %", "25 %", "50 %", "75 %", "100 %"]),
                ("ryzen7-5800x-arc-a770", ["0 W", "15 W", "30 W", "45 W", "60 W"]),
                ("i5-10400", ["0 GHz", "0.3 GHz", "0.6 GHz", "0.9 GHz", "1.2 GHz"])):
            with self.subTest(dump=dump):
                _window, _chart, plot = self.opened(
                    dump, "Inicio", lambda w: w.home_page.gpu.grafica)
                self.assertEqual(said(plot), figures)

    def test_a_networks_as_it_was(self):
        window = self.window()
        self.shown(window, "5800x3d", "CPU")
        self.assertIsNone(window.home_page.red.grafica.big_guides())
        self.assertIsNone(window.network_page.findChildren(type(
            window.home_page.red.grafica))[0].big_guides())


class TestInTime(_Opened):
    def _plot(self, limits=(0.0, 340.0)):
        """A power's big view with nothing read yet, and its chart's history."""
        from silux.ui.widgets import Sparkline

        series, history = Series("card/power", "W"), ChartHistory()
        chart = Sparkline(theme.palette_for(qt.app(), "dark"))
        chart.set_guides(render.axis_figure, render.axis_figures, lambda: (1.0, 0.0))
        chart.follow(history, "graphics/0/power")
        chart.add(series, 100.0, limits)
        plot = HistoryPlot(theme.palette_for(qt.app(), "dark"), render.watts, unit="W",
                           guides=chart.big_guides())
        qt.close_and_delete(chart)
        return plot, history, series

    @staticmethod
    def _draw(plot, *values):
        plot.set_data([[Bucket(n, value, value, value, 1, 1) for n, value in enumerate(values)]],
                      0, len(values))
        return plot._scale

    def test_a_peak_past_the_limit_and_back(self):
        plot, _history, _series = self._plot()
        self.assertEqual(self._draw(plot, 20.0, 300.0).marks, (0.0, 100.0, 200.0, 300.0, 340.0))
        self.assertEqual(self._draw(plot, 20.0, 371.0).marks, (0.0, 100.0, 200.0, 300.0, 400.0))
        self.assertEqual(self._draw(plot, 20.0, 300.0).high, 340.0)

    def test_a_limit_that_changes_with_its_chart_already_gone(self):
        plot, history, series = self._plot()
        self._draw(plot, 20.0, 150.0)
        history.add("graphics/0/power", series, 150.0, (0.0, 200.0))
        self.assertEqual(self._draw(plot, 20.0, 150.0).high, 200.0)
        # The chart shows another card now, and its limit isn't this one's:
        # with none known, the scale stays on a round figure.
        history.add("graphics/0/power", Series("other/power", "W"), 9.0, (0.0, 170.0))
        self.assertEqual(self._draw(plot, 20.0, 150.0).high, 200.0)
        history.add("graphics/0/power", series, 150.0, (0.0, 170.0))
        self.assertEqual(self._draw(plot, 20.0, 150.0).high, 170.0)

    def test_it_doesnt_move_with_each_sample(self):
        # Its end is the small chart's, kept as that one keeps it, whatever
        # round figure it is drawn up to.
        series, asked = Series("cpu/clock", "Hz"), []
        from silux.charts import guided_ends

        def ends(low, high, before):
            asked.append(before)
            return guided_ends(series.unit, low, high, None, before)
        plot = HistoryPlot(theme.palette_for(qt.app(), "dark"), render.hz, unit="Hz",
                           guides=Guides(ends, five_marks, lambda v, top: render.axis_figure(v, "Hz", top)))
        seen = {self._draw(plot, 1e9, peak).high for peak in (4.55e9, 4.2e9, 4.6e9, 3.1e9, 4.55e9)}
        self.assertEqual(seen, {6e9})
        self.assertEqual(asked, [None, 5e9, 5e9, 5e9, 5e9])

    def test_each_kind_of_scale_starts_afresh(self):
        """The end of an axis without guides isn't one to keep, nor the other
        way round."""
        asked = []

        def ends(low, high, before):
            asked.append(before)
            return None if low < 0 else (0.0, 100.0)
        plot = HistoryPlot(theme.palette_for(qt.app(), "dark"), render.watts, unit="W",
                           guides=Guides(ends, lambda top: five_marks(top, True), lambda v, top: "guide"))
        for low in (5.0, 5.0, -8.0, -8.0, 5.0, 5.0):
            scale = self._draw(plot, low, 12.0)
            if low < 0:
                # Not the 0 to 100 of before, where 12 fits too.
                self.assertLess(scale.high, 50.0)
                self.assertNotIn("guide", said(plot))
        self.assertEqual(asked, [None, 100.0, 100.0, None, None, 100.0])


if __name__ == "__main__":
    unittest.main()
