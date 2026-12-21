"""NVIDIA's and Intel's calculated FP32 figure, from what their drivers give
and nothing else: NVIDIA's CUDA cores (NVML) and Intel's execution units
(i915), each by the clock it says. Neither driver gives ROPs or texture
units, so neither fill rate is worked out, and the units, read and not
calculated, are not repeated.

Checked against the makers' spec sheets: an RTX 4060 (3072 cores, 2460 MHz
boost) is 15.11 TFLOPS; an Iris Xe G7 (80 EUs, 1.30 GHz) 1.66.
"""

import dataclasses
import unittest

from silux import gpu_figures, render
from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def _gpu(dump, driver):
    return next(g for g in shared_snapshot(EQUIPOS / dump).gpus if g.driver == driver)


class TestNvidia(unittest.TestCase):
    """With the clock NVIDIA declares, as its spec sheet does, or none: the
    top of the curve NVML gives (3105 MHz on an RTX 4060) would say 19.1
    TFLOPS against NVIDIA's 15.1."""

    def gpu(self, **clocks):
        gpu = _gpu("i7-10700f", "nvidia")
        return dataclasses.replace(gpu, clocks=dataclasses.replace(gpu.clocks, **clocks))

    def test_with_the_declared_boost_as_the_spec_sheet(self):
        figures = gpu_figures.of(self.gpu(core_boost_hz=2_460_000_000))
        self.assertAlmostEqual(figures.tflops, 15.11, delta=0.01)
        rows = {field: tip for field, _value, tip in render.gpu_figure_rows(figures)}
        self.assertEqual(rows["gpu.field.fp32"], _("gpu.tip.fp32.boost").format(
            units=render.thousands(3072), ops=2, clock=render.hz(2_460_000_000)))

    def test_else_with_the_default_application_clock(self):
        figures = gpu_figures.of(self.gpu(core_default_app_hz=2_460_000_000))
        self.assertEqual(figures.clock_source, "application")
        rows = {field: tip for field, _value, tip in render.gpu_figure_rows(figures)}
        self.assertIn(render.hz(2_460_000_000), rows["gpu.field.fp32"])

    def test_with_neither_no_figure_and_never_the_top_clock(self):
        gpu = _gpu("i7-10700f", "nvidia")
        self.assertEqual(gpu.clocks.core_max_hz, 3_105_000_000)
        self.assertIsNone(gpu_figures.of(gpu))

    def test_only_the_fp32_row(self):
        figures = gpu_figures.of(self.gpu(core_boost_hz=2_460_000_000))
        self.assertEqual([f for f, _v, _t in render.gpu_figure_rows(figures)],
                         ["gpu.field.fp32"])


class TestIntel(unittest.TestCase):

    def test_its_units_by_sixteen_by_the_silicon_s_top_clock(self):
        figures = gpu_figures.of(_gpu("i5-1135g7", "i915"))
        self.assertEqual((figures.shading_units, figures.clock_hz), (80, 1_300_000_000))
        self.assertAlmostEqual(figures.tflops, 1.664, delta=0.001)

    def test_an_integrated_one_in_gigaflops(self):
        figures = gpu_figures.of(_gpu("i5-10400", "i915"))
        self.assertEqual(render.tflops(figures.tflops), "405 GFLOPS")


class TestOnThePage(unittest.TestCase):

    def test_said_to_be_calculated_with_its_clock_and_no_dashes(self):
        from silux.ui.pages.graphics import GpuSection
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "i5-1135g7")
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Gráficos")
            section = window.stack.currentWidget().findChildren(GpuSection)[0]
            values = {}
            for grid in section.findChildren(type(section.clocks)):
                values.update({k: v for k, v in grid._values.items()})
            fp32 = values[_("gpu.field.fp32")]
            self.assertTrue(fp32.isVisibleTo(section))
            self.assertEqual(fp32.full_text(), "1.7 TFLOPS")
            # Worked out, once under the card; with what clock, on its hover.
            self.assertNotIn("1.30 GHz", section.card_pie.text())
            self.assertIn("1.30 GHz", section.card_pie.toolTip())
            for field in ("gpu.field.units", "gpu.field.tmus", "gpu.field.pixels",
                          "gpu.field.texels"):
                self.assertFalse(values[_(field)].isVisibleTo(section), field)


if __name__ == "__main__":
    unittest.main()
