"""Whether a change is within what a figure varies on this machine (P1).

The laps are the recorded runs' (tests/fixtures/disktest/), each the
median of its five counted laps, as the disk test gives it.
"""

import unittest

from silux import variation
from tests.test_disktest import recorded


class TestTheMargin(unittest.TestCase):

    def test_steady_runs_make_a_narrow_margin(self):
        # Three earlier runs of the SN850X's sequential read within 0.3 %:
        # a 3 % change is past what it varies.
        measure = recorded("sn850x-btrfs").measure("SEQ1M Q8T1", "read")
        figure = measure.median.bytes_per_second
        verdict = variation.judge(figure * 1.03, figure, measure.spread, len(measure.counted),
                                  measure.spread, len(measure.counted),
                                  earlier=(figure, figure * 1.002, figure * 0.998))
        self.assertEqual((verdict.basis, verdict.runs), ("history", 3))
        self.assertLess(verdict.margin, 0.03)
        self.assertTrue(verdict.beyond)

    def test_runs_that_vary_make_a_wide_one(self):
        # Four earlier runs 2.5, 2.7, 2.6 and 2.9 GB/s: a 6 % change is within.
        verdict = variation.judge(2.75, 2.6, 0.002, 5, 0.002, 5,
                                  earlier=(2.5, 2.7, 2.6, 2.9))
        self.assertFalse(verdict.beyond)
        self.assertGreater(verdict.margin, 0.06)

    def test_scattered_laps_widen_it(self):
        # Its laps 10 % apart, its runs nearly the same: the laps say.
        verdict = variation.judge(1.03, 1.0, 0.10, 5, 0.10, 5, earlier=(1.0, 1.001))
        self.assertEqual(verdict.basis, "laps")
        self.assertFalse(verdict.beyond)

    def test_without_earlier_runs_nothing_is_said(self):
        # The laps of one run vary much less than one run from the next:
        # the SN850X's sequential read, 0.13 % between its laps. From them
        # alone, any ordinary difference would be called a change.
        measure = recorded("sn850x-btrfs").measure("SEQ1M Q8T1", "read")
        self.assertLess(measure.spread, 0.002)
        figure = measure.median.bytes_per_second
        self.assertIsNone(variation.judge(figure * 1.01, figure, measure.spread, 5,
                                          measure.spread, 5))
        self.assertIsNone(variation.judge(1.1, 1.0, earlier=(1.0,)))
        self.assertIsNone(variation.judge(1.1, None, earlier=(1.0, 1.1)))


class TestOnTheDiskTest(unittest.TestCase):
    """The disk test, which compares each figure with the test before:
    with two earlier runs of the same tests, whether the change is within
    what those vary is said, and in grey when it is."""

    def test_a_change_past_and_one_within(self):
        from silux import disktest, render
        from tests.test_disktest_page import moved

        newer = recorded("sn850x-btrfs")
        day = 86_400
        # Its sequential read 10 % up from two runs within 1 % of each
        # other; its single sequential read 4 % up from two runs 7 % apart.
        before = moved(newer, {("SEQ1M Q8T1", "read"): 1 / 1.10,
                               ("SEQ1M Q1T1", "read"): 1 / 1.04}, newer.timestamp - day)
        older = moved(newer, {("SEQ1M Q8T1", "read"): 1 / 1.09,
                              ("SEQ1M Q1T1", "read"): 1 / 0.97}, newer.timestamp - 2 * day)
        history = [newer, before, older]
        past = disktest.judged(newer, "SEQ1M Q8T1", "read", history)
        within = disktest.judged(newer, "SEQ1M Q1T1", "read", history)
        self.assertTrue(past.beyond)
        self.assertEqual((past.basis, past.runs), ("history", 2))
        self.assertFalse(within.beyond)
        self.assertIn("±", render.change_verdict(within))
        # Within, but as large as the noise: shown, in grey. Past it: shown.
        self.assertTrue(disktest.shown_change(within.fraction, within))
        self.assertTrue(disktest.shown_change(past.fraction, past))
        # With one earlier run, as before: no verdict.
        self.assertIsNone(disktest.judged(newer, "SEQ1M Q8T1", "read", [newer, before]))


if __name__ == "__main__":
    unittest.main()
