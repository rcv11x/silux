"""The kinds' icons: a drive's, a network interface's, a device's.

Drawn in the sidebar's own strokes (`icons.KINDS`), one colour. Each one
paints something, inside its box, and a kind without one gets none, never
another kind's. Which rows carry which, on the pages: what the system
publishes decides, and a kind that isn't known has no icon.
"""

import contextlib
import dataclasses
import unittest
from unittest import mock

from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionViewItem

from silux import render
from silux.model import Disk, NetworkInterface, UsbDevice
from silux.ui import icons
from silux.ui.pages.board import PCI_KINDS
from silux.ui.pages.devices import ROLE_KIND
from silux.ui.widgets import Table
from tests import pantalla, qt
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheKinds(unittest.TestCase):

    def test_each_paints_in_its_one_colour(self):
        qt.app()
        for kind in icons.KINDS:
            with self.subTest(kind=kind):
                image = icons.kind_image(kind, "#336699", 40)
                self.assertIsNotNone(image)
                painted = [image.pixelColor(x, y)
                           for y in range(image.height()) for x in range(image.width())
                           if image.pixelColor(x, y).alpha() > 200]
                self.assertTrue(painted)
                # One colour, give or take the rounding of a smoothed edge.
                wanted = QColor("#336699")
                for colour in painted:
                    self.assertLessEqual(max(abs(colour.red() - wanted.red()),
                                             abs(colour.green() - wanted.green()),
                                             abs(colour.blue() - wanted.blue())), 4)

    def test_a_kind_without_one_gets_none(self):
        qt.app()
        self.assertIsNone(icons.kind_image("drive.tape", "#336699", 20))

    def test_nvme_is_the_ssds_chip_and_something_more(self):
        """What is known is that both are flash and one talks NVMe, never
        whether either is a stick, a box or a card: one chip, plus a mark
        that shows at the smallest size on any screen: solid pixels, not a
        faint line."""
        qt.app()
        self.assertIn(icons.KINDS["drive.ssd"], icons.KINDS["drive.nvme"])
        for pixels in (14, 18, 20, 25, 30, 40):
            with self.subTest(pixels=pixels):
                ssd, nvme = (icons.kind_image(kind, "#336699", pixels)
                             for kind in ("drive.ssd", "drive.nvme"))
                differ = sum(nvme.pixelColor(x, y).alpha() - ssd.pixelColor(x, y).alpha() > 200
                             for x in range(pixels) for y in range(pixels))
                self.assertGreater(differ, pixels * pixels * 0.045)

    def test_the_keyboard_isnt_blurred_at_its_size(self):
        """At 20 pixels, a table's at 100 % scaling, its strokes lie on the
        pixels: few half painted."""
        qt.app()
        image = icons.kind_image("dev.keyboard", "#336699", 20)
        alphas = [image.pixelColor(x, y).alpha() for x in range(20) for y in range(20)]
        solid, half = sum(a > 230 for a in alphas), sum(0 < a <= 230 for a in alphas)
        self.assertGreater(solid, half)

    def test_sharp_on_a_scaled_desktop(self):
        """At 100, 125, 150 and 200 % the pixels painted are the drawing's
        own, not one stretched, wherever its widget falls."""
        qt.app()
        for scale in (1.0, 1.25, 1.5, 2.0):
            with self.subTest(scale=scale):
                screen = QImage(80, 80, QImage.Format.Format_ARGB32_Premultiplied)
                screen.fill(0)
                screen.setDevicePixelRatio(scale)
                painter = QPainter(screen)
                # A widget's corner that falls between two pixels at 125 %.
                painter.translate(7, 3)
                icons.paint_kind(painter, "drive.ssd", "#336699", 0, 11, 15)
                painter.end()
                screen.setDevicePixelRatio(1.0)
                shown = QImage(80, 80, screen.format())
                shown.fill(0)
                painter = QPainter(shown)
                painter.drawImage(QPoint(round(7 * scale), round((3 + 11 - 7.5) * scale)),
                                  icons.kind_image("drive.ssd", "#336699", round(15 * scale)))
                painter.end()
                self.assertEqual(screen, shown)


class TestWhichKindEachIs(unittest.TestCase):
    """By what the system publishes, and never a guess."""

    def test_a_disk(self):
        for what, wanted, fields in (
                ("an NVMe", "drive.nvme", dict(kind="NVMe", transport="nvme", rotational=False)),
                ("a SATA SSD", "drive.ssd", dict(kind="SSD", transport="sata", rotational=False)),
                ("a disk of platters", "drive.hdd",
                 dict(kind="HDD", transport="sata", rotational=True)),
                ("one of platters behind USB that says its speed", "drive.hdd",
                 dict(kind="HDD", transport="usb", rotational=True, rotation_rpm=5400)),
                ("an SSD behind USB that says it doesn't spin", "drive.ssd",
                 dict(kind="SSD", transport="usb", rotational=True, rotation_rpm=0)),
                ("an SSD behind USB that the kernel says doesn't spin", "drive.ssd",
                 dict(kind="SSD", transport="usb", rotational=False)),
                ("a disk behind USB only its name calls an SSD", None,
                 dict(kind="SSD", transport="usb", rotational=True)),
                ("an eMMC or an SD card", None,
                 dict(kind="SSD", transport="mmc", rotational=False)),
                ("a pen drive", None, dict(kind="Flash", transport="usb", rotational=True)),
                ("a virtual disk", None, dict(kind="Virtual", transport="virtio-blk")),
                # Google's PersistentDisk, which no list of ours calls virtual.
                ("a hypervisor's disk with another name", None,
                 dict(kind="HDD", transport="virtio-scsi", rotational=True)),
                ("a phone's soldered UFS", None,
                 dict(kind="SSD", transport=None, rotational=False)),
                ("a controller's RAID volume or an iSCSI one", None,
                 dict(kind="HDD", transport=None, rotational=True)),
                ("one behind USB that may spin or not", None,
                 dict(kind=None, transport="usb", rotational=True)),
                ("one that says nothing", None, {})):
            with self.subTest(what=what):
                self.assertEqual(icons.drive_icon(Disk("sda", **fields)), wanted)

    def test_a_virtual_machines_disk_is_no_drive(self):
        """Whatever it says it is: VirtualBox's NVMe is «ORCL-VBOX-NVME-VER12»."""
        for disk in (Disk("nvme0n1", model="ORCL-VBOX-NVME-VER12", kind="NVMe", transport="nvme"),
                     Disk("sda", kind="HDD", transport="sata", rotational=True)):
            self.assertIsNotNone(icons.drive_icon(disk))
            self.assertIsNone(icons.drive_icon(disk, virtual_machine=True))

    def test_a_network_interface(self):
        for what, wanted, fields in (
                ("a wired card", "net.ethernet",
                 dict(kind="ethernet", driver="r8169", pci_slot="0000:06:00.0",
                      model="RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller")),
                ("an I350 with sockets", "net.ethernet",
                 dict(kind="ethernet", driver="igb", pci_slot="0000:01:00.0",
                      model="I350 Gigabit Network Connection")),
                ("an I350 for fibre", "net.wired",
                 dict(kind="ethernet", driver="igb", pci_slot="0000:01:00.0",
                      model="I350 Gigabit Fiber Network Connection")),
                ("a card whose driver serves both", "net.wired",
                 dict(kind="ethernet", driver="ixgbe", pci_slot="0000:01:00.0",
                      model="82599ES 10-Gigabit SFI/SFP+ Network Connection")),
                ("a Realtek sold with either", "net.wired",
                 dict(kind="ethernet", driver="r8169", pci_slot="0000:01:00.0",
                      model="RTL8127 10GbE Controller")),
                ("a card with no driver", "net.wired",
                 dict(kind="ethernet", pci_slot="0000:01:00.0")),
                ("a USB adapter", "net.ethernet",
                 dict(kind="ethernet", driver="r8152", usb_port="3-1")),
                ("a virtual machine's card, on its bus", None,
                 dict(kind="ethernet", driver="virtio_net", pci_slot="0000:01:00.0")),
                ("Wi-Fi", "net.wifi", dict(kind="wifi", driver="iwlwifi")),
                ("an Android phone's connection", None,
                 dict(kind="ethernet", driver="rndis_host", usb_port="1-8")),
                ("an iPhone's", None, dict(kind="ethernet", driver="ipheth", usb_port="1-8")),
                # A phone, a modem or a dock's own socket: they don't say.
                ("CDC NCM", None, dict(kind="ethernet", driver="cdc_ncm", usb_port="1-8")),
                ("CDC Ethernet", None, dict(kind="ethernet", driver="cdc_ether", usb_port="1-8")),
                ("modems", None, dict(kind="ethernet", driver="cdc_mbim", usb_port="1-8")),
                ("Qualcomm's", None, dict(kind="ethernet", driver="qmi_wwan", usb_port="1-8")),
                ("Huawei's", None,
                 dict(kind="ethernet", driver="huawei_cdc_ncm", usb_port="1-8")),
                ("a Bluetooth tether (bnep0), with no driver nor port", None,
                 dict(kind="ethernet")),
                ("a Thunderbolt cable", None, dict(kind="ethernet", driver="thunderbolt-net")),
                ("mobile broadband", None, dict(kind="mobile")),
                ("a bridge", None, dict(kind="puente")),
                ("a VPN's tunnel or a container's", None, dict(kind="virtual")),
                ("the loopback", None, dict(kind="loopback")),
                ("InfiniBand and what isn't known", None, dict(kind="otro"))):
            with self.subTest(what=what):
                self.assertEqual(icons.network_icon(NetworkInterface("x", **fields)), wanted)

    def test_a_virtual_machines_card_has_no_port(self):
        """Even one emulated as a real card, with the real card's driver."""
        card = NetworkInterface("ens4", kind="ethernet", driver="e1000", pci_slot="0000:00:04.0",
                                model="82540EM Gigabit Ethernet Controller")
        self.assertEqual(icons.network_icon(card), "net.ethernet")
        self.assertIsNone(icons.network_icon(card, virtual_machine=True))

    def test_a_chip_also_sold_for_fibre_has_no_rj45(self):
        """pci.ids calls an 82576 for fibre (8086:10e6) and one for copper
        (8086:10c9) the same."""
        for driver, model, wanted in (
                ("igb", "82576 Gigabit Network Connection", "net.wired"),
                ("e1000e", "82571EB Gigabit Ethernet Controller", "net.wired"),
                ("e1000", "82545GM Gigabit Ethernet Controller", "net.wired"),
                ("igb", "I210 Gigabit Network Connection", "net.wired"),
                ("igb", "I350 Gigabit Fiber Network Connection", "net.wired"),
                ("r8169", "RTL8127 10GbE Controller", "net.wired"),
                # Newer than pci.ids, or a system without it.
                ("r8169", None, "net.wired"), ("igb", None, "net.wired"),
                ("e1000e", "Ethernet Connection (14) I219-V", "net.ethernet"),
                ("e1000e", "82574L Gigabit Network Connection", "net.ethernet"),
                ("igb", "I211 Gigabit Network Connection", "net.ethernet"),
                ("r8169", "RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller",
                 "net.ethernet"),
                ("igc", None, "net.ethernet")):
            with self.subTest(driver=driver, model=model):
                card = NetworkInterface("enp1s0", kind="ethernet", driver=driver, model=model,
                                        pci_slot="0000:01:00.0")
                self.assertEqual(icons.network_icon(card), wanted)

    def test_a_pci_class_doesnt_say_which_network(self):
        """Some Wi-Fi cards (an AR242x) declare Ethernet's class, and 0280 is
        any other network: with no driver, nothing tells."""
        for kind in ("ethernet", "wifi"):
            self.assertNotIn(kind, icons.PCI_ICONS)

    def test_audio_and_video_say_no_more_than_their_class(self):
        """The USB classes tell sound from video, not a microphone from a
        loudspeaker nor a camera from a capture device."""
        self.assertEqual(icons.USB_ICONS["video"], "dev.video")
        self.assertEqual({icons.USB_ICONS["audio"], icons.PCI_ICONS["audio"]}, {"dev.sound"})

    def test_a_usb_or_pci_device(self):
        """Every kind a provider gives, with an icon that is drawn or on
        purpose without one."""
        for given, drawn, without in (
                (render.USB_KINDS, icons.USB_ICONS,
                 {"keyboard_mouse", "input", "wireless", "comm", "vendor", "other",
                  # Wired or not, its kind doesn't say.
                  "network", "ups", "touchscreen", "touchpad", "tablet", "barcode",
                  "billboard"}),
                (PCI_KINDS, icons.PCI_ICONS, {"gpu", "sata", "ethernet", "wifi"})):
            self.assertEqual(set(drawn) | without, set(given))
            self.assertFalse(set(drawn) & without)
            self.assertLessEqual(set(drawn.values()), set(icons.KINDS))

    def _usb(self, dump, usb_id):
        return next(u for u in shared_snapshot(EQUIPOS / dump).usb_devices if u.usb_id == usb_id)

    def test_a_board_s_light_controller_is_no_keyboard(self):
        """By the name usb.ids gives it (048d:8297, «IT8297 RGB LED
        Controller») or the one it writes, whatever its boot protocol says.
        A real keyboard beside it stays one, and so does a console of keys."""
        for dump, usb_id in (("5800x3d", "048d:8297"), ("ryzen9-3900x", "048d:8297"),
                             ("ryzen7-5800x-arc-a770", "2516:01b5"),
                             ("ryzen7-5800x", "0b05:18f3")):
            with self.subTest(dump=dump):
                device = self._usb(dump, usb_id)
                self.assertEqual(render.usb_kind(device), "iluminación")
                self.assertEqual(icons.usb_icon(device), "dev.lights")
        for dump, usb_id in (("5800x3d", "8968:4e4b"), ("ryzen7-9850x3d", "0e6a:0305")):
            with self.subTest(dump=dump, keyboard=True):
                self.assertEqual(self._usb(dump, usb_id).kind, "keyboard")

    def test_bluetooth_by_its_driver(self):
        """Whether it gives a radio's class or its maker's; another radio
        gives the same class and has no icon."""
        for dump, usb_id in (("5800x3d", "2357:0604"), ("i7-4710hq", "04ca:2006"),
                             ("i7-3517u", "0a5c:21d7")):
            with self.subTest(dump=dump):
                device = self._usb(dump, usb_id)
                self.assertEqual((device.kind, icons.usb_icon(device)),
                                 ("wireless", "dev.bluetooth"))
                self.assertEqual(render.usb_kind(device), "Bluetooth")
        other = UsbDevice("1-1", kind="wireless")
        self.assertIsNone(icons.usb_icon(other))
        self.assertEqual(render.usb_kind(other), "inalámbrico")

    def test_a_wireless_receiver_by_its_driver(self):
        """Logitech's, by the kernel's driver for them, which is bound to the
        HID device under one of its interfaces. The rest that say they are a
        keyboard and a mouse have none: a DeathAdder, with its cable, says so
        too, and so does another maker's receiver, by its name alone."""
        for dump, usb_id in (("5800x3d", "046d:c54d"), ("ryzen7-8745hs", "046d:c52b"),
                             ("ryzen9-7950x", "046d:c547")):
            with self.subTest(dump=dump):
                device = self._usb(dump, usb_id)
                self.assertEqual((device.kind, icons.usb_icon(device)),
                                 ("keyboard_mouse", "dev.receiver"))
        for dump, usb_id in (("core-ultra5-225u", "1532:006e"), ("core-ultra5-245k", "1b1c:2b00")):
            with self.subTest(dump=dump):
                device = self._usb(dump, usb_id)
                self.assertEqual((device.kind, icons.usb_icon(device)), ("keyboard_mouse", None))

    def test_an_input_device_that_says_no_more_has_none(self):
        """A pad's dongle whose only interface is a HID one of no kind."""
        device = self._usb("5800x3d", "2dc8:6013")
        self.assertEqual((device.kind, icons.usb_icon(device)), ("input", None))

    def test_a_row_of_the_pci_table(self):
        """A network card's is its interface's: the class doesn't tell."""
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        interfaces = {i.pci_slot: i for i in snapshot.network}
        seen = {d.kind: icons.pci_icon(d, interfaces.get(d.slot)) for d in snapshot.pci_devices}
        self.assertEqual(seen["gpu"], "dev.gpu")
        self.assertEqual(seen["ethernet"], "net.ethernet")
        card = next(d for d in snapshot.pci_devices if d.kind == "ethernet")
        self.assertIsNone(icons.pci_icon(card))
        self.assertLessEqual({icon for icon in seen.values() if icon}, set(icons.KINDS))

    def test_a_laptop_s_own_screen_and_another(self):
        for connector, wanted in (("eDP-1", "dev.panel"), ("LVDS-1", "dev.panel"),
                                  ("DSI-1", "dev.panel"), ("DP-2", "dev.monitor"),
                                  ("HDMI-A-1", "dev.monitor"), ("Virtual-1", "dev.monitor")):
            with self.subTest(connector):
                self.assertEqual(icons.display_icon(connector), wanted)


@contextlib.contextmanager
def _page(dump, section):
    """The page of `section` in a window showing `dump`, wide enough for its
    tables to fit with their icons."""
    with pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
        window.resize(1600, 900)
        window.select_section(section)
        QApplication.processEvents()
        yield window.stack.currentWidget()


def _mark(card):
    """The kind on a card's title, or None."""
    return card.kind_mark.kind if card.kind_mark is not None else None


def _check_storage(test, snapshot, page) -> None:
    test.assertEqual(len(page._discos), len(snapshot.disks))
    for row, disk in enumerate(page._discos):
        kind = icons.drive_icon(disk, snapshot.cpu.in_virtual_machine)
        cells = page.disks._cells[row]
        test.assertEqual(cells[0].kind, kind, disk.name)
        # The word is still there: the icon doesn't replace it.
        test.assertEqual(cells[2].full_text(), render.disk_kind(disk.kind))
        # A title has the section's where the kind isn't known.
        test.assertEqual(_mark(page._cards[disk.name]), kind or "nav.storage")


def _check_network(test, snapshot, page) -> None:
    for name, card in page._groups["fisicas"].items():
        interface = next(i for i in snapshot.network if i.name == name)
        kind = icons.network_icon(interface, snapshot.cpu.in_virtual_machine)
        cell = next(r[0] for r in page.traffic._cells if r[0].full_text() == name)
        test.assertEqual(cell.kind, kind, name)
        # No column says the kind here: its word is on hover.
        test.assertEqual(cell.explanation(),
                         render.network_kind(interface.kind) if kind else "")
        test.assertEqual(_mark(card), kind or "nav.network")


def _check_devices(test, snapshot, page) -> None:
    test.assertEqual({port: item.data(0, ROLE_KIND) for port, item in page._usb_items.items()},
                     {u.port: icons.usb_icon(u) for u in snapshot.usb_devices})
    test.assertEqual([row[0].kind for row in page.nodriver._cells],
                     [icons.PCI_ICONS.get(d.kind) for d in snapshot.driverless_pci]
                     + [icons.usb_icon(u) for u in snapshot.driverless_usb])


class TestOnThePages(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        qt.app()

    def test_one_place_for_the_names_with_an_icon_or_without(self):
        """This machine has drives with an icon and one without: every name
        starts at the same place, whole, clear of the icon."""
        with _page("i7-12700kf", "nav.storage") as page:
            cells = [row[0] for row in page.disks._cells]
            self.assertTrue(any(c.kind for c in cells) and not all(c.kind for c in cells))
            starts = {c.x() + c.contentsRect().left() - cells[0].x() for c in cells}
            self.assertEqual(starts, {cells[0].lead})
            for cell in cells:
                self.assertEqual(cell.text(), cell.full_text())
                side = icons.kind_side(cell.fontMetrics().height())
                self.assertGreater(cell.lead, side)
                self.assertLessEqual(side, cell.height())

    def test_no_room_kept_where_no_row_has_one(self):
        with _page("qemu-kvm", "nav.storage") as page:
            self.assertEqual([row[0].lead for row in page.disks._cells], [0])

    def test_the_page_knows_it_is_in_a_virtual_machine(self):
        """A guest's disk under a name no list has, on both its places."""
        snapshot = shared_snapshot(EQUIPOS / "qemu-kvm")
        self.assertTrue(snapshot.cpu.in_virtual_machine)
        guest = dataclasses.replace(snapshot, disks=(
            Disk("nvme0n1", model="ORCL-VBOX-NVME-VER12", kind="NVMe", transport="nvme"),))
        with _page("qemu-kvm", "nav.storage") as page:
            page.apply(guest)
            self.assertIsNone(page.disks._cells[0][0].kind)
            # Its title says a drive, and not which kind.
            self.assertEqual(_mark(page._cards["nvme0n1"]), "nav.storage")

    def test_the_icons_go_before_a_text_is_cut(self):
        """Narrowed little by little, the table drops its icons before it
        cuts a model or scrolls, and takes them back when widened."""
        table = Table(["Unidad", "Modelo", "Capacidad"], cede=(1,), icon_color="#336699")
        self.addCleanup(qt.close_and_delete, table)
        table.set_rows([("nvme0n1", "Samsung SSD 970 EVO Plus 2TB", "2.0 TB"),
                        ("sda", "ST2000DM008-2FR102", "2.0 TB")], kinds=["drive.nvme", None])
        table.show()
        seen = set()
        for width in (*range(600, 200, -4), 600):
            table.resize(width, table.height())
            QApplication.processEvents()
            cells = [cell for row in table._cells for cell in row]
            whole = (table.horizontalScrollBar().maximum() == 0
                     and all(cell.text() == cell.full_text() for cell in cells))
            shown = {row[0].lead > 0 for row in table._cells}
            self.assertEqual(len(shown), 1)
            seen.add((*shown, whole))
        self.assertEqual(shown, {True})
        # With icons everything is whole; there are widths whole without them.
        self.assertEqual(seen, {(True, True), (False, True), (False, False)})

    def test_the_icon_is_painted_in_the_middle_of_the_text(self):
        with _page("5800x3d", "nav.storage") as page:
            cell = page.disks._cells[0][0]
            self.assertEqual(cell.kind, "drive.nvme")
            image = cell.grab(QRect(0, 0, cell.lead, cell.height())).toImage()
            clear = image.pixelColor(0, 0)
            rows = [y for y in range(image.height())
                    if any(image.pixelColor(x, y) != clear for x in range(image.width()))]
            self.assertTrue(rows)
            self.assertLessEqual(abs((rows[0] + rows[-1] + 1) / 2 - image.height() / 2), 1.5)

    def test_a_usb_name_starts_after_the_room_on_every_row(self):
        """A hub, with no icon, keeps the same room."""
        with _page("5800x3d", "nav.devices") as page:
            starts = set()
            for item in page._usb_items.values():
                option = QStyleOptionViewItem()
                option.rect = QRect(0, 0, 400, 30)
                page.usb.icons.initStyleOption(option, page.usb.indexFromItem(item))
                starts.add(page.usb.style().subElementRect(
                    QStyle.SubElement.SE_ItemViewItemText, option, page.usb).left())
            self.assertEqual(len(starts), 1)
            self.assertGreater(starts.pop(), icons.kind_side(page.usb.fontMetrics().height()))

    def test_the_icons_dont_come_or_go_with_the_figures(self):
        """At every width from a narrow window to a wide one, the names don't
        move while the rates grow, and other figures that outgrow their
        columns take the icons away once, not back and forth."""
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")

        def at(rate, packets=None):
            """The machine moving `rate` bytes a second everywhere."""
            counted = {} if packets is None else dict(
                rx_packets=packets, tx_packets=packets, rx_dropped=packets, rx_errors=packets)
            return dataclasses.replace(
                snapshot,
                network=tuple(dataclasses.replace(i, traffic=dataclasses.replace(
                    i.traffic, rx_rate_bps=rate, tx_rate_bps=rate, **counted))
                    for i in snapshot.network),
                disks=tuple(dataclasses.replace(d, io=dataclasses.replace(
                    d.io, read_rate_bps=rate, write_rate_bps=rate)) for d in snapshot.disks))

        rates = [at(rate) for rate in (0.0, 1.5e3, 12.5e3, 999.9e3, 99.9e6, 999.9e6, 1.2e9, 0.0)]
        outgrown = [at(0.0), at(0.0, 10**14), at(0.0)]
        for section, name in (("nav.network", "traffic"), ("nav.storage", "disks")):
            with _page("5800x3d", section) as page:
                window, shown = page.window(), set()
                for width in range(1920, 759, -20):
                    window.resize(width, 900)
                    QApplication.processEvents()
                    page = window.stack.currentWidget()
                    table = getattr(page, name)

                    def leads(states):
                        # As in a window just opened at this width: a column
                        # keeps the width that figures before gave it.
                        table._anchos = [0] * len(table._anchos)
                        table._fitted_for = None
                        seen = []
                        for state in states:
                            page.apply(state)
                            seen.append(table._cells[0][0].lead > 0)
                        return seen

                    with self.subTest(section=section, width=width):
                        calm = leads(rates)
                        self.assertEqual(len(set(calm)), 1, calm)
                        shown.add(calm[0])
                        # Never back once gone, until the window changes.
                        gone = leads(outgrown)
                        self.assertEqual(gone, sorted(gone, reverse=True))
                self.assertEqual(shown, {True, False})

    def test_the_default_window_has_them(self):
        """At 900 px wide the interfaces' icons are there when the table has
        room for them as it stands, not for figures it may never show."""
        with _page("5800x3d", "nav.network") as page:
            window = page.window()
            window.resize(900, 680)
            for _round in range(3):
                QApplication.processEvents()
            table = window.stack.currentWidget().traffic
            self.assertEqual(table.horizontalScrollBar().maximum(), 0)
            self.assertGreater(table._cells[0][0].lead, 0)

    def test_calculating_leaves_no_wider_column(self):
        """Opened on this page, its rates say «Calculando…» for a second:
        wider than any rate, it kept the columns wide for good, and the
        table scrolled without its icons."""
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        first = dataclasses.replace(snapshot, first_reading=True, network=tuple(
            dataclasses.replace(i, traffic=dataclasses.replace(
                i.traffic, rx_rate_bps=None, tx_rate_bps=None)) for i in snapshot.network))
        with _page("5800x3d", "nav.network") as page:
            window = page.window()
            window.resize(900, 680)
            QApplication.processEvents()
            page = window.stack.currentWidget()
            usual = list(page.traffic._anchos)
            page.traffic._anchos = [0] * len(usual)
            page.apply(first)
            for _round in range(3):
                QApplication.processEvents()
            # Whole or its dots, never «Calcul…».
            said = {cell.text() for row in page.traffic._cells for cell in row
                    if cell.full_text() == render.calculating()}
            self.assertTrue(said)
            self.assertLessEqual(said, {render.calculating(), "…"})
            page.apply(snapshot)
            self.assertEqual(page.traffic._anchos, usual)

    def test_a_gamepad_with_a_keyboards_interface_gets_none(self):
        """An 8BitDo pad has a boot keyboard's interface beside XInput's
        (class ff): its word is «keyboard», and its icon would insist. A
        keyboard, on the same dump, has its own."""
        snapshot = shared_snapshot(EQUIPOS / "ryzen9-7950x")
        pad = next(u for u in snapshot.usb_devices if u.usb_id == "2dc8:310b")
        self.assertEqual(pad.kind, "keyboard")
        with _page("ryzen9-7950x", "nav.devices") as page:
            kinds = {u.port: page._usb_items[u.port].data(0, ROLE_KIND)
                     for u in snapshot.usb_devices if u.kind == "keyboard"}
        self.assertIsNone(kinds.pop(pad.port))
        self.assertEqual(set(kinds.values()), {"dev.keyboard"})

    def test_the_usb_icons_go_before_a_name_is_cut_and_it_never_scrolls(self):
        """At 900 px, «Qué es» was cut and «Velocidad» out of sight."""
        with _page("5800x3d", "nav.devices") as page:
            window, seen = page.window(), set()
            for width in (*range(1600, window.minimumWidth(), -20), 1600):
                window.resize(width, 900)
                for _round in range(3):
                    QApplication.processEvents()
                # The letter suits the window's size: its pages are new then.
                usb = window.stack.currentWidget().usb
                self.assertEqual(usb.horizontalScrollBar().maximum(), 0, width)
                rows = [usb.indexFromItem(item, column) for item in
                        window.stack.currentWidget()._usb_items.values() for column in range(4)]
                # A speed is a figure: never cut.
                self.assertFalse([i.data() for i in rows if i.column() == 3 and usb.is_cut(i)])
                seen.add((usb.icons.room, any(usb.is_cut(index) for index in rows)))
            self.assertTrue(usb.icons.room)
            # With icons nothing is cut; there are widths it fits without.
            self.assertEqual(seen, {(True, False), (False, False), (False, True)})

    def test_each_section_of_devices_has_its_own(self):
        """And none of their rows, which would all carry the same."""
        with _page("5800x3d", "nav.devices") as page:
            self.assertEqual([_mark(card) for card in (
                page.usb_card, page.sound_card, page.cameras_card, page.bluetooth_card,
                page.nodriver_card)],
                ["dev.usb", "dev.sound", "dev.camera", "dev.bluetooth", "topic.nodriver"])

    def test_a_drive_changed_for_another_kind_changes_its_icon(self):
        """`sda` unplugged and another plugged in between two samples: the
        cards aren't rebuilt, and say what is there now."""
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        with _page("5800x3d", "nav.storage") as page:
            # The last one, which keeps its place as flash.
            platters = page._discos[-1]
            flash = dataclasses.replace(platters, kind="Flash", transport="usb")
            card = page._cards[platters.name]
            self.assertEqual(_mark(card), "drive.hdd")
            self.assertFalse(card.kind_mark.isHidden())
            page.apply(dataclasses.replace(snapshot, disks=tuple(
                flash if d is platters else d for d in snapshot.disks)))
            self.assertIs(page._cards[platters.name], card)
            self.assertEqual(_mark(card), "nav.storage")
            self.assertFalse(card.kind_mark.isHidden())
            cell = next(r[0] for r in page.disks._cells if r[0].full_text() == platters.name)
            self.assertIsNone(cell.kind)

    def test_a_device_changed_in_its_port_changes_its_icon(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        with _page("5800x3d", "nav.devices") as page:
            for kind, wanted in (("mouse", "dev.mouse"), ("vendor", None)):
                page.apply(dataclasses.replace(
                    snapshot, usb_devices=(UsbDevice("1-1", kind=kind),)))
                self.assertEqual(page._usb_items["1-1"].data(0, ROLE_KIND), wanted)

    def test_repainting_reads_no_drawing_again(self):
        """These pages are repainted every second: each icon is read once per
        size, colour and screen."""
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        for section in ("nav.storage", "nav.network", "nav.devices"):
            with self.subTest(section=section), _page("5800x3d", section) as page:
                page.grab()
                with (mock.patch.object(icons, "_read_svg", wraps=icons._read_svg) as read,
                      mock.patch.object(icons, "paint_kind", wraps=icons.paint_kind) as paint):
                    page.apply(snapshot)
                    page.grab()
                    self.assertGreater(paint.call_count, 0)
                    self.assertEqual(read.call_count, 0)


def _each_dump(self, folder):
    """Every row and card of the three pages carries the icon of what it is,
    or none."""
    snapshot = shared_snapshot(folder)
    with pantalla.Ventana(snapshot) as window:
        for section, check in (("nav.storage", _check_storage), ("nav.network", _check_network),
                               ("nav.devices", _check_devices)):
            with self.subTest(section=section):
                self.assertTrue(window.select_section(section))
                QApplication.processEvents()
                check(self, snapshot, window.stack.currentWidget())


per_dump(TestOnThePages, "each_row_its_icon", _each_dump)


if __name__ == "__main__":
    unittest.main()
