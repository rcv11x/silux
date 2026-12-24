"""«Máximo» is what the device supports, wherever it is said.

Motherboard's table gave the slowest of everything up to the processor: what
the device and the board reach together. A PCIe 5.0 drive in a 4.0 port had
«Máximo: PCIe 4.0 × 4» there and «el disco admite PCIe 5.0 × 4» on Storage.
Now it is the device's own, a card's with its switch counted, and where it
doesn't reach it the why is on hover. What isn't known isn't put as if it were.
"""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import cli, render, sysroot
from silux.i18n import _
from silux.model import PcieLink
from silux.providers import drm, pci
from silux.providers.base import Draft
from silux.settings import Preferences
from silux.ui import theme
from silux.ui.pages.board import BoardPage
from silux.ui.pages.graphics import GraphicsPage
from silux.ui.widgets import ElidingLabel
from tests import qt, screens
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados

GEN = {2.5: 1, 5.0: 2, 8.0: 3, 16.0: 4, 32.0: 5}
# Every row of the dumps whose device supports more than it reaches, and
# what: (dump, slot) → its maximum.
MORE_THAN_IT_REACHES = {
    ("5800x3d", "0000:0c:00.0"): "PCIe 5.0 × 16",
    ("5800x3d-noviembre", "0000:0c:00.0"): "PCIe 5.0 × 16",
    ("core2-p8400", "0000:01:00.0"): "PCIe 2.0 × 16",
    ("custom-apu-0405-steamos", "0000:01:00.0"): "PCIe 4.0 × 4",
    # An RX 6600's chip has sixteen lanes, and its card eight.
    ("i5-8600k", "0000:03:00.0"): "PCIe 4.0 × 8",
    ("i7-10700f", "0000:01:00.0"): "PCIe 4.0 × 8",
    ("i7-4790-void", "0000:01:00.0"): "PCIe 3.0 × 16",
    ("i7-6700k", "0000:03:00.0"): "PCIe 4.0 × 8",
    ("i7-6700k", "0000:04:00.0"): "PCIe 3.0 × 16",
    ("i7-6700k", "0000:11:00.0"): "PCIe 4.0 × 4",
    ("m3-8100y", "0000:04:00.0"): "PCIe 4.0 × 4",
    ("ryzen5-4600h", "0000:01:00.0"): "PCIe 3.0 × 16",
    ("ryzen5-4600h", "0000:04:00.0"): "PCIe 4.0 × 4",
    ("ryzen5-5500", "0000:01:00.0"): "PCIe 4.0 × 16",
    ("ryzen5-5500", "0000:05:00.0"): "PCIe 4.0 × 4",
    ("ryzen5-5500-nvml", "0000:01:00.0"): "PCIe 4.0 × 16",
    ("ryzen5-5500-nvml", "0000:05:00.0"): "PCIe 4.0 × 4",
    ("ryzen5-5600g", "0000:01:00.0"): "PCIe 4.0 × 8",
    ("ryzen5-5600g", "0000:08:00.0"): "PCIe 4.0 × 4",
    ("ryzen5-5600g-rx5500xt", "0000:03:00.0"): "PCIe 4.0 × 8",
    ("ryzen5-9600x", "0000:03:00.0"): "PCIe 5.0 × 16",
    ("ryzen7-5700x-rx580", "0000:05:00.0"): "PCIe 4.0 × 4",
    ("ryzen7-5700x3d", "0000:07:00.0"): "PCIe 5.0 × 16",
    ("ryzen7-5800x", "0000:01:00.0"): "PCIe 5.0 × 4",
    ("ryzen7-9850x3d", "0000:0f:00.0"): "PCIe 3.0 × 2",
    ("ryzen9-9950x3d", "0000:11:00.0"): "PCIe 3.0 × 2",
}


def page(kind, snapshot):
    made = kind(theme.palette_for(qt.app(), "dark"), Preferences().normalized())
    made.apply(snapshot)
    return made


def rows(snapshot):
    """Motherboard's table by slot: (link, maximum, the maximum's tooltip)."""
    shown = page(BoardPage, snapshot)
    return {device.slot: (cells[2].full_text(), cells[3].full_text(), cells[3].toolTip())
            for device, cells in zip(snapshot.pci_devices, shown.pci._cells)}


class TestEveryDump(unittest.TestCase):
    def test_what_each_device_supports(self):
        """All of them read, and only those of the table above are more than
        what they reach."""
        found = {}
        for folder in volcados():
            snapshot = shared_snapshot(folder)
            built_in = {g.pci_slot for g in snapshot.gpus if g.built_in}
            for device in snapshot.pci_devices:
                if device.link is None or device.slot in built_in:
                    continue
                with self.subTest(dump=folder.name, slot=device.slot):
                    self.assertIsNotNone(device.link.device_max_speed_gts)
                    supports = render.pcie_device_max(device.link)
                    disk = next((d for d in snapshot.disks if d.pci_slot == device.slot), None)
                    limited = (render.pcie_limit_note(device.link) if disk is None
                               else disk.link_limit == "port")
                    if limited:
                        found[(folder.name, device.slot)] = supports
        self.assertEqual(found, MORE_THAN_IT_REACHES)

    def test_a_drive_says_the_same_on_motherboard_and_on_storage(self):
        for folder in volcados():
            snapshot = shared_snapshot(folder)
            drives = [d for d in snapshot.disks if d.link]
            if not drives:
                continue
            table = rows(snapshot)
            for drive in drives:
                with self.subTest(dump=folder.name, drive=drive.model):
                    link, maximum, _tip = table[drive.pci_slot]
                    self.assertEqual(link, render.disk_link(drive))
                    self.assertEqual(maximum, render.pcie_link(drive.link, maximum=True))


class TestWhereItIsSaid(unittest.TestCase):
    def test_the_drive_of_the_report(self):
        link, maximum, tip = rows(shared_snapshot(EQUIPOS / "ryzen7-5800x"))["0000:01:00.0"]
        self.assertEqual((link, maximum), ("PCIe 4.0 × 4", "PCIe 5.0 × 4"))
        self.assertIn(_("storage.pcie.port").format(disk="PCIe 5.0 × 4", port="PCIe 4.0 × 4"), tip)

    def test_a_card_on_motherboard_and_on_graphics(self):
        why = _("pcie.limit").format(card="PCIe 5.0 × 16", reach="PCIe 4.0 × 16")
        snapshot = shared_snapshot(EQUIPOS / "ryzen5-9600x")
        _link, maximum, tip = rows(snapshot)["0000:03:00.0"]
        self.assertEqual(maximum, "PCIe 5.0 × 16")
        self.assertIn(why, tip)
        shown = page(GraphicsPage, snapshot)
        self.assertIn(("PCIe 5.0 × 16", f"PCIe 5.0 × 16\n\n{why}"),
                      [(label.full_text(), label.toolTip())
                       for label in shown.findChildren(ElidingLabel)])
        # The report has no hover, nor the terminal.
        self.assertIn(f"- {_('gpu.clock.linkmax')}: PCIe 5.0 × 16 ({why})\n",
                      screens.section("ryzen5-9600x", _("nav.graphics")))
        text = " ".join(cli.dump(snapshot, cli.Style(False)).split())
        self.assertIn(f"{_('gpu.clock.linkmax')} PCIe 5.0 × 16", text)
        self.assertIn(why, text)

    def test_the_header_keeps_what_the_card_reaches(self):
        gpu = shared_snapshot(EQUIPOS / "ryzen5-9600x").gpus[0]
        self.assertEqual(render.gpu_link(gpu), "PCIe 4.0 × 16")

    def test_an_idle_card_says_so_on_motherboard_too(self):
        # At 1.0 × 16, and both reach 4.0.
        snapshot = shared_snapshot(EQUIPOS / "ryzen7-5800x")
        card = next(d for d in snapshot.pci_devices if d.kind == "gpu")
        shown = page(BoardPage, snapshot)
        row = [d.slot for d in snapshot.pci_devices].index(card.slot)
        self.assertIn(render.pcie_note(card.link), shown.pci._cells[row][2].toolTip())

    def test_unknown_isnt_put_as_if_it_were(self):
        link = PcieLink(16.0, 16, 16.0, 16)
        self.assertEqual(render.pcie_device_max(link), render.DASH)
        self.assertEqual(render.pcie_limit_note(link),
                         _("pcie.limit.unknown").format(reach="PCIe 4.0 × 16"))
        self.assertIsNone(render.pcie_limit_note(PcieLink()))
        # Reaching all it supports, nothing to explain.
        self.assertIsNone(render.pcie_limit_note(
            PcieLink(16.0, 16, 16.0, 16, device_max_speed_gts=16.0, device_max_width=16)))


class TestADriveWithoutItsSpeed(unittest.TestCase):
    def test_it_isnt_said_to_be_on_the_board(self):
        """Only the speed of the moment is missing: the row keeps its link."""
        with tempfile.TemporaryDirectory() as folder:
            node = pathlib.Path(folder) / "sys/devices/pci0000:00/0000:00:01.0/0000:01:00.0"
            node.mkdir(parents=True)
            for name, text in (("vendor", "0x144d"), ("device", "0xa808"), ("class", "0x010802"),
                               ("current_link_speed", "Unknown"), ("current_link_width", "4"),
                               ("max_link_speed", "8.0 GT/s PCIe"), ("max_link_width", "4")):
                (node / name).write_text(text + "\n")
            bus = pathlib.Path(folder) / "sys/bus/pci/devices"
            bus.mkdir(parents=True)
            (bus / node.name).symlink_to(node)
            draft = Draft()
            with mock.patch.dict(os.environ, {sysroot.VARIABLE: folder}):
                pci.PciDevices().collect(draft)
        (drive,) = draft.pci_devices
        self.assertIsNotNone(drive.link)
        self.assertEqual(render.pcie_device_max(drive.link), "PCIe 3.0 × 4")


class TestWhichHopsAreTheCards(unittest.TestCase):
    """The cases no dump has, in a sysfs made for each: (address, vendor,
    maximum) from the root port down to the card."""

    def supports(self, *chain, kind="0x030000"):
        with tempfile.TemporaryDirectory() as folder:
            node = pathlib.Path(folder) / "sys/devices/pci0000:00"
            for number, (address, vendor, speed, lanes) in enumerate(chain):
                node = node / address
                node.mkdir(parents=True)
                last = number == len(chain) - 1
                for name, text in (("vendor", vendor), ("class", kind if last else "0x060400"),
                                   ("max_link_speed", f"{speed} GT/s PCIe"),
                                   ("current_link_speed", "2.5 GT/s PCIe"),
                                   ("max_link_width", str(lanes)), ("current_link_width", "1")):
                    (node / name).write_text(text + "\n")
            with mock.patch.dict(os.environ, {sysroot.VARIABLE: folder}):
                link = drm._link(node)
        return link.device_max_speed_gts, link.device_max_width

    def test_a_radeon_with_its_switch_in_a_thunderbolt_enclosure(self):
        # The enclosure's bridges are Intel's, not the card's.
        self.assertEqual(self.supports(
            ("0000:00:07.0", "0x8086", 2.5, 4), ("0000:01:00.0", "0x8086", 2.5, 4),
            ("0000:02:00.0", "0x8086", 2.5, 4), ("0000:03:00.0", "0x1002", 16.0, 8),
            ("0000:04:00.0", "0x1002", 16.0, 16), ("0000:05:00.0", "0x1002", 16.0, 16)), (16.0, 8))

    def test_a_radeon_under_an_ati_chipset_s_port(self):
        # An RS780's root port has the card's maker, and is the board's.
        self.assertEqual(self.supports(
            ("0000:00:02.0", "0x1002", 5.0, 16), ("0000:01:00.0", "0x1002", 8.0, 16)), (8.0, 16))

    def test_an_intel_drive_or_card_under_intel_bridges(self):
        self.assertEqual(self.supports(
            ("0000:00:1c.0", "0x8086", 8.0, 4), ("0000:01:00.0", "0x8086", 2.5, 4),
            ("0000:02:00.0", "0x8086", 5.0, 1), kind="0x020000"), (5.0, 1))

    def test_an_arc_by_its_switch_s_outer_port(self):
        self.assertEqual(self.supports(
            ("0000:00:01.0", "0x8086", 8.0, 16), ("0000:01:00.0", "0x8086", 16.0, 16),
            ("0000:02:01.0", "0x8086", 2.5, 1), ("0000:03:00.0", "0x8086", 2.5, 1)), (16.0, 16))

    def test_a_virtual_machine_s_and_one_with_no_port_arent_known(self):
        # Its switch may have stayed outside: an RX 6600 would say sixteen lanes.
        self.assertEqual(self.supports(
            ("0000:00:01.0", "0x1b36", 16.0, 32), ("0000:01:00.0", "0x1002", 16.0, 16)),
            (None, None))
        self.assertEqual(self.supports(("0000:00:05.0", "0x1002", 16.0, 16)), (None, None))


if __name__ == "__main__":
    unittest.main()
