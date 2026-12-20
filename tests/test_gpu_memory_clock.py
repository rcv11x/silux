"""A Radeon's memory clock as GPU-Z and TechPowerUp give it, the same in
the clock tile and in Clocks: the RX 9070 XT's tile read «memoria 2.50 GHz»
and its Clocks «1.26 GHz». amdgpu gives GDDR6's clock as its data rate over
16 (1258 MHz); GPU-Z, over 8 (2518 MHz, «20.1 Gbps effective»)."""

import unittest

from silux import render
from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheRadeonsMemoryClock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        qt.app()
        cls.snapshot = shared_snapshot(EQUIPOS / "5800x3d-noviembre")

    def test_on_its_page(self):
        gpu = self.snapshot.gpus[0]
        self.assertEqual((gpu.memory.kind, gpu.clocks.memory_hz), ("GDDR6", 1_258_000_000))
        with pantalla.Ventana(self.snapshot) as window:
            window.select_section("Gráficos")
            qt.app().processEvents()
            section = window.stack.currentWidget()._sections[0]
            clocks = section.clocks._values
            self.assertEqual(clocks[_("gpu.clock.memory")].full_text(),
                             _("gpu.clock.memrate").format(clock="2516 MHz", rate="20.1 Gb/s"))
            self.assertEqual(clocks[_("gpu.clock.memmax")].full_text(),
                             _("gpu.clock.memrate").format(clock="2516 MHz", rate="20.1 Gb/s"))
            self.assertEqual(section.tile_clock.detail.full_text(),
                             _("gpu.tile.memclock").format(valor="2516 MHz"))

    def test_the_maximum_carries_its_rate_like_the_current_one(self):
        """An RX 7600 read «Memoria: 192 MHz · 1.5 Gbps efectivos» and
        «Memoria (máximo): 2248 MHz»: the same clock, written two ways."""
        snapshot = shared_snapshot(EQUIPOS / "i7-6700k")
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Gráficos")
            qt.app().processEvents()
            page = window.stack.currentWidget()
            index = next(i for i, g in enumerate(snapshot.gpus) if g.vendor == "AMD")
            clocks = page._sections[index].clocks._values
            self.assertEqual(clocks[_("gpu.clock.memmax")].full_text(),
                             _("gpu.clock.memrate").format(clock="2248 MHz", rate="18.0 Gb/s"))

    def test_an_nvidia_stays_as_nvidia_smi_gives_it(self):
        gpu = next(g for g in shared_snapshot(EQUIPOS / "i7-12700kf").gpus
                   if g.vendor == "NVIDIA")
        self.assertEqual(render.gpu_memory_clock(gpu, gpu.clocks.memory_hz, rate=True),
                         render.hz(gpu.clocks.memory_hz))


class TestTheSameFigureEverywhere(unittest.TestCase):
    """An RX 7800 XT said «Memoria: 912 MHz» in Clocks, «Memoria · 456 MHz»
    in Sensors and «96 · ▸456 · 772 · 1218 MHz» in its steps: the same
    clock under the same name, twice as much in one place. And beside it in
    Sensors, the firmware's average said 909, which already goes as GPU-Z
    writes it (an RX 9070 XT's reads 2505 with its top step at 1258)."""

    @classmethod
    def setUpClass(cls):
        qt.app()

    @staticmethod
    def _memory_clock_sensor(snapshot, gpu):
        return next(s for s in snapshot.sensors
                    if s.device_key == f"gpu:{gpu.pci_slot}" and s.gpu_memory_clock)

    def test_sensors_say_what_clocks_say(self):
        for dump in ("ryzen7-5700x", "5800x3d", "7800x3d", "i7-6700k"):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                gpu = next(g for g in snapshot.gpus if g.memory.kind == "GDDR6")
                shown = render.gpu_memory_clock(gpu, gpu.clocks.memory_hz)
                sensor = self._memory_clock_sensor(snapshot, gpu)
                self.assertEqual(f"{sensor.value:.0f} MHz", shown)

    def test_the_rx_7800_xt(self):
        snapshot = shared_snapshot(EQUIPOS / "ryzen7-5700x")
        gpu = snapshot.gpus[0]
        self.assertEqual(self._memory_clock_sensor(snapshot, gpu).value, 912.0)
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Gráficos")
            qt.app().processEvents()
            section = window.stack.currentWidget()._sections[0]
            self.assertEqual(section.expert._values[_("gpu.expert.mclk")].full_text(),
                             "192 · ▸912 · 1544 · 2436 MHz")

    def test_overdrive_in_the_same_figures_as_the_steps(self):
        # Its help says the memory goes as its steps do: «97–1300» beside
        # steps up to 2498 broke that.
        gpu = next(g for g in shared_snapshot(EQUIPOS / "7800x3d").gpus
                   if g.memory.kind == "GDDR6")
        settings = render.overdrive_settings(gpu.clocks, gpu.memory_clock_scale)
        self.assertIn(_("gpu.od.memory").format(low="194", high="2600"), settings)
        self.assertIn(_("gpu.od.core").format(low="500", high="2990"), settings)

    def test_other_memory_keeps_the_drivers(self):
        # GDDR5 goes as amdgpu gives it, as GPU-Z does: an RX 550's 1750 MHz.
        gpu = next(g for g in shared_snapshot(EQUIPOS / "ryzen9-7900").gpus
                   if g.memory.kind == "GDDR5")
        self.assertEqual(gpu.memory_clock_scale, 1)
        self.assertEqual(render.dpm_levels(gpu.clocks.memory_levels, gpu.memory_clock_scale),
                         "▸300 · 625 · 1750 MHz")


if __name__ == "__main__":
    unittest.main()
