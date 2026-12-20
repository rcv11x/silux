"""An APU whose firmware gives its graphics engine's own power shows that
one, and only that, in the graphics' power tile.

The Radeon 890M's telemetry table (gpu_metrics 3.0) carries
`average_gfx_power` apart from `average_socket_power`, the whole package's:
2127 mW against 15.6 W in its dump. The package's never reaches the
graphics' tile, its chart or its row in Sensors.
"""

import unittest

from silux.i18n import _
from silux.model import SensorKind
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def _section(snapshot):
    from silux.ui.pages.graphics import GpuSection
    window = pantalla.Ventana(snapshot)
    opened = window.__enter__()
    opened.select_section("Gráficos")
    qt.app().processEvents()
    return window, opened.stack.currentWidget().findChildren(GpuSection)[0]


class TestTheGraphicsOwnPower(unittest.TestCase):

    def setUp(self):
        qt.app()
        self.snapshot = shared_snapshot(EQUIPOS / "ryzen-ai9-hx370")
        self.gpu = self.snapshot.gpus[0]

    def test_read_apart_from_the_package(self):
        self.assertEqual(self.gpu.graphics_power_w, 2.13)
        # The card's `power_w` is not filled from the package's 15.6 W.
        self.assertNotEqual(self.gpu.power_w, 15.61)

    def test_its_tile_shows_it_said_to_be_the_graphics_alone(self):
        window, section = _section(self.snapshot)
        self.addCleanup(window.__exit__, None, None, None)
        self.assertTrue(section.tile_power.isVisibleTo(section))
        self.assertEqual(section.tile_power.value.text(), "2.1")
        self.assertEqual(section.tile_power.detail.text(), _("gpu.tile.power.graphics"))
        # The second temperature isn't the graphics': its «—» says why
        # (interfaz 1.6, D2); nothing says the power is the processor's.
        hotspot = section.sensors.value_label(_("gpu.sensor.hotspot")).toolTip()
        self.assertIn(_("gpu.na.apu.ownpower"), hotspot)
        self.assertNotIn(_("gpu.na.apu"), hotspot)
        self.assertNotIn(_("gpu.na.apu"), section.sensor_card._title_label.toolTip())

    def test_its_own_row_in_sensors(self):
        rows = [s for s in self.snapshot.sensors
                if s.kind is SensorKind.POWER and s.label == _("sensor.gpu.graphics")]
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0].value, 2.13, delta=0.05)


class TestAnApuWithoutIt(unittest.TestCase):
    """A Vega 3 gives only the package's: its tile stays hidden, as before."""

    def test_the_tile_stays_hidden(self):
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "athlon-3000g")
        self.assertIsNone(snapshot.gpus[0].graphics_power_w)
        window, section = _section(snapshot)
        self.addCleanup(window.__exit__, None, None, None)
        self.assertFalse(section.tile_power.isVisibleTo(section))
        # Why there's no power of its own, on its card's title (interfaz
        # 1.6, D2: what it doesn't have).
        self.assertIn(_("gpu.na.apu"), section.sensor_card._title_label.toolTip())


if __name__ == "__main__":
    unittest.main()
