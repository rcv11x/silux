"""The device tree: how the firmware of a machine without ACPI describes it.

Most ARM boards, and RISC-V's and POWER's, start with one. The kernel gives
each property as a file with its raw bytes: a text ends in a NUL, and a list
of texts has one after each.

Read through `/proc/device-tree`. It is a link to
`/sys/firmware/devicetree/base` today, but the kernel's ABI says to follow the
link, whose target may change (Documentation/ABI/testing/sysfs-firmware-ofw).

Only what every board of a model shares is read: `model`, `compatible` and
`chassis-type`. The tree also holds the board's serial number and its network
addresses, which Silux never asks for (`volcado.DEVICE_TREE_KEPT`).
"""

from __future__ import annotations

import dataclasses
import os
import re
from typing import Optional

from .. import db, sysroot
from ..i18n import _
from ..model import Board, Need
from .base import Draft, Provider, read_text
from .dmi import SYS_DMI, DmiBoard

DEVICE_TREE = "/proc/device-tree"

# The root node's `chassis-type` (Devicetree Specification, 3.2: 0.4's and
# what its main branch has added since), as the keys `dmi.CHASSIS_TYPES` gives
# SMBIOS's. The ones without one (a server, a phone, an embedded board) are
# left unsaid.
CHASSIS_TYPES = {
    "desktop": "chassis.desktop", "laptop": "chassis.laptop",
    "convertible": "chassis.convertible", "all-in-one": "chassis.aio",
    "tablet": "chassis.tablet", "handheld": "chassis.handheld",
}


def is_described() -> bool:
    """Whether a device tree describes this machine: its root says what it is
    compatible with. The folder alone doesn't: the kernel makes it with
    CONFIG_OF on any machine, an arm64 server started with ACPI or x86's empty
    root too (drivers/of/base.c, of_core_init; drivers/of/empty_root.dts)."""
    return os.path.isfile(sysroot.path(f"{DEVICE_TREE}/compatible"))


def stands_in_for_dmi() -> bool:
    """Whether the device tree is all the firmware says of this machine: no
    SMBIOS table, and so no memory modules, BIOS or chassis to read, with
    permissions or without. A laptop may have both."""
    return is_described() and not os.path.isdir(sysroot.path(SYS_DMI))


def _texts(name: str) -> tuple[str, ...]:
    raw = read_text(f"{DEVICE_TREE}/{name}") or ""
    return tuple(text for part in raw.split("\x00") if (text := part.strip()))


def model() -> Optional[str]:
    """Which machine it is, as its maker writes it: «Raspberry Pi 4 Model B
    Rev 1.4»."""
    return next(iter(_texts("model")), None)


def compatible() -> tuple[str, ...]:
    """What the machine is, from the most exact to the most general, each as
    «maker,model»: «raspberrypi,3-model-b-plus», «brcm,bcm2837»."""
    return _texts("compatible")


def _board_maker(entries: tuple[str, ...], soc: Optional[str]) -> Optional[str]:
    """Who makes the machine, by the prefix of its first entry. The kernels of
    some chips' makers write their own there for everybody's boards, an Orange
    Pi's «rockchip,rk3588s-orangepi-5-pro»: with the same one as its SoC, only
    where the machine's name says it too («NVIDIA Jetson AGX Orin»)."""
    if not entries:
        return None
    maker, prefix = db.device_tree_vendor(entries[0]), entries[0].partition(",")[0]
    if maker is None or soc is None or prefix != soc.partition(",")[0]:
        return maker
    words = set(re.findall(r"\w+", (model() or "").lower()))
    return maker if words & {prefix.lower(), re.split(r"\W", maker.lower())[0]} else None


def maker_of(device: str) -> Optional[str]:
    """Who designed a device of the chip, by the last entry of its node's
    `compatible`: from the chip's own to the design it is of, an RK3588's
    «rockchip,rk3588-mali», «arm,mali-valhall-csf»."""
    entries = [text for part in (read_text(f"{device}/of_node/compatible") or "").split("\x00")
               if (text := part.strip())]
    return db.device_tree_vendor(entries[-1]) if entries else None


def sockets() -> Optional[int]:
    """How many processors `cpu-map` has: its `socketN` nodes, or one where it
    has none, as `parse_socket` counts them (drivers/base/arch_topology.c,
    Linux 7.4). Before 6.0 the kernel gave each cluster as a package, and an
    RK3588 had three. None where nothing maps them."""
    try:
        nodes = os.listdir(sysroot.path(f"{DEVICE_TREE}/cpus/cpu-map"))
    except OSError:
        return None
    return sum(node.startswith("socket") for node in nodes) or 1


def _made_from_the_tree(board: Board, entries: tuple[str, ...]) -> bool:
    """Whether the SMBIOS table names the machine with the device tree's words.
    U-Boot, which starts most boards, makes one from it for UEFI: the maker is
    the prefix of `compatible`, «raspberrypi», and the product is `model`
    (`sysinfo_to_dt`, lib/smbios.c, U-Boot 2026.07)."""
    prefix, name = entries[0].partition(",")[0] if entries else "", model()
    return bool(prefix and name) and prefix in (board.system_vendor, board.vendor) \
        and name in (board.system_name, board.name)


class DeviceTreeBoard(Provider):
    """The machine and its SoC. After `DmiBoard`, and only for what the DMI
    left empty: where both name the machine, SMBIOS is the more detailed."""

    name = "device-tree"
    provides = "board"
    static = True

    def available(self) -> bool:
        return is_described()

    def unavailable_reason(self):
        return None                  # `DmiBoard` says what is missing

    def collect(self, draft: Draft) -> None:
        draft.capabilities.add("device-tree")
        entries, board = compatible(), draft.board
        soc = db.device_tree_soc(entries)
        found = {"device_tree": entries, "soc": soc,
                 "soc_vendor": db.device_tree_vendor(soc) if soc else None}
        if not (board.name or board.system_name) or _made_from_the_tree(board, entries):
            # A table with the tree's words and no more is still a table: its
            # BIOS is told, and what it left unfilled.
            found |= {"name": model(), "whole_name": True,
                      "named_by_device_tree": stands_in_for_dmi(),
                      "vendor": _board_maker(entries, soc),
                      "system_name": None, "system_vendor": None}
        if not board.chassis:
            found["chassis"] = CHASSIS_TYPES.get(next(iter(_texts("chassis-type")), ""))
        if stands_in_for_dmi():
            # U-Boot and others start Linux by UEFI with no SMBIOS table. No
            # UEFI here isn't an old BIOS, so nothing is said of it.
            uefi, bits = DmiBoard._firmware()
            found |= {"firmware_uefi": uefi or None, "firmware_bits": bits,
                      "secure_boot": DmiBoard._secure_boot(), "tpm_version": DmiBoard._tpm(),
                      "tpm_offered": DmiBoard._tpm_offered()}
            draft.resolve("board")
            draft.note("board", Need.PLATFORM, _("prov.devicetree.nodmi"),
                       _("prov.devicetree.nodmi.hint"))
        draft.board = dataclasses.replace(board, **found)
