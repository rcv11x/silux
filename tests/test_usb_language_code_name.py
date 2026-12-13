"""A USB string that is one character is not a name.

The lighting controller of a Gigabyte B560M board (048d:5702) failed to
configure («can't set config #1, error -110»), and the kernel kept «Љ» as
both its product and its maker: U+0409, the language code of English (US).
The device answered its list of languages, string descriptor zero (USB 2.0,
§ 9.6.7), where its name was asked. Devices showed «Љ · dispositivo». With
no name of its own, a device is named by usb.ids, or by its ids.
"""

import unittest

from silux import usbids
from tests.screens import section

DUMP = "i5-10400-b560m"


class TestALanguageCodeIsNoName(unittest.TestCase):

    def test_devices_doesn_t_show_it(self):
        devices = section(DUMP, "Dispositivos")
        self.assertNotIn("Љ", devices)
        # usb.ids' name for 048d:5702.
        self.assertIn("- RGB LED Controller · Integrated Technology Express ·", devices)

    def test_one_character_is_no_maker_or_product(self):
        for text in ("Љ", " Љ ", "x"):
            with self.subTest(text=text):
                self.assertIsNone(usbids.maker_string(text))
                self.assertIsNone(usbids.product_string(text))
        self.assertEqual(usbids.product_string("USB Keyboard"), "USB Keyboard")


if __name__ == "__main__":
    unittest.main()
