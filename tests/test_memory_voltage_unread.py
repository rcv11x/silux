"""A module whose SPD wasn't read and whose firmware gives no voltage has
no voltage row: hidden and named at the foot, not a dash.

The modules are the ones its report showed with permissions: two DDR3
SODIMMs, the first one's SPD read (the dump's), the second one's chip not
registered, and a firmware table with no voltage for either.
"""

import dataclasses
import unittest

from silux import render
from silux.i18n import _
from silux.model import MemoryModule
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

SODIMM = 0x0D
GIB = 1024 ** 3


def _inspiron():
    snapshot = shared_snapshot(EQUIPOS / "i7-3517u")
    read = MemoryModule(locator="ChannelA-DIMM0", bank="BANK 0", populated=True,
                        size_bytes=4 * GIB, type="DDR3", form_factor=SODIMM,
                        speed_mts=1600, configured_mts=1600, rank=2,
                        manufacturer="SK Hynix", part_number="HMT351S6CFR8C-PB",
                        spd=snapshot.spd[0])
    unread = dataclasses.replace(read, locator="ChannelB-DIMM0", bank="BANK 2", spd=None)
    return dataclasses.replace(snapshot, modules=(read, unread))


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheUnreadModule(unittest.TestCase):

    def test_its_voltage_is_hidden_and_said(self):
        app = qt.app()
        snapshot = _inspiron()
        read, unread = snapshot.modules
        self.assertIsNone(unread.spd)
        self.assertEqual(render.memory_voltage(unread), render.DASH)
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Memoria")
            for _turn in range(3):
                app.processEvents()
            page = window.stack.currentWidget()
            first, second = page._slot_grids
            voltage = _("memory.field.voltage")
            self.assertTrue(first.value_label(voltage).isVisibleTo(page))
            self.assertFalse(second.value_label(voltage).isVisibleTo(page))
            self.assertIn(_("memory.na.voltage"), page.spd_missing.text())


if __name__ == "__main__":
    unittest.main()
