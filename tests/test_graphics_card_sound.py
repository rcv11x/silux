"""A dedicated card's sound, by the device link the kernel publishes.

An Arc A770 (December 2026) has its sound at 0b:00.0, behind its own switch
port, and its GPU at 0a:00.0: not another function of the GPU's device. The
Board page said it was «on the board», and Devices didn't say whose HDMI it
was. The kernel says it: the sound's folder has a `supplier:pci:0000:0a:00.0`
link. Intel's chipset sound links to the integrated GPU too (00:1f.3 to
00:02.0, for the display power its HDMI codec needs): that one is the
board's sound, and stays so.
"""

import unittest

from silux import render
from silux.i18n import _
from silux.model import Gpu, PciDevice
from tests.screens import section

ARC = "ryzen7-5800x-arc-a770"
INTEL_DESKTOP = "i5-10400"


def _row(dump: str, text: str) -> str:
    return next(line for line in section(dump, "Placa base").splitlines() if text in line)


class TestOnThePages(unittest.TestCase):

    def test_the_arc_s_sound_is_on_the_card(self):
        self.assertIn(f"| {_('board.pci.ongpu')} |", _row(ARC, "DG2 Audio Controller"))

    def test_devices_says_whose_hdmi_it_is(self):
        self.assertIn("| HDMI · Arc A770 |", section(ARC, "Dispositivos"))

    def test_an_intel_chipset_s_sound_stays_on_the_board(self):
        row = _row(INTEL_DESKTOP, "| Sonido |")
        self.assertIn(f"| {_('board.pci.onboard')} |", row)


class TestTheRule(unittest.TestCase):

    ARC_GPU = Gpu(index=0, name="Arc A770", vendor="Intel", integrated=False,
                  pci_slot="0000:0a:00.0")
    IGPU = Gpu(index=0, name="UHD Graphics 630", vendor="Intel", integrated=True,
               pci_slot="0000:00:02.0")

    def test_linked_to_a_dedicated_card(self):
        sound = PciDevice(slot="0000:0b:00.0", kind="audio", supplier="0000:0a:00.0")
        self.assertIs(render.sound_graphics(sound.slot, False, [self.ARC_GPU], [sound]),
                      self.ARC_GPU)

    def test_linked_to_the_integrated_one_is_not_its_sound(self):
        sound = PciDevice(slot="0000:00:1f.3", kind="audio", supplier="0000:00:02.0")
        self.assertIsNone(render.sound_graphics(sound.slot, False, [self.IGPU], [sound]))

    def test_without_a_link_as_before(self):
        sound = PciDevice(slot="0000:0b:00.0", kind="audio")
        self.assertIsNone(render.sound_graphics(sound.slot, False, [self.ARC_GPU], [sound]))


if __name__ == "__main__":
    unittest.main()
