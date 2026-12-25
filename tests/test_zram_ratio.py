"""An empty zram doesn't say how much it compresses.

It holds one page, its header's: «0 B of 13.5 GiB · zstd · 64.0 to 1», on
near half of the dumps with one.
"""

import unittest

from silux import render
from silux.i18n import _
from silux.model import Swap
from tests.test_equipos import shared_snapshot, volcados

MIB = 1024 ** 2


def _zram(original, compressed):
    return Swap(device="/dev/zram0", kind="partition", size_bytes=8 * 1024 * MIB, priority=100,
                zram=True, algorithm="zstd", original_bytes=original, compressed_bytes=compressed)


class TestTheRatio(unittest.TestCase):

    def test_with_next_to_nothing_inside(self):
        for original, compressed in ((4096, 64), (0, 0), (MIB - 4096, 1000), (None, None)):
            with self.subTest(original=original):
                swap = _zram(original, compressed)
                self.assertIsNone(swap.ratio)
                self.assertEqual(render.swap_summary(swap).split(" · ")[1:],
                                 ["zstd", _("sys.swap.priority").format(n=100)])

    def test_with_something_inside(self):
        self.assertEqual(_zram(3 * MIB, MIB).ratio, 3.0)
        self.assertIn(_("sys.swap.ratio").format(n="3.0"), render.swap_summary(_zram(3 * MIB, MIB)))

    def test_in_the_dumps(self):
        said = silent = 0
        for folder in volcados():
            for swap in shared_snapshot(folder).system.swaps:
                if not swap.zram:
                    continue
                with self.subTest(dump=folder.name):
                    enough = (swap.original_bytes or 0) >= MIB
                    self.assertEqual(swap.ratio is not None, enough)
                    said, silent = said + enough, silent + (not enough)
        self.assertGreater(said, 15)
        self.assertGreater(silent, 15)


if __name__ == "__main__":
    unittest.main()
