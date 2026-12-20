"""What only says a datum can't be read goes to its «—»'s tooltip (1.6, 1.8b).

The FX-8150's CPU page had five notices, all of them saying that something
can't be read on this machine: its base clock, its reference clock (BCLK),
its turbo, its power (no RAPL) and its voltage (a format Silux doesn't read
yet). None asks for anything. Now each datum shows «—» with its why in the
tooltip, and one folded grey line sums them up: «5 datos de este procesador
no se pueden leer en este equipo». The big power figure hides, as before: a
big figure with a dash looked broken; the line names it. Notices that ask
for something (permissions, a kernel to update) stay notices.

The cases: the FX-8150 (five, HARDWARE and DATABASE); a base set by hand
(a Ryzen 3 3100: one note, two rows, «2 datos», and AMD's maximum shown);
a machine with none (the
5800X3D: no line). Elsewhere: a permission note stays a notice with its
padlock (`test_estructura_de_cpu`, athlon-3000g); a processor missing from
the table stays a notice, as it asks for the report (celeron-560's
reference); dashes only with their why (`test_absent_rows`, every dump).
"""

import unittest

from silux import render
from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

TOLD = {"cpu.clocks.base_hz": "cpu.clock.base", "cpu.clocks.bus_hz": "cpu.clock.bus",
        "cpu.clocks.max_hz": "cpu.clock.maxkernel"}


class TestOnTheFx8150(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        qt.app()
        cls.snapshot = shared_snapshot(EQUIPOS / "fx-8150")
        cls.notes = {n.path: n for n in cls.snapshot.notes_for("cpu")}

    def _page(self, window):
        window.select_section("CPU")
        qt.app().processEvents()
        return window.cpu_page

    def test_no_notice_says_it(self):
        from silux.ui.widgets import Notice
        with pantalla.Ventana(self.snapshot) as window:
            page = self._page(window)
            shown = [n for n in page.findChildren(Notice) if n.isVisibleTo(page)]
            texts = " ".join(pantalla.textos_de(page))
            self.assertEqual([n for n in shown
                              if any(note.message in " ".join(pantalla.textos_de(n))
                                     for note in self.notes.values())], [])
            self.assertIn(render.counted("cpu.unread", 5), texts)

    def test_each_datum_shows_a_dash_with_its_why(self):
        with pantalla.Ventana(self.snapshot) as window:
            page = self._page(window)
            section = next(iter(page._sections.values()))
            for path, key in TOLD.items():
                with self.subTest(path=path):
                    value = section.clocks.value_label(_(key))
                    self.assertTrue(value.isVisibleTo(page))
                    self.assertEqual(value.full_text(), render.DASH)
                    self.assertIn(self.notes[path].message, value.toolTip())
            voltage = section.processor.value_label(_("cpu.field.voltage"))
            self.assertEqual(voltage.full_text(), render.DASH)
            self.assertIn(self.notes["cpu.voltage_v"].message, voltage.toolTip())
            # The big figure hides, as before: one with a dash looked broken
            # (the author's decision). The folded line still says why.
            self.assertFalse(page.live.tile_power.isVisibleTo(page))
            self.assertIn(f"{_('gpu.tile.power')}: {self.notes['cpu.power'].message}",
                          " ".join(pantalla.textos_de(page)))


class TestElsewhere(unittest.TestCase):

    def test_it_counts_rows_not_notes(self):
        # A base set by hand (a Ryzen 3 3100) empties the kernel's maximum
        # and minimum: one note, two rows at «—», «2 datos». The silicon's
        # maximum is AMD's, said so, as on an FX-8150.
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "ryzen3-3100")
        with pantalla.Ventana(snapshot) as window:
            window.select_section("CPU")
            qt.app().processEvents()
            page = window.cpu_page
            texts = " ".join(pantalla.textos_de(page))
            self.assertIn(render.counted("cpu.unread", 2), texts)
            self.assertIn(render.enumeration([_("cpu.clock.maxkernel"), _("cpu.clock.min")]),
                          texts)
            section = next(iter(page._sections.values()))
            self.assertEqual(section.clocks.value_label(_("cpu.clock.maxsilicon")).full_text(),
                             render.silicon_ceiling(snapshot.cpu.types[0])[0])
            self.assertIn("3.90", section.clocks.value_label(_("cpu.clock.maxsilicon")).full_text())

    def test_a_machine_with_none_has_no_line(self):
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        with pantalla.Ventana(snapshot) as window:
            window.select_section("CPU")
            qt.app().processEvents()
            self.assertNotIn(_("cpu.unread").split("{n}")[-1].strip(),
                             " ".join(pantalla.textos_de(window.cpu_page)))


if __name__ == "__main__":
    unittest.main()
