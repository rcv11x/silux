"""What doesn't change is found once, not every sample: a provider looks for
its devices and reads what each one is again when the kernel says its kind
of device changed (`uevents`), or every few seconds. What changes is read
every sample."""

import pathlib
import unittest
from unittest import mock

from silux.providers.base import Draft
from silux.providers.hwmon import HwmonSensors
from silux.providers.network import NetworkInterfaces
from silux.providers.pci import PciDevices
from silux.providers.rapl import PowerLimits, RaplPower
from silux.providers.storage import Disks
from silux.uevents import DeviceChanges
from tests.opened import opened_paths
from tests.test_equipos import EQUIPOS, _herramienta
from tests.test_uevents import Clock, FakeEvents


class _FoundOnce(unittest.TestCase):
    """`provider(changes)` on `dump`; `counted(paths)` gives, from what one
    sample opened, (what is found once, what is read every sample)."""

    dump = "5800x3d"

    def setUp(self):
        self.events, self.clock = FakeEvents(), Clock()
        self.changes = DeviceChanges(self.events, self.clock)
        self.provider = self.make(self.changes)

    def draft(self) -> Draft:
        return Draft()

    def sample(self) -> tuple[int, int]:
        self.changes.update()
        draft = self.draft()
        with opened_paths() as paths:
            # As the collector does.
            if self.provider.available():
                self.provider.collect(draft)
        return self.counted(paths)

    def check(self, subsystem: str):
        with _herramienta().mounted(EQUIPOS / self.dump):
            first = self.sample()
            again = self.sample()
            self.events.next = frozenset({subsystem})
            after_an_event = self.sample()
            self.clock.now += 5.0
            later = self.sample()
        self.assertGreater(first[0], 0)
        self.assertGreater(first[1], 0)
        self.assertEqual(again, (0, first[1]))
        self.assertEqual(after_an_event, first)
        self.assertEqual(later, first)


class TestHwmon(_FoundOnce):
    """The chips and their labels; the readings, every sample. Also when the
    names it gives change (the processor's)."""

    def make(self, changes):
        return HwmonSensors(changes=changes)

    def counted(self, paths):
        return (len([p for p in paths if p.endswith("_label")]),
                len([p for p in paths if p.endswith("_input")]))

    def test_found_once(self):
        self.check("hwmon")

    def test_again_with_other_names(self):
        with _herramienta().mounted(EQUIPOS / self.dump):
            first = self.sample()
            self.draft = lambda: Draft(types={"P": {"brand": "AMD Ryzen 7 5700X 8-Core Processor"}})
            renamed = self.sample()
        self.assertEqual(renamed, first)


class TestStorage(_FoundOnce):
    """Each drive's identity; its counters, every sample."""

    def make(self, changes):
        return Disks(changes=changes)

    def counted(self, paths):
        return (len([p for p in paths if p.endswith("/device/model")]),
                len([p for p in paths if p.endswith("/stat")]))

    def test_found_once(self):
        self.check("block")


class TestNetwork(_FoundOnce):
    """Each interface's index, address and MTU; its state, every sample."""

    def make(self, changes):
        return NetworkInterfaces(changes=changes)

    def counted(self, paths):
        return (len([p for p in paths if p.endswith("/address")]),
                len([p for p in paths if p.endswith("/operstate")]))

    def test_found_once(self):
        self.check("net")


class TestRaplLimits(_FoundOnce):
    """Where the package's zone is; its limits, every sample (a laptop
    changes them with the charger)."""

    dump = "i5-10400"

    def make(self, changes):
        return PowerLimits(changes=changes)

    def counted(self, paths):
        return (len([p for p in paths if "powercap" in p and p.endswith("/name")]),
                len([p for p in paths if p.endswith("_power_limit_uw")]))

    def test_found_once(self):
        self.check("powercap")


class TestRaplPower(_FoundOnce):
    """The packages and their subdomains; their energy, every sample."""

    dump = "i5-10400"

    def make(self, changes):
        return RaplPower(changes=changes)

    def counted(self, paths):
        return (len([p for p in paths if "powercap" in p and p.endswith("/name")]),
                len([p for p in paths if p.endswith("/energy_uj")]))

    def test_found_once(self):
        self.check("powercap")


class TestPci(_FoundOnce):
    """Each device's driver; a card's link, every sample."""

    def make(self, changes):
        return PciDevices(changes=changes)

    def counted(self, paths):
        return (len(self.drivers_resolved),
                len([p for p in paths if p.endswith("current_link_speed")]))

    def sample(self):
        """A driver is a link: what is counted is resolving it."""
        self.drivers_resolved = []
        real = pathlib.Path.resolve

        def resolve(path, *args, **kwargs):
            if path.name == "driver":
                self.drivers_resolved.append(str(path))
            return real(path, *args, **kwargs)

        with mock.patch.object(pathlib.Path, "resolve", resolve):
            return super().sample()

    def test_found_once(self):
        self.check("pci")


class TestStorageReadsTheMountsOnce(unittest.TestCase):
    """Which partitions are mounted with `discard` was read once per drive."""

    def test_once_a_sample(self):
        with _herramienta().mounted(EQUIPOS / "5800x3d"):
            provider = Disks()
            with opened_paths() as paths:
                draft = Draft()
                provider.collect(draft)
        self.assertGreater(len(draft.disks), 1)
        self.assertEqual(len([p for p in paths if p.endswith("/proc/mounts")]), 1)


if __name__ == "__main__":
    unittest.main()
