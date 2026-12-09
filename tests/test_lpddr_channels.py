"""An LPDDR's channels say how wide they are.

An LG gram's memory read «8 channels · 8 modules» (December 2026). True of
its LPDDR4X, eight channels of 16 bits (JESD209-4), but whoever reads «8
channels» as a desktop's understands four times the bus: a DDR channel is
64 bits. With SMBIOS's data width, an LPDDR's channels say theirs.
"""

import dataclasses
import unittest

from silux import render
from silux.i18n import _
from silux.model import MemoryModule
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

# The LG gram's eight devices, as its report gave them (SMBIOS, with
# permissions): its dump has no SMBIOS, which the helper reads.
LPDDR = tuple(MemoryModule(locator=f"Controller {c} Channel {letter}", populated=True,
                           size_bytes=2 << 30, type="LPDDR4", form_factor=0x0B,
                           speed_mts=4267, configured_mts=4266, rank=2,
                           manufacturer="SK Hynix", part_number="H54G56CYRBX247N",
                           voltage_configured_mv=600)
              for c in (0, 1) for letter in "ABCD")
WIDE = tuple(dataclasses.replace(m, data_width=16) for m in LPDDR)


def memory_page_texts(modules) -> list[str]:
    """The LG gram's Memory page with these modules."""
    snapshot = dataclasses.replace(shared_snapshot(EQUIPOS / "i5-1340p"), modules=modules)
    qt.app()
    with pantalla.Ventana(snapshot) as window:
        window.select_section("Memoria")
        qt.app().processEvents()
        return pantalla.textos_de(window.stack.currentWidget())


class TestTheirWidth(unittest.TestCase):

    def test_with_the_data_width_it_is_said(self):
        label = render.memory_channel_label(WIDE)
        self.assertIn(_("mem.chan.n.width").format(n=8, bits=16), label)

    def test_without_it_only_how_many(self):
        label = render.memory_channel_label(LPDDR)
        self.assertIn(_("mem.chan.n").format(n=8), label)
        self.assertNotIn(_("mem.chan.n.width").format(n=8, bits=16), label)

    def test_on_the_page(self):
        texts = "\n".join(memory_page_texts(WIDE))
        self.assertIn(_("mem.chan.n.width").format(n=8, bits=16), texts)

    def test_a_dimms_channels_are_named_as_ever(self):
        dimms = tuple(MemoryModule(locator=f"Channel{letter}-DIMM0", populated=True,
                                   configured_mts=3200, type="DDR4", data_width=64)
                      for letter in "AB")
        self.assertEqual(render.memory_channel_label(dimms).split(" · ")[0],
                         _(render.CHANNEL_NAMES[2]))


if __name__ == "__main__":
    unittest.main()
