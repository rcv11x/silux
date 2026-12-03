"""What a provider finds once is looked for again when it may have changed:
an event of its subsystem, five seconds, or nothing known."""

import unittest

from silux.uevents import REDISCOVER_S, DeviceChanges, Discovery, KernelEvents


class FakeEvents:
    """The kernel's events, given by the test."""

    def __init__(self):
        self.next: object = frozenset()

    def __call__(self):
        changed, self.next = self.next, frozenset()
        return changed


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class TestDiscovery(unittest.TestCase):

    def setUp(self):
        self.events, self.clock = FakeEvents(), Clock()
        self.changes = DeviceChanges(self.events, self.clock)
        self.looked = 0
        self.discovery = Discovery(self.changes, ("block",), self.find)

    def find(self):
        self.looked += 1
        return self.looked

    def sample(self):
        self.changes.update()
        return self.discovery.get()

    def test_found_once_without_events(self):
        self.assertEqual([self.sample() for _ in range(4)], [1, 1, 1, 1])

    def test_an_event_of_its_subsystem(self):
        self.sample()
        self.events.next = frozenset({"block"})
        self.assertEqual((self.sample(), self.sample()), (2, 2))

    def test_an_event_of_another_subsystem(self):
        self.sample()
        self.events.next = frozenset({"usb"})
        self.assertEqual(self.sample(), 1)

    def test_every_few_seconds_anyway(self):
        self.sample()
        self.clock.now += REDISCOVER_S - 0.1
        self.assertEqual(self.sample(), 1)
        self.clock.now += 0.1
        self.assertEqual(self.sample(), 2)

    def test_events_lost_or_unknown(self):
        self.sample()
        self.events.next = None
        self.assertEqual(self.sample(), 2)
        self.assertEqual(self.sample(), 2)

    def test_on_its_own_every_time(self):
        """A provider built without the collector's `changes` (a test, a
        mounted dump) looks every time, as before."""
        alone = Discovery(None, ("block",), self.find)
        self.assertEqual([alone.get() for _ in range(3)], [1, 2, 3])

    def test_without_a_source_nothing_is_known(self):
        changes = DeviceChanges()
        changes.update()
        self.assertFalse(changes.known)


class FakeSocket:
    def __init__(self, messages):
        self.messages = list(messages)

    def recv(self, _size):
        if not self.messages:
            raise BlockingIOError
        message = self.messages.pop(0)
        if isinstance(message, Exception):
            raise message
        return message


class TestKernelEvents(unittest.TestCase):

    def events(self, messages):
        events = KernelEvents()
        events.close()
        events._socket = FakeSocket(messages)
        return events

    def test_the_subsystems_of_each_message(self):
        events = self.events([
            b"add@/devices/pci0000:00/usb1/1-2\0ACTION=add\0DEVPATH=/devices/pci0000:00/usb1/1-2"
            b"\0SUBSYSTEM=usb\0SEQNUM=5012\0",
            b"change@/devices/virtual/block/loop0\0ACTION=change\0SUBSYSTEM=block\0",
        ])
        self.assertEqual(events(), frozenset({"usb", "block"}))
        self.assertEqual(events(), frozenset())

    def test_events_lost(self):
        self.assertIsNone(self.events([OSError(105, "No buffer space available")])())

    def test_the_real_one_never_breaks(self):
        events = KernelEvents()
        self.addCleanup(events.close)
        self.assertIn(type(events()), (frozenset, type(None)))


if __name__ == "__main__":
    unittest.main()
