"""A Wi-Fi card's link and the fastest it can go, asked of the kernel as `iw`
does, without running it.

nl80211 (include/uapi/linux/nl80211.h, Linux 7.4) also takes orders by the
same door: connecting, scanning, switching the radio. So only the three
questions in `QUESTIONS` are ever sent, which any user may ask
(`nl80211_ops`, net/wireless/nl80211.c: no `GENL_ADMIN_PERM`), and anything
else is refused before a socket is opened.

Their answers carry more than is shown: the network's name (`ATTR_SSID`) and
the router's address (`ATTR_MAC`), which say where someone lives. Neither is
read out of the message: what leaves here is numbers, those of `Reading` and
a speed for each band.

A speed here is one packet's, not the link's: the last one with data that
came (`ieee80211_rx_h_sta_process`, net/mac80211/rx.c) and the last the
driver or its firmware chose to send at (`rtw_fw_ra_report_iter`,
drivers/net/wireless/realtek/rtw88/fw.c). What the link gives takes many
(`providers.wifi`).

Only about a Wi-Fi interface there is (`is_wifi`): on a machine without one,
the kernel would load cfg80211 just to answer (`ctrl_getfamily`,
net/netlink/genetlink.c), and Silux leaves the machine as it found it.
"""

from __future__ import annotations

import itertools
import os
import pathlib
import socket
import struct
from dataclasses import dataclass
from typing import Iterator, Optional

GET_WIPHY, GET_INTERFACE, GET_STATION = 1, 5, 17
QUESTIONS = frozenset({GET_WIPHY, GET_INTERFACE, GET_STATION})

ATTR_IFINDEX, ATTR_IFTYPE, ATTR_STA_INFO, ATTR_WIPHY_BANDS = 3, 5, 21, 22
ATTR_WIPHY_FREQ, ATTR_CHANNEL_WIDTH, ATTR_SPLIT_WIPHY_DUMP = 38, 159, 174
STA_SIGNAL, STA_TX_BITRATE, STA_RX_BITRATE = 7, 8, 14
RATE_BITRATE, RATE_BITRATE32 = 1, 5              # in units of 100 kb/s
# The attributes with an MCS, Wi-Fi 4's step, 5's, 6's, 7's, HaLow's and 8's.
RATE_MCS = frozenset({2, 6, 13, 19, 23, 30})
# The speeds from before there were MCS (802.11b, a and g), in kb/s.
OLD_RATES = frozenset({1000, 2000, 5500, 11000, 6000, 9000, 12000, 18000, 24000, 36000,
                       48000, 54000})
BAND_HT_MCS, BAND_HT_CAPS, BAND_VHT_MCS, BAND_VHT_CAPS, BAND_IFTYPE_DATA = 3, 4, 7, 8, 9
IFTYPE_IFTYPES, IFTYPE_HE_PHY, IFTYPE_HE_MCS, IFTYPE_EHT_PHY, IFTYPE_EHT_MCS = 1, 3, 4, 9, 10
IFTYPE_STATION, IFTYPE_P2P_CLIENT = 2, 8
# enum nl80211_iftype: the interfaces that connect to a router, or to what
# does as one.
CONNECTS = frozenset({IFTYPE_STATION, IFTYPE_P2P_CLIENT})
# enum nl80211_band, in GHz: those a card and a router at home share.
BANDS = {0: "2.4", 1: "5", 3: "6"}
# enum nl80211_chan_width, in MHz.
WIDTHS = {0: 20, 1: 20, 2: 40, 3: 80, 4: 160, 5: 160, 6: 5, 7: 10, 13: 320}
# Those of a link without MCS: `20_NOHT`, 5 and 10.
OLD_WIDTHS = frozenset({0, 6, 7})

NETLINK_GENERIC, GENL_ID_CTRL = 16, 0x10
CTRL_GETFAMILY, CTRL_FAMILY_ID, CTRL_FAMILY_NAME = 3, 1, 2
NLM_F_REQUEST, NLM_F_ACK, NLM_F_DUMP = 0x1, 0x4, 0x300
NLMSG_ERROR, NLMSG_DONE = 2, 3
_MESSAGE = struct.Struct("=IHHII")               # length, type, flags, sequence, port
_COMMAND = struct.Struct("=BBH")                 # command, version, reserved
_ATTRIBUTE = struct.Struct("=HH")                # length, type
_TYPE_MASK = 0x3FFF                              # without the nested and byte order bits
TIMEOUT_S = 1.0
_sequence = itertools.count(1)


class NotAQuestion(ValueError):
    """Something that isn't in `QUESTIONS`: it was not sent."""


@dataclass(frozen=True)
class Reading:
    """What the kernel says of a link at one instant: the speed of one packet
    each way, None if it says nothing of the link's (`_of_the_link`)."""

    rx_kbps: Optional[int] = None
    tx_kbps: Optional[int] = None
    freq_mhz: Optional[int] = None
    width_mhz: Optional[int] = None
    signal_dbm: Optional[int] = None


def _attribute(kind: int, payload: bytes) -> bytes:
    body = _ATTRIBUTE.pack(_ATTRIBUTE.size + len(payload), kind) + payload
    return body + b"\0" * (-len(body) % 4)


def attributes(data: bytes) -> Iterator[tuple[int, bytes]]:
    """Each attribute of a message or of a nested one: its type and content."""
    at = 0
    while at + _ATTRIBUTE.size <= len(data):
        length, kind = _ATTRIBUTE.unpack_from(data, at)
        if length < _ATTRIBUTE.size or at + length > len(data):
            return
        yield kind & _TYPE_MASK, data[at + _ATTRIBUTE.size:at + length]
        at += length + (-length % 4)


def _exchange(handle: socket.socket, family: int, command: int, payload: bytes,
              dump: bool) -> list[bytes]:
    """The answers' attributes. OSError if the kernel refuses, or is silent."""
    sequence = next(_sequence)
    body = _COMMAND.pack(command, 1, 0) + payload
    handle.send(_MESSAGE.pack(_MESSAGE.size + len(body), family,
                              NLM_F_REQUEST | (NLM_F_DUMP if dump else NLM_F_ACK),
                              sequence, 0) + body)
    answers: list[bytes] = []
    while True:
        data = handle.recv(1 << 16)
        at = 0
        while at + _MESSAGE.size <= len(data):
            length, kind, _flags, which, _port = _MESSAGE.unpack_from(data, at)
            if length < _MESSAGE.size:
                raise OSError("a netlink message with no length")
            content = data[at + _MESSAGE.size:at + length]
            at += length + (-length % 4)
            if which != sequence:
                continue                         # of a question before this one
            if kind == NLMSG_DONE:
                return answers
            if kind == NLMSG_ERROR:
                code = -struct.unpack_from("=i", content)[0]
                if code:
                    raise OSError(code, "nl80211")
                return answers                   # the acknowledgement
            answers.append(content[_COMMAND.size:])


INTERFACES = pathlib.Path("/sys/class/net")


def is_wifi(ifindex: int) -> bool:
    """Whether that interface is there and is a Wi-Fi one: cfg80211 itself
    made its `phy80211` link (`cfg80211_register_wdev`, net/wireless/core.c),
    so asking has nothing left to load."""
    for file in INTERFACES.glob("*/ifindex"):
        try:
            if int(file.read_text()) == ifindex:
                return os.path.lexists(file.with_name("phy80211"))
        except (OSError, ValueError):            # gone meanwhile
            continue
    return False


def ask(command: int, ifindex: int, more: bytes = b"", dump: bool = False) -> list[bytes]:
    """The kernel's answers to one of `QUESTIONS` about a Wi-Fi interface;
    of any other, none, and nothing is asked."""
    if command not in QUESTIONS:
        raise NotAQuestion(command)
    if not is_wifi(ifindex):
        return []
    with socket.socket(socket.AF_NETLINK, socket.SOCK_RAW | socket.SOCK_CLOEXEC,
                       NETLINK_GENERIC) as handle:
        handle.settimeout(TIMEOUT_S)
        handle.bind((0, 0))
        found = _exchange(handle, GENL_ID_CTRL, CTRL_GETFAMILY,
                          _attribute(CTRL_FAMILY_NAME, b"nl80211\0"), False)
        family = next((struct.unpack("=H", value)[0] for answer in found
                       for kind, value in attributes(answer) if kind == CTRL_FAMILY_ID), None)
        if family is None:
            return []
        return _exchange(handle, family, command,
                         _attribute(ATTR_IFINDEX, struct.pack("=I", ifindex)) + more, dump)


def _number(value: bytes) -> int:
    return int.from_bytes(value, "little" if struct.pack("=H", 1)[0] else "big")


def _kbps(rate: bytes) -> Optional[int]:
    """A nested rate: the 32-bit figure, or the older 16-bit one. A zero is
    the driver not knowing."""
    found = dict(attributes(rate))
    value = found.get(RATE_BITRATE32) or found.get(RATE_BITRATE)
    return _number(value) * 100 or None if value else None


def _of_the_link(rate: bytes, has_mcs: bool) -> Optional[int]:
    """A nested rate, unless it is an old one on a link that `has_mcs`: what
    control goes at, 6 Mb/s on a link that moves 351. A driver that never
    says an MCS (brcmfmac, which gives them all as old ones) is told by its
    figures: 234 Mb/s is none of the old ones."""
    kbps = _kbps(rate)
    if has_mcs and kbps in OLD_RATES and not RATE_MCS & dict(attributes(rate)).keys():
        return None
    return kbps


def read_link(interface: list[bytes], stations: list[bytes]) -> Optional[Reading]:
    """The link in the answers about an interface and about who it is
    connected to; None without a connection, and of one that isn't its
    router's: a card that gives Wi-Fi to others (an access point, a mesh)
    has them there, one or several."""
    about = [value for answer in stations for kind, value in attributes(answer)
             if kind == ATTR_STA_INFO]
    channel = {kind: _number(value) for answer in interface for kind, value in attributes(answer)
               if kind in (ATTR_IFTYPE, ATTR_WIPHY_FREQ, ATTR_CHANNEL_WIDTH)}
    if len(about) != 1 or channel.get(ATTR_IFTYPE) not in CONNECTS:
        return None
    station = dict(attributes(about[0]))
    signal = station.get(STA_SIGNAL)
    rx, tx = station.get(STA_RX_BITRATE, b""), station.get(STA_TX_BITRATE, b"")
    # By its channel; an old driver that doesn't give it, by its rates.
    has_mcs = (channel[ATTR_CHANNEL_WIDTH] not in OLD_WIDTHS if ATTR_CHANNEL_WIDTH in channel
               else any(RATE_MCS & dict(attributes(rate)).keys() for rate in (rx, tx)))
    return Reading(
        freq_mhz=channel.get(ATTR_WIPHY_FREQ) or None,
        width_mhz=WIDTHS.get(channel.get(ATTR_CHANNEL_WIDTH, -1)),
        # Two's complement in one byte: 0xBB is −69. Zero is no measure.
        signal_dbm=(signal[0] - 256 if signal[0] > 127 else None) if signal else None,
        rx_kbps=_of_the_link(rx, has_mcs), tx_kbps=_of_the_link(tx, has_mcs))


def link(ifindex: int) -> Optional[Reading]:
    """What `ifindex`'s card is doing now, or None if it can't be said."""
    try:
        stations = ask(GET_STATION, ifindex, dump=True)
        return read_link(ask(GET_INTERFACE, ifindex), stations) if stations else None
    except (OSError, struct.error):
        return None


# ---------------------------------------------------------------------------
# The fastest a card can go, by what it declares it can do. The figures are
# the standard's (IEEE 802.11-2020, 17.3.2.2, 19.5 and 21.5; 802.11ax-2021,
# 27.5; 802.11be-2024, 36.5): the data that goes in each symbol by how long
# the symbol lasts, with the shortest pause the card says it can keep.
# ---------------------------------------------------------------------------

# Data tones of a channel, by its width.
_TONES = {20: 52, 40: 108, 80: 234, 160: 468}               # HT and VHT
_WIDE_TONES = {20: 234, 40: 468, 80: 980, 160: 1960, 320: 3920}      # HE and EHT
# The bits a tone carries, error correction taken off, by the highest MCS.
_BITS = {7: 6 * 5 / 6, 8: 8 * 3 / 4, 9: 8 * 5 / 6, 11: 10 * 5 / 6, 13: 12 * 5 / 6}


def _speed(tones: int, mcs: int, streams: int, symbol_us: float) -> int:
    """In kb/s."""
    return int(tones * _BITS[mcs] * streams / symbol_us * 1000)


def _best_streams(mcs_map: int, highest: dict[int, int]) -> list[tuple[int, int]]:
    """(streams, highest MCS) of a map with two bits per number of streams;
    3 is «not with that many»."""
    return [(streams, highest[mcs_map >> 2 * (streams - 1) & 3]) for streams in range(1, 9)
            if mcs_map >> 2 * (streams - 1) & 3 != 3]


def _ht(mcs: bytes, capabilities: int) -> int:
    streams = sum(1 for byte in mcs[:4] if byte == 0xFF)
    wide = bool(capabilities & 0x2)
    short = bool(capabilities & (0x40 if wide else 0x20))
    return _speed(_TONES[40 if wide else 20], 7, streams, 3.6 if short else 4.0)


def _vht(mcs: bytes, capabilities: int) -> int:
    """In the 5 GHz band, the only one the standard has it for: some drivers
    declare it in the other too, where its 80 MHz don't fit."""
    if capabilities >> 30 & 3:
        return 0            # some widths with fewer streams than it says here
    wide = bool(capabilities >> 2 & 3)
    short = bool(capabilities & (0x40 if wide else 0x20))
    received, limit = struct.unpack_from("<HH", mcs)
    best = max((_speed(_TONES[160 if wide else 80], highest, streams, 3.6 if short else 4.0)
                for streams, highest in _best_streams(received, {0: 7, 1: 8, 2: 9})), default=0)
    limit &= 0x1FFF         # in Mb/s, with the long pause; 0 when it states none
    return min(best, int(limit * 1000 * (4.0 / 3.6 if short else 1))) if limit else best


def _he(phy: bytes, mcs: bytes, five: bool) -> int:
    """`five`: in the 5 or 6 GHz band, where the widest channels are."""
    widths = [(80 if five and phy[0] & 0x04 else 40 if not five and phy[0] & 0x02 else 20, 0)]
    if five and phy[0] & 0x08 and len(mcs) >= 8:
        widths.append((160, 4))
    return max((_speed(_WIDE_TONES[width], highest, streams, 13.6)
                for width, at in widths
                for streams, highest in _best_streams(struct.unpack_from("<H", mcs, at)[0],
                                                      {0: 7, 1: 9, 2: 11})), default=0)


def _eht(phy: bytes, mcs: bytes, he_phy: bytes, band: int) -> int:
    """Three bytes for each width it has, up to 80, 160 and 320 MHz: how many
    streams with each MCS, the low half of the byte receiving."""
    if not he_phy[0] & 0x06:
        return 0            # a card of 20 MHz alone writes them another way
    five = band != 0
    widths = [80 if five else 40]
    if five and he_phy[0] & 0x08:
        widths.append(160)
    if band == 3 and phy[0] & 0x02:
        widths.append(320)
    best = 0
    for index, width in enumerate(widths):
        for highest, byte in zip((9, 11, 13), mcs[3 * index:3 * index + 3]):
            best = max(best, _speed(_WIDE_TONES[width], highest, byte & 0xF, 13.6))
    return best


def read_fastest(answers: list[bytes]) -> Optional[dict[str, int]]:
    """The fastest the card can receive in each band it declares, in Mb/s, by
    the band's name in `BANDS`; None if it says none."""
    bands: dict[int, dict[int, bytes]] = {}
    # A band can come in several pieces.
    for answer in answers:
        for kind, value in attributes(answer):
            if kind == ATTR_WIPHY_BANDS:
                for band, about in attributes(value):
                    bands.setdefault(band, {}).update(attributes(about))
    fastest_in = {}
    for band, name in BANDS.items():
        said, best = bands.get(band, {}), 0
        ht, vht = said.get(BAND_HT_MCS, b""), said.get(BAND_VHT_MCS, b"")
        if len(ht) >= 4 and BAND_HT_CAPS in said:
            best = _ht(ht, _number(said[BAND_HT_CAPS]))
        if band == 1 and len(vht) >= 4 and BAND_VHT_CAPS in said:
            best = max(best, _vht(vht, _number(said[BAND_VHT_CAPS])))
        for _index, value in attributes(said.get(BAND_IFTYPE_DATA, b"")):
            data = dict(attributes(value))
            kinds = {kind for kind, _none in attributes(data.get(IFTYPE_IFTYPES, b""))}
            phy, mcs = data.get(IFTYPE_HE_PHY, b""), data.get(IFTYPE_HE_MCS, b"")
            if IFTYPE_STATION not in kinds or not phy or len(mcs) < 4:
                continue
            best = max(best, _he(phy, mcs, band != 0))
            if data.get(IFTYPE_EHT_PHY) and data.get(IFTYPE_EHT_MCS):
                best = max(best, _eht(data[IFTYPE_EHT_PHY], data[IFTYPE_EHT_MCS], phy, band))
        if mbps := round(best / 1000):
            fastest_in[name] = mbps
    return fastest_in or None


def fastest(ifindex: int) -> Optional[dict[str, int]]:
    """The fastest `ifindex`'s card says it can go in each band, in Mb/s."""
    try:
        return read_fastest(ask(GET_WIPHY, ifindex, _attribute(ATTR_SPLIT_WIPHY_DUMP, b""),
                                dump=True))
    except (OSError, struct.error):
        return None
