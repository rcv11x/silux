"""A Radeon's averaged memory clock is called the average.

`average_uclk_frequency` is the memory clock's mean over the firmware's
window (SMU 13's `AverageMemclkFrequencyPostDs`), and it was shown as
«Memory (effective)». On an RX 7900 XTX it said 575 MHz with the clock at
456: neither the clock nor the data rate.
"""

import unittest

from silux.i18n import _
from silux.model import SensorKind
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheAverage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        snapshot = shared_snapshot(EQUIPOS / "7800x3d")
        cls.gpu = next(g for g in snapshot.gpus if g.driver == "amdgpu")
        cls.clocks = {s.label: s.value for s in snapshot.sensors
                      if s.device_kind == "gpu" and s.kind is SensorKind.CLOCK}

    def test_its_own_field(self):
        self.assertEqual(self.gpu.clocks.memory_hz, 456_000_000)
        self.assertEqual(self.gpu.clocks.memory_average_hz, 575_000_000)

    def test_its_own_name_in_sensors(self):
        self.assertEqual(self.clocks[_("sensor.mem.average")], 575.0)
        self.assertNotIn("Memoria (efectiva)", self.clocks)

    def test_rdna_3_gives_it_as_gpu_z_does(self):
        # SMU 13's average is MEMCLK, already the figure GPU-Z gives.
        self.assertEqual(self.gpu.memory_average_hz, 575_000_000)


class TestOnRdna2(unittest.TestCase):
    """An RX 6600 (Navi 23, SMU 11): its firmware gives the average in UCLK,
    the driver's units like the current clock, 870 beside 875 MHz. Sensors
    showed the current one as GPU-Z does, 1750, and the average at half."""

    @classmethod
    def setUpClass(cls):
        snapshot = shared_snapshot(EQUIPOS / "i5-8600k")
        cls.gpu = next(g for g in snapshot.gpus if g.driver == "amdgpu")
        cls.clocks = {s.label: s.value for s in snapshot.sensors
                      if s.device_kind == "gpu" and s.kind is SensorKind.CLOCK}

    def test_the_average_in_the_same_scale_as_the_clock(self):
        self.assertEqual(self.gpu.clocks.memory_average_hz, 870_000_000)
        self.assertEqual(self.gpu.memory_average_hz, 1_740_000_000)
        self.assertEqual(self.clocks[_("sensor.mem")], 1750.0)
        self.assertEqual(self.clocks[_("sensor.mem.average")], 1740.0)


if __name__ == "__main__":
    unittest.main()
