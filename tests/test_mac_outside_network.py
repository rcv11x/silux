"""A MAC that isn't a network interface's is covered too, in names as well.

hid-playstation names a Bluetooth controller's battery after the
controller's address: «ps-controller-battery-<MAC>» for the power_supply
folder and its class link, and «ps_controller_battery_<MAC>» in its hwmon's
`name`. A report's annex kept that address ten times, while it covered every
network interface's: folders were only renamed for interfaces, and after
«_» the address pattern found no word boundary.
"""

import os
import pathlib
import tempfile
import unittest

from silux import volcado

# The controller's address as the test plays it; a documentation address, as
# any address a test writes.
REAL = "00:00:5e:00:53:0b"
DEVICE = ("sys/devices/pci0000:00/0000:00:08.1/0000:0d:00.3/usb3/3-1/3-1:1.3/"
          "0003:054C:0CE6.0001")
BATTERY = f"{DEVICE}/power_supply/ps-controller-battery-{REAL}"


class TestAControllersAddress(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        hwmon = self.root / BATTERY / "hwmon1"
        hwmon.mkdir(parents=True)
        (hwmon / "name").write_text(f"ps_controller_battery_{REAL}\n")
        (self.root / BATTERY / "capacity").write_text("80\n")
        in_sys = BATTERY.removeprefix("sys/")
        for link, target in (
                (f"sys/class/power_supply/ps-controller-battery-{REAL}", f"../../{in_sys}"),
                ("sys/class/hwmon/hwmon1", f"../../{in_sys}/hwmon1")):
            (self.root / link).parent.mkdir(parents=True, exist_ok=True)
            os.symlink(target, self.root / link)
        self.cleaner = volcado._Anonymizer(self.root, {})
        self.cleaner.clean_contents()
        self.cleaner.rename_interfaces()

    def _everything(self) -> list[str]:
        """Every path, link target and text in the tree."""
        found = []
        for path in self.root.rglob("*"):
            found.append(str(path.relative_to(self.root)))
            if path.is_symlink():
                found.append(os.readlink(path))
            elif path.is_file():
                found.append(path.read_text())
        return found

    def test_nowhere(self):
        self.assertFalse([t for t in self._everything() if REAL in t])

    def test_the_same_substitute_in_the_name_and_the_folder(self):
        substitute = self.cleaner.macs[REAL]
        battery = self.root / BATTERY.replace(REAL, substitute)
        self.assertTrue(battery.is_dir())
        self.assertEqual((battery / "hwmon1" / "name").read_text(),
                         f"ps_controller_battery_{substitute}\n")

    def test_the_links_still_lead_to_it(self):
        substitute = self.cleaner.macs[REAL]
        link = self.root / "sys/class/power_supply" / f"ps-controller-battery-{substitute}"
        self.assertTrue(link.is_symlink())
        self.assertEqual((link / "capacity").read_text(), "80\n")
        self.assertEqual((self.root / "sys/class/hwmon/hwmon1/name").read_text(),
                         f"ps_controller_battery_{substitute}\n")


class TestWhereNoRuleReaches(unittest.TestCase):
    """A MAC covered somewhere is looked for everywhere at the end: in a
    binary file, which nothing rewrites, it is found and named."""

    def test_found_in_a_binary_file(self):
        # Not a documentation address, which counts as a substitute and is
        # never looked for; built here so no source file carries one.
        real = ":".join(("02", "1a", "2b", "3c", "4d", "5e"))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        battery = root / f"{DEVICE}/power_supply/ps-controller-battery-{real}"
        battery.mkdir(parents=True)
        blob = root / "sys/kernel/debug/blob"
        blob.parent.mkdir(parents=True)
        blob.write_bytes(b"\xff\xfe\x00" + real.upper().encode() + b"\x00\xff")
        cleaner = volcado._Anonymizer(root, {})
        cleaner.clean_contents()
        cleaner.rename_interfaces()
        found = volcado.found_in(root, cleaner.secrets, cleaner.raw_secrets, own={})
        self.assertEqual({(path, kind) for path, kind, _what in found},
                         {("sys/kernel/debug/blob", "mac")})


if __name__ == "__main__":
    unittest.main()
