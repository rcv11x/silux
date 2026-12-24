"""A HID device that says no more than that isn't called a controller.

HID is the class of keyboards, mice and gamepads, and also of an
uninterruptible power supply, a security key, a fan hub or a charger. With no
boot protocol all that is known is the class, and «mando o dispositivo de
entrada» was false for a third of those in the dumps.
"""

import unittest

from silux import i18n, render
from silux.model import UsbDevice
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestOnlyTheClassIsSaid(unittest.TestCase):
    def test_in_both_languages(self):
        device = UsbDevice(port="5-4", kind="input")
        before = i18n.current()
        self.addCleanup(i18n.set_language, before)
        for language, said in (("es", "dispositivo HID"), ("en", "HID device")):
            with self.subTest(language=language):
                i18n.set_language(language)
                self.assertEqual(render.usb_kind(device), said)

    def test_a_power_supply_and_a_fan_hub(self):
        for dump, name in (("ryzen7-5800x", "CP1500PFCLCDa"), ("ryzen9-7950x", "Commander PRO")):
            with self.subTest(dump=dump):
                kinds = {render.usb_kind(u) for u in shared_snapshot(EQUIPOS / dump).usb_devices
                         if name in (u.product or "")}
                self.assertEqual(kinds, {"dispositivo HID"})

    def test_a_keyboard_and_a_mouse_keep_their_names(self):
        kinds = {render.usb_kind(UsbDevice(port="1-1", kind=kind))
                 for kind in ("keyboard", "mouse", "keyboard_mouse")}
        self.assertEqual(kinds, {"teclado", "ratón", "teclado y ratón"})


if __name__ == "__main__":
    unittest.main()
