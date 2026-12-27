"""The names of the network cards a board carries, which neither pci.ids nor
usb.ids has: a Raspberry Pi's Wi-Fi hangs from an SD bus, its Ethernet is a
USB device usb.ids doesn't list, and most boards' is inside the chip.

By this order, the running system's word before a table of ours:

- an SDIO card, by its two numbers: systemd's own list
  (`20-sdio-vendor-model.hwdb`), and what it lacks, by the kernel's
  (`db.sdio_card`). Not a Broadcom one, whose numbers don't say which chip it
  is: by the firmware its driver loaded (`_broadcom_chip`), or by none; nor a
  Texas Instruments one, whose chips share a number (`TI_DRIVER`);
- a USB one, by its two numbers, as the driver that takes it calls them
  (`db.usb_network_card`);
- one inside the chip: the chip its cable goes to, the PHY, by the name of
  its driver, which the kernel gives in sysfs («RTL8211F Gigabit Ethernet»;
  `phy_sysfs_create_links` in drivers/net/phy/phy_device.c, Linux 7.4).

Only where a device tree describes the machine.
"""

from __future__ import annotations

import importlib
import os
import pathlib
import re
from typing import Optional

from .. import db, ethtool, sysroot
from . import devicetree
from .base import is_suspended, read_hex

# udev's folders, the administrator's first (hwdb(7)).
HWDB = tuple(f"{folder}/hwdb.d/20-sdio-vendor-model.hwdb"
             for folder in ("/etc/udev", "/usr/lib/udev", "/lib/udev"))
_MATCH = re.compile(r"sdio:c\*v([0-9A-F]{4})(?:d([0-9A-F]{4}))?\*$")
# The kernel's drivers for a PHY none of its own knows (phy_device.c and
# phy-c45.c): not the name of a chip.
_GENERIC_PHY = re.compile(r"Generic\b", re.IGNORECASE)


# Broadcom's driver takes any of its numbers and then reads the chip's own, by
# which it picks the firmware (`brcmf_sdmmc_ids` and `brcmf_sdio_fwnames`,
# drivers/net/wireless/broadcom/brcm80211/brcmfmac/{bcmsdh,sdio}.c, Linux
# 7.4). The number is written in each card, and not always its chip's: a
# Raspberry Pi 3 B+'s BCM43455 says a9a6, the BCM43430's.
BROADCOM_DRIVER = "brcmfmac"
FIRMWARE = ("/lib/firmware/updates/brcm", "/lib/firmware/brcm")
_FIRMWARE_FILE = re.compile(r"brcmfmac\d+[a-z]?\d?-sdio(?:\..+)?\.bin(?:\.xz|\.zst)?$")
# How each of them ends: «43455c0-roml/43455_sdio-pno-aoe-… Version: 7.45.265
# (28bca26 CY) CRC: … FWID 01-b677b91b», and in the newest another line.
_FIRMWARE_END = re.compile(rb"\b(4\d{3,4})[a-z]\d-rom[\x09-\x7e]{1,1500}?FWID:? (01-[0-9a-f]{1,8})\b")
_END_BYTES = 4096
_PACKED = {".xz": "lzma", ".zst": "compression.zstd"}


def _firmware_end(path: str) -> bytes:
    """The last of a firmware file, where it says what it is. Some systems
    keep them packed; the second module is in Python 3.14."""
    if module := _PACKED.get(os.path.splitext(path)[1]):
        packed = pathlib.Path(path).read_bytes()
        return importlib.import_module(module).decompress(packed)[-_END_BYTES:]
    with open(path, "rb") as file:
        file.seek(max(0, os.fstat(file.fileno()).st_size - _END_BYTES))
        return file.read()


def _broadcom_chip(interface: str) -> Optional[str]:
    """«43455»: the chip a Broadcom SDIO card has, without permissions. Its
    driver says which firmware it runs («01-b677b91b»), and that firmware's
    file, which chip it is written for."""
    running = ethtool.firmware_version(interface) or ""
    seen: set[str] = set()
    chips: set[str] = set()
    for folder in FIRMWARE:
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            continue
        for name in filter(_FIRMWARE_FILE.match, names):
            path = os.path.realpath(os.path.join(folder, name))
            if path in seen:                    # many names for one file
                continue
            seen.add(path)
            try:
                found = _FIRMWARE_END.search(_firmware_end(path))
            except Exception:           # not there, damaged, or no module to unpack it
                continue
            if found and found[2].decode() == running:
                chips.add(found[1].decode())
    return chips.pop() if len(chips) == 1 else None


# Texas Instruments' takes one number, 0097:4076, and then reads the chip's:
# the WL127x, the WL128x and the WL18xx all give it (`wl1271_devices` and
# `wilink_data`, drivers/net/wireless/ti/wlcore/sdio.c, Linux 7.4), and both
# lists call it «WL1271». The WL1251 has its own number, and its own driver.
TI_DRIVER = "wl1271_sdio"


def _broadcom(interface: str, device: pathlib.Path) -> dict:
    chip = None if is_suspended(device) else sysroot.recorded(
        "wifichip", os.path.basename(os.path.realpath(device)), _broadcom_chip, interface)
    if chip:
        return {"vendor": "Broadcom", "model": f"BCM{chip}", "model_source": "firmware"}
    return {"vendor": "Broadcom", "model_source": "unsaid"}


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
        driver = os.path.basename(os.path.realpath(device / "driver"))
        if driver == BROADCOM_DRIVER:
            return {**known, **_broadcom(base.name, device)}
        if driver == TI_DRIVER:
            return {**known, "vendor": "Texas Instruments", "model_source": "unsaid"}
        return {**known, **_sdio(device)}
    try:
        phy = os.path.basename(os.readlink(base / "phydev" / "driver"))
    except OSError:
        return known
    if not phy or _GENERIC_PHY.match(phy):
        return known
    return {**known, "model": phy, "model_source": "phy"}


def soldered_usb(base: pathlib.Path) -> Optional[pathlib.Path]:
    """The USB device behind this interface, if it is soldered to the board:
    the device tree has a node for it."""
    device = (base / "device").resolve().parent
    return device if devicetree.is_described() and os.path.lexists(device / "of_node") else None


def is_the_boards_card(node: str, interfaces: list[str]) -> bool:
    """Whether a USB device is a network card soldered to the board: the
    device tree has a node for it, and the kernel made an interface of it."""
    return os.path.lexists(sysroot.path(f"{node}/of_node")) and any(
        os.path.isdir(os.path.join(interface, "net")) for interface in interfaces)
