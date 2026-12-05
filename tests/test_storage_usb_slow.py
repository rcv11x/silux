"""A disk on a slow USB link says so on its card in Almacenamiento, and
only what is known.

A device that is USB 3 and runs at USB 2's speed declares version 2.10 (the
USB 3 specification asks it to), so a bridge at 480 Mb/s with 2.10 may be
USB 3 or not: the note says what it would take, not that it is. One that
declares 2.00 is USB 2.
"""

import unittest

from silux import render
from silux.i18n import _
from tests import geometry, pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

CASES = (
    # A pen drive that is USB 2 (2.00) at 480 Mb/s.
    ("celeron-560", "sdb", 2.0, "storage.usb.usb2"),
    # An SSD in a box that declares 2.10 at 480 Mb/s: it may be USB 3.
    ("i7-4710hq", "sdb", 2.1, "storage.usb.highspeed"),
    # The same SSD at 12 Mb/s, USB 1.1's speed.
    ("core2-p8400", "sdc", 2.1, "storage.usb.fullspeed"),
    # At 5 Gb/s: nothing to say.
    ("i5-5200u", "sdb", 3.2, None),
)


def _disk(dump, name):
    return {d.name: d for d in shared_snapshot(EQUIPOS / dump).disks}[name]


class TestTheNote(unittest.TestCase):

    def test_each_case_reads_its_version_and_says_what_is_known(self):
        for dump, name, version, key in CASES:
            disk = _disk(dump, name)
            with self.subTest(dump=dump, disk=name):
                self.assertEqual(disk.usb_version, version)
                self.assertEqual(render.disk_link_note(disk), _(key) if key else None)


@unittest.skipIf(QApplication is None, "no PySide6")
class TestOnItsCard(unittest.TestCase):

    def test_the_card_says_it(self):
        app = qt.app()
        for dump, name, _version, key in CASES:
            with self.subTest(dump=dump, disk=name), \
                    pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
                window.select_section("Almacenamiento")
                geometry.settle(app)
                foot = window.storage_page._cards[name].pie
                if key:
                    self.assertIn(_(key), foot.text())
                    self.assertTrue(foot.isVisibleTo(window.storage_page))
                else:
                    self.assertNotIn("USB", foot.text())


if __name__ == "__main__":
    unittest.main()
