"""A GPU voltage the driver leaves at 0 with the clock running is no reading.

Strix Point's driver fills VDDGFX and VDDSOC with 0 (`smu_v14_0_0_ppt.c`,
Linux 6.18). Silux showed «Voltaje: en reposo» with the GPU at 827 MHz, and
«Northbridge · 0.000 V» in Sensores. A core really at rest has no clock
either, and that one still says so.
"""

import pathlib
import tempfile
import unittest

from silux.i18n import _
from silux.model import DeviceKind, SensorKind
from silux.providers.base import voltages_left_at_zero
from tests.test_equipos import EQUIPOS, shared_snapshot


def _hwmon(**files) -> pathlib.Path:
    folder = pathlib.Path(tempfile.mkdtemp())
    for name, value in files.items():
        (folder / name).write_text(f"{value}\n")
    return folder


class TestTheRule(unittest.TestCase):

    def test_zero_with_the_clock_running(self):
        self.assertTrue(voltages_left_at_zero(_hwmon(in0_input=0, in1_input=0,
                                                     freq1_input=827000000)))

    def test_a_core_at_rest(self):
        self.assertFalse(voltages_left_at_zero(_hwmon(in0_input=0, freq1_input=0)))

    def test_a_real_voltage(self):
        self.assertFalse(voltages_left_at_zero(_hwmon(in0_input=0, in1_input=1020,
                                                      freq1_input=827000000)))


class TestStrixPoint(unittest.TestCase):

    def test_no_voltage(self):
        snapshot = shared_snapshot(EQUIPOS / "ryzen-ai9-hx370")
        self.assertIsNone(snapshot.gpus[0].voltage_v)
        self.assertFalse([s for s in snapshot.sensors
                          if s.device_kind == DeviceKind.GPU and s.kind is SensorKind.VOLTAGE])

    def test_not_at_rest_on_screen(self):
        from silux.ui import full_report
        from tests import qt

        qt.app()
        page = full_report.build(shared_snapshot(EQUIPOS / "ryzen-ai9-hx370"),
                                 sections=["graficos", "sensores"])
        self.assertNotIn(f"- {_('gpu.sensor.voltage')}: {_('gpu.clock.idle')}", page)
        self.assertNotIn("Northbridge", page)

    def test_a_card_that_measures_keeps_it(self):
        self.assertIsNotNone(shared_snapshot(EQUIPOS / "5800x3d").gpus[0].voltage_v)


if __name__ == "__main__":
    unittest.main()
