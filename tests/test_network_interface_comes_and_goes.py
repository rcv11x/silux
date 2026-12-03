"""An interface plugged in and pulled out with Red open (a USB adapter).

The cards are rebuilt when the interfaces change. Each card's grid and foot
were kept in lists of their own that the rebuild didn't empty: the gone
interface's stayed, deleted. Nothing broke, as they were only looked up for
the interfaces there, but the same lists broke Almacenamiento.
"""

import dataclasses
import unittest

from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def later(snapshot, seconds: float):
    return dataclasses.replace(snapshot,
                               monotonic_ns=snapshot.monotonic_ns + int(seconds * 1e9))


class TestAnInterfaceThatComesAndGoes(unittest.TestCase):

    def setUp(self):
        qt.app()
        self.without = shared_snapshot(EQUIPOS / "i5-10400")
        main = next(i for i in self.without.network if i.default_route)
        self.main = main.name
        adapter = dataclasses.replace(main, name="enx00e04c680001", ipv4=None,
                                      default_route=False, gateway=None)
        self.with_it = dataclasses.replace(self.without,
                                           network=(*self.without.network, adapter))

    def test_plugged_in_and_out(self):
        with pantalla.Ventana(self.without) as window:
            window.select_section("Red")
            # Between samples the window's loop runs, and what was let go is
            # deleted then.
            for second, snapshot in enumerate((self.with_it, self.without, self.without)):
                window._on_sample(later(snapshot, second + 1.0))
                qt.flush_deletes()
            page = window.network_page
            self.assertIsNone(page.card("enx00e04c680001"))
            self.assertIsNotNone(page.card(self.main))


if __name__ == "__main__":
    unittest.main()
