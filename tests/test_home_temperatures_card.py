"""Home's Temperatures card, on every dump.

It repeated the processor's and the graphics card's temperatures, which
their own cards show just above (issue #1). On top now goes the part with
the least room to the first limit it declares (the hottest, when none
declares one); below, only what no other card shows.
"""

import unittest

from silux.i18n import _
from tests import qt
from tests.per_dump import per_dump
from tests.test_equipos import shared_snapshot


def _home(snapshot):
    from PySide6.QtWidgets import QApplication

    from silux.settings import Preferences
    from silux.ui.pages.home import HomePage
    from silux.ui.theme import palette_for

    qt.app()
    home = HomePage(palette_for(QApplication.instance(), "dark"), Preferences())
    home.apply(snapshot)
    return home


class TestEveryDump(unittest.TestCase):
    pass


def _check(self, folder):
    """Below, neither the processor nor the graphics card; on top, the least
    room; and no empty line."""
    snapshot = shared_snapshot(folder)
    home = _home(snapshot)
    self.addCleanup(home.deleteLater)
    card = home.temperaturas
    below = card.cifras.text()
    self.assertNotIn(_("home.temp.cpu"), below)
    self.assertNotIn(_("home.temp.gpu"), below)
    self.assertNotIn(_("home.temp.gpu.shared"), below)
    self.assertEqual(card.cifras.isVisibleTo(home), bool(below))
    readings = home._temperature_readings(snapshot)
    if not readings:
        return
    with_room = [r for r in readings if r[4] is not None]
    if with_room:
        least = min(r[4][0] for r in with_room)
        top = next(r for r in readings if r[0] == home._titular_de_temperaturas)
        self.assertIsNotNone(top[4], top)
        self.assertEqual(top[4][0], least)
    else:
        self.assertEqual(next(r[2] for r in readings if r[0] == home._titular_de_temperaturas),
                         max(r[2] for r in readings))


per_dump(TestEveryDump, "temperatures_card", _check)


if __name__ == "__main__":
    unittest.main()
