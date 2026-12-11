"""Several boards on one driver are several devices in Sensors.

A 1000D case's controller and two Commander PRO, all three on corsair-cpro,
came out as one «corsaircpro» device: the tree joined them and numbered the
repeated labels («Voltaje 0 1», «Voltaje 0 2», «Voltaje 0 3»). A chip the
board doesn't claim, on USB, is now the USB device it hangs from, keyed by
where that device is plugged and named by what it writes of itself, as
Devices shows it; off USB, a repeated one by the device it hangs from.
"""

import os
import pathlib
import tempfile
import unittest

from silux.providers import hwmon
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_sensor_keys import repeated_chips

DUMP = EQUIPOS / "ryzen9-7950x"
# This dump's root hubs don't keep their version (dumped before it was read):
# udev's plain ID_PATH, without «usbv2».
CPRO = "chip:corsaircpro#pci-0000:0d:00.0-usb-0:"


class TestThreeCorsairBoards(unittest.TestCase):

    def test_each_board_is_its_own_device(self):
        boards = {(s.device, s.device_key) for s in shared_snapshot(DUMP).sensors
                  if s.chip == "corsaircpro"}
        self.assertEqual(dict(boards), {
            "Corsair 1000D": CPRO + "9:1.0",
            "Corsair Commander PRO 1": CPRO + "8.1:1.0",
            "Corsair Commander PRO 2": CPRO + "8.2.3:1.0"})

    def test_each_sensor_is_keyed_by_where_its_board_is_plugged(self):
        # Pins and folded branches are kept by key: the HID device's name
        # («0003:1B1C:0C10.0010») carries a counter the kernel deals out on
        # each connection, and the USB bus number («6-8.1») the order its
        # controllers started in.
        for sensor in shared_snapshot(DUMP).sensors:
            if sensor.chip == "corsaircpro":
                with self.subTest(sensor=sensor.key):
                    self.assertTrue(sensor.key.startswith("corsaircpro-pci-0000:0d:00.0-usb-0:"))

    def test_sensors_numbers_no_label_for_another_board(self):
        sensors = section(DUMP, "Sensores")
        self.assertIn("- Corsair Commander PRO 2", sensors)
        self.assertNotIn("Voltaje 0 2", sensors)

    def test_one_alone_on_usb_is_keyed_by_its_port_too(self):
        # Plugging a second power supply in would otherwise rekey this one.
        # It writes no product name (blanks): its driver's id table names it.
        psu = [s for s in shared_snapshot(DUMP).sensors if s.chip == "corsairpsu"]
        self.assertEqual({(s.device, s.device_key) for s in psu},
                         {("Corsair RM1000i", "chip:corsairpsu#pci-0000:0f:00.0-usb-0:9:1.0")})
        self.assertTrue(all(s.key.startswith("corsairpsu-pci-0000:0f:00.0-usb-0:9:1.0/")
                            for s in psu))


class TestNotUsb(unittest.TestCase):
    """An I2C device's name («10-0050») has a USB device's shape: bus, dash,
    number. A USB device is told by what it publishes, not by its name."""

    def test_repeated_memory_chips_keep_their_address(self):
        repeated = sorted(name for chip, name in repeated_chips(DUMP) if chip == "spd5118")
        self.assertEqual(repeated, ["10-0050", "10-0051", "10-0052", "10-0053"])


class Tree:
    """A sysfs tree as the kernel lays it out: each device a folder with its
    `subsystem` link, or without it, only the files it publishes."""

    def __init__(self, test: unittest.TestCase, links: bool = True):
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)
        self.links = links
        self.count = 0

    def device(self, path: str, bus: str, **files) -> pathlib.Path:
        folder = self.root / "devices" / path
        folder.mkdir(parents=True, exist_ok=True)
        if self.links and not (folder / "subsystem").is_symlink():
            (self.root / "bus" / bus).mkdir(parents=True, exist_ok=True)
            os.symlink(os.path.relpath(self.root / "bus" / bus, folder), folder / "subsystem")
        for name, text in files.items():
            (folder / name).write_text(text + "\n")
        return folder

    def chip(self, under: pathlib.Path) -> pathlib.Path:
        self.count += 1
        entry = self.root / "class" / "hwmon" / f"hwmon{self.count}"
        entry.mkdir(parents=True)
        os.symlink(os.path.relpath(under, entry), entry / "device")
        return entry

    def usb_board(self, controller: str = "0000:0d:00.0", bus: int = 6, ports: str = "8.1",
                  version: str = " 2.00") -> pathlib.Path:
        """A HID board on a USB port, behind a hub when the port has one."""
        path = f"pci0000:00/{controller}"
        self.device(path, "pci", **{"class": "0x0c0330"})
        path += f"/usb{bus}"
        self.device(path, "usb", idVendor="1d6b", version=version)
        chain = ports.split(".")
        for depth in range(1, len(chain) + 1):
            path += f"/{bus}-{'.'.join(chain[:depth])}"
            self.device(path, "usb", idVendor="1b1c", product="Commander PRO")
        path += f"/{bus}-{ports}:1.0"
        self.device(path, "usb", bInterfaceNumber="00")
        path += "/0003:1B1C:0C10.0010"
        return self.chip(self.device(path, "hid", report_descriptor=""))


class TestTheUsbPath(unittest.TestCase):

    def test_as_udev_writes_it_with_the_usb_version(self):
        tree = Tree(self)
        self.assertEqual(hwmon._usb_path(tree.usb_board()), "pci-0000:0d:00.0-usbv2-0:8.1:1.0")
        self.assertEqual(hwmon._usb_path(tree.usb_board(bus=7, ports="8.1", version=" 3.10")),
                         "pci-0000:0d:00.0-usbv3-0:8.1:1.0")

    def test_without_subsystem_links_by_what_each_publishes(self):
        tree = Tree(self, links=False)
        self.assertEqual(hwmon._usb_path(tree.usb_board()), "pci-0000:0d:00.0-usbv2-0:8.1:1.0")

    def test_a_hid_device_under_another_is_not_its_parent(self):
        # A wireless receiver's paired devices hang from the receiver's HID
        # device, all on one interface: its path would be theirs.
        tree = Tree(self)
        tree.usb_board()
        receiver = "pci0000:00/0000:0d:00.0/usb6/6-8/6-8.1/6-8.1:1.0/0003:1B1C:0C10.0010"
        chip = tree.chip(tree.device(f"{receiver}/0003:1B1C:4001.0011", "hid",
                                     report_descriptor=""))
        self.assertIsNone(hwmon._usb_path(chip))

    def test_a_device_below_the_usb_one_is_not_it(self):
        # An I2C chip behind a USB bridge, a dock's disk: the USB device's
        # path doesn't tell them apart from their siblings.
        tree = Tree(self)
        tree.usb_board()
        interface = "pci0000:00/0000:0d:00.0/usb6/6-8/6-8.1/6-8.1:1.0"
        tree.device(f"{interface}/i2c-10", "i2c")
        chip = tree.chip(tree.device(f"{interface}/i2c-10/10-0048", "i2c"))
        self.assertIsNone(hwmon._usb_path(chip))

    def test_a_platform_controller_has_no_pci_path(self):
        # ARM, or a Raspberry Pi 5's two controllers behind one PCI function:
        # udev writes «platform-…», and the device's own name stays.
        tree = Tree(self)
        tree.device("pci0000:00/0001:01:00.0", "pci", **{"class": "0x020000"})
        tree.device("pci0000:00/0001:01:00.0/1f00200000.usb", "platform")
        path = "pci0000:00/0001:01:00.0/1f00200000.usb/usb1"
        tree.device(path, "usb", idVendor="1d6b", version=" 2.00")
        tree.device(f"{path}/1-1", "usb", idVendor="1b1c")
        tree.device(f"{path}/1-1/1-1:1.0", "usb", bInterfaceNumber="00")
        chip = tree.chip(tree.device(f"{path}/1-1/1-1:1.0/0003:1B1C:0C10.0001", "hid"))
        self.assertIsNone(hwmon._usb_path(chip))


class TestNumbering(unittest.TestCase):

    def test_two_alike_by_port_number_not_as_text(self):
        chips = [hwmon._Chip(chip="corsaircpro", device="Commander PRO", device_kind="board",
                             key=f"chip:corsaircpro#pci-0000:0d:00.0-usbv2-0:{port}",
                             channels=())
                 for port in ("10", "9")]
        named = {c.key[-2:]: c.device for c in hwmon._numbered_alike(chips)}
        self.assertEqual(named, {":9": "Commander PRO 1", "10": "Commander PRO 2"})


if __name__ == "__main__":
    unittest.main()
