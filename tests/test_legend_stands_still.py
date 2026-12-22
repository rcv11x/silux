"""A bar's legend doesn't go back and forth with its figures.

«Aplicaciones  9.9 GiB» and «10.0 GiB» are a digit apart, and with memory in
use round there the names after it moved seven pixels each second, on Home,
Memory and System.
"""

import dataclasses
import unittest

from silux.ui.widgets import memory_segments
from tests import geometry, pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheLegend(unittest.TestCase):
    def _using(self, snapshot, gib: float, second: int):
        memory = snapshot.system.memory
        free = memory.total_bytes - memory.buffers_bytes - memory.cache_bytes - round(
            gib * 1024**3)
        return dataclasses.replace(
            snapshot, first_reading=False, monotonic_ns=snapshot.monotonic_ns + second * 10**9,
            system=dataclasses.replace(snapshot.system, memory=dataclasses.replace(
                memory, free_bytes=free)))

    def test_what_follows_a_figure_settles(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        with pantalla.Ventana(snapshot) as window:
            window.resize(1366, 768)
            for section, bar in (("Inicio", lambda: window.home_page.memoria.barra),
                                 ("Memoria", lambda: window.memory_page.bar)):
                with self.subTest(section=section):
                    window.select_section(section)
                    places, said = [], []
                    for second, gib in enumerate((9.94, 10.2, 9.94, 10.2, 9.94), 1):
                        sample = self._using(snapshot, gib, second)
                        window._on_sample(sample)
                        geometry.settle(qt.app(), 5)
                        chips = bar()._legend.badges()
                        said.append(chips[0].text())
                        places.append([chip.x() for chip in chips])
                    self.assertIn("9.9 GiB", said[0])
                    self.assertIn("10.2 GiB", said[1])
                    self.assertEqual(said[2], said[0])
                    # Once it has said the longer one, nothing moves again.
                    self.assertEqual(places[1:], [places[1]] * 4)

    def test_the_segments_are_the_ones_read(self):
        """So that the test above is about what the pages paint."""
        memory = shared_snapshot(EQUIPOS / "5800x3d").system.memory
        self.assertEqual(memory_segments(memory)[0].value, memory.apps_bytes)


if __name__ == "__main__":
    unittest.main()
