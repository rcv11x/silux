"""A Bluetooth adapter on USB that writes no name of its own is named from
usb.ids, as the USB list names it: a ThinkCentre M80q's Intel AX201 read
«Adaptador» in Devices while its USB row said «AX201 Bluetooth»."""

import unittest

from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_interface_language import visible_texts


class TestTheAdapterIsNamed(unittest.TestCase):

    def test_from_usb_ids(self):
        adapters = shared_snapshot(EQUIPOS / "i5-10500t").bluetooth
        self.assertEqual([(a.name, a.product, a.bus) for a in adapters],
                         [("hci0", "AX201 Bluetooth", "usb")])

    def test_on_the_devices_page(self):
        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "i5-10500t")) as window:
            window.select_section("Dispositivos")
            qt.app().processEvents()
            texts = " ".join(visible_texts(window.stack.currentWidget()))
        self.assertIn("AX201 Bluetooth · por USB", texts)

    def test_a_name_the_adapter_writes_still_comes_first(self):
        adapters = shared_snapshot(EQUIPOS / "i7-3517u").bluetooth
        self.assertIn("MERCUSYS Bluetooth Adapter", [a.product for a in adapters])


if __name__ == "__main__":
    unittest.main()
