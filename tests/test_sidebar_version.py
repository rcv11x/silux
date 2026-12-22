"""The version, small, at the sidebar's foot: a capture of any page then says
which copy it is, not only one of «About Silux»."""

import tempfile
import unittest
from unittest import mock

from silux import __version__, i18n, render
from silux.i18n import _
from silux.settings import Preferences
from silux.ui import theme
from silux.ui.app import SECTIONS, MainWindow
from tests import geometry, qt


class TestTheVersionAtTheFoot(unittest.TestCase):

    def setUp(self):
        self.app = qt.app()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patch = mock.patch.dict("os.environ", {"XDG_CONFIG_HOME": folder.name})
        patch.start()
        self.addCleanup(patch.stop)

    def window(self, height=680, **prefs):
        prefs = Preferences(welcome_shown=True, last_run_version=__version__,
                            **prefs).normalized()
        theme.apply(self.app, prefs.theme, prefs.density, prefs.font_scale)
        window = MainWindow(prefs)
        self.addCleanup(qt.close_and_delete, window)
        window.resize(1000, height)
        window.show()
        geometry.settle(self.app)
        return window

    def test_it_is_there_on_every_page_and_last(self):
        window = self.window()
        for section, _active in SECTIONS:
            window.select_section(section)
            self.app.processEvents()
            with self.subTest(section=section):
                self.assertTrue(window.version_button.isVisible())
                self.assertIn(render.version(__version__), window.version_button.text())
        self.assertGreaterEqual(window.version_button.geometry().top(),
                                window.coffee_button.geometry().bottom())

    def test_it_is_small(self):
        """Set on the button, its letter was lost to the application's, and it
        read as large as the sections."""
        for density in ("compact", "normal", "spacious"):
            with self.subTest(density=density):
                window = self.window(density=density)
                small = window.version_button.fontMetrics().height()
                self.assertLess(small, window.nav.fontMetrics().height())
                self.assertLess(small, window.coffee_button.fontMetrics().height())

    def test_in_both_languages_and_whole(self):
        self.addCleanup(i18n.set_language, i18n.current())
        for language in ("es", "en"):
            i18n.set_language(language)
            with self.subTest(language=language):
                button = self.window().version_button
                self.assertEqual(button.text(),
                                 _("app.version").format(version=render.version(__version__)))
                self.assertGreaterEqual(button.width(), button.sizeHint().width())

    def test_a_fourth_number_is_never_cut(self):
        """A second version on the same day, «2026.12.8.1»."""
        self.addCleanup(i18n.set_language, i18n.current())
        for language in ("es", "en"):
            i18n.set_language(language)
            for scale in ("normal", "máximo"):
                with self.subTest(language=language, scale=scale), \
                        mock.patch("silux.ui.app.__version__", "2026.12.23.1"):
                    button = self.window(language=language, font_scale=scale).version_button
                    self.assertIn("2026.12.23.1", button.text())
                    self.assertGreaterEqual(button.width(), button.sizeHint().width())

    def test_a_click_shows_what_is_new(self):
        window = self.window()
        with mock.patch.object(window, "show_whats_new") as shown:
            window.version_button.click()
        shown.assert_called_once_with()

    def test_folded_there_is_no_room_for_it(self):
        window = self.window(nav_folded=True)
        self.assertFalse(window.version_button.isVisible())
        window.set_nav_folded(False)
        self.assertTrue(window.version_button.isVisible())

    def test_the_sections_still_fit_in_a_low_window(self):
        """With the ask for the report too, which gives way first."""
        for height in (680, 640):
            for pending in ("", __version__):
                with self.subTest(height=height, asking=bool(pending)):
                    window = self.window(height, report_pending=pending)
                    self.assertEqual(window.nav.verticalScrollBar().maximum(), 0)
                    self.assertTrue(window.version_button.isVisible())


if __name__ == "__main__":
    unittest.main()
