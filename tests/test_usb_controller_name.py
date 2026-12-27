"""A USB controller inside the chip is called the same on every board of its
model: its name is no serial number, and what hangs from it stays in a dump.

A root hub has no serial number, and the kernel writes its controller's name
in its place (drivers/usb/core/hcd.c): «3f980000.usb» on every BCM2837.
Looked for as if it were one, it took out of the dump the whole path to a
Raspberry Pi's Ethernet card. Only that name is let through, and the one the
kernel numbers («xhci-hcd.0.auto»), and only where the device tree has the
controller; any other is looked for, and every network address is covered as
before. The machines and every number here are MADE UP.
"""

import os
import pathlib
import tempfile
import unittest

from silux import privacidad, volcado
from tests import made_up_arm as made_up

ROOT_HUB = f"{made_up.USB}/serial"
ADDRESSES = (made_up.MAC, made_up.WIFI_MAC)


def _own(files: dict, links: dict | None = None) -> dict[str, str]:
    """What would be looked for on a machine with these files."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = made_up.write(pathlib.Path(tmp) / "machine", files)
        for link, target in (links or {}).items():
            (folder / link).parent.mkdir(parents=True, exist_ok=True)
            (folder / link).symlink_to(os.path.relpath(folder / target, (folder / link).parent))
        return privacidad._own_serials(str(folder))


class TestWhatIsLookedFor(unittest.TestCase):

    def test_the_controllers_name_isnt(self):
        self.assertNotIn(made_up.USB_CONTROLLER, _own(made_up.raspberry_pi()))

    def test_the_boards_serial_is(self):
        self.assertIn(made_up.SERIAL, _own(made_up.raspberry_pi()))

    def test_without_the_device_trees_word_it_is(self):
        files = {name: text for name, text in made_up.raspberry_pi().items()
                 if "usb@7e980000" not in name}
        self.assertIn(made_up.USB_CONTROLLER, _own(files))

    def test_any_other_name_in_its_place_is(self):
        """Numbered as they come up, of a program's, or a controller's name
        that isn't the one it hangs from."""
        for name in ("xhci-hcd.0.auto", "vhci_hcd.0", "3f990000.usb", "3f980000.serial",
                     "0000:00:14.0-x", "Z1D4K2A7"):
            with self.subTest(name):
                files = {**made_up.raspberry_pi(), ROOT_HUB: name + "\n"}
                self.assertIn(name, _own(files))

    def test_twelve_digits_are_an_address_and_are(self):
        """Even if everything else said it was a controller."""
        address = made_up.MAC.replace(":", "")
        hub = f"{made_up.SOC}/{address}.usb/usb1"
        own = _own({f"{hub}/serial": f"{address}.usb\n",
                    "sys/firmware/devicetree/base/soc/usb@1/compatible": "x\0"},
                   {f"{made_up.SOC}/{address}.usb/of_node":
                        "sys/firmware/devicetree/base/soc/usb@1",
                    "sys/bus/usb/devices/usb1": hub})
        self.assertIn(f"{address}.usb", own)

    def test_what_is_plugged_in_is_whatever_it_says(self):
        """A stick whose number is written as a controller's name."""
        stick = f"{made_up.USB}/1-1"
        own = _own({**made_up.raspberry_pi(), f"{stick}/serial": made_up.USB_CONTROLLER + "\n"},
                   {"sys/bus/usb/devices/1-1": stick})
        self.assertIn(made_up.USB_CONTROLLER, own)


class TestTheOneTheKernelNumbers(unittest.TestCase):
    """«xhci-hcd.0.auto», a Le Potato's and a Raspberry Pi 5's: the kernel's
    own count, and nobody's number."""

    def test_it_isnt_looked_for(self):
        self.assertNotIn(made_up.XHCI, _own(made_up.le_potato()))

    def test_without_the_device_trees_word_it_is(self):
        """As on a PC, where such a controller hangs from a PCI device."""
        files = {name: text for name, text in made_up.le_potato().items()
                 if "usb@c9000000" not in name}
        self.assertIn(made_up.XHCI, _own(files))

    def test_only_in_that_exact_form(self):
        """The same folder and the same device tree, with another name."""
        for name in ("xhci-hcd.0.auto1", "xhci-hcd.1234.auto", "xhci-hcd.a1b2c3.auto",
                     "xhci-hcd.0", "xhci_hcd.0.auto", "ehci-hcd.0.auto", "XHCI-HCD.0.auto"):
            with self.subTest(name):
                hub = f"{made_up.DWC3}/{name}/usb2"
                own = _own({f"{hub}/serial": name + "\n",
                            "sys/firmware/devicetree/base/soc/usb@c9000000/compatible": "x\0"},
                           {"sys/bus/usb/devices/usb2": hub})
                self.assertIn(name, own)

    def test_what_is_plugged_in_stays_and_its_number_doesnt(self):
        with made_up.mounted(made_up.le_potato()) as root, \
                tempfile.TemporaryDirectory() as tmp:
            folder = volcado.dump("made-up", pathlib.Path(tmp),
                                  own=privacidad._own_serials(str(root)))
            stick = folder / made_up.XHCI_HUB / "2-1"
            self.assertEqual((stick / "idProduct").read_text().strip(), "5581")
            for path in folder.rglob("*"):
                if path.is_file() and not path.is_symlink():
                    self.assertNotIn(made_up.STICK_SERIAL.encode(), path.read_bytes(), path)


class TestTheDump(unittest.TestCase):

    def test_the_wired_card_stays_and_no_address_does(self):
        with made_up.mounted(made_up.raspberry_pi()) as root, \
                tempfile.TemporaryDirectory() as tmp:
            folder = volcado.dump("made-up", pathlib.Path(tmp),
                                  own=privacidad._own_serials(str(root)))
            cards = {path.parent.name: path.read_text().strip()
                     for path in (folder / "sys/class/net").glob("*/address")
                     if path.read_text().strip() != privacidad.NO_MAC}
            self.assertEqual(cards, {"eth0": privacidad.fake_mac(0),
                                     "wlan0": privacidad.fake_mac(1)})
            for path in folder.rglob("*"):
                data = str(path.relative_to(folder)).encode()
                if path.is_symlink():
                    data += str(path.readlink()).encode()
                elif path.is_file():
                    data += path.read_bytes()
                for address in (*ADDRESSES, made_up.SERIAL):
                    for form in (address, address.replace(":", ""), address.replace(":", "-")):
                        self.assertNotIn(form.encode(), data.lower(), path)
            self.assertNotIn('"quitados": [{', (folder / volcado.MANIFEST).read_text())


if __name__ == "__main__":
    unittest.main()
