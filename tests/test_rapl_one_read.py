"""RAPL's first counter, read once a sample, not twice.

`available` read the first zone's `energy_uj` to know it could, and `_read`
read it again. On AMD and Intel each reading is an MSR the kernel reads on a
core of the package, with an interrupt between cores if it isn't the one
asking: a resting core was woken twice a second instead of once (rule 6).
The collector asks `available` right before `collect`; that reading is used.
"""

import unittest

from silux import volcado
from silux.providers import rapl
from silux.providers.base import Draft
from tests.opened import opened_paths
from tests.screens import section
from tests.test_equipos import EQUIPOS


class TestOneRead(unittest.TestCase):

    def _sample(self, provider) -> list[str]:
        with opened_paths() as paths:
            if provider.available():
                provider.collect(Draft())
        return [p for p in paths if p.endswith("/energy_uj")]

    def test_each_zone_once(self):
        with volcado.mounted(EQUIPOS / "i5-10400-rapl"):
            provider = rapl.RaplPower()
            self._sample(provider)
            read = self._sample(provider)
        self.assertTrue(read)
        self.assertEqual(len(read), len(set(read)))

    def test_the_watts_still_come(self):
        """Through the whole collector, as the dump's reference is made."""
        self.assertRegex(section("i5-10400-rapl", "CPU"), r"(?m)^- Consumo: [\d.]+ W")


if __name__ == "__main__":
    unittest.main()
