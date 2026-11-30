"""A GPU's power and voltage are read once per snapshot.

The graphics page and the sensor tree both show them, from the same hwmon
files. Read twice, a card at rest gave 15 W on one and 32 W on the other in
the same report: its reading moves from one millisecond to the next. Here
the files give a new value at every read, as they do on the card.
"""

import itertools
import unittest
from unittest import mock

from silux import volcado
from silux.collector import Collector
from silux.model import SensorKind
from silux.providers import base
from tests.test_equipos import EQUIPOS

# Each file and the step it moves at every read: a watt, in microwatts, and
# a millivolt.
MOVING = {"power1_average": 1_000_000, "in0_input": 1}


def snapshot_with_moving_files():
    real_read_text = base.read_text
    counter = itertools.count(1)

    def moving(path):
        value = real_read_text(path)
        step = next((s for name, s in MOVING.items() if path.endswith(name)), None)
        if value is not None and step is not None:
            return str(int(value) + next(counter) * step)
        return value

    with volcado.mounted(EQUIPOS / "7800x3d"), \
            mock.patch.object(base, "read_text", side_effect=moving):
        collector = Collector()
        try:
            return collector.snapshot()
        finally:
            collector.close()


class TestOneReading(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.snapshot = snapshot_with_moving_files()
        cls.gpu = next(g for g in cls.snapshot.gpus if g.driver == "amdgpu")
        cls.tree = [s for s in cls.snapshot.sensors if s.chip == "amdgpu"]

    def test_the_power(self):
        power = next(s for s in self.tree if s.kind is SensorKind.POWER)
        self.assertEqual(power.value, self.gpu.power_w)

    def test_the_voltage(self):
        core = next(s for s in self.tree if s.kind is SensorKind.VOLTAGE)
        self.assertEqual(core.value, self.gpu.voltage_v)


if __name__ == "__main__":
    unittest.main()
