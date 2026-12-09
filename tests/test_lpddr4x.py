"""An LPDDR4 at 0.6 V is an LPDDR4X, and it is said how that is known.

An LG gram's SMBIOS calls its memory «LPDDR4» (December 2026): SMBIOS has
no LPDDR4X type. At 0.60 V it is one: LPDDR4X (JESD209-4-1) lowers the I/O
voltage to 0.6 V, where LPDDR4 (JESD209-4) runs at 1.1 V; and its part,
SK Hynix H54G56CYRBX247N, is an LPDDR4X. Said as deduced, from what.
"""

import dataclasses
import unittest

from silux import render
from silux.i18n import _
from tests.test_lpddr_channels import LPDDR, memory_page_texts

DEDUCED = _("memory.type.deduced").format(type="LPDDR4X")


class TestByItsVoltage(unittest.TestCase):

    def test_at_its_voltage_it_is_one(self):
        self.assertTrue(render.lpddr4x_by_voltage(LPDDR[0]))

    def test_at_lpddr4s_it_is_not(self):
        self.assertFalse(render.lpddr4x_by_voltage(
            dataclasses.replace(LPDDR[0], voltage_configured_mv=1100)))

    def test_without_a_voltage_nothing_is_deduced(self):
        self.assertFalse(render.lpddr4x_by_voltage(
            dataclasses.replace(LPDDR[0], voltage_configured_mv=None)))

    def test_on_the_page_it_says_it_is_deduced(self):
        texts = memory_page_texts(LPDDR)
        self.assertIn(DEDUCED, texts)

    def test_without_a_voltage_the_page_says_what_smbios_says(self):
        texts = memory_page_texts(tuple(
            dataclasses.replace(m, voltage_configured_mv=None) for m in LPDDR))
        self.assertNotIn(DEDUCED, texts)
        self.assertIn("LPDDR4", texts)


if __name__ == "__main__":
    unittest.main()
