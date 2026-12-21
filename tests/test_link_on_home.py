"""Home names a card by the link it reaches, like the Graphics header.

An idle card drops its link to save power: a laptop's RTX 4050 read
«PCIe 1.0 × 8» on Home, like a fault, while its Graphics header said
«PCIe 4.0 × 8».

Fewer lanes at full speed aren't idle, though: an RX 570 trained at × 4 of
the × 16 both ends allow said «PCIe 3.0 × 16» in both headers. That link is
the one named, and the maximum goes to the tooltip.
"""

import unittest

from silux import render
from tests.test_equipos import EQUIPOS, foto, shared_snapshot, volcados


class TestTheSameLinkEverywhere(unittest.TestCase):

    def test_the_maximum_when_the_link_is_down(self):
        gpu = next(g for g in shared_snapshot(EQUIPOS / "i5-12450h").gpus if g.vendor == "NVIDIA")
        self.assertTrue(gpu.link.downgraded)
        self.assertEqual(render.gpu_link(gpu), "PCIe 4.0 × 8")
        self.assertIsNone(render.gpu_link_tip(gpu))

    def test_fewer_lanes_at_full_speed_are_named(self):
        gpu = shared_snapshot(EQUIPOS / "ryzen3-3100").gpus[0]
        self.assertTrue(gpu.link.fewer_lanes_at_full_speed)
        self.assertEqual(render.gpu_link(gpu), "PCIe 3.0 × 4")
        self.assertIn("PCIe 3.0 × 16", render.gpu_link_tip(gpu))

    def test_the_maximum_is_on_hover_in_both_headers(self):
        from tests import pantalla, qt
        from silux.ui.pages.graphics import GpuSection
        qt.app()
        f = shared_snapshot(EQUIPOS / "ryzen3-3100")
        with pantalla.Ventana(f) as ventana:
            ventana.select_section("Gráficos")
            section = ventana.stack.currentWidget().findChildren(GpuSection)[0]
            self.assertIn("PCIe 3.0 × 4", section.subtitle.text())
            self.assertIn("PCIe 3.0 × 16", section.subtitle.toolTip())
            ventana.select_section("Inicio")
            detail = ventana.stack.currentWidget().gpu.detalle
            self.assertIn("PCIe 3.0 × 4", detail.text())
            self.assertIn("PCIe 3.0 × 16", detail.toolTip())

    def test_home_and_the_header_agree_on_every_dump(self):
        from tests import pantalla, qt
        from silux.ui.pages.graphics import GpuSection
        qt.app()
        for carpeta in volcados():
            f = shared_snapshot(carpeta)
            with self.subTest(equipo=carpeta.name), pantalla.Ventana(f) as ventana:
                ventana.select_section("Gráficos")
                cabeceras = [s.subtitle.text() for s in
                             ventana.stack.currentWidget().findChildren(GpuSection)]
                ventana.select_section("Inicio")
                inicio = "\n".join(pantalla.textos_de(ventana.stack.currentWidget()))
                for gpu, cabecera in zip(f.gpus, cabeceras):
                    # An integrated GPU has no link: its header's whole line
                    # says where it is (the author's review of the headers).
                    if gpu.built_in:
                        from silux.ui.pages.graphics import _processor_of_integrated
                        place = render.integrated_place(gpu, _processor_of_integrated(f))
                        self.assertTrue(cabecera.startswith(place), cabecera)
                        continue
                    enlace = render.gpu_link(gpu)
                    if enlace != render.DASH:
                        self.assertIn(enlace, cabecera)
                        if gpu.link.downgraded and not gpu.link.fewer_lanes_at_full_speed:
                            self.assertNotIn(render.pcie_link(gpu.link) + " ·", inicio)


if __name__ == "__main__":
    unittest.main()
