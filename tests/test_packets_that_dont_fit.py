"""Packets that can't be the wire's aren't shown as a figure.

A USB Wi-Fi with rtl8192eu read «2.0 GB received in 31 074 packets»: 64 kB
a packet, with an MTU of 1500. Its driver counts aggregated frames, or
miscounts; the page says so instead of a count nobody can trust.
"""

import dataclasses
import unittest

from silux import render
from silux.i18n import _
from silux.model import FRAME_OVERHEAD, NetworkInterface, NetworkTraffic
from silux.ui.pages.network import TRAFFIC_HEADERS
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, foto, shared_snapshot, volcados
from tests.test_interface_language import visible_texts


class TestTheRule(unittest.TestCase):

    def test_up_to_a_full_frame_fits(self):
        full = 1500 + FRAME_OVERHEAD
        card = NetworkInterface(name="eth0", kind="ethernet", mtu=1500,
                                traffic=NetworkTraffic(rx_bytes=10 * full, rx_packets=10))
        self.assertTrue(card.received_packets_fit)
        card = dataclasses.replace(card, traffic=NetworkTraffic(rx_bytes=10 * full + 1,
                                                                rx_packets=10))
        self.assertFalse(card.received_packets_fit)
        # The kernel's own aggregated packets cross a bridge or a veth as one.
        bridge = dataclasses.replace(card, kind="puente")
        self.assertTrue(bridge.received_packets_fit)


class TestOnTheNetworkPage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def _read(self, snapshot):
        """The page's visible texts, and each traffic row's packets cell by
        interface: its text and its tooltip."""
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Red")
            for _turn in range(3):
                self.app.processEvents()
            page = window.stack.currentWidget()
            column = TRAFFIC_HEADERS.index("net.col.packets")
            cells = {}
            for table in (page.traffic, page.virtual_traffic):
                for row in table._cells[:table._rows]:
                    cells[row[0].full_text()] = (row[column].full_text(),
                                                 row[column].explanation())
            return visible_texts(page), cells

    def test_in_every_dump(self):
        for folder in volcados():
            snapshot = shared_snapshot(folder)
            texts, cells = self._read(snapshot)
            for interface in snapshot.network:
                why = render.packets_misfit(interface)
                with self.subTest(folder.name, interface=interface.name):
                    if why is None or interface.name not in cells:
                        continue
                    # «—», and why in its tooltip (interfaz 1.6): not a word
                    # where a figure goes, nor a count nobody can trust.
                    self.assertEqual(cells[interface.name], (render.DASH, why))
                    count = render.thousands(interface.traffic.rx_packets
                                             + interface.traffic.tx_packets)
                    self.assertNotIn(count, texts)

    def test_its_case(self):
        snapshot = shared_snapshot(EQUIPOS / "celeron-g3900")
        wifi = next(i for i in snapshot.network if i.driver == "rtl8192eu")
        self.assertFalse(wifi.received_packets_fit)
        texts, cells = self._read(snapshot)
        self.assertIn(_("net.packets.misfit"), texts)
        self.assertEqual(cells[wifi.name], (render.DASH, render.packets_misfit(wifi)))
        self.assertNotIn(_("net.packets2").format(n=render.thousands(wifi.traffic.rx_packets)),
                         texts)
        self.assertIn("rtl8192eu", render.packets_misfit(wifi))
        # Its Ethernet, without a cable, has nothing that doesn't add up.
        ethernet = next(i for i in snapshot.network if i.driver == "r8169")
        self.assertIsNone(render.packets_misfit(ethernet))


if __name__ == "__main__":
    unittest.main()
