"""On a hybrid processor, Sensores numbers each type's cores from 0.

coretemp names a core by its core id: an i9-12900K's eight P cores came
out as «Núcleo P 0, 4, 8… 28», and on an Arrow Lake the P and E cores
mixed by that number. Each type now goes from 0, P first, then E.
"""

import unittest

from silux import render
from tests.test_equipos import EQUIPOS, shared_snapshot


def _core_labels(dump: str) -> list[str]:
    snapshot = shared_snapshot(EQUIPOS / dump)
    return [render.sensor_label(s) for s in snapshot.sensors
            if s.chip == "coretemp" and (s.chip_label or "").startswith("Core ")]


class TestCoreNumbers(unittest.TestCase):

    def test_alder_lake(self):
        self.assertEqual(_core_labels("i9-12900k"),
                         [f"Núcleo P {n}" for n in range(8)]
                         + [f"Núcleo E {n}" for n in range(8)])

    def test_arrow_lake_not_mixed(self):
        self.assertEqual(_core_labels("core-ultra5-245k"),
                         [f"Núcleo P {n}" for n in range(6)]
                         + [f"Núcleo E {n}" for n in range(8)])

    def test_the_tree_keeps_that_order(self):
        snapshot = shared_snapshot(EQUIPOS / "core-ultra5-245k")
        shown = [render.sensor_label(s)
                 for categories in snapshot.sensor_tree().values()
                 for sensors in categories.values() for s in sensors
                 if s.chip == "coretemp" and (s.chip_label or "").startswith("Core ")]
        self.assertEqual(shown, _core_labels("core-ultra5-245k"))

    def test_a_processor_of_one_type_keeps_the_kernels(self):
        self.assertEqual(_core_labels("i5-10400"), [f"Núcleo {n}" for n in range(6)])


if __name__ == "__main__":
    unittest.main()
