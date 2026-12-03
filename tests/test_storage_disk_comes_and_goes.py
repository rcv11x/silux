"""A drive plugged in and pulled out with Almacenamiento open.

The cards are rebuilt when the drives change. Each card's last disk test
line was kept in a list of its own that the rebuild didn't empty: once the
drive left, every sample touched its deleted line and broke.
"""

import dataclasses
import unittest

from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def later(snapshot, seconds: float):
    return dataclasses.replace(snapshot,
                               monotonic_ns=snapshot.monotonic_ns + int(seconds * 1e9))


class TestADriveThatComesAndGoes(unittest.TestCase):

    def setUp(self):
        qt.app()
        self.without = shared_snapshot(EQUIPOS / "5800x3d")
        stick = dataclasses.replace(self.without.disks[-1], name="sdz",
                                    model="DataTraveler 3.0", partitions=())
        self.with_it = dataclasses.replace(self.without,
                                           disks=(*self.without.disks, stick))

    def test_plugged_in_and_out(self):
        with pantalla.Ventana(self.without) as window:
            window.select_section("Almacenamiento")
            # Between samples the window's loop runs, and what was let go is
            # deleted then.
            for second, snapshot in enumerate((self.with_it, self.without, self.without)):
                window._on_sample(later(snapshot, second + 1.0))
                qt.flush_deletes()
            # Every card is a drive's that is there, nothing of the stick's.
            self.assertEqual(sorted(window.storage_page._cards),
                             sorted(disk.name for disk in self.without.disks))


if __name__ == "__main__":
    unittest.main()
