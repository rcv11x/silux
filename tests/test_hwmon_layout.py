"""hwmon walks its chips and reads their labels once, not every sample: again
when a chip comes or goes, when the names it gives change (the processor's),
or every few seconds. The readings, every sample."""

import unittest

from silux.providers.base import Draft
from silux.providers.hwmon import HwmonSensors
from silux.uevents import DeviceChanges
from tests.opened import opened_paths
from tests.test_equipos import EQUIPOS, _herramienta
from tests.test_uevents import Clock, FakeEvents


class TestTheChipsAreFoundOnce(unittest.TestCase):

    def setUp(self):
        self.events, self.clock = FakeEvents(), Clock()
        self.changes = DeviceChanges(self.events, self.clock)
        self.provider = HwmonSensors(changes=self.changes)
        self.brand = None

    def sample(self) -> tuple[int, int]:
        """Labels and readings opened in one sample."""
        self.changes.update()
        draft = Draft()
        if self.brand:
            draft.types = {"P": {"brand": self.brand}}
        with opened_paths() as paths:
            self.provider.collect(draft)
        return (len([p for p in paths if p.endswith("_label")]),
                len([p for p in paths if p.endswith("_input")]))

    def test_labels_once_readings_always(self):
        with _herramienta().mounted(EQUIPOS / "5800x3d"):
            first = self.sample()
            again = self.sample()
            self.events.next = frozenset({"hwmon"})
            after_an_event = self.sample()
            self.brand = "AMD Ryzen 7 5700X 8-Core Processor"
            renamed = self.sample()
        self.assertGreater(first[0], 0)
        self.assertEqual(again, (0, first[1]))
        self.assertEqual(after_an_event, first)
        self.assertEqual(renamed, first)


if __name__ == "__main__":
    unittest.main()
