"""Where the base clock comes from, said beside it.

A Steam Deck's CPU said «Base: 2.80 GHz» (December 2026), a figure AMD
doesn't list for its APU: it is the firmware's nominal performance, through
CPPC. Said as such, as every figure not read from the part says where it
comes from.
"""

import unittest

from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheBaseSaysItsSource(unittest.TestCase):

    def test_from_cppc(self):
        for dump, base in (("custom-apu-0405-steamos", "2.80 GHz × 28.0"),
                           ("5800x3d", "3.40 GHz × 34.0")):
            with self.subTest(dump=dump):
                self.assertEqual(shared_snapshot(EQUIPOS / dump).cpu.types[0].clocks.base_from,
                                 "cppc")
                self.assertIn(f"- {_('cpu.clock.base')}: "
                              + _("cpu.clock.base.cppc").format(base=base),
                              section(dump, "CPU"))

    def test_from_the_part_it_says_nothing_more(self):
        # An Intel's base is CPUID 0x16's: the part's own.
        clocks = shared_snapshot(EQUIPOS / "i5-10400").cpu.types[0].clocks
        self.assertIsNone(clocks.base_from)
        self.assertNotIn("CPPC", section("i5-10400", "CPU"))


if __name__ == "__main__":
    unittest.main()
