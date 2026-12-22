"""A Radeon's game clock is shown as that, and never as its maximum: in
Graphics, on Home and in the terminal. Which cards, in
`test_radeon_core_top.py`.
"""

import dataclasses
import time
import unittest

from silux import cli, gpu_figures, i18n, render
from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_radeon_core_top import MHZ, radeon

ROWS = ("gpu.clock.coremax", "gpu.clock.coregame", "gpu.clock.coretop")


def with_clocks(gpu, **changes):
    return dataclasses.replace(gpu, clocks=dataclasses.replace(gpu.clocks, **changes))


def unsure():
    """The same RX 7600 on a kernel where nothing tells which clock it is."""
    return with_clocks(radeon("i7-6700k"), core_max_kind="top_step")


def section_of(test, gpu):
    from silux.settings import Preferences
    from silux.ui import theme
    from silux.ui.pages.graphics import GpuSection, GraphicsPage
    from tests import qt

    page = GraphicsPage(theme.palette_for(qt.app(), "dark"), Preferences().normalized())
    test.addCleanup(page.deleteLater)
    page.apply(dataclasses.replace(shared_snapshot(EQUIPOS / "5800x3d"), gpus=(gpu,)))
    return page.findChildren(GpuSection)[0]


class TestGraphics(unittest.TestCase):

    def shown(self, section) -> dict:
        labels = {key: section.clocks.value_label(_(key)) for key in ROWS}
        return {key: label.full_text() for key, label in labels.items()
                if label.isVisibleTo(section)}

    def test_one_row_named_as_what_it_is(self):
        for gpu, row, text in ((radeon("5800x3d"), "gpu.clock.coregame", "2.52 GHz"),
                               (unsure(), "gpu.clock.coretop", "2.36 GHz"),
                               (radeon("ryzen9-3900x"), "gpu.clock.coremax", "2.66 GHz")):
            with self.subTest(row=row):
                self.assertEqual(self.shown(section_of(self, gpu)), {row: text})

    def test_what_it_is_on_hover(self):
        for gpu, row, tip in ((radeon("5800x3d"), "gpu.clock.coregame", "gpu.tip.coregame"),
                              (unsure(), "gpu.clock.coretop", "gpu.tip.coretop")):
            label = section_of(self, gpu).clocks.value_label(_(row))
            with self.subTest(row=row):
                self.assertIn(_(tip), label.toolTip())

    def test_the_units_stay_and_the_boost_is_still_what_lacks(self):
        figures = gpu_figures.of(radeon("5800x3d"))
        self.assertEqual(figures.shading_units, 4096)
        self.assertIsNone(figures.tflops)


class TestItsCurve(unittest.TestCase):
    """The axis' top was the game clock, and what went over it was drawn as
    a flat line along the edge."""

    def axis_after(self, gpu, *readings, guided: bool = False) -> tuple:
        section = section_of(self, gpu)
        chart = section.tile_clock.chart
        if guided:
            chart.set_guides(render.axis_figure, render.axis_figures)
        # After the sample the page was given, which its chart starts from.
        now = time.monotonic_ns()
        for second, mhz in enumerate(readings, start=1):
            section.record(with_clocks(gpu, core_hz=mhz * MHZ), at=now + second * 1_000_000_000)
        self.assertEqual(chart._values[-1], readings[-1] * MHZ)
        return chart._escala_visible(chart._values)

    def test_it_has_room_for_what_the_card_reaches(self):
        for guided in (False, True):
            with self.subTest(guided=guided):
                low, high = self.axis_after(radeon("5800x3d"), 500, 3315, 2400, guided=guided)
                self.assertEqual(low, 0)
                self.assertGreater(high, 3315 * MHZ)
                self.assertLess(high, 3315 * MHZ * 1.5, "nor flattened")

    def test_under_the_game_clock_that_is_its_top(self):
        self.assertEqual(self.axis_after(radeon("5800x3d"), 500, 2400), (0, 2520 * MHZ))

    def test_a_maximum_still_is_the_top(self):
        self.assertEqual(self.axis_after(radeon("ryzen9-3900x"), 500, 2670), (0, 2660 * MHZ))


class TestTheTerminal(unittest.TestCase):

    def rows(self, gpu) -> str:
        snapshot = dataclasses.replace(shared_snapshot(EQUIPOS / "5800x3d"), gpus=(gpu,))
        return cli.dump(snapshot, cli.Style(enabled=False), only=["graphics"])

    def test_the_game_clock_has_its_row(self):
        previous = i18n.current()
        self.addCleanup(i18n.set_language, previous)
        for gpu, row, top in ((radeon("5800x3d"), "cli.dump.gameclock", "2.52 GHz"),
                              (unsure(), "cli.dump.driverclock", "2.36 GHz")):
            for language in ("es", "en"):
                i18n.set_language(language)
                lines = self.rows(gpu).splitlines()
                core = next(l for l in lines if l.strip().startswith(_("gpu.clock.core") + " "))
                with self.subTest(row=row, language=language):
                    self.assertNotIn(top, core)
                    # On its line: a longer name than the column puts it under.
                    self.assertIn(top, next(l for l in lines if _(row) in l))

    def test_a_maximum_is_still_what_it_is_of(self):
        gpu = radeon("ryzen9-3900x")
        text = self.rows(gpu)
        self.assertIn(_("cli.dump.of").format(value=render.hz(gpu.clocks.core_hz),
                                              max="2.66 GHz"), text)
        self.assertNotIn(_("cli.dump.gameclock"), text)


class TestHome(unittest.TestCase):

    def figures(self, gpu):
        """With only a clock to show: a card whose driver gives no more."""
        from tests import pantalla

        bare = dataclasses.replace(gpu, busy_percent=None, temp_c=None, power_w=None)
        snapshot = dataclasses.replace(shared_snapshot(EQUIPOS / "5800x3d"), gpus=(bare,),
                                       first_reading=False)
        with pantalla.Ventana(snapshot) as window:
            pieces, _moulds, _at, chart = window.home_page._gpu_figures(snapshot)
        return pieces, chart

    def test_no_clock_is_of_the_game_clock(self):
        pieces, chart = self.figures(with_clocks(radeon("5800x3d"), core_hz=3315 * MHZ))
        self.assertEqual(pieces, ["3.31 GHz"])
        self.assertEqual(chart[2], (0.0, None))

    def test_a_maximum_still_is(self):
        pieces, chart = self.figures(with_clocks(radeon("ryzen9-3900x"), core_hz=2000 * MHZ))
        self.assertEqual(pieces, ["2.00 GHz", _("home.gpu.ofmax").format(max="2.66 GHz")])
        self.assertEqual(chart[2], (0.0, 2660 * MHZ))


class TestTheWords(unittest.TestCase):

    def test_neither_says_maximum(self):
        previous = i18n.current()
        self.addCleanup(i18n.set_language, previous)
        for language, wrong in (("es", "máx"), ("en", "max")):
            i18n.set_language(language)
            for key in ("gpu.clock.coregame", "gpu.clock.coretop",
                        "cli.dump.gameclock", "cli.dump.driverclock"):
                with self.subTest(language=language, key=key):
                    self.assertNotIn(wrong, _(key))


if __name__ == "__main__":
    unittest.main()
