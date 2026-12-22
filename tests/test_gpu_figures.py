"""The figures a GPU's spec sheet gives that are worked out from what the
driver reads: shading and texture units, FP32 TFLOPS and fill rates. The
card says once, under it, which are calculated and with what clock; each
figure's tooltip, how.

The formulas are checked against AMD's own spec sheets, with the boost
clock each one states: RX 9070 XT (64 CU, 2970 MHz) 48.7 TFLOPS; RX 9060 XT
(32 CU, 3130 MHz) 25.6; RX 7600 (32 CU, 2655 MHz) 21.75; RX 6600 (28 CU,
2491 MHz, RDNA 2, no dual issue) 8.93.
"""

import unittest

from silux import gpu_figures


class TestTheFormulas(unittest.TestCase):
    def test_amd_s_spec_sheets(self):
        for name, cus, isa, clock, tflops in (("RX 9070 XT", 64, "gfx1201", 2970, 48.7),
                                              ("RX 9060 XT", 32, "gfx1200", 3130, 25.6),
                                              ("RX 7600", 32, "gfx1102", 2655, 21.75),
                                              ("RX 6600", 28, "gfx1032", 2491, 8.93)):
            figures = gpu_figures.amd(cus, 64, isa, clock * 1_000_000)
            with self.subTest(card=name):
                self.assertEqual(figures.shading_units, cus * 64)
                self.assertEqual(figures.texture_units, cus * 4)
                self.assertAlmostEqual(figures.tflops, tflops, delta=0.05)

    def test_fill_rates_are_units_by_clock(self):
        figures = gpu_figures.amd(64, 128, "gfx1201", 2_520_000_000)
        self.assertAlmostEqual(figures.gigapixels, 128 * 2.52)
        self.assertAlmostEqual(figures.gigatexels, 256 * 2.52)

    def test_an_architecture_without_a_formula_gives_none(self):
        self.assertIsNone(gpu_figures.amd(64, 128, "gfx1301", 2_520_000_000))
        self.assertIsNone(gpu_figures.amd(64, 128, None, 2_520_000_000))
        self.assertIsNone(gpu_figures.amd(None, 128, "gfx1201", 2_520_000_000))
        self.assertIsNone(gpu_figures.amd(64, 128, None, 2_520_000_000, family=999))

    def test_the_family_where_no_library_names_the_isa(self):
        """Mesa names a Polaris «polaris10», not «gfx803»; amdgpu's own
        family (130, VI) says the same generation."""
        figures = gpu_figures.amd(32, 32, None, 1_284_000_000, family=130)
        self.assertEqual(figures.shading_units, 2048)
        self.assertAlmostEqual(figures.tflops, 2048 * 2 * 1.284 / 1000)
        # The ISA, when a library gives it, still decides.
        self.assertEqual(gpu_figures.amd(64, 64, "gfx1201", 2_970_000_000, family=130).operations, 4)


class TestOnThePage(unittest.TestCase):
    """A dedicated RDNA card's top driver step is not AMD's boost (2520
    against 2970 MHz on an RX 9070 XT): its TFLOPS and fill rates came out
    15 % under AMD's, so they don't show. Its units don't depend on a clock
    and stay. Before RDNA, and integrated, the top step is the boost."""

    def section_for(self, gpu_change=None, dump="5800x3d"):
        import dataclasses

        from silux.ui.pages.graphics import GpuSection
        from tests import geometry, pantalla, qt
        from tests.test_equipos import EQUIPOS, shared_snapshot

        app = qt.app()
        snapshot = shared_snapshot(EQUIPOS / dump)
        if gpu_change:
            gpus = list(snapshot.gpus)
            gpus[snapshot.working_gpu] = dataclasses.replace(
                gpus[snapshot.working_gpu], **gpu_change)
            snapshot = dataclasses.replace(snapshot, gpus=tuple(gpus))
        window = pantalla.Ventana(snapshot)
        opened = window.__enter__()
        self.addCleanup(window.__exit__, None, None, None)
        opened.select_section("Gráficos")
        geometry.settle(app)
        gpu = snapshot.gpus[snapshot.working_gpu]
        return gpu, opened.graphics_page.findChildren(GpuSection)[0]

    def test_a_dedicated_rdna_keeps_its_units_and_no_clock_figure(self):
        from silux import render
        from silux.i18n import _

        gpu, section = self.section_for()
        figures = gpu_figures.of(gpu)
        self.assertIsNone(figures.clock_hz)
        self.assertIsNone(figures.tflops)
        for field, value in (("gpu.field.units", figures.shading_units),
                             ("gpu.field.tmus", figures.texture_units)):
            label = section.card.value_label(_(field))
            with self.subTest(field=field):
                self.assertTrue(label.isVisibleTo(section))
                self.assertEqual(label.full_text(), render.thousands(value))
        # That they are worked out, said once under the card: without a
        # clock, these two and no clock in the sentence.
        line = section.card_pie.text()
        self.assertTrue(section.card_pie.isVisibleTo(section))
        self.assertEqual(line, render.gpu_figures_line(figures))
        self.assertNotIn("GHz", line)
        # The card has them and they can't be worked out without AMD's boost:
        # «—», the why on hover.
        for field in ("gpu.field.fp32", "gpu.field.pixels", "gpu.field.texels"):
            label = section.card.value_label(_(field))
            with self.subTest(field=field):
                self.assertTrue(label.isVisibleTo(section))
                self.assertEqual(label.full_text(), render.DASH)
                self.assertIn(_("gpu.na.amd.noboost"), label.toolTip())

    def test_before_rdna_every_figure_says_its_clock(self):
        """A Polaris tops at AMD's boost: all its figures show. An RX 580
        2048SP, with no library naming its ISA."""
        from silux import render
        from silux.i18n import _

        gpu, section = self.section_for(dump="xeon-e3-1270v2")
        self.assertIsNone(gpu.isa)
        figures = gpu_figures.of(gpu)
        self.assertEqual(figures.shading_units, 2048)
        clock = render.hz(figures.clock_hz)
        self.assertEqual(section.card.value_label(_("gpu.field.fp32")).full_text(),
                         render.tflops(figures.tflops))
        # What is worked out, said once under the card; the clock on its
        # hover, and in each figure's tooltip.
        line = section.card_pie.text()
        self.assertNotIn(clock, line)
        self.assertIn(clock, section.card_pie.toolTip())
        for field, name in (("gpu.field.fp32", "gpu.calculated.fp32"),
                            ("gpu.field.texels", "gpu.field.texels"),
                            ("gpu.field.pixels", "gpu.field.pixels")):
            with self.subTest(field=field):
                self.assertIn(_(name)[1:], line)
                self.assertIn(clock, section.card.value_label(_(field)).toolTip())

    def test_an_integrated_rdna_keeps_them(self):
        gpu, _section = self.section_for({"integrated": True})
        self.assertIsNotNone(gpu_figures.of(gpu).tflops)

if __name__ == "__main__":
    unittest.main()
