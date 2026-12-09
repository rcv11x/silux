"""A temperature that never moves while its neighbours do is said so.

A Kingston NV3's «Sensor 2» read 74.85 °C, the drive's own warning
threshold, in two reports days apart, while its other sensors moved: maybe
a probe that publishes a fixed number. A real probe can be still too, so
nothing is hidden: the row's tooltip says what was seen.
"""

import dataclasses
import unittest

from silux import tracking
from tests import qt
from tests.test_equipos import EQUIPOS, foto

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


def _nvme(snapshot, label):
    return next(s for s in snapshot.sensors if s.chip == "nvme" and s.label == label)


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestAStillProbeBesideMovingOnes(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        # The same Ryzen 5 5500's two reports: Composite at 26.85 and 27.85,
        # Sensor 1 at 43.85 and 44.85, Sensor 2 at 74.85 in both.
        cls.readings = [foto(EQUIPOS / name)[0] for name in ("ryzen5-5500", "ryzen5-5500-nvml")]

    def _page_after(self, snapshots):
        from silux.settings import Preferences
        from silux.tracking import Tracker
        from silux.ui import theme
        from silux.ui.pages.monitor import MonitorPage

        page = MonitorPage(theme.palette_for(self.app, "dark"), Preferences().normalized(),
                           Tracker())
        self.addCleanup(page.deleteLater)
        for i, snapshot in enumerate(snapshots):
            page.apply(dataclasses.replace(snapshot, monotonic_ns=snapshot.monotonic_ns + i * 10**9))
        return page

    def _tooltip(self, page, label):
        key = _nvme(self.readings[0], label).key
        return page.tree._rows[key].toolTip(1)

    def test_after_a_minute_the_still_one_says_so(self):
        page = self._page_after(self.readings * (tracking.STILL_SAMPLES // 2))
        text = self._tooltip(page, "Sensor 2")
        self.assertIn(f"{tracking.STILL_SAMPLES} lecturas", text)
        self.assertIn("se ha movido 1 °C", text)

    def test_the_moving_ones_say_nothing(self):
        page = self._page_after(self.readings * (tracking.STILL_SAMPLES // 2))
        self.assertNotIn("No ha cambiado", self._tooltip(page, "Sensor 1"))

    def test_not_before_a_minute(self):
        page = self._page_after(self.readings * (tracking.STILL_SAMPLES // 2 - 1))
        self.assertNotIn("No ha cambiado", self._tooltip(page, "Sensor 2"))

    def test_nor_when_nothing_beside_it_moved(self):
        page = self._page_after([self.readings[0]] * tracking.STILL_SAMPLES)
        self.assertNotIn("No ha cambiado", self._tooltip(page, "Sensor 2"))


if __name__ == "__main__":
    unittest.main()
