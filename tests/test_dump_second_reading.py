"""Every energy counter a dump could read has its second reading.

A dump is a photo, and a counter that isn't read twice stands still in it.
RAPL's energy counter, read without permissions (a udev rule, as on the
author's machines), standing still between the two samples of a reference
gave «El contador de energía del procesador no avanza», which on the
machines themselves never shows. Now a counter a dump read once says
nothing (`sysroot.read_once`), but without its second reading the dump
shows no power either: a new dump reads it twice.

The ones dumped on 16 November, before the dump read its counters twice
(22 November) and RAPL's among them (24 November), are known: the two
i5-10400, and 5800x3d's November dump, kept for the cases it holds (the
machine was dumped again on 20 December).
"""

import json
import unittest

from silux.sysroot import SECOND_READING
from tests.per_dump import per_dump

# Dumped before the second reading. The i5-10400s, dumped again on Monday at
# the office; 5800x3d-noviembre stays as it is, for its cases.
KNOWN = frozenset({"i5-10400", "i5-10400-turbo", "5800x3d-noviembre"})


def _readable_energy(folder):
    """Each energy counter of the dump that holds a figure: one it could read."""
    found = []
    for path in sorted((folder / "sys").rglob("energy_uj")):
        if path.is_file() and path.read_text().strip().isdigit():
            found.append("/" + str(path.relative_to(folder)))
    return found


class TestSecondReading(unittest.TestCase):

    def _every_dump(self, folder):
        recorded = folder / "grabado.json"
        second = json.loads(recorded.read_text()).get(SECOND_READING, {}) if recorded.exists() else {}
        missing = [path for path in _readable_energy(folder) if path not in second]
        if folder.name in KNOWN:
            self.assertTrue(missing, f"{folder.name} has its second reading: take it out of KNOWN")
            return
        self.assertEqual(missing, [])


per_dump(TestSecondReading, "every_dump", TestSecondReading._every_dump)


if __name__ == "__main__":
    unittest.main()
