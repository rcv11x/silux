"""One reader for a sysfs file in hexadecimal (`base.read_hex`), where the
graphics, PCI and network providers had four copies of it."""

import pathlib
import tempfile
import unittest

from silux.providers.base import read_hex


class TestReadHex(unittest.TestCase):

    def test_with_its_0x_without_it_and_what_isnt_a_number(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            for name, text in (("vendor", "0x10de\n"), ("idVendor", "046d\n"),
                               ("class", "0x030000\n"), ("empty", ""), ("junk", "zz\n")):
                (root / name).write_text(text)
            self.assertEqual(read_hex(root / "vendor"), 0x10DE)
            self.assertEqual(read_hex(str(root / "idVendor")), 0x046D)
            self.assertEqual(read_hex(root / "class"), 0x030000)
            self.assertIsNone(read_hex(root / "empty"))
            self.assertIsNone(read_hex(root / "junk"))
            self.assertIsNone(read_hex(root / "missing"))


if __name__ == "__main__":
    unittest.main()
