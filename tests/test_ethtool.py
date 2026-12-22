"""What each end of a network cable offers, from the kernel's
`ETHTOOL_GLINKSETTINGS`: its answer, decoded, and of whom it is asked."""

import struct
import unittest
from unittest import mock

from silux import ethtool, sysroot
from silux.providers import network
from silux.providers.base import Draft
from silux.uevents import DeviceChanges
from tests.test_equipos import EQUIPOS
from tests.test_uevents import Clock, FakeEvents
from tools import volcar_equipo

# An RTL8125 (r8169) at 2.5 Gb/s with a router that does 2.5, and an I211
# (igb) with no cable, as Linux 7.3 answered them.
RTL8125 = bytes.fromhex("4c000000c4090000010000010000000400000000" + "00" * 28
                        + "ef62000000800000" + "00" * 8 + "ef62000000800000" + "00" * 8
                        + "7f60000000800000" + "00" * 8)
I211 = bytes.fromhex("4c000000ffffffffff0001010001030400000000" + "00" * 28
                     + "ef20000000000000" + "00" * 8 + "ef20000000000000" + "00" * 8 + "00" * 16)
MASKS = 48


def answer(reply=RTL8125, speed=None, partner=None, autoneg=True):
    """`reply` with another speed, or another mask of the other end."""
    data = bytearray(reply)
    if speed is not None:
        struct.pack_into("=I", data, 4, speed)
    if partner is not None:
        struct.pack_into("=4I", data, MASKS + 32, *partner)
    data[11] = autoneg
    return bytes(data)


class TestTheAnswer(unittest.TestCase):

    def test_a_card_and_a_router_at_the_same_speed(self):
        self.assertEqual(ethtool.decode(RTL8125), ethtool.LinkModes(2500, 2500, 2500, 2500, True))

    def test_a_router_that_does_less(self):
        # The same answer without the partner's 2500baseT (bit 47).
        modes = ethtool.decode(answer(speed=1000, partner=(0x607F, 0, 0, 0)))
        self.assertEqual((modes.supported_mbps, modes.partner_mbps), (2500, 1000))

    def test_no_word_from_the_other_end(self):
        self.assertIsNone(ethtool.decode(I211).partner_mbps)

    def test_a_speed_set_by_hand_explains_nothing(self):
        self.assertIsNone(ethtool.decode(answer(autoneg=False)))

    def test_a_mode_newer_than_the_table(self):
        # Bit 125 might be faster than all the others: no maximum is said.
        self.assertIsNone(ethtool.fastest((0x3F, 0, 0, 1 << 29)))
        self.assertEqual(ethtool.fastest((0x3F, 0, 0, 0)), 1000)

    def test_every_bit_of_linux_7_0_is_known_once(self):
        bits = [bit for group in ethtool.MODES.values() for bit in group]
        self.assertEqual(sorted(bits + list(ethtool._NOT_A_SPEED)), list(range(125)))

    def test_an_interface_that_is_not_there(self):
        self.assertIsNone(ethtool.link_modes("silux-none0"))


class TestWhoIsAsked(unittest.TestCase):
    """The provider, on the 5800X3D's dump: an RTL8125 with a cable and an
    I211 without."""

    def interfaces(self, modes, without_phydev=False, speed=None):
        asked = []
        real = sysroot.recorded

        def recorded(space, key, *args, **kwargs):
            if space != "ethtool":
                return real(space, key, *args, **kwargs)
            asked.append(key)
            return modes

        with volcar_equipo.mounted(EQUIPOS / "5800x3d") as root, \
                mock.patch.object(sysroot, "recorded", recorded):
            if without_phydev:
                (root / "sys/class/net/enp6s0/phydev").unlink()
            if speed:
                (root / "sys/class/net/enp6s0/speed").write_text(f"{speed}\n")
            draft = Draft()
            network.NetworkInterfaces().collect(draft)
        return {i.name: i for i in draft.network}, asked

    def test_only_a_card_with_its_cable_in(self):
        # Asked of a suspended card, the kernel wakes it; bridges and tunnels
        # have no cable.
        _found, asked = self.interfaces(ethtool.decode(RTL8125))
        self.assertEqual(asked, ["enp6s0"])

    def test_what_is_kept(self):
        found, _asked = self.interfaces(ethtool.decode(RTL8125))
        card = found["enp6s0"]
        self.assertEqual((card.card_max_mbps, card.offered_max_mbps, card.partner_max_mbps,
                          card.twisted_pair), (2500, 2500, 2500, True))
        self.assertIsNone(found["enp5s0"].card_max_mbps)

    def test_a_driver_that_cannot_say_all_of_the_other_end(self):
        """Faster than 1 Gb/s and without phylib, the other end's 2.5 Gb/s may
        be missing from what the driver says."""
        modes = ethtool.LinkModes(1000, 2500, 2500, 1000, True)
        for without_phydev, partner in ((False, 1000), (True, None)):
            with self.subTest(without_phydev=without_phydev):
                found, _asked = self.interfaces(modes, without_phydev, speed=1000)
                self.assertEqual(found["enp6s0"].card_max_mbps, 2500)
                self.assertEqual(found["enp6s0"].partner_max_mbps, partner)

    def test_an_other_end_slower_than_the_link(self):
        found, _asked = self.interfaces(ethtool.LinkModes(2500, 2500, 2500, 1000, True))
        self.assertIsNone(found["enp6s0"].partner_max_mbps)

    def test_an_answer_about_another_link(self):
        """The cable changed since it was asked: the dump's link is at 2.5."""
        found, _asked = self.interfaces(ethtool.LinkModes(1000, 2500, 2500, 1000, True))
        self.assertIsNone(found["enp6s0"].card_max_mbps)

    def test_asked_again_when_the_speed_changes(self):
        """And not on every sample: the cable now goes to a router at 1."""
        asked = []

        def recorded(space, key, *args, **kwargs):
            if space != "ethtool":
                return None
            asked.append(key)
            return ethtool.LinkModes(1000, 2500, 2500, 1000, True)

        with volcar_equipo.mounted(EQUIPOS / "5800x3d") as root, \
                mock.patch.object(sysroot, "recorded", recorded):
            changes = DeviceChanges(FakeEvents(), Clock())
            provider = network.NetworkInterfaces(changes)

            def partner():
                changes.update()
                draft = Draft()
                provider.collect(draft)
                return next(i.partner_max_mbps for i in draft.network if i.name == "enp6s0")

            self.assertEqual((partner(), partner(), len(asked)), (None, None, 1))
            (root / "sys/class/net/enp6s0/speed").write_text("1000\n")
            self.assertEqual((partner(), partner(), len(asked)), (1000, 1000, 2))

    def test_a_virtual_machines_card_has_no_modes(self):
        found, _asked = self.interfaces(ethtool.LinkModes(2500))
        self.assertIsNone(found["enp6s0"].card_max_mbps)


if __name__ == "__main__":
    unittest.main()
