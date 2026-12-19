"""A drive behind Intel's VMD, in a PCI domain of five hex digits.

`pci_name()` writes the domain with «%04x»: at least four digits. VMD puts
the drives behind it in domains from 0x10000, and Silux only knew four: an
i3-1115G4's NVMe («10000:e1:00.0») went missing from the PCIe table, and the
VMD controller showed with the drive's name.
"""

import unittest

from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "i3-1115g4"
NVME = "10000:e1:00.0"


class TestBehindVmd(unittest.TestCase):

    def test_the_drive_is_where_it_is(self):
        snapshot = shared_snapshot(EQUIPOS / DUMP)
        disk = next(d for d in snapshot.disks if d.name == "nvme0n1")
        self.assertEqual(disk.pci_slot, NVME)
        self.assertIn(NVME, {device.slot for device in snapshot.pci_devices})

    def test_the_controller_isn_t_named_after_it(self):
        page = screens.section(DUMP, "Placa base")
        rows = [line for line in page.splitlines() if "SK hynix BC511" in line]
        self.assertTrue(rows)
        self.assertTrue(all("| vmd |" not in row for row in rows))

    def test_one_that_cant_be_identified_isn_t_listed(self):
        """Behind the VMD, a SATA controller («10000:e0:17.0») whose device
        id the dump didn't keep: nothing names it, so it isn't on Board's
        PCIe table nor under Devices' «No driver». The NVMe beside it, with
        no id either, is named by its disk and stays."""
        snapshot = shared_snapshot(EQUIPOS / DUMP)
        slots = {device.slot for device in snapshot.pci_devices}
        self.assertNotIn("10000:e0:17.0", slots)
        self.assertIn(NVME, slots)
        self.assertNotIn("| — | SATA | — |", screens.screen(DUMP))


if __name__ == "__main__":
    unittest.main()
