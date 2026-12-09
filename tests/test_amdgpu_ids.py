"""An AMD card's name by its device and revision, from libdrm's table.

An IdeaCentre's sleeping Radeon was «Radeon 540X/550X/630 / RX 640 / E9171
MCM» (December 2026): pci.ids's line for 6987, every product sold under
that ID. libdrm's `amdgpu.ids`, the table Mesa names the card from, gives
6987 revision C3 as «AMD Radeon 540X Series»; the revision is read without
waking the card.
"""

import json
import pathlib
import unittest

from silux import db
from tests.test_equipos import EQUIPOS, shared_snapshot

TABLE = pathlib.Path(db.__file__).parent / "amdgpu_ids.json"


class TestTheTable(unittest.TestCase):

    def test_by_device_and_revision(self):
        self.assertEqual(db.amdgpu_name(0x6987, 0xC3), "AMD Radeon 540X Series")

    def test_another_revision_is_another_card(self):
        self.assertEqual(db.amdgpu_name(0x6987, 0xC1), "AMD Radeon RX 640")

    def test_without_the_revision_nothing(self):
        self.assertIsNone(db.amdgpu_name(0x6987, None))
        self.assertIsNone(db.amdgpu_name(0x6987, 0x01))

    def test_a_pair_listed_with_two_names_is_left_out(self):
        """743F C3 is an RX 6500 and an RX 6500M in 2.4.134."""
        self.assertIsNone(db.amdgpu_name(0x743F, 0xC3))

    def test_it_says_where_it_comes_from(self):
        source = json.loads(TABLE.read_text(encoding="utf-8"))["sources"]["libdrm"]
        self.assertEqual(source["tag"], "libdrm-2.4.134")
        self.assertEqual(source["files"], ["data/amdgpu.ids"])


class TestOnTheCard(unittest.TestCase):

    def test_the_sleeping_radeon(self):
        gpu = next(g for g in shared_snapshot(EQUIPOS / "i7-9700t").gpus if g.vendor == "AMD")
        self.assertEqual(gpu.revision, 0xC3)
        self.assertEqual(gpu.name, "AMD Radeon 540X Series")

    def test_one_of_three_by_its_revision(self):
        """pci.ids's «RX 6600/6600 XT/6600M», revision C7: an RX 6600."""
        gpu = next(g for g in shared_snapshot(EQUIPOS / "i5-8600k").gpus if g.vendor == "AMD")
        self.assertEqual(gpu.name, "AMD Radeon RX 6600")

    def test_a_name_of_one_product_stays(self):
        """The subsystem's line names the card who built it: the table, only
        the chip."""
        gpu = next(g for g in shared_snapshot(EQUIPOS / "core-ultra5-245k").gpus
                   if g.vendor == "AMD")
        self.assertEqual(gpu.name, "HELLHOUND RX 7900 GRE")


if __name__ == "__main__":
    unittest.main()
