"""An eMMC or an SD card asks no permissions for a diagnosis it doesn't have.

The MMC bus has no SMART: a Chromebook's eMMC and a Steam Deck's microSD
said their health needed the administrator, and with permissions nothing
more would have come.
"""

import unittest

from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

CARDS = (("celeron-n3060", "mmcblk0"), ("custom-apu-0405", "mmcblk0"))


class TestTheModel(unittest.TestCase):

    def test_no_diagnosis_to_read(self):
        for dump, name in CARDS:
            with self.subTest(dump=dump):
                disk = next(d for d in shared_snapshot(EQUIPOS / dump).disks if d.name == name)
                self.assertEqual(disk.transport, "mmc")
                self.assertFalse(disk.keeps_smart)

    def test_the_other_disks_still_do(self):
        # The Chromebook's USB stick and the Steam Deck's NVMe.
        for dump, name in CARDS:
            with self.subTest(dump=dump):
                others = [d for d in shared_snapshot(EQUIPOS / dump).disks if d.name != name]
                self.assertTrue(others)
                self.assertTrue(all(d.keeps_smart for d in others))


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestOnTheStoragePage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def test_no_padlock_and_it_says_why(self):
        for dump, _name in CARDS:
            with self.subTest(dump=dump), \
                    pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
                window.select_section("Almacenamiento")
                texts = pantalla.textos_de(window.storage_page)
                self.assertIn(_("disk.health.mmc.text"), texts)
                # On its card's title, with whatever else it doesn't have
                # (interfaz 1.6, D2).
                titles = [card._title_label.toolTip()
                          for card in window.storage_page._cards.values()]
                self.assertTrue(any(_("storage.na.mmc") in title for title in titles))


if __name__ == "__main__":
    unittest.main()
