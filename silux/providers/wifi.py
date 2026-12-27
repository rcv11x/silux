"""Each Wi-Fi card's link, live, and the fastest the card says it can go.

Asked by `nl80211`, which any user may, and never of a sleeping card. The
maximum doesn't change and is asked once; the link does by itself, with the
signal and the traffic, and only a connected card has one: it is asked again
every `EVERY_S`, as some cards' drivers ask their firmware for it.

The speed the kernel gives is one packet's, and many go slow whatever the
link gives: a Steam Deck's said 78 Mb/s in nine readings of fifteen and 351
in three, with 148 coming in. So the link's is the fastest of a whole minute
of them, each way. The download's is said from `FIRST_S` on, as its best soon
shows; the upload's comes far less often, so it waits for the minute. Nor is
it ever below what goes through the link: the most Silux measured in that time
counts as one more.
"""

from __future__ import annotations

import collections
import os
import time
from dataclasses import dataclass, field
from typing import Optional, Union

from .. import nl80211, sysroot
from ..model import NetworkTraffic, WifiLink
from .base import is_suspended

EVERY_S = 2.0
FIRST_S = 10.0
WINDOW_S = 60.0
# Longer than this without a sample, as with the machine asleep, and the
# minute starts again: what was seen before says nothing of now.
GAP_S = 15.0


@dataclass
class _Watch:
    """What has been seen of a link since it was made."""

    since: float
    asked: float
    sampled: float
    reading: nl80211.Reading
    # (when, down, up), in kb/s: the packets', and what went through.
    packets: collections.deque = field(default_factory=collections.deque)
    traffic: collections.deque = field(default_factory=collections.deque)

    def forget_before(self, when: float) -> None:
        for seen in (self.packets, self.traffic):
            while seen and seen[0][0] < when:
                seen.popleft()

    def fastest(self, way: int) -> Optional[int]:
        """The fastest one way; None without a packet that says it."""
        packets = [row[way] for row in self.packets if row[way]]
        if not packets:
            return None
        return max(packets + [row[way] for row in self.traffic if row[way]])


def _kbps(bytes_per_second: Optional[float]) -> Optional[int]:
    return None if bytes_per_second is None else round(bytes_per_second * 8 / 1000)


Maximum = tuple[Optional[int], tuple[float, ...]]


def fastest_of(said: Union[dict[str, int], int, None]) -> Maximum:
    """The fastest of what a card declares for each band, in Mb/s, and in
    which it goes that fast, in GHz, if it goes slower in another. A dump may
    have the figure alone, from before each band's was kept."""
    if not isinstance(said, dict):
        return said, ()
    best = max(said.values())
    bands = tuple(sorted(float(band) for band, mbps in said.items() if mbps == best))
    return best, bands if len(bands) < len(said) else ()


class WifiLinks:

    def __init__(self) -> None:
        self._links: dict[tuple[str, int], _Watch] = {}
        self._fastest: dict[tuple[str, int], Maximum] = {}

    def of(self, name: str, base, ifindex: Optional[int], connected: bool,
           traffic: NetworkTraffic) -> tuple[Optional[WifiLink], Maximum]:
        """The link and the maximum of the interface in `base`."""
        # `phy80211`: made by cfg80211, which is then loaded. Asking without
        # it would have the kernel load it.
        if ifindex is None or not os.path.lexists(base / "phy80211"):
            return None, (None, ())
        key = (name, ifindex)
        # Switched off, a card may fall asleep: what it said awake still holds.
        if is_suspended(base / "device"):
            return None, self._fastest.get(key, (None, ()))
        if key not in self._fastest:
            self._fastest[key] = fastest_of(
                sysroot.recorded("wifimax", name, nl80211.fastest, ifindex))
        watch = self._watch(key) if connected else None
        if watch is None:
            self._links.pop(key, None)
            return None, self._fastest[key]
        watch.traffic.append((watch.sampled, _kbps(traffic.rx_rate_bps),
                              _kbps(traffic.tx_rate_bps)))
        watch.forget_before(watch.sampled - WINDOW_S)
        watched, now = watch.sampled - watch.since, watch.reading
        return WifiLink(
            rx_kbps=watch.fastest(1) if watched >= FIRST_S else None,
            tx_kbps=watch.fastest(2) if watched >= WINDOW_S else None,
            freq_mhz=now.freq_mhz, width_mhz=now.width_mhz, signal_dbm=now.signal_dbm,
            speed_pending=watched < WINDOW_S), self._fastest[key]

    def _watch(self, key: tuple[str, int]) -> Optional[_Watch]:
        """What is seen of that link, asked again if it is time; None if the
        kernel doesn't say."""
        watch, now = self._links.get(key), time.monotonic()
        if watch is None or now - watch.asked >= EVERY_S:
            name, ifindex = key
            reading = sysroot.recorded("wifilink", name, nl80211.link, ifindex,
                                       kind=nl80211.Reading)
            if reading is None:
                return None
            # On another channel it is another link.
            if (watch is None or now - watch.sampled > GAP_S
                    or reading.freq_mhz != watch.reading.freq_mhz):
                watch = self._links[key] = _Watch(now, now, now, reading)
            watch.asked, watch.reading = now, reading
            watch.packets.append((now, reading.rx_kbps, reading.tx_kbps))
        watch.sampled = now
        return watch
