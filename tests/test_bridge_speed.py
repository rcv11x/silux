"""A bridge's speed is its wired port's, or none.

A bridge reports the speed of its fastest port, and a veth always says
10 Gb/s (br_get_link_ksettings, veth_get_link_ksettings): a Ryzen 9 3900X's
Docker bridges came out at 10 Gb/s (December 2026), its own bridge over the
Ethernet card at 1 Gb/s, which is true.
"""

import unittest

from tests.test_equipos import EQUIPOS, shared_snapshot


class TestBridgeSpeed(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.interfaces = {i.name: i for i in shared_snapshot(EQUIPOS / "ryzen9-3900x").network}

    def test_a_bridge_of_containers_has_none(self):
        for name in ("docker0", "br-16e622b4a40d"):
            with self.subTest(bridge=name):
                self.assertIsNone(self.interfaces[name].speed_mbps)

    def test_a_bridge_over_a_card_keeps_the_cards(self):
        self.assertEqual(self.interfaces["br0"].speed_mbps, 1000)
        self.assertEqual(self.interfaces["enp5s0"].speed_mbps, 1000)


if __name__ == "__main__":
    unittest.main()
