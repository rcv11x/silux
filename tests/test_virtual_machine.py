"""What a virtual machine shows, page by page, with the `qemu-kvm` dump.

A tester's KVM guest: a «1 × HDD» that admitted TRIM and so was «a disk
with SMR», a graphics page full of dashes for an emulated VGA, «Gráfica 0»,
locks asking for permissions to read module details, disk health and a
core voltage that a virtual machine does not have, and explanations about
SMBus, chipsets and memory controllers that are about real boards.
"""

import unittest

from silux import render
from silux.i18n import _
from silux.model import Need
from tests import qt
from tests.test_equipos import EQUIPOS, foto, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


def vm():
    return shared_snapshot(EQUIPOS / "qemu-kvm")


class TestTheDisk(unittest.TestCase):

    def test_a_virtual_disk_is_not_a_hdd(self):
        disco = vm().disks[0]
        self.assertEqual(disco.model, "QEMU HARDDISK")
        self.assertEqual(disco.kind, "Virtual")

    def test_nor_a_disk_with_smr(self):
        disco = vm().disks[0]
        self.assertTrue(disco.discard and disco.rotational)
        self.assertNotIn(_("disk.trim.smr"), render.trim(disco) or "")

    def test_its_health_is_not_asked_for(self):
        # QEMU makes up the SMART of its disks: there is nothing to unlock.
        self.assertNotIn("disks.health", [n.path for n in vm().notes if n.need is Need.ROOT])

    def test_a_real_hdd_still_is_one(self):
        discos = shared_snapshot(EQUIPOS / "5800x3d").disks
        self.assertIn("HDD", {d.kind for d in discos})



@unittest.skipIf(QApplication is None, "sin PySide6")
class TestTheStoragePage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def test_no_dashes_for_what_a_virtual_disk_does_not_have(self):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.storage import StoragePage

        pagina = StoragePage(theme.palette_for(self.app, "dark"), Preferences())
        self.addCleanup(pagina.deleteLater)
        pagina.show()
        pagina.apply(vm())
        self.app.processEvents()
        grid = pagina._cards["sda"].grid
        for clave in ("gpu.sensor.temp", "storage.field.hours", "storage.field.written",
                      "storage.field.life"):
            with self.subTest(fila=clave):
                self.assertFalse(grid._values[_(clave)].isVisibleTo(grid))
        # What it doesn't have, on the disk's title (interfaz 1.6, D2).
        self.assertIn(_("storage.na.virtual"), pagina._cards["sda"]._title_label.toolTip())
        self.assertFalse(pagina._cards["sda"].pie.text())
        # Nor a card asking for permissions to read it.
        self.assertFalse(pagina.elevation_card.isVisibleTo(pagina))


class TestTheProcessor(unittest.TestCase):

    def test_no_voltage_to_unlock(self):
        # KVM answers the voltage register with a constant: with permissions
        # it would read as a made-up voltage.
        notas = {n.path: n.need for n in vm().notes}
        self.assertNotIn("cpu.voltage_v", notas)

    def test_nor_a_base_clock_or_bclk_to_explain(self):
        # The hypervisor does not expose the clock: that note says it, once.
        rutas = [n.path for n in vm().notes]
        self.assertIn("cpu.clocks.current_hz", rutas)
        self.assertNotIn("cpu.clocks.base_hz", rutas)
        self.assertNotIn("cpu.clocks.bus_hz", rutas)

    def test_real_hardware_still_asks(self):
        notas = {n.path: n.need for n in shared_snapshot(EQUIPOS / "i5-10400").notes}
        self.assertIs(notas.get("cpu.voltage_v"), Need.ROOT)


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestTheCpuPage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def _section(self, f):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.cpu import CpuPage

        page = CpuPage(theme.palette_for(self.app, "dark"), Preferences().normalized())
        self.addCleanup(page.deleteLater)
        page.resize(1200, 900)
        page.show()
        page.apply(f)
        self.app.processEvents()
        return next(iter(page._sections.values()))

    def test_what_a_virtual_cpu_does_not_have_is_not_a_dash(self):
        section = self._section(vm())
        self.assertFalse(section.processor._values[_("cpu.field.voltage")]
                         .isVisibleTo(section.processor))
        self.assertFalse(section.identity._values[_("cpu.field.microcode")]
                         .isVisibleTo(section.identity))
        # Not one clock to show: the card goes, and the notice below says why.
        self.assertFalse(section.clocks_card.isVisibleTo(section))

    def test_real_hardware_keeps_them(self):
        section = self._section(shared_snapshot(EQUIPOS / "i5-10400"))
        self.assertTrue(section.clocks_card.isVisibleTo(section))
        self.assertTrue(section.identity._values[_("cpu.field.microcode")]
                        .isVisibleTo(section.identity))


class TestTheMemory(unittest.TestCase):

    def test_nothing_to_unlock_or_to_blame_on_a_board(self):
        rutas = [n.path for n in vm().notes]
        for ruta in ("modules", "spd", "memory.traffic"):
            with self.subTest(nota=ruta):
                self.assertNotIn(ruta, rutas)

    def test_nor_a_chipset_controlling_it(self):
        from silux import db
        self.assertFalse(db.memory_controller_in_chipset(vm().cpu.types[0]))

    def test_nothing_asks_for_permissions(self):
        self.assertEqual(vm().permission_notes, ())

    def test_the_page_says_what_it_is(self):
        if QApplication is None:
            self.skipTest("sin PySide6")
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.memory import MemoryPage

        app = qt.app()
        pagina = MemoryPage(theme.palette_for(app, "dark"), Preferences())
        self.addCleanup(pagina.deleteLater)
        pagina.apply(vm())
        self.assertEqual(pagina._subtitle(vm()), _("memory.detail.virtual"))
        self.assertNotIn(_("mem.chipset"), pagina.avisos.text())


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestTheOtherPages(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def _page(self, clase, f=None):
        from silux.settings import Preferences
        from silux.ui import theme

        pagina = clase(theme.palette_for(self.app, "dark"), Preferences().normalized())
        self.addCleanup(pagina.deleteLater)
        pagina.resize(1200, 900)
        pagina.show()
        pagina.apply(f or vm())
        self.app.processEvents()
        return pagina

    def test_the_emulated_vga_has_a_name_and_no_dashes(self):
        from silux.ui.pages.graphics import CLOCK_FIELDS, MEMORY_FIELDS, GraphicsPage

        pagina = self._page(GraphicsPage)
        self.assertEqual(pagina._sections[0].title.text(), "QEMU Standard VGA")
        seccion = pagina._sections[0]
        for grid, campos in ((seccion.memory, MEMORY_FIELDS), (seccion.clocks, CLOCK_FIELDS)):
            for campo in campos:
                with self.subTest(campo=campo):
                    self.assertFalse(grid._values[_(campo)].isVisibleTo(grid))
        # What it doesn't have, on its card's title (interfaz 1.6, D2).
        from silux.ui.widgets import Card
        card = seccion.clocks.parentWidget()
        while not isinstance(card, Card):
            card = card.parentWidget()
        self.assertIn(_("gpu.na.virtual.clocks"), card._title_label.toolTip())

    def test_the_board_page_says_it_is_a_virtual_machine(self):
        from silux.ui.pages.board import BoardPage

        pagina = self._page(BoardPage)
        self.assertEqual(pagina.title.text(), "QEMU Standard PC (i440FX + PIIX, 1996)")
        self.assertEqual(pagina.board_pie.text().split(".")[0], _("board.virtual").split(".")[0])
        # Legacy BIOS: no Secure Boot to say «unreadable» about.
        self.assertFalse(pagina.firmware._values[_("board.field.secureboot")]
                         .isVisibleTo(pagina.firmware))
        # Why, on the firmware card's title: it doesn't exist (interfaz 1.6, D2).
        self.assertEqual(pagina.firmware.parentWidget()._title_label.toolTip(),
                         _("board.na.secureboot.legacy"))
        # Nothing on the PCI table is on a board or in a processor.
        enlaces = {fila[2].full_text() for fila in pagina.pci._cells[:pagina.pci._rows]}
        self.assertEqual(enlaces, {_("board.pci.virtual")})
        self.assertNotIn("board.name", [n.path for n in vm().notes])

    def test_the_caches_page_says_who_declares_them(self):
        from silux.ui.pages.caches import CachesPage

        pagina = self._page(CachesPage)
        self.assertTrue(pagina.virtual_pie.isVisibleTo(pagina))
        real = self._page(CachesPage, shared_snapshot(EQUIPOS / "5800x3d"))
        self.assertFalse(real.virtual_pie.isVisibleTo(real))


if __name__ == "__main__":
    unittest.main()
