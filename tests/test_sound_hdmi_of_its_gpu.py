"""Each graphics card's HDMI sound says which card it is (A3).

Devices → Sound named every sound card with only HDMI codecs «HDMI de la
gráfica · en la gráfica»: with two graphics cards, a Ryzen 7 8700G's 780M and
a dedicated one, the two rows were the same, and the integrated one's isn't on
a graphics card apart. Now its name is the card's, as Graphics gives it, and
where it is comes from the same rule as Board's: on the graphics card, or in
the processor.
"""

import unittest

from silux import render
from silux.i18n import _
from silux.model import Gpu, SoundCard
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot


def _rows(dump):
    """The Sound table's rows of a dump's Devices, as its reference shows them."""
    devices = section(dump, "Dispositivos")
    table = devices.split("### Sonido", 1)[1].split("###", 1)[0]
    return [line for line in table.splitlines() if line.startswith("| ") and "---" not in line][1:]


def _row(gpu):
    where = render.built_in(gpu.built_in) if gpu.built_in else _("board.pci.ongpu")
    return f"| {_('sound.hdmi.of').format(gpu=render.gpu_name(gpu))} | {where} |"


class TestOnDevices(unittest.TestCase):

    def test_two_graphics_cards_two_names(self):
        # The 8700G's 780M and its dedicated card, each with its HDMI sound.
        gpus = shared_snapshot(EQUIPOS / "ryzen7-8700g").gpus
        self.assertEqual(len(gpus), 2)
        rows = _rows("ryzen7-8700g")
        for gpu in gpus:
            with self.subTest(gpu=render.gpu_name(gpu)):
                self.assertIn(_row(gpu), rows)
        self.assertFalse(any(_("sound.hdmi") in row for row in rows))

    def test_haswell_s_is_the_processor_s(self):
        # At 00:03.0, apart from its GPU at 00:02.0: Board's rule.
        gpu, = shared_snapshot(EQUIPOS / "i5-4570").gpus
        self.assertIn(_row(gpu), _rows("i5-4570"))


class TestTheRule(unittest.TestCase):

    DEDICATED = Gpu(pci_slot="0000:03:00.0", integrated=False)
    INTEGRATED = Gpu(pci_slot="0000:00:02.0", integrated=True, vendor_id=0x8086)

    def test_another_function_of_the_card_s_device(self):
        gpus = (self.INTEGRATED, self.DEDICATED)
        self.assertIs(render.sound_graphics("0000:03:00.1", True, gpus), self.DEDICATED)

    def test_hdmi_apart_from_any_card_is_the_integrated_s(self):
        gpus = (self.DEDICATED, self.INTEGRATED)
        self.assertIs(render.sound_graphics("0000:00:03.0", True, gpus), self.INTEGRATED)
        # Without an integrated one, nobody's.
        self.assertIsNone(render.sound_graphics("0000:00:03.0", True, (self.DEDICATED,)))

    def test_without_its_card_it_says_what_it_said(self):
        self.assertEqual(render.sound_card(SoundCard(kind="hdmi")), _("sound.hdmi"))


if __name__ == "__main__":
    unittest.main()
