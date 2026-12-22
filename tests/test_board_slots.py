"""The board's slots: what the firmware's table says, checked against the bus.

Every table here is made up, for the bus of one of the dumps or for one built
in the test: no dump keeps its machine's. They reach Silux as a real one does,
as the bytes of the specification (DSP0134, 7.10) and by the helper.
"""

import contextlib
import dataclasses
import json
import struct
import unittest
from unittest import mock

from silux import cli, render, report
from silux.i18n import _
from silux.model import to_jsonable
from silux.privileged import smbios
from silux.providers import slots
from silux.providers.slots import PciNode, PciTree
from tests.test_cpu_package import _Helper
from tests.test_equipos import EQUIPOS
from tests.test_smbios import _end, _structure

USED, FREE, UNAVAILABLE, OTHER = 0x04, 0x03, 0x05, 0x01
X1, X4, X8, X16 = 0x08, 0x0A, 0x0B, 0x0D
# Slot types: a bare «PCI Express», then with a size, with a generation…
BARE, PCIE_X1, PCIE_X16 = 0xA5, 0xA6, 0xAA
GEN3_X8, GEN3_X16, GEN4_X4, GEN5_X16, M2_WIFI, M2 = 0xB5, 0xB6, 0xBB, 0xC3, 0x15, 0x17
# An address where no dump has a device.
NOWHERE = "0000:00:1e.6"
# Whose devices these are, as the PCI identifiers give them.
ASUS, NVIDIA, AMD_GPU, INTEL, REALTEK, SAMSUNG = 0x1043, 0x10DE, 0x1002, 0x8086, 0x10EC, 0x144D


def _slot(name, kind, width, usage, address=NOWHERE, tail=b""):
    """A type 9 structure, SMBIOS 2.6's fields and `tail` after them."""
    segment, bus, device = address.split(":")
    device, function = device.split(".")
    fields = struct.pack("<BBBBBHBBHBB", 1, kind, width, usage, 0x04, 1, 0x0C, 0x01,
                         int(segment, 16), int(bus, 16),
                         int(device, 16) << 3 | int(function)) + tail
    return _structure(9, fields, [name])


# For the bus of ryzen7-5700x-7900gre: its Radeon in the first long slot and
# its Wi-Fi card in a short one.
DESKTOP = "ryzen7-5700x-7900gre"
WITH_FREE_ONES = {
    "WIDE_X16_1": (PCIE_X16, X16, USED, "0000:00:03.1"),
    "WIDE_X16_2": (PCIE_X16, X4, FREE),
    "SHORT_X1_1": (PCIE_X1, X1, FREE),
    "SHORT_X1_2": (PCIE_X1, X1, USED, "0000:02:02.0"),
    "SHORT_X1_3": (PCIE_X1, X1, FREE),
}
# For ryzen9-7950x's: its Radeon, three NVMe drives and its Wi-Fi card.
NEWER = "ryzen9-7950x"
WITH_M2 = {
    "WIDE_X16_1": (GEN5_X16, X16, USED, "0000:00:01.1"),
    "WIDE_X16_2": (GEN4_X4, X4, FREE),
    "SHORT_X4": (GEN4_X4, X4, FREE),
    "M2_1": (M2, X4, USED, "0000:00:01.2"),
    "M2_2": (M2, X4, FREE),
    "M2_3": (M2, X4, USED, "0000:00:02.2"),
    "M2_4": (M2, X4, USED, "0000:0a:08.0"),
    "M2_WIFI": (M2_WIFI, X1, USED, "0000:0a:00.0"),
}
# For 5800x3d's: names of a schematic, and slots nothing says are there.
SCHEMATIC = {
    "J91": (PCIE_X16, X16, USED, "0000:00:03.1"),
    "J92 X8": (0xA9, X8, FREE),
}
# For i5-10400's: slots in use where it has nothing.
ALL_IN_USE = {
    "WIDE_X16": (BARE, X16, USED, "0000:00:01.0"),
    "SHORT_X1_1": (BARE, X1, USED, "0000:00:1c.6"),
    "SHORT_X1_2": (BARE, X1, USED, "0000:00:1c.7"),
}
# For i5-12450h's, a laptop: the port of its soldered network chip.
LAPTOP = {
    "PORT_X1_1": (PCIE_X1, X1, USED, "0000:00:1c.0"),
    "PORT_X1_2": (PCIE_X1, X1, FREE, "0000:00:1c.1"),
}


def table(described: dict) -> bytes:
    return b"".join(_slot(name, *fields) for name, fields in described.items()) + _end()


def read(described: dict) -> list[dict]:
    return smbios.expansion_slots(list(smbios.parse_table(table(described))))


# Who marked the chipset's own devices and what isn't in any slot, which
# dumps from before Silux read it don't have.
MARKS = {DESKTOP: {"0000:00:14.0": ASUS, "0000:09:00.0": ASUS},
         "5800x3d": {"0000:00:14.0": 0x1458, "0000:05:00.0": 0x1458, "0000:06:00.0": REALTEK}}


@contextlib.contextmanager
def _mounted(dump: str):
    from silux import volcado

    with volcado.mounted(EQUIPOS / dump) as root:
        for address, vendor in MARKS.get(dump, {}).items():
            (root / "sys/bus/pci/devices" / address / "subsystem_vendor").write_text(
                f"0x{vendor:04x}\n")
        yield root


def snapshot_of(dump: str, described: dict):
    """A dump's snapshot with permissions given and that table."""
    from silux.collector import Collector
    from silux.providers.privileged_memory import PrivilegedMemory
    from tests.interval import second_snapshot

    with _mounted(dump):
        collector = Collector()
        try:
            provider = next(p for p in collector.providers if isinstance(p, PrivilegedMemory))
            provider.client = _Helper(table(described))
            provider.requested = True
            return second_snapshot(collector)
        finally:
            collector.close()


_TAKEN: dict = {}


def shared(dump: str, described: dict):
    """`snapshot_of`, once per process."""
    key = (dump, json.dumps(described))
    if key not in _TAKEN:
        _TAKEN[key] = snapshot_of(dump, described)
    return _TAKEN[key]


def _bus_of(dump: str) -> PciTree:
    described = WITH_FREE_ONES if dump == DESKTOP else WITH_M2
    gpu = {g.pci_slot for g in shared(dump, described).gpus if g.built_in}
    with _mounted(dump):
        return PciTree(slots._read_bus(frozenset(gpu)))


def _bridge(parent=None, width=None, gts=8.0, current=None):
    return PciNode(parent, "0604", INTEL, width, gts, current)


def _judged(described, nodes, **known):
    names = {a: a for a, n in nodes.items() if not n.is_bridge}
    return slots.board_slots(read(described), PciTree(nodes), names, **known)


# A graphics card in a long slot, and the table that says so: what the cases
# below add to.
CARD = {"0000:00:01.0": _bridge(width=16),
        "0000:01:00.0": PciNode("0000:00:01.0", "0300", NVIDIA, 16)}
ITS_SLOT = {"WIDE_X16_1": (PCIE_X16, X16, USED, "0000:01:00.0")}


class TestTheFirmwaresTable(unittest.TestCase):

    def test_a_slot_as_the_specification_lays_it_out(self):
        self.assertEqual(read({"SHORT_X4": (GEN4_X4, X4, FREE, "0000:0a:00.1")}), [{
            "name": "SHORT_X4", "form": "pcie", "size": 4, "lanes": 4, "lanes_or_size": False,
            "generation": 4, "usage": "free", "address": "0000:0a:00.1", "peers": ()}])

    def test_each_generation_and_size(self):
        found = {kind: (r["generation"], r["size"]) for kind in
                 (0xA6, 0xAA, 0xAB, 0xAC, 0xB0, 0xB1, 0xB5, 0xB8, 0xBD, 0xBE, 0xC3)
                 for r in read({"S": (kind, X1, FREE)})}
        self.assertEqual(found, {
            0xA6: (None, 1), 0xAA: (None, 16), 0xAB: (2, None), 0xAC: (2, 1), 0xB0: (2, 16),
            0xB1: (3, None), 0xB5: (3, 8), 0xB8: (4, None), 0xBD: (4, 16), 0xBE: (5, None),
            0xC3: (5, 16)})

    def test_what_no_card_of_today_goes_in_is_left_out(self):
        # PCI, AGP, a PC Card and «Other».
        self.assertEqual(read({n: (kind, X1, FREE) for n, kind in
                               (("OLD_1", 0x06), ("OLD_2", 0x0F), ("OLD_3", 0x07),
                                ("TRAY", 0x01))}), [])

    def test_the_physical_width_comes_after_the_peers(self):
        """SMBIOS 3.4's, after as many groups of five bytes as it says."""
        for peers in (0, 2):
            tail = bytes([X16, peers]) + bytes(5 * peers) + bytes([0, X16, 0, 0])
            raw = _slot("SLOT4", BARE, X4, FREE, tail=tail) + _end()
            slot, = smbios.expansion_slots(list(smbios.parse_table(raw)))
            self.assertEqual((slot["size"], slot["lanes"], slot["lanes_or_size"]), (16, 4, False))

    def test_a_table_too_old_to_give_addresses(self):
        fields = struct.pack("<BBBBBHB", 1, BARE, 0x05, FREE, 0x04, 1, 0x0C)
        slot, = smbios.expansion_slots(list(smbios.parse_table(
            _structure(9, fields, ["WIDE"]) + _end())))
        self.assertIsNone(slot["address"])
        self.assertIsNone(slot["lanes"])      # «32 bit» is no number of lanes

    def test_a_name_carries_no_escape_code(self):
        self.assertEqual(read({"WIDE\x1b[31m\n_1": (PCIE_X16, X16, FREE)})[0]["name"],
                         "WIDE[31m_1")
        self.assertIsNone(read({"\x01": (PCIE_X16, X16, FREE)})[0]["name"])


class TestWhenItIsBelieved(unittest.TestCase):

    def test_a_desktop_with_free_slots(self):
        found = shared(DESKTOP, WITH_FREE_ONES)
        self.assertEqual(found.board_slots_doubts, frozenset())
        self.assertEqual([(s.name, s.size, s.lanes, s.generation, s.state, s.devices)
                          for s in found.board_slots], [
            ("WIDE_X16_1", 16, 16, 4, "used", (found.gpus[0].name,)),
            ("WIDE_X16_2", 16, 4, None, "free", ()),
            ("SHORT_X1_1", 1, 1, None, "free", ()),
            ("SHORT_X1_2", 1, 1, 3, "used", ("Intel Wireless 8260",)),
            ("SHORT_X1_3", 1, 1, None, "free", ())])
        # No port of theirs is in sight: only the firmware says it.
        self.assertEqual(render.slots_summary(found.board_slots),
                         "Según el firmware, quedan 3 ranuras libres: una x16 (a x4) y dos x1.")
        self.assertEqual({s.state: s.confirmed for s in found.board_slots},
                         {"used": True, "free": False})

    def test_m2_slots_free_and_taken(self):
        found = {s.name: s for s in shared(NEWER, WITH_M2).board_slots}
        self.assertEqual({n: (s.form, s.state) for n, s in found.items() if n.startswith("M2")}, {
            "M2_1": ("m2", "used"), "M2_2": ("m2", "free"), "M2_3": ("m2", "used"),
            "M2_4": ("m2", "used"), "M2_WIFI": ("m2_wifi", "used")})
        # Of an «x4» type and called «X16»: its size isn't said, its lanes are.
        self.assertEqual((found["WIDE_X16_2"].size, found["WIDE_X16_2"].lanes), (None, 4))
        self.assertEqual(render.slots_summary(tuple(found.values())),
                         "Según el firmware, quedan 3 ranuras libres: "
                         "una de 4 carriles, una x4 y una M.2 (a x4).")

    def test_only_one_thing_in_a_slot_however_many_functions_it_has(self):
        """The Radeon's sound shares its slot, and isn't something else in it."""
        slot = shared(NEWER, WITH_M2).board_slots[0]
        self.assertEqual(len(slot.devices), 1)


class TestWhenItIsNot(unittest.TestCase):
    """One thing that doesn't agree with the bus, and no slot is shown."""

    def _doubts(self, dump=DESKTOP, board=None, **changed):
        described = {**(board or WITH_FREE_ONES), **changed}
        _places, reasons = slots.judge(read(described), _bus_of(dump))
        self.assertLessEqual(reasons, set(slots.REASONS))
        return reasons

    def test_the_ones_that_agree(self):
        self.assertEqual(self._doubts(), set())
        self.assertEqual(self._doubts(NEWER, WITH_M2), set())

    def test_the_names_of_a_schematic(self):
        found = shared("5800x3d", SCHEMATIC)
        self.assertEqual(found.board_slots, ())
        self.assertEqual(found.board_slots_doubts, {"reference_names", "card_nowhere"})

    def test_in_use_where_there_is_nothing(self):
        found = shared("i5-10400", ALL_IN_USE)
        self.assertEqual(found.board_slots, ())
        self.assertIn("used_but_empty", found.board_slots_doubts)
        self.assertEqual(self._doubts(SHORT_X1_3=(PCIE_X1, X1, USED)), {"used_but_empty"})
        # On a port that exists and has nothing behind it.
        self.assertEqual(self._doubts(SHORT_X1_3=(PCIE_X1, X1, USED, "0000:02:01.0")),
                         {"used_but_empty"})

    def test_free_with_something_in_it(self):
        self.assertEqual(self._doubts(SHORT_X1_2=(PCIE_X1, X1, FREE, "0000:02:02.0")),
                         {"free_but_taken"})

    def test_a_card_wider_than_its_slot(self):
        """Names one place along: a graphics card on 16 lanes in a short
        slot, and the long one free."""
        self.assertEqual(self._doubts(SHORT_X1_1=(BARE, X1, USED, "0000:00:03.1"),
                                      WIDE_X16_1=(BARE, X16, FREE)), {"too_wide"})

    def test_two_slots_in_one_place(self):
        # The second one at a port of the card's in the first.
        self.assertEqual(self._doubts(WIDE_X16_2=(PCIE_X16, X16, USED, "0000:0a:00.0")),
                         {"same_address"})

    def test_a_free_slot_at_a_cards_missing_function(self):
        """Free at 01:00.2, and the card at 01:00.0: one place, in both."""
        self.assertLessEqual({"same_address"}, _judged(
            {**ITS_SLOT, "SHORT_X1_1": (BARE, X1, FREE, "0000:01:00.2")}, CARD)[1])

    def test_an_address_on_the_processor(self):
        self.assertEqual(self._doubts(SHORT_X1_1=(PCIE_X1, X1, FREE, "0000:00:00.0")),
                         {"on_the_processor"})

    def test_a_slot_that_is_the_chipset(self):
        self.assertIn("is_the_chipset", self._doubts(
            NEWER, WITH_M2, SHORT_X4=(GEN4_X4, X4, USED, "0000:00:02.1")))

    def test_a_usage_that_says_nothing(self):
        self.assertEqual(self._doubts(SHORT_X1_1=(PCIE_X1, X1, OTHER)), {"no_usage"})

    def test_a_graphics_card_in_none_of_its_slots(self):
        self.assertIn("gpu_nowhere", self._doubts(WIDE_X16_1=(PCIE_X16, X16, FREE)))

    def test_an_nvme_drive_in_none_with_an_m2_said_free(self):
        self.assertEqual(self._doubts(NEWER, WITH_M2, M2_4=(M2, X4, FREE)), {"nvme_nowhere"})

    def test_a_table_the_bus_confirms_in_nothing(self):
        """Every slot free, on an APU alone: nothing says it is true."""
        tree = PciTree({"0000:00:01.1": PciNode(None, "0604", 0x1022)})
        _places, reasons = slots.judge(read({"WIDE_X16": (PCIE_X16, X16, FREE)}), tree)
        self.assertEqual(reasons, {"nothing_checks"})
        # Which isn't the same as a table that lies.
        self.assertEqual(render.slots_doubt(reasons), _("board.slots.unchecked"))
        self.assertEqual(render.slots_doubt({"reference_names", "nothing_checks"}),
                         _("board.slots.doubt"))

    def test_an_m2_with_a_network_card_in_it(self):
        """A PCI card behind its bridge, in a slot given as an M.2."""
        nodes = {"0000:00:1c.0": _bridge(width=1), "0000:02:00.0": _bridge("0000:00:1c.0", 1),
                 "0000:03:00.0": PciNode("0000:02:00.0", "0200", REALTEK, conventional=True)}
        self.assertEqual(_judged({"SLOT5": (M2, X1, USED, "0000:02:00.0")}, nodes)[1],
                         {"not_an_m2"})


class TestTheWifi(unittest.TestCase):

    def test_a_wifi_card_in_another_slot_with_its_own_free(self):
        """The dump's Wi-Fi card in the second long slot and its M.2 empty:
        more likely the names are swapped, and which is which isn't known."""
        described = {**WITH_M2, "WIDE_X16_2": (GEN4_X4, X4, USED, "0000:0a:00.0"),
                     "M2_WIFI": (M2_WIFI, X1, FREE)}
        found = shared(NEWER, described)
        self.assertEqual((found.board_slots, found.board_slots_doubts), ((), {"wifi_elsewhere"}))

    def test_what_isn_t_that_contradiction(self):
        """An M.2 for drives is another slot too. But with the Wi-Fi's own
        in use, or not listed, a second card in a slot is only that."""
        nodes = {**CARD, "0000:00:1c.4": _bridge(width=1), "0000:00:1c.5": _bridge(width=1),
                 "0000:07:00.0": PciNode("0000:00:1c.4", "0280", INTEL, 1),
                 "0000:08:00.0": PciNode("0000:00:1c.5", "0280", INTEL, 1)}

        def doubts(slot, **others):
            return _judged({**ITS_SLOT, **slot, **others}, nodes)[1]

        in_an_m2 = {"M2_1": (M2, X4, USED, "0000:07:00.0")}
        in_a_short_one = {"SHORT_X1_1": (PCIE_X1, X1, USED, "0000:07:00.0")}
        for slot in (in_an_m2, in_a_short_one):
            self.assertEqual(doubts(slot, M2_WIFI=(M2_WIFI, X1, FREE)), {"wifi_elsewhere"})
            self.assertEqual(doubts(slot, M2_WIFI=(M2_WIFI, X1, USED, "0000:08:00.0")),
                             frozenset())
            self.assertEqual(doubts(slot), frozenset())

    def test_a_wifi_card_in_none_doesn_t_drop_the_table(self):
        """But no M.2 is said to be free: it may be in one."""
        described = {n: f for n, f in WITH_M2.items() if n != "M2_WIFI"}
        found = shared(NEWER, described)
        self.assertEqual(found.board_slots_doubts, frozenset())
        self.assertEqual({s.name: s.state for s in found.board_slots if s.state != "used"},
                         {"WIDE_X16_2": "free", "SHORT_X4": "free", "M2_2": "maybe_wifi"})
        self.assertEqual(render.slots_summary(found.board_slots),
                         "Según el firmware, quedan 2 ranuras libres: una de 4 carriles y una x4.")
        self.assertEqual(render.slot_contents(found.board_slots[1]), "Libre, según el firmware")

    def test_nor_any_slot_when_the_wifis_is_listed(self):
        """Then the table leaves no other place for it."""
        found = shared(NEWER, {**WITH_M2, "M2_WIFI": (M2_WIFI, X1, FREE)})
        self.assertEqual({s.name: s.state for s in found.board_slots if s.state != "used"},
                         dict.fromkeys(("WIDE_X16_2", "SHORT_X4", "M2_2", "M2_WIFI"),
                                       "maybe_wifi"))
        self.assertIsNone(render.slots_summary(found.board_slots))
        self.assertEqual(render.slot_contents(found.board_slots[-1]), "Sin confirmar")

    def test_nor_any_slot_on_a_board_without_wifi(self):
        """The card is in one of them. A free one whose port is in sight,
        with nothing behind, still is."""
        nodes = {**CARD, "0000:00:1c.0": _bridge(width=1), "0000:00:1c.4": _bridge(width=1),
                 "0000:07:00.0": PciNode("0000:00:1c.4", "0280", INTEL, 1)}
        described = {**ITS_SLOT, "SHORT_X1_1": (PCIE_X1, X1, FREE),
                     "SHORT_X1_2": (PCIE_X1, X1, FREE, "0000:00:1c.0")}

        def states(board):
            found, doubts = _judged(described, nodes,
                                    wifi_board=slots.has_wifi_in_its_name(board))
            self.assertEqual(doubts, frozenset())
            return [s.state for s in found]

        self.assertEqual(states("BOARD PLUS"), ["used", "maybe_wifi", "free"])
        for board in ("BOARD PLUS (WI-FI)", "BOARD-ITX/ac", "BOARD WIFI7"):
            self.assertEqual(states(board), ["used", "free", "free"], board)
        self.assertFalse(slots.has_wifi_in_its_name("PACIFIC MACH AX999-BOARD"))
        # The board's own, and a second one: that one is a card.
        nodes["0000:08:00.0"] = nodes["0000:07:00.0"]
        self.assertEqual(states("BOARD PLUS (WI-FI)"), ["used", "maybe_wifi", "free"])

    def test_a_cnvi_wifi_may_be_in_the_free_m2(self):
        """Intel's is on the root bus; a PCI card, in no M.2 at all."""
        nodes = {**CARD, "0000:00:14.3": PciNode(None, "0280", INTEL, conventional=True)}
        described = {**ITS_SLOT, "M2_WIFI": (BARE, X1, FREE)}

        def state(nodes):
            return _judged(described, nodes)[0][1].state

        self.assertEqual(state(nodes), "maybe_wifi")
        del nodes["0000:00:14.3"]
        self.assertEqual(state(nodes), "free")
        nodes["0000:00:1c.0"] = _bridge()
        nodes["0000:05:01.0"] = PciNode("0000:00:1c.0", "0280", REALTEK, conventional=True)
        self.assertEqual(state(nodes), "free")


class TestACardAsleep(unittest.TestCase):

    # The first dump's Radeon, and the ports above it.
    CHAIN = ("0000:00:03.1", "0000:0a:00.0", "0000:0b:00.0", "0000:0c:00.0")

    def _taken(self, described):
        """Two samples: the card asleep, and awake again."""
        from silux.collector import Collector
        from silux.providers.privileged_memory import PrivilegedMemory

        with _mounted(DESKTOP) as root:
            def set_state(state):
                for address in self.CHAIN:
                    folder = (root / "sys/bus/pci/devices" / address).resolve() / "power"
                    folder.mkdir(exist_ok=True)
                    (folder / "runtime_status").write_text(state + "\n")

            set_state("suspended")
            collector = Collector()
            try:
                provider = next(p for p in collector.providers if isinstance(p, PrivilegedMemory))
                provider.client = _Helper(table(described))
                provider.requested = True
                asleep = collector.snapshot()
                set_state("active")
                collector.snapshot()
                return asleep, collector.snapshot()
            finally:
                collector.close()

    def test_its_slot_said_free_isn_t(self):
        for found in self._taken({**WITH_FREE_ONES, "WIDE_X16_1": (PCIE_X16, X16, FREE)}):
            self.assertEqual(found.board_slots, ())
            self.assertIn("gpu_nowhere", found.board_slots_doubts)

    def test_its_slots_lanes_come_once_it_wakes_up(self):
        asleep, awake = (found.board_slots[0] for found in self._taken(WITH_FREE_ONES))
        self.assertEqual((asleep.state, asleep.generation), ("used", None))
        self.assertEqual((awake.state, awake.generation), ("used", 4))


class TestWhereItIsNotAsked(unittest.TestCase):

    def test_a_laptop(self):
        found = shared("i5-12450h", LAPTOP)
        self.assertEqual((found.board_slots, found.board_slots_doubts), ((), frozenset()))

    def test_a_laptop_that_says_it_is_something_else(self):
        """Its battery tells."""
        from silux.model import Battery, Board
        from silux.providers.base import Draft

        draft = Draft(board=Board(chassis="chassis.other"), board_slot_table=read(LAPTOP),
                      batteries=[Battery(name="BAT0")])
        slots.BoardSlots().collect(draft)
        self.assertEqual((draft.board_slots, draft.board_slots_doubts), ((), frozenset()))

    def test_a_virtual_machine(self):
        found = shared("qemu-kvm", {"SLOT1": (PCIE_X16, X16, FREE)})
        self.assertEqual((found.board_slots, found.board_slots_doubts), ((), frozenset()))

    def test_without_permissions(self):
        from tests.test_equipos import shared_snapshot

        found = shared_snapshot(EQUIPOS / DESKTOP)
        self.assertEqual((found.board_slots, found.board_slots_doubts), ((), frozenset()))
        self.assertNotIn(_("board.card.slots"), cli.dump(found, cli.Style(False)))

    def test_a_board_whose_table_lists_no_slot(self):
        found = shared(DESKTOP, {"OLD_1": (0x06, 0x05, FREE)})
        self.assertEqual((found.board_slots, found.board_slots_doubts), ((), frozenset()))


class TestChipsAndCards(unittest.TestCase):
    """What is soldered on the board isn't in a slot, and what is a card is in
    one, whether the table knows it or not."""

    # A board marked ASUS with one network, soldered, on a one-lane port the
    # table gives as a slot in use, and nothing else plugged in.
    BOARD = {
        "0000:00:1f.2": PciNode(None, "0106", INTEL, subsystem_vendor=ASUS),
        "0000:00:1c.2": _bridge(width=1),
        "0000:03:00.0": PciNode("0000:00:1c.2", "0200", REALTEK, 1, subsystem_vendor=ASUS),
    }
    ITS_CHIP_IN_A_SLOT = {
        "WIDE_X16": (BARE, X16, FREE), "SHORT_X1_1": (BARE, X1, USED, "0000:03:00.0"),
    }

    def _with(self, chip):
        return _judged(self.ITS_CHIP_IN_A_SLOT, {**self.BOARD, "0000:03:00.0": chip})[1]

    def test_a_chip_of_the_board_is_no_card(self):
        self.assertEqual(self._with(self.BOARD["0000:03:00.0"]), {"soldered"})
        # A USB chip that takes two lanes, on the one-lane port.
        self.assertEqual(self._with(PciNode("0000:00:1c.2", "0c03", 0x1B21, 2,
                                            subsystem_vendor=ASUS)), {"soldered"})

    def test_a_thunderbolt_chip_of_the_board(self):
        """On four lanes, behind the ports it brings: marked by the board's
        maker, soldered; marked by another, a card."""
        def doubts(mark):
            return _judged({"WIDE_X16_2": (PCIE_X16, X4, USED, "0000:00:1c.4")}, {
                **self.BOARD, "0000:00:1c.4": _bridge(width=4),
                "0000:04:00.0": _bridge("0000:00:1c.4", 4),
                "0000:05:00.0": _bridge("0000:04:00.0", 4),
                "0000:05:02.0": _bridge("0000:04:00.0", 4),
                "0000:06:00.0": PciNode("0000:05:00.0", "0880", INTEL, 4, subsystem_vendor=mark),
                "0000:07:00.0": PciNode("0000:05:02.0", "0c03", INTEL, 4, subsystem_vendor=mark),
            })[1]

        self.assertEqual(doubts(ASUS), {"soldered"})
        self.assertEqual(doubts(0x7470), frozenset())

    def test_the_only_network_there_is(self):
        """With the chip's maker's mark, or none, it may be a card; but every
        board has a network, and this one has no other."""
        nic = dataclasses.replace(self.BOARD["0000:03:00.0"], subsystem_vendor=REALTEK)
        self.assertEqual(self._with(nic), {"soldered"})
        self.assertEqual(self._with(dataclasses.replace(nic, subsystem_vendor=None)), {"soldered"})
        # A maker of cards' is one, and so is a second network.
        self.assertEqual(self._with(dataclasses.replace(nic, subsystem_vendor=0x7470)), frozenset())
        nodes = {**self.BOARD, "0000:03:00.0": nic,
                 "0000:00:1f.6": PciNode(None, "0200", INTEL, subsystem_vendor=ASUS)}
        self.assertEqual(_judged(self.ITS_CHIP_IN_A_SLOT, nodes)[1], frozenset())

    def test_the_makers_own_card_in_its_own_machine(self):
        """With the board's mark too: a sound card, and a network card on
        eight lanes."""
        self.assertEqual(self._with(PciNode("0000:00:1c.2", "0401", 0x13F6, 1,
                                            subsystem_vendor=ASUS)), frozenset())
        nodes = {"0000:00:1f.2": self.BOARD["0000:00:1f.2"], "0000:00:03.0": _bridge(width=8),
                 "0000:04:00.0": PciNode("0000:00:03.0", "0200", INTEL, 8, subsystem_vendor=ASUS)}
        found, doubts = _judged({"SLOT_X8": (GEN3_X8, X8, USED, "0000:04:00.0")}, nodes)
        self.assertEqual((doubts, len(found)), (frozenset(), 1))

    def test_a_card_in_none_with_a_slot_said_free(self):
        two_free = {**ITS_SLOT, "SHORT_X1_1": (BARE, X1, FREE), "SHORT_X1_2": (BARE, X1, FREE)}
        nodes = {**self.BOARD, **CARD, "0000:00:1c.0": _bridge(width=1)}
        # A network card of a maker of network cards.
        card = PciNode("0000:00:1c.0", "0200", REALTEK, 1, subsystem_vendor=0x7470)

        def doubts(described=two_free, **changed):
            return _judged(described, {
                **nodes, "0000:04:00.0": dataclasses.replace(card, **changed)})[1]

        self.assertEqual(_judged(two_free, nodes)[1], frozenset())
        self.assertEqual(doubts(), {"card_nowhere"})
        # A capture card, a RAID controller, a graphics card for a short slot.
        for kind, vendor in (("0400", 0x14F1), ("0104", 0x1000), ("0300", NVIDIA)):
            self.assertEqual(doubts(pci_class=kind, vendor=vendor), {"card_nowhere"}, kind)
        # A chip whose mark says nothing may be either.
        self.assertEqual(doubts(subsystem_vendor=REALTEK), {"card_nowhere"})
        self.assertEqual(doubts(subsystem_vendor=None), {"card_nowhere"})
        # A PCI card is in no PCIe slot; the chipset's USB and a server's
        # display, in none at all.
        self.assertEqual(doubts(conventional=True), frozenset())
        self.assertEqual(doubts(vendor=0x1022, pci_class="0c03"), frozenset())
        self.assertEqual(doubts(vendor=0x1A03, pci_class="0300"), frozenset())
        # With only an M.2 free, it can't be in it.
        self.assertEqual(doubts({**ITS_SLOT, "M2_1": (M2, X4, FREE)}), frozenset())

    def test_an_apus_graphics_and_sound_need_no_slot(self):
        """They hang from a port of their own, and the drive in its M.2 is
        what the bus confirms."""
        nodes = {"0000:00:01.2": _bridge(width=4), "0000:00:08.1": _bridge(width=16),
                 "0000:01:00.0": PciNode("0000:00:01.2", "0108", SAMSUNG, 4),
                 "0000:0c:00.0": PciNode("0000:00:08.1", "0300", AMD_GPU, 16, built_in=True),
                 "0000:0c:00.1": PciNode("0000:00:08.1", "0403", AMD_GPU, 16,
                                         subsystem_vendor=AMD_GPU)}
        described = {"WIDE_X16": (PCIE_X16, X16, FREE), "M2_1": (M2, X4, USED, "0000:00:01.2")}
        found, doubts = _judged(described, nodes)
        self.assertEqual(doubts, frozenset())
        self.assertEqual(render.slots_summary(found),
                         "Según el firmware, queda 1 ranura libre: una x16.")
        nodes["0000:0c:00.0"] = dataclasses.replace(nodes["0000:0c:00.0"], built_in=False)
        self.assertIn("gpu_nowhere", _judged(described, nodes)[1])

    def test_an_arc_isn_t_also_its_sound(self):
        """Both hang from the card's switch, at two addresses."""
        found, _doubts = _judged({"WIDE_X16": (PCIE_X16, X16, USED, "0000:00:01.0")}, {
            "0000:00:01.0": _bridge(width=16), "0000:01:00.0": _bridge("0000:00:01.0", 16),
            "0000:02:01.0": _bridge("0000:01:00.0", 1), "0000:02:04.0": _bridge("0000:01:00.0", 1),
            "0000:03:00.0": PciNode("0000:02:01.0", "0300", INTEL, 1),
            "0000:04:00.0": PciNode("0000:02:04.0", "0403", INTEL, 1)})
        self.assertEqual(found[0].devices, ("0000:03:00.0",))


class TestDrives(unittest.TestCase):

    def test_a_drive_the_sata_controller_hides(self):
        """Intel's RST mode takes an NVMe drive off the bus: the controller
        says how many it has."""
        nodes = {**CARD, "0000:00:17.0": PciNode(None, "0106", INTEL, hidden_drives=1)}
        self.assertEqual(_judged({**ITS_SLOT, "M2_1": (M2, X4, FREE)}, nodes)[1],
                         {"nvme_nowhere"})

    def test_a_drive_in_none_and_a_bay_said_free(self):
        """Behind Intel's VMD, in a domain of its own; and each connector a
        drive goes in, not only an M.2."""
        nodes = {**CARD, "10000:e0:06.0": _bridge(width=4),
                 "10000:e1:00.0": PciNode("10000:e0:06.0", "0108", SAMSUNG, 4)}
        for kind in (M2, 0x20, 0xC5, 0xC6):
            self.assertEqual(_judged({**ITS_SLOT, "BAY1": (kind, X4, FREE)}, nodes)[1],
                             {"nvme_nowhere"}, hex(kind))

    def test_a_drive_on_a_long_slots_lanes(self):
        """On an adapter in a long slot split in four, which the table calls
        free looking at the first of its links."""
        described = {**ITS_SLOT, "WIDE_X16_2": (GEN3_X16, X16, FREE, "0000:03:00.0")}
        nodes = {**CARD, "0000:00:03.0": _bridge(width=4), "0000:00:03.3": _bridge(width=4),
                 "0000:00:06.0": _bridge(width=4)}

        def doubts(port):
            return _judged(described, {
                **nodes, "0000:06:00.0": PciNode(port, "0108", SAMSUNG, 4)})[1]

        self.assertEqual(doubts("0000:00:03.3"), {"nvme_nowhere"})
        # On the processor's port for an M.2: the table doesn't list it.
        self.assertEqual(doubts("0000:00:06.0"), frozenset())

    def test_a_slot_split_in_four_for_four_drives(self):
        """An x16 with a drive on each ×4, which the table gives as the first
        one and three more («Peer Devices», 7.10.9)."""
        nodes = {f"0000:00:01.{n}": _bridge(width=4) for n in range(4)}
        nodes.update({f"0000:0{n + 1}:00.0": PciNode(f"0000:00:01.{n}", "0108", SAMSUNG, 4)
                      for n in range(4)})
        peers = b"".join(struct.pack("<HBBB", 0, n, 0, X4) for n in (2, 3, 4))
        tail = bytes([X4, 3]) + peers + bytes([0, X16, 0, 0])

        def of(usage, nodes):
            raw = _slot("WIDE_X16", PCIE_X16, X16, usage, "0000:01:00.0", tail) + _end()
            return slots.board_slots(smbios.expansion_slots(list(smbios.parse_table(raw))),
                                     PciTree(nodes), {a: a for a in nodes})

        found, doubts = of(USED, nodes)
        self.assertEqual(doubts, frozenset())
        self.assertEqual((found[0].lanes, len(found[0].devices)), (16, 4))
        # The first one empty and the others not: neither free nor empty.
        del nodes["0000:01:00.0"]
        self.assertEqual(len(of(USED, nodes)[0][0].devices), 3)
        self.assertIn("free_but_taken", of(FREE, nodes)[1])

    def test_a_slot_split_in_four_that_the_table_doesn_t_tell(self):
        """The same, with only the first of the four given: «×4, one drive»
        for the slot, and another of the four in the next one along."""
        nodes = {f"0000:00:01.{n}": _bridge(width=4) for n in (1, 3, 4)}
        nodes.update({f"0000:0{n}:00.0": PciNode(f"0000:00:01.{n}", "0108", SAMSUNG, 4)
                      for n in (1, 3, 4)})
        first = {"WIDE_X16_1": (GEN5_X16, X16, USED, "0000:00:01.1")}
        self.assertEqual(_judged(first, nodes)[1], {"split"})
        self.assertEqual(_judged({**first, "WIDE_X16_2": (GEN5_X16, X8, USED, "0000:00:01.3")},
                                 nodes)[1], {"split"})
        # A long slot of the chipset's, wired at ×4, isn't; nor one left at
        # ×8 with a graphics card.
        self.assertEqual(_judged({"WIDE_X16_3": (BARE, X16, USED, "0000:00:1b.4")}, {
            "0000:00:1b.4": _bridge(width=4),
            "0000:05:00.0": PciNode("0000:00:1b.4", "0108", SAMSUNG, 4)})[1], frozenset())
        nodes["0000:00:01.1"] = _bridge(width=8)
        nodes["0000:01:00.0"] = PciNode("0000:00:01.1", "0300", NVIDIA, 16)
        self.assertEqual(_judged(first, nodes)[1], frozenset())

    def test_a_card_with_a_switch_and_drives_of_its_own(self):
        nodes = {"0000:00:01.0": _bridge(width=16), "0000:01:00.0": _bridge("0000:00:01.0", 16)}
        for n in range(4):
            port, drive = f"0000:02:0{n}.0", f"0000:0{n + 3}:00.0"
            nodes[port] = _bridge("0000:01:00.0", 4)
            nodes[drive] = PciNode(port, "0108", SAMSUNG, 4)
        # By the port's address or by the card's, it is the same slot.
        for address in ("0000:00:01.0", "0000:01:00.0"):
            found, doubts = _judged({"SLOT1": (PCIE_X16, X16, USED, address),
                                     "M2_1": (M2, X4, FREE)}, nodes)
            self.assertEqual(doubts, frozenset())
            self.assertEqual((found[0].lanes, len(found[0].devices)), (16, 4))

    def test_a_sata_drive_may_be_in_a_free_m2(self):
        # The names say they are M.2: the type is a PCIe slot's.
        described = {**ITS_SLOT, "M2_1": (BARE, X4, FREE), "M2_WIFI": (BARE, X1, FREE)}
        found, _doubts = _judged(described, CARD, sata_ssd=True)
        self.assertEqual([(s.form, s.state) for s in found],
                         [("pcie", "used"), ("m2", "maybe_sata"), ("m2_wifi", "free")])
        # With only that one, nothing is said to be free, nor all taken.
        del described["M2_WIFI"]
        self.assertIsNone(render.slots_summary(_judged(described, CARD, sata_ssd=True)[0]))
        self.assertEqual(render.slots_summary(_judged(described, CARD)[0]),
                         "Según el firmware, queda 1 ranura libre: una M.2 (a x4).")


class TestSizesAndLanes(unittest.TestCase):

    def test_two_processors_and_one_not_fitted(self):
        found, doubts = _judged({
            "CPU1 X16": (GEN3_X16, X16, USED, "0000:00:02.0"),
            "CPU1 X8": (GEN3_X8, X8, FREE, "0000:00:03.0"),
            "CPU2 X8 (IN X16)": (GEN3_X16, X8, USED, "0000:81:00.0"),
            "CPU3 X8": (GEN3_X8, X8, UNAVAILABLE),
        }, {
            "0000:00:02.0": _bridge(width=16), "0000:00:03.0": _bridge(width=8),
            "0000:03:00.0": PciNode("0000:00:02.0", "0104", 0x1000, 8),
            # The second processor's own root bus.
            "0000:80:02.0": _bridge(width=8),
            "0000:81:00.0": PciNode("0000:80:02.0", "0200", INTEL, 8),
            "0000:81:00.1": PciNode("0000:80:02.0", "0200", INTEL, 8),
            # Its display chip is soldered, and no slot's.
            "0000:00:1c.7": _bridge(width=1),
            "0000:07:00.0": PciNode("0000:00:1c.7", "0300", 0x102B, 1),
        })
        self.assertEqual(doubts, frozenset())
        self.assertEqual([(s.size, s.lanes, s.state, len(s.devices)) for s in found],
                         [(16, 16, "used", 1), (8, 8, "free", 0), (16, 8, "used", 1),
                          (8, 8, "unavailable", 0)])
        # Its port is there, with nothing behind: it isn't only the firmware's.
        self.assertEqual(render.slots_summary(found), "1 ranura libre: una x8.")
        self.assertEqual(render.slot_contents(found[1]), "Libre")

    def test_a_split_slot_gives_the_lanes_it_has_now(self):
        """A card in each: the processor's ×16 becomes ×8 and ×8, and the
        table still says 16."""
        found, _doubts = _judged({
            "WIDE_X16_1": (PCIE_X16, X16, USED, "0000:00:01.0"),
            "WIDE_X16_2": (PCIE_X16, X8, USED, "0000:00:01.1"),
        }, {"0000:00:01.0": _bridge(width=8), "0000:00:01.1": _bridge(width=8),
            "0000:01:00.0": PciNode("0000:00:01.0", "0300", NVIDIA, 16),
            "0000:02:00.0": PciNode("0000:00:01.1", "0108", SAMSUNG, 4)})
        self.assertEqual([(s.size, s.lanes) for s in found], [(16, 8), (16, 8)])

    def test_a_port_with_more_lanes_than_reach_the_slot(self):
        """A short slot on a port set at ×4; and an M.2 given one lane, with
        a drive running at ×4."""
        for name, current, lanes in (("SLOT2", 1, 1), ("M2_1", 4, 4)):
            found, _doubts = _judged(
                {name: (PCIE_X1, X1, USED, "0000:00:1c.4")},
                {"0000:00:1c.4": _bridge(width=4, current=current),
                 "0000:03:00.0": PciNode("0000:00:1c.4", "0108", SAMSUNG, 4)})
            self.assertEqual(found[0].lanes, lanes)

    def test_a_name_that_says_both_isn_t_an_m2(self):
        """A long slot, or the M.2 it shares its lanes with; which, the
        firmware doesn't say."""
        found, _doubts = _judged({**ITS_SLOT, "PCIE9_M2_9": (BARE, X4, FREE)}, CARD)
        self.assertEqual((found[1].form, found[1].size, found[1].lanes), ("pcie", None, None))
        self.assertEqual(render.slots_summary(found),
                         "Según el firmware, queda 1 ranura libre: una de tamaño sin declarar.")

    def test_a_length_isn_t_told_as_lanes(self):
        """Of the bare type, a long slot's 16 may be its connector's."""
        found, _doubts = _judged(
            {"WIDE_X16_1": (BARE, X16, USED, "0000:00:01.0"), "WIDE_X16_2": (BARE, X16, FREE),
             "WIDE_X16_3": (BARE, X4, FREE), "SHORT_X1_1": (BARE, X1, FREE),
             "SLOT5": (BARE, X8, FREE)}, CARD)
        self.assertEqual([(s.size, s.lanes) for s in found],
                         [(16, 16), (16, None), (None, 4), (1, 1), (None, None)])

    def test_every_slot_taken(self):
        found, _doubts = _judged(ITS_SLOT, CARD)
        self.assertEqual(render.slots_summary(found), _("board.slots.full.one"))
        self.assertEqual(render.slots_notes(found), [_("board.slots.nom2")])


class TestWhereItIsSaid(unittest.TestCase):

    def test_in_the_terminal(self):
        def dump_of(dump, described):
            return " ".join(cli.dump(shared(dump, described), cli.Style(False)).split())

        text = dump_of(DESKTOP, WITH_FREE_ONES)
        self.assertIn("Ranuras PCIe y M.2", text)
        self.assertIn("Según el firmware, quedan 3 ranuras libres: una x16 (a x4) y dos x1.", text)
        self.assertIn("WIDE_X16_2 x16 · × 4 · Libre, según el firmware", text)
        text = dump_of("5800x3d", SCHEMATIC)
        self.assertIn(_("board.slots.doubt"), text)
        self.assertNotIn("libres:", text)

    def test_a_name_carries_not_the_machines(self):
        from silux import privacidad

        found = shared(DESKTOP, WITH_FREE_ONES)
        found = dataclasses.replace(
            found, system=dataclasses.replace(found.system, hostname="la-torre-de-ana"),
            board_slots=(dataclasses.replace(found.board_slots[0], name="la-torre-de-ana X16"),))
        self.assertNotIn("ana", privacidad.anonymize(found).board_slots[0].name)

    def test_in_the_json(self):
        found = to_jsonable(shared(DESKTOP, WITH_FREE_ONES))
        self.assertEqual(found["board_slots"][1], {
            "name": "WIDE_X16_2", "form": "pcie", "size": 16, "lanes": 4, "generation": None,
            "state": "free", "confirmed": False, "address": None, "devices": []})
        self.assertEqual(to_jsonable(shared("5800x3d", SCHEMATIC))["board_slots_doubts"],
                         ["card_nowhere", "reference_names"])

    def test_in_the_short_report(self):
        self.assertIn("- Ranura WIDE_X16_2: pcie · tamaño 16 · carriles 4 · PCIe — · free"
                      " (según el firmware)",
                      report._board(shared(DESKTOP, WITH_FREE_ONES), True))
        self.assertIn("reference_names", report._board(shared("5800x3d", SCHEMATIC), True))

    def test_on_the_page(self):
        from tests import pantalla, qt

        qt.app()
        found = shared(NEWER, WITH_M2)
        with pantalla.Ventana(found) as window:
            window.select_section("Placa base")
            page = window.board_page
            self.assertTrue(page.slots_card.isVisible())
            self.assertEqual(page.slots_summary.text(), render.slots_summary(found.board_slots))
            rows = [[c.full_text() for c in row] for row in page.slots._cells]
            card = next(g for g in found.gpus if not g.built_in)
            self.assertEqual(rows[0], ["WIDE_X16_1", "x16", "PCIe 5.0 × 16", card.name])
            self.assertEqual(rows[1], ["WIDE_X16_2", render.DASH, "PCIe 4.0 × 4",
                                       "Libre, según el firmware"])
            self.assertEqual(page.slots._cells[1][1].toolTip(), _("board.slot.size.unknown"))
            self.assertEqual(rows[4], ["M2_2", "M.2", "× 4", "Libre, según el firmware"])
            self.assertIn(_("board.slots.shared"), page.slots_notes.text())
            self.assertFalse(page.pci_unread.isVisible())
            # Permissions gone (another snapshot): the card goes.
            window._on_sample(dataclasses.replace(found, board_slots=()))
            self.assertFalse(page.slots_card.isVisible())

    def test_on_the_page_when_it_isn_t_believed(self):
        from tests import pantalla, qt

        qt.app()
        with pantalla.Ventana(shared("5800x3d", SCHEMATIC)) as window:
            window.select_section("Placa base")
            page = window.board_page
            self.assertFalse(page.slots_card.isVisible())
            self.assertTrue(page.pci_unread.isVisible())
            page.pci_unread.set_abierto(True)
            self.assertTrue(page.doubtful_slots.isVisible())
            # «J91» still names the card's row: only that one isn't said.
            self.assertFalse(page.unnamed_slots.isVisible())

    def test_in_english(self):
        from silux import i18n

        with i18n.speaking("en"):
            self.assertEqual(
                render.slots_summary(shared(DESKTOP, WITH_FREE_ONES).board_slots),
                "According to the firmware, 3 slots are free: one x16 (at x4) and two x1.")


class TestWhatItCosts(unittest.TestCase):

    def test_the_bus_is_read_once(self):
        """Not again each sample, nor at all without the table."""
        from silux.collector import Collector
        from silux.providers.privileged_memory import PrivilegedMemory

        with _mounted(DESKTOP), \
                mock.patch.object(slots, "_read_bus", wraps=slots._read_bus) as reading:
            collector = Collector()
            try:
                collector.snapshot()
                reading.assert_not_called()
                provider = next(p for p in collector.providers if isinstance(p, PrivilegedMemory))
                provider.client = _Helper(table(WITH_FREE_ONES))
                provider.requested = True
                collector.invalidate()
                for _sample in range(3):
                    self.assertTrue(collector.snapshot().board_slots)
                reading.assert_called_once()
            finally:
                collector.close()


if __name__ == "__main__":
    unittest.main()
