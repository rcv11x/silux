"""A virtio network card shows its PCI model and slot.

A tester's Proxmox VM (December 2026) showed `ens18` without a model and,
in the report, with «Ranura PCI: virtio5»: the interface's `device` is the
virtio device, whose `subsystem` is `virtio`, and the PCI function is its
parent. The dump asked pci.ids for that id together with others, so the
replay also answers an id alone from any question that had it.
"""

import unittest

from tests.test_equipos import EQUIPOS, shared_snapshot


class TestVirtioNetwork(unittest.TestCase):

    def test_the_card_is_the_virtio_devices_pci_parent(self):
        ens18 = next(i for i in shared_snapshot(EQUIPOS / "qemu-kvm-virtio").network
                     if i.name == "ens18")
        self.assertEqual(ens18.pci_slot, "0000:06:12.0")
        self.assertEqual((ens18.vendor, ens18.model), ("Red Hat, Inc.", "Virtio network device"))

    def test_a_card_on_the_pci_bus_is_unchanged(self):
        # The usual case, the interface's device being the PCI function.
        wlan = next(i for i in shared_snapshot(EQUIPOS / "custom-apu-0405").network
                    if i.name == "wlan0")
        self.assertEqual(wlan.pci_slot, "0000:03:00.0")


if __name__ == "__main__":
    unittest.main()
