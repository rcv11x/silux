"""Snapshots an interval apart, as the sampler takes them.

A rate needs a window of at least half the sampling interval
(`silux/providers/counters.py`). Two snapshots taken one after the other in
a test are milliseconds apart, which the sampler never does: here the clock
stands still and moves the collector's interval between them, and only then.
`time.monotonic` is patched where it is looked up; the standard library's own
waits (threading, subprocess) took their copy at import and keep real time.
The boot clock (`CLOCK_BOOTTIME`) moves with it, and further only while the
machine is suspended (`suspend`); every other clock keeps real time.
"""

import contextlib
import time
from unittest import mock


class FakeClock:
    def __init__(self, start: float = 1000.0):
        self.now = start
        self.suspended = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds

    def suspend(self, seconds: float) -> None:
        """The machine suspended: the boot clock goes on, the monotonic one
        doesn't."""
        self.suspended += seconds


@contextlib.contextmanager
def fake_clock(start: float = 1000.0):
    clock = FakeClock(start)
    real = time.clock_gettime

    def clock_gettime(which):
        if which == time.CLOCK_BOOTTIME:
            return clock.now + clock.suspended
        return real(which)

    with mock.patch("time.monotonic", clock), mock.patch("time.clock_gettime", clock_gettime):
        yield clock


def next_snapshot(collector, clock: FakeClock):
    """The collector's next snapshot, one interval after the last."""
    clock.advance(collector.interval_s)
    return collector.snapshot()


def second_snapshot(collector):
    """The first snapshot with its rates: the second one, an interval later."""
    with fake_clock() as clock:
        collector.snapshot()
        return next_snapshot(collector, clock)


def later(snapshot, seconds: float = 1.0):
    """The same readings `seconds` later, as the next sample of a dump: the
    charts keep one point per sample, by its time."""
    import dataclasses
    return dataclasses.replace(snapshot, monotonic_ns=snapshot.monotonic_ns + round(seconds * 1e9))
