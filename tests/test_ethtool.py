"""The fastest a wired card can go: the kernel's `ETHTOOL_GLINKSETTINGS`
decoded, which cards are asked (never a sleeping one: the kernel would wake
it), and where it is said."""

import dataclasses
import json
import struct
import unittest
from unittest import mock

from silux import cli, ethtool, report, sysroot
from silux.i18n import _
from silux.providers import network
from silux.providers.base import Draft
from silux.uevents import DeviceChanges
from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_uevents import Clock, FakeEvents
from tools import volcar_equipo

# An RTL8125 (r8169) linked at 2.5 Gb/s and an I211 (igb) with no cable, as
# Linux 7.3 answered them.
RTL8125 = bytes.fromhex("4c000000c4090000010000010000000400000000" + "00" * 28
                        + "ef62000000800000" + "00" * 8 + "ef62000000800000" + "00" * 8
                        + "7f60000000800000" + "00" * 8)
I211 = bytes.fromhex("4c000000ffffffffff0001010001030400000000" + "00" * 28
                     + "ef20000000000000" + "00" * 8 + "ef20000000000000" + "00" * 8 + "00" * 16)
PORT, MASKS = 9, 48
FIBRE = 3
TP, AUTONEG, ONLY_1000 = 1 << 7, 1 << 6, 1 << 5


def answer(port=0, supported=None):
    """The RTL8125's, with another socket or other modes."""
    data = bytearray(RTL8125)
    data[PORT] = port
    if supported is not None:
        struct.pack_into("=4I", data, MASKS, *supported)
    return bytes(data)


class TestTheAnswer(unittest.TestCase):

    def test_with_a_cable_and_without(self):
        self.assertEqual(ethtool.decode(RTL8125), 2500)
        self.assertEqual(ethtool.decode(I211), 1000)

    def test_a_module_s_modes_arent_the_card_s(self):
        self.assertIsNone(ethtool.decode(answer(port=FIBRE)))
        # A 1 Gb/s copper module in a 10 Gb/s card passes for an RJ45.
        self.assertIsNone(ethtool.decode(answer(supported=(TP | AUTONEG | ONLY_1000, 0, 0, 0))))

    def test_a_virtual_machines_card_has_no_modes(self):
        self.assertIsNone(ethtool.decode(answer(supported=(0, 0, 0, 0))))

    def test_a_mode_newer_than_the_table(self):
        # Bit 125 might be faster than all the others: no maximum is said.
        self.assertIsNone(ethtool.decode(answer(supported=(0x3F, 0, 0, 1 << 29))))

    def test_every_bit_of_linux_7_0_is_known_once(self):
        bits = [bit for group in ethtool.MODES.values() for bit in group]
        self.assertEqual(sorted(bits + list(ethtool._NOT_A_SPEED)), list(range(125)))

    def test_an_interface_that_is_not_there(self):
        self.assertIsNone(ethtool.card_maximum("silux-none0"))


class TestWhoIsAsked(unittest.TestCase):
    """The provider, on the 5800X3D's dump: enp6s0 with a cable and enp5s0
    without, both awake."""

    def sampled(self, statuses, samples=2, later=False, dump="5800x3d", answers=(), guest=False):
        """What each card says after some samples with these runtime PM
        states, and who was asked. `later`, with the interfaces listed again;
        `answers`, other than the dump's; `guest`, as CPUID says it."""
        asked, answers = [], dict(answers)
        real = sysroot.recorded

        def recorded(space, key, *args, **kwargs):
            if space == "ethtool":
                asked.append(key)
                if key in answers:
                    return answers[key]
            return real(space, key, *args, **kwargs)

        with volcar_equipo.mounted(EQUIPOS / dump) as root, \
                mock.patch.object(sysroot, "recorded", recorded):
            for name, status in statuses.items():
                path = root / "sys/class/net" / name / "device/power/runtime_status"
                if status is None:
                    path.unlink(missing_ok=True)
                else:
                    path.parent.mkdir(exist_ok=True)
                    path.write_text(f"{status}\n")
            clock = Clock()
            changes = DeviceChanges(FakeEvents(), clock)
            provider = network.NetworkInterfaces(changes)
            for _sample in range(samples):
                changes.update()
                draft = Draft()
                if guest:
                    draft.types["single"] = {"in_virtual_machine": True}
                provider.collect(draft)
                if later:
                    clock.now += 10.0
        return {i.name: i.card_max_mbps for i in draft.network}, asked

    def test_awake_both_once(self):
        """Without a cable too, and never again, however many samples."""
        said, asked = self.sampled({"enp5s0": "active"}, samples=4, later=True)
        self.assertEqual((said["enp6s0"], said["enp5s0"]), (2500, 1000))
        self.assertEqual(sorted(asked), ["enp5s0", "enp6s0"])

    def test_a_sleeping_one_is_never_asked(self):
        for status in ("suspended", "suspending", "resuming", "unsupported", "error", None):
            with self.subTest(status=status):
                said, asked = self.sampled({"enp5s0": status}, later=True)
                self.assertIsNone(said["enp5s0"])
                self.assertEqual(asked, ["enp6s0"])

    def test_the_dumps_with_one_asleep(self):
        for dump, name in (("i5-8350u", "enp0s31f6"), ("celeron-n4000", "enp3s0"),
                           ("ryzen7-5800x", "enp5s0")):
            with self.subTest(dump=dump):
                said, asked = self.sampled({}, dump=dump)
                self.assertIn(name, said)
                self.assertNotIn(name, asked)

    def test_nor_one_that_says_it_sleeps_with_its_cable_in(self):
        said, asked = self.sampled({"enp6s0": "suspended"})
        self.assertIsNone(said["enp6s0"])
        self.assertNotIn("enp6s0", asked)

    def test_one_that_doesnt_answer_is_asked_once(self):
        """Each question starts again the count for it to sleep."""
        said, asked = self.sampled({"enp5s0": "active"}, samples=6, later=True,
                                   answers={"enp5s0": None})
        self.assertIsNone(said["enp5s0"])
        self.assertEqual(asked.count("enp5s0"), 1)

    def test_a_virtual_machines_isnt_asked(self):
        """The hypervisor's figure: e1000 gives 1 Gb/s and vmxnet3, 10."""
        said, asked = self.sampled({"enp5s0": "active"}, guest=True)
        self.assertEqual((set(said.values()), asked), ({None}, []))

    def test_a_usb_adapters_isnt_the_cards(self):
        """aqc111, a 5 Gb/s one, gives 1 Gb/s in a USB 2.0 port."""
        real = network._device_identity
        with mock.patch.object(network, "_device_identity", lambda base: {
                **real(base), **({"usb_port": "1-2"} if base.name == "enp5s0" else {})}):
            said, asked = self.sampled({"enp5s0": "active"})
        self.assertEqual((said["enp6s0"], said["enp5s0"], asked), (2500, None, ["enp6s0"]))

    def test_what_isnt_a_wired_card(self):
        said, _asked = self.sampled({})
        self.assertEqual({name for name, maximum in said.items() if maximum}, {"enp5s0", "enp6s0"})


class TestWhereItIsSaid(unittest.TestCase):

    def test_page(self):
        page = screens.section("5800x3d", "Red")
        for name, maximum in (("enp6s0", "2.5 Gb/s"), ("enp5s0", "1 Gb/s")):
            card = page.partition(f"### {name}\n")[2].partition("\n### ")[0]
            self.assertIn(f"- Máximo de la tarjeta: {maximum}", card)

    def test_a_dump_from_before_has_no_row(self):
        self.assertNotIn("Máximo de la tarjeta", screens.section("7800x3d", "Red"))

    def test_terminal_json_and_report(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        terminal = cli.dump(snapshot, cli.Style(False), ["network"])
        self.assertRegex(terminal, rf"{_('net.field.cardmax')}\s+2.5 Gb/s")
        self.assertRegex(terminal, rf"{_('net.field.cardmax')}\s+1 Gb/s")
        self.assertIn("  - Máximo de la tarjeta: 1 Gb/s", report.build(snapshot))
        data = json.loads(json.dumps([dataclasses.asdict(i) for i in snapshot.network], default=str))
        self.assertEqual({i["name"]: i["card_max_mbps"] for i in data if i["card_max_mbps"]},
                         {"enp5s0": 1000, "enp6s0": 2500})


if __name__ == "__main__":
    unittest.main()
