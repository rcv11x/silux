"""A board's network cards, by their name: a Raspberry Pi's said «Model: —»,
and its Ethernet was a «USB 0424:7800, vendor-specific» among the devices.

The boards are MADE UP. That a Raspberry Pi 3 B+'s Ethernet is a USB device
0424:7800 of its maker's class with a node in the device tree, a real one's
report says, and that its Wi-Fi gives 02d0:a9a6 and is a BCM43455, its owner
and its kernel's log. What its driver answers about the firmware is the
kernel's code, not yet a real one's word. The x86 machine is the dump of a
real one.

The cases: a Broadcom SDIO card, whose number is another chip's, by its
firmware or by none; another maker's, which systemd's list names or not; a USB one
usb.ids lacks, and what it is among the devices; one inside the chip, by the
chip its cable goes to, and with a driver that names none; a USB adapter
plugged in, not the board's; a number nobody knows; and an x86.
"""

import contextlib
import importlib.util
import lzma
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import db, ethtool, privacidad, render, sysroot, usbids, volcado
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


# How the firmware files end, as Raspberry Pi OS and linux-firmware ship them
# (December 2026), their lists of features cut short. The first is the one a
# real 3 B+ runs: its kernel's log says 7.45.265, of the same day.
FIRMWARE = {
    "cypress/cyfmac43455-sdio-standard.bin":
        "43455c0-roml/43455_sdio-pno-aoe-pktfilter Version: 7.45.265 (28bca26 CY) CRC: 68bafb8c "
        "Date: Tue 2023-08-29 01:51:02 PDT Ucode Ver: 1043.2170 FWID 01-b677b91b\0DVID 01-16dd0023\0",
    "cypress/cyfmac43430-sdio.bin":
        "43430a1-roml/sdio-g-pool-p2p Version: 7.45.98 (TOB) (56df937 CY) CRC: 442f3e3 Date: Mon "
        "2021-07-19 03:25:10 CDT Ucode Ver: 1043.213703 FWID 01-8e14b897\0DVID 01-85135dee\0",
    "brcm/brcmfmac43436-sdio.bin":
        "43436b0-roml/sdio-g-pool-p2p Version: 9.88.4.77 CRC: 143f9f15 Date: Thu 2022-03-31 "
        "17:25:16 CST Ucode Ver: 1043.20743 FWID: 01-3b307371\0",
}
# The names its driver looks for them by.
FIRMWARE_LINKS = {
    "brcm/brcmfmac43455-sdio.bin": "../cypress/cyfmac43455-sdio-standard.bin",
    "brcm/brcmfmac43455-sdio.raspberrypi,3-model-b-plus.bin":
        "../cypress/cyfmac43455-sdio-standard.bin",
    "brcm/brcmfmac43430-sdio.bin": "../cypress/cyfmac43430-sdio.bin",
}


@contextlib.contextmanager
def _wifi_firmware(running: str | None = "01-b677b91b", files: dict[str, bytes] | None = None):
    """A system with those files, and a driver that says it runs `running`:
    asked, not recorded. Yields the interfaces it was asked about."""
    asked: list[str] = []

    def version(interface: str) -> str | None:
        asked.append(interface)
        return running

    here = mock.Mock(wraps=sysroot, recorded=lambda _space, _key, function, *args: function(*args))
    with tempfile.TemporaryDirectory() as tmp:
        for name, content in (files if files is not None else {
                name: bytes(range(256)) * 40 + end.encode() for name, end in FIRMWARE.items()
        }).items():
            path = pathlib.Path(tmp, name)
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(content)
        pathlib.Path(tmp, "brcm").mkdir(exist_ok=True)
        for name, target in FIRMWARE_LINKS.items() if files is None else ():
            pathlib.Path(tmp, name).symlink_to(target)
        with mock.patch.multiple(board_net, FIRMWARE=(f"{tmp}/brcm",), sysroot=here), \
                mock.patch.object(ethtool, "firmware_version", version):
            yield asked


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

    def test_its_wifi_by_the_firmware_it_runs(self):
        with _wifi_firmware():
            card = self.cards(made_up.raspberry_pi())["wlan0"]
        self.assertEqual((card.vendor, card.model, card.model_source, card.driver),
                         ("Broadcom", "BCM43455", "firmware", "brcmfmac"))
        self.assertEqual(render.network_name(card), "Broadcom BCM43455")
        self.assertEqual(render.network_model_source(card), _("net.model.firmware"))

    def test_never_by_a_number_of_another_chip(self):
        """a9a6 is the BCM43430's for the kernel and the BCM43438's for
        systemd, and a 3 B+'s BCM43455 carries it: with nothing else to go
        by, only its maker, on the page and in the terminal."""
        from silux import cli
        from silux.ui import full_report
        from tests import qt

        qt.app()
        for running in (None, "", "N/A", "01-0000000", "7.45.265"):
            with self.subTest(running), _wifi_firmware(running):
                card = self.cards(made_up.raspberry_pi())["wlan0"]
                self.assertEqual((card.vendor, card.model, card.model_source),
                                 ("Broadcom", None, "unsaid"))
        self.assertEqual(render.network_name(card), _("net.model.maker").format(maker="Broadcom"))
        self.assertEqual(render.network_model_source(card), _("net.model.unsaid"))
        page = full_report.build(self.snapshot).split(f"\n## {_('nav.network')}\n")[1]
        for text in (page.split("\n## ")[0], cli.dump(self.snapshot, cli.Style(False))):
            self.assertIn(render.network_name(card), text)
            self.assertIn("brcmfmac", text)
            self.assertNotRegex(text, r"BCM4\d{3}")

    def test_a_sleeping_one_isnt_asked(self):
        """The kernel would wake it to answer."""
        files = {**made_up.raspberry_pi(), f"{WIFI}/power/runtime_status": "suspended\n"}
        with _wifi_firmware() as asked:
            card = self.cards(files)["wlan0"]
        self.assertEqual((card.model, card.model_source, asked), (None, "unsaid", []))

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
        cards = self.cards({**self._with_a_realtek("0xffff"), f"{LAN}/idProduct": "9999\n"})
        self.assertEqual([cards[n].model for n in ("wlan0", "eth0")], [None, None])

    def _with_a_realtek(self, number: str) -> dict:
        """The same board with a Wi-Fi whose driver does go by its number
        (rtw88, `rtw_8822cs_id_table`)."""
        return {**made_up.raspberry_pi(),
                f"{WIFI}/vendor": "0x024c\n", f"{WIFI}/device": number + "\n",
                f"{WIFI}/driver": Link("sys/bus/sdio/drivers/rtw88_8822cs"),
                "sys/bus/sdio/drivers/rtw88_8822cs/uevent": ""}

    def test_another_makers_by_the_kernels_table(self):
        card = self.cards(self._with_a_realtek("0xc822"))["wlan0"]
        self.assertEqual((card.vendor, card.model, card.model_source),
                         ("Realtek", "RTL8822CS", "kernel"))
        self.assertIn("Linux 7.4", render.network_model_source(card))

    def test_a_texas_instruments_only_by_its_maker(self):
        """A WL1837 gives the WL1271's number, and both lists said «WL1271».
        The WL1251 has a number and a driver of its own (`wl1251_devices`)."""
        card = self.cards(self._with_a_texas_instruments("0x4076", "wl1271_sdio"))["wlan0"]
        self.assertEqual((card.vendor, card.model, card.model_source, card.driver),
                         ("Texas Instruments", None, "unsaid", "wl1271_sdio"))
        self.assertEqual(render.network_name(card),
                         _("net.model.maker").format(maker="Texas Instruments"))
        self.assertEqual(render.network_model_source(card), _("net.model.unsaid"))
        card = self.cards(self._with_a_texas_instruments("0x9066", "wl1251_sdio"))["wlan0"]
        self.assertEqual((card.model, card.model_source), ("WL1251", "kernel"))

    def _with_a_texas_instruments(self, number: str, driver: str) -> dict:
        return {**made_up.raspberry_pi(),
                f"{WIFI}/vendor": "0x0097\n" if number == "0x4076" else "0x104c\n",
                f"{WIFI}/device": number + "\n",
                f"{WIFI}/driver": Link(f"sys/bus/sdio/drivers/{driver}"),
                f"sys/bus/sdio/drivers/{driver}/uevent": ""}

    def test_an_adapter_plugged_in_isnt_the_boards(self):
        """Of its maker's class too, with no node in the device tree: what it
        is among the devices stays as on any other machine."""
        files = {name: text for name, text in made_up.raspberry_pi().items()
                 if name != f"{LAN}/of_node"}
        self.cards(files)
        lan = next(d for d in self.snapshot.usb_devices if d.port == "1-1.1.1")
        self.assertEqual(lan.kind, "vendor")


class TestTheWiredCardsMaximum(unittest.TestCase):
    """A Raspberry Pi 3 B+'s goes to 1 Gb/s and is soldered to a USB port at
    480 Mb/s. Without a cable too: it is the USB device that sleeps, not its
    interface, which has no power state of its own."""

    AWAKE = {**made_up.raspberry_pi(), f"{LAN}/power/runtime_status": "active\n"}

    def _card(self, files: dict, maximum: int | None = 1000):
        with made_up.mounted(files), \
                mock.patch.dict(sysroot._recorded(), {"ethtool": {"eth0": maximum}}):
            collector = Collector()
            self.snapshot = collector.snapshot()
            collector.close()
        return {card.name: card for card in self.snapshot.network}["eth0"]

    def test_without_a_cable_and_through_what(self):
        from silux import cli
        from silux.ui import full_report
        from tests import qt

        qt.app()
        card = self._card(self.AWAKE)
        self.assertEqual((card.up, card.speed_mbps, card.card_max_mbps, card.usb_mbps),
                         (False, None, 1000, 480))
        said = _("net.usb.narrower").format(usb="480 Mb/s", card="1 Gb/s")
        page = full_report.build(self.snapshot).split(f"\n## {_('nav.network')}\n")[1]
        self.assertEqual(page.split("\n## ")[0].count(said), 1)
        terminal = " ".join(cli.dump(self.snapshot, cli.Style(False)).split())
        self.assertIn(said, terminal)

    def test_a_sleeping_one_isnt_asked_and_says_so(self):
        card = self._card({**self.AWAKE, f"{LAN}/power/runtime_status": "suspended\n"})
        self.assertEqual((card.card_max_mbps, card.asleep, card.usb_mbps), (None, True, None))

    def test_where_it_fits_nothing_is_said(self):
        for files, maximum in ((self.AWAKE, 100), (self.AWAKE, None),
                               ({**self.AWAKE, f"{LAN}/speed": "5000\n"}, 1000)):
            with self.subTest(maximum):
                self.assertIsNone(self._card(files, maximum).usb_mbps)

    def test_an_adapter_plugged_in_isnt_asked(self):
        """Some give less in a slower port: theirs isn't always the same."""
        card = self._card({k: v for k, v in self.AWAKE.items() if k != f"{LAN}/of_node"})
        self.assertEqual((card.usb_port, card.card_max_mbps, card.usb_mbps, card.asleep),
                         ("1-1.1.1", None, None, False))


class TestTheFirmwaresChip(unittest.TestCase):

    def test_each_by_its_own(self):
        for running, chip in (("01-b677b91b", "43455"), ("01-8e14b897", "43430"),
                              ("01-3b307371", "43436"), ("01-16dd0023", None)):
            with self.subTest(running), _wifi_firmware(running):
                self.assertEqual(board_net._broadcom_chip("wlan0"), chip)

    def test_a_packed_one_too(self):
        end = bytes(9000) + FIRMWARE["cypress/cyfmac43455-sdio-standard.bin"].encode()
        packed = {"brcm/brcmfmac43455-sdio.bin.xz": lzma.compress(end)}
        if importlib.util.find_spec("compression"):                 # Python 3.14
            from compression import zstd
            packed["brcm/brcmfmac43455-sdio.bin.zst"] = zstd.compress(end)
        for name, content in packed.items():
            with self.subTest(name), _wifi_firmware(files={name: content}):
                self.assertEqual(board_net._broadcom_chip("wlan0"), "43455")

    def test_what_cant_be_read_says_nothing(self):
        for name in ("brcmfmac43455-sdio.bin", "brcmfmac43455-sdio.bin.xz",
                     "brcmfmac43455-sdio.bin.zst"):
            with self.subTest(name), _wifi_firmware(files={f"brcm/{name}": b"not one"}):
                self.assertIsNone(board_net._broadcom_chip("wlan0"))

    def test_two_chips_with_one_firmware_are_none(self):
        """No file says so today: if one did, it wouldn't be known."""
        end = FIRMWARE["cypress/cyfmac43455-sdio-standard.bin"]
        files = {"brcm/brcmfmac43455-sdio.bin": end.encode(),
                 "brcm/brcmfmac43456-sdio.bin": end.replace("43455c0", "43456c5").encode()}
        with _wifi_firmware(files=files):
            self.assertIsNone(board_net._broadcom_chip("wlan0"))

    def test_how_its_driver_is_asked(self):
        """As brcmfmac answers (core.c, `brcmf_ethtool_get_drvinfo`)."""
        def answer(_handle, name, request):
            self.assertEqual((name, len(request), request[:4]), ("wlan0", 196, b"\x03\0\0\0"))
            return ethtool._DRIVER.pack(3, b"brcmfmac", b"n/a", b"01-b677b91b",
                                        b"mmc1:0001:1", b"", b"", 0, 0, 0, 0, 0)

        with mock.patch.object(ethtool, "_ask", answer):
            self.assertEqual(ethtool.firmware_version("wlan0"), "01-b677b91b")
        with mock.patch.object(ethtool, "_ask", side_effect=OSError):
            self.assertIsNone(ethtool.firmware_version("wlan0"))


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
        with _wifi_firmware():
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
                # The answer is kept, and not the firmware's file.
                with mock.patch.dict(sysroot._recorded(),
                                     {"wifichip": {"mmc1:0001:1": "43455"}}):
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
