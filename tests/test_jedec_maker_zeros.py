"""A module whose maker's JEDEC code is all zeros has no maker.

A Dell Inspiron 1525's BIOS gave the first module's maker as
«0000000000000000»: the eight bytes of the maker's code in its SPD
(bytes 64 to 71 of a DDR2's), all zero, written in hex. Memory showed
«Fabricante: 0000000000000000 · según la BIOS»: a filler as a name.
"""

import unittest

from silux.privileged.smbios import jedec_maker


class TestTheMaker(unittest.TestCase):

    def test_all_zeros_is_none(self):
        # As that BIOS wrote it.
        self.assertIsNone(jedec_maker("0000000000000000"))
        self.assertIsNone(jedec_maker("00000000"))

    def test_a_real_code_still_names_its_maker(self):
        # Samsung: bank 1, 0xCE.
        self.assertEqual(jedec_maker("CE00000000000000"), "Samsung")

    def test_text_stays_as_it_is(self):
        self.assertEqual(jedec_maker("Hynix"), "Hynix")


if __name__ == "__main__":
    unittest.main()
