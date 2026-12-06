"""How far a temperature is from the first limit its part declares: what
Home's Temperatures card puts on top, the part with the least room left."""

import unittest

from silux import thermal


class TestHeadroom(unittest.TestCase):

    def test_to_its_warning(self):
        self.assertEqual(thermal.headroom(61.0, 70.0, 85.0), (9.0, thermal.HIGH))

    def test_to_its_critical_without_a_warning(self):
        self.assertEqual(thermal.headroom(80.0, None, 100.0), (20.0, thermal.CRITICAL))

    def test_to_its_sheet_without_either(self):
        self.assertEqual(thermal.headroom(70.0, None, None, 90.0), (20.0, thermal.SHEET))

    def test_past_it_the_room_is_negative(self):
        self.assertEqual(thermal.headroom(75.0, 70.0, 85.0), (-5.0, thermal.HIGH))

    def test_no_limits_no_room(self):
        self.assertIsNone(thermal.headroom(50.0, None, None))
        self.assertIsNone(thermal.headroom(None, 70.0, 85.0))

    def test_fillers_are_no_limits(self):
        # 0 and 0xFFFF K are fields nobody filled, as for the colour.
        self.assertIsNone(thermal.headroom(50.0, 0.0, 65261.85))

    def test_a_warning_above_the_critical_one_is_dropped(self):
        self.assertEqual(thermal.headroom(50.0, 120.0, 100.0), (50.0, thermal.CRITICAL))


if __name__ == "__main__":
    unittest.main()
