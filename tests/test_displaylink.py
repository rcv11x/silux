"""A USB display adapter is no graphics card.

DisplayLink's driver, evdi, makes a DRM card per output on a platform
device. Graphics showed two more cards: the first with the integrated
GPU's name, taken from the bus, and «missing a driver»; the second as
«Gráfica 2», with «evdi.1» as its PCI slot. Its outputs are a line under
the GPU that draws them.
"""

import unittest

from silux import render
from silux.model import Display, Edid
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestDisplayLink(unittest.TestCase):

    def test_its_cards_are_no_gpus(self):
        snapshot = shared_snapshot(EQUIPOS / "core-ultra5-225u")
        self.assertEqual([(g.name, g.driver) for g in snapshot.gpus],
                         [("Intel Graphics", "i915")])
        self.assertEqual([d.connector for d in snapshot.usb_display_outputs],
                         ["DVI-I-1", "DVI-I-2"])

    def test_the_line_under_the_gpu_that_draws(self):
        from tests.test_interface_language import visible_texts

        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "core-ultra5-225u")) as window:
            window.select_section("Gráficos")
            texts = visible_texts(window.stack.currentWidget())
        self.assertIn("2 salidas de DisplayLink, por USB", texts)
        self.assertFalse([t for t in texts if "evdi" in t or t == "Gráfica 2"])

    def test_with_a_monitor(self):
        monitor = Edid(manufacturer_id="ACI", manufacturer="ASUS", model="VP228")
        outputs = (Display("DVI-I-1", connected=True, monitor=monitor), Display("DVI-I-2"))
        self.assertEqual(render.usb_display_outputs(outputs),
                         "2 salidas de DisplayLink, por USB · 1 con monitor: ASUS VP228")
        self.assertEqual(render.usb_display_outputs(()), "")


if __name__ == "__main__":
    unittest.main()
