"""A USB stick is not a hard disk.

Over USB the kernel marks nearly every device as rotational, so a pen drive
showed «HDD», with dashes for a temperature and a diagnosis it doesn't keep.
"""

import dataclasses
import json
import os
import pathlib
import unittest

from silux import render, sysroot, volcado
from silux.i18n import _
from silux.providers.storage import _kind, _speaks_uas
from tests.test_equipos import EQUIPOS

USB_DEVICE = "devices/pci0000:00/0000:00:14.0/usb2/2-1/2-1:1.0/host6/target6:0:0/6:0:0:0"


def _plug(raiz: pathlib.Path, removable: bool) -> None:
    """A USB mass storage device as the kernel lays it out in sysfs."""
    sys_ = raiz / "sys"
    device = sys_ / USB_DEVICE
    block = device / "block" / "sdb"
    (block / "queue").mkdir(parents=True)
    (block / "size").write_text("241172480\n")            # 115.2 GB in 512 B sectors
    (block / "removable").write_text("1\n" if removable else "0\n")
    (block / "queue" / "rotational").write_text("1\n")
    (block / "queue" / "logical_block_size").write_text("512\n")
    (device / "model").write_text("DataTraveler 3.0\n")
    (device / "vendor").write_text("Kingston\n")
    os.symlink(os.path.relpath(device, block), block / "device")
    os.symlink(os.path.relpath(block, sys_ / "block"), sys_ / "block" / "sdb")


def _snapshot(removable: bool, permissions: bool, says: bytes | None = None):
    """`says`: its USB descriptors, as a report keeps what they tell."""
    from silux.collector import Collector
    from tests.interval import second_snapshot

    with volcado.mounted(EQUIPOS / "i5-10400") as raiz:
        _plug(raiz, removable)
        if says is not None:
            (raiz / "sys" / USB_DEVICE.split("/2-1:")[0] / "speed").write_text("5000\n")
            kept = raiz / "grabado.json"
            kept.write_text(json.dumps({**json.loads(kept.read_text()),
                                        "usbuas": {"2-1": _speaks_uas(says)}}))
        sysroot.forget()
        recolector = Collector()
        try:
            f = second_snapshot(recolector)
        finally:
            recolector.close()
    if permissions:
        # Given, and the stick answered no diagnosis, as it doesn't keep one.
        f = dataclasses.replace(f, notes=tuple(n for n in f.notes if n.path != "disks.health"))
    return f


def _page(f):
    from tests import pantalla, qt
    qt.app()
    gestor = pantalla.Ventana(f)
    ventana = gestor.__enter__()
    ventana.select_section("Almacenamiento")
    return gestor, ventana.stack.currentWidget()


class TestTheKind(unittest.TestCase):

    def test_over_usb_rotational_says_nothing(self):
        self.assertEqual(_kind(1, "usb", removable=True), "Flash")
        self.assertIsNone(_kind(1, "usb", removable=False))
        self.assertEqual(_kind(0, "usb", removable=False), "SSD")
        self.assertEqual(_kind(1, "sata"), "HDD")

    def test_a_removable_one_isnt_always_a_pen_drive(self):
        """An NVMe's case may be set to say it is removable."""
        self.assertIsNone(_kind(1, "usb", removable=True, in_a_case=True))
        self.assertEqual(_kind(1, "usb", removable=True, model="Portable SSD T5"), "SSD")


# What two devices say of themselves: the device's 18 bytes, a configuration
# and its interfaces with their endpoints. WRITTEN BY HAND after the USB Mass
# Storage and UAS specifications: a pen drive, with bulk-only transport; and
# a disk's case, which has UAS as a second way to the same interface.
_DEVICE = bytes((18, 1, 0, 3, 0, 0, 0, 9, 0x51, 9, 0x66, 0x16, 0, 1, 1, 2, 3, 1))
_CONFIGURATION = bytes((9, 2, 32, 0, 1, 1, 0, 0xC0, 50))
_ENDPOINTS = bytes((7, 5, 0x81, 2, 0, 2, 0)) + bytes((7, 5, 2, 2, 0, 2, 0))
PEN_DRIVE = _DEVICE + _CONFIGURATION + bytes((9, 4, 0, 0, 2, 8, 6, 0x50, 0)) + _ENDPOINTS
CASE = PEN_DRIVE + bytes((9, 4, 0, 1, 2, 8, 6, 0x62, 0)) + _ENDPOINTS


class TestADisksCase(unittest.TestCase):

    def test_by_what_the_device_offers(self):
        for said, uas in ((PEN_DRIVE, False), (CASE, True), (b"", False), (_DEVICE, False),
                          (CASE[:-20], False), (_DEVICE + b"\0\0" + CASE, False)):
            with self.subTest(len(said)):
                self.assertEqual(_speaks_uas(said), uas)

    def test_what_the_page_says_it_is(self):
        """Marked as removable, both: a pen drive is one, and what is in a
        case isn't known."""
        for said, kind in ((PEN_DRIVE, "Flash"), (CASE, None)):
            with self.subTest(kind):
                disk = next(d for d in _snapshot(True, permissions=False, says=said).disks
                            if d.name == "sdb")
                self.assertEqual((disk.kind, disk.wears_fast), (kind, kind == "Flash"))


class TestAPenDrive(unittest.TestCase):

    def test_named_as_flash_without_dashes(self):
        f = _snapshot(removable=True, permissions=True)
        stick = next(d for d in f.disks if d.name == "sdb")
        self.assertEqual((stick.kind, stick.transport, stick.removable), ("Flash", "usb", True))
        ventana, pagina = _page(f)
        try:
            ficha = pagina._cards["sdb"].grid
            self.assertEqual(ficha._values[_("gpu.vram.type")].full_text(), _("storage.kind.flash"))
            for clave in ("gpu.sensor.temp", "storage.field.hours", "storage.field.written",
                          "storage.field.life"):
                with self.subTest(campo=clave):
                    self.assertFalse(ficha._values[_(clave)].isVisibleTo(pagina))
            # What it doesn't have, on its card's title.
            self.assertIn(_("storage.na.flash"), pagina._cards["sdb"]._title_label.toolTip())
        finally:
            ventana.__exit__(None, None, None)

    def test_without_permissions_it_asks_for_nothing(self):
        # It keeps no diagnosis to give with them: no padlock, as with them.
        ventana, pagina = _page(_snapshot(removable=True, permissions=False))
        try:
            self.assertFalse(pagina._cards["sdb"].grid.is_locked(_("storage.field.hours")))
            self.assertIn(_("storage.na.flash"), pagina._cards["sdb"]._title_label.toolTip())
        finally:
            ventana.__exit__(None, None, None)

    def test_a_fixed_usb_disk_has_no_kind_and_says_why(self):
        window, page = _page(_snapshot(removable=False, permissions=True))
        try:
            grid = page._cards["sdb"].grid
            # It has a kind, which can't be known over USB: «—» with why.
            kind = grid._values[_("gpu.vram.type")]
            # The row itself: in this window the cards aren't laid out yet.
            self.assertFalse(kind.isHidden())
            self.assertEqual(kind.full_text(), "—")
            self.assertIn(_("storage.na.kind.usb"), kind.toolTip())
        finally:
            window.__exit__(None, None, None)

    def test_the_badge_names_it(self):
        self.assertEqual(render.disk_kind("Flash"), _("storage.kind.flash"))
        self.assertEqual(render.disk_kind("SSD"), "SSD")


if __name__ == "__main__":
    unittest.main()
