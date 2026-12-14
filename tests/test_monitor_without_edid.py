"""A monitor without an EDID still says the refresh it runs at.

A Core 2 Duo's monitor on DVI gave no EDID (December 2026): Graphics knew
its mode in use, 1024 × 768 at 60 Hz, and showed the resolution but «—» for
the refresh. The refresh in use is the mode's, not the monitor's.
"""

import unittest

from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "core2-e7400"


class TestItsRefresh(unittest.TestCase):

    def test_the_mode_in_use_has_one(self):
        gpu = shared_snapshot(EQUIPOS / DUMP).gpus[0]
        display = next(d for d in gpu.displays if d.connected)
        self.assertIsNone(display.monitor)
        self.assertEqual(round(display.active_refresh_hz), 60)

    def test_and_the_table_says_it(self):
        self.assertIn(f"| DVI-I-1 | {_('gpu.display.unknown')} | 1024 × 768 | 60 Hz |",
                      section(DUMP, "Gráficos"))


if __name__ == "__main__":
    unittest.main()
