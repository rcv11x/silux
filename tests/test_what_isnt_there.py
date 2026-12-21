"""What doesn't exist on a machine isn't shown; what exists and can't be
read is «—» with why (docs/convenciones.md), on real dumps.

An Atom's GPU, without RC6, had a row «En reposo: —»; a virtual machine, a
Home card «Sin sensores de temperatura». They go. A radeon that registers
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

    def test_xe_keeps_its_idle_row(self):
        # xe publishes no `rc6_enable`, and its cards aren't from before RC6:
        # core-ultra5-225h's Arc graphics, which xe can drive too, as xe
        # gives it before its time is read.
        import dataclasses

        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "core-ultra5-225h")
        gpu = dataclasses.replace(snapshot.gpus[0], driver="xe", sleep_enabled=None,
                                  sleep_percent=None)
        with pantalla.Ventana(dataclasses.replace(snapshot, gpus=(gpu,))) as window:
            section = _open(window, "Gráficos")._sections[0]
            row = section.engine_summary._values[_("gpu.engines.idle")]
            self.assertFalse(row.isHidden())

    def test_a_card_kept_for_a_virtual_machine_says_why_it_lists_no_outputs(self):
        # i5-12450h-no-driver's RTX has no driver and no DRM node; bound to
        # vfio-pci, as for a virtual machine, its outputs are there, unlisted.
        import dataclasses

        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "i5-12450h-no-driver")
        index = next(i for i, g in enumerate(snapshot.gpus) if not g.driver)
        gpus = list(snapshot.gpus)
        gpus[index] = dataclasses.replace(gpus[index], driver="vfio-pci")
        self.assertIsNone(gpus[index].drm_node)
        with pantalla.Ventana(dataclasses.replace(snapshot, gpus=tuple(gpus))) as window:
            page = _open(window, "Gráficos")
            section = next(s for s in page._sections if s.title.text()
                           == render.gpu_name(gpus[index]))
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

    def test_a_virtual_machine_has_no_temperature_card(self):
        qt.app()
        for dump, shown in (("qemu-kvm", False), ("i5-10400", True)):
            with self.subTest(dump), pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
                page = _open(window, "Inicio")
                self.assertEqual(page.temperaturas.isVisible(), shown)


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
