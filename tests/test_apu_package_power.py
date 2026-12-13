"""An APU's two «Package» rows say why they differ.

A Hawk Point's Sensors (December 2026) had «Package 5.2 W» under the
processor, RAPL's energy counter, and «Package 7.1 W» under its 780M,
amdgpu's PPT: two counts of the same chip, side by side, with nothing to
say which is which. (That the PPT was the whole package, as was once said
here, a Raphael desktop's proved false: 0.1 W beside RAPL's 85 W.)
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

    def test_the_steam_deck_s_two_say_which_is_which(self):
        # Its APU publishes them by the firmware's names, «slowPPT» and
        # «fastPPT», which say nothing to whoever doesn't know them.
        import dataclasses

        page = self._page("custom-apu-0405-steamos")
        row = page.tree._rows["amdgpu/power1"]
        self.assertIn(_("sensors.ppt.slow"), row.toolTip(0))
        self.assertNotIn(_("sensors.ppt.apu"), row.toolTip(0))
        # The second, as a kernel that gives its power2_input shows it (the
        # dumps have its label and limits, not its reading).
        slow = next(s for s in page._last.sensors if s.key == "amdgpu/power1")
        fast = dataclasses.replace(slow, key="amdgpu/power2", label="fastPPT")
        self.assertIn(_("sensors.ppt.fast"), page._tooltip(fast))

    def test_a_cards_does_not(self):
        """A dedicated Radeon's PPT is its own board's: nothing to tell."""
        row = self._page("5800x3d").tree._rows.get("amdgpu/power1")
        self.assertIsNotNone(row)
        self.assertNotIn(_("sensors.ppt.apu"), row.toolTip(0))


if __name__ == "__main__":
    unittest.main()
