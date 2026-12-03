"""What the firmware's memory table says, said as the firmware's.

A Gigabyte B650M's BIOS declared 128 GiB in its SMBIOS table, and 1.10 V for
DDR5-6000 modules running an EXPO profile. Memory read «takes up to 128 GiB»
as if it were the board's spec, and nothing said why the voltage could be
another: 6000 is a JEDEC speed, but above what the processor guarantees.
"""

import dataclasses
import unittest

from silux.i18n import _
from silux.model import MemoryArray, MemoryModule
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def memory_page(speed_mts=6000):
    from silux.settings import Preferences
    from silux.ui import theme
    from silux.ui.pages.memory import MemoryPage

    app = qt.app()
    # As the helper reads them: the table of the 7800X3D's report.
    modules = tuple(MemoryModule(populated=True, locator="DIMM 1", bank=f"P0 CHANNEL {c}",
                                 type="DDR5", size_bytes=16 << 30, speed_mts=6000,
                                 configured_mts=speed_mts, manufacturer="Kingston", rank=1,
                                 voltage_configured_mv=1100)
                    for c in "AB")
    snapshot = dataclasses.replace(
        shared_snapshot(EQUIPOS / "7800x3d"), modules=modules,
        memory_array=MemoryArray(slots=4, max_capacity_bytes=128 << 30, error_correction=3))
    page = MemoryPage(theme.palette_for(app, "dark"), Preferences())
    page.apply(snapshot)
    app.processEvents()
    return page


class TestTheFirmwaresFigures(unittest.TestCase):

    def test_the_maximum_said_as_the_bios_figure(self):
        page = memory_page()
        self.addCleanup(page.deleteLater)
        self.assertIn(_("memory.array.upto").format(tam="128 GiB"), page.subtitle.text())
        self.assertIn(_("memory.source.bios"), page.subtitle.text())

    def test_above_the_processors_maximum_the_voltage_may_be_another(self):
        page = memory_page()
        self.addCleanup(page.deleteLater)
        # Ryzen 7 7800X3D with two single-rank modules: 5200, by AMD's sheet.
        self.assertIn("(5200 MT/s)", page.spd_missing.text())
        self.assertIn(_("memory.na.voltage.overmax").split("{")[0], page.spd_missing.text())

    def test_not_at_the_processors_maximum(self):
        page = memory_page(speed_mts=5200)
        self.addCleanup(page.deleteLater)
        self.assertNotIn(_("memory.na.voltage.overmax").split("{")[0], page.spd_missing.text())


if __name__ == "__main__":
    unittest.main()
