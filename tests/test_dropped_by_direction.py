"""The packets dropped when sending aren't said under the download.

«Bajada: 0 B/s (22 paquetes descartados)» on a machine whose /proc/net/dev
had none received and 22 sent: the tile added up both.
"""

import dataclasses
import unittest

from silux import render
from silux.i18n import _
from silux.model import NetworkTraffic
from silux.settings import Preferences
from silux.ui import theme
from silux.ui.pages.network import NetworkPage
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def lost(n: int) -> str:
    return _("net.lost").format(n=render.thousands(n))


class TestEachInItsPlace(unittest.TestCase):
    def test_dropped_and_damaged_by_direction(self):
        traffic = NetworkTraffic(rx_dropped=2500, tx_dropped=6, rx_errors=3)
        self.assertEqual(render.packet_problems(traffic, received=True),
                         f"{lost(2500)} · {_('net.errors').format(n='3')}")
        self.assertEqual(render.packet_problems(traffic, received=False), lost(6))
        sent = NetworkTraffic(tx_dropped=22)
        self.assertEqual(render.packet_problems(sent, received=True), _("net.nolost"))
        self.assertEqual(render.packet_problems(sent, received=False), lost(22))

    def test_on_the_page(self):
        # This laptop's Wi-Fi: none received and 19 sent.
        snapshot = shared_snapshot(EQUIPOS / "i5-8350u")
        page = NetworkPage(theme.palette_for(qt.app(), "dark"), Preferences().normalized())
        page.apply(snapshot)
        self.assertEqual(page.tile_down.detail.text(), _("net.nolost"))
        self.assertEqual(page.tile_up.detail.text(), lost(19))
        self.assertEqual(page.tile_down.toolTip(), "")
        # Of sending: no «protocol nothing listens to», which is receiving.
        self.assertEqual(page.tile_up.toolTip(), _("net.tip.dropped.sent"))
        # And back to none: nothing of the sample before stays.
        clean = tuple(dataclasses.replace(i, traffic=dataclasses.replace(i.traffic, tx_dropped=0))
                      for i in snapshot.network)
        page.apply(dataclasses.replace(snapshot, network=clean))
        self.assertEqual(page.tile_up.detail.text(), _("net.nolost"))
        self.assertEqual(page.tile_up.toolTip(), "")


if __name__ == "__main__":
    unittest.main()
