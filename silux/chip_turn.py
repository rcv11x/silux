"""Turns between Silux's own processes to read a board's sensor chips.

A Super I/O chip is read by choosing a register and then its value. A driver
takes turns with itself, but not with another way into the same chip: Gigabyte's
firmware, behind `gigabyte_wmi`, reads the chip `it87` reads. Two at once give
a value that is another register's. The window reads them every second, and a
report's dump is made by another process (`annex.py`) while it goes on doing
so: they take turns here, a lock file both hold while they read one chip.

It only keeps Silux from getting in its own way: whatever else reads the chip
(another program, the firmware) knows nothing of it.
"""

from __future__ import annotations

import contextlib
import fcntl
import os
import time
from typing import Iterator, Optional

from . import sysroot

# Reading a chip takes milliseconds. Past this the other one is stuck in a
# driver: the chip is read as if there was no lock, and it isn't waited for
# again until `GIVE_UP_S` have gone by.
WAIT_S = 0.5
GIVE_UP_S = 30.0
STEP_S = 0.002

_descriptor: Optional[int] = None
_no_wait_until = 0.0


def lock_path() -> Optional[str]:
    """The lock file, in the folder that is this user's and goes with the
    session. None without that folder, and with a dump mounted: there is no
    chip to share."""
    folder = os.environ.get("XDG_RUNTIME_DIR")
    if not folder or sysroot.active():
        return None
    return os.path.join(folder, "silux-chips.lock")


def _lock_file() -> Optional[int]:
    """This process's own descriptor: one inherited would share its lock."""
    global _descriptor
    path = lock_path()
    if path is None:
        return None
    if _descriptor is None:
        try:
            _descriptor = os.open(
                path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
        except OSError:
            return None
    return _descriptor


def _take(descriptor: int) -> bool:
    global _no_wait_until
    limit = time.monotonic() + WAIT_S
    while True:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            now = time.monotonic()
            if now < _no_wait_until:
                return False
            if now >= limit:
                _no_wait_until = now + GIVE_UP_S
                return False
            time.sleep(STEP_S)
        except OSError:
            return False


@contextlib.contextmanager
def turn(shared: bool = True) -> Iterator[None]:
    """While a board's chip is read. `shared` False is any other file or
    chip: nothing is taken, so no slow disk keeps the window waiting. If this
    process dies, the kernel lets the lock go."""
    descriptor = _lock_file() if shared else None
    taken = descriptor is not None and _take(descriptor)
    try:
        yield
    finally:
        if taken:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
