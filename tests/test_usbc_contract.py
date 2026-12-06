"""A USB-C port measures nothing: «7.50 A · 20.000 V» came out as sensors,
and no USB-C carries 7.5 A.

With a Power Delivery contract its voltage and current are the contract's,
and go under that name. Without one, ucsi gives a fixed 5 V and the current
the Type-C link advertises: «5.000 V · 3.00 A» on a laptop was agreed by
nobody, and doesn't show. Nor do the 0 A of a port without a contract or a
current no contract can have.
"""

import pathlib
import tempfile
import unittest
from unittest import mock

from silux.i18n import _
from silux.model import SensorKind
from silux.providers import hwmon
from tests.test_equipos import EQUIPOS, shared_snapshot


def _ports(dump: str) -> list:
    return [s for s in shared_snapshot(EQUIPOS / dump).sensors if s.chip.startswith("ucsi")]


def _port(**files) -> list:
    with tempfile.TemporaryDirectory() as root:
        port = pathlib.Path(root) / "ucsi-source-psy-USBC000:001"
        port.mkdir()
        for name, text in files.items():
            (port / name).write_text(f"{text}\n")
        with mock.patch.object(hwmon, "POWER_SUPPLY", pathlib.Path(root)):
            return list(hwmon.HwmonSensors._read_power_supplies())


class TestThePorts(unittest.TestCase):

    def test_a_pd_contract_is_named_as_one(self):
        # No usb_type in this dump: 20 V only comes from a PD contract.
        self.assertEqual([(s.label, s.value) for s in _ports("ryzen-ai9-hx370")],
                         [(_("sensor.contract.voltage"), 20.0)])

    def test_no_contract_above_five_amperes(self):
        # The kernel read 7.5 A beside those 20 V; PD goes up to 5 A.
        self.assertFalse([s for s in _ports("ryzen-ai9-hx370")
                          if s.kind is SensorKind.CURRENT])

    def test_five_volts_without_a_contract_is_nothing_agreed(self):
        self.assertEqual(_ports("i5-8350u"), [])

    def test_usb_type_decides(self):
        typec = dict(online=1, voltage_now=5_000_000, current_now=3_000_000)
        self.assertEqual(_port(usb_type="[C] PD PD_PPS", **typec), [])
        contract = _port(usb_type="C [PD] PD_PPS", **typec)
        self.assertEqual([(s.label, s.value) for s in contract],
                         [(_("sensor.contract.voltage"), 5.0),
                          (_("sensor.contract.current"), 3.0)])

    def test_the_battery_still_measures(self):
        sensors = shared_snapshot(EQUIPOS / "i5-8350u").sensors
        battery = [s for s in sensors if s.chip == "BAT0" and s.kind is SensorKind.VOLTAGE]
        self.assertEqual([s.label for s in battery], [_("sensor.voltage")])


if __name__ == "__main__":
    unittest.main()
