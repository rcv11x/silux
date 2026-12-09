"""A processor's voltage is either shown or said to be missing, never both.

A Core 2 Duo E7400 on an ASUS P5SD2-VM (December 2026) showed «Voltage:
1.184 V», from its board's atk0110, and under it «Intel processors before
the second Core generation don't publish it». Without the helper, the
register's provider said why it couldn't read without looking whether
anything else had.
"""

import unittest

from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "core2-e7400"


class TestOneOrTheOther(unittest.TestCase):

    def test_the_boards_voltage_is_there(self):
        self.assertIsNotNone(shared_snapshot(EQUIPOS / DUMP).cpu.types[0].voltage_v)

    def test_and_nothing_says_it_is_missing(self):
        notes = [n for n in shared_snapshot(EQUIPOS / DUMP).notes if n.path == "cpu.voltage_v"]
        self.assertEqual(notes, [])
        self.assertNotIn(_("prov.msr.oldintel"), section(DUMP, "CPU"))

    def test_without_a_voltage_an_old_intel_still_says_why(self):
        """The Latitude E6400's Core 2 has no board sensor for it."""
        snapshot = shared_snapshot(EQUIPOS / "core2-p8400")
        self.assertIsNone(snapshot.cpu.types[0].voltage_v)
        self.assertIn("cpu.voltage_v", {n.path for n in snapshot.notes})


if __name__ == "__main__":
    unittest.main()
