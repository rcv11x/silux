"""A USB sound card that writes no product of its own goes by the name the
USB list gives its device, not by the kernel's filler.

A Logitech C310 writes no product, so snd-usb-audio calls its microphone
«USB Device 0x46d:0x81b» (`sound/usb/card.c`, Linux 7.3), and Sound showed
that while Cameras and the USB list said «Webcam C310».
"""

import unittest

from tests import screens
from tests.test_equipos import EQUIPOS


class TestUsbAudioName(unittest.TestCase):

    def test_the_c310_s_microphone_is_named_as_its_camera(self):
        devices = screens.section(EQUIPOS / "ryzen9-9950x3d", "Dispositivos")
        self.assertIn("| Webcam C310 | por USB |", devices)
        self.assertNotIn("USB Device 0x46d:0x81b", devices)

    def test_a_card_that_writes_its_name_keeps_it(self):
        devices = screens.section(EQUIPOS / "ryzen9-9950x3d", "Dispositivos")
        self.assertIn("| UGREEN Camera 4K | por USB |", devices)
        self.assertIn("| HyperX QuadCast S | por USB |", devices)


if __name__ == "__main__":
    unittest.main()
