"""An APU's LPDDR5 gets no «effective» rate it can't back.

A Steam Deck's Graphics page read «Memoria (máximo): 687 MHz · 1.4 Gbps
efectivos» while Memory said 5500 MT/s (the author's Deck, December 2026):
two transfers a cycle is DDR4's and DDR5's, which match SMBIOS on every APU
dump that has them. Nothing ties amdgpu's clock to LPDDR5's, so its clock goes
alone, as the driver gives it.
"""

import unittest

from silux import amdgpu
from tests import screens
from tests.test_equipos import EQUIPOS


class TestLpddr5Rate(unittest.TestCase):

    def test_no_effective_rate_on_the_decks(self):
        for dump in ("custom-apu-0405", "custom-apu-0405-steamos"):
            with self.subTest(dump=dump):
                graphics = screens.section(EQUIPOS / dump, "Gráficos")
                self.assertIn("- Memoria (máximo): 687 MHz\n", graphics)
                self.assertNotIn("efectivos", graphics)

    def test_ddr5_on_an_apu_keeps_it(self):
        # DDR5-5600 at 2800 MHz: 5.6 Gbps, as SMBIOS says in the same dump.
        self.assertEqual(amdgpu.TRANSFERS["DDR5"], 2)
        graphics = screens.section(EQUIPOS / "ryzen7-8745hs", "Gráficos")
        self.assertIn("2800 MHz · 5.6 Gbps efectivos", graphics)


if __name__ == "__main__":
    unittest.main()
