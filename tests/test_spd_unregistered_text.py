"""The unregistered SPD's note doesn't call a desktop a laptop.

A Dell OptiPlex 3020, a mini tower (December 2026), had its second
module's SPD unregistered, and Memory said «many laptops put the second
one's at 0x52». Boards of both kinds do.
"""

import unittest

from silux.i18n import _
from tests.test_spd_unregistered import _collect, _slots


class TestTheUnregisteredSpdsNote(unittest.TestCase):

    def test_it_speaks_of_boards(self):
        # Its two DDR3 modules, as the firmware's table gives them with
        # permissions.
        note = next(n for n in _collect("i5-4570", _slots("DDR3", "DDR3")).notes
                    if n.key == "prov.spd.unregistered")
        self.assertEqual(note.message, _("prov.spd.unregistered"))
        self.assertNotIn("portátiles", note.message)


if __name__ == "__main__":
    unittest.main()
