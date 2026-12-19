"""The chipset's bridge on a root bus of its own.

An Arrow Lake-S (Core Ultra 200S) has two LPC/eSPI bridges: the SoC's on
bus 0 and the chipset's (Z890, B860) on `0000:80`, a root complex of its
own. Silux took bus 0's, and on a Z890 board said the SoC's bridge, or that
the system's pci.ids didn't know the chipset.
"""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import pciids, sysroot
from silux.providers.dmi import DmiBoard

SOC = (0x8086, 0x7f00)
Z890 = (0x8086, 0x7f04)
HOST = (0x8086, 0x7d1b)
NAMES = {SOC: ("Intel Corporation", "Arrow Lake-S SoC eSPI Controller"),
         Z890: ("Intel Corporation", "Z890 Chipset eSPI Controller"),
         HOST: ("Intel Corporation", "Arrow Lake-S Host Bridge")}


def _device(root: pathlib.Path, bus: str, slot: str, klass: int, ids) -> None:
    """A PCI device under its root complex, and its link in the bus."""
    real = root / "sys/devices" / f"pci{bus}" / slot
    real.mkdir(parents=True)
    (real / "class").write_text(f"0x{klass:06x}\n")
    (real / "vendor").write_text(f"0x{ids[0]:04x}\n")
    (real / "device").write_text(f"0x{ids[1]:04x}\n")
    links = root / "sys/bus/pci/devices"
    links.mkdir(parents=True, exist_ok=True)
    os.symlink(f"../../../devices/pci{bus}/{slot}", links / slot)


class TestTheChipsetsBridge(unittest.TestCase):

    def _chipset(self, *devices):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            for device in devices:
                _device(root, *device)
            with mock.patch.dict(os.environ, {sysroot.VARIABLE: folder}), \
                    mock.patch.object(pciids, "lookup",
                                      side_effect=lambda pairs, *a: {p: NAMES[p] for p in pairs
                                                                    if p in NAMES}):
                sysroot.forget()
                try:
                    return DmiBoard._chipset()
                finally:
                    sysroot.forget()

    def test_on_its_own_root_it_wins(self):
        model, full, host = self._chipset(
            ("0000:00", "0000:00:00.0", 0x060000, HOST),
            ("0000:00", "0000:00:1f.0", 0x060100, SOC),
            ("0000:80", "0000:80:1f.0", 0x060100, Z890))
        self.assertEqual(full, "Z890 Chipset eSPI Controller")
        self.assertIn("Z890", model)
        self.assertEqual(host, "Arrow Lake-S Host Bridge")

    def test_without_one_elsewhere_bus_0_stands(self):
        model, full, _host = self._chipset(
            ("0000:00", "0000:00:00.0", 0x060000, HOST),
            ("0000:00", "0000:00:1f.0", 0x060100, SOC))
        self.assertEqual(full, "Arrow Lake-S SoC eSPI Controller")

    def test_one_pci_ids_doesnt_name_doesnt_win(self):
        """Its device id read but unknown to the system's pci.ids: bus 0's."""
        model, full, _host = self._chipset(
            ("0000:00", "0000:00:1f.0", 0x060100, SOC),
            ("0000:80", "0000:80:1f.0", 0x060100, (0x8086, 0x7fff)))
        self.assertEqual(full, "Arrow Lake-S SoC eSPI Controller")


if __name__ == "__main__":
    unittest.main()
