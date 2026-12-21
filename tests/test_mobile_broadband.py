"""A mobile broadband modem (WWAN) is said to be one, with its PCI slot.

A laptop's 4G modem on PCIe hangs off the MHI bus: its interface's `device`
is the WWAN device the kernel names after the interface, and the PCI card is
further up. Its `type` is ARPHRD_RAWIP (519): it carries IP with no link
layer. The report said «Type: Other» and «PCI slot: wwan0».
"""

import re
import unittest

from silux import render
from silux.i18n import _
from tests.test_equipos import EQUIPOS, foto, shared_snapshot, volcados

DUMP = EQUIPOS / "i5-1135g7-zfs"
PCI_ADDRESS = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]")


def modem():
    return next(i for i in shared_snapshot(DUMP).network if i.name == "wwan0")


class TestTheModem(unittest.TestCase):

    def test_its_kind(self):
        self.assertEqual(modem().kind, "mobile")
        self.assertEqual(render.network_kind("mobile"), _("net.kind.mobile"))
        self.assertNotEqual(_("net.kind.mobile"), "net.kind.mobile")

    def test_its_slot_is_the_pci_card(self):
        self.assertEqual(modem().pci_slot, "0000:08:00.0")

    def test_its_driver_is_the_cards(self):
        self.assertEqual(modem().driver, "mhi-pci-generic")


class TestWhatItDoesntHave(unittest.TestCase):

    def test_one_field_is_said_in_the_singular(self):
        self.assertEqual(render.interface_footnote(modem(), ["net.field.mac"]),
                         _("net.na.device").format(fields=_("net.na.mac")))

    def test_two_fields_are_said_in_the_plural(self):
        # It has no physical address, and its maker gives no model name.
        fields = render.enumeration([_("net.na.mac"), _("net.na.model")], "list.nor")
        self.assertEqual(render.interface_footnote(modem()),
                         _("net.na.device.many").format(fields=fields))


class TestEveryDump(unittest.TestCase):

    def test_a_pci_slot_is_a_pci_address(self):
        for folder in volcados():
            for interface in foto(folder)[0].network:
                slot = interface.pci_slot
                with self.subTest(folder.name, interface=interface.name):
                    self.assertTrue(slot is None or PCI_ADDRESS.fullmatch(slot), slot)


if __name__ == "__main__":
    unittest.main()
