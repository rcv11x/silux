"""A processor without turbo isn't said to hide its turbo's ceiling.

A Core 2 Duo E7400, which has no turbo (December 2026), read «this
processor doesn't publish its factory maximum frequency». The note was
meant only for parts with turbo, but the clocks provider asked whether it
had one before the turbo provider had looked.
"""

import unittest

from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheNote(unittest.TestCase):

    def test_a_part_without_turbo_has_none(self):
        self.assertIs(shared_snapshot(EQUIPOS / "core2-e7400").cpu.types[0].clocks
                      .turbo_supported, False)
        self.assertNotIn(_("prov.cppc.noceiling.source"), section("core2-e7400", "CPU"))

    def test_a_part_with_turbo_still_says_it(self):
        self.assertIs(shared_snapshot(EQUIPOS / "i5-4590").cpu.types[0].clocks
                      .turbo_supported, True)
        self.assertIn(_("prov.cppc.noceiling.source"), section("i5-4590", "CPU"))


if __name__ == "__main__":
    unittest.main()
