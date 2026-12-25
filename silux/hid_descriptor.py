"""What a HID device says it is, by its report descriptor.

Every HID interface has one: a list of what its reports hold, in collections,
each with a usage that names what it is for. The kernel gives it whole in
sysfs (`report_descriptor`) and anyone can read it; nothing is asked of the
device. It is of the model, and says nothing of its owner.

The format is the USB HID specification's (1.11, 6.2.2), and the usages, the
HID Usage Tables' (1.5) and the FIDO CTAP HID protocol's.
"""

from __future__ import annotations

from typing import Iterable, Optional

# The kernel keeps no more (HID_MAX_DESCRIPTOR_SIZE, include/linux/hid.h).
MAX_BYTES = 4096

_LONG_ITEM = 0xFE
_SIZES = (0, 1, 2, 4)
# An item's tag and type, its size out: the ones that name a collection.
_USAGE_PAGE, _PUSH, _POP = 0x04, 0xA4, 0xB4
_USAGE, _COLLECTION, _END_COLLECTION = 0x08, 0xA0, 0xC0
_APPLICATION = 0x01


def applications(data: bytes) -> frozenset[tuple[int, int]]:
    """The (page, usage) of each application collection that isn't inside
    another: a keyboard with media keys has two. What was read up to where a
    descriptor is cut or badly made, and nothing after."""
    found: set[tuple[int, int]] = set()
    page, pages, usages, depth, at = 0, [], [], 0, 0
    data = data[:MAX_BYTES]
    while at < len(data):
        prefix = data[at]
        if prefix == _LONG_ITEM:
            if at + 1 >= len(data):
                break
            at += 3 + data[at + 1]
            continue
        size = _SIZES[prefix & 0x03]
        if at + 1 + size > len(data):
            break
        value = int.from_bytes(data[at + 1:at + 1 + size], "little")
        item, at = prefix & 0xFC, at + 1 + size
        if item == _USAGE_PAGE:
            page = value
        elif item == _PUSH:
            pages.append(page)
        elif item == _POP:
            page = pages.pop() if pages else page
        elif item == _USAGE:
            # Four bytes carry their own page.
            usages.append((value >> 16, value & 0xFFFF) if size == 4 else (page, value))
        elif not prefix & 0x0C:                      # a main item: locals end here
            if item == _COLLECTION:
                if depth == 0 and value == _APPLICATION and usages:
                    found.add(usages[0])
                depth += 1
            elif item == _END_COLLECTION:
                depth = max(0, depth - 1)
            usages = []
    return frozenset(found)


FIDO = (0xF1D0, 0x01)
KEYBOARD, MOUSE = (0x01, 0x06), (0x01, 0x02)
# What each usage is called here (`providers.devices`). Left out: what comes
# along with others and says nothing of the whole (media keys, a power
# button, a pointer), a pen (0x0D, 0x02), which is a graphics tablet's or a
# laptop's own screen's, and every maker's own page, 0xFF00 on.
KINDS = {
    KEYBOARD: "keyboard", MOUSE: "mouse",
    (0x01, 0x04): "gamepad", (0x01, 0x05): "gamepad",       # a joystick, a gamepad
    (0x0D, 0x04): "touchscreen", (0x0D, 0x05): "touchpad",
    (0x0D, 0x01): "tablet",                                 # a digitizer off the screen
    (0x59, 0x01): "lights",                                 # a LampArray
    (0x84, 0x04): "ups",
    (0x8C, 0x02): "barcode",
    FIDO: "security_key",
}


def kind(usages: Iterable[tuple[int, int]], boot: str) -> Optional[str]:
    """What a device with these applications is, in all its interfaces;
    `boot`, what its boot protocol said: «input», nothing. None for that
    same: nothing here says it better.

    All of them count, not the first: a keyboard may declare a mouse too. A
    security key goes before a keyboard, which is how it types its codes. For
    the rest the boot protocol stands, and without one only a device that is
    one thing gets its name, or a keyboard and a mouse at once.
    """
    usages = set(usages)
    if FIDO in usages:
        return "security_key"
    if boot != "input":
        return None
    kinds = {KINDS[usage] for usage in usages if usage in KINDS}
    if kinds == {"keyboard", "mouse"}:
        return "keyboard_mouse"
    return kinds.pop() if len(kinds) == 1 else None
