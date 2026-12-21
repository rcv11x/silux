"""A disk whose diagnosis was read and has no temperature: «Temperatura —»
said nothing; the row went and the foot said why. Since the 1.6 (D2) the row
stays, «—» with that why on hover.

The diagnosis is the one its report showed with permissions: a Samsung
PM830 mSATA with no temperature attribute, beside a Kingston SA400 whose
attribute 194 gave 35 °C.
"""

import dataclasses
import unittest

from silux.i18n import _
from silux.model import DiskHealth
from tests import geometry, pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

SECTOR = 512

PM830 = DiskHealth(
    power_on_hours=7760, power_cycles=3317,
    written_bytes=1_558_143_370 * SECTOR, read_bytes=2_709_701_315 * SECTOR,
    percentage_used=9, reallocated_sectors=0, uncorrectable_sectors=0,
    attributes=((5, 100, 0), (9, 98, 7760), (12, 96, 3317), (175, 100, 0), (176, 100, 0),
                (177, 91, 320), (178, 94, 22), (179, 95, 36), (180, 95, 780), (181, 100, 0),
                (182, 100, 0), (183, 100, 0), (187, 100, 0), (195, 200, 0), (198, 100, 0),
                (199, 253, 0), (232, 94, 386), (241, 99, 1_558_143_370),
                (242, 99, 2_709_701_315)))
SA400 = DiskHealth(power_on_hours=11527, power_cycles=2383)


def _read():
    snapshot = shared_snapshot(EQUIPOS / "i7-3517u")
    disks = []
    for disk in snapshot.disks:
        if disk.name == "sda":
            disk = dataclasses.replace(disk, temp_c=35.0, health=SA400)
        elif disk.name == "sdb":
            disk = dataclasses.replace(disk, health=PM830)
        disks.append(disk)
    return dataclasses.replace(
        snapshot, disks=tuple(disks),
        notes=tuple(n for n in snapshot.notes if n.path != "disks.health"))


@unittest.skipIf(QApplication is None, "no PySide6")
class TestThePm830(unittest.TestCase):

    def test_its_temperature_row_says_why_it_has_none(self):
        # The disk has a temperature and doesn't give it: «—», the why on
        # hover (interfaz 1.6, D2), not a hidden row and a paragraph.
        app = qt.app()
        with pantalla.Ventana(_read()) as window:
            window.select_section("Almacenamiento")
            geometry.settle(app)
            page = window.storage_page
            temperature = _("gpu.sensor.temp")
            pm830, sa400 = page._cards["sdb"], page._cards["sda"]
            value = pm830.grid.value_label(temperature)
            self.assertTrue(value.isVisibleTo(page))
            self.assertEqual(value.full_text(), "—")
            self.assertIn(_("storage.na.temp.sata"), value.toolTip())
            self.assertTrue(sa400.grid.value_label(temperature).isVisibleTo(page))
            self.assertNotIn(_("storage.na.temp.sata"), sa400.pie.text())


if __name__ == "__main__":
    unittest.main()
