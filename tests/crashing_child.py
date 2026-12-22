"""A child whose native code takes it down, for tests/test_logfile.py."""

import ctypes
import sys
import time


def no_core_dump() -> None:
    """Not one more crash in the system's list of whoever runs the tests."""
    ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE


def falls() -> None:
    no_core_dump()
    ctypes.string_at(0)


if __name__ == "__main__":
    if sys.argv[1] == "segv":
        falls()
    time.sleep(60)
