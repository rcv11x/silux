"""The integrated graphics' HDMI audio is the processor's, wherever it sits.

A Core i5-4570 (December 2026): Board listed «Xeon E3-1200 v3/4th Gen Core
Processor HD Audio Controller · on the board», while Devices said of the
same card «the graphics card's HDMI · on the graphics card». Haswell puts it
at 00:03.0, apart from its GPU at 00:02.0, so it didn't share the GPU's
device. Its codecs say what it is: all of them HDMI, as Devices reads them.
"""

import unittest

from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "i5-4570"


class TestTheIntegratedHdmiAudio(unittest.TestCase):

    def test_board_puts_it_in_the_processor(self):
        board = section(DUMP, "Placa base")
        row = next(line for line in board.splitlines() if "HD Audio Controller" in line)
        self.assertIn(_("board.pci.oncpu"), row)
        self.assertNotIn(_("board.pci.onboard"), row)

    def test_the_board_s_own_sound_stays_on_the_board(self):
        audio = [d for d in shared_snapshot(EQUIPOS / DUMP).pci_devices if d.kind == "audio"]
        self.assertEqual({d.slot: d.hdmi_audio for d in audio},
                         {"0000:00:03.0": True, "0000:00:1b.0": False})


if __name__ == "__main__":
    unittest.main()
