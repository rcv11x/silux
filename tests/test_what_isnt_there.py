"""What doesn't exist on a machine isn't shown; what exists and can't be
read is «—» with why (interfaz 1.8c, cases 1 and 2), on real dumps.

A radeon chipset GPU with no thermal sensor had a temperature tile of «—»;
an Atom's GPU, without RC6, a row «En reposo: —»; a virtual machine, a
Home card «Sin sensores de temperatura». They go. An eMMC that doesn't say
its model keeps its row, with why.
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

    def test_a_radeon_without_a_sensor_has_no_temperature_tile(self):
        # athlon-ii-x2-250u's RS880M: radeon registers no hwmon for it.
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "athlon-ii-x2-250u")
        self.assertTrue(snapshot.gpus[0].no_temperature_sensor)
        with pantalla.Ventana(snapshot) as window:
            section = _open(window, "Gráficos")._sections[0]
            self.assertFalse(section.tile_temp.isVisible())

    def test_a_radeon_with_its_sensor_keeps_it(self):
        # a8-6410's Mullins has one, read by hwmon.
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "a8-6410")
        self.assertFalse(snapshot.gpus[0].no_temperature_sensor)
        with pantalla.Ventana(snapshot) as window:
            section = _open(window, "Gráficos")._sections[0]
            self.assertTrue(section.tile_temp.isVisible())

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
