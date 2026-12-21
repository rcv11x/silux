"""An AMD card whose driver doesn't publish a reading says why.

The first Polaris in the suite (an RX 550) showed ten dashes with nothing
said: hotspot, memory temperature, regulators, SoC and memory voltages,
throttle state, SoC clock, effective memory rate and its memory chips'
maker. Older AMD generations have no firmware telemetry: those never come,
they aren't unread. They were hidden and named at the foot; now each is
«—» with that why on hover. And its link ran at full speed
with half the lanes, which the note put down to idling.
"""

import unittest

from silux import render
from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, foto, shared_snapshot


def _section(f):
    from silux.ui.pages.graphics import GpuSection
    qt.app()
    manager = pantalla.Ventana(f)
    window = manager.__enter__()
    window.select_section("Gráficos")
    return manager, window.stack.currentWidget().findChildren(GpuSection)[0]


class TestAPolaris(unittest.TestCase):

    def setUp(self):
        self.f = shared_snapshot(EQUIPOS / "ryzen3-4100")
        self.gpu = self.f.gpus[0]
        self.manager, self.section = _section(self.f)

    def tearDown(self):
        self.manager.__exit__(None, None, None)

    def test_what_its_driver_doesnt_publish_is_dashed_with_its_why(self):
        # The card has them and amdgpu doesn't publish them: «—», the why on
        # hover. What it doesn't have (its video engine's
        # use, said in «Ahora mismo»; a second memory clock) stays hidden.
        silent = _("gpu.na.amd.silent").split("{")[0]
        for card, keys in ((self.section.sensors, ("gpu.sensor.state", "gpu.sensor.hotspot",
                                                   "gpu.sensor.vrgfx", "gpu.sensor.vsoc")),
                           (self.section.clocks, ("SoC",)),
                           (self.section.memory, ("gpu.vram.chips",))):
            for key in keys:
                with self.subTest(field=key):
                    value = card._values[_(key)]
                    self.assertTrue(value.isVisibleTo(self.section))
                    self.assertEqual(value.full_text(), "—")
                    self.assertIn(silent, value.toolTip())
        for card, key in ((self.section.sensors, "gpu.sensor.videouse"),
                          (self.section.clocks, "gpu.clock.memavg")):
            with self.subTest(field=key):
                self.assertFalse(card._values[_(key)].isVisibleTo(self.section))
        why = self.section.sensors._values[_("gpu.sensor.hotspot")].toolTip()
        for piece in ("gpu.na.piece.hotspot", "gpu.na.piece.vrs", "gpu.na.piece.state"):
            self.assertIn(_(piece), why)
        self.assertFalse(self.section.sensors_pie.text())
        # And what it does publish stays.
        for key in ("gpu.sensor.fan", "gpu.sensor.voltage"):
            self.assertTrue(self.section.sensors._values[_(key)].isVisibleTo(self.section))

    def test_a_link_at_full_speed_with_fewer_lanes_is_not_put_down_to_idling(self):
        self.assertTrue(self.gpu.link.fewer_lanes_at_full_speed)
        self.assertEqual(render.pcie_note(self.gpu.link), _("pcie.now.lanes").format(
            actual="PCIe 3.0 × 4", max="PCIe 3.0 × 8"))

    def test_a_zero_minimum_is_no_power_range(self):
        self.assertEqual(render.gpu_factory_power_limit(self.gpu), "35 W")


class TestAnAmdThatPublishesAll(unittest.TestCase):

    def test_nothing_hidden_nor_said(self):
        manager, section = _section(shared_snapshot(EQUIPOS / "5800x3d"))
        try:
            self.assertNotIn(_("gpu.na.amd.silent").split("{")[0], section.sensors_pie.text())
        finally:
            manager.__exit__(None, None, None)



class TestARegulatorItDoesPublish(unittest.TestCase):
    """An RX 7600 gives its graphics regulator's temperature and not the
    other two: the foot said «its driver doesn't publish its voltage
    regulators» under «Regulador gráfico: 35 °C»."""

    def test_the_foot_names_only_what_is_missing(self):
        f = shared_snapshot(EQUIPOS / "i7-6700k")
        index = next(i for i, g in enumerate(f.gpus) if g.vendor == "AMD")
        gpu = f.gpus[index]
        self.assertIsNotNone(gpu.vr_gfx_c)
        self.assertEqual((gpu.vr_soc_c, gpu.vr_memory_c), (None, None))
        from silux.ui.pages.graphics import GpuSection
        qt.app()
        with pantalla.Ventana(f) as window:
            window.select_section("Gráficos")
            section = window.stack.currentWidget().findChildren(GpuSection)[index]
            self.assertTrue(section.sensors._values[_("gpu.sensor.vrgfx")].isVisibleTo(section))
            # The why of the two it doesn't give, on their «—».
            why = section.sensors._values[_("gpu.sensor.vrsoc")].toolTip()
        self.assertNotIn(_("gpu.na.piece.vrs") + " ", why)
        self.assertIn(_("gpu.na.piece.vrs.rest"), why)

    def test_one_missing_is_named(self):
        import dataclasses

        from silux.ui.pages.graphics import unpublished
        f = shared_snapshot(EQUIPOS / "i7-6700k")
        gpu = next(g for g in f.gpus if g.vendor == "AMD")
        why = unpublished(dataclasses.replace(gpu, vr_soc_c=40.0))["sensors"]["gpu.sensor.vrmem"]
        self.assertIn(_("gpu.na.piece.vrmem"), why)
        self.assertNotIn(_("gpu.na.piece.vrs.rest"), why)

if __name__ == "__main__":
    unittest.main()
