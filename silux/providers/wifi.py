"""Each Wi-Fi card's link, live, and the fastest the card says it can go.

Asked by `nl80211`, which any user may, and never of a sleeping card. The
maximum doesn't change and is asked once; the link does by itself, with the
signal and the traffic, and only a connected card has one: it is asked again
every `EVERY_S`, as some cards' drivers ask their firmware for it.
"""

from __future__ import annotations

import os
import time
from typing import Optional

from .. import nl80211, sysroot
from ..model import WifiLink
from .base import is_suspended

EVERY_S = 2.0


class WifiLinks:

    def __init__(self) -> None:
        self._links: dict[tuple[str, int], tuple[float, Optional[WifiLink]]] = {}
        self._fastest: dict[tuple[str, int], Optional[int]] = {}

    def of(self, name: str, base, ifindex: Optional[int],
           connected: bool) -> tuple[Optional[WifiLink], Optional[int]]:
        """The link and the maximum, in Mb/s, of the interface in `base`."""
        # `phy80211`: made by cfg80211, which is then loaded. Asking without
        # it would have the kernel load it.
        if ifindex is None or not os.path.lexists(base / "phy80211") \
                or is_suspended(base / "device"):
            return None, None
        key = (name, ifindex)
        if key not in self._fastest:
            self._fastest[key] = sysroot.recorded("wifimax", name, nl80211.fastest, ifindex)
        if not connected:
            self._links.pop(key, None)
            return None, self._fastest[key]
        asked, link = self._links.get(key, (float("-inf"), None))
        now = time.monotonic()
        if now - asked >= EVERY_S:
            link = sysroot.recorded("wifilink", name, nl80211.link, ifindex, kind=WifiLink)
            self._links[key] = (now, link)
        return link, self._fastest[key]
