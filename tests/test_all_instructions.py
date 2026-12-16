"""«Ver todas (N)» on the CPU page redoes its instruction list and nothing
else: rebuilding every page took a while. Chosen beside the list since 16
December (the author: it had nothing to do with Sampling in Settings), it
is kept with the preferences, and a change made in Settings after it
doesn't undo it."""

import unittest

from silux.i18n import _
from tests import qt
from tests.test_settings_feedback import _window


class TestAllInstructions(unittest.TestCase):
    def test_only_the_cpu_list_is_redone_and_it_is_kept(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        window = _window()
        self.addCleanup(window.close)
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        window._on_sample(snapshot)
        window.select_section("CPU")
        qt.app().processEvents()
        pages = (window.settings_page, window.cpu_page, window.home_page)
        section = next(iter(window.cpu_page._sections.values()))
        shown = len(section.chips._chips)
        total = len(snapshot.cpu.types[0].features)
        self.assertEqual(section.features_toggle.text(), _("cpu.flags.all").format(n=total))

        section.features_toggle.click()
        qt.app().processEvents()
        self.assertEqual((window.settings_page, window.cpu_page, window.home_page), pages)
        self.assertTrue(window.prefs.show_all_features)
        self.assertGreater(len(section.chips._chips), shown)
        self.assertEqual(section.features_toggle.text(), _("cpu.flags.few"))

        # Something changed in Settings afterwards keeps it.
        window.settings_page.fluid_charts.click()
        qt.app().processEvents()
        self.assertTrue(window.prefs.show_all_features)

        section.features_toggle.click()
        qt.app().processEvents()
        self.assertFalse(window.prefs.show_all_features)
        self.assertEqual(len(section.chips._chips), shown)


if __name__ == "__main__":
    unittest.main()
