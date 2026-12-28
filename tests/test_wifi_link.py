"""A Wi-Fi's link, as the kernel tells it: its speed each way, its channel and
its signal, and the fastest the card declares; never which network it is.

The kernel here is a stand-in that speaks nl80211 as net/wireless/nl80211.c
does (Linux 7.4). The figures of the link are a real Raspberry Pi 3 B+'s, as
`iw` printed them on it: 5300 MHz, −69 dBm, 234.0 and 195.0 Mb/s. The rest is
MADE UP: the width of its channel, the network's name, the router's address
and the cards' capabilities, whose maximums are the ones everybody sells such
cards by.
"""

import contextlib
import dataclasses
import errno
import pathlib
import socket
import struct
import tempfile
import types
import unittest
from unittest import mock

from silux import cli, i18n, nl80211, privacidad, render, sysroot, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import NetworkTraffic, WifiLink, to_jsonable
from silux.providers import wifi
from tests import made_up_arm as made_up
from tests.made_up_arm import Link
from tests.test_equipos import EQUIPOS, shared_snapshot

FAMILY = 0x1C
NETWORK, ROUTER = b"The Garcia house", bytes.fromhex("00005e005342")
LINK = WifiLink(rx_kbps=234_000, tx_kbps=195_000, freq_mhz=5300, width_mhz=80, signal_dbm=-69)
READING = nl80211.Reading(rx_kbps=234_000, tx_kbps=195_000, freq_mhz=5300, width_mhz=80,
                          signal_dbm=-69)
WIFI = made_up.LINKS["sys/class/net/wlan0"]


def _attribute(kind: int, payload: bytes) -> bytes:
    return nl80211._attribute(kind, payload)


def _u32(kind: int, value: int) -> bytes:
    return _attribute(kind, struct.pack("=I", value))


def _rate(tenths: int) -> bytes:
    """As nl80211_put_sta_rate: the older figure too, if it fits."""
    return (_attribute(1, struct.pack("=H", tenths)) if tenths < 1 << 16 else b"") + _u32(5, tenths)


def _station(rx: int = 2340, tx: int = 1950, signal: int = -69,
             mcs: tuple[bool, bool] = (False, False)) -> bytes:
    """nl80211_send_station: the router's address, and what is said of it.
    `mcs`: whether each speed says its MCS (Wi-Fi 5's), which a Raspberry
    Pi's driver never does."""
    rates = [_rate(tenths) + (_attribute(6, b"\x04") if says else b"")
             for tenths, says in zip((rx, tx), mcs)]
    about = (_attribute(7, struct.pack("=b", signal)) + b""
             + _attribute(8 | 0x8000, rates[1]) + _attribute(14 | 0x8000, rates[0]))
    return _u32(3, 3) + _attribute(6, ROUTER) + _attribute(21 | 0x8000, about)


# nl80211_send_iface: the card's own address, and the network's name.
INTERFACE = (_u32(3, 3) + _attribute(4, b"wlan0\0") + _u32(5, 2) + _attribute(6, ROUTER)
             + _u32(38, 5300) + _u32(159, 3) + _u32(160, 5290) + _attribute(52, NETWORK))


def _bands(**bands) -> bytes:
    numbers = {"two": 0, "five": 1, "six": 3}
    return _attribute(22, b"".join(_attribute(numbers[name], about)
                                   for name, about in bands.items()))


def _ht(streams: int, capabilities: int) -> bytes:
    return (_attribute(3, b"\xff" * streams + bytes(16 - streams))
            + _attribute(4, struct.pack("=H", capabilities)))


def _vht(mcs_map: int, capabilities: int, limit: int = 0) -> bytes:
    return (_attribute(7, struct.pack("<HHHH", mcs_map, limit, mcs_map, 0))
            + _u32(8, capabilities))


def _he(widths: int, *maps: int, eht: tuple[int, bytes] | None = None, iftype: int = 2) -> bytes:
    data = (_attribute(1, _attribute(iftype, b"")) + _attribute(3, bytes([widths]) + bytes(10))
            + _attribute(4, b"".join(struct.pack("<HH", m, m) for m in maps)))
    if eht:
        data += _attribute(9, bytes([eht[0]]) + bytes(8)) + _attribute(10, eht[1])
    return _attribute(9, _attribute(0, data))


# One stream, 80 MHz and the short pause: a BCM43455's kind.
CARD = _bands(two=_ht(1, 0x60), five=_ht(1, 0x62) + _vht(0xFFFE, 0x20))


class FakeKernel:
    """The socket and what answers behind it."""

    def __init__(self, stations=(_station(),), interface=INTERFACE, card=(CARD,),
                 refuses: int = 0):
        self.answers = {1: list(card), 5: [interface], 17: list(stations)}
        self.refuses = refuses
        self.asked: list[tuple[int, bool]] = []
        self.sockets = 0

    def __call__(self, family, kind, protocol):
        assert (family, protocol) == (socket.AF_NETLINK, 16) and kind & socket.SOCK_RAW
        self.sockets += 1
        return self

    def __enter__(self):
        self.queue: list[bytes] = []
        return self

    def __exit__(self, *_exc):
        pass

    def settimeout(self, seconds):
        assert 0 < seconds <= 2

    def bind(self, address):
        assert address == (0, 0)

    def send(self, message):
        length, family, flags, sequence, _port = struct.unpack_from("=IHHII", message)
        command, _version, _reserved = struct.unpack_from("=BBH", message, 16)
        assert length == len(message)
        about = dict(nl80211.attributes(message[20:]))
        if family == 0x10:
            assert (command, about) == (3, {2: b"nl80211\0"})
            answers = [_attribute(1, struct.pack("=H", FAMILY))]
        else:
            assert family == FAMILY and about[3] == struct.pack("=I", 3)
            self.asked.append((command, bool(flags & 0x300)))
            if self.refuses:
                self.queue.append(self._message(2, sequence, struct.pack("=i", -self.refuses)))
                return
            answers = self.answers[command]
        # Several in one datagram, and one of an older question before them.
        self.queue.append(self._message(family, sequence - 1, bytes(4) + _u32(38, 1))
                          + b"".join(self._message(family, sequence, bytes(4) + answer)
                                     for answer in answers))
        dump = flags & 0x300
        self.queue.append(self._message(3 if dump else 2, sequence, struct.pack("=i", 0)))

    @staticmethod
    def _message(kind, sequence, content) -> bytes:
        message = struct.pack("=IHHII", 16 + len(content), kind, 0, sequence, 0) + content
        return message + bytes(-len(message) % 4)

    def recv(self, _size):
        return self.queue.pop(0)

    @contextlib.contextmanager
    def installed(self, wifi: bool = True):
        """The kernel's door, on a machine whose interface 3 is a Wi-Fi one,
        or isn't."""
        with tempfile.TemporaryDirectory() as tmp:
            interfaces = pathlib.Path(tmp)
            for name, index in (("lo", 1), ("net0", 3)):
                (interfaces / name).mkdir()
                (interfaces / name / "ifindex").write_text(f"{index}\n")
            if wifi:
                (interfaces / "net0" / "phy80211").symlink_to("../../ieee80211/phy0")
            with mock.patch.multiple(nl80211, socket=_module(self), INTERFACES=interfaces):
                yield self


def _module(sockets) -> types.SimpleNamespace:
    """What nl80211 sees of the module: the rest of Silux has the real one."""
    return types.SimpleNamespace(socket=sockets, AF_NETLINK=socket.AF_NETLINK,
                                 SOCK_RAW=socket.SOCK_RAW, SOCK_CLOEXEC=socket.SOCK_CLOEXEC)


class TestOnlyThreeQuestions(unittest.TestCase):

    def test_these_and_by_their_numbers(self):
        """In the header, 19 is NEW_STATION, an order: two away from asking."""
        self.assertEqual(nl80211.QUESTIONS, frozenset({1, 5, 17}))

    def test_anything_else_is_refused_before_a_socket_is_opened(self):
        kernel = FakeKernel()
        with kernel.installed():
            for command in set(range(256)) - {1, 5, 17}:
                with self.assertRaises(nl80211.NotAQuestion):
                    nl80211.ask(command, 3)
        self.assertEqual((kernel.sockets, kernel.asked), (0, []))

    def test_what_a_reading_asks(self):
        kernel = FakeKernel()
        with kernel.installed():
            nl80211.link(3)
            nl80211.fastest(3)
        self.assertEqual(kernel.asked, [(17, True), (5, False), (1, True)])

    def test_the_headers_numbers(self):
        header = pathlib.Path("/usr/include/linux/nl80211.h")
        if not header.is_file():
            self.skipTest("without the kernel's headers")
        text = header.read_text()
        for before, after in (("NL80211_CMD_GET_WIPHY,", "NL80211_CMD_SET_WIPHY,"),
                              ("NL80211_CMD_GET_INTERFACE,", "NL80211_CMD_SET_INTERFACE,"),
                              ("NL80211_CMD_GET_STATION,", "NL80211_CMD_SET_STATION,")):
            self.assertLess(text.index(before), text.index(after))


class TestAMachineWithoutWifi(unittest.TestCase):
    """The first question names nl80211, and a kernel without it loads
    cfg80211 to answer: a desktop had the module loaded by asking (December
    2026)."""

    LOADED = pathlib.Path("/sys/module/cfg80211")

    def test_the_kernel_isnt_asked(self):
        """By the door itself, whoever comes: no socket, so nothing to load."""
        kernel = FakeKernel()
        with kernel.installed(wifi=False):
            for index in (3, 1, 7):              # a wired one, lo and one that isn't there
                self.assertEqual((nl80211.link(index), nl80211.fastest(index)), (None, None))
                for command in nl80211.QUESTIONS:
                    self.assertEqual(nl80211.ask(command, index), [])
        self.assertEqual(kernel.sockets, 0)

    def test_nor_about_this_machines_wired_ones(self):
        kernel = FakeKernel()
        with mock.patch.object(nl80211, "socket", _module(kernel)):
            for path in nl80211.INTERFACES.glob("*/ifindex"):
                if not (path.parent / "phy80211").is_symlink():
                    nl80211.link(int(path.read_text()))
                    nl80211.fastest(int(path.read_text()))
        self.assertEqual(kernel.sockets, 0)

    def test_a_whole_reading_of_this_machine_loads_nothing(self):
        if self.LOADED.exists():
            self.skipTest("this machine has cfg80211 loaded already: nothing would be seen")
        collector = Collector()
        self.addCleanup(collector.close)
        for _reading in range(2):
            collector.snapshot()
        self.assertFalse(self.LOADED.exists())


class TestTheLink(unittest.TestCase):

    def _link(self, **kernel):
        with FakeKernel(**kernel).installed():
            return nl80211.link(3)

    def test_as_iw_printed_it(self):
        self.assertEqual(self._link(), READING)
        self.assertEqual((LINK.band_ghz, LINK.channel), (5.0, 60))
        self.assertEqual(render.wifi_channel(LINK),
                         f"60 · 5 GHz · {_('net.wifi.width').format(mhz=80)}")
        self.assertEqual(render.wifi_signal(LINK), "−69 dBm")

    def test_each_band_and_its_channels(self):
        for freq, band, channel in ((2412, 2.4, 1), (2437, 2.4, 6), (2472, 2.4, 13),
                                    (2484, 2.4, 14), (5180, 5, 36), (5825, 5, 165),
                                    (5955, 6, 1), (7115, 6, 233), (58320, None, None),
                                    (None, None, None)):
            with self.subTest(freq):
                link = WifiLink(freq_mhz=freq)
                self.assertEqual((link.band_ghz, link.channel), (band, channel))

    def test_without_a_router_or_with_several_there_is_none(self):
        """Not connected; an access point's own clients, or a mesh's."""
        self.assertIsNone(self._link(stations=()))
        self.assertIsNone(self._link(stations=(_station(), _station(rx=60))))

    def test_a_card_that_gives_wifi_has_no_link_of_its_own(self):
        """A laptop sharing its connection with one phone showed the phone's
        speed and signal as its router's. MADE UP: the same link, on each
        kind of interface the kernel has."""
        self.assertIn(_u32(5, 2), INTERFACE)
        for iftype in range(15):
            with self.subTest(iftype=iftype):
                link = self._link(interface=INTERFACE.replace(_u32(5, 2), _u32(5, iftype)))
                # A station, and a client of another device's Wi-Fi Direct.
                self.assertEqual(link is not None, iftype in (2, 8))
        self.assertIsNone(self._link(interface=INTERFACE.replace(_u32(5, 2), b"")))

    def test_what_a_driver_doesnt_say(self):
        bare = _u32(3, 3) + _attribute(6, ROUTER) + _attribute(21, b"")
        # What kind of interface it is, it always does (`nl80211_send_iface`).
        self.assertEqual(self._link(stations=(bare,), interface=_u32(3, 3) + _u32(5, 2)),
                         nl80211.Reading())
        link = WifiLink()
        self.assertEqual((render.wifi_channel(link), render.wifi_signal(link)), (None, None))
        self.assertIsNone(render.link_summary(mock.Mock(wifi=link)))

    def test_a_speed_that_isnt_the_links(self):
        """6 Mb/s on a link with MCS is what control goes at. On an old
        network it is the link's, and a driver that says no MCS is known by
        figures no old network has."""
        def interface(width: int | None) -> bytes:
            return (_u32(3, 3) + _u32(5, 2) + _u32(38, 5300)
                    + (b"" if width is None else _u32(159, width)))

        for why, width, rx, tx, mcs, seen in (
                ("a Steam Deck's upload", 3, 3510, 60, (True, False), (351_000, None)),
                ("at 20 MHz, with its MCS", 3, 780, 65, (True, True), (78_000, 6500)),
                ("a step that is an old figure too", 2, 540, 60, (True, True), (54_000, 6000)),
                ("a Raspberry Pi's, with no MCS", 3, 2340, 1950, (False, False),
                 (234_000, 195_000)),
                ("the same, a control packet", 3, 2340, 240, (False, False), (234_000, None)),
                ("an 802.11g network", 0, 540, 60, (False, False), (54_000, 6000)),
                ("no channel, one with MCS", None, 1300, 60, (True, False), (130_000, None)),
                ("no channel nor MCS", None, 540, 110, (False, False), (54_000, 11_000))):
            with self.subTest(why):
                link = self._link(stations=(_station(rx, tx, mcs=mcs),),
                                  interface=interface(width))
                self.assertEqual((link.rx_kbps, link.tx_kbps), seen)

    def test_a_kernel_that_refuses_or_is_silent(self):
        for refused in (errno.EOPNOTSUPP, errno.EPERM, errno.ENODEV):
            self.assertIsNone(self._link(refuses=refused))
        for error in (TimeoutError, OSError):
            sockets = mock.Mock(side_effect=error)
            with FakeKernel().installed(), mock.patch.object(nl80211, "socket", _module(sockets)):
                self.assertIsNone(nl80211.link(3))
                self.assertIsNone(nl80211.fastest(3))
            self.assertEqual(sockets.call_count, 2)

    def test_a_message_cut_short_is_no_figure(self):
        for size in range(0, len(_station()), 3):
            nl80211.read_link([INTERFACE[:size]], [_station()[:size]])
        self.assertEqual(list(nl80211.attributes(b"\x02\0\x01\0")), [])


# `iw dev wlan0 link` on a Steam Deck LCD (RTL8822CE, rtw88_8822ce), every two
# seconds, downloading: down and up in Mb/s, as it printed them. Every 6.0 came
# without an MCS. Silux measured 148 Mb/s coming in on the same link, and 372
# at its peak.
DECK = ((351.0, 6.0), (52.0, 13.0), (58.5, 27.0), (78.0, 6.0), (65.0, 6.0), (351.0, 6.0),
        (78.0, 6.5), (78.0, 6.0), (78.0, 6.0), (78.0, 6.0), (351.0, 13.0), (78.0, 6.0),
        (78.0, 6.0), (78.0, 6.0), (78.0, 130.0))


class TestTheSpeedOfAMinute(unittest.TestCase):
    """The kernel gives one packet's. A link of 351 Mb/s said 78 in nine
    readings of fifteen, under the traffic that was going through it."""

    def _watched(self, readings, seconds: int = 200, traffic=lambda _second: (0.0, 0.0),
                 every: float = 1.0, freq=lambda _second: 5300,
                 connected=lambda _second: True, mcs=None) -> list:
        """What is said each second, with the kernel giving these readings in
        turn, again and again. `traffic`: bytes a second, down and up."""
        links, said = wifi.WifiLinks(), []
        kernel = FakeKernel()
        with tempfile.TemporaryDirectory() as tmp, kernel.installed(), \
                mock.patch.object(wifi, "time") as clock:
            (pathlib.Path(tmp) / "phy80211").symlink_to("../../ieee80211/phy0")
            for step in range(int(seconds / every) + 1):
                second = step * every
                rx, tx = readings[int(second / wifi.EVERY_S) % len(readings)]
                kernel.answers[17] = [_station(
                    round(rx * 10), round(tx * 10),
                    mcs=mcs or (True, tx != 6.0))]
                kernel.answers[5] = [_u32(3, 3) + _u32(5, 2) + _u32(38, freq(second)) + _u32(159, 3)]
                clock.monotonic.return_value = 1000.0 + second
                down, up = traffic(second)
                said.append(links.of("wlan0", pathlib.Path(tmp), 3, connected(second),
                                     NetworkTraffic(rx_rate_bps=down, tx_rate_bps=up))[0])
        return said

    def test_a_steam_decks(self):
        said = self._watched(DECK, traffic=lambda _second: (18.5e6, 265e3))
        for link in said[:10]:
            self.assertEqual((link.speed_pending, link.rx_kbps, link.tx_kbps), (True, None, None))
        for link in said[10:60]:
            self.assertEqual((link.speed_pending, link.rx_kbps, link.tx_kbps),
                             (True, 351_000, None))
        for link in said[60:]:
            self.assertEqual((link.speed_pending, link.rx_kbps, link.tx_kbps),
                             (False, 351_000, 130_000))
        text = render.link_summary(mock.Mock(wifi=said[-1]))
        for figure in ("351 Mb/s", "130 Mb/s"):
            self.assertIn(figure, text)
        self.assertEqual(render.link_summary(mock.Mock(wifi=said[0])), _("net.wifi.pending"))

    def test_the_download_in_ten_seconds(self):
        """Wherever in its readings it is opened, they already have a 351; the
        upload's 130 is in one of ten, so that way it only says it is still
        being measured: neither a figure nor silence."""
        for first in range(10):
            with self.subTest(first=first + 1):
                said = self._watched(DECK[first:] + DECK[:first], seconds=10)
                self.assertEqual([link.rx_kbps for link in said], [None] * 10 + [351_000])
                text = render.link_summary(mock.Mock(wifi=said[-1]))
                self.assertEqual(text, _("net.wifi.seconds").format(
                    down=_("net.wifi.down").format(speed="351 Mb/s")))
        for language, words in (("es", ("en los últimos segundos", "la subida aún se mide")),
                                ("en", ("in the last few seconds", "upload still being measured"))):
            with i18n.speaking(language):
                text = render.link_summary(mock.Mock(wifi=said[-1]))
            for part in ("351 Mb/s", *words):
                self.assertIn(part, text)

    def test_nor_in_ten_seconds_below_what_goes_through_it(self):
        slow = [row for row in DECK if row[0] < 100]
        said = self._watched(slow, traffic=lambda _second: (18.5e6, 265e3))
        self.assertEqual({link.rx_kbps for link in said[10:]}, {148_000})

    def test_in_ten_seconds_only_if_a_reading_is_of_use(self):
        """What goes through it doesn't make one."""
        said = self._watched([(6.0, 6.0)] * 10 + [(351.0, 13.0)] + [(6.0, 6.0)] * 200,
                             traffic=lambda _second: (18.5e6, 265e3), mcs=(False, False))
        self.assertEqual({link.rx_kbps for link in said[:20]}, {None})
        self.assertEqual(render.link_summary(mock.Mock(wifi=said[19])), _("net.wifi.pending"))
        self.assertEqual({link.rx_kbps for link in said[20:60]}, {351_000})

    def test_never_below_what_goes_through_it(self):
        """Its peak, 46543 kB/s, is 372 Mb/s: over the best reading, for the
        minute it is in."""
        said = self._watched(DECK, traffic=lambda second: (
            46_543e3 if second == 90 else 18.5e6, 265e3))
        self.assertEqual({link.rx_kbps for link in said[60:90]}, {351_000})
        self.assertEqual({link.rx_kbps for link in said[90:151]}, {372_344})
        self.assertEqual({link.rx_kbps for link in said[151:]}, {351_000})
        # And with only the slow ones, as at the time of the captures.
        slow = [row for row in DECK if row[0] < 100]
        for link in self._watched(slow, traffic=lambda _second: (18.5e6, 265e3))[60:]:
            self.assertEqual(link.rx_kbps, 148_000)

    def test_a_way_with_nothing_of_use_isnt_said(self):
        """However much goes that way: it would be a figure of ours alone."""
        said = self._watched([(351.0, 6.0)], traffic=lambda _second: (18.5e6, 5e6))
        self.assertEqual((said[-1].rx_kbps, said[-1].tx_kbps), (351_000, None))
        text = render.link_summary(mock.Mock(wifi=said[-1]))
        self.assertIn("351 Mb/s", text)
        self.assertNotIn(_("net.wifi.up").format(speed="").strip(), text)
        said = self._watched([(6.0, 6.0)], mcs=(False, False))
        self.assertFalse(said[-1].speed_pending)
        self.assertIsNone(render.link_summary(mock.Mock(wifi=said[-1])))

    def test_a_raspberry_pis(self):
        """Its driver says no MCS, and the same two figures every time."""
        said = self._watched([(234.0, 195.0)], mcs=(False, False))
        self.assertEqual({(link.rx_kbps, link.tx_kbps) for link in said[60:]},
                         {(234_000, 195_000)})

    def test_what_starts_the_minute_again(self):
        """Another channel, being disconnected, and a while without looking."""
        for why, changes in (
                ("channel", {"freq": lambda second: 5300 if second < 100 else 2437}),
                ("disconnected", {"connected": lambda second: second != 100})):
            with self.subTest(why):
                said = self._watched(DECK, **changes)
                first = 100 if why == "channel" else 101
                self.assertFalse(said[99].speed_pending)
                self.assertTrue(all(link.speed_pending for link in said[first:first + 60]))
                self.assertFalse(said[first + 60].speed_pending)
        self.assertTrue(all(link.speed_pending for link in
                            self._watched(DECK, every=wifi.GAP_S + 1)))
        # A slow sampling still gets there.
        self.assertFalse(self._watched(DECK, every=10.0)[-1].speed_pending)


class TestTheFastest(unittest.TestCase):
    """By what the card declares and the standard's figures: those every such
    card is sold by."""

    def _bands(self, *card) -> dict[str, int] | None:
        with FakeKernel(card=card).installed():
            return nl80211.fastest(3)

    def _fastest(self, *card) -> int | None:
        said = self._bands(*card)
        return max(said.values()) if said else None

    def _maximum(self, said) -> str:
        """As it is read, in Spanish and in English."""
        mbps, bands = wifi.fastest_of(said)
        card = mock.Mock(kind="wifi", card_max_mbps=mbps, card_max_bands=bands)
        texts = []
        for language in ("es", "en"):
            with i18n.speaking(language):
                texts.append(render.card_maximum(card))
        return " / ".join(texts)

    def test_the_band_it_goes_that_fast_in(self):
        """A Steam Deck on 2.4 GHz said «867 Mb/s», which it only does on 5.
        Its band is said if the card declares another where it goes slower."""
        two, five = _ht(2, 0x62), _ht(2, 0x62) + _vht(0xFFFA, 0x20)
        six = _he(0x0C, 0xFFFA, 0xFFFA)
        for name, card, said, text in (
                ("Wi-Fi 5 with two streams", _bands(two=two, five=five), {"2.4": 300, "5": 867},
                 "867 Mb/s, en 5 GHz / 867 Mb/s, on 5 GHz"),
                ("a Raspberry Pi 3 B+'s kind", CARD, {"2.4": 72, "5": 433},
                 "433 Mb/s, en 5 GHz / 433 Mb/s, on 5 GHz"),
                ("as fast in two of three", _bands(two=_he(0x02, 0xFFFA), five=six, six=six),
                 {"2.4": 574, "5": 2402, "6": 2402},
                 "2.4 Gb/s, en 5 y 6 GHz / 2.4 Gb/s, on 5 and 6 GHz"),
                ("as fast in all", _bands(two=two, five=two), {"2.4": 300, "5": 300},
                 "300 Mb/s / 300 Mb/s"),
                ("faster on 2.4", _bands(two=two, five=_ht(1, 0x20)), {"2.4": 300, "5": 72},
                 "300 Mb/s, en 2.4 GHz / 300 Mb/s, on 2.4 GHz"),
                ("one band alone", _bands(two=two), {"2.4": 300}, "300 Mb/s / 300 Mb/s"),
                ("nothing said of the other", _bands(two=two, five=b""), {"2.4": 300},
                 "300 Mb/s / 300 Mb/s")):
            with self.subTest(name):
                self.assertEqual(self._bands(card), said)
                self.assertEqual(self._maximum(said), text)

    def test_a_dump_with_the_figure_alone(self):
        """The first reports with a Wi-Fi read: no band, as none was kept."""
        self.assertEqual(wifi.fastest_of(867), (867, ()))
        self.assertEqual(wifi.fastest_of(None), (None, ()))
        self.assertEqual(self._maximum(867), "867 Mb/s / 867 Mb/s")

    def test_each_kind(self):
        three = 0xFFEA                                   # three streams, MCS 9
        for name, card, fastest in (
                ("Wi-Fi 4, 20 MHz, one", _bands(two=_ht(1, 0x20)), 72),
                ("Wi-Fi 4, 40 MHz, two", _bands(two=_ht(2, 0x62)), 300),
                ("Wi-Fi 4, the long pause", _bands(two=_ht(1, 0)), 65),
                ("Wi-Fi 5, one stream", CARD, 433),
                ("Wi-Fi 5, two", _bands(five=_ht(2, 0x62) + _vht(0xFFFA, 0x20)), 867),
                ("Wi-Fi 5, three", _bands(five=_ht(3, 0x62) + _vht(three, 0x20)), 1300),
                ("Wi-Fi 5, 160 MHz", _bands(five=_vht(0xFFFA, 0x64)), 1733),
                ("Wi-Fi 6, 80 MHz", _bands(five=_he(0x04, 0xFFFA)), 1201),
                ("Wi-Fi 6, 160 MHz", _bands(two=_he(0x02, 0xFFFA),
                                            five=_he(0x0C, 0xFFFA, 0xFFFA)), 2402),
                ("Wi-Fi 6, 2.4 GHz alone", _bands(two=_he(0x02, 0xFFFA)), 574),
                ("Wi-Fi 7, 320 MHz", _bands(six=_he(0x0C, 0xFFFA, 0xFFFA, eht=(
                    0x02, bytes([0x22, 0x22, 0x22] * 3)))), 5765),
                ("Wi-Fi 7 without 6 GHz", _bands(five=_he(0x0C, 0xFFFA, 0xFFFA, eht=(
                    0x02, bytes([0x22, 0x22, 0x22] * 3)))), 2882)):
            with self.subTest(name):
                self.assertEqual(self._fastest(card), fastest)

    def test_a_band_in_pieces(self):
        """The kernel sends a card's band in as many as it needs."""
        self.assertEqual(self._fastest(_bands(five=_ht(1, 0x62)),
                                       _bands(five=_vht(0xFFFE, 0x20))), 433)

    def test_the_limit_it_states(self):
        """Two streams it can receive, but no more than 390 Mb/s."""
        self.assertEqual(self._fastest(_bands(five=_vht(0xFFFA, 0x20, limit=390))), 433)

    def test_what_would_be_supposing_isnt_said(self):
        for name, card in (("nothing declared", _bands(five=b"")),
                           ("some widths with fewer streams", _bands(
                               five=_vht(0xFFFA, 0x40000020))),
                           ("only as an access point", _bands(five=_he(0x04, 0xFFFA, iftype=3)))):
            with self.subTest(name):
                self.assertIsNone(self._fastest(card))

    def test_wi_fi_5_at_2_4_ghz_doesnt_count(self):
        """Not the standard's: some drivers declare it, with no 80 MHz there."""
        self.assertEqual(self._fastest(_bands(two=_ht(1, 0x20) + _vht(0xFFFE, 0x20))), 72)


class TestOnTheMachine(unittest.TestCase):
    """A made-up Raspberry Pi with that kernel."""

    FILES = {**made_up.raspberry_pi(), f"{WIFI}/ifindex": "3\n", f"{WIFI}/carrier": "1\n",
             f"{WIFI}/phy80211": Link("sys/class/ieee80211/phy0"),
             "sys/class/ieee80211/phy0/index": "0\n"}

    def _read(self, kernel, files: dict | None = None, times: int = 1, first: float = 0.0,
              window: float = 0.0):
        """`first` and `window`: how long the link is watched before its
        download is said, and both ways."""
        asked = mock.Mock(wraps=sysroot, recorded=lambda _space, _key, function, *args, kind=None:
                          function(*args))
        with made_up.mounted(files or self.FILES), kernel.installed(), \
                mock.patch.multiple(wifi, sysroot=asked, FIRST_S=first, WINDOW_S=window):
            collector = Collector()
            try:
                snapshots = [collector.snapshot() for _n in range(times)]
            finally:
                collector.close()
        self.snapshot = snapshots[-1]
        return {card.name: card for card in self.snapshot.network}["wlan0"]

    def test_everywhere_and_never_whose_network_it_is(self):
        from silux.ui import full_report
        from tests import qt

        qt.app()
        card = self._read(FakeKernel())
        self.assertEqual((card.wifi, card.card_max_mbps, card.card_max_bands, card.speed_mbps),
                         (LINK, 433, (5.0,), None))
        window = full_report.build(self.snapshot)
        page = window.split(f"\n## {_('nav.network')}\n")[1].split("\n## ")[0]
        terminal = cli.dump(self.snapshot, cli.Style(False))
        speed = _("net.wifi.minute").format(ways=render.enumeration([
            _(key).format(speed=f"{mbps} Mb/s") for key, mbps in
            (("net.wifi.down", 234), ("net.wifi.up", 195))]))
        maximum = _("net.wifi.max.band").format(speed="433 Mb/s", bands="5")
        for text in (page, terminal):
            for said in (speed, render.wifi_channel(LINK), "−69 dBm", maximum):
                self.assertIn(said, text)
        data = to_jsonable(self.snapshot)
        said = next(i for i in data["network"] if i["name"] == "wlan0")
        self.assertEqual(said["wifi"], {
            **dataclasses.asdict(LINK), "band_ghz": 5.0, "channel": 60})
        self.assertEqual((said["card_max_mbps"], said["card_max_bands"]), (433, [5.0]))
        for text in (window, terminal, str(data), repr(self.snapshot)):
            for secret in (NETWORK.decode(), ROUTER.hex(":"), ROUTER.hex()):
                self.assertNotIn(secret, text)

    def _said_everywhere(self) -> tuple[str, str, str]:
        """The window's report, the terminal's and the terminal's view."""
        from silux import report
        from silux.ui import full_report
        from tests import qt

        qt.app()
        return (full_report.build(self.snapshot), report.build(self.snapshot),
                cli.dump(self.snapshot, cli.Style(False)))

    def test_without_ten_seconds_no_figure(self):
        """The terminal and a report take a reading or two: one packet's
        speed, 78 Mb/s or 351 by chance, as a Steam Deck's report said."""
        card = self._read(FakeKernel(), times=2, first=10.0, window=60.0)
        self.assertEqual((card.wifi.speed_pending, card.wifi.rx_kbps, card.wifi.tx_kbps),
                         (True, None, None))
        self.assertEqual((card.wifi.channel, card.wifi.signal_dbm, card.card_max_mbps),
                         (60, -69, 433))
        for text in self._said_everywhere():
            self.assertIn(_("net.wifi.pending"), text)
            for figure in ("234", "195"):
                self.assertNotIn(f"{figure} Mb/s", text)

    def test_without_a_minute_the_download_alone(self):
        self._read(FakeKernel(), window=60.0)
        for text in self._said_everywhere():
            self.assertIn(_("net.wifi.seconds").format(
                down=_("net.wifi.down").format(speed="234 Mb/s")), text)
            self.assertNotIn("195 Mb/s", text)

    def test_a_slower_link_is_no_problem(self):
        """It goes from 433 to 6.5 by itself: no notice, nothing in red."""
        before = self._read(FakeKernel())
        notes, health = self.snapshot.notes, self.snapshot.health if hasattr(
            self.snapshot, "health") else None
        after = self._read(FakeKernel(stations=(_station(rx=65, tx=130, signal=-88),)))
        self.assertEqual((after.wifi.rx_kbps, after.wifi.tx_kbps), (6500, 13_000))
        self.assertEqual({n.path for n in self.snapshot.notes}, {n.path for n in notes})
        self.assertEqual(before.card_max_mbps, after.card_max_mbps)
        if health is not None:
            self.assertEqual(self.snapshot.health, health)

    def test_the_link_again_every_two_seconds_and_the_maximum_once(self):
        kernel = FakeKernel()
        clock = mock.Mock(monotonic=mock.Mock(side_effect=[100.0, 101.0, 102.5]))
        with mock.patch.object(wifi, "time", clock):
            self._read(kernel, times=3)
        self.assertEqual([kernel.asked.count(q) for q in ((1, True), (17, True))], [1, 2])

    def test_one_not_connected_has_a_maximum_and_no_link(self):
        kernel = FakeKernel()
        card = self._read(kernel, {**self.FILES, f"{WIFI}/operstate": "down\n",
                                   f"{WIFI}/carrier": "0\n"})
        self.assertEqual((card.wifi, card.card_max_mbps), (None, 433))
        self.assertEqual(kernel.asked, [(1, True)])

    def test_switched_off_with_the_window_open(self):
        """Its speed, channel and signal go, and what the card can do stays,
        awake or asleep: it was asked already, and it isn't asked again."""
        from silux.settings import Preferences
        from silux.ui import full_report, theme
        from silux.ui.pages.network import NetworkPage
        from tests import qt

        kernel, device = FakeKernel(), WIFI.split("/net/")[0]
        page = NetworkPage(theme.palette_for(qt.app(), "dark"), Preferences().normalized())
        asked = mock.Mock(wraps=sysroot, recorded=lambda _space, _key, function, *args, kind=None:
                          function(*args))
        files = {**self.FILES, f"{device}/power/runtime_status": "active\n"}
        with made_up.mounted(files) as root, kernel.installed(), \
                mock.patch.multiple(wifi, sysroot=asked, FIRST_S=0.0, WINDOW_S=0.0):
            collector = Collector()
            self.addCleanup(collector.close)
            for why, state, carrier, power in (("on", "up", 1, "active"), ("off", "down", 0, "active"),
                                               ("off and asleep", "down", 0, "suspended"),
                                               ("on again", "up", 1, "active")):
                with self.subTest(why):
                    (root / WIFI / "operstate").write_text(f"{state}\n")
                    (root / WIFI / "carrier").write_text(f"{carrier}\n")
                    (root / device / "power/runtime_status").write_text(f"{power}\n")
                    snapshot, before = collector.snapshot(), len(kernel.asked)
                    page.apply(snapshot)
                    text = full_report.page_text(page).split("wlan0\n")[-1]
                    link = [f"{_('net.field.speed')}: ", f"{_('net.field.channel')}: ",
                            f"{_('net.field.signal')}: "]
                    self.assertEqual([row for row in link if row in text], link if carrier else [])
                    self.assertIn(f"{_('net.field.cardmax')}: 433 Mb/s", text)
                    if not carrier:
                        page.apply(collector.snapshot())
                        self.assertEqual(len(kernel.asked), before)
        self.assertEqual(kernel.asked.count((1, True)), 1)

    def test_who_isnt_asked(self):
        device = WIFI.split("/net/")[0]
        no_cfg80211 = {k: v for k, v in self.FILES.items() if "phy80211" not in k}
        for why, files in (("asleep", {**self.FILES,
                                       f"{device}/power/runtime_status": "suspended\n"}),
                           ("without cfg80211", {**no_cfg80211, f"{WIFI}/wireless/x": ""})):
            with self.subTest(why):
                kernel = FakeKernel()
                card = self._read(kernel, files)
                self.assertEqual((card.kind, card.wifi, card.card_max_mbps), ("wifi", None, None))
                self.assertEqual(kernel.sockets, 0)

    def test_a_dump_keeps_the_figures_and_nothing_else(self):
        """Under the interface's name, covered as everywhere if it was put by
        hand. A reading, as the machine gave it: the minute isn't in it."""
        answers = {"wifilink": {"wlan0": dataclasses.asdict(READING)},
                   "wifimax": {"wlan0": {"2.4": 72, "5": 433}}}
        with made_up.mounted(self.FILES) as root, tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(sysroot._recorded(), answers):
                folder = volcado.dump("made-up", pathlib.Path(tmp),
                                      own=privacidad._own_serials(str(root)))
            with volcado.mounted(folder):
                collector = Collector()
                card = {c.name: c for c in collector.snapshot().network}["wlan0"]
                kept = {space: sysroot._recorded()[space] for space in answers}
                collector.close()
        self.assertEqual(kept, answers)
        self.assertEqual((card.wifi, card.card_max_mbps, card.card_max_bands), (
            dataclasses.replace(LINK, rx_kbps=None, tx_kbps=None, speed_pending=True), 433, (5.0,)))

    def test_the_machine_the_tests_run_on(self):
        """If it has a Wi-Fi. Never without one: the kernel would load
        cfg80211 to answer."""
        for path in pathlib.Path("/sys/class/net").glob("*/phy80211"):
            index = int((path.parent / "ifindex").read_text())
            found = nl80211.link(index)
            self.assertTrue(found is None or isinstance(found, nl80211.Reading))

    def _x86(self, dump: str, kernel):
        """That machine's cards, by name, with this kernel answering about
        its interface 3. The dumps are from before Silux asked."""
        asked = mock.Mock(wraps=sysroot, recorded=lambda _space, _key, function, *args, kind=None:
                          function(*args))
        with volcado.mounted(EQUIPOS / dump), kernel.installed(), \
                mock.patch.multiple(wifi, sysroot=asked, FIRST_S=0.0, WINDOW_S=0.0):
            sysroot.forget()
            collector = Collector()
            try:
                self.snapshot = collector.snapshot()
            finally:
                collector.close()
        self.addCleanup(sysroot.forget)
        return {card.name: card for card in self.snapshot.network}

    def test_on_an_x86_with_wifi(self):
        """A laptop's card in the board, a desktop's USB adapter and an old
        laptop's (iwlwifi, rtw88 and b43)."""
        from silux.ui import full_report
        from tests import qt

        qt.app()
        for dump, name in (("i5-12450h", "wlp0s20f3"), ("ryzen3-4100", "wlp8s0f4u2"),
                           ("core2-t5550", "wlan0")):
            with self.subTest(dump):
                before = {card.name: card for card in shared_snapshot(EQUIPOS / dump).network}
                cards = self._x86(dump, FakeKernel())
                self.assertEqual((cards[name].wifi, cards[name].card_max_mbps), (LINK, 433))
                self.assertEqual(cards[name].model, before[name].model)
                self.assertIsNone(render.usb_narrower(cards[name]))
                self._others_as_they_were(before, cards, name)
                terminal = cli.dump(self.snapshot, cli.Style(False))
                page = full_report.build(self.snapshot).split(
                    f"\n## {_('nav.network')}\n")[1].split("\n## ")[0]
                for text in (page, terminal):
                    for said in (render.link_summary(cards[name]), render.wifi_channel(LINK),
                                 "−69 dBm", "433 Mb/s"):
                        self.assertIn(said, text)

    def test_on_an_x86_with_a_wifi_it_doesnt_use(self):
        """A desktop on its cable: the fastest its card can go, and no link."""
        kernel = FakeKernel()
        before = {card.name: card for card in shared_snapshot(EQUIPOS / "7800x3d").network}
        cards = self._x86("7800x3d", kernel)
        self.assertEqual((cards["wlan0"].wifi, cards["wlan0"].card_max_mbps), (None, 433))
        self.assertEqual(kernel.asked, [(1, True)])
        self._others_as_they_were(before, cards, "wlan0")

    def test_on_an_x86_without_wifi(self):
        """Nothing is asked, and its wired cards say what they said."""
        kernel = FakeKernel()
        for dump in ("5800x3d", "xeon-e3-1270v2", "qemu-kvm"):
            with self.subTest(dump):
                before = {card.name: card for card in shared_snapshot(EQUIPOS / dump).network}
                self._others_as_they_were(before, self._x86(dump, kernel))
        self.assertEqual(kernel.sockets, 0)

    def _others_as_they_were(self, before: dict, now: dict, wifi_card: str = "") -> None:
        self.assertEqual(set(before), set(now))
        for name in set(now) - {wifi_card}:
            # What is moving through them is another moment's.
            self.assertEqual(dataclasses.replace(now[name], traffic=before[name].traffic),
                             before[name])

    def test_a_dump_without_the_answer_shows_what_it_showed(self):
        for card in shared_snapshot(EQUIPOS / "7800x3d").network:
            self.assertIsNone(card.wifi)
            self.assertFalse({"wifi", "usb_mbps", "card_max_bands"} & set(to_jsonable(card)))


if __name__ == "__main__":
    unittest.main()
