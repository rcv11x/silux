"""CPU's and Graphics' four charts start at zero and have three guides. The big
view a click opens keeps the scale of its own that it had.

The cases: a usage; a temperature in °C and in °F, over 100 °C and under zero;
a power with a limit, over it and without one (AMD's processors, an APU's
graphics); a clock, never on the driver's maximum; a hybrid, two graphics
cards, a card asleep, one with no sensors, no permissions, a virtual machine,
a Steam Deck; a laptop's screen, a narrow window and the largest letter. The
drives' and the network's tiles have none.
"""

import dataclasses
import pathlib
import random
import tempfile
import unittest
from collections import deque
from unittest import mock

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QFontMetrics, QImage

from silux import render
from silux.charts import Series, guided_ends
from silux.history_store import HistoryStore
from silux.settings import Preferences
from silux.ui import theme, widgets
from silux.ui.widgets import Sparkline, StatTile
from tests import geometry, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

FAHRENHEIT = render.shown_unit("°C", True)


def figures(chart: Sparkline) -> list[str]:
    return [text for _y, text, _place in chart._guides_of(chart._base())]


def later(snapshot, second: int, **changes):
    return dataclasses.replace(snapshot, first_reading=False, **changes,
                               monotonic_ns=snapshot.monotonic_ns + second * 10**9)


def ends(unit, low, high, limit=None, before=None, shown=(1.0, 0.0)):
    return guided_ends(unit, low, high, limit, before, shown)


class TestTheScale(unittest.TestCase):
    def test_a_usage_and_a_temperature_to_a_hundred(self):
        self.assertEqual(ends("%", 0.0, 3.0), (0.0, 100.0))
        self.assertEqual(ends("°C", 31.0, 44.0), (0.0, 100.0))
        self.assertEqual(ends("°C", 31.0, 104.0), (0.0, 120.0))

    def test_a_temperature_round_in_fahrenheit(self):
        for high, top in ((44.0, 200.0), (93.0, 200.0), (100.0, 240.0)):
            low, end = ends("°C", 20.0, high, shown=FAHRENHEIT)
            for value, read in ((low, 0.0), ((low + end) / 2, top / 2), (end, top)):
                self.assertAlmostEqual(render.in_temperature_unit(value, True), read)
                self.assertEqual(render.axis_figure(value, "°C", end, True), f"{read:.0f} °F")

    def test_under_zero_there_are_none(self):
        self.assertIsNone(ends("°C", -5.0, 20.0))
        # -5 °C is 23 °F.
        self.assertIsNotNone(ends("°C", -5.0, 20.0, shown=FAHRENHEIT))
        self.assertIsNone(ends("°C", -30.0, 20.0, shown=FAHRENHEIT))

    def test_a_power_to_its_limit_and_past_it(self):
        self.assertEqual(ends("W", 5.0, 48.0, limit=65.0), (0.0, 65.0))
        self.assertEqual(ends("W", 5.0, 65.0, limit=65.0), (0.0, 65.0))
        self.assertEqual(ends("W", 5.0, 118.0, limit=65.0), (0.0, 120.0))
        # It stays while what went past is in sight, and comes back after it.
        self.assertEqual(ends("W", 5.0, 90.0, limit=65.0, before=120.0), (0.0, 120.0))
        self.assertEqual(ends("W", 5.0, 60.0, limit=65.0, before=120.0), (0.0, 65.0))
        # A limit changed while it runs.
        self.assertEqual(ends("W", 5.0, 60.0, limit=100.0, before=65.0), (0.0, 100.0))

    def test_a_part_that_lives_at_its_limit_doesnt_move_it(self):
        """An hour of a card a little under its limit, with half a point of
        noise: the axis went from 340 to 400 W and back every two minutes."""
        for unit, usual, shown in (("W", 340.0, (1.0, 0.0)), ("W", 65.0, (1.0, 0.0)),
                                   ("°C", 100.0, (1.0, 0.0)),
                                   ("°C", render.in_temperature_unit(93.0) + 1 / 3, FAHRENHEIT)):
            for share in (0.985, 0.99, 1.0):
                noise = random.Random(5)
                seen, before, tops = deque(maxlen=45), None, []
                for _second in range(3600):
                    seen.append(usual * noise.gauss(share, 0.005))
                    before = ends(unit, min(seen), max(seen), limit=usual, before=before,
                                  shown=shown)[1]
                    self.assertLessEqual(max(seen), before)
                    tops.append(round(before, 6))
                changes = sum(a != b for a, b in zip(tops, tops[1:]))
                with self.subTest(unit=unit, usual=usual, share=share):
                    self.assertLessEqual(changes, 1)

    def test_past_its_limit_it_comes_back_once_well_under(self):
        high = [340.0, 341.0, 330.0, 324.0, 322.9, 339.0, 340.0, 341.0]
        before, tops = None, []
        for need in high:
            before = ends("W", 5.0, need, limit=340.0, before=before)[1]
            tops.append(before)
        self.assertEqual(tops, [340.0, 400.0, 400.0, 400.0, 340.0, 340.0, 340.0, 400.0])
        # A limit lowered with the points close under the new one, or past it:
        # the end of before was a limit too, not a scale that went past.
        self.assertEqual(ends("W", 5.0, 196.0, limit=200.0, before=340.0), (0.0, 200.0))
        self.assertEqual(ends("W", 5.0, 210.0, limit=200.0, before=340.0), (0.0, 240.0))

    def test_without_a_limit_a_round_figure_over_what_was_measured(self):
        for unit, high, top in (("W", 27.8, 30.0), ("W", 30.0, 40.0), ("W", 0.3, 1.0),
                                ("W", 0.0, 1.0), ("Hz", 4.55e9, 5e9), ("Hz", 5e9, 6e9),
                                ("Hz", 0.0, 100e6), ("Hz", 2.97e9, 4e9)):
            with self.subTest(unit=unit, high=high):
                self.assertEqual(ends(unit, 0.0, high), (0.0, top))
                self.assertGreater(top, high)

    def test_a_limit_is_only_a_powers(self):
        self.assertEqual(ends("Hz", 0.0, 2.4e9, limit=2.52e9), (0.0, 3e9))

    def test_it_grows_at_once_and_shrinks_late(self):
        top, tops = None, []
        for high in (900e6, 4.5e9, 2.6e9, 2.2e9, 1.0e9):
            top = ends("Hz", 0.0, high, before=top)[1]
            tops.append(top / 1e9)
        self.assertEqual(tops, [1.0, 5.0, 5.0, 5.0, 1.2])

    def test_a_limits_figures(self):
        for limit, said in ((340.0, ["340 W", "170 W", "0 W"]), (65.0, ["65 W", "32.5 W", "0 W"]),
                            (253.0, ["253 W", "126 W", "0 W"]), (2.5, ["2.5 W", "1.25 W", "0 W"])):
            self.assertEqual([render.axis_figure(limit * share, "W", limit)
                              for share in (1, .5, 0)], said)


class _Windows(unittest.TestCase):
    def window(self, size=(1920, 1080), letter="normal", **preferences):
        from silux.ui.app import MainWindow

        self.addCleanup(qt.reset_theme)
        prefs = Preferences(window_width=size[0], window_height=size[1], font_scale=letter,
                            **preferences).normalized()
        theme.apply(qt.app(), "dark", "normal", theme.letter_size(letter, *size))
        window = MainWindow(prefs)
        window.resize(*size)
        window.show()
        self.addCleanup(qt.close_and_delete, window)
        return window

    def shown(self, window, dump, page="Gráficos", card=None, seconds=3, change=None):
        """The figures of each tile in sight of that page, after some
        samples of a dump."""
        snapshot = shared_snapshot(EQUIPOS / dump)
        if change is not None:
            snapshot = change(snapshot)
        window.select_section(page)
        for second in range(1, seconds + 1):
            window._on_sample(later(snapshot, second))
        geometry.settle(qt.app(), 6)
        live = window.cpu_page.live if page == "CPU" else window.graphics_page._sections[
            snapshot.working_gpu if card is None else card]
        return {name: figures(tile.chart) for name, tile in vars(live).items()
                if name.startswith("tile_") and tile.isVisibleTo(window)}


PERCENT = ["100 %", "50 %", "0 %"]
DEGREES = ["100 °C", "50 °C", "0 °C"]


class TestThePages(_Windows):
    def test_a_processor_with_no_limit_read(self):
        shown = self.shown(self.window(), "5800x3d", "CPU")
        self.assertEqual(shown["tile_freq"], ["5 GHz", "2.5 GHz", "0 GHz"])
        self.assertEqual(shown["tile_temp"], DEGREES)
        self.assertEqual(shown["tile_power"], ["30 W", "15 W", "0 W"])

    def test_an_intels_power_to_its_limit(self):
        shown = self.shown(self.window(), "i5-10400-turbo-diciembre", "CPU")
        self.assertEqual(shown["tile_power"], ["65 W", "32.5 W", "0 W"])

    def test_a_hybrid(self):
        shown = self.shown(self.window(), "i9-12900k", "CPU", change=lambda s: (
            dataclasses.replace(s, cpu=dataclasses.replace(s.cpu, usage_percent=12.0))))
        self.assertEqual((shown["tile_usage"], shown["tile_temp"]), (PERCENT, DEGREES))
        self.assertTrue(shown["tile_freq"])

    def test_a_radeon_and_the_card_beside_an_apu(self):
        self.assertEqual(self.shown(self.window(), "5800x3d"), {
            "tile_usage": PERCENT, "tile_temp": DEGREES,
            "tile_power": ["340 W", "170 W", "0 W"], "tile_clock": self._clock("5800x3d")})
        for card in (0, 1):
            shown = self.shown(self.window(), "ryzen5-5600g-rx5500xt", card=card)
            self.assertEqual(shown["tile_temp"], DEGREES)
            if "tile_power" in shown:
                self.assertEqual(shown["tile_power"], ["121 W", "60.5 W", "0 W"])

    def _clock(self, dump):
        clock = shared_snapshot(EQUIPOS / dump).gpus[0].clocks.core_hz
        top = guided_ends("Hz", clock, clock)[1]
        return [render.axis_figure(top * share, "Hz", top) for share in (1, .5, 0)]

    def test_an_apus_own_graphics_power_has_no_limit(self):
        shown = self.shown(self.window(), "ryzen-ai9-hx370")
        self.assertEqual(shown["tile_power"], ["2.4 W", "1.2 W", "0 W"])

    def test_a_steam_deck(self):
        shown = self.shown(self.window(), "custom-apu-0405")
        self.assertEqual((shown["tile_usage"], shown["tile_temp"]), (PERCENT, DEGREES))

    def test_with_nothing_read_nothing_is_written(self):
        """No permissions, no sensors, a card asleep, a virtual machine."""
        for dump, page, card in (("atom-n470", "Gráficos", 0), ("i7-9700t", "Gráficos", 0),
                                 ("i7-3517u", "Gráficos", 1), ("qemu-kvm", "Gráficos", 0),
                                 ("ryzen7-5800x-nouveau", "Gráficos", 0)):
            with self.subTest(dump=dump):
                for name, said in self.shown(self.window(), dump, page, card).items():
                    self.assertEqual(said, [], name)

    def test_in_fahrenheit(self):
        for page in ("CPU", "Gráficos"):
            shown = self.shown(self.window(temperature_unit="f"), "5800x3d", page)
            self.assertEqual(shown["tile_temp"], ["200 °F", "100 °F", "0 °F"])

    def test_the_drives_and_the_network_have_none(self):
        window = self.window()
        self.shown(window, "5800x3d", "CPU")
        for page in ("Almacenamiento", "Red"):
            window.select_section(page)
            tiles = window.stack.currentWidget().findChildren(StatTile)
            self.assertTrue(tiles)
            self.assertTrue(all(tile.chart._guide_figure is None for tile in tiles))


class TestUnderZeroAndBack(unittest.TestCase):
    def test_no_guides_while_it_is_and_the_usual_scale_after(self):
        """A card in the frost: under zero, the axis of its own points and
        nothing written; above it again, the usual one, not one kept from
        there."""
        chart = Sparkline(theme.palette_for(qt.app(), "dark"), widgets.TILE_SAMPLES)
        self.addCleanup(qt.close_and_delete, chart)
        chart.set_guides(render.axis_figure, render.axis_figures, lambda: (1.0, 0.0))
        chart.setMinimumHeight(1)
        chart.resize(320, 69)
        series = Series("card/temp", "°C")

        def after(*values):
            for value in values:
                chart.add(series, value)
            return chart._base()["escala"], figures(chart)
        self.assertEqual(after(5.0, 12.0), ((0.0, 100.0), DEGREES))
        room = chart._guide_room
        (low, high), said = after(-8.0, -7.0)
        self.assertLess(low, -8.0)
        self.assertLess(high, 50.0)
        self.assertEqual(said, [])
        self.assertEqual(after(*[4.0] * 46), ((0.0, 100.0), DEGREES))
        self.assertEqual(chart._guide_room, room)

    def test_a_scale_of_before_the_frost_isnt_taken_up_again(self):
        """Both ways, each kind of axis starts afresh."""
        chart = Sparkline(theme.palette_for(qt.app(), "dark"), 5)
        self.addCleanup(qt.close_and_delete, chart)
        chart.set_guides(render.axis_figure, render.axis_figures, lambda: (1.0, 0.0))
        seen = []
        with mock.patch.object(widgets, "guided_ends", side_effect=lambda *a: (
                seen.append(a[4]), guided_ends(*a))[1]):
            for value in (110.0, 111.0, -8.0, *[20.0] * 7):
                chart.add(Series("card/temp", "°C"), value)
                chart._base()
        # 120 °C while it was, and nothing on the first sample back.
        self.assertIn(120.0, seen)
        back = next(n for n, before in enumerate(seen) if n > 3 and before is not None)
        self.assertIsNone(seen[back - 1])
        self.assertEqual(seen[back], 100.0)


class TestBackInTimeWithTheWheel(_Windows):
    """The curve is of means and the figure at its peak the highest sample."""

    NOW = 1_800_000_000.0

    def _chart(self, guided: bool, watts=150.0, peak=430.0, back_at=120, size=(320, 69)):
        """Five minutes of a power with one second far over it."""
        store = HistoryStore(pathlib.Path(tempfile.mkdtemp(prefix="silux-tile-wheel-")),
                             clock=lambda: self.NOW)
        self.addCleanup(store.close)
        series = Series("card/power", "W")
        for back in range(300, 0, -1):
            store.record(series.key, series.unit, peak if back == back_at else watts,
                         self.NOW - back)
        chart = Sparkline(theme.palette_for(qt.app(), "dark"), widgets.TILE_SAMPLES)
        self.addCleanup(qt.close_and_delete, chart)
        chart.set_formatter(render.watts)
        if guided:
            chart.set_guides(render.axis_figure, render.axis_figures, lambda: (1.0, 0.0))
        chart.setMinimumHeight(1)
        chart.resize(*size)
        chart.add(series, watts, (0.0, 340.0))
        for patch in (mock.patch.object(chart, "_store", lambda: store),
                      mock.patch.object(widgets.time, "time", lambda: self.NOW)):
            patch.start()
            self.addCleanup(patch.stop)
        chart._span = 1
        chart._escala = None
        chart._told(new_point=False)
        return chart

    def test_the_peak_is_where_the_scale_says(self):
        chart = self._chart(True)
        base = chart._base()
        self.assertEqual(figures(chart), ["500 W", "250 W", "0 W"])
        peak, rect = base["pico"], base["rect"]
        self.assertEqual(peak["texto"], "430 W")
        self.assertAlmostEqual((rect.bottom() - peak["punto"].y()) / rect.height(), 430 / 500)
        # The curve stays the means', and its mark is drawn over it.
        self.assertGreater(base["points"][peak["indice"]].y(), peak["punto"].y() + 10)
        circles = []
        with mock.patch.object(widgets.QPainter, "drawEllipse",
                               lambda _painter, at, rx, _ry: circles.append(at)):
            chart.render(QImage(chart.size(), QImage.Format.Format_ARGB32))
        self.assertIn(peak["punto"], circles)
        self.assertNotIn(base["points"][peak["indice"]], circles)

    def test_without_a_scale_beside_it_as_it_was(self):
        chart = self._chart(False)
        base = chart._base()
        self.assertEqual(base["escala"], (0.0, 340.0))
        self.assertEqual(base["pico"]["punto"], base["points"][base["pico"]["indice"]])

    def test_its_figure_stays_out_of_the_scales_column(self):
        """A peak at the oldest edge, whose figure is centred over it."""
        for size in ((320, 91), (230, 91)):
            chart = self._chart(True, peak=200.0, back_at=298, size=size)
            peak = chart._base()["pico"]
            self.assertLess(peak["punto"].x() - peak["caja"].width() / 2, chart._guide_room)
            self.assertLess(peak["caja"].bottom(), peak["punto"].y())
            self.assertGreater(chart._guide_room, 0)
            self.assertIsNotNone(peak["caja"])
            self.assertGreaterEqual(peak["caja"].left(), chart._guide_room)


class TestTheirHeight(_Windows):
    def _heights(self, size, letter="normal"):
        """The height all of them have, on both pages, once seen level."""
        window, heights = self.window(size, letter), set()
        for page in ("CPU", "Gráficos"):
            self.shown(window, "5800x3d", page)
            live = window.cpu_page.live if page == "CPU" else window.graphics_page._sections[0]
            charts = [tile.chart for tile in live.tiles if tile.isVisibleTo(window)]
            self.assertEqual(len(charts), 4)
            self.assertEqual(len({chart.mapTo(live, chart.rect().topLeft()).y()
                                  for chart in charts}), 1, "not level")
            heights |= {chart.height() for chart in charts}
        self.assertEqual(len(heights), 1)
        return heights.pop()

    def test_as_it_was_on_a_laptops_screen_and_taller_above(self):
        one = theme.NORMAL.chart_height
        self.assertEqual(self._heights((1366, 768)), one)
        tall = self._heights((1920, 1080))
        self.assertGreater(tall, 2.5 * one)
        # A 1080p screen's window maximised, with its bar and its title.
        self.assertEqual(self._heights((1920, 1000)), tall)
        self.assertEqual(self._heights((2560, 1440)), tall)

    def test_the_scale_grows_with_the_letter_and_the_density(self):
        def scale(size=(1920, 1000), letter="normal", density="normal"):
            from silux.ui.app import MainWindow
            prefs = Preferences(density=density, font_scale=letter).normalized()
            theme.apply(qt.app(), "dark", prefs.density, theme.letter_size(letter, *size))
            window = MainWindow(prefs)
            window.resize(*size)
            window.show()
            self.addCleanup(qt.close_and_delete, window)
            self.shown(window, "5800x3d", "CPU")
            found = {round(tile.chart._recuadro().height()) for tile in window.cpu_page.live.tiles
                     if tile.isVisibleTo(window)}
            self.assertEqual(len(found), 1)
            return found.pop()
        self.addCleanup(qt.reset_theme)
        self.assertEqual(scale(), 68)
        self.assertLess(scale(density="compact"), 68)
        self.assertGreater(scale(density="spacious"), 68)
        self.assertGreater(scale(letter="grande"), 68)

    def test_a_card_that_comes_later_is_as_tall(self):
        """An external one plugged in with the page open."""
        window = self.window()
        two = shared_snapshot(EQUIPOS / "ryzen5-5600g-rx5500xt")
        window.select_section("Gráficos")
        window._on_sample(later(dataclasses.replace(two, gpus=two.gpus[:1]), 1))
        geometry.settle(qt.app(), 4)
        window._on_sample(later(two, 2))
        geometry.settle(qt.app(), 4)
        first, second = window.graphics_page._sections
        heights = {tile.chart.minimumHeight() for tile in (*first.tiles, *second.tiles)}
        self.assertEqual(len(heights), 1)
        self.assertGreater(heights.pop(), theme.NORMAL.chart_height)

    def test_the_upper_figure_is_level_with_its_line_and_off_the_text_above(self):
        window = self.window()
        self.shown(window, "5800x3d")
        for tile in window.graphics_page._sections[0].tiles:
            chart = tile.chart
            guides = chart._guides_of(chart._base())
            metrics = QFontMetrics(chart._guide_font())
            # The three, the zero too: it sat four pixels over its own.
            for line, text, place in guides:
                middle = place.y() + metrics.ascent() - metrics.capHeight() / 2
                self.assertAlmostEqual(middle, line, delta=0.1, msg=text)
                # Whole inside the chart.
                self.assertLess(place.y() + metrics.ascent(), chart.height())
            first, second, third = (line for line, _text, _place in guides)
            self.assertAlmostEqual(second - first, third - second)
            place = guides[0][2]
            # From the foot of the line above to the top of its digits.
            above = (chart.mapTo(tile, QPoint(0, 0)).y() - tile.detail.geometry().bottom()
                     + place.y() + metrics.ascent() - metrics.capHeight())
            self.assertGreaterEqual(above, 5 + widgets.GUIDED_TILE_AIR)

    def test_the_four_axes_are_level(self):
        """Also of the one with nothing read: an Intel's usage, which asks for
        permissions, had its own five pixels under the others'."""
        for size in ((1920, 1080), (1600, 900), (1366, 768)):
            with self.subTest(size=size):
                window = self.window(size)
                shown = self.shown(window, "i5-10400")
                section = window.graphics_page._sections[0]
                self.assertEqual(shown["tile_usage"], [])
                tiles = [tile for tile in section.tiles if tile.isVisibleTo(window)]
                self.assertEqual(len(tiles), 4)
                self.assertEqual(len({
                    tile.chart.mapTo(section, tile.chart._recuadro().bottomLeft().toPoint()).y()
                    for tile in tiles}), 1)

    def test_the_four_or_none_of_them(self):
        """At 1280x1024 a clock's figures didn't fit and the other three's
        did: one chart with another scale among the four."""
        found = set()
        for size, letter in (((1080, 1000), "normal"), ((1280, 1024), "normal"),
                             ((1360, 1000), "normal"), ((1440, 900), "grande"),
                             ((1600, 900), "máximo"), ((1920, 1000), "normal")):
            with self.subTest(size=size, letter=letter):
                shown = self.shown(self.window(size, letter), "5800x3d")
                self.assertEqual(len(shown), 4)
                self.assertEqual(len({bool(said) for said in shown.values()}), 1, shown)
                found.add(bool(shown["tile_usage"]))
        self.assertEqual(found, {True, False})

    def test_three_or_none(self):
        for size, letter in (((1366, 768), "normal"), ((900, 680), "normal"),
                             ((640, 1000), "normal"), ((1000, 1000), "máximo"),
                             ((1366, 900), "normal"), ((1920, 1080), "máximo")):
            with self.subTest(size=size, letter=letter):
                window = self.window(size, letter)
                for name, said in self.shown(window, "5800x3d").items():
                    self.assertIn(len(said), (0, 3), name)
                tiles = window.graphics_page._sections[0].tiles
                for tile in tiles:
                    if not figures(tile.chart):
                        self.assertEqual(tile.chart._guide_room, 0.0)

    def test_the_curve_stays_out_of_the_figures(self):
        window = self.window()
        self.shown(window, "5800x3d", seconds=60)
        for tile in window.graphics_page._sections[0].tiles:
            with mock.patch.object(widgets.Glide, "on", True):
                tile.chart.advance(0.4)

                def column():
                    image = QImage(tile.chart.size(), QImage.Format.Format_ARGB32)
                    image.fill(Qt.GlobalColor.transparent)
                    tile.chart.render(image)
                    return image.copy(0, 0, int(tile.chart._guide_room), image.height())
                painted = column()
                with mock.patch.object(Sparkline, "_draw_curve"):
                    tile.chart._layers.forget()
                    self.assertEqual(painted, column())
                tile.chart._layers.forget()
            points = tile.chart._base()["points"][tile.chart._first_shown():]
            self.assertGreaterEqual(min(p.x() for p in points), tile.chart._guide_room)
            peak = tile.chart._base()["pico"]
            if peak and peak["caja"] is not None:
                self.assertGreaterEqual(peak["caja"].left(), tile.chart._guide_room)


if __name__ == "__main__":
    unittest.main()
