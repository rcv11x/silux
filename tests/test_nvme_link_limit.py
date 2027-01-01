"""What holds an NVMe's link back: the disk, the port it goes in or neither.

An RTX's link drops at idle, and an NVMe's note was the card's: a PCIe 5.0
disk in a 4.0 port was told that «the card and the slot» reach 5.0 and that
it would rise under load. It was false for the nine disks of the dumps that
had it. Both ends of the link are read now, and what can't be read of either
isn't said.
"""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import cli, render, sysroot, volcado
from silux.i18n import _
from silux.model import Disk, PcieLink, to_jsonable
from silux.providers import storage
from silux.providers.base import Draft
from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados

GEN3, GEN4, GEN5 = 8.0, 16.0, 32.0

# The NVMe disks of every dump whose two ends aren't alike; in all the rest
# they are, and there is nothing to say.
PORT = {("cortex-a76-orange-pi-5-pro", "WALRAM 128GB"),
        ("custom-apu-0405-steamos", "WD PC SN740 SDDPTQD-1T00"),
        ("custom-apu-0405-steamos-wifi", "WD PC SN740 SDDPTQD-1T00"),
        ("i7-6700k", "Samsung SSD 980 PRO 1TB"),
        ("m3-8100y", "SKHynix_HFS512GEM4X182N"),
        ("ryzen5-4600h", "WD_BLACK SN7100 1TB"),
        ("ryzen5-5500", "KINGSTON SNV3S1000G"),
        ("ryzen5-5500-nvml", "KINGSTON SNV3S1000G"),
        ("ryzen5-5600g", "KINGSTON SNV2S1000G"),
        ("ryzen7-5700x-rx580", "0000:05:00.0"),
        ("ryzen7-5800x", "Corsair MP700 ELITE"),
        # One of two alike: its slot shares its lanes with the USB4.
        ("ryzen9-9950x3d-rtx5090", "0000:7b:00.0")}
DISK = {("5800x3d", "Samsung SSD 970 EVO Plus 2TB"),
        ("5800x3d-noviembre", "Samsung SSD 970 EVO Plus 2TB"),
        ("7800x3d", "WD_BLACK SN850X 2000GB"),
        ("7800x3d", "Asgard AN3 1TNVMe-M.2/80"),
        ("core-ultra5-245k", "Vi3000 Internal PCIe NVMe M.2 SSD 1TB"),
        ("i7-12700", "Samsung SSD 970 EVO Plus 1TB"),
        ("i7-12700kf", "WD Blue SN570 2TB"),
        ("i9-12900k", "WDC PC SN530 SDBPNPZ-1T00-1006"),
        ("ryzen5-9600x", "0000:04:00.0"),
        ("ryzen7-9850x3d", "HP SSD EX950 2TB"),
        ("ryzen9-3900x", "0000:01:00.0"), ("ryzen9-3900x", "0000:04:00.0"),
        ("ryzen9-7900", "WD_BLACK SN750 2TB"),
        ("ryzen9-7950x", "0000:04:00.0"),
        ("ryzen9-9950x3d", "CT2000E100SSD8")}


def nvme(link=(GEN4, 4, GEN4, 4), port=(GEN4, 4, GEN4, 4)) -> Disk:
    return Disk(name="nvme0n1", transport="nvme", link=PcieLink(*link),
                port_link=PcieLink(*port) if port else None)


def said(disk: Disk) -> str:
    return " ".join(filter(None, (render.disk_link_note(disk), render.disk_port_spare(disk))))


class TestEveryNvmeOfTheDumps(unittest.TestCase):
    def test_who_limits_each_one(self):
        found, seen = {"port": set(), "disk": set()}, 0
        for folder in volcados():
            for disk in shared_snapshot(folder).disks:
                if disk.link is None:
                    continue
                seen += 1
                with self.subTest(dump=folder.name, disk=disk.model):
                    self.assertIsNotNone(disk.port_link)
                    if disk.link_limit is None:
                        self.assertEqual(said(disk), "")
                        continue
                    self.assertIn(disk.link_limit, found)
                    # Two alike in a machine are told apart by their slot.
                    names = {(folder.name, disk.model), (folder.name, disk.pci_slot)}
                    found[disk.link_limit] |= names & (PORT | DISK)
                    self.assertTrue(names & (PORT if disk.link_limit == "port" else DISK))
        self.assertGreaterEqual(seen, 61)
        self.assertEqual(found, {"port": PORT, "disk": DISK})

    def test_a_pcie_5_disk_in_a_4_port(self):
        disk = next(d for d in shared_snapshot(EQUIPOS / "ryzen7-5800x").disks if d.link)
        self.assertEqual(disk.link_limit, "port")
        self.assertEqual(render.disk_link_note(disk), _("storage.pcie.port").format(
            disk="PCIe 5.0 × 4", port="PCIe 4.0 × 4"))
        supports = _("storage.link.supports").format(max="PCIe 5.0 × 4")
        self.assertEqual(render.disk_link_full(disk), f"PCIe 4.0 × 4 ({supports})")

    def test_no_nvme_is_told_what_a_card_is(self):
        card = _("pcie.now").split("{actual}")[1].split("{max}")[0]
        for folder in volcados():
            for disk in shared_snapshot(folder).disks:
                with self.subTest(dump=folder.name, disk=disk.model):
                    self.assertNotIn(card, said(disk))


class TestEachCase(unittest.TestCase):
    def test_the_disk_is_the_slow_end(self):
        disk = nvme((GEN3, 4, GEN3, 4), (GEN3, 4, GEN4, 4))
        self.assertEqual(disk.link_limit, "disk")
        # It runs at all the disk can: nothing in its row, only on hover.
        self.assertIsNone(render.disk_link_note(disk))
        self.assertEqual(render.disk_link_full(disk), "PCIe 3.0 × 4")
        self.assertEqual(render.disk_port_spare(disk),
                         _("storage.pcie.disk").format(port="PCIe 4.0 × 4"))

    def test_more_lanes_than_a_slot_has_arent_the_port_s(self):
        # The 5700U's port declares eight, and its drive runs at all it can.
        disk = next(d for d in shared_snapshot(EQUIPOS / "ryzen7-5700u").disks if d.link)
        self.assertEqual((disk.link.max_width, disk.port_link.max_width), (4, 8))
        self.assertIsNone(disk.link_limit)
        self.assertEqual(said(disk), "")
        # A faster one still says so, with the lanes a slot can have.
        faster = nvme((GEN3, 4, GEN3, 4), (GEN3, 4, GEN5, 16))
        self.assertEqual(said(faster), _("storage.pcie.disk").format(port="PCIe 5.0 × 4"))
        slower = nvme((GEN3, 4, GEN4, 4), (GEN3, 4, GEN3, 8))
        self.assertEqual(said(slower), _("storage.pcie.port").format(
            disk="PCIe 4.0 × 4", port="PCIe 3.0 × 4"))
        # A drive that is a card has its own lanes.
        card = nvme((GEN4, 8, GEN4, 8), (GEN4, 8, GEN5, 16))
        self.assertEqual(said(card), _("storage.pcie.disk").format(port="PCIe 5.0 × 8"))

    def test_each_end_is_short_of_something(self):
        # A two-lane PCIe 4.0 disk in a four-lane 3.0 port.
        disk = nvme((GEN3, 2, GEN4, 2), (GEN3, 2, GEN3, 4))
        self.assertEqual(disk.link_limit, "both")
        self.assertEqual(render.disk_link_note(disk), _("storage.pcie.both").format(
            disk="PCIe 4.0 × 2", port="PCIe 3.0 × 4"))

    def test_only_one_that_can_rise_says_it_may(self):
        rises = nvme((GEN3, 4, GEN5, 4), (GEN3, 4, GEN4, 4))
        self.assertEqual(rises.link_limit, "below")
        # Up to what both support, not to what the disk does.
        self.assertEqual(render.disk_link_note(rises), _("storage.pcie.below").format(
            now="PCIe 3.0 × 4", both="PCIe 4.0 × 4"))
        fewer = nvme((GEN4, 2, GEN4, 4), (GEN4, 2, GEN4, 4))
        self.assertEqual(fewer.link_limit, "lanes")
        self.assertEqual(render.disk_link_note(fewer), _("storage.pcie.lanes").format(
            now="PCIe 4.0 × 2", both="PCIe 4.0 × 4"))

    def test_slower_and_with_fewer_lanes_doesnt_say_it_rises(self):
        # Under load it may get its speed back; its lanes, no.
        disk = nvme((GEN3, 2, GEN4, 4), (GEN3, 2, GEN4, 4))
        self.assertEqual(disk.link_limit, "lanes")
        self.assertEqual(render.disk_link_note(disk), _("storage.pcie.lanes").format(
            now="PCIe 3.0 × 2", both="PCIe 4.0 × 4"))

    def test_without_the_port_nobody_is_blamed(self):
        for port in (None, (GEN3, 4, None, 4), (GEN3, 4, GEN3, None)):
            with self.subTest(port=port):
                disk = nvme((GEN3, 4, GEN4, 4), port)
                self.assertIsNone(disk.link_limit)
                self.assertEqual(said(disk), _("storage.pcie.unknown").format(
                    now="PCIe 3.0 × 4", disk="PCIe 4.0 × 4"))
        # And with nothing known of the disk's most, nothing at all.
        self.assertEqual(said(nvme((GEN3, 4, None, None), None)), "")

    def test_a_card_keeps_its_own_note(self):
        idle = PcieLink(2.5, 16, GEN4, 16)
        self.assertEqual(render.pcie_note(idle), _("pcie.now").format(
            actual="PCIe 1.0 × 16", max="PCIe 4.0 × 16"))

    def test_in_the_json_and_in_the_terminal(self):
        snapshot = shared_snapshot(EQUIPOS / "ryzen7-5800x")
        [disk] = [d for d in to_jsonable(snapshot)["disks"] if d["link"]]
        self.assertEqual(disk["link_limit"], "port")
        self.assertEqual(disk["port_link"]["max_generation"], 4)
        self.assertIn(_("storage.pcie.port").format(disk="PCIe 5.0 × 4", port="PCIe 4.0 × 4"),
                      " ".join(cli.dump(snapshot, cli.Style(False)).split()))
        # The slow end being the disk, too.
        self.assertIn(_("storage.pcie.disk").format(port="PCIe 4.0 × 4"), " ".join(cli.dump(
            shared_snapshot(EQUIPOS / "i9-12900k"), cli.Style(False)).split()))

    def test_in_the_report(self):
        for dump, now, why in (
                ("ryzen7-5800x", "PCIe 4.0 × 4", _("storage.pcie.port").format(
                    disk="PCIe 5.0 × 4", port="PCIe 4.0 × 4")),
                ("i9-12900k", "PCIe 3.0 × 4", _("storage.pcie.disk").format(port="PCIe 4.0 × 4"))):
            with self.subTest(dump=dump):
                self.assertIn(f"- {_('gpu.clock.link')}: {now} ({why})\n",
                              screens.section(dump, _("nav.storage")))


class TestThePortIsRead(unittest.TestCase):
    """A disk at 02:00.0 under a port at 00:01.1, in a sysfs made for it:
    the cases no dump has."""

    def read(self, port: dict, disk: dict | None = None):
        figures = {"current_link_speed": "16.0 GT/s PCIe", "current_link_width": "4",
                   "max_link_speed": "32.0 GT/s PCIe", "max_link_width": "4"}
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            above = root / "sys/devices/pci0000:00/0000:00:01.1"
            node = above / "0000:02:00.0"
            node.mkdir(parents=True)
            for where, files in ((above, {"class": "0x060400", **figures, **port}),
                                 (node, {"class": "0x010802", **figures, **(disk or {})})):
                for name, text in files.items():
                    if text is not None:
                        (where / name).write_text(text + "\n")
            listed = root / "sys/bus/pci/devices"
            listed.mkdir(parents=True)
            for where in (above, node):
                (listed / where.name).symlink_to(where)
            with mock.patch.dict(os.environ, {sysroot.VARIABLE: str(root)}):
                return storage._port_link("0000:02:00.0", storage._link("0000:02:00.0"))

    def test_the_other_end_of_the_link(self):
        self.assertEqual(self.read({"max_link_speed": "16.0 GT/s PCIe"}),
                         PcieLink(GEN4, 4, GEN4, 4))

    def test_what_isnt_clear_is_left_out(self):
        for case, port in {
                # Not a PCI bridge: a host bridge, or anything else.
                "no bridge": {"class": "0x060000"},
                "no class": {"class": None},
                # The two ends of one link run alike: if they don't, that one
                # isn't its other end.
                "another speed": {"current_link_speed": "8.0 GT/s PCIe"},
                "another width": {"current_link_width": "8"},
                "no speed": {"current_link_speed": "Unknown"},
                "no maximum": {"max_link_speed": None},
                "no lanes known": {"max_link_width": "255"},
                # Below what it is running at.
                "impossible": {"max_link_speed": "8.0 GT/s PCIe"},
                # A hypervisor's, also where CPUID can't say it is one (ARM).
                "QEMU's": {"vendor": "0x1b36"}, "VMware's": {"vendor": "0x15ad"},
                "Parallels's": {"vendor": "0x1ab8"}}.items():
            with self.subTest(case=case):
                self.assertIsNone(self.read(port))

    def test_a_disk_with_no_maximum_of_its_own_blames_nobody(self):
        for lanes in (None, "0", "255"):
            with self.subTest(lanes=lanes):
                self.assertIsNone(self.read({}, {"max_link_width": lanes}))

    def test_a_virtual_machine_s_port_is_made_up(self):
        with volcado.mounted(EQUIPOS / "ryzen7-5800x"):
            for guest in (False, True):
                with self.subTest(guest=guest):
                    draft = Draft()
                    draft.types["cpu"] = {"in_virtual_machine": guest}
                    storage.Disks().collect(draft)
                    [disk] = [d for d in draft.disks if d.link]
                    self.assertEqual(disk.port_link is None, guest)


class TestOnThePage(unittest.TestCase):
    def test_the_row_and_its_tooltip(self):
        from PySide6.QtWidgets import QWidget

        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.storage import StoragePage
        from tests import qt
        from tests.pantalla import textos_de

        for machine, note in (
                ("ryzen7-5800x", _("storage.pcie.port").format(
                    disk="PCIe 5.0 × 4", port="PCIe 4.0 × 4")),
                ("i9-12900k", _("storage.pcie.disk").format(port="PCIe 4.0 × 4"))):
            with self.subTest(machine=machine):
                page = StoragePage(theme.palette_for(qt.app(), "dark"),
                                   Preferences().normalized())
                snapshot = shared_snapshot(EQUIPOS / machine)
                page.apply(snapshot)
                disk = next(d for d in snapshot.disks if d.link)
                self.assertIn(render.disk_link_full(disk), textos_de(page))
                # The tooltip repeats the value first, in case it was cut.
                self.assertIn(f"{render.disk_link_full(disk)}\n\n{note}",
                              [w.toolTip() for w in page.findChildren(QWidget)])


if __name__ == "__main__":
    unittest.main()
