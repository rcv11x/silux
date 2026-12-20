"""The Monitors table's refresh is the one in use, as its resolution is the
mode in use; what the monitor's EDID declares goes to its tooltip. A TV at
60 Hz read «49–76 Hz», the range its EDID declares."""

import unittest

from silux import render
from silux.i18n import _
from silux.model import Display, Edid
from silux.ui.pages.graphics import GpuSection
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheText(unittest.TestCase):
    def test_in_use_with_the_range_in_the_tooltip(self):
        tv = Display(connector="HDMI-A-1", connected=True, active_refresh_hz=60.0,
                     monitor=Edid(refresh_min_hz=49, refresh_max_hz=76))
        self.assertEqual(render.display_refresh(tv),
                         ("60 Hz", _("gpu.display.refresh.range").format(rango="49–76 Hz")))

    def test_a_modes_clock_is_its_whole_number_when_it_is_a_hair_off(self):
        for hz, shown in ((239.97, "240 Hz"), (143.98, "144 Hz"), (59.94, "59.94 Hz"),
                          (164.55, "164.55 Hz")):
            with self.subTest(hz=hz):
                display = Display(connector="DP-1", connected=True, active_refresh_hz=hz)
                self.assertEqual(render.display_refresh(display)[0], shown)

    def test_without_a_mode_in_use_the_edids_is_marked(self):
        """The column mixed the refresh in use with what a monitor supports,
        unsaid: «24–120 Hz» beside «60 Hz». Marked, as the resolution marks
        its preferred one."""
        ranged = Display(connector="HDMI-A-1", connected=True,
                         monitor=Edid(refresh_min_hz=24, refresh_max_hz=120))
        self.assertEqual(render.display_refresh(ranged),
                         (_("gpu.display.refresh.supports").format(rango="24–120 Hz"),
                          _("gpu.display.refresh.range").format(rango="24–120 Hz")))
        self.assertEqual(render.display_refresh(ranged)[0], "24–120 Hz (admite)")
        native = Display(connector="eDP-1", connected=True, monitor=Edid(native_refresh_hz=60.0))
        self.assertEqual(render.display_refresh(native)[0], "60 Hz (la preferida)")
        self.assertEqual(render.display_refresh(Display(connector="DP-1", connected=True)),
                         (render.DASH, ""))


class TestACellsOwnTooltip(unittest.TestCase):
    def test_it_goes_back_to_its_rows_when_it_has_none(self):
        from silux.ui.widgets import Table

        qt.app()
        table = Table(["A", "B"])
        self.addCleanup(table.deleteLater)
        table.set_rows([("a", "b")], tooltips=["the row"], cell_tips={(0, 1): "the cell"})
        self.assertEqual([c.toolTip() for c in table._cells[0]], ["the row", "the cell"])
        table.set_rows([("a", "b")], tooltips=["the row"])
        self.assertEqual([c.toolTip() for c in table._cells[0]], ["the row", "the row"])


class TestOnThePage(unittest.TestCase):
    def test_the_5800x3ds_monitors(self):
        from silux.ui.pages.graphics import DISPLAY_HEADERS

        qt.app()
        # Dumped with both monitors on: at night they were asleep.
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d-noviembre")) as window:
            window.select_section("Gráficos")
            table = window.graphics_page.findChildren(GpuSection)[0].displays
            column = DISPLAY_HEADERS.index("gpu.display.refresh")
            cells = {row[0].full_text(): row[column] for row in table._cells}
            self.assertEqual(cells["DP-1"].full_text(), "240 Hz")
            self.assertEqual(cells["DP-1"].toolTip(),
                             _("gpu.display.refresh.range").format(rango="48–240 Hz"))
            self.assertEqual(cells["DP-2"].full_text(), "144 Hz")

    def test_an_output_without_a_mode_in_use(self):
        """The 7800X3D's TV, plugged in and sent no picture: no mode in use,
        so its resolution is the preferred one and its refresh what it
        supports, both marked."""
        from silux.ui.pages.graphics import DISPLAY_HEADERS

        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "7800x3d")) as window:
            window.select_section("Gráficos")
            table = window.graphics_page.findChildren(GpuSection)[0].displays
            rows = {row[0].full_text(): row for row in table._cells}
            res = DISPLAY_HEADERS.index("gpu.display.res")
            refresh = DISPLAY_HEADERS.index("gpu.display.refresh")
            self.assertEqual(rows["HDMI-A-1"][res].full_text(), "3840 × 2160 (la preferida)")
            self.assertEqual(rows["HDMI-A-1"][refresh].full_text(), "24–120 Hz (admite)")


if __name__ == "__main__":
    unittest.main()
