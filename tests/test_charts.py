"""The charts' history, kept apart from the widgets that draw it.

The window keeps one for the whole session (`silux/charts.py`): pages rebuilt
by a change of theme, density or font, or let go and built again, find their
curves there.
"""

import dataclasses
import gc
import unittest

import shiboken6

from silux.charts import POINTS_KEPT, ChartHistory, Series
from tests import qt

USAGE = Series("cpu/usage", "%")
SECOND = 1_000_000_000


class TestTheHistory(unittest.TestCase):
    def setUp(self):
        self.history = ChartHistory()

    def add(self, chart, series, value, second):
        self.history.add(chart, series, value, at=second * SECOND)

    def test_a_chart_shows_its_series_points(self):
        for second, value in enumerate((10.0, 20.0, 30.0)):
            self.add("home/cpu", USAGE, value, second)
        self.assertEqual(self.history.values("home/cpu", 10), [10.0, 20.0, 30.0])

    def test_one_point_per_sample_whichever_chart_brings_it(self):
        """Home's chart and CPU's show the same usage: the same sample twice
        is one point."""
        self.add("home/cpu", USAGE, 10.0, 1)
        self.add("cpu/usage", USAGE, 10.0, 1)
        self.add("home/cpu", USAGE, 12.0, 2)
        self.add("cpu/usage", USAGE, 12.0, 2)
        self.assertEqual(self.history.values("home/cpu", 10), [10.0, 12.0])
        self.assertEqual(self.history.values("cpu/usage", 10), [10.0, 12.0])

    def test_another_series_starts_the_chart_over(self):
        self.add("home/gpu", USAGE, 10.0, 1)
        clock = Series("gpu/clock", "MHz")
        self.add("home/gpu", clock, 1800.0, 2)
        self.add("home/gpu", USAGE, 30.0, 3)
        self.assertEqual(self.history.values("home/gpu", 10), [30.0],
                         "its old points are of another stretch of time")

    def test_no_datum_and_an_impossible_value_add_nothing(self):
        self.add("home/cpu", USAGE, 10.0, 1)
        self.add("home/cpu", USAGE, None, 2)
        self.add("home/cpu", USAGE, 1336648637.3, 3)
        self.assertEqual(self.history.values("home/cpu", 10), [10.0])

    def test_a_chart_gone_stops_its_own_watch_not_the_new_ones(self):
        class Chart:
            def __init__(self):
                self.told = 0

            def tell(self, _new_point):
                self.told += 1

        old, new = Chart(), Chart()
        stop_old = self.history.watch("home/cpu", old.tell)
        stop_new = self.history.watch("home/cpu", new.tell)
        # The old one is destroyed after the new one took its name.
        stop_old()
        self.add("home/cpu", USAGE, 10.0, 1)
        self.assertEqual((old.told, new.told), (0, 1))
        stop_new()
        self.add("home/cpu", USAGE, 20.0, 2)
        self.assertEqual(new.told, 1)

    def test_a_series_kept_while_not_shown_is_shown_whole(self):
        """Each disk's, recorded whether or not it is the one chosen."""
        nvme = Series("disk:nvme0n1/read", "B/s")
        for second in range(3):
            self.history.record(nvme, 100.0 * second, at=second * SECOND)
        self.history.show("storage/read", nvme)
        self.assertEqual(self.history.values("storage/read", 10), [0.0, 100.0, 200.0])

    def test_one_series_per_thing(self):
        """Its points under the link's old speed would come back with a gap
        in time."""
        slow = Series("net:eth0/down", "B/s", 1.375e7)
        fast = Series("net:eth0/down", "B/s", 1.375e8)
        self.history.record(slow, 1000.0, at=1)
        self.history.record(fast, 2000.0, at=2)
        self.history.show("network/down", slow)
        self.assertEqual(self.history.values("network/down", 10), [])

    def test_a_drive_that_left_is_let_go(self):
        nvme = Series("disk:nvme0n1/read", "B/s")
        self.history.record(nvme, 1.0, at=1)
        self.history.drop("disk:nvme0n1/read")
        self.history.show("storage/read", nvme)
        self.assertEqual(self.history.values("storage/read", 10), [])

    def test_it_keeps_a_bounded_stretch(self):
        for second in range(POINTS_KEPT * 3):
            self.add("home/cpu", USAGE, float(second % 100), second)
        self.assertEqual(len(self.history.values("home/cpu", POINTS_KEPT * 3)), POINTS_KEPT)

    def test_it_tells_whoever_draws_the_chart(self):
        told = []

        class Chart:
            def changed(self, new_point):
                told.append(new_point)

        chart = Chart()
        self.history.watch("home/cpu", chart.changed)
        self.add("home/cpu", USAGE, 10.0, 1)
        self.history.set_limits("home/cpu", (0.0, 100.0))
        self.assertEqual(told, [True, False])

    def test_a_chart_let_go_isnt_kept_alive(self):
        """Pages are let go and built again: the history mustn't hold them."""
        class Chart:
            def changed(self, new_point):
                pass

        chart = Chart()
        self.history.watch("home/cpu", chart.changed)
        del chart
        gc.collect()
        self.add("home/cpu", USAGE, 10.0, 1)


class TestTheWindow(unittest.TestCase):
    """Rebuilding the pages (a change of theme) keeps every curve."""

    @classmethod
    def setUpClass(cls):
        from tests.test_equipos import EQUIPOS, foto
        cls.app = qt.app()
        cls.snapshot = foto(EQUIPOS / "5800x3d")[0]

    def test_a_change_of_theme_keeps_the_charts(self):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow
        from tests.interval import later
        window = MainWindow(Preferences(theme="dark").normalized())
        self.addCleanup(window.deleteLater)
        window._on_sample(self.snapshot)
        window._on_sample(later(self.snapshot))
        before = list(window.home_page.cpu.grafica._values)
        self.assertEqual(len(before), 2)
        window._on_preferences(dataclasses.replace(window.prefs, theme="light"))
        self.assertEqual(list(window.home_page.cpu.grafica._values), before)

    def test_a_change_of_theme_tells_no_chart_that_went_with_it(self):
        from tests import geometry, pantalla
        from tests.interval import later
        with pantalla.Ventana(self.snapshot) as window:
            window.select_section("Gráficos")
            geometry.settle(self.app)
            # Alive in Python, as it is until the collector gets to it.
            old = window.graphics_page
            window._on_preferences(dataclasses.replace(window.prefs, theme="light"))
            window._on_sample(later(self.snapshot))
            self.assertFalse(shiboken6.isValid(old))

    def test_a_page_let_go_leaves_no_chart_to_tell(self):
        from PySide6.QtCore import QEvent

        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.graphics import GraphicsPage
        from silux.ui.pages.home import HomePage
        from tests.interval import later
        history = ChartHistory()
        palette, prefs = theme.palette_for(self.app, "dark"), Preferences().normalized()
        home = HomePage(palette, prefs, history)
        self.addCleanup(home.deleteLater)
        graphics = GraphicsPage(palette, prefs, history)
        home.apply(self.snapshot)
        graphics.apply(self.snapshot)
        # Home's chart of the graphics card's usage shows a series that one
        # of the graphics page's charts shows too.
        self.assertTrue(any(chart.startswith("graphics/") for chart in history._watchers))
        graphics.deleteLater()
        self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertFalse(shiboken6.isValid(graphics))
        home.apply(later(self.snapshot))
        self.assertFalse(any(chart.startswith("graphics/") for chart in history._watchers))


if __name__ == "__main__":
    unittest.main()
