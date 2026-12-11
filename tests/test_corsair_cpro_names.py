"""A Commander PRO's fans and voltages say what they are.

Its fans read «fan5 4pin», the driver's label as it is, and its three
voltages «Voltaje 0/1/2» with a foot saying the driver doesn't tell what each
measures (December 2026, `ryzen9-7950x`). The driver writes each fan's label
from the connector type the device reports (`get_fan_cnct` in corsair-cpro.c,
Linux 7.3.8), and its documentation (Documentation/hwmon/corsair-cpro.rst)
says in0 is SATA 12 V, in1 SATA 5 V and in2 SATA 3.3 V.
"""

import unittest

from silux.model import SensorKind
from silux.providers.hwmon import _friendly
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestCommanderProNames(unittest.TestCase):

    def test_the_dumps_fans_and_voltages(self):
        sensors = [s for s in shared_snapshot(EQUIPOS / "ryzen9-7950x").sensors
                   if s.chip.startswith("corsaircpro")]
        fans = {s.label for s in sensors if s.kind is SensorKind.FAN}
        voltages = {s.label for s in sensors if s.kind is SensorKind.VOLTAGE}
        self.assertIn("Ventilador 5 · 4 pines", fans)
        self.assertIn("Ventilador 1 · 4 pines", fans)
        self.assertEqual(voltages, {"SATA 12 V", "SATA 5 V", "SATA 3.3 V"})
        self.assertFalse(any(s.unnamed for s in sensors if s.kind is SensorKind.VOLTAGE))

    def test_each_connector_type_the_driver_writes(self):
        self.assertEqual(_friendly("corsaircpro", "fan", "2", "fan2 3pin"),
                         "Ventilador 2 · 3 pines")
        self.assertEqual(_friendly("corsaircpro", "fan", "3", "fan3 other"),
                         "Ventilador 3 · otro tipo")

    def test_only_that_chip_and_that_shape(self):
        # Another chip's label, or one the driver didn't write this way, as is.
        self.assertEqual(_friendly("nct6799", "fan", "2", "fan2 4pin"), "fan2 4pin")
        self.assertEqual(_friendly("corsaircpro", "fan", "2", "pump"), "pump")
        # A fourth voltage the documentation doesn't name stays numbered.
        self.assertEqual(_friendly("corsaircpro", "in", "3", None), "Voltaje 3")


if __name__ == "__main__":
    unittest.main()
