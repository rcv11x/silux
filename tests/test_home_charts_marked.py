"""Home's charts are marked more than the others (the closed design's A+):
half as tall again, with a halo round the point of now. The other pages'
charts stay as they were."""

import unittest
from unittest import mock

from PySide6.QtGui import QPainter, QPixmap

from silux.charts import Series
from silux.ui import theme
from silux.ui.widgets import Sparkline
from tests import qt

SERIES = Series("test", "%")


def _chart(marked: bool) -> Sparkline:
    chart = Sparkline(theme.palette_for(qt.app(), "dark"))
    if marked:
        chart.set_marked()
    chart.resize(300, 60)
    for value in (10.0, 30.0, 20.0, 60.0, 40.0):
        chart.add(SERIES, value, (0.0, 100.0))
    chart.advance(1.0)
    return chart


def _dots_at_the_end(chart: Sparkline) -> list[float]:
    """The radii of what is drawn on the point of now, as it is painted."""
    end = chart._base()["points"][-1]
    radii = []
    draw = QPainter.drawEllipse

    def counted(painter, centre, rx, *rest):
        if hasattr(centre, "x") and abs(centre.x() - end.x()) < 0.5:
            radii.append(rx)
        return draw(painter, centre, rx, *rest)

    with mock.patch.object(QPainter, "drawEllipse", counted):
        chart.render(QPixmap(chart.size()))
    return sorted(radii)


class TestMarked(unittest.TestCase):
    def test_half_as_tall_again(self):
        plain, marked = _chart(False), _chart(True)
        self.assertEqual(plain.minimumHeight(), theme.METRICS.chart_height)
        self.assertEqual(marked.minimumHeight(),
                         round(theme.METRICS.chart_height * Sparkline.MARKED_HEIGHT))

    def test_a_halo_round_the_point_of_now(self):
        plain, marked = _dots_at_the_end(_chart(False)), _dots_at_the_end(_chart(True))
        self.assertEqual(len(plain), 1)
        self.assertEqual(len(marked), 2)
        self.assertGreater(marked[-1], 2 * plain[-1])

    def test_the_halos_fit_inside_the_chart(self):
        """The point of now sat on the right edge, half its halo cut off."""
        chart = _chart(True)
        base = chart._base()
        end = base["points"][-1]
        self.assertLessEqual(end.x() + Sparkline.END_HALO, chart.width())
        highest = min(point.y() for point in base["points"])
        self.assertGreaterEqual(highest - Sparkline.PEAK_HALO, 0)


class TestTheLineEndsAtThePointOfNow(unittest.TestCase):
    """While a marked chart glides, its line stops at the point of now: the
    series ends a halo before the edge, and the new piece showed past the
    point, so the point seemed to lag behind the line."""

    def _past_the_point(self, marked: bool, phase: float, new: float = 90.0) -> int:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage

        from silux.ui.widgets import Glide

        self.addCleanup(setattr, Glide, "on", Glide.on)
        Glide.on = True
        chart = _chart(marked)
        chart.add(SERIES, new, (0.0, 100.0))
        chart.advance(phase)
        self.peak = chart._base()["pico"]
        edge = chart._base()["points"][-1].x()
        image = QImage(chart.size(), QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        # Only the curve: the point and its halo are what is compared with.
        with mock.patch.object(Sparkline, "_draw_end"):
            chart.render(image)
        # The top right corner is the chart's background: the curve is lower.
        # The axis runs edge to edge on purpose, and is left out.
        background = image.pixelColor(image.width() - 1, 0)
        above_the_axis = int(chart._recuadro().bottom()) - 2
        return sum(1 for x in range(int(edge) + 2, image.width())
                   for y in range(above_the_axis) if image.pixelColor(x, y) != background)

    def test_nothing_of_the_curve_past_the_point_while_it_glides(self):
        for phase in (0.0, 0.5, 0.9):
            with self.subTest(phase=phase):
                self.assertEqual(self._past_the_point(True, phase), 0)

    def test_at_rest_too(self):
        self.assertEqual(self._past_the_point(True, 1.0), 0)

    def test_a_peak_just_before_the_point_keeps_its_whole_halo(self):
        # 60 is the peak, one sample before a low point of now: while the new
        # one comes in, the peak sits on the point's column and its halo
        # reaches past it.
        drawn = self._past_the_point(True, 0.0, new=5.0)
        self.assertIsNotNone(self.peak)
        self.assertGreater(drawn, 0)


class TestOnlyHome(unittest.TestCase):
    def test_home_marks_its_charts_and_cpu_doesnt(self):
        from tests import pantalla
        from tests.test_equipos import EQUIPOS, shared_snapshot

        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            home = window.home_page.findChildren(Sparkline)
            cpu = window.cpu_page.findChildren(Sparkline)
            self.assertTrue(home and all(chart._marked for chart in home))
            self.assertTrue(cpu and not any(chart._marked for chart in cpu))


if __name__ == "__main__":
    unittest.main()
