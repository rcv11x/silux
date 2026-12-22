"""The board's PCIe and M.2 slots: what each one is, what it carries and
which ones are free.

Only the firmware's table (SMBIOS type 9, root-only) lists the slots: a port
of the PCI bus with nothing behind it can be a free slot or a place the board
never wired, and the bit that tells them apart, the PCIe capability's «Slot
Implemented», is past the 64 bytes of configuration space anyone but root can
read. And that table lies often: many boards ship their chipset's reference
design's, with slots that aren't there, or the same address in every one.

So the table is only believed where the PCI bus agrees with all of it, and a
single thing that doesn't agree drops it whole (`judge`): a firmware that gets
one slot wrong is no source for the ones nothing can check. Only a card or a
drive the table has nowhere leaves what the bus does confirm, and then no slot
is said to be free. What was found on other machines is in `REASONS`.
"""

from __future__ import annotations

import dataclasses
import glob
import os
import pathlib
import re
from collections import Counter
from typing import Iterable, Optional

from .. import pciids, render, sysroot
from ..model import BoardSlot, PcieLink
from ..pci_address import is_pci_name
from .base import (
    Draft,
    Provider,
    frozen_gpu,
    is_suspended,
    is_virtual_machine,
    read_hex,
    read_int,
    read_text,
)
from .dmi import PORTABLE_CHASSIS
from .drm import _SPEED, PCIE_WIDTHS, VENDORS

DEVICES = "/sys/bus/pci/devices"
DMI_ENTRIES = "/sys/firmware/dmi/entries"
INTEL = 0x8086
AMD = 0x1022                                 # the processor's and the chipset's; a Radeon is 0x1002

# Why a table isn't believed.
REASONS = (
    "not_looked_for",      # a laptop or a virtual machine
    "no_list",             # the firmware lists no PCIe or M.2 slot
    "reference_names",     # «J99»: a connector of the reference design, not the board's name
    "used_but_empty",      # in use, where there is nothing
    "free_but_taken",      # free, with a device in it
    "on_the_processor",    # a slot at an address of bus 0 that is no port: 00:00.0, the iGPU's
    "same_address",        # two slots in one place
    "is_the_chipset",      # a «slot» with the chipset's own controllers behind it
    "soldered",            # a slot whose card is a chip of the board, its network's
    "too_wide",            # a card on more lanes than its slot's length: another's name
    "split",               # a slot dealt out among several drives, of which it gives one
    "not_an_m2",           # an M.2 with a PCI network card in it, or the like
    "wifi_elsewhere",      # the Wi-Fi card in another slot, and its own said to be free
    "no_usage",            # «other» or «unknown» as its usage, or no name
    "gpu_nowhere",         # a graphics card that is in none of its slots
    "card_nowhere",        # any other that may be one, with a PCIe slot said to be free
    "nvme_nowhere",        # an NVMe drive in none, with a place for it said to be free
    "nothing_checks",      # not one slot in use that the bus confirms
)
# Those that say nothing against the slots in use, only that one of the others
# isn't free.
ONLY_NOT_FREE = frozenset(("card_nowhere", "nvme_nowhere"))

# What boards carry soldered on a lane of their own: network, USB, SATA, IDE,
# FireWire and card readers, some of these with no class (ff00). USB and
# Thunderbolt chips (0880, the part of one that isn't USB) take up to four.
_BOARD_CHIPS = ("0200", "0c03", "0106", "0101", "0c00", "0805", "0880", "ff00")
_WIDE_BOARD_CHIPS = ("0c03", "0880")
# ASPEED and Matrox: the display chips a server has soldered.
_SERVER_DISPLAYS = (0x1A03, 0x102B)
# A connector of a schematic, not a name printed on a board anyone can buy.
_REFERENCE = re.compile(r"\s*J\d")
# What the names printed on boards have in common, and a schematic's anywhere
# in the name: «J99», «JMD9:M.9».
_ON_THE_BOARD = re.compile(r"pci|pex|m\.?2(?!\d)|ngff|nvme|u\.?2(?!\d)|ocp|mezz|riser|slot"
                           r"|wi-?fi|wlan", re.I)
_ON_THE_SCHEMATIC = re.compile(r"(?<![a-z0-9])I?J[a-z]{0,3}\d", re.I)
# The sizes a slot's name says: «SLOT_X16_2», «16X», «X4 (IN X8)».
_WIDTH_IN_NAME = re.compile(r"[xX](\d{1,2})(?!\d)|(?<![\d.])(\d{1,2})[xX](?!\d)")
_M2_IN_NAME = re.compile(r"m\.?2(?!\d)", re.I)
_PCIE_NUMBER = re.compile(r"pcie_?\d", re.I)
_DRIVE_SLOT = re.compile(r"m\.?2|ssd|nvme|ngff", re.I)
_WIFI_BOARD = re.compile(r"wi-?fi|(?<![a-z])a[cx](?![a-z0-9])", re.I)
_WIFI_SLOT = re.compile(r"wlan|wi-?fi|wireless|(?<![a-z])bt(?![a-z])", re.I)


def _device(address: str) -> str:
    """A PCI address without its function: «0000:0c:00»."""
    return address.rpartition(".")[0]


def printed_name(raw: Optional[str]) -> Optional[str]:
    """A slot's name if it is of those printed on the board or in its manual
    («PCIEX16_1», «M2_1», «SLOT 3»), or None: a schematic's («J99») or a lone
    «X9» tells no one where to look. Some firmware ends its parts with
    semicolons."""
    name = " · ".join(part.strip() for part in (raw or "").split(";") if part.strip())
    if not _ON_THE_BOARD.search(name) or _ON_THE_SCHEMATIC.search(name):
        return None
    return name


@dataclasses.dataclass(frozen=True)
class PciNode:
    """A device of the PCI bus, by what tells whether it sits in a slot."""

    parent: Optional[str]                    # the bridge above it; None on the root bus
    pci_class: str = ""                      # "0604"
    vendor: Optional[int] = None
    max_width: Optional[int] = None
    max_gts: Optional[float] = None
    current_width: Optional[int] = None
    built_in: bool = False                   # integrated graphics
    subsystem_vendor: Optional[int] = None   # who made the card, or the board it is on
    conventional: bool = False               # PCI, not PCI Express: it has no link
    asleep: bool = False                     # and so its link not read, to let it be
    # The NVMe drives a SATA controller keeps to itself: Intel's RST mode.
    hidden_drives: int = 0

    @property
    def is_bridge(self) -> bool:
        return self.pci_class == "0604"


class PciTree:
    """The bus as `judge` asks about it: what is a port and what is behind."""

    def __init__(self, nodes: dict[str, PciNode]) -> None:
        self.nodes = nodes
        self._children: dict[str, list[str]] = {}
        for address, node in sorted(nodes.items()):
            if node.parent is not None:
                self._children.setdefault(node.parent, []).append(address)
        # Who made the board: what the processor's and the chipset's own
        # devices, on the root bus, give as their subsystem's vendor. Left at
        # the chip's maker it says nothing.
        self.board_vendors = {n.subsystem_vendor for n in nodes.values()
                              if n.parent is None and n.subsystem_vendor != n.vendor
                              } - {None, 0}
        # The machine's only wired network, if it has just one.
        wired = [a for a, n in sorted(nodes.items()) if n.pci_class == "0200"]
        self._only_network = wired[0] if len({_device(a) for a in wired}) == 1 else None

    def depth(self, address: str) -> int:
        depth, parent = 1, self.nodes[address].parent
        while parent in self.nodes:
            depth, parent = depth + 1, self.nodes[parent].parent
        return depth

    def is_port(self, address: str) -> bool:
        """Whether a bridge is the board's end of a link, not a card's.

        PCIe alternates them: a root port, the upstream port of the switch
        below it, that switch's downstream ports… so the board's end of a
        link is always at an odd depth.
        """
        return self.nodes[address].is_bridge and self.depth(address) % 2 == 1

    def behind(self, address: str) -> list[str]:
        """Everything below a bridge, at any depth."""
        found, pending = [], list(self._children.get(address, ()))
        while pending:
            child = pending.pop(0)
            found.append(child)
            pending.extend(self._children.get(child, ()))
        return found

    def in_slot(self, address: str) -> tuple[Optional[str], list[str]]:
        """The port of the slot at an address, and what the slot holds.

        Some firmware writes the port's address and some the card's, whose
        functions all share the slot.
        """
        if self.is_port(address):
            return address, self.behind(address)
        port = self.nodes[address].parent
        return port, self.behind(port) if port in self.nodes else []

    def known_as(self, address: Optional[str]) -> Optional[str]:
        """The address of the device there, or None with none. A card without
        that function is there by another of its own. On the root bus each
        function is a device apart."""
        if address is None or address in self.nodes:
            return address
        device = _device(address)
        return next((a for a, node in sorted(self.nodes.items())
                     if node.parent is not None and _device(a) == device), None)

    def soldered(self, held: Iterable[str], one_lane: bool) -> bool:
        """Whether what a slot holds is a chip of the board: of a kind boards
        carry, on one lane (its own or the slot's), and marked as the board's
        maker's.

        The mark alone doesn't tell: whoever makes the machine or the board
        makes cards for it too, on more lanes or of other kinds. Without the
        mark, one still at the chip's maker's may be either; but a board has a
        network of its own, and the only one there is is that.
        """
        devices = [(a, self.nodes[a]) for a in held if not self.nodes[a].is_bridge]
        return bool(devices) and all(
            d.pci_class in _BOARD_CHIPS and (
                one_lane or (d.max_width or 1) == 1 or d.pci_class in _WIDE_BOARD_CHIPS)
            and (d.subsystem_vendor in self.board_vendors
                 or a == self._only_network and d.subsystem_vendor in (None, 0, d.vendor))
            for a, d in devices)

    def split(self, port: str, lanes: int) -> bool:
        """Whether a slot of the processor's with that many lanes has them
        dealt out among several drives, told by its port being left with four
        or fewer and another of the same device having a drive too. What is
        on each part, and whose slot the other is, the bus doesn't say."""
        node = self.nodes[port]
        return (lanes >= 8 and node.parent is None and 0 < (node.max_width or 0) <= 4
                and any(self.nodes[a].pci_class == "0108"
                        for other in self.nodes if other != port and _device(other) == _device(port)
                        for a in self.behind(other)))

    def on_long_slots_lanes(self, node: PciNode) -> bool:
        """Whether a device hangs from one of the ports an Intel processor
        has for its long slots, devices 1 to 3 of a root bus, which a slot
        split for a card with a drive uses too. Its M.2 is on another, 6."""
        port = node.parent
        while port in self.nodes and self.nodes[port].parent is not None:
            port = self.nodes[port].parent
        return (port in self.nodes and self.nodes[port].vendor == INTEL
                and 1 <= int(port[-4:-2], 16) <= 3)

    def may_be_a_card(self, node: PciNode) -> bool:
        """Whether a device in none of the slots may be a card in one of them.

        Not the processor's or the chipset's own, a PCI one, or a chip the
        board's maker marked. One it left with the chip's maker's mark may be
        either, and counts as a card. An NVMe drive and a Wi-Fi card don't:
        they are most often in an M.2 the table leaves out.
        """
        return not (node.is_bridge or node.parent is None or node.conventional
                    or node.vendor == AMD or node.pci_class in ("0108", "0280")
                    or node.pci_class.startswith("03") and node.vendor in _SERVER_DISPLAYS
                    or node.subsystem_vendor in self.board_vendors)


@dataclasses.dataclass(frozen=True)
class _Place:
    """A slot of the table, with where the bus has it."""

    raw: dict
    port: Optional[str] = None
    holds: tuple[str, ...] = ()


def _is_wifi_slot(raw: dict) -> bool:
    return raw["form"] in ("m2_wifi", "Mini PCIe") or bool(_WIFI_SLOT.search(raw["name"] or ""))


def _is_drive_slot(raw: dict) -> bool:
    return not _is_wifi_slot(raw) and (raw["form"] in ("m2", "U.2", "E1", "E3")
                                       or bool(_DRIVE_SLOT.search(raw["name"] or "")))


def judge(table: Iterable[dict], tree: PciTree) -> tuple[list[_Place], set[str]]:
    """The table's slots placed on the bus, and why not to believe it: an
    empty set when nothing contradicts it."""
    places, reasons, addresses = [], set(), Counter()
    for raw in table:
        name, address, usage = raw["name"], raw["address"], raw["usage"]
        if not name or usage is None:
            reasons.add("no_usage")
        if name and _REFERENCE.match(name):
            reasons.add("reference_names")
        found = [a for a in map(tree.known_as, (address, *raw["peers"])) if a]
        if not found:
            # A free slot often has an address nothing answers at; one in use
            # can't.
            if usage == "used":
                reasons.add("used_but_empty")
            places.append(_Place(raw))
            continue
        if any(tree.nodes[a].parent is None and not tree.is_port(a) for a in found):
            reasons.add("on_the_processor")
            places.append(_Place(raw))
            continue
        # One port, or several where the slot is split: a card with four
        # drives on ×4 each.
        ports = dict(map(tree.in_slot, found))
        addresses.update(list(ports))
        port, holds = next(iter(ports)), [a for held in ports.values() for a in held]
        if usage == "used" and not holds:
            reasons.add("used_but_empty")
        if usage != "used" and holds:
            reasons.add("free_but_taken")
        if any(tree.nodes[a].vendor == AMD and tree.nodes[a].pci_class in ("0106", "0c03")
               for a in holds):
            reasons.add("is_the_chipset")
        # Not in an M.2: a Wi-Fi module comes with the board's mark.
        if name and _form(raw) == "pcie" and tree.soldered(
                holds, 1 in (raw["lanes"], tree.nodes[port].max_width if port else None)):
            reasons.add("soldered")
        if name and _form(raw) == "pcie" and port and not raw["peers"]:
            longest = max(_widths_in_name(raw) | {raw["size"] or 0})
            if 0 < longest < (tree.nodes[port].current_width or 0):
                reasons.add("too_wide")
            if tree.split(port, max(longest, raw["lanes"] or 0)):
                reasons.add("split")
        # Drives (01), and a Wi-Fi card or an accelerator (12) in some.
        if name and _form(raw) == "m2" and holds and not any(
                node.pci_class[:2] in ("01", "12") or node.pci_class == "0280"
                for node in map(tree.nodes.get, holds)):
            reasons.add("not_an_m2")
        places.append(_Place(raw, port, tuple(holds)))
    if any(_is_wifi_slot(p.raw) and p.raw["usage"] == "free" for p in places) and any(
            not _is_wifi_slot(p.raw) and any(tree.nodes[a].pci_class == "0280" for a in p.holds)
            for p in places):
        reasons.add("wifi_elsewhere")
    if any(times > 1 for times in addresses.values()):
        reasons.add("same_address")
    if not any(p.raw["usage"] == "used" and p.holds for p in places):
        reasons.add("nothing_checks")
    reasons |= _left_out(places, tree)
    return places, reasons


def has_wifi_in_its_name(board: Optional[str]) -> bool:
    """«… (WI-FI)», «…-ITX/ac»: the maker's way to say a board comes with it,
    the only one in the firmware."""
    return bool(_WIFI_BOARD.search(board or ""))


def _in_no_slot(places: list[_Place], tree: PciTree) -> list[PciNode]:
    """The devices in none of the table's slots, integrated graphics and the
    functions beside them, an APU's sound among them, aside."""
    held = {address for place in places for address in place.holds}
    built_in = {_device(a) for a, node in tree.nodes.items() if node.built_in}
    return [node for address, node in tree.nodes.items()
            if address not in held and _device(address) not in built_in]


def _left_out(places: list[_Place], tree: PciTree) -> set[str]:
    """What goes in a slot and is in none of the table's, where that makes a
    slot said to be free a doubtful one."""
    free = [p.raw for p in places if p.raw["usage"] == "free"]
    free_for_cards = any(raw["name"] and _form(raw) not in ("m2", "m2_wifi") for raw in free)
    reasons = set()
    for node in _in_no_slot(places, tree):
        if (node.pci_class.startswith("03") and node.parent is not None
                and (node.asleep or (node.max_width or 0) >= 4)):
            reasons.add("gpu_nowhere")
        elif free_for_cards and tree.may_be_a_card(node):
            reasons.add("card_nowhere")
        if ((node.pci_class == "0108" or node.hidden_drives)
                and any(map(_is_drive_slot, free))
                or node.pci_class == "0108" and free_for_cards and tree.on_long_slots_lanes(node)):
            reasons.add("nvme_nowhere")
    return reasons


def _form(raw: dict) -> str:
    """The slot's form: an M.2 often has a PCIe slot's type, and only its name
    tells («M2_1»). Not one that names both («PCIE9_M2_9»)."""
    if raw["form"] not in ("pcie", "m2"):
        return raw["form"]
    if raw["form"] == "pcie" and (not _M2_IN_NAME.search(raw["name"])
                                  or _PCIE_NUMBER.search(raw["name"])):
        return "pcie"
    return "m2_wifi" if _is_wifi_slot(raw) else "m2"


def _widths_in_name(raw: dict) -> set[int]:
    return {int(a or b) for a, b in _WIDTH_IN_NAME.findall(raw["name"])} & PCIE_WIDTHS


def _size(raw: dict) -> Optional[int]:
    """The slot's physical size in lanes, or None when it isn't clear. The
    name printed on the board is the connector's: an x16 one wired at x4 is
    often given as an «x4» slot and called «SLOT_X16_2»."""
    if _form(raw) != "pcie":
        return None
    in_name = _widths_in_name(raw)
    size = raw["size"]
    if size is None:
        # A type with no size of its own means «as wide as its lanes», but
        # firmware uses it for any slot: only where that can't be otherwise.
        size = raw["lanes"] if raw["lanes"] == 16 or raw["lanes"] in in_name else None
    elif in_name and size < max(in_name):
        return max(in_name)
    return size if not in_name or size in in_name else None


def _declared_lanes(raw: dict) -> Optional[int]:
    """The table's lanes, unless they may be the connector's length: then only
    where they can't be, one lane or fewer than its name says."""
    lanes = raw["lanes"]
    if (not raw["lanes_or_size"] or _form(raw) != "pcie" or lanes is None or lanes == 1
            or lanes < max(_widths_in_name(raw), default=0)):
        return lanes
    return None


def _lanes(raw: dict, port: Optional[PciNode]) -> Optional[int]:
    """The slot's lanes: those its port has now, or the table's.

    The port's change with what is in the slot next to it (×16 becomes ×8 and
    ×8), and can be more than the ones that reach the connector, which only
    the table knows; unless the card already runs on more than those. Split
    into several ports, one of them doesn't give the slot's.
    """
    declared, wired = _declared_lanes(raw), port.max_width if port else None
    if raw["peers"]:
        return declared
    if wired is None or declared is None:
        return wired or declared
    if declared < wired and (port.current_width or 0) > declared:
        return wired
    return min(declared, wired)


def board_slots(table: list[dict], tree: PciTree, names: dict[str, str],
                sata_ssd: bool = False, wifi_board: bool = False,
                ) -> tuple[tuple[BoardSlot, ...], frozenset[str]]:
    """The slots to show, the free ones first and the taken last, and why
    there are none, or none free, if the table isn't believed.

    `names` is what to call each device that isn't a bridge, by address;
    `sata_ssd`, whether there is a SATA SSD, which may be in an M.2 slot the
    firmware, looking only at PCIe, calls free; `wifi_board`, whether the
    board comes with Wi-Fi.
    """
    places, reasons = judge(table, tree)
    if reasons - ONLY_NOT_FREE:
        return (), frozenset(reasons)
    # Boards with Wi-Fi often leave its M.2 out of the table, so one in no
    # slot doesn't drop it; but it may be in an M.2 said to be free, Intel's
    # CNVi too, half of it a module there the firmware doesn't see. And a card
    # in any slot, unless the board has Wi-Fi of its own and doesn't list it.
    wifi = [node for node in _in_no_slot(places, tree) if node.pci_class == "0280"
            and (node.parent is None or not node.conventional)]
    wifi_cards = sum(node.parent is not None for node in wifi)
    the_boards = wifi_board and not any(_is_wifi_slot(place.raw) for place in places)
    in_any_slot = wifi_cards > (1 if the_boards else 0)
    slots = []
    for place in places:
        raw = place.raw
        port = tree.nodes.get(place.port) if place.port else None
        why = None
        if raw["usage"] == "unavailable":
            why = "unavailable"
        elif raw["usage"] == "free":
            if reasons:
                why = "unlisted"
            elif sata_ssd and _is_drive_slot(raw):
                why = "sata"
            elif (wifi and _form(raw) in ("m2", "m2_wifi", "Mini PCIe")
                  or in_any_slot and port is None):
                why = "wifi"
        state = "unknown" if why else raw["usage"]
        measured = PcieLink(max_speed_gts=port.max_gts).max_generation if port else None
        devices = _devices(place, tree, names)
        slots.append(BoardSlot(
            name=printed_name(raw["name"]), form=_form(raw),
            size=_size(raw), lanes=_lanes(raw, port), generation=measured or raw["generation"],
            state=state, why=why, confirmed=why is None and port is not None,
            address=raw["address"] if raw["address"] in tree.nodes else None,
            devices=tuple(devices.values()), device_addresses=tuple(devices)))
    slots.sort(key=lambda slot: ("free", "unknown", "used").index(slot.state))
    return tuple(slots), frozenset(reasons)


def _devices(place: _Place, tree: PciTree, names: dict[str, str]) -> dict[str, str]:
    """What the slot carries, address and name, once per device: a graphics
    card isn't also its sound and its USB-C controller."""
    devices = [a for a in place.holds if not tree.nodes[a].is_bridge]
    # An Arc's sound is a device of its own, behind the card's switch.
    graphics = any(tree.nodes[a].pci_class.startswith("03") for a in devices)
    found: dict[str, str] = {}
    for address in devices:
        if (address in names and not (graphics and tree.nodes[address].pci_class == "0403")
                and _device(address) not in map(_device, found)):
            found[address] = names[address]
    return found


class BoardSlots(Provider):
    """The slots, once the firmware's table is read (`PrivilegedMemory`).

    Without permissions it only finds out where they would bring nothing. The
    slots don't change while Silux runs, so they are worked out again only
    when what they depend on does.
    """

    name = "slots"
    provides = "board_slots"

    def __init__(self) -> None:
        self._known_for: Optional[tuple] = None
        self._answer: tuple = ((), frozenset())
        self._listed: Optional[bool] = None

    def collect(self, draft: Draft) -> None:
        draft.board_slots, draft.board_slots_doubts = self._slots(draft)
        if not draft.board_slots:
            # Nor are its names to be believed, in the list of devices.
            draft.pci_devices = [d if d.slot_name is None else dataclasses.replace(d, slot_name=None)
                                 for d in draft.pci_devices]

    def _slots(self, draft: Draft) -> tuple[tuple[BoardSlot, ...], frozenset[str]]:
        # Laptops' tables list the chipset's ports, not slots anyone can
        # reach; a virtual machine's are its hypervisor's.
        # Some laptops give another chassis; none runs without its battery.
        if (draft.board.chassis in PORTABLE_CHASSIS or draft.batteries
                or is_virtual_machine(draft)):
            return (), frozenset(("not_looked_for",))
        if draft.board_slot_table is None:
            if self._listed is None:
                self._listed = _lists_slots()
            return (), frozenset() if self._listed else frozenset(("no_list",))
        if not draft.board_slot_table:
            return (), frozenset(("no_list",))
        sata_ssd = any(d.transport == "sata" and d.rotational is False and not d.removable
                       for d in draft.disks)
        # As the page's table of PCI devices names them.
        own = {d.slot: d.name if d.kind in ("gpu", "nvme") else render.with_maker(d.vendor, d.name)
               for d in draft.pci_devices if d.name}
        built_in = frozenset(g["pci_slot"] for g in draft.gpus
                             if g.get("pci_slot") and frozen_gpu(g).built_in)
        # A card asleep hides its slot's lanes: read again once it wakes up.
        asleep = tuple(bool(g.get("suspended")) for g in draft.gpus)
        depends_on = (tuple(tuple(raw.items()) for raw in draft.board_slot_table),
                      tuple(own.items()), built_in, sata_ssd, asleep)
        if depends_on != self._known_for:
            nodes = _read_bus(built_in)
            self._answer = board_slots(draft.board_slot_table, PciTree(nodes),
                                       _names(nodes, own), sata_ssd,
                                       has_wifi_in_its_name(draft.board.name))
            self._known_for = depends_on
        return self._answer


def _lists_slots() -> bool:
    """Whether the firmware's table has any slot, or may have. Without
    permissions the kernel shows what each structure is, by its folder's name
    («9-0»), but not what it says; and only with its dmi-sysfs module."""
    try:
        structures = os.listdir(sysroot.path(DMI_ENTRIES))
    except OSError:
        return True
    return not structures or any(name.startswith("9-") for name in structures)


def _read_bus(built_in: frozenset[str]) -> dict[str, PciNode]:
    nodes = {}
    for path in glob.glob(os.path.join(sysroot.path(DEVICES), "*")):
        address = os.path.basename(path)
        if not is_pci_name(address):
            continue
        node = pathlib.Path(path).resolve()
        above = node.parent.name
        # The link's files wake a sleeping device since Linux 6.18.
        asleep = is_suspended(node)
        width = None if asleep else read_int(f"{node}/max_link_width")
        current = None if asleep else read_int(f"{node}/current_link_width")
        speed = None if asleep else _SPEED.search(read_text(f"{node}/max_link_speed") or "")
        nodes[address] = PciNode(
            parent=above if is_pci_name(above) else None,
            pci_class=(read_text(f"{node}/class") or "")[2:6], vendor=read_hex(f"{node}/vendor"),
            max_width=width if width in PCIE_WIDTHS else None,
            max_gts=float(speed.group(1)) if speed else None,
            current_width=current if current in PCIE_WIDTHS else None,
            built_in=address in built_in,
            subsystem_vendor=read_hex(f"{node}/subsystem_vendor"),
            # The kernel gives a link's files only to what has one.
            conventional=not asleep and not (node / "max_link_width").exists(),
            asleep=asleep,
            # Counted by the ahci driver when it binds (drivers/ata/ahci.c).
            hidden_drives=read_int(f"{node}/remapped_nvme") or 0)
    return nodes


def _names(nodes: dict[str, PciNode], own: dict[str, str]) -> dict[str, str]:
    """What to call each device: its name on its page, or `pci.ids`' for what
    no page lists (a capture card, a RAID controller)."""
    ids = {address: (node.vendor, read_hex(f"{sysroot.path(DEVICES)}/{address}/device"))
           for address, node in nodes.items() if not node.is_bridge and address not in own}
    known = pciids.lookup([pair for pair in ids.values() if None not in pair])
    names = dict(own)
    for address, pair in ids.items():
        vendor, model = known.get(pair, (None, None))
        vendor = vendor or VENDORS.get(pair[0])
        if name := (render.with_maker(vendor, model) or render.maker(vendor)):
            names[address] = name
    return names
