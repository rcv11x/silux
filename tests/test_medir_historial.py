"""What `tools/medir_historial.py` says the history's file grows by.

It once divided the whole file by 1 + 30 + 365/24 and called that a day of
use: 3.94 MB for a file of 182, which is neither what a day adds while the
file fills nor anything else. A tier that keeps K days fills over the first
K, a K-th of itself a day.
"""

import unittest

import tools.medir_historial as medir
from silux.history_store import TIERS

DAY = 24 * 3600


class TestWhatADayAdds(unittest.TestCase):

    def test_each_tier_fills_over_what_it_keeps(self):
        # A byte a point: 86 400 for a day of seconds, 43 200 for 30 days of
        # minutes, 8 760 for a year of hours.
        tiers = {t.table: {"bytes": t.keep // t.step, "keep_s": t.keep} for t in TIERS}
        self.assertEqual(medir.growth(tiers), [
            (1, 1, 86_400 + 1_440 + 24),
            (2, 30, 1_440 + 24),
            (31, 365, 24),
        ])

    def test_the_days_add_up_to_the_full_file(self):
        tiers = {"seconds": {"bytes": 110e6, "keep_s": DAY},
                 "minutes": {"bytes": 57e6, "keep_s": 30 * DAY},
                 "hours": {"bytes": 11e6, "keep_s": 365 * DAY}}
        grown = sum((last - first + 1) * per_day for first, last, per_day in medir.growth(tiers))
        self.assertAlmostEqual(grown, 178e6, delta=1)


if __name__ == "__main__":
    unittest.main()
