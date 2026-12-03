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
