"""A processor without turbo isn't said to hide its turbo's ceiling.

A Core 2 Duo E7400, which has no turbo (December 2026), read «this
processor doesn't publish its factory maximum frequency». The note was
meant only for parts with turbo, but the clocks provider asked whether it
had one before the turbo provider had looked.
"""

import unittest

from silux.i18n import _
from silux.model import Need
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

    def test_the_lack_is_silux_s_and_not_the_processor_s(self):
        """It has it in a register, and the kernel's maximum comes from there."""
        self.assertTrue(_("prov.cppc.noceiling.source").startswith("Silux"))
        note = next(n for n in shared_snapshot(EQUIPOS / "i5-4590").notes
                    if n.path == "cpu.clocks.max_turbo_hz")
        self.assertEqual(note.need, Need.DATABASE)


if __name__ == "__main__":
    unittest.main()
