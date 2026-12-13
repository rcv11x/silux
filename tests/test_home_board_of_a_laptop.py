"""Home's board card of a laptop isn't titled by its firmware's kind.

An HP Pavilion and an ASUS Zenbook (December 2026) have no commercial
chipset, and their machine's name already heads the page, so Home's board
card was titled «UEFI (64 bits)». Their board's model is an internal code
(«87B1») nobody has seen: the card says what the machine is, a laptop, with
its BIOS and firmware below.
"""

import unittest

from silux.i18n import _
from tests.screens import section


def _card(dump: str) -> list[str]:
    home = section(dump, "Inicio")
    lines = home.split(f"### {_('nav.board')}", 1)[1].splitlines()
    return [line for line in lines if line.strip()][:3]


class TestALaptopsBoardCard(unittest.TestCase):

    def test_titled_by_what_the_machine_is(self):
        for dump in ("ryzen5-4600h", "ryzen-ai5-430"):
            with self.subTest(dump=dump):
                card = _card(dump)
                self.assertEqual(card[0], "Portátil")
                self.assertTrue(card[1].startswith("BIOS "))
                self.assertIn("UEFI (64 bits)", card[2])


if __name__ == "__main__":
    unittest.main()
