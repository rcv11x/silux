"""usb.ids with a device's maker but not its product still names the maker.

A netbook's webcam (0bda:5801) writes «Generic» as its maker, a filler, and
the tester's usb.ids had Realtek (0bda) but not that product: the lookup
answered nothing, and Devices showed no maker at all.
"""

import json
import shutil
import tempfile
import unittest
from unittest import mock

from silux import render, usbids, volcado
from silux.collector import Collector
from tests.interval import fake_clock, next_snapshot
from tests.test_equipos import EQUIPOS

DUMP = EQUIPOS / "atom-n470"
# Realtek's section, as hwdata writes it, without 5801.
USB_IDS = ("0bd7  Andrea Electronics\n"
           "0bda  Realtek Semiconductor Corp.\n"
           "\t5800  USB2.0 Camera\n\t5802  USB2.0 Camera\n"
           "0bdb  Ericsson Business Mobile Networks BV\n")


class _WithUsbIds(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        path = f"{tmp.name}/usb.ids"
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(USB_IDS)
        patch = mock.patch.object(usbids, "CANDIDATE_PATHS", (path,))
        patch.start()
        self.addCleanup(patch.stop)


class TestTheDatabase(_WithUsbIds):

    def test_the_maker_without_the_product(self):
        self.assertEqual(usbids.lookup(0x0BDA, 0x5801), ("Realtek Semiconductor Corp.", None))
        self.assertEqual(usbids.lookup(0x0BDA, 0x5800),
                         ("Realtek Semiconductor Corp.", "USB2.0 Camera"))
        self.assertIsNone(usbids.lookup(0x1234, 0x5801))


class TestTheWebcam(_WithUsbIds):

    def test_devices_names_its_maker(self):
        # As a dump made before the lookup was recorded: it answers from
        # the file, the patched usb.ids.
        copy = f"{self.tmp}/atom"
        shutil.copytree(DUMP, copy, symlinks=True)
        recording = json.loads(open(f"{copy}/grabado.json", encoding="utf-8").read())
        recording.pop("usbids", None)
        with open(f"{copy}/grabado.json", "w", encoding="utf-8") as handle:
            json.dump(recording, handle)
        with volcado.mounted(copy), fake_clock() as clock:
            collector = Collector()
            try:
                collector.snapshot()
                snapshot = next_snapshot(collector, clock)
            finally:
                collector.close()
        webcam = next(d for d in snapshot.usb_devices if d.usb_id == "0bda:5801")
        self.assertEqual(render.usb_maker(webcam), "Realtek")


if __name__ == "__main__":
    unittest.main()
