"""The names of the network cards a board carries, which neither pci.ids nor
usb.ids has: a Raspberry Pi's Wi-Fi hangs from an SD bus, its Ethernet is a
USB device usb.ids doesn't list, and most boards' is inside the chip.

By this order, the running system's word before a table of ours:

- an SDIO card, by its two numbers: systemd's own list
  (`20-sdio-vendor-model.hwdb`), and what it lacks, by the kernel's
  (`db.sdio_card`);
- a USB one, by its two numbers, as the driver that takes it calls them
  (`db.usb_network_card`);
- one inside the chip: the chip its cable goes to, the PHY, by the name of
  its driver, which the kernel gives in sysfs («RTL8211F Gigabit Ethernet»;
  `phy_sysfs_create_links` in drivers/net/phy/phy_device.c, Linux 7.4).

Only where a device tree describes the machine.
"""

from __future__ import annotations

import os
import pathlib
import re
from typing import Optional

from .. import db, sysroot
from . import devicetree
from .base import read_hex

# udev's folders, the administrator's first (hwdb(7)).
HWDB = tuple(f"{folder}/hwdb.d/20-sdio-vendor-model.hwdb"
             for folder in ("/etc/udev", "/usr/lib/udev", "/lib/udev"))
_MATCH = re.compile(r"sdio:c\*v([0-9A-F]{4})(?:d([0-9A-F]{4}))?\*$")
# The kernel's drivers for a PHY none of its own knows (phy_device.c and
# phy-c45.c): not the name of a chip.
_GENERIC_PHY = re.compile(r"Generic\b", re.IGNORECASE)


def _hwdb(vendor: int, device: int) -> Optional[tuple[str, str]]:
    """Maker and model by systemd's list, or None if it lacks either."""
    for path in HWDB:
        try:
            text = pathlib.Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        maker = model = None
        numbers: Optional[re.Match] = None
        for line in text.splitlines():
            if not line.startswith(" "):
                numbers = _MATCH.match(line)
            elif numbers and int(numbers[1], 16) == vendor:
                key, _sep, value = line.strip().partition("=")
                value = value.split("  #")[0].strip()
                if key == "ID_VENDOR_FROM_DATABASE" and not numbers[2]:
                    maker = value
                elif (key == "ID_MODEL_FROM_DATABASE" and numbers[2]
                      and int(numbers[2], 16) == device):
                    model = value
        return (maker, model) if maker and model else None
    return None


def _sdio(device: pathlib.Path) -> dict:
    vendor, number = read_hex(device / "vendor"), read_hex(device / "device")
    if vendor is None or number is None:
        return {}
    key = f"{vendor:04x}:{number:04x}"
    if found := sysroot.recorded("sdioids", key, lambda: list(_hwdb(vendor, number) or ())):
        return {"vendor": found[0], "model": found[1]}
    if found := db.sdio_card(vendor, number):
        return {"vendor": found[0], "model": found[1], "model_source": "kernel"}
    return {}


def usb_model(vendor: Optional[int], product: Optional[int]) -> Optional[str]:
    """What the kernel calls a USB network card usb.ids has no name for."""
    if vendor is None or product is None or not devicetree.is_described():
        return None
    return db.usb_network_card(vendor, product)


def named(base: pathlib.Path, known: dict) -> dict:
    """What is known of the card behind this interface, with its model where
    it lacked one."""
    device = base / "device"
    if known.get("model") or not device.exists() or not devicetree.is_described():
        return known
    if "usb_port" in known:
        card = device.resolve().parent
        model = usb_model(read_hex(card / "idVendor"), read_hex(card / "idProduct"))
        return {**known, "model": model, "model_source": "kernel"} if model else known
    if os.path.basename(os.path.realpath(device / "subsystem")) == "sdio":
        return {**known, **_sdio(device)}
    try:
        phy = os.path.basename(os.readlink(base / "phydev" / "driver"))
    except OSError:
        return known
    if not phy or _GENERIC_PHY.match(phy):
        return known
    return {**known, "model": phy, "model_source": "phy"}


def is_the_boards_card(node: str, interfaces: list[str]) -> bool:
    """Whether a USB device is a network card soldered to the board: the
    device tree has a node for it, and the kernel made an interface of it."""
    return os.path.lexists(sysroot.path(f"{node}/of_node")) and any(
        os.path.isdir(os.path.join(interface, "net")) for interface in interfaces)
