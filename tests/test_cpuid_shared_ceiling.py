"""CPUID 0x16's ceiling belongs to a core type only when the leaf tells the
types apart.

A Core Ultra 5 225H answers 4.30 GHz on its E-cores and on its LP E-cores
alike: Intel gives the LP E-cores 2.50 GHz, and the kernel's 2.50 GHz is
theirs. Silux said «The kernel caps it at 2.50 GHz of the 4.30 GHz the
silicon can do», which nothing caps. Two types with the same answer show it
as neither's.
"""

import unittest

from silux import render
from silux.i18n import _
from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot


def _types(dump: str) -> dict:
    return {t.key: t for t in shared_snapshot(EQUIPOS / dump).cpu.types}


class TestASharedAnswer(unittest.TestCase):

    def test_neither_type_takes_it(self):
        types = _types("core-ultra5-225h")
        self.assertIsNone(types["efficiency"].clocks.max_turbo_hz)
        self.assertIsNone(types["low_power"].clocks.max_turbo_hz)
        self.assertIsNone(render.turbo_note(types["low_power"].clocks))
        self.assertEqual(types["performance"].clocks.max_turbo_hz, 4_900_000_000)

    def test_the_page_says_no_cap(self):
        page = screens.screen("core-ultra5-225h")
        capped = _("clock.turbo.capped").split("{")[0]
        self.assertNotIn(capped, page)

    def test_types_with_their_own_answer_keep_it(self):
        """The 285K's P and E answer 5.70 and 4.60 GHz: each its own."""
        types = _types("core-ultra9-285k")
        self.assertEqual(types["performance"].clocks.max_turbo_hz, 5_700_000_000)
        self.assertEqual(types["efficiency"].clocks.max_turbo_hz, 4_600_000_000)


if __name__ == "__main__":
    unittest.main()
