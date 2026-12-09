"""A DDR5 module's 55 °C is its own power-on warning, not a limit.

A Ryzen 9 7950X's Home said «⚠ 3 sensors high» (December 2026): three DDR5
modules at 55 to 58 °C against the `temp1_max` of 55 °C that every spd5118
in the dumps gives, with 85 °C as `temp1_crit`. That 55 is the value the
module starts with, the same on every one; the author's decision: it
doesn't make a sensor «high», and the critical one counts.
"""

import unittest

from silux import thermal
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheModulesLimits(unittest.TestCase):

    def test_max_is_not_a_limit(self):
        self.assertTrue(thermal.from_the_driver("spd5118", "max"))
        self.assertFalse(thermal.from_the_driver("spd5118", "crit"))

    def test_on_a_dump(self):
        sensors = [s for s in shared_snapshot(EQUIPOS / "core-ultra5-245k").sensors
                   if s.chip == "spd5118"]
        self.assertTrue(sensors)
        for sensor in sensors:
            with self.subTest(sensor=sensor.key):
                self.assertIsNone(sensor.high)
                self.assertEqual(sensor.critical, 85.0)


if __name__ == "__main__":
    unittest.main()
