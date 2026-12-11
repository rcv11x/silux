"""A maker that only repeats what is already said goes.

Two December 2026 reports: a Virtio GPU read «Fabricante: Red Hat» and
«Ensamblada por: Red Hat», and an 8BitDo adapter that writes its product's
name as its maker read «8BitDo Retro R8 Mouse Adapter · 8BitDo Retro R8 Mouse
Adapter» in Devices.
"""

import unittest

from silux import render
from silux.model import UsbDevice
from tests import screens
from tests.test_equipos import EQUIPOS


class TestMakerNotRepeated(unittest.TestCase):

    def test_a_card_assembled_by_its_chips_maker(self):
        graphics = screens.section(EQUIPOS / "qemu-kvm-virtio", "Gráficos")
        self.assertIn("- Fabricante: Red Hat", graphics)
        self.assertNotIn("- Ensamblada por: Red Hat", graphics)
        # A board partner's card keeps it.
        self.assertIn("- Ensamblada por: PowerColor", screens.section(EQUIPOS / "5800x3d", "Gráficos"))

    def test_a_usb_device_whose_maker_is_its_name(self):
        devices = screens.section(EQUIPOS / "ryzen9-9950x3d", "Dispositivos")
        self.assertIn("- 8BitDo Retro R8 Mouse Adapter · ratón", devices)
        same = UsbDevice(port="1-1", vendor="Pad X", product="Pad X", ids_vendor="Some Maker")
        self.assertEqual(render.usb_maker(same), "Some Maker")
        own = UsbDevice(port="1-1", vendor="8BitDo", product="Retro 87 Keyboard X")
        self.assertEqual(render.usb_maker(own), "8BitDo")


if __name__ == "__main__":
    unittest.main()
