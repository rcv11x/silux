"""glibc's malloc: what is freed, given back to the system.

glibc keeps the memory freed in each arena unless asked. Through ctypes and
only with glibc; elsewhere it does nothing.

The arenas are not limited (`M_ARENA_MAX`): the CPU test runs its threads in
this process and allocates from all of them at once, and glibc fixes the
limit the first time it is reached, so it could not be lifted for the test.
"""

from __future__ import annotations

import ctypes
import functools
import os


@functools.cache
def _libc():
    try:
        if not os.confstr("CS_GNU_LIBC_VERSION"):
            return None
    except (ValueError, OSError):
        return None
    try:
        return ctypes.CDLL(None)
    except OSError:
        return None


def give_back() -> bool:
    """`malloc_trim(0)`: whether anything was given back."""
    libc = _libc()
    return bool(libc is not None and libc.malloc_trim(0))
