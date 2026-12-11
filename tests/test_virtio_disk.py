"""A disk a hypervisor hands over virtio says so as its connection.

A tester's Proxmox VM (December 2026) read «Conexión: —» for its disk: `sda`
hangs from `virtio2/host0/…`, and none of the path markers (usb, ata, nvme,
mmc) is there. The virtio device above it publishes its bus (`subsystem` →
`virtio`) and its driver (`virtio_scsi`), and that names the connection.
"""

import unittest

from silux import render
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestVirtioDisk(unittest.TestCase):

    def test_the_disk_is_on_virtio_scsi(self):
        sda = next(d for d in shared_snapshot(EQUIPOS / "qemu-kvm-virtio").disks
                   if d.name == "sda")
        self.assertEqual(sda.transport, "virtio-scsi")
        self.assertEqual(render.disk_bus(sda.transport), "virtio-scsi")

    def test_a_sata_disk_in_a_vm_is_still_sata(self):
        # QEMU's AHCI disk goes through libata: the path says «ata».
        sda = next(d for d in shared_snapshot(EQUIPOS / "qemu-kvm").disks if d.name == "sda")
        self.assertEqual(sda.transport, "sata")


if __name__ == "__main__":
    unittest.main()
