"""A second value that only makes the first one clear goes in parentheses:
«340 W (330 W de fábrica)». After a dot it read as another datum of a list.

Lists of different data keep their dots («2.5 Gb/s · dúplex completo»), and
so does what says where a datum comes from («3200 MT/s · según la BIOS»).
"""

import dataclasses
import unittest

from silux import i18n, render
from silux.model import Board, Platform
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestInParentheses(unittest.TestCase):

    def test_in_both_languages(self):
        radeon = shared_snapshot(EQUIPOS / "5800x3d").gpus[0]
        platform = Platform(iommu_groups=34, above_4g_devices=4)
        one = Platform(iommu_groups=1, above_4g_devices=1)
        chipset = Board(chipset="Intel 500 Series", chipset_on_package=True)
        cases = (
            (lambda: render.gpu_clock(0), "0 MHz (en reposo)", "0 MHz (idle)"),
            (lambda: render.gpu_memory_clock(radeon, 1_258_000_000, rate=True),
             "2516 MHz (20.1 Gb/s efectivos)", "2516 MHz (20.1 Gb/s effective)"),
            (lambda: render.power_limit(65.0, 28.0),
             "65 W (ventana de 28.0 s)", "65 W (28.0 s window)"),
            (lambda: render.iommu(platform, chipset), "activa (34 grupos)", "active (34 groups)"),
            (lambda: render.iommu(one, chipset), "activa (1 grupo)", "active (1 group)"),
            (lambda: render.above_4g(platform),
             "activo (4 dispositivos lo usan)", "active (4 devices use it)"),
            (lambda: render.above_4g(one),
             "activo (1 dispositivo lo usa)", "active (1 device uses it)"),
            (lambda: render.board_chipset(chipset),
             "Intel 500 Series (en el encapsulado del procesador)",
             "Intel 500 Series (in the processor's package)"),
            (lambda: render.usb_speed(480.0),
             "Alta velocidad (480 Mb/s)", "High speed (480 Mb/s)"),
            (lambda: render.cpu_test_threads("all", 16),
             "Todos (16 hilos)", "All (16 threads)"),
            (lambda: render.cpu_test_length(300.0), "Estándar (5 min)", "Standard (5 min)"),
        )
        for written, spanish, english in cases:
            for language, wanted in (("es", spanish), ("en", english)):
                with self.subTest(language, wanted=wanted), i18n.speaking(language):
                    self.assertEqual(written(), wanted)

    def test_a_sata_disk_on_a_slower_port(self):
        """Its link now, and what the disk can do: only where it runs below."""
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        disk = next(d for d in snapshot.disks if d.transport == "sata")
        slow = dataclasses.replace(disk, sata_gbps=3.0, sata_max_gbps=6.0)
        disks = tuple(slow if d is disk else d for d in snapshot.disks)
        qt.app()
        with pantalla.Ventana(dataclasses.replace(snapshot, disks=disks)) as window:
            window.select_section("Almacenamiento")
            self.assertIn("SATA 3 Gb/s (el disco admite 6 Gb/s)",
                          pantalla.textos_de(window.storage_page))

    def test_a_narrow_sensor_cell_keeps_the_figure(self):
        """Without room for its note, the reading alone, never cut."""
        from silux.ui.sensortree import without_note

        self.assertEqual(without_note(render.gpu_clock(0)), "0 MHz")
        self.assertEqual(without_note("2516 MHz"), "2516 MHz")


if __name__ == "__main__":
    unittest.main()
