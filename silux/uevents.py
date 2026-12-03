"""Which kinds of device changed, from the kernel's own events.

The same events `udevadm monitor --kernel` shows (a disk, a USB device or a
card that comes or goes, a driver that binds), read without privileges and
without a thread: the collector empties the socket once a sample
(`DeviceChanges.update`). A provider keeps what it found (`Discovery`) and
looks again only when its subsystem had an event, or every REDISCOVER_S
anyway: for what changes without one (an address, an MTU) and where events
can't be read (a sandbox without netlink, a mounted dump).
"""

from __future__ import annotations

import socket
import time
from collections import Counter
from typing import Callable, Generic, Iterable, Optional, TypeVar

T = TypeVar("T")

REDISCOVER_S = 5.0
NETLINK_KOBJECT_UEVENT = 15
# The multicast group of the kernel's events; udev's own are another.
KERNEL_EVENTS = 1
MESSAGE_BYTES = 64 * 1024


class KernelEvents:
    """The kernel's device events since the last read, by subsystem."""

    def __init__(self) -> None:
        self._socket: Optional[socket.socket] = None
        try:
            listener = socket.socket(
                socket.AF_NETLINK, socket.SOCK_DGRAM | socket.SOCK_NONBLOCK | socket.SOCK_CLOEXEC,
                NETLINK_KOBJECT_UEVENT)
            listener.bind((0, KERNEL_EVENTS))
        except (OSError, AttributeError):
            return
        self._socket = listener

    def __call__(self) -> Optional[frozenset[str]]:
        """The subsystems with an event since the last call; None if that
        can't be known (no socket, or events were lost)."""
        if self._socket is None:
            return None
        subsystems = set()
        while True:
            try:
                message = self._socket.recv(MESSAGE_BYTES)
            except BlockingIOError:
                return frozenset(subsystems)
            except OSError:          # ENOBUFS: more events came than it holds
                return None
            for field in message.split(b"\0"):
                if field.startswith(b"SUBSYSTEM="):
                    subsystems.add(field[len(b"SUBSYSTEM="):].decode(errors="replace"))

    def close(self) -> None:
        if self._socket is not None:
            self._socket.close()
            self._socket = None


class DeviceChanges:
    """What each sample knows of the devices that changed: a count of events
    per subsystem, and whether it knows at all."""

    def __init__(self, source: Optional[Callable[[], Optional[frozenset[str]]]] = None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._source = source
        self.clock = clock
        self._events: Counter[str] = Counter()
        self.known = False

    def update(self) -> None:
        """Once a sample, before the providers read."""
        changed = self._source() if self._source is not None else None
        self.known = changed is not None
        self._events.update(changed or ())

    def events(self, subsystems: Iterable[str]) -> int:
        return sum(self._events[subsystem] for subsystem in subsystems)

    def close(self) -> None:
        close = getattr(self._source, "close", None)
        if close is not None:
            close()


class Discovery(Generic[T]):
    """What a provider finds once and looks for again only when it may have
    changed: an event of its subsystems, REDISCOVER_S gone by, or nothing
    known (without `changes`, every time, as a provider built on its own)."""

    def __init__(self, changes: Optional[DeviceChanges], subsystems: Iterable[str],
                 find: Callable[[], T]) -> None:
        self._changes = changes
        self._subsystems = tuple(subsystems)
        self._find = find
        self._found: Optional[tuple[T, int, float]] = None

    def get(self) -> T:
        changes = self._changes
        if changes is None or not changes.known or self._found is None:
            return self._look()
        value, events, at = self._found
        if (changes.events(self._subsystems) != events
                or changes.clock() - at >= REDISCOVER_S):
            return self._look()
        return value

    def forget(self) -> None:
        """Look again at the next `get`: what it found depends on something
        else that changed (the names it was given)."""
        self._found = None

    def _look(self) -> T:
        value = self._find()
        if self._changes is not None:
            self._found = (value, self._changes.events(self._subsystems), self._changes.clock())
        return value
