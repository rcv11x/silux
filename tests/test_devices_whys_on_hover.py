"""Devices: what explains a table goes on hover, not under it (interfaz 1.6).

How the USB tree is read, that paired Bluetooth devices aren't shown, and
why a USB device with only its maker's interface may need no driver were
paragraphs under each card. They go to the card title's tooltip and to that
device's row: the page keeps only the data.
"""

import unittest

from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_interface_language import visible_texts


def _devices_page(window):
    window.select_section("Dispositivos")
    for _turn in range(3):
        qt.app().processEvents()
    return window.stack.currentWidget()


class TestWhysOnHover(unittest.TestCase):

    def test_usb_and_bluetooth_on_their_titles(self):
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        self.assertTrue(snapshot.bluetooth)
        with pantalla.Ventana(snapshot) as window:
            page = _devices_page(window)
            texts = visible_texts(page)
            self.assertEqual(page.usb_card._title_label.toolTip(), _("dev.usb.pie"))
            self.assertEqual(page.bluetooth_card._title_label.toolTip(), _("dev.bt.pie"))
        self.assertNotIn(_("dev.usb.pie"), texts)
        self.assertNotIn(_("dev.bt.pie"), texts)

    def test_a_vendor_class_device_says_why_on_its_row(self):
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "i5-1340p")
        vendor = [u for u in snapshot.driverless_usb if u.vendor_class_only]
        self.assertTrue(vendor)
        with pantalla.Ventana(snapshot) as window:
            page = _devices_page(window)
            texts = visible_texts(page)
            table = page.nodriver
            rows = {row[0].full_text(): row[0].toolTip()
                    for row in table._cells[:table._rows]}
        from silux import render

        for device in vendor:
            self.assertIn(_("dev.nodriver.usb.vendor"), rows[render.usb_name(device)])
        self.assertNotIn(_("dev.nodriver.usb.vendor"), texts)


if __name__ == "__main__":
    unittest.main()
