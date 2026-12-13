"""A kernel message's control characters are written as codes, not drawn.

Three live systems (December 2026) showed «Invalid ELF header magic: != □ELF»
among the kernel's errors: the message carries the ELF magic's first byte,
0x7F, which the page drew as a box. It reads «\\x7fELF» now.
"""

import unittest

from silux.providers.system import group_errors
from tests.screens import section


class TestControlCharacters(unittest.TestCase):

    def test_the_page_writes_the_code(self):
        system = section("ryzen5-4600h", "Sistema")
        self.assertIn("Invalid ELF header magic: != \\x7fELF", system)
        self.assertNotIn("\x7f", system)

    def test_grouping_escapes_them_and_keeps_the_rest(self):
        groups = dict(group_errors(["a\x7fb", "tab\tstays", "ñ ü stay"]))
        self.assertEqual(set(groups), {"a\\x7fb", "tab\tstays", "ñ ü stay"})


if __name__ == "__main__":
    unittest.main()
