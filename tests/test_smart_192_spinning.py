"""Attribute 192 on a spinning disk counts head retracts, not unsafe
shutdowns.

A Toshiba DT01ACA200 said «Apagados sin cerrar bien: 23 714» with 3 926
power cycles: on a disk with heads, 192 is what smartmontools calls
Power-Off_Retract_Count, and on this one it moves with 193, the load cycles.
SMART isn't in a dump (it needs permissions): the values are the report's.
"""

import unittest

from silux import render
from silux.i18n import _
from silux.model import DiskHealth

# The report's: power cycles, then attributes 12, 192 and 193.
HEALTH = DiskHealth(power_cycles=3926,
                    attributes=((12, 100, 3926), (192, 81, 23714), (193, 81, 23714)))


def _name(spinning: bool) -> str:
    rows = dict(render.smart_rows(HEALTH, spinning=spinning))
    return next(name for name in rows if name.startswith("192 · ")).removeprefix("192 · ")


class TestAttribute192(unittest.TestCase):

    def test_on_a_spinning_disk_it_is_a_retract(self):
        self.assertEqual(_name(True), _("smart.attr.192.hdd"))
        self.assertNotEqual(_name(True), _("smart.attr.192"))

    def test_on_a_flash_disk_it_stays(self):
        self.assertEqual(_name(False), _("smart.attr.192"))


if __name__ == "__main__":
    unittest.main()
