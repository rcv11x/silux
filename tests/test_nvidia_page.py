"""An NVIDIA's page, from what NVML answered for a tester's RTX 4060.

About twenty rows read «—» with nothing said: what NVML does not publish on a
GeForce and what an NVIDIA does not have. Now what it doesn't have goes and
what NVML doesn't publish is «—» with its why on hover (interfaz 1.6, D2).
The card is the one in that report: AD107, 3072
CUDA cores, 8 GB on a 128-bit bus, 37 °C, its fan stopped, 115 W of limit.
"""

import dataclasses
import unittest

from silux.i18n import _
from silux.model import Gpu, GpuClocks, GpuMemory, PcieLink
from tests import qt
from tests.test_equipos import EQUIPOS, foto, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


def rtx_4060() -> Gpu:
    return Gpu(index=0, vendor="NVIDIA", name="GeForce RTX 4060", codename="AD107",
               driver="nvidia", driver_version="595.104.02", vendor_id=0x10DE,
               device_id=0x2882, pci_slot="0000:01:00.0", drm_node="card0",
               integrated=False, primary=True, compute_units=3072,
               temp_c=37.0, fan_percent=0.0, power_cap_w=115.0, throttled=False,
               busy_percent=0.0, memory_busy_percent=2.0,
               memory=GpuMemory(total_bytes=8188 * 1024 ** 2, used_bytes=1296 * 1024 ** 2,
                                bus_bits=128),
               clocks=GpuClocks(core_hz=210_000_000, core_max_hz=3_105_000_000,
                                memory_hz=405_000_000, memory_max_hz=8_501_000_000),
               link=PcieLink(current_speed_gts=2.5, current_width=8,
                             max_speed_gts=8.0, max_width=8))


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestTheNvidiaPage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def _section(self):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.graphics import GraphicsPage

        f = dataclasses.replace(shared_snapshot(EQUIPOS / "5800x3d"), gpus=(rtx_4060(),))
        pagina = GraphicsPage(theme.palette_for(self.app, "dark"), Preferences().normalized())
        self.addCleanup(pagina.deleteLater)
        pagina.resize(1200, 900)
        pagina.show()
        pagina.apply(f)
        self.app.processEvents()
        return pagina._sections[0]

    def test_what_nvml_does_not_publish_is_dashed_with_its_why(self):
        # The card has them and NVML doesn't publish them: «—», the why in
        # the tooltip (interfaz 1.6, D2). What a NVIDIA card doesn't have (a
        # SoC clock) goes, its why on the card title's tooltip.
        seccion = self._section()
        for grid, clave, why in (
                (seccion.card, "gpu.field.rops", "gpu.na.nvidia.card"),
                (seccion.memory, "gpu.vram.type", "gpu.na.nvidia.memory"),
                (seccion.sensors, "gpu.sensor.vrgfx", "gpu.na.nvidia.sensors"),
                (seccion.sensors, "gpu.sensor.voltage", "gpu.na.nvidia.sensors")):
            with self.subTest(fila=clave):
                value = grid._values[_(clave)]
                self.assertTrue(value.isVisibleTo(grid))
                self.assertEqual(value.full_text(), "—")
                self.assertIn(_(why), value.toolTip())
        self.assertFalse(seccion.clocks._values[_("SoC")].isVisibleTo(seccion.clocks))
        self.assertFalse(seccion.sensors_pie.isVisibleTo(seccion))
        self.assertFalse(seccion.memory_pie.isVisibleTo(seccion))

    def test_the_why_does_not_assume_the_cards_family(self):
        # A professional RTX A1000 read «On a GeForce» at the foot of its sensors.
        from silux import i18n
        self.addCleanup(i18n.set_language, i18n.current())
        for language in ("es", "en"):
            i18n.set_language(language)
            seccion = self._section()
            why = seccion.sensors._values[_("gpu.sensor.voltage")].toolTip()
            with self.subTest(language=language):
                self.assertIn("NVML", why)
                self.assertNotIn("GeForce", why)

    def test_what_it_does_publish_stays(self):
        seccion = self._section()
        for grid, clave in ((seccion.card, "gpu.field.compute"), (seccion.memory, "gpu.vram.bus"),
                            (seccion.clocks, "gpu.clock.coremax"), (seccion.sensors, "gpu.sensor.fan")):
            with self.subTest(fila=clave):
                self.assertTrue(grid._values[_(clave)].isVisibleTo(grid))


if __name__ == "__main__":
    unittest.main()
