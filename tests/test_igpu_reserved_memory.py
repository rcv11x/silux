"""What an integrated GPU takes of the RAM, in Memory's heading.

A Hawk Point mini PC (December 2026): «32 GiB installed · 28.1 GiB usable»,
and 3 GiB of the difference is what its firmware reserves for the 780M,
which amdgpu publishes as the card's VRAM (mem_info_vram_total). Said when a
kernel source says it; an Intel's share isn't published, and nothing is
said.
"""

import unittest

from silux import render
from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def _heading(dump: str) -> str:
    qt.app()
    with pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
        window.select_section("Memoria")
        qt.app().processEvents()
        return window.stack.currentWidget().title.text()


class TestTheIntegratedGpusShare(unittest.TestCase):

    def test_an_amd_apus_is_said(self):
        snapshot = shared_snapshot(EQUIPOS / "ryzen7-8745hs")
        gpu = next(g for g in snapshot.gpus if g.integrated)
        reserved = render.size(gpu.memory.total_bytes)
        self.assertIn(_("mem.title.igpu").format(reserved=reserved), _heading("ryzen7-8745hs"))

    def test_an_intels_is_not(self):
        self.assertNotIn(_("mem.title.igpu").format(reserved="")[:12], _heading("i5-10400"))


if __name__ == "__main__":
    unittest.main()
