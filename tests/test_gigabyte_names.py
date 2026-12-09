"""A Gigabyte board's temperatures and fans named as Gigabyte names them.

it87 publishes «temp3» and «fan2»: where each probe and header is, only the
board's maker knows. The out-of-tree it87 driver keeps Gigabyte's names for
each SIV, the layout ID it puts in the chip's name (`it8688_40050607`).
Silux showed «Temperatura 1…6» and «Ventilador 1…5» on an X570 AORUS ELITE.
"""

import json
import pathlib
import unittest

from silux import db
from silux.model import SensorKind
from tests import qt
from tests.test_equipos import EQUIPOS, foto

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

TABLE = pathlib.Path(db.__file__).parent / "gigabyte_siv.json"
CHIP = "it8688_40050607"


class TestTheX570(unittest.TestCase):
    """The X570 AORUS ELITE with a Ryzen: its it87 chip, SIV 0x40050607."""

    @classmethod
    def setUpClass(cls):
        cls.snapshot = foto(EQUIPOS / "5800x3d")[0]
        cls.sensors = {s.key: s for s in cls.snapshot.sensors if s.chip == CHIP}

    def test_its_temperatures_and_fans_by_gigabytes_names(self):
        expected = {"temp1": "System 1", "temp2": "System 2", "temp3": "CPU",
                    "temp4": "PCIEX16", "temp5": "VRM MOS", "temp6": "PCH",
                    "fan1": "CPU_FAN", "fan2": "SYS_FAN1", "fan3": "SYS_FAN2",
                    "fan4": "PCH_FAN", "fan5": "CPU_OPT"}
        for channel, name in expected.items():
            with self.subTest(channel=channel):
                sensor = self.sensors[f"{CHIP}/{channel}"]
                self.assertEqual(sensor.label, name)
                self.assertTrue(sensor.label_from_board_table)
                self.assertFalse(sensor.unnamed)

    def test_its_voltages_keep_a_number(self):
        # Their name is only right with the table's scale, which is left out.
        voltages = [s for s in self.sensors.values() if s.kind is SensorKind.VOLTAGE
                    and s.chip_label is None]
        self.assertTrue(voltages)
        for sensor in voltages:
            with self.subTest(key=sensor.key):
                self.assertTrue(sensor.unnamed)
                self.assertFalse(sensor.label_from_board_table)

    @unittest.skipIf(QApplication is None, "sin PySide6")
    def test_the_row_says_where_the_name_comes_from(self):
        from silux.settings import Preferences
        from silux.tracking import Tracker
        from silux.ui import theme
        from silux.ui.pages.monitor import MonitorPage

        app = qt.app()
        page = MonitorPage(theme.palette_for(app, "dark"), Preferences().normalized(), Tracker())
        self.addCleanup(page.deleteLater)
        page.apply(self.snapshot)
        self.assertIn("Gigabyte", page.tree._rows[f"{CHIP}/temp5"].toolTip(1))
        self.assertIn("(temp5)", page.tree._rows[f"{CHIP}/temp5"].toolTip(1))


class TestTheTable(unittest.TestCase):

    def test_the_same_siv_is_another_board_on_intel(self):
        self.assertEqual(db.gigabyte_channel_name(CHIP, "temp6", "AuthenticAMD"), "PCH")
        self.assertEqual(db.gigabyte_channel_name(CHIP, "temp6", "GenuineIntel"), "System 2")

    def test_without_a_known_vendor_no_name(self):
        self.assertIsNone(db.gigabyte_channel_name(CHIP, "temp6", ""))

    def test_a_channel_named_two_ways_is_named_neither(self):
        # An X299 UD4's chip: the Skylake-X and Kaby Lake-X files name its
        # fan4 differently, and agree on the rest.
        self.assertIsNone(db.gigabyte_channel_name("it8686_2005080b", "fan4", "GenuineIntel"))
        self.assertEqual(db.gigabyte_channel_name("it8686_2005080b", "temp6", "GenuineIntel"),
                         "EC_TEMP1")

    def test_it_says_where_it_comes_from(self):
        source = json.loads(TABLE.read_text(encoding="utf-8"))["sources"]["it87"]
        self.assertEqual(len(source["commit"]), 40)
        self.assertTrue(source["files"])


if __name__ == "__main__":
    unittest.main()
