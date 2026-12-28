"""What a machine doesn't have hides and is named, not dashed; what it has
and doesn't publish, on CPU, Graphics and Storage, is dashed with the why
in the dash's tooltip (docs/convenciones.md).

Rule 5, on every dump: the clocks a processor doesn't publish, an energy
preference its frequency driver doesn't offer, what a virtual interface has
no card for, a disk that doesn't say its maker, a flash drive's wear, and
what a graphics card's generation or driver gives no value for.
"""

import unittest

from silux import render
from silux.i18n import _
from tests import pantalla, qt
from tests.architecture import is_x86
from tests.test_equipos import (DUMPED_BEFORE_ITS_TYPE, EQUIPOS, _rapl_read_once, foto,
                                shared_snapshot, volcados)

CLOCK_ROWS = ("cpu.clock.bus", "cpu.clock.multiplier", "cpu.clock.maxsilicon", "cpu.clock.epp")
INTERFACE_ROWS = ("net.field.mac", "gpu.field.driver", "storage.col.model", "net.field.slot")


def _dashed(grid, keys) -> list[str]:
    """The rows of `keys` not hidden and holding a dash. Not `isVisible`: a
    card folded away still shows its dash once unfolded."""
    return [key for key in keys
            if _(key) in grid._values
            and not grid._values[_(key)].isHidden()
            and grid._values[_(key)].full_text() == render.DASH]


def _unexplained(grid, keys, snapshot) -> list[str]:
    """`_dashed`, but for a «—» whose tooltip gives the why: on the CPU page,
    what only says a datum can't be read on this machine isn't a notice
    but the tooltip of its dash (`cpu.told_on_the_page`)."""
    from silux.ui.pages.cpu import told_on_the_page

    whys = [n.message for n in told_on_the_page(snapshot).values()]
    return [key for key in _dashed(grid, keys)
            if not any(why in grid._values[_(key)].toolTip() for why in whys)]


class TestNoDashForWhatIsNotThere(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        qt.app()
        cls.snapshots = {d.name: shared_snapshot(d) for d in volcados()}

    def _page(self, window, section):
        window.select_section(section)
        # What a page adds as it catches up shows on the next turn.
        qt.app().processEvents()
        return window.stack.currentWidget()

    def test_clocks(self):
        from silux.ui.pages.cpu import TypeSection

        for name, snapshot in self.snapshots.items():
            with self.subTest(name), pantalla.Ventana(snapshot) as window:
                page = self._page(window, "CPU")
                for section, cpu_type in zip(page.findChildren(TypeSection),
                                             snapshot.cpu.types):
                    if section.clocks_card.isHidden():
                        continue                # a hypervisor's: its notice says why
                    if (name, cpu_type.key) in DUMPED_BEFORE_ITS_TYPE:
                        continue
                    self.assertEqual(_unexplained(section.clocks, CLOCK_ROWS, snapshot), [])
                    clocks = snapshot.cpu.types[0].clocks
                    # On an ARM there is no such thing, and nothing to explain.
                    if render.without_energy_preference(clocks) and is_x86(snapshot):
                        self.assertIn(_("cpu.clocks.noepp").format(driver=clocks.driver),
                                      section.clocks_foot.text())

    def test_cpu_power_and_chipset(self):
        for name, snapshot in self.snapshots.items():
            with self.subTest(name), pantalla.Ventana(snapshot) as window:
                page = self._page(window, "CPU")
                tile = page.live.tile_power
                # A dump that read RAPL's counter once has a power it didn't
                # record: «—» is what it knows, a state no machine reaches.
                if (not tile.isHidden() and not tile.lock.isVisibleTo(tile)
                        and not _rapl_read_once(EQUIPOS / name)):
                    self.assertNotEqual(tile.value.text(), render.DASH)
                page = self._page(window, "Placa base")
                # No «—» in the chipset, not even with why: on a SoC (an
                # APU's FCH, an N100's PCH) or in a virtual machine there is
                # no separate chipset to be missing.
                self.assertEqual(_dashed(page.chipset, ("board.field.chipset",)), [])

    def test_interfaces(self):
        for name, snapshot in self.snapshots.items():
            with self.subTest(name), pantalla.Ventana(snapshot) as window:
                page = self._page(window, "Red")
                for interface in snapshot.network:
                    card = page.card(interface.name)
                    if card is None:
                        continue
                    grid = card.grid
                    # Only a device's unknown model is «—», with why on hover:
                    # every device has one. A MAC, a driver or
                    # a slot may not exist: hidden, why on the card's title.
                    virtual = render.interface_is_virtual(interface)
                    missing = render.interface_missing(interface)
                    dashed = _dashed(grid, INTERFACE_ROWS)
                    self.assertEqual(dashed, [] if virtual else
                                     [k for k in missing if k == "storage.col.model"],
                                     interface.name)
                    self.assertTrue(all(grid._values[_(k)].explained() for k in dashed))
                    hidden = [k for k in missing if virtual or k != "storage.col.model"]
                    self.assertEqual(bool(card._title_label.toolTip()), bool(hidden),
                                     interface.name)

    def test_a_raw_ip_modem_has_no_mac_row(self):
        # i5-1135g7-zfs's wwan0 (mhi-pci-generic) is raw IP: it has no MAC
        # to be missing. No row, no «—»; why on the card's title.
        snapshot = shared_snapshot(EQUIPOS / "i5-1135g7-zfs")
        modem = next(i for i in snapshot.network if i.name == "wwan0")
        self.assertIsNone(modem.mac)
        with pantalla.Ventana(snapshot) as window:
            page = self._page(window, "Red")
            card = page.card("wwan0")
            self.assertIsNotNone(card)
            self.assertTrue(card.grid._values[_("net.field.mac")].isHidden())
            self.assertIn(_("net.na.mac"), card._title_label.toolTip())

    def test_a_wifi_off_the_pci_bus_has_no_slot_row(self):
        # core2-t5550's b43 hangs from the SSB bus, not a PCI slot, as an SDIO
        # or platform Wi-Fi would: no row, no «—»; why on the card's title.
        # (A CAN interface's missing MAC takes the same way; no dump has one.)
        snapshot = shared_snapshot(EQUIPOS / "core2-t5550")
        wifi = next(i for i in snapshot.network if i.driver == "b43")
        self.assertIsNone(wifi.pci_slot)
        with pantalla.Ventana(snapshot) as window:
            card = self._page(window, "Red").card(wifi.name)
            self.assertTrue(card.grid._values[_("net.field.slot")].isHidden())
            self.assertIn(_("net.na.slot"), card._title_label.toolTip())

    def test_disks(self):
        for name, snapshot in self.snapshots.items():
            with self.subTest(name), pantalla.Ventana(snapshot) as window:
                page = self._page(window, "Almacenamiento")
                for disk in snapshot.disks:
                    card = page._cards.get(disk.name)
                    if card is None:
                        continue
                    grid = card.grid
                    # A «—» only with its why on hover: a maker the disk
                    # doesn't say, a platter disk's life.
                    silent = [k for k in _dashed(grid, ("gpu.field.vendor", "storage.field.life"))
                              if not grid._values[_(k)].explained()]
                    self.assertEqual(silent, [], disk.name)


    def test_graphics_cards(self):
        from silux.ui.pages.graphics import GpuSection

        for name, snapshot in self.snapshots.items():
            with self.subTest(name), pantalla.Ventana(snapshot) as window:
                page = self._page(window, "Gráficos")
                sections = [s for s in page.findChildren(GpuSection) if not s.isHidden()]
                for section, gpu in zip(sections, snapshot.gpus):
                    if gpu.suspended or gpu.virtual:
                        continue
                    # A «—» only with its why on hover: what the card has
                    # and its driver doesn't publish.
                    for grid in (section.card, section.inventory, section.memory,
                                 section.clocks, section.sensors):
                        silent = [k for k in _dashed(grid, [k for k in grid._values])
                                  if not grid._values[_(k)].explained()]
                        self.assertEqual(silent, [], render.gpu_name(gpu))
                    if gpu.driver == "nouveau":
                        self.assertTrue(section.tile_usage.isHidden())


if __name__ == "__main__":
    unittest.main()
