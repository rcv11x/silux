"""A USB-C port's voltage and current are its power contract's, not a
measurement: «7.50 A · 20.000 V» came out as sensors, and no USB-C carries
7.5 A. They go under their own name; the 0 A of a port without a contract
isn't a reading, and a current no contract can have isn't shown.
"""

import unittest

from silux.i18n import _
from silux.model import SensorKind
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestThePorts(unittest.TestCase):

    def test_named_as_the_contract(self):
        for dump in ("ryzen-ai9-hx370", "i5-8350u"):
            with self.subTest(dump=dump):
                ports = [s for s in shared_snapshot(EQUIPOS / dump).sensors
                         if s.chip.startswith("ucsi")]
                self.assertTrue(ports)
                labels = {s.label for s in ports}
                self.assertLessEqual(labels, {_("sensor.contract.voltage"),
                                              _("sensor.contract.current")})
                self.assertFalse([s for s in ports if s.value == 0])

    def test_no_contract_above_five_amperes(self):
        # The kernel read 7.5 A; USB Power Delivery goes up to 5 A.
        ports = [s for s in shared_snapshot(EQUIPOS / "ryzen-ai9-hx370").sensors
                 if s.chip.startswith("ucsi")]
        self.assertEqual([s.label for s in ports], [_("sensor.contract.voltage")])

    def test_the_battery_still_measures(self):
        sensors = shared_snapshot(EQUIPOS / "i5-8350u").sensors
        battery = [s for s in sensors if s.chip == "BAT0" and s.kind is SensorKind.VOLTAGE]
        self.assertEqual([s.label for s in battery], [_("sensor.voltage")])


if __name__ == "__main__":
    unittest.main()
