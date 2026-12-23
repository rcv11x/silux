"""Home's two big charts go from zero to a round figure, with that one, its
half and the zero written on the left and two quiet lines across, always at
the same heights: the room over a quiet curve reads as a chart's.

The cases: a usage, from 0 to 100; a graphics card that draws its power (an
Arc and an integrated Intel) or its clock, on their own scale; one that
changed from one to another; no point yet, and one alone; a scale that grows
and one that shrinks after a peak; a curve pinned at 100 %; a low chart and a
narrow one; 125 and 150 %. The small charts and the other pages' have none.
"""

import dataclasses
import unittest
from unittest import mock

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QFontMetrics, QImage, QPainter

from silux import render
from silux.charts import Series, guide_top
from silux.ui import theme, widgets
from silux.ui.pages.home import FROM_ZERO
from silux.ui.widgets import Sparkline
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot

USAGE, POWER, CLOCK = Series("test", "%"), Series("test/power", "W"), Series("test/clock", "Hz")


def _chart(series=USAGE, values=(10.0, 30.0, 20.0, 60.0, 40.0), limits=(0.0, 100.0),
           size=(520, 78), guides=True) -> Sparkline:
    chart = Sparkline(theme.palette_for(qt.app(), "dark"))
    chart.set_marked()
    if guides:
        chart.set_guides(render.axis_figure, render.axis_figures)
    chart.setMinimumHeight(1)
    chart.resize(*size)
    for value in values:
        chart.add(series, value, limits)
    chart.advance(1.0)
    return chart


def _guides(chart: Sparkline) -> list[tuple[float, str]]:
    return [(y, text) for y, text, _place in chart._guides_of(chart._base())]


def figures(chart: Sparkline) -> list[str]:
    return [text for _y, text in _guides(chart)]


class TestRoundFigures(unittest.TestCase):
    def test_itself_where_it_is_round_and_the_next_one_where_it_isnt(self):
        for high, top in ((100.0, 100.0), (1.0, 1.0), (0.5, 0.5), (15.0, 15.0), (2e9, 2e9),
                          (0.3, 0.3), (44.5, 50.0), (101.0, 120.0), (1.15e9, 1.2e9),
                          (950e6, 1e9), (99.0, 100.0), (0.031, 0.04)):
            with self.subTest(high=high):
                self.assertEqual(guide_top(high), top)

    def test_an_axis_even_for_nothing(self):
        for high in (0.0, -3.0, float("nan"), float("inf")):
            self.assertEqual(guide_top(high), 1.0)

    def test_written_with_no_decimal_they_dont_need(self):
        for value, unit, top, text in (
                (100.0, "%", 100.0, "100 %"), (0.0, "%", 100.0, "0 %"), (7.5, "W", 15.0, "7.5 W"),
                (20.0, "W", 20.0, "20 W"), (1.2e9, "Hz", 1.2e9, "1.2 GHz"),
                (600e6, "Hz", 600e6, "600 MHz"), (0.0, "Hz", 600e6, "0 MHz")):
            self.assertEqual(render.axis_figure(value, unit, top), text)

    def test_the_three_of_an_axis_in_one_unit(self):
        """«1.5 GHz» over «750 MHz» over «0 MHz» made the eye convert."""
        for top, said in ((1.5e9, ["1.5 GHz", "0.75 GHz", "0 GHz"]),
                          (1e9, ["1 GHz", "0.5 GHz", "0 GHz"]), (5e9, ["5 GHz", "2.5 GHz", "0 GHz"]),
                          (800e6, ["800 MHz", "400 MHz", "0 MHz"]), (100e6, ["100 MHz", "50 MHz", "0 MHz"])):
            self.assertEqual([render.axis_figure(top * share, "Hz", top) for share in (1, .5, 0)],
                             said)
            # What the figures' column keeps room for.
            self.assertLessEqual(set(said[:2]), set(render.axis_figures("Hz")))


class TestWhereTheyAre(unittest.TestCase):
    def test_at_nothing_half_and_all_of_a_usage(self):
        chart = _chart()
        rect = chart._recuadro()
        self.assertEqual(_guides(chart), [(rect.top(), "100 %"), (rect.center().y(), "50 %"),
                                          (rect.bottom(), "0 %")])

    def test_a_curve_at_100_is_on_its_guide(self):
        chart = _chart(values=[100.0] * 91)
        for point in chart._base()["points"]:
            self.assertEqual(point.y(), _guides(chart)[0][0])

    def test_a_power_has_its_own_scale_from_zero(self):
        for values, said in (((36.0, 44.5, 41.0), ["50 W", "25 W", "0 W"]),
                             ((0.31, 0.29, 0.33), ["1 W", "0.5 W", "0 W"]),
                             ((0.0, 0.0, 0.0), ["1 W", "0.5 W", "0 W"]),
                             ((150.0, 210.0), ["240 W", "120 W", "0 W"])):
            with self.subTest(values=values):
                self.assertEqual(figures(_chart(POWER, values, FROM_ZERO)), said)

    def test_a_clock_with_its_own_maximum_and_without_one(self):
        self.assertEqual(figures(_chart(CLOCK, (350e6, 600e6), (0.0, 1.15e9))),
                         ["1.2 GHz", "0.6 GHz", "0 GHz"])
        self.assertEqual(figures(_chart(CLOCK, (350e6, 600e6), FROM_ZERO)),
                         ["600 MHz", "300 MHz", "0 MHz"])

    def test_a_power_after_a_usage_leaves_its_scale(self):
        """The new series kept the 0 to 100 of the one before: 210 W, cut."""
        chart = _chart()
        for value in (150.0, 210.0):
            chart.add(POWER, value, FROM_ZERO)
        self.assertEqual(figures(chart), ["240 W", "120 W", "0 W"])

    def test_always_at_the_same_heights_whatever_the_scale(self):
        """And every point where its figure says, on each of its scales."""
        chart = _chart(POWER, (5.0, 6.0), FROM_ZERO)
        heights = [y for y, _text in _guides(chart)]
        scales = []
        for value in [6.0] * 5 + [100.0] * 5 + [6.0] * 95:
            chart.add(POWER, value, FROM_ZERO)
            self.assertEqual([y for y, _text in _guides(chart)], heights)
            top = float(figures(chart)[0].split()[0])
            if not scales or scales[-1] != top:
                scales.append(top)
            for point, shown in zip(chart._base()["points"], chart._base()["values"]):
                self.assertLessEqual(shown, top)
                self.assertAlmostEqual(
                    point.y(), heights[2] - shown / top * (heights[2] - heights[0]))
        # One step up with the peak and one down when it has gone.
        self.assertEqual(scales, [6.0, 100.0, 6.0])

    def test_from_the_first_point(self):
        self.assertEqual(figures(_chart(values=())), [])
        self.assertEqual(figures(_chart(values=(3.0,))), ["100 %", "50 %", "0 %"])
        self.assertEqual(figures(_chart(POWER, (3.0,), FROM_ZERO)), ["3 W", "1.5 W", "0 W"])


class TestTheyDontGetInTheWay(unittest.TestCase):
    def test_the_curve_never_enters_the_figures_column(self):
        for series, limits, values in ((USAGE, (0.0, 100.0), [50.0, 100.0] * 46),
                                       (POWER, FROM_ZERO, [75.0, 150.0] * 46)):
            with self.subTest(unit=series.unit):
                chart = _chart(series, values, limits)
                metrics = QFontMetrics(chart._guide_font())
                widest = max(metrics.horizontalAdvance(text) for text in figures(chart))
                shown = chart._base()["points"][chart._first_shown():]
                self.assertGreaterEqual(min(p.x() for p in shown), widest + 1)

    def test_nor_while_it_glides(self):
        """The oldest point goes out by the left, over the figures."""
        self.addCleanup(setattr, widgets.Glide, "on", widgets.Glide.on)
        widgets.Glide.on = True
        chart = _chart(values=[50.0] * 95)
        chart.add(USAGE, 50.0, (0.0, 100.0))
        chart.advance(0.3)

        def column(painted_curve: bool) -> QImage:
            image = QImage(chart.size(), QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.transparent)
            if painted_curve:
                chart.render(image)
            else:
                with mock.patch.object(Sparkline, "_draw_layer_to_the_end"):
                    chart.render(image)
            return image.copy(0, 0, int(chart._guide_room), image.height())
        self.assertEqual(column(True), column(False))

    def test_the_figures_fit_and_dont_touch(self):
        for height in range(20, 200):
            chart = _chart(size=(520, height))
            metrics = QFontMetrics(chart._guide_font())
            guides = chart._guides_of(chart._base())
            if not guides:
                # The three or none, and then the curve takes their column.
                self.assertLess(height, 60)
                self.assertEqual(chart._guide_room, 0.0)
                continue
            tops = [place.y() for _y, _text, place in guides]
            self.assertGreaterEqual(tops[0], 0.0)
            self.assertLess(tops[-1] + metrics.ascent(), height)
            for above, below in zip(tops, tops[1:]):
                self.assertGreater(below - above, metrics.capHeight() + 1)
            self.assertEqual(len(guides), 3)

    def test_a_narrow_chart_has_none_and_keeps_its_whole_width(self):
        chart = _chart(size=(100, 78))
        self.assertEqual(_guides(chart), [])
        self.assertEqual(chart._geometria(), _chart(size=(100, 78), guides=False)._geometria())

    def test_its_scale_is_the_same_with_the_column_or_without(self):
        """Without it, a clock at 350 MHz was drawn from -200 to 400 MHz, and
        on widening said «400 / 200 / 0 MHz» over that curve."""
        clocks = (350e6, 340e6, 350e6)
        narrow = _chart(CLOCK, clocks, None, size=(60, 78))
        wide = _chart(CLOCK, clocks, None)
        self.assertEqual(figures(narrow), [])
        self.assertNotEqual(figures(wide), [])
        self.assertEqual(narrow._base()["escala"], wide._base()["escala"])
        self.assertEqual(narrow._base()["escala"][0], 0.0)

    def test_one_crisp_line_at_every_scale(self):
        for scale in (1.0, 1.25, 1.5, 2.0):
            with self.subTest(scale=scale):
                chart = _chart(values=(1.0,) * 5)
                x = round(chart.width() * 0.5 * scale)
                image = QImage(round(chart.width() * scale), round(chart.height() * scale),
                               QImage.Format.Format_ARGB32)
                image.setDevicePixelRatio(scale)
                image.fill(Qt.GlobalColor.black)
                chart.render(image)
                rows = [y for y in range(round((chart.height() - 6) * scale))
                        if image.pixelColor(x, y) != image.pixelColor(x, 0)]
                self.assertEqual(len(rows), 2, rows)
                self.assertEqual(image.pixelColor(x, rows[0]), image.pixelColor(x, rows[1]))
                for row, (y, _text) in zip(rows, _guides(chart)):
                    self.assertLessEqual(abs(row + 0.5 - y * scale), 1.0)


class Paints(QObject):
    """How many times `watched` is painted from here on."""

    def __init__(self, watched):
        super().__init__()
        self.count = 0
        watched.installEventFilter(self)

    def eventFilter(self, _watched, event):  # noqa: N802
        self.count += event.type() == QEvent.Type.Paint
        return False


class TestTheyCostNothingAtRest(unittest.TestCase):
    def _a_second(self, guides: bool) -> tuple[int, int]:
        """How many times it repaints from a sample to the next, gliding at
        60 frames a second, and how many texts it lays out."""
        self.addCleanup(setattr, widgets.Glide, "on", widgets.Glide.on)
        widgets.Glide.on = True
        chart = _chart(values=[20.0, 25.0] * 46, guides=guides)
        chart.show()
        qt.app().processEvents()
        chart.add(USAGE, 22.0, (0.0, 100.0))
        qt.app().processEvents()
        paints = Paints(chart)
        with mock.patch.object(QPainter, "drawText") as texts:
            for frame in range(1, 61):
                chart.advance(frame / 60)
                qt.app().processEvents()
        qt.close_and_delete(chart)
        return paints.count, texts.call_count

    def test_no_more_repaints_and_no_text_laid_out_again(self):
        without, _none = self._a_second(False)
        with_them, texts = self._a_second(True)
        self.assertGreater(without, 0)
        self.assertLessEqual(with_them, without)
        self.assertEqual(texts, 0)

    def test_a_new_sample_on_the_same_scale_keeps_them(self):
        chart = _chart(POWER, (3.0, 4.0), FROM_ZERO)

        def drawn():
            guides = chart._guides_of(chart._base())
            return guides, chart._guide_figures(guides)
        guides, image = drawn()
        chart.add(POWER, 3.5, FROM_ZERO)
        self.assertIs(drawn()[0], guides)
        self.assertIs(drawn()[1], image)
        # On another scale, or at another size, the figures are drawn again.
        chart.add(POWER, 90.0, FROM_ZERO)
        self.assertIsNot(drawn()[1], image)
        image = drawn()[1]
        chart.resize(520, 90)
        self.assertEqual(drawn()[1].height(), 90)


class TestOnHome(unittest.TestCase):
    def _figures_on(self, dump: str):
        from tests import pantalla

        snapshot = shared_snapshot(EQUIPOS / dump)
        found = {}
        with pantalla.Ventana(snapshot) as window:
            window.resize(1366, 768)
            for second in (1, 2, 3):
                window._on_sample(dataclasses.replace(
                    snapshot, first_reading=False,
                    monotonic_ns=snapshot.monotonic_ns + second * 10**9))
            qt.app().processEvents()
            home = window.home_page
            for name in ("cpu", "gpu", "discos", "red"):
                found[name] = figures(getattr(home, name).grafica)
        return found

    def test_only_the_two_big_ones(self):
        """The other pages' are in `test_tile_guides.py`."""
        found = self._figures_on("5800x3d")
        self.assertEqual(found["gpu"], ["100 %", "50 %", "0 %"])
        self.assertEqual((found["discos"], found["red"]), ([], []))

    def test_a_card_that_draws_its_power(self):
        self.assertEqual(self._figures_on("ryzen7-5800x-arc-a770")["gpu"],
                         ["50 W", "25 W", "0 W"])
        self.assertEqual(self._figures_on("i5-10400-rapl")["gpu"], ["1 W", "0.5 W", "0 W"])

    def test_an_intel_that_draws_its_clock(self):
        self.assertEqual(self._figures_on("i5-10400")["gpu"],
                         ["1.2 GHz", "0.6 GHz", "0 GHz"])


if __name__ == "__main__":
    unittest.main()
