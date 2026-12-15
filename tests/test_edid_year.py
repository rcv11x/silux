"""A year still to come is no year a monitor was made in.

A Samsung Odyssey G5 writes 0xFF in both its week and its year (bytes 16
and 17). EDID counts the year from 1990, and Graphics said «made in 2245».
"""

import datetime
import pathlib
import unittest

from silux import edid

FIXTURES = pathlib.Path(__file__).parent / "fixtures" / "edid"


def _with_date(week: int, year_byte: int) -> bytes:
    block = bytearray((FIXTURES / "lg-27gl850-144hz.bin").read_bytes()[:128])
    block[16], block[17] = week, year_byte
    block[127] = (-sum(block[:127])) % 256
    return bytes(block)


class TestTheYear(unittest.TestCase):

    def test_all_ones_is_no_year(self):
        monitor = edid.parse(_with_date(0xFF, 0xFF))
        self.assertIsNone(monitor.year)
        self.assertIsNone(monitor.week)

    def test_a_real_one_stays(self):
        monitor = edid.parse(_with_date(42, 2019 - 1990))
        self.assertEqual((monitor.year, monitor.week), (2019, 42))

    def test_next_years_model_is_one(self):
        # With week 0xFF the year is the model's, which can be next year's.
        next_year = datetime.date.today().year + 1
        self.assertEqual(edid.parse(_with_date(0xFF, next_year - 1990)).year, next_year)


if __name__ == "__main__":
    unittest.main()
