"""What a board chip can't read is no reading (`model.BOARD_PLAUSIBLE`).

A Gigabyte X570's WMI temperature gave -75, -89, -90 and 102 °C under load
(tests/fixtures/series/), and an it87's 8-bit signed register saturates at
-128 or 127 °C. None of that is a board part's temperature: it stays out of
Sensors' extremes and chart, and out of Home.
"""

import dataclasses
import unittest

from silux.model import SensorKind
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados
from tests.test_lone_readings import board_sensors, series, tracked


def board(key: str, value: float):
    return dataclasses.replace(board_sensors()[key], value=value)


class TestWhatABoardChipCantRead(unittest.TestCase):

    def test_the_wmi_temperature_under_load(self):
        # As Sensors keeps it: neither -90 nor the 102 that follows it.
        key = "gigabyte_wmi/temp6"
        raw = [s[key] / 1000 for s in series("x570-it8688-carga")]
        self.assertEqual((min(raw), max(raw)), (-90, 102))
        extremes = tracked("x570-it8688-carga").get(key)
        self.assertEqual((extremes.minimum, extremes.maximum), (42, 45))

    def test_below_any_board_part_or_above_it(self):
        for value, can in ((-41, False), (-40, True), (150, True), (151, False)):
            with self.subTest(value=value):
                self.assertIs(board("gigabyte_wmi/temp6", value).plausible, can)

    def test_the_ends_of_an_8_bit_register(self):
        for value, can in ((-128, False), (127, False), (126, True)):
            with self.subTest(value=value):
                self.assertIs(board("it8688_40050607/temp1", value).plausible, can)

    def test_a_fan_that_turns_backwards_or_too_fast(self):
        # it87 answers -1 RPM when its counter reads 0.
        for value, can in ((-1, False), (0, True), (30_000, True), (30_001, False)):
            with self.subTest(value=value):
                self.assertIs(board("it8688_40050607/fan1", value).plausible, can)

    def test_a_voltage_below_zero_or_past_thirty(self):
        for value, can in ((-0.012, False), (0, True), (30.1, False)):
            with self.subTest(value=value):
                self.assertIs(board("it8688_40050607/in0", value).plausible, can)

    def test_only_the_board(self):
        # A processor's own probe has its own limits, not a board's.
        cpu = board_sensors()["k10temp/temp1"]
        self.assertIs(dataclasses.replace(cpu, value=127).plausible, True)

    def test_not_a_chip_only_shown_with_the_board(self):
        # A Corsair power supply's mains input, 230 V: corsair-psu isn't a
        # board chip, it only hangs there for want of another device.
        v_in = next(s for s in shared_snapshot(EQUIPOS / "ryzen9-7950x").sensors
                    if s.chip == "corsairpsu" and s.chip_label == "v_in")
        self.assertEqual(v_in.value, 230.0)
        self.assertIs(v_in.plausible, True)

    def test_the_dumps_board_readings_it_drops(self):
        """Two inputs with nothing connected, at -55 °C on an X870E's two
        it87, and no other reading of any dump."""
        nothing = {("ryzen9-9950x3d-rtx5090", "it8696_a00a0908/temp6"),
                   ("ryzen9-9950x3d-rtx5090", "it87952_a00a0908/temp2")}
        for folder in volcados():
            snapshot = shared_snapshot(folder)
            for sensor in snapshot.sensors:
                if sensor.kind is SensorKind.TEMPERATURE and sensor.value < -273:
                    # Zero kelvin: what a Surface's firmware answers for a
                    # probe it hasn't. It is one of those the rule is for.
                    self.assertFalse(sensor.plausible)
                    continue
                if sensor.device_kind == "board" and sensor.kind in (
                        SensorKind.TEMPERATURE, SensorKind.FAN, SensorKind.VOLTAGE):
                    with self.subTest(dump=folder.name, sensor=sensor.key):
                        self.assertIs(sensor.plausible, (folder.name, sensor.key) not in nothing,
                                      sensor.value)


class TestOnHome(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from tests import qt

        qt.app()

    def _status(self, value: float) -> str:
        """Home's status line with the IT8688's sixth probe, which declares
        90 °C, reading `value`."""
        from tests import pantalla

        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        key = "it8688_40050607/temp6"
        self.assertEqual(next(s.high for s in snapshot.sensors if s.key == key), 90.0)
        changed = dataclasses.replace(snapshot, sensors=tuple(
            dataclasses.replace(s, value=value) if s.key == key else s
            for s in snapshot.sensors))
        with pantalla.Ventana(changed) as window:
            return window.home_page.status.text()

    def test_a_saturated_probe_is_no_alarm(self):
        from silux.i18n import _

        high = _("home.alarm.high.one").format(n=1)
        # A real reading past its limit is; the end of its register isn't.
        self.assertIn(high, self._status(95.0))
        self.assertNotIn(high, self._status(127.0))


if __name__ == "__main__":
    unittest.main()
