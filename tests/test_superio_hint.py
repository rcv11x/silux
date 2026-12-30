"""«Super I/O: sudo sensors-detect» only where the board's fans are missing.

A Framework Desktop's embedded controller (cros_ec) gives its fans and
temperatures, and Silux still offered a Super I/O driver «for fans, board
voltages and chipset temperatures». Where the board's own firmware or EC
already reads its fans, the hint isn't given.
"""

import unittest
from unittest import mock

from silux import volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import DeviceKind, Sensor, SensorKind
from silux.providers import hwmon
from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot


def _hinted(dump: str) -> bool:
    return any(h.module == hwmon.SUPERIO for h in shared_snapshot(EQUIPOS / dump).driver_hints)


class TestTheBoardsFans(unittest.TestCase):

    def test_an_ec_with_fans_needs_no_super_io(self):
        self.assertFalse(_hinted("ryzen-ai-max-395"))
        self.assertNotIn("sensors-detect", screens.screen("ryzen-ai-max-395"))

    def test_a_board_without_its_fans_still_gets_it(self):
        """gigabyte_wmi gives temperatures and no fans; an ASUS board's EC
        (asusec) one fan beside its Super I/O's."""
        for dump in ("ryzen5-5600g-rx5500xt", "ryzen9-7950x"):
            with self.subTest(dump=dump):
                self.assertTrue(_hinted(dump))
                self.assertIn("sudo sensors-detect", screens.screen(dump))

    def test_an_oem_s_firmware_with_fans_needs_none_either(self):
        """An HP desktop's fans come from hp-wmi-sensors."""
        self.assertFalse(_hinted("i9-12900k"))


class TestAManagementController(unittest.TestCase):
    """A server's fans are its BMC's, and it was sent to sensors-detect."""

    DUMP = "xeon-e5-2640-x2"

    def test_it_says_whose_they_are_and_looks_for_no_driver(self):
        self.assertFalse(_hinted(self.DUMP))
        shown = screens.section(self.DUMP, "Sensores")
        self.assertNotIn("sensors-detect", screens.screen(self.DUMP))
        self.assertIn(_("prov.hwmon.bmc"), shown)
        self.assertIn("sudo ipmitool sensor", shown)

    def test_the_drivers_folder_alone_is_no_controller(self):
        """/sys/class/ipmi comes with the module, with or without one."""
        with volcado.mounted(EQUIPOS / self.DUMP) as root:
            (root / "sys/devices/platform/ipmi_bmc.0").rmdir()
            self.assertTrue((root / "sys/class/ipmi").is_dir())
            collector = Collector()
            try:
                snapshot = collector.snapshot()
            finally:
                collector.close()
        self.assertIn(hwmon.SUPERIO, [hint.module for hint in snapshot.driver_hints])
        self.assertNotIn("sensors.bmc", [note.path for note in snapshot.notes])

    def test_a_board_that_reads_its_own_fans_needs_no_notice(self):
        """A workstation's board with both: its Super I/O is read already."""
        fan = Sensor(key="nct6798/fan1", chip="nct6798", device="b", label="f", kind=SensorKind.FAN,
                     value=900.0, device_kind=DeviceKind.BOARD)
        # Whichever machine runs the suite: an ARM has no Super I/O to miss.
        for machine, missing in (("x86_64", True), ("aarch64", False)):
            with self.subTest(machine=machine), \
                    mock.patch.object(hwmon.rawcpuid, "machine", return_value=machine):
                self.assertFalse(hwmon.HwmonSensors._board_unread([fan], laptop=False))
                self.assertIs(hwmon.HwmonSensors._board_unread([], laptop=False), missing)


if __name__ == "__main__":
    unittest.main()
