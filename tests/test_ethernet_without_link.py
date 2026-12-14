"""An Ethernet card with no link has no link speed.

A Dell Inspiron 1525's Marvell 88E8040 (sky2), with no cable, read
«Velocidad del enlace: 65.535 Gb/s»: its `speed` says 65535 while
`carrier` is 0, the «unknown» of a 16-bit field taken for a figure.
Without a carrier there is no link to have a speed.
"""

import unittest

from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "core2-t5550"


class TestTheCardWithoutACable(unittest.TestCase):

    def test_it_has_no_speed(self):
        card = next(n for n in shared_snapshot(EQUIPOS / DUMP).network if n.name == "enp9s0")
        self.assertFalse(card.carrier)
        self.assertIsNone(card.speed_mbps)

    def test_the_page_says_none(self):
        card = section(DUMP, "Red").split("### enp9s0", 1)[1].split("###", 1)[0]
        self.assertNotIn("65.535", card)
        self.assertNotIn(_("net.field.speed"), card)


if __name__ == "__main__":
    unittest.main()
