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

from silux import cli, nl80211, privacidad, render, sysroot, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import WifiLink, to_jsonable
from silux.providers import wifi
from tests import made_up_arm as made_up
from tests.made_up_arm import Link
from tests.test_equipos import EQUIPOS, shared_snapshot

FAMILY = 0x1C
NETWORK, ROUTER = b"The Garcia house", bytes.fromhex("00005e005342")
LINK = WifiLink(rx_kbps=234_000, tx_kbps=195_000, freq_mhz=5300, width_mhz=80, signal_dbm=-69)
WIFI = made_up.LINKS["sys/class/net/wlan0"]


def _attribute(kind: int, payload: bytes) -> bytes:
    return nl80211._attribute(kind, payload)


def _u32(kind: int, value: int) -> bytes:
    return _attribute(kind, struct.pack("=I", value))


def _rate(tenths: int) -> bytes:
    """As nl80211_put_sta_rate: the older figure too, if it fits."""
    return (_attribute(1, struct.pack("=H", tenths)) if tenths < 1 << 16 else b"") + _u32(5, tenths)


def _station(rx: int = 2340, tx: int = 1950, signal: int = -69) -> bytes:
    """nl80211_send_station: the router's address, and what is said of it."""
    about = (_attribute(7, struct.pack("=b", signal)) + b""
             + _attribute(8 | 0x8000, _rate(tx)) + _attribute(14 | 0x8000, _rate(rx)))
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
        self.assertEqual(self._link(), LINK)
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

    def test_what_a_driver_doesnt_say(self):
        bare = _u32(3, 3) + _attribute(6, ROUTER) + _attribute(21, b"")
        link = self._link(stations=(bare,), interface=_u32(3, 3))
        self.assertEqual(link, WifiLink())
        self.assertEqual((render.wifi_channel(link), render.wifi_signal(link)), (None, None))
        self.assertIsNone(render.link_summary(mock.Mock(wifi=link)))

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


class TestTheFastest(unittest.TestCase):
    """By what the card declares and the standard's figures: those every such
    card is sold by."""

    def _fastest(self, *card) -> int | None:
        with FakeKernel(card=card).installed():
            return nl80211.fastest(3)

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

    def _read(self, kernel, files: dict | None = None, times: int = 1):
        asked = mock.Mock(wraps=sysroot, recorded=lambda _space, _key, function, *args, kind=None:
                          function(*args))
        with made_up.mounted(files or self.FILES), kernel.installed(), \
                mock.patch.object(wifi, "sysroot", asked):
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
        self.assertEqual((card.wifi, card.card_max_mbps, card.speed_mbps), (LINK, 433, None))
        window = full_report.build(self.snapshot)
        page = window.split(f"\n## {_('nav.network')}\n")[1].split("\n## ")[0]
        terminal = cli.dump(self.snapshot, cli.Style(False))
        speed = " · ".join(_(key).format(speed=f"{mbps} Mb/s") for key, mbps in
                           (("net.wifi.down", 234), ("net.wifi.up", 195)))
        for text in (page, terminal):
            for said in (speed, render.wifi_channel(LINK), "−69 dBm", "433 Mb/s"):
                self.assertIn(said, text)
        data = to_jsonable(self.snapshot)
        self.assertEqual(next(i for i in data["network"] if i["name"] == "wlan0")["wifi"], {
            **dataclasses.asdict(LINK), "band_ghz": 5.0, "channel": 60})
        for text in (window, terminal, str(data), repr(self.snapshot)):
            for secret in (NETWORK.decode(), ROUTER.hex(":"), ROUTER.hex()):
                self.assertNotIn(secret, text)

    def test_a_slower_link_is_no_problem(self):
        """It goes from 433 to 6 by itself: no notice, nothing in red."""
        before = self._read(FakeKernel())
        notes, health = self.snapshot.notes, self.snapshot.health if hasattr(
            self.snapshot, "health") else None
        after = self._read(FakeKernel(stations=(_station(rx=60, tx=65, signal=-88),)))
        self.assertEqual(render.link_summary(after), " · ".join((
            _("net.wifi.down").format(speed="6.0 Mb/s"), _("net.wifi.up").format(speed="6.5 Mb/s"))))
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
        hand."""
        answers = {"wifilink": {"wlan0": dataclasses.asdict(LINK)}, "wifimax": {"wlan0": 433}}
        with made_up.mounted(self.FILES) as root, tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(sysroot._recorded(), answers):
                folder = volcado.dump("made-up", pathlib.Path(tmp),
                                      own=privacidad._own_serials(str(root)))
            with volcado.mounted(folder):
                collector = Collector()
                card = {c.name: c for c in collector.snapshot().network}["wlan0"]
                collector.close()
        self.assertEqual((card.wifi, card.card_max_mbps), (LINK, 433))

    def test_the_machine_the_tests_run_on(self):
        """If it has a Wi-Fi. Never without one: the kernel would load
        cfg80211 to answer."""
        for path in pathlib.Path("/sys/class/net").glob("*/phy80211"):
            index = int((path.parent / "ifindex").read_text())
            found = nl80211.link(index)
            self.assertTrue(found is None or isinstance(found, WifiLink))

    def _x86(self, dump: str, kernel):
        """That machine's cards, by name, with this kernel answering about
        its interface 3. The dumps are from before Silux asked."""
        asked = mock.Mock(wraps=sysroot, recorded=lambda _space, _key, function, *args, kind=None:
                          function(*args))
        with volcado.mounted(EQUIPOS / dump), kernel.installed(), \
                mock.patch.object(wifi, "sysroot", asked):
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
            self.assertFalse({"wifi", "usb_mbps"} & set(to_jsonable(card)))


if __name__ == "__main__":
    unittest.main()
