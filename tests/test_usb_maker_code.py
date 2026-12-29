"""A USB device whose own maker string is a code or a filler is not shown
with it: an integrated camera said «BSW-V06-200512», a firmware version,
where its maker goes, and a USB camera and card readers say «Generic».
Without it, the maker is looked for in usb.ids, as for a device that writes
none.

The strings are every other maker string of the dumps."""

import tempfile
import unittest
from unittest import mock

from silux import usbids
from tests import pantalla, qt
from tests.screens import section
from tests.test_equipos import EQUIPOS, foto
from tests.test_interface_language import visible_texts

MAKERS = ("8BitDo", "ACTIONS", "Broadcom Corp", "GenesysLogic", "ITE Tech. Inc.",
          "JMicron", "Jieli Technology", "KTMicro", "Kingcome", "Kingston", "Logitech",
          "MediaTek Inc.", "Microsoft Inc.", "Realtek", "SunplusIT INC.", "Yiancar-Designs",
          "Yubico")


class TestTheRule(unittest.TestCase):

    def test_a_code_is_no_maker(self):
        self.assertIsNone(usbids.maker_string("BSW-V06-200512"))

    def test_generic_is_no_maker(self):
        for filler in ("Generic", "generic", "GENERIC"):
            with self.subTest(filler=filler):
                self.assertIsNone(usbids.maker_string(filler))

    def test_usb_is_no_maker(self):
        """A Ryzen 9 3900X's SanDisk stick writes « USB» as its maker
        (December 2026): usb.ids has 0781 as SanDisk Corp."""
        for filler in (" USB", "USB", "usb"):
            with self.subTest(filler=filler):
                self.assertIsNone(usbids.maker_string(filler))
        self.assertIsNotNone(usbids.maker_string("USB Microphone Inc."))

    def test_no_manufacturer_is_no_maker(self):
        """What the hub of a server's management controller writes."""
        self.assertIsNone(usbids.maker_string("no manufacturer"))
        self.assertNotIn("no manufacturer", section("xeon-e5-2640-x2", "Dispositivos"))

    def test_nor_on_the_devices_page(self):
        qt.app()
        with pantalla.Ventana(foto(EQUIPOS / "i5-4590")[0]) as window:
            window.select_section("Dispositivos")
            qt.app().processEvents()
            texts = visible_texts(window.stack.currentWidget())
        self.assertIn("NGS XPRESSCAM2000", texts)
        self.assertNotIn("Generic", texts)

    def test_every_other_maker_of_the_dumps_stays(self):
        for maker in MAKERS:
            with self.subTest(maker=maker):
                self.assertEqual(usbids.maker_string(maker), maker)


# The vendor's lines in hwdata's usb.ids (version 2026.06.26), and another
# name for a vendor the dump did record, which must not be taken.
USB_IDS = ("13d3  IMC Networks\n\t784b  XHC Camera\n"
           "8087  Not what the dump recorded\n\t0024  Not this one either\n")


class TestTheCamera(unittest.TestCase):
    """The dump was made before Silux asked usb.ids about this camera: the
    question is answered from the file of the machine that mounts it, as
    for a dump older than the recording."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        path = f"{cls.tmp.name}/usb.ids"
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(USB_IDS)
        with mock.patch.object(usbids, "CANDIDATE_PATHS", (path,)):
            cls.snapshot = foto(EQUIPOS / "i7-3517u")[0]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _devices(self):
        return {u.usb_id: u for u in self.snapshot.usb_devices}

    def test_its_maker_comes_from_usb_ids(self):
        camera = self._devices()["13d3:784b"]
        self.assertIsNone(camera.vendor)
        self.assertEqual(camera.ids_vendor, "IMC Networks")
        self.assertEqual(camera.product, "Integrated Camera")

    def test_what_the_dump_recorded_still_wins(self):
        self.assertEqual(self._devices()["8087:0024"].ids_vendor, "Intel Corp.")

    def test_on_the_devices_page(self):
        qt.app()
        with pantalla.Ventana(self.snapshot) as window:
            window.select_section("Dispositivos")
            qt.app().processEvents()
            texts = visible_texts(window.stack.currentWidget())
        self.assertIn("IMC Networks", texts)
        self.assertNotIn("BSW-V06-200512", texts)


if __name__ == "__main__":
    unittest.main()
