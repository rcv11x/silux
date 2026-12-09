"""An APU's two «Package» rows say why they differ.

A Hawk Point's Sensors (December 2026) had «Package 5.2 W» under the
processor, RAPL's energy counter, and «Package 7.1 W» under its 780M,
amdgpu's PPT, the firmware's count for the whole package: two measures of
the same chip, side by side, with nothing to say which is which.
"""

import unittest

from silux.i18n import _
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheApusPpt(unittest.TestCase):

    def _page(self, dump):
        from silux.settings import Preferences
        from silux.tracking import Tracker
        from silux.ui import theme
        from silux.ui.pages.monitor import MonitorPage

        app = qt.app()
        page = MonitorPage(theme.palette_for(app, "dark"), Preferences().normalized(), Tracker())
        self.addCleanup(lambda: qt.close_and_delete(page))
        page.resize(1200, 900)
        page.show()
        page.apply(shared_snapshot(EQUIPOS / dump))
        app.processEvents()
        return page

    def test_its_row_says_what_it_counts(self):
        row = self._page("ryzen7-8745hs").tree._rows["amdgpu/power1"]
        self.assertIn(_("sensors.ppt.apu"), row.toolTip(0))

    def test_a_cards_does_not(self):
        """A dedicated Radeon's PPT is its own board's: nothing to tell."""
        row = self._page("5800x3d").tree._rows.get("amdgpu/power1")
        self.assertIsNotNone(row)
        self.assertNotIn(_("sensors.ppt.apu"), row.toolTip(0))


if __name__ == "__main__":
    unittest.main()
