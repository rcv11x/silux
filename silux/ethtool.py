"""The fastest a wired card can go and the firmware a card runs, asked of the
kernel as `ethtool` does, without running it.

`ETHTOOL_GLINKSETTINGS` (Linux 4.6) and `ETHTOOL_GDRVINFO` need no
permissions: they are in the list `__dev_ethtool` (net/ethtool/ioctl.c, Linux
7.0) lets anyone ask. That function resumes a suspended card to answer
(`pm_runtime_get_sync`): whoever asks sees first that it is awake.
"""

from __future__ import annotations

import array
import fcntl
import socket
import struct
from typing import Optional

SIOCETHTOOL = 0x8946
ETHTOOL_GDRVINFO = 0x03
ETHTOOL_GLINKSETTINGS = 0x4C
# `struct ethtool_drvinfo` (include/uapi/linux/ethtool.h): the driver, its
# version, the firmware's and where the card is, as texts, and what it has.
_DRIVER = struct.Struct("=I32s32s32s32s32s12s5I")
# `struct ethtool_link_settings` (include/uapi/linux/ethtool.h), without the
# masks that follow it: what the card can do, what it offers now and what the
# other end does, each of `link_mode_masks_nwords` 32-bit words.
_HEADER = struct.Struct("=IIBBBBBBBbBBBB7I")
_PORT, _WORDS = 3, 9
PORT_TP = 0                 # a twisted pair: the usual RJ45 socket

# Each speed's `ETHTOOL_LINK_MODE_*_BIT`, in Mb/s (include/uapi/linux/
# ethtool.h, Linux 7.0).
MODES: dict[int, tuple[int, ...]] = {
    10: (0, 1, 92, 99, 100, 101, 102),
    100: (2, 3, 67, 90, 91),
    1000: (4, 5, 17, 41, 68),
    2500: (15, 47),
    5000: (48,),
    10000: (12, 18, 19, 20, 42, 43, 44, 45, 46),
    20000: (21, 22),
    25000: (31, 32, 33),
    40000: (23, 24, 25, 26),
    50000: (34, 35, 40, 52, 53, 54, 55, 56),
    56000: (27, 28, 29, 30),
    100000: (36, 37, 38, 39, 57, 58, 59, 60, 61, 75, 76, 77, 78, 79),
    200000: (62, 63, 64, 65, 66, 80, 81, 82, 83, 84, 103, 104, 105, 106, 107, 108),
    400000: (69, 70, 71, 72, 73, 85, 86, 87, 88, 89, 109, 110, 111, 112, 113, 114),
    800000: (93, 94, 95, 96, 97, 98, 115, 116, 117, 118, 119, 120),
    1600000: (121, 122, 123, 124),
}
_SPEED = {bit: speed for speed, bits in MODES.items() for bit in bits}
# The bits that are no speed: negotiation, connectors, pause frames and error
# correction. Any other is a mode newer than this table.
_NOT_A_SPEED = frozenset({6, 7, 8, 9, 10, 11, 13, 14, 16, 49, 50, 51, 74})


def speeds(words: tuple[int, ...]) -> frozenset[int]:
    """The speeds in a mask of modes; none if it has one this table doesn't
    know, which might be the fastest."""
    found = set()
    for index, word in enumerate(words):
        for bit in range(32):
            if not word >> bit & 1:
                continue
            number = index * 32 + bit
            if number in _SPEED:
                found.add(_SPEED[number])
            elif number not in _NOT_A_SPEED:
                return frozenset()
    return frozenset(found)


def decode(reply: bytes) -> Optional[int]:
    """The card's fastest mode in the kernel's answer, masks included.

    None for what isn't a fixed RJ45 socket. In a cage the modes are its
    module's, not the card's (`ixgbe_get_link_capabilities_82599`), and a
    copper module passes for an RJ45. Most do a single speed, and a card's own
    socket does the slower ones too; one that does several can't be told."""
    header = _HEADER.unpack_from(reply)
    words = header[_WORDS]
    if words <= 0 or header[_PORT] != PORT_TP or len(reply) < _HEADER.size + 4 * words:
        return None
    supported = speeds(struct.unpack_from(f"={words}I", reply, _HEADER.size))
    return max(supported) if len(supported) > 1 else None


def _ask(handle: socket.socket, name: str, request: bytes) -> bytes:
    buffer = array.array("B", request)
    address, _length = buffer.buffer_info()
    fcntl.ioctl(handle.fileno(), SIOCETHTOOL,
                struct.pack("16sP16x", name.encode()[:15], address))
    return buffer.tobytes()


def firmware_version(name: str) -> Optional[str]:
    """What `name`'s driver calls the firmware its card runs, or None. The
    same care: it resumes a suspended card."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as handle:
            reply = _ask(handle, name, _DRIVER.pack(ETHTOOL_GDRVINFO, *[b""] * 6, *[0] * 5))
    except OSError:
        return None
    return _DRIVER.unpack(reply)[3].split(b"\0")[0].decode("ascii", "replace").strip() or None


def card_maximum(name: str) -> Optional[int]:
    """The fastest `name`'s card can go, in Mb/s, or None if its driver
    doesn't say."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as handle:
            # Asked with no room for the masks, the kernel answers how many
            # words they take, as a negative number.
            first = _ask(handle, name, _HEADER.pack(ETHTOOL_GLINKSETTINGS, *[0] * 20))
            words = -_HEADER.unpack(first)[_WORDS]
            if words <= 0:
                return None
            fields = [0] * 20
            fields[_WORDS - 1] = words
            return decode(_ask(handle, name, _HEADER.pack(ETHTOOL_GLINKSETTINGS, *fields)
                               + bytes(12 * words)))
    except OSError:
        return None
