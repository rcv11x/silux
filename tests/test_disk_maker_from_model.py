"""A disk's maker, from how its model starts.

Disks don't publish who made them: SATA's vendor says «ATA», so the maker
is read off the model. Hikvision's SSDs start with «HS-SSD» (C100, E100,
WAVE, Minder), and the HP Omni 100 dump's said nothing.
"""

import unittest

from silux.providers.storage import _maker_from_model
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheMakerFromTheModel(unittest.TestCase):

    def test_hikvision(self):
        disk = shared_snapshot(EQUIPOS / "athlon-ii-x2-250u").disks[0]
        self.assertEqual((disk.model, disk.vendor), ("HS-SSD-WAVE(S) 240G", "Hikvision"))

    def test_emtec(self):
        """Its model begins with its maker, and the page said that it didn't."""
        disk = shared_snapshot(EQUIPOS / "xeon-e5-2640-x2").disks[0]
        self.assertEqual((disk.model, disk.vendor), ("EMTEC X150 240GB", "EMTEC"))

    def test_only_from_the_start(self):
        self.assertIsNone(_maker_from_model("SSD HS-SSD"))


if __name__ == "__main__":
    unittest.main()
