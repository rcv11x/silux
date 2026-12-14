"""A board's sound with no codec says so.

The kernel said «snd_hda_intel 0000:08:00.4: no codecs found!» on an ASRock
B550M-HDV: the board's audio controller with nothing behind it, no output
and no input. Devices listed it as «HD-Audio Generic», ALSA's name, as if
it played. A graphics card's HDMI controller without a codec («HDA ATI
HDMI», «HDA NVidia») can't be told from the board's, and keeps its name.
"""

import unittest
from unittest import mock

from silux import render
from silux.i18n import _
from silux.providers import hdaudio
from silux.providers.devices import ConnectedDevices
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def _devices(dump: str) -> str:
    from silux.ui import full_report

    qt.app()
    return full_report.build(shared_snapshot(EQUIPOS / dump), sections=["dispositivos"])


class TestTheBoardsSound(unittest.TestCase):

    def test_the_b550m(self):
        text = _devices("ryzen7-5700x")
        self.assertIn(f"| {_('sound.board.nocodec')} | {_('dev.sound.where.board')} |", text)
        self.assertNotIn("HD-Audio Generic", text)
        cards = [c for c in shared_snapshot(EQUIPOS / "ryzen7-5700x").sound_cards
                 if c.kind != "virtual"]
        self.assertEqual(len(cards), 3)

    def test_a_laptop_whose_sound_goes_another_way(self):
        self.assertIn(f"| {_('sound.board.nocodec')} |", _devices("ryzen-ai9-hx370"))

    def test_the_words(self):
        self.assertEqual(_("sound.board.nocodec"), "Placa base · sin códec")


class TestTheRule(unittest.TestCase):

    def _cards(self, name: str):
        text = (f" 1 [Generic        ]: HDA-Intel - {name}\n"
                f"                      {name} at 0xfca00000 irq 65\n")
        # No codecs: not those of whoever runs the suite. They come from
        # sysfs since the codecs are no longer opened (`hdaudio`).
        with mock.patch.object(hdaudio, "of_card", return_value=[]):
            return ConnectedDevices._read_sound(text)

    def test_a_generic_controller(self):
        card, = self._cards("HD-Audio Generic")
        self.assertEqual((card.kind, card.no_codec), ("board", True))
        self.assertEqual(render.sound_card(card), _("sound.board.nocodec"))

    def test_a_graphics_cards_keeps_its_name(self):
        for name in ("HDA ATI HDMI", "HDA NVidia", "HDA Intel HDMI"):
            with self.subTest(name=name):
                card, = self._cards(name)
                self.assertEqual((card.kind, card.no_codec), ("other", False))
                self.assertEqual(render.sound_card(card), name)


if __name__ == "__main__":
    unittest.main()
