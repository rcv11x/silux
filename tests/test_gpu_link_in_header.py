"""The Graphics header names a card by the link it reaches; Home names none.

An idle card drops its link to save power: a laptop's RTX 4050 read
«PCIe 1.0 × 8» on Home, like a fault, while its Graphics header said
«PCIe 4.0 × 8».

Fewer lanes at full speed aren't idle, though: an RX 570 trained at × 4 of
the × 16 both ends allow said «PCIe 3.0 × 16» in its header. That link is
the one named, and the maximum goes to the tooltip.

That same card at rest, at PCIe 1.0 × 4, went back to «PCIe 3.0 × 16», and
its note said that at idle it was normal and that the link rises under load.
The speed does; its lanes never had.
"""

import dataclasses
import unittest

from silux import render
from silux.i18n import _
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

    def _rx570_at_rest(self):
        """The RX 570 at × 4 as a report of the same machine had it at idle:
        its link at 2.5 GT/s."""
        gpu = shared_snapshot(EQUIPOS / "ryzen3-3100").gpus[0]
        return dataclasses.replace(gpu, link=dataclasses.replace(gpu.link, current_speed_gts=2.5))

    def test_fewer_lanes_at_rest_promise_none(self):
        gpu = self._rx570_at_rest()
        self.assertEqual(render.pcie_link(gpu.link), "PCIe 1.0 × 4")
        self.assertEqual(render.gpu_link(gpu), "PCIe 3.0")
        self.assertEqual(render.gpu_link_tip(gpu), render.pcie_note(gpu.link))
        self.assertEqual(render.pcie_note(gpu.link), _("pcie.now.both").format(
            actual="PCIe 1.0 × 4", max="PCIe 3.0 × 16", lanes=4))

    def test_a_link_with_all_its_lanes_at_rest_keeps_them(self):
        # The card says × 16 and its port × 8: eight are all it has, and
        # they are there at idle too.
        gpu = next(g for g in shared_snapshot(EQUIPOS / "ryzen5-4600h").gpus if g.vendor == "NVIDIA")
        self.assertEqual(render.pcie_link(gpu.link), "PCIe 1.0 × 8")
        self.assertEqual(render.gpu_link(gpu), "PCIe 3.0 × 8")
        self.assertIsNone(render.gpu_link_tip(gpu))

    def test_only_the_speed_down_is_still_what_idle_does(self):
        gpu = next(g for g in shared_snapshot(EQUIPOS / "i5-12450h").gpus if g.vendor == "NVIDIA")
        self.assertEqual(render.pcie_note(gpu.link), _("pcie.now").format(
            actual=render.pcie_link(gpu.link), max="PCIe 4.0 × 8"))

    def test_the_maximum_is_on_hover_in_the_header(self):
        from tests import pantalla, qt
        from silux.ui.pages.graphics import GpuSection
        qt.app()
        f = shared_snapshot(EQUIPOS / "ryzen3-3100")
        with pantalla.Ventana(f) as ventana:
            ventana.select_section("Gráficos")
            section = ventana.stack.currentWidget().findChildren(GpuSection)[0]
            self.assertIn("PCIe 3.0 × 4", section.subtitle.text())
            self.assertIn("PCIe 3.0 × 16", section.subtitle.toolTip())

    def test_the_header_says_it_and_home_does_not_on_every_dump(self):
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
                self.assertNotIn("PCIe", "\n".join(
                    pantalla.textos_de(ventana.stack.currentWidget())))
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
                            self.assertNotIn(render.pcie_link(gpu.link), cabecera)


if __name__ == "__main__":
    unittest.main()
