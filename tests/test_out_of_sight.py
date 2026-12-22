"""What is out of sight is not applied.

A page that isn't seen gets only its `record`: the points of its charts and
whatever else is history. Six pages with charts were applied whole every
second, with the window hidden too. They catch up when opened
(`test_al_momento.py`).
"""

import unittest
from unittest import mock

from tests import pantalla, qt
from tests.interval import later
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

PAGES = ("home_page", "cpu_page", "monitor_page", "caches_page", "board_page",
         "memory_page", "system_page", "graphics_page", "network_page", "storage_page",
         "devices_page", "battery_page", "benchmarks_page", "settings_page")


def _charts(window) -> dict:
    """How many points each chart that must go on counting holds."""
    graphics = window.graphics_page._sections[0]
    return {
        "home cpu": len(window.home_page.cpu.grafica._values),
        "home gpu": len(window.home_page.gpu.grafica._values),
        "home disks": len(window.home_page.discos.grafica._values),
        "home network": len(window.home_page.red.grafica._values),
        "cpu usage": len(window.cpu_page.live.tile_usage.chart._values),
        "cpu cores": len(window.cpu_page.live._core_history[0]),
        "gpu clock": len(graphics.tile_clock.chart._values),
        "network down": len(window.network_page.tile_down.chart._values),
    }


@unittest.skipIf(QApplication is None, "no PySide6")
class TestOutOfSight(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.first = shared_snapshot(EQUIPOS / "5800x3d")

    def _applied_with_the_next_sample(self, window) -> list:
        spies = {}
        for name in PAGES:
            page = getattr(window, name)
            patcher = mock.patch.object(page, "apply", wraps=page.apply)
            spies[name] = patcher.start()
            self.addCleanup(patcher.stop)
        before = _charts(window)
        # The next sample: the same readings, an interval later.
        window._on_sample(later(self.first))
        after = _charts(window)
        for chart, points in before.items():
            with self.subTest(chart=chart):
                self.assertEqual(after[chart], points + 1)
        return [name for name, spy in spies.items() if spy.called]

    def test_only_the_page_in_sight(self):
        with pantalla.Ventana(self.first) as window:
            for _key, _page in pantalla.recorrer(window):
                pass
            window.select_section("Placa base")
            self.app.processEvents()
            self.assertEqual(self._applied_with_the_next_sample(window), ["board_page"])

    def test_a_page_in_sight_counts_each_sample_once(self):
        # Applying it adds nothing to what `record` already keeps.
        with pantalla.Ventana(self.first) as window:
            window.select_section("CPU")
            self.app.processEvents()
            self.assertIn("cpu_page", self._applied_with_the_next_sample(window))

    def test_none_with_the_window_hidden(self):
        with pantalla.Ventana(self.first) as window:
            for _key, _page in pantalla.recorrer(window):
                pass
            with mock.patch.object(window, "_escondida", return_value=True):
                self.assertEqual(self._applied_with_the_next_sample(window), [])


if __name__ == "__main__":
    unittest.main()
