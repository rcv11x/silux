"""Graphics' header line: a whole line for every kind of GPU.

An integrated GPU's said «en el procesador» alone, which read like a cut
sentence. Now it says where it is and what it has, as a dedicated card's
does: «Integrada en el Core i5-10400 · 23 unidades de ejecución · usa la
RAM del sistema», only with what is read. A dedicated card's memory is «6
GiB», not «6.0 GiB», with its type when it is read.

The cases:
- an Intel iGPU (i5-10400) and an AMD APU (athlon-3000g, ryzen7-8700g);
- the Steam Deck's (custom-apu-0405);
- an integrated GPU beside a dedicated one (i5-12450h, ryzen7-8700g):
  «principal» on the one that draws, and the dedicated one's memory;
- a chipset's (celeron-560's GM965): where it is, and nothing said of its
  memory, which an RS780's sideport could have had;
- a processor whose name isn't known: «Integrada en el procesador»;
- a virtual machine's emulated card (qemu-kvm): no integrated line.
"""

import unittest

from silux import render
from silux.i18n import _
from silux.ui.pages.graphics import _processor_of_integrated
from tests.test_equipos import EQUIPOS, shared_snapshot


def _lines(dump: str) -> dict:
    snapshot = shared_snapshot(EQUIPOS / dump)
    several = len(snapshot.gpus) > 1
    processor = _processor_of_integrated(snapshot)
    return {render.gpu_name(g): render.gpu_header_line(g, several, processor)
            for g in snapshot.gpus}


def _integrated(processor: str, units: str, primary: bool = False) -> str:
    parts = [_("gpu.header.in").format(processor=processor), units,
             _("gpu.header.system_ram")]
    if primary:
        parts.append(_("gpu.chip.primary"))
    return " · ".join(parts)


class TestTheHeaderLine(unittest.TestCase):

    def test_an_intel_igpu(self):
        self.assertEqual(_lines("i5-10400")["UHD Graphics 630"],
                         _integrated("Core i5-10400", f"23 {_('gpu.units.eu')}"))

    def test_an_amd_apu(self):
        self.assertEqual(_lines("athlon-3000g")["AMD Radeon Vega 3 Graphics"],
                         _integrated("Athlon 3000G", f"3 {_('gpu.units.cu')}"))

    def test_the_steam_deck(self):
        self.assertEqual(_lines("custom-apu-0405")["AMD Custom GPU 0405"],
                         _integrated("Custom APU 0405", f"8 {_('gpu.units.cu')}"))

    def test_beside_a_dedicated_card(self):
        lines = _lines("i5-12450h")
        self.assertEqual(lines["UHD Graphics"],
                         _integrated("Core i5-12450H", f"48 {_('gpu.units.eu')}", primary=True))
        # 6 GiB less a little: the tenth is a zero, not written.
        self.assertEqual(lines["NVIDIA GeForce RTX 4050 Laptop GPU"], "Lenovo · 6 GiB · PCIe 4.0 × 8")
        lines = _lines("ryzen7-8700g")
        self.assertEqual(lines["AMD Radeon RX 6600"], "Gigabyte · 8 GiB GDDR6 · PCIe 4.0 × 8 · "
                         + _("gpu.chip.primary"))

    def test_a_chipsets(self):
        self.assertEqual(_lines("celeron-560")["Mobile GM965/GL960 Integrated Graphics"],
                         _("gpu.header.in.chipset"))

    def test_an_unnamed_processor(self):
        gpu = shared_snapshot(EQUIPOS / "i5-10400").gpus[0]
        self.assertTrue(render.gpu_header_line(gpu).startswith(_("gpu.header.in.cpu") + " · "))

    def test_a_virtual_machines_card(self):
        line = _lines("qemu-kvm")["QEMU Standard VGA"]
        self.assertNotIn(_("gpu.header.system_ram"), line)
        self.assertNotIn(_("gpu.header.in.cpu"), line)

    def test_a_figure_with_its_tenth(self):
        self.assertEqual(render.size_rounded(6 * 1024**3 - 50 * 1024**2), "6 GiB")
        self.assertEqual(render.size_rounded(int(15.9 * 1024**3)), "15.9 GiB")


if __name__ == "__main__":
    unittest.main()
