"""When the dumper refuses to write, it says what it found in the annex's
words, for every kind it looks for.

Its own table (`volcado.QUE`) lacked eight of the kinds `found_in` gives,
and printed those as their bare key («usb»).
"""

import pathlib
import tempfile
import unittest

from silux import render, volcado


class TestCheckSaysWhatInWords(unittest.TestCase):

    def test_every_kind_found_is_said_as_the_annex_says_it(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            (root / "usb").write_text("product Gadget-X99-Pro\n")
            (root / "edid").write_text("serial MON-7782-QA\n")
            found = volcado.check(root, {"Gadget-X99-Pro": "usb",
                                         "MON-7782-QA": "monitor_serial_number"}, own={})
        self.assertEqual(sorted(found), [
            f"edid: {render.annex_what('monitor_serial')}",
            f"usb: {render.annex_what('usb')}"])

    def test_every_kind_has_its_words(self):
        for kind in render.ANNEX_WHAT:
            self.assertNotEqual(render.annex_what(kind), kind, kind)


if __name__ == "__main__":
    unittest.main()
