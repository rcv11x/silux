"""The GTT has one name, the right way round, in Sensors and in Graphics.

Sensors called it «Memoria prestada al sistema» (memory lent to the system),
backwards: the GTT is system memory the driver lends the card. Graphics
already said «Memoria del sistema (GTT)» (a Steam Deck, December 2026).
"""

import unittest

from silux.i18n import _
from tests import screens
from tests.test_equipos import EQUIPOS


class TestGttName(unittest.TestCase):

    def test_sensors_and_graphics_say_the_same(self):
        self.assertEqual(_("sensor.gtt"), _("gpu.vram.shared"))
        sensors = screens.section(EQUIPOS / "custom-apu-0405-steamos", "Sensores")
        graphics = screens.section(EQUIPOS / "custom-apu-0405-steamos", "Gráficos")
        # «RAM del sistema (GTT)» since the terminal's column (22) needed it.
        self.assertIn("- RAM del sistema (GTT) · ", sensors)
        self.assertIn("- RAM del sistema (GTT): ", graphics)
        self.assertNotIn("prestada al sistema", sensors)


if __name__ == "__main__":
    unittest.main()
