"""A USB maker written as its company's name with a code after it.

A Dell Inspiron 1525's webcam writes «OmniVision Technologies, Inc.
-2640-07.07.20.3» as its maker: the company and a firmware code, so the
legal form wasn't at the end to drop and Devices showed the whole legal
name. A code alone was already no maker (`maker_string`: one word with
more digits than letters); a code at the end of the name is dropped too.
"""

import unittest

from silux.usbids import maker_string
from tests.screens import section


class TestTheMaker(unittest.TestCase):

    def test_the_company_and_a_code(self):
        self.assertEqual(maker_string("OmniVision Technologies, Inc. -2640-07.07.20.3"),
                         "OmniVision Technologies, Inc.")

    def test_a_code_alone_is_still_none(self):
        self.assertIsNone(maker_string("BSW-V06-200512"))

    def test_a_name_with_its_own_numbers_stays(self):
        self.assertEqual(maker_string("Logitech"), "Logitech")
        self.assertEqual(maker_string("3M Touch Systems"), "3M Touch Systems")

    def test_on_the_inspirons_devices_page(self):
        devices = section("core2-t5550", "Dispositivos")
        self.assertIn("Laptop Integrated Webcam · OmniVision Technologies · vídeo", devices)
        self.assertNotIn("Inc.", devices)


if __name__ == "__main__":
    unittest.main()
