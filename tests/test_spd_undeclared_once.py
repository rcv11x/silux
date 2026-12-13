"""What several modules' SPD leave blank is said once.

A Core i5-10400 with two Corsair modules (December 2026): Memory said «Module
1's SPD chip doesn't declare the manufacturing date.» and the same sentence
again for module 2. One sentence names both.
"""

import unittest

from silux.i18n import _
from tests.screens import section

DUMP = "i5-10400-b560m"


class TestUndeclaredOnce(unittest.TestCase):

    def test_one_sentence_for_both(self):
        memory = section(DUMP, "Memoria")
        made = _("memory.na.made")
        self.assertIn(_("memory.na.undeclared.many").format(n="1 y 2", fields=made), memory)
        self.assertNotIn(_("memory.na.undeclared").format(n=1, fields=made), memory)


if __name__ == "__main__":
    unittest.main()
