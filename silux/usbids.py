"""USB device names from the usb.ids database.

As with pci.ids, distributions ship the file (hwdata, usb.ids), so it is read
from the system rather than bundled, and scanned once for the ids asked.

The format:

    0bda  Realtek Semiconductor Corp.
    <tab>818b  RTL8192EU 802.11b/g/n WLAN Adapter

After the vendors come other lists («C 00  (Defined at Interface level)»),
which a vendor line's four hex digits never match.
"""

from __future__ import annotations

import pathlib
import re
from typing import Optional

from . import sysroot

CANDIDATE_PATHS = (
    "/usr/share/hwdata/usb.ids",
    "/usr/share/misc/usb.ids",
    "/usr/share/usb.ids",
    "/var/lib/usbutils/usb.ids",
)

_VENDOR = re.compile(r"^([0-9a-f]{4})\s+(.+)$")
_PRODUCT = re.compile(r"^\t([0-9a-f]{4})\s+(.+)$")
# What some devices write where their maker goes, which names nobody: a
# SanDisk stick writes « USB» (0781, SanDisk Corp. in usb.ids), and the hub a
# server's management controller puts on the bus, «no manufacturer».
USB_MAKER_FILLERS = frozenset({"generic", "usb", "no manufacturer"})


def maker_string(text: Optional[str]) -> Optional[str]:
    """The maker a USB device writes, or None if what it writes is a code
    (a firmware version, «BSW-V06-200512»: one word with more digits than
    letters) or a filler («Generic»). Then usb.ids names it, as for a device
    that writes none."""
    if not product_string(text) or text.strip().casefold() in USB_MAKER_FILLERS:
        return None
    # A code at the end is no part of the name: a Dell Inspiron 1525's webcam
    # writes «OmniVision Technologies, Inc. -2640-07.07.20.3».
    words = text.split()
    while len(words) > 1 and _is_code(words[-1]):
        words.pop()
    if len(words) == 1 and _is_code(words[0]):
        return None
    return " ".join(words) if words != text.split() else text


def _is_code(word: str) -> bool:
    """One word with more digits than letters: a version or a firmware's
    code, not a name."""
    return sum(c.isdigit() for c in word) > sum(c.isalpha() for c in word)


def product_string(text: Optional[str]) -> Optional[str]:
    """The name a USB device writes, or None if it is one character: what is
    left of its list of languages (string descriptor zero, USB 2.0 § 9.6.7)
    answered where the name was asked, «Љ» for U+0409, English (US). A
    lighting controller that failed to configure gave that for both."""
    if not text or len(text.strip()) < 2:
        return None
    return text


def database_path() -> Optional[pathlib.Path]:
    for candidate in CANDIDATE_PATHS:
        path = pathlib.Path(candidate)
        if path.is_file():
            return path
    return None


# Answers by id and by file version (path, mtime, size): the network page
# asks for its card's name every sample.
_answered: dict[tuple, Optional[tuple[str, str]]] = {}


def lookup(vendor: int, product: int) -> Optional[tuple[str, Optional[str]]]:
    """(vendor name, product name), the product None when the database has
    the vendor and not it, or None when it lacks the vendor.

    A dump answers with what the dumped system's file said, as with pci.ids.
    """
    key = f"{vendor:04x}:{product:04x}"
    # A dump made before this question was asked, or before any was kept,
    # answers from this machine's file.
    if sysroot.active() and not sysroot.did_record("usbids", key):
        return _lookup(vendor, product)
    found = sysroot.recorded("usbids", key, lambda: list(_lookup(vendor, product) or ()))
    return tuple(found) if found else None


def _lookup(vendor: int, product: int) -> Optional[tuple[str, Optional[str]]]:
    path = database_path()
    if path is None:
        return None
    try:
        state = path.stat()
    except OSError:
        return None
    key = (str(path), state.st_mtime_ns, state.st_size, vendor, product)
    if key not in _answered:
        _answered[key] = _walk(path, vendor, product)
    return _answered[key]


def _walk(path: pathlib.Path, vendor: int,
          product: int) -> Optional[tuple[str, Optional[str]]]:
    vendor_name = None
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            for line in handle:
                line = line.rstrip("\n")
                if vendor_name is None:
                    match = _VENDOR.match(line)
                    if match and int(match.group(1), 16) == vendor:
                        vendor_name = match.group(2).strip()
                    continue
                if match := _PRODUCT.match(line):
                    if int(match.group(1), 16) == product:
                        return vendor_name, match.group(2).strip()
                elif not line.startswith(("\t", "#")) and line:
                    break                  # the vendor's section is over
    except OSError:
        return None
    # The vendor without the product: its name is still known.
    return (vendor_name, None) if vendor_name else None
