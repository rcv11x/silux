"""What doesn't exist on a machine isn't shown; what exists and can't be
read is «—» with why (docs/convenciones.md), on real dumps.

An Atom's GPU, without RC6, had a row «En reposo: —»; a virtual machine, a
Home card «Sin sensores de temperatura», and then «ninguna temperatura pasa
de su límite». They go. A radeon that registers
no hwmon doesn't publish its temperature, as nouveau on a 3070; an eMMC's
model is its CID's name.
"""

import unittest

from silux import render
from silux.i18n import _
from tests import geometry, pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def _open(window, section):
    window.select_section(section)
    geometry.settle(qt.app())
    return window.stack.currentWidget()


class TestGraphics(unittest.TestCase):

    def test_a_radeon_without_hwmon_doesnt_publish_its_temperature(self):
        # athlon-ii-x2-250u's RS880M: radeon registers no hwmon for it. That
        # isn't «no sensor» (an external one on the card's I2C bus, an old
        # BIOS table): radeon doesn't publish it, as nouveau on a 3070.
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "athlon-ii-x2-250u")
        gpu = snapshot.gpus[0]
        self.assertTrue(gpu.temperature_unpublished)
        self.assertFalse(gpu.no_temperature_sensor)
        with pantalla.Ventana(snapshot) as window:
            section = _open(window, "Gráficos")._sections[0]
            self.assertFalse(section.tile_temp.isVisible())
            # Graphics says so in its folded grey line, as for nouveau.
            from PySide6.QtWidgets import QLabel
            grey = " ".join(label.text() for label in
                            section._unread_line.findChildren(QLabel))
            self.assertIn(_("gpu.unread.temp").format(driver="radeon"), grey)
            said = _open(window, "Sensores").absent.text()
        self.assertIn(_("sensors.absent.gputemp.driver").format(
            nombre=render.gpu_name(gpu), driver="radeon"), said)

    def test_a_radeon_with_its_sensor_keeps_it(self):
        # a8-6410's Mullins has one, read by hwmon.
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "a8-6410")
        self.assertFalse(snapshot.gpus[0].temperature_unpublished)
        with pantalla.Ventana(snapshot) as window:
            section = _open(window, "Gráficos")._sections[0]
            self.assertTrue(section.tile_temp.isVisible())

    def test_a_card_kept_for_a_virtual_machine_says_why_it_lists_no_outputs(self):
        # i5-12450h-no-driver's RTX has no driver and no DRM node; bound to
        # vfio-pci in a copy of the dump, as for a virtual machine, the
        # provider sees it so: its outputs are there, unlisted.
        from silux import volcado
        from silux.collector import Collector
        from tests.interval import second_snapshot

        qt.app()
        slot = next(g.pci_slot for g in shared_snapshot(EQUIPOS / "i5-12450h-no-driver").gpus
                    if not g.driver)
        with volcado.mounted(EQUIPOS / "i5-12450h-no-driver") as root:
            drivers = root / "sys" / "bus" / "pci" / "drivers" / "vfio-pci"
            drivers.mkdir(parents=True)
            (root / "sys" / "bus" / "pci" / "devices" / slot).resolve().joinpath(
                "driver").symlink_to(drivers)
            collector = Collector()
            try:
                snapshot = second_snapshot(collector)
            finally:
                collector.close()
        card = next(g for g in snapshot.gpus if g.pci_slot == slot)
        self.assertEqual((card.driver, card.drm_node), ("vfio-pci", None))
        with pantalla.Ventana(snapshot) as window:
            page = _open(window, "Gráficos")
            section = next(s for s in page._sections if s.title.text()
                           == render.gpu_name(card))
            self.assertTrue(section.display_card.isVisibleTo(page))
            self.assertEqual(section.displays_none.text(),
                             _("gpu.displays.nodrm").format(driver="vfio-pci"))

    def test_without_rc6_no_idle_row(self):
        # An Atom N470's GPU predates RC6: i915 publishes neither its state
        # nor its time. A UHD 630 has it.
        qt.app()
        for dump, shown in (("atom-n470", False), ("i5-10400", True)):
            with self.subTest(dump), pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
                section = _open(window, "Gráficos")._sections[0]
                row = section.engine_summary._values[_("gpu.engines.idle")]
                self.assertEqual(not row.isHidden(), shown)


class TestHome(unittest.TestCase):

    def test_a_virtual_machine_says_nothing_of_temperatures(self):
        qt.app()
        for dump, shown in (("qemu-kvm", False), ("i5-10400", True)):
            with self.subTest(dump), pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
                page = _open(window, "Inicio")
                self.assertEqual(_("home.status.temps.ok") in page.status.text(), shown)
                self.assertEqual("°C" in " ".join(pantalla.textos_de(page)), shown)


class TestStorage(unittest.TestCase):

    def test_an_emmc_gives_its_model_by_its_name(self):
        # MMC publishes no `model`: an eMMC's product name is its CID's,
        # `device/name` (drivers/mmc/core/mmc.c). celeron-n3060's dump
        # predates reading it; here its kernel's file is put back.
        from silux import volcado
        from silux.collector import Collector

        with volcado.mounted(EQUIPOS / "celeron-n3060") as root:
            device = (root / "sys" / "block" / "mmcblk0").resolve() / "device"
            (device / "name").write_text("DF4032\n", encoding="utf-8")
            collector = Collector()
            try:
                snapshot = collector.snapshot()
            finally:
                collector.close()
        emmc = next(d for d in snapshot.disks if d.name == "mmcblk0")
        self.assertEqual(emmc.model, "DF4032")

    def test_an_emmcs_maker_isnt_guessed_from_its_name(self):
        # A CID name is five or six characters its maker picks; «CT64G» is
        # made up in that shape. The makers read from ATA names would say
        # Crucial: an eMMC's or SD card's maker is a number Silux doesn't
        # name (`manfid`).
        from silux import volcado
        from silux.collector import Collector

        with volcado.mounted(EQUIPOS / "celeron-n3060") as root:
            device = (root / "sys" / "block" / "mmcblk0").resolve() / "device"
            (device / "name").write_text("CT64G\n", encoding="utf-8")
            collector = Collector()
            try:
                snapshot = collector.snapshot()
            finally:
                collector.close()
        emmc = next(d for d in snapshot.disks if d.name == "mmcblk0")
        self.assertEqual((emmc.model, emmc.vendor), ("CT64G", None))

    def test_an_emmcs_maker_says_why_without_blaming_the_disk(self):
        qt.app()
        for dump in ("celeron-n3060", "custom-apu-0405"):
            snapshot = shared_snapshot(EQUIPOS / dump)
            with self.subTest(dump), pantalla.Ventana(snapshot) as window:
                grid = _open(window, "Almacenamiento")._cards["mmcblk0"].grid
                maker = grid._values[_("gpu.field.vendor")]
                self.assertEqual(maker.full_text(), render.DASH)
                self.assertIn(_("storage.na.vendor.mmc"), maker.explanation())
                self.assertNotIn(_("storage.na.vendor"), maker.explanation())

    def test_an_emmc_without_its_model_says_why(self):
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "celeron-n3060")
        emmc = next(d for d in snapshot.disks if d.name == "mmcblk0")
        self.assertFalse(emmc.model)
        with pantalla.Ventana(snapshot) as window:
            grid = _open(window, "Almacenamiento")._cards["mmcblk0"].grid
            model = grid._values[_("storage.col.model")]
            self.assertEqual(model.full_text(), render.DASH)
            self.assertIn(_("storage.na.model"), model.explanation())


if __name__ == "__main__":
    unittest.main()
