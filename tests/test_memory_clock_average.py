"""A Radeon's averaged memory clock is called the average.

`average_uclk_frequency` is the memory clock's mean over the firmware's
window (SMU 13's `AverageMemclkFrequencyPostDs`), and it was shown as
«Memory (effective)». On an RX 7900 XTX it said 575 MHz with the clock at
456: neither the clock nor the data rate.
"""

import pathlib
import shutil
import struct
import tempfile
import unittest

from silux.i18n import _
from silux.model import SensorKind
from tests.test_equipos import EQUIPOS, foto, shared_snapshot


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


class TestOnAnApu(unittest.TestCase):
    """From Rembrandt to the Ryzen 9000's graphics, what gpu_metrics calls
    the average is the clock now, read apart (`amdgpu.SMU13_APU_FAMILIES`): a
    Hawk Point's jumps between 1000 and 2800 MHz, and a report had one figure
    in Graphics and the other in Sensors."""

    APUS = ("ryzen7-8700g", "ryzen7-8745hs", "ryzen9-7900", "ryzen9-9950x3d",
            "ryzen9-9950x3d-rtx5090")

    def _clock(self, snapshot):
        gpu = next(g for g in snapshot.gpus if g.gives_vddcr_vdd)
        [sensor] = [s for s in snapshot.sensors if s.key.endswith("/clk_mem_avg")
                    and s.device_key == f"gpu:{gpu.pci_slot}"]
        return gpu, sensor

    def test_one_clock_and_no_average(self):
        for dump in self.APUS:
            with self.subTest(dump=dump):
                gpu, sensor = self._clock(shared_snapshot(EQUIPOS / dump))
                self.assertIsNone(gpu.memory_average_hz)
                self.assertEqual((sensor.label, sensor.value * 1e6),
                                 (_("sensor.mem"), gpu.clocks.memory_hz))

    def test_when_it_jumps_between_the_two_readings(self):
        with tempfile.TemporaryDirectory() as folder:
            copy = pathlib.Path(folder) / "copy"
            shutil.copytree(EQUIPOS / "ryzen7-8745hs", copy, symlinks=True)
            [table] = [path for path in copy.glob("sys/devices/pci*/*/*/gpu_metrics")]
            data = bytearray(table.read_bytes())
            struct.pack_into("<H", data, 68, 1000)          # average_uclk_frequency
            table.write_bytes(data)
            gpu, sensor = self._clock(foto(copy)[0])
        self.assertEqual((gpu.clocks.memory_hz, sensor.value), (2_800_000_000, 2800.0))

    def test_a_card_keeps_its_average(self):
        for dump in ("7800x3d", "i5-8600k"):
            with self.subTest(dump=dump):
                self.assertTrue(any(g.memory_average_hz
                                    for g in shared_snapshot(EQUIPOS / dump).gpus))


if __name__ == "__main__":
    unittest.main()
