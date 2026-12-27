"""An ASUS board's embedded controller is no Super I/O.

An ASUS TUF GAMING X670E-PLUS WIFI (December 2026) gave a few temperatures
and one fan through `asusec` (asus-ec-sensors, its embedded controller) and
nothing through `asus` (eeepc-wmi), and wasn't told to load its Super I/O's
driver: «asus» as a prefix took both for one. Its CPU and case fans are the
Super I/O's, which nct6775 knows on that board. `asus_wmi_sensors` does read
the Super I/O, through the firmware.
"""

import unittest

from silux.model import Sensor, SensorKind
from silux.providers import hwmon
from tests.architecture import as_x86


def _sensor(chip: str, kind=SensorKind.TEMPERATURE) -> Sensor:
    return Sensor(key=f"{chip}/x", chip=chip, device="Board", label="x", kind=kind, value=40.0)


def _asks_for_superio(chips) -> bool:
    hints = hwmon.HwmonSensors()._missing_drivers([_sensor(c) for c in chips], laptop=False)
    return any(hint.module == hwmon.SUPERIO for hint in hints)


@as_x86
class TestWhichAreSuperIo(unittest.TestCase):

    def test_an_embedded_controller_is_not(self):
        self.assertTrue(_asks_for_superio(["asusec", "asus", "k10temp", "spd5118"]))

    def test_asus_wmi_sensors_is(self):
        self.assertFalse(_asks_for_superio(["asus_wmi_sensors", "k10temp"]))

    def test_nor_are_the_others_moved(self):
        for chip in ("nct6799", "it8688", "atk0110"):
            with self.subTest(chip=chip):
                self.assertFalse(_asks_for_superio([chip, "k10temp"]))


if __name__ == "__main__":
    unittest.main()
