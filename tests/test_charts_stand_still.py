"""The charts' last points keep the time they were at."""

import unittest
from unittest import mock

from silux.charts import ChartHistory, Series

NOW = 1_800_000_000.0 + 7 * 3600 + 23 * 60 + 41.3
USAGE = Series("cpu/usage", "%")


class TestTheLastPointsInMemory(unittest.TestCase):

    def test_a_suspension_doesnt_move_the_ones_before(self):
        """The charts' clock stops while the machine sleeps. Worked out with
        today's offset, the last minute before sleeping was drawn just
        before now, where the machine was asleep."""
        charts = ChartHistory()
        with mock.patch("silux.charts.time") as clock:
            clock.time.return_value, clock.monotonic.return_value = NOW, 1000.0
            charts.record(USAGE, 10.0, at=1000 * 10**9)
            clock.time.return_value, clock.monotonic.return_value = NOW + 1, 1001.0
            charts.record(USAGE, 11.0, at=1001 * 10**9)
            # An hour asleep.
            clock.time.return_value, clock.monotonic.return_value = NOW + 3602, 1002.0
            charts.record(USAGE, 12.0, at=1002 * 10**9)
            found = charts.recent(USAGE)
        self.assertEqual([value for _at, value in found], [10.0, 11.0, 12.0])
        for (at, _value), expected in zip(found, (NOW, NOW + 1, NOW + 3602)):
            self.assertAlmostEqual(at, expected, places=3)


if __name__ == "__main__":
    unittest.main()
