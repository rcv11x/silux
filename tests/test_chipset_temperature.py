"""The chipset's temperature, under the board and by its name.

An AMD 600 or 800 series chipset publishes it through each Promontory 21's
USB controller (`prom21_xhci`), and it showed as a device of its own named
after the driver, «prom21_xhci · Temperature 1».
"""

import shutil
import unittest

from silux import render, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import DeviceKind
from tests.test_equipos import EQUIPOS, shared_snapshot

PROM21 = "sys/devices/pci0000:00/0000:00:02.1/0000:05:00.0/0000:06:0c.0/0000:10:00.0/hwmon/hwmon4"


def chipset_sensors(snapshot):
    return [s for s in snapshot.sensors if s.chip == "prom21_xhci"]


class TestOneChip(unittest.TestCase):

    def test_named_chipset_under_the_board(self):
        sensor, = chipset_sensors(shared_snapshot(EQUIPOS / "7800x3d"))
        self.assertEqual(render.sensor_label(sensor), _("sensor.chipset"))
        self.assertEqual(sensor.device_kind, DeviceKind.BOARD)
        self.assertAlmostEqual(sensor.value, 57.366)

    def test_its_chip_in_plain_words(self):
        self.assertEqual(render.chip_name("prom21_xhci"), "AMD")
        self.assertEqual(render.chip_name("pch_skylake"), "Intel")


class TestTwoChainedChips(unittest.TestCase):
    """An X670 chains two Promontory 21: «Chipset 1» and «Chipset 2»."""

    def test_numbered(self):
        with volcado.mounted(EQUIPOS / "7800x3d") as root:
            second = root / "sys/devices/platform/prom21-second/hwmon/hwmon10"
            shutil.copytree(root / PROM21, second, symlinks=True)
            (root / "sys/class/hwmon/hwmon10").symlink_to(second)
            collector = Collector()
            try:
                snapshot = collector.snapshot()
            finally:
                collector.close()
        labels = sorted(render.sensor_label(s) for s in chipset_sensors(snapshot))
        self.assertEqual(labels, [_("sensor.chipset.n").format(n=1),
                                  _("sensor.chipset.n").format(n=2)])


if __name__ == "__main__":
    unittest.main()
