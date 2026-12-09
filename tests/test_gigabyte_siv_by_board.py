"""A Gigabyte board's names, by its DMI name when the chip doesn't say its SIV.

An X570 AORUS ELITE with a Ryzen 9 3900X (December 2026) showed
«Temperature 1…6» and «Fan 1…5»: its it87, older than the one that names
the chip with the board's SIV («it8688_40050607»), calls it «it8688». The
same board with a 5800X3D gets Gigabyte's names. The it87 driver's tables
give that board one SIV on AMD, so its DMI name is enough; a board with
several SIVs is left as it is.
"""

import unittest

from silux import db
from tests.test_equipos import EQUIPOS, shared_snapshot


def _labels(dump):
    return {s.key.rpartition("/")[2]: s.label for s in shared_snapshot(EQUIPOS / dump).sensors
            if s.chip.startswith("it8688")}


class TestByTheBoardsName(unittest.TestCase):

    def test_one_siv_for_the_board(self):
        self.assertEqual(db.gigabyte_board_siv("X570 AORUS ELITE", "AuthenticAMD"), "40050607")

    def test_several_sivs_give_none(self):
        self.assertIsNone(db.gigabyte_board_siv("A520 AORUS ELITE", "AuthenticAMD"))

    def test_an_unknown_board_gives_none(self):
        self.assertIsNone(db.gigabyte_board_siv("B550 NOT A BOARD", "AuthenticAMD"))

    def test_the_old_it87_gets_the_same_names_as_the_new(self):
        old, new = _labels("ryzen9-3900x"), _labels("5800x3d")
        chips = {s.chip for s in shared_snapshot(EQUIPOS / "ryzen9-3900x").sensors}
        self.assertIn("it8688", chips)
        self.assertNotIn("it8688_40050607", chips)
        for channel in ("temp1", "temp3", "temp5", "fan1", "fan2"):
            with self.subTest(channel=channel):
                self.assertEqual(old[channel], new[channel])
        self.assertEqual(new["temp5"], "VRM MOS")

    def test_and_the_row_says_where_the_name_comes_from(self):
        sensors = [s for s in shared_snapshot(EQUIPOS / "ryzen9-3900x").sensors
                   if s.chip == "it8688" and s.key.endswith("/temp5")]
        self.assertTrue(sensors and sensors[0].label_from_board_table)


if __name__ == "__main__":
    unittest.main()
