"""A board's network cards, by their name: a Raspberry Pi's said «Model: —»,
and its Ethernet was a «USB 0424:7800, vendor-specific» among the devices.

The boards are MADE UP. That a Raspberry Pi 3 B+'s Ethernet is a USB device
0424:7800 of its maker's class with a node in the device tree, a real one's
report says; the Wi-Fi's two numbers, the kernel's table of them, and no
report yet. The x86 machine is the dump of a real one.

The cases: an SDIO card systemd's list names and one it doesn't; a USB one
usb.ids lacks, and what it is among the devices; one inside the chip, by the
chip its cable goes to, and with a driver that names none; a USB adapter
plugged in, not the board's; a number nobody knows; and an x86.
"""

import pathlib
import tempfile
import unittest
from unittest import mock

from silux import db, privacidad, render, usbids, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import to_jsonable
from silux.providers import board_net
from tests import made_up_arm as made_up
from tests.made_up_arm import Link
from tests.test_equipos import EQUIPOS, shared_snapshot

WIFI = made_up.LINKS["sys/class/net/wlan0"].split("/net/")[0]
LAN = f"{made_up.USB}/1-1/1-1.1/1-1.1.1"
# As systemd 257 has it, cut to one card of each kind.
HWDB = """# This file is part of systemd
sdio:c*v02D0*
 ID_VENDOR_FROM_DATABASE=Broadcom Corp.

sdio:c*v02D0dA9A6*
 ID_MODEL_FROM_DATABASE=BCM43438 combo WLAN and Bluetooth Low Energy (BLE)    # As in RPi3B

sdio:c*v0097d4076*
 ID_MODEL_FROM_DATABASE=WL1271
"""


class _Named(unittest.TestCase):

    def setUp(self):
        # Not by this machine's usb.ids: a Raspberry Pi OS's has the maker
        # and not the product.
        patch = mock.patch.object(usbids, "_lookup", lambda vendor, product: (
            "Microchip Technology, Inc. (formerly SMSC)", None) if vendor == 0x0424 else None)
        patch.start()
        self.addCleanup(patch.stop)

    def cards(self, files: dict) -> dict:
        self.snapshot = made_up.snapshot(files)
        return {card.name: card for card in self.snapshot.network}


class TestARaspberryPi(_Named):

    def test_its_wifi_by_the_kernels_table(self):
        card = self.cards(made_up.raspberry_pi())["wlan0"]
        self.assertEqual((card.vendor, card.model, card.model_source),
                         ("Broadcom", "BCM43455", "kernel"))
        self.assertIn("Linux 7.4", render.network_model_source(card))

    def test_its_ethernet_by_what_its_driver_calls_it(self):
        card = self.cards(made_up.raspberry_pi())["eth0"]
        self.assertEqual((card.model, card.usb_port), ("LAN7800", "1-1.1.1"))
        self.assertIn("LAN7800", render.network_name(card))

    def test_among_the_devices_too(self):
        self.cards(made_up.raspberry_pi())
        lan = next(d for d in self.snapshot.usb_devices if d.port == "1-1.1.1")
        self.assertEqual(lan.kind, "network")
        self.assertIn("LAN7800", render.usb_name(lan))

    def test_a_number_nobody_knows_says_nothing(self):
        cards = self.cards({**made_up.raspberry_pi(), f"{WIFI}/device": "0xffff\n",
                            f"{LAN}/idProduct": "9999\n"})
        self.assertEqual([cards[n].model for n in ("wlan0", "eth0")], [None, None])

    def test_an_adapter_plugged_in_isnt_the_boards(self):
        """Of its maker's class too, with no node in the device tree: what it
        is among the devices stays as on any other machine."""
        files = {name: text for name, text in made_up.raspberry_pi().items()
                 if name != f"{LAN}/of_node"}
        self.cards(files)
        lan = next(d for d in self.snapshot.usb_devices if d.port == "1-1.1.1")
        self.assertEqual(lan.kind, "vendor")


class TestSystemdsList(unittest.TestCase):

    def test_it_comes_first_and_only_whole(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp, "20-sdio-vendor-model.hwdb")
            path.write_text(HWDB)
            with mock.patch.object(board_net, "HWDB", (str(path) + ".none", str(path))):
                self.assertEqual(board_net._hwdb(0x02D0, 0xA9A6), (
                    "Broadcom Corp.", "BCM43438 combo WLAN and Bluetooth Low Energy (BLE)"))
                self.assertIsNone(board_net._hwdb(0x02D0, 0xA9BF))
                self.assertIsNone(board_net._hwdb(0x0097, 0x4076))      # no maker
        with mock.patch.object(board_net, "HWDB", ("/nonexistent",)):
            self.assertIsNone(board_net._hwdb(0x02D0, 0xA9A6))


class TestInsideTheChip(_Named):

    def test_the_chip_its_cable_goes_to(self):
        card = self.cards(made_up.le_potato())["end0"]
        self.assertEqual((card.model, card.model_source), ("Meson GXL Internal PHY", "phy"))
        self.assertEqual(render.network_model_source(card), _("net.model.phy"))

    def test_a_driver_for_any_names_none(self):
        phy = f"{made_up.MAC_IN_THE_CHIP}/mdio_bus/phy/driver"
        for name in ("Generic PHY", "Generic Clause 45 PHY"):
            with self.subTest(name):
                files = {**made_up.le_potato(), phy: Link(f"sys/bus/mdio_bus/drivers/{name}"),
                         f"sys/bus/mdio_bus/drivers/{name}/uevent": ""}
                self.assertIsNone(self.cards(files)["end0"].model)

    def test_nor_one_with_no_phy(self):
        files = {name: text for name, text in made_up.le_potato().items()
                 if not name.endswith("/phydev")}
        self.assertIsNone(self.cards(files)["end0"].model)


class TestItsNameInADump(unittest.TestCase):

    def test_end0_stays_and_one_named_by_hand_doesnt(self):
        tunnel = "sys/devices/virtual/net/ana-vpn"
        files = {**made_up.le_potato(), f"{tunnel}/address": privacidad.NO_MAC + "\n",
                 f"{tunnel}/operstate": "up\n", f"{tunnel}/type": "65534\n",
                 "sys/class/net/ana-vpn": Link(tunnel)}
        with made_up.mounted(files) as root, tempfile.TemporaryDirectory() as tmp:
            folder = volcado.dump("made-up", pathlib.Path(tmp),
                                  own=privacidad._own_serials(str(root)))
            names = sorted(path.name for path in (folder / "sys/class/net").iterdir())
            self.assertEqual(names, ["end0", "interfaz1"])
            for path in folder.rglob("*"):
                self.assertNotIn("ana-vpn", str(path.relative_to(folder)))
                if path.is_symlink():
                    self.assertNotIn("ana-vpn", str(path.readlink()))
                elif path.is_file():
                    self.assertNotIn(b"ana-vpn", path.read_bytes(), path)


class TestTheTable(unittest.TestCase):

    def test_as_the_kernel_names_them(self):
        for numbers, card in (((0x02D0, 0xA9BF), ("Broadcom", "BCM43455")),
                              ((0x04B4, 0xBD3D), ("Cypress", "CYW43439")),
                              ((0x02D0, 0x4335), ("Broadcom", "BCM4335/BCM4339")),
                              ((0x024C, 0xC822), ("Realtek", "RTL8822CS")),
                              ((0x02DF, 0x912D), ("Marvell", "88W8897")),
                              # Its Bluetooth, and a games console's.
                              ((0x02DF, 0x912E), None), ((0x02D0, 0x044B), None)):
            with self.subTest(numbers):
                self.assertEqual(db.sdio_card(*numbers), card)
        self.assertEqual(db.usb_network_card(0x0424, 0x7801), "LAN7801")


class TestWhereItIsSeen(_Named):

    def test_on_both_pages(self):
        from silux.ui import full_report
        from tests import qt

        qt.app()
        self.cards(made_up.raspberry_pi())
        text = full_report.build(self.snapshot)

        def section(key: str) -> str:
            return text.split(f"\n## {_(key)}\n")[1].split("\n## ")[0]

        self.assertIn("BCM43455", section("nav.network"))
        self.assertIn("LAN7800", section("nav.network"))
        devices = section("nav.devices")
        self.assertIn("LAN7800", devices)
        self.assertIn(_("usb.kind.network"), devices)
        self.assertNotIn(_("usb.kind.vendor"), devices)

    def test_a_dump_reads_them_again(self):
        for files, names in ((made_up.raspberry_pi(), {"BCM43455", "LAN7800"}),
                             (made_up.le_potato(), {"Meson GXL Internal PHY"})):
            with made_up.mounted(files), tempfile.TemporaryDirectory() as tmp:
                folder = volcado.dump("made-up", pathlib.Path(tmp), own={})
                with volcado.mounted(folder):
                    collector = Collector()
                    found = {c.model for c in collector.snapshot().network if c.model}
                    collector.close()
            self.assertEqual(found, names)

    def test_an_x86_says_what_it_said(self):
        for name in ("5800x3d", "i5-10400"):
            with mock.patch.object(board_net.db, "sdio_card", side_effect=AssertionError):
                snapshot = shared_snapshot(EQUIPOS / name)
            for card in to_jsonable(snapshot)["network"]:
                self.assertNotIn("model_source", card)
            self.assertNotIn("network", {d.kind for d in snapshot.usb_devices})


if __name__ == "__main__":
    unittest.main()
