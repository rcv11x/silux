"""What a wired card and whatever is at the other end of its cable offer each
other, asked of the kernel as `ethtool` does, without running it.

`ETHTOOL_GLINKSETTINGS` (Linux 4.6) needs no permissions: it is in the list
`__dev_ethtool` (net/ethtool/ioctl.c, Linux 7.0) lets anyone ask. That
function resumes a suspended card to answer, so it is only asked of an
interface whose link is up, which is awake already.
"""

from __future__ import annotations

import array
import dataclasses
import fcntl
import socket
import struct
from typing import Optional

SIOCETHTOOL = 0x8946
ETHTOOL_GLINKSETTINGS = 0x4C
# `struct ethtool_link_settings` (include/uapi/linux/ethtool.h), without the
# masks that follow it: supported, advertised and the partner's, each of
# `link_mode_masks_nwords` 32-bit words.
_HEADER = struct.Struct("=IIBBBBBBBbBBBB7I")
_SPEED_FIELD, _PORT, _AUTONEG, _WORDS = 1, 3, 5, 9
PORT_TP = 0                 # a twisted pair: the usual RJ45 cable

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


@dataclasses.dataclass(frozen=True)
class LinkModes:
    """The fastest mode, in Mb/s, on each side of a link; None where there is
    none to say."""

    speed_mbps: int = 0                       # the link's own, when asked
    supported_mbps: Optional[int] = None      # what the card can do
    advertised_mbps: Optional[int] = None     # what it offers now
    partner_mbps: Optional[int] = None        # what the other end offers
    twisted_pair: bool = False


def fastest(words: tuple[int, ...]) -> Optional[int]:
    """The fastest speed in a mask of modes, or None if it has none, or one
    this table doesn't know, which might be faster."""
    speeds = []
    for index, word in enumerate(words):
        for bit in range(32):
            if not word >> bit & 1:
                continue
            number = index * 32 + bit
            if number in _SPEED:
                speeds.append(_SPEED[number])
            elif number not in _NOT_A_SPEED:
                return None
    return max(speeds, default=None)


def decode(reply: bytes) -> Optional[LinkModes]:
    """The kernel's answer, masks included. None without negotiation: at a
    speed set by hand, what each side offers explains nothing."""
    header = _HEADER.unpack_from(reply)
    words = header[_WORDS]
    if words <= 0 or not header[_AUTONEG] or len(reply) < _HEADER.size + 12 * words:
        return None
    masks = struct.unpack_from(f"={3 * words}I", reply, _HEADER.size)
    supported, advertised, partner = (fastest(masks[i * words:(i + 1) * words])
                                      for i in range(3))
    return LinkModes(header[_SPEED_FIELD], supported, advertised, partner,
                     header[_PORT] == PORT_TP)


def _ask(handle: socket.socket, name: str, request: bytes) -> bytes:
    buffer = array.array("B", request)
    address, _length = buffer.buffer_info()
    fcntl.ioctl(handle.fileno(), SIOCETHTOOL,
                struct.pack("16sP16x", name.encode()[:15], address))
    return buffer.tobytes()


def link_modes(name: str) -> Optional[LinkModes]:
    """What `name`'s link offers at each end, or None if its driver doesn't
    say."""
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
