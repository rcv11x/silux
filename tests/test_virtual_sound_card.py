"""A sound card made in software is said so, and isn't counted.

snd-aloop's «Loopback» showed as a card «on the board», one of five. Its
driver name in /proc/asound/cards says what it is.
"""

import unittest

from silux import render
from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheLoopback(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.snapshot = shared_snapshot(EQUIPOS / "7800x3d")

    def test_the_provider_knows_it(self):
        loopback, = [c for c in self.snapshot.sound_cards if c.kind == "virtual"]
        self.assertEqual(render.sound_card(loopback), "Loopback")
        self.assertEqual(sum(1 for c in self.snapshot.sound_cards if c.kind != "virtual"), 4)

    def test_on_the_page(self):
        qt.app()
        with pantalla.Ventana(self.snapshot) as window:
            self.assertTrue(window.select_section("Dispositivos"))
            page = window.devices_page
            rows = [[c.full_text() for c in row] for row in page.sound._cells]
            self.assertIn(["Loopback", _("dev.sound.where.virtual")], rows)
            self.assertIn(_("dev.sound.many").format(n=4), page.subtitle.text())


if __name__ == "__main__":
    unittest.main()
