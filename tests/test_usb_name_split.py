"""A disk's name that its USB bridge split between vendor and model.

A SAT bridge says «ATA» as the vendor; some copy the disk's ATA name
instead, its first eight characters into the vendor field and the rest into
the model. An EMTEC X150 240GB came out «Modelo: 50 240GB · Fabricante:
EMTEC X1». A vendor field that fills its eight characters with a space
inside is the start of a name: the two fields are one model, and its maker
is the model's, if known.
"""

import unittest

from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot


def _disk(dump: str, name: str):
    return next(d for d in shared_snapshot(EQUIPOS / dump).disks if d.name == name)


class TestTheSplitName(unittest.TestCase):

    def test_one_model_and_no_made_up_maker(self):
        disk = _disk("ryzen7-5825u", "sdb")
        self.assertEqual(disk.model, "EMTEC X150 240GB")
        self.assertNotEqual(disk.vendor, "EMTEC X1")

    def test_on_the_page(self):
        page = screens.section("ryzen7-5825u", "Almacenamiento")
        self.assertIn("### sdb · EMTEC X150 240GB", page)
        self.assertNotIn("EMTEC X1\n", page)

    def test_a_maker_that_fills_the_field_stays_one(self):
        """«Kingston» fills its eight characters too, with no space inside."""
        for dump in ("athlon-3000g", "7800x3d", "celeron-n4000", "i5-2450m"):
            disks = [d for d in shared_snapshot(EQUIPOS / dump).disks
                     if d.model and d.model.startswith("DataTraveler")]
            self.assertTrue(disks, dump)
            for disk in disks:
                with self.subTest(dump=dump):
                    self.assertEqual(disk.vendor, "Kingston")


if __name__ == "__main__":
    unittest.main()
