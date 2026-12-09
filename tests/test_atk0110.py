"""ASUS's ATK0110 is the board's monitor, read through its firmware.

An ASUS P5SD2-VM (December 2026) gave its fans, voltages and temperatures
through `atk0110`, the ACPI driver of ASUS's ATK0110 device, which reads the
board's Super I/O for the system. Sensors listed them under a device called
«atk0110», and the machine was told to look for its Super I/O's driver,
which would read the same chip again.
"""

import unittest

from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "core2-e7400"


class TestTheBoardsOwn(unittest.TestCase):

    def test_its_sensors_go_under_the_board(self):
        snapshot = shared_snapshot(EQUIPOS / DUMP)
        devices = {s.device for s in snapshot.sensors if s.chip == "atk0110"}
        self.assertEqual(devices, {snapshot.board.display_name})
        self.assertNotIn("- atk0110\n", section(DUMP, "Sensores"))

    def test_no_super_io_driver_is_asked_for(self):
        from silux.providers.hwmon import SUPERIO

        modules = {hint.module for hint in shared_snapshot(EQUIPOS / DUMP).driver_hints}
        self.assertNotIn(SUPERIO, modules)
        self.assertNotIn(_("prov.hint.superio"), section(DUMP, "Sensores"))


if __name__ == "__main__":
    unittest.main()
