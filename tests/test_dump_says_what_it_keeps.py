"""A dump's manifest says what it doesn't record, and only that.

A dump made in December 2026 said it didn't record what a USB device writes
of itself, nor a camera's or a USB sound card's name, while it held them:
since f841c7eb they stay, for they name the model, and only the serial
number goes.
"""

import pathlib
import unittest

from silux import volcado

EQUIPOS = pathlib.Path(__file__).parent / "fixtures" / "equipos"


class TestWhatItSays(unittest.TestCase):

    def test_a_usb_devices_name_is_kept(self):
        products = [p.read_text().strip() for p in
                    (EQUIPOS / "core2-e7400" / "sys").rglob("product") if "/usb" in str(p)]
        self.assertIn("USB2.0 WLAN", products)

    def test_and_the_manifest_doesnt_say_otherwise(self):
        usb = [line for line in volcado.NOT_RECORDED if "USB" in line]
        self.assertTrue(usb)
        for line in usb:
            with self.subTest(line=line):
                self.assertNotIn("la marca y el modelo", line)
                self.assertNotIn("el nombre de las cámaras", line)
                self.assertIn("número de serie", line)


if __name__ == "__main__":
    unittest.main()
