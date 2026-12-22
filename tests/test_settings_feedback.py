"""A change made in Settings says «✓ Guardado» beside the setting, in green,
gone in two seconds; one that couldn't be saved says «✕ No se guardó», in
red, until the next change. The status bar keeps its hint."""

import unittest
from unittest import mock

from silux import settings as prefs_module
from silux.i18n import _
from tests import qt


def _window(**prefs):
    from silux.settings import Preferences
    from silux.ui.app import MainWindow

    qt.app()
    window = MainWindow(Preferences(check_updates=False, **prefs).normalized())
    window.resize(1200, 800)
    window.show()
    return window


class Case(unittest.TestCase):
    prefs: dict = {}

    def setUp(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        self.snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        self.window = _window(**self.prefs)
        self.addCleanup(qt.close_and_delete, self.window)
        self.window._on_sample(self.snapshot)
        self.window.select_section("Ajustes")
        qt.app().processEvents()

    def mark(self):
        return self.window.settings_page._saved_mark


class TestBesideTheSetting(Case):
    def test_in_green_beside_the_setting_and_not_in_the_status_bar(self):
        page = self.window.settings_page
        hint = self.window._status.full_text()
        page.interval.setValue(page.interval.value() + 1.0)
        mark = self.mark()
        self.assertTrue(mark.isVisible())
        self.assertEqual(mark.text(), _("settings.saved.mark"))
        self.assertEqual(mark.property("tone"), "")
        # Over the row of the setting that changed, left of its control.
        self.assertIs(mark.parentWidget(), page.interval.parentWidget())
        self.assertLess(mark.geometry().right(), page.interval.geometry().left())
        self.assertEqual(self.window._status.full_text(), hint)

    def test_it_follows_the_setting_that_changed(self):
        page = self.window.settings_page
        page.interval.setValue(page.interval.value() + 1.0)
        page.fluid_charts.click()
        self.assertIs(self.mark().parentWidget(), page.fluid_charts.parentWidget())

    def test_a_save_that_fails_says_so_in_red_and_stays(self):
        page = self.window.settings_page
        with mock.patch.object(prefs_module, "save", return_value=False):
            page.interval.setValue(page.interval.value() + 1.0)
        mark = self.mark()
        self.assertEqual(mark.text(), _("settings.notsaved.mark"))
        self.assertEqual(mark.property("tone"), "bad")
        self.assertNotEqual(mark._fade.state(), mark._fade.State.Running)
        self.assertFalse(mark._gone.isActive())

    def test_a_theme_change_says_it_on_the_page_built_anew(self):
        old = self.window.settings_page
        box = old.theme_box
        box.setCurrentIndex((box.currentIndex() + 1) % box.count())
        qt.app().processEvents()
        page = self.window.settings_page
        self.assertIsNot(page, old)
        mark = page._saved_mark
        # Shown on the new page, which the window shows a turn later.
        self.assertTrue(mark.isVisibleTo(page))
        self.assertIs(mark.parentWidget(), page.theme_box.parentWidget())

    def test_from_the_welcome_in_the_status_bar(self):
        # The welcome applies its choices through the same path, from no
        # control of Settings.
        self.window._on_settings_changed(self.window.prefs)
        self.assertEqual(self.window._status.full_text(), _("settings.saved"))

    def test_not_for_what_is_kept_without_asking(self):
        # Folding the sidebar is remembered, and is no setting changed.
        before = self.window._status.full_text()
        self.window.set_nav_folded(True)
        self.assertEqual(self.window._status.full_text(), before)
        self.assertFalse(self.mark().isVisible())


class TestGoneInTwoSeconds(Case):
    prefs = {"fluid_charts": True}

    def test_with_smooth_motion_it_fades_out(self):
        page = self.window.settings_page
        page.interval.setValue(page.interval.value() + 1.0)
        mark = self.mark()
        self.assertEqual(mark._fade.state(), mark._fade.State.Running)
        self.assertEqual(mark._fade.duration(), 2000)
        mark._fade.setCurrentTime(2000)
        qt.app().processEvents()
        self.assertFalse(mark.isVisible())


class TestGoneWithoutMotion(Case):
    prefs = {"fluid_charts": False}

    def test_without_smooth_motion_it_goes_at_once(self):
        page = self.window.settings_page
        page.interval.setValue(page.interval.value() + 1.0)
        mark = self.mark()
        self.assertNotEqual(mark._fade.state(), mark._fade.State.Running)
        self.assertTrue(mark._gone.isActive())
        self.assertEqual(mark._gone.interval(), 2000)
        mark._gone.timeout.emit()
        self.assertFalse(mark.isVisible())


class TestTheNumberBoxText(Case):
    """Qt left the style sheet's padding out of a number box's text field:
    «1.0 s» sat against the box's edge, where a list's text has its room."""

    @classmethod
    def setUpClass(cls):
        from silux.ui import theme

        # The padding is the style sheet's: without it both start alike.
        theme.apply(qt.app(), "dark", "normal")

    @staticmethod
    def _text_starts(widget) -> int:
        from PySide6.QtGui import QColor

        image = widget.grab().toImage()
        background = QColor(image.pixel(image.width() // 2, 3)).lightness()
        for x in range(2, image.width()):
            for y in range(4, image.height() - 4):
                if abs(QColor(image.pixel(x, y)).lightness() - background) > 90:
                    return x
        return -1

    def test_it_starts_where_a_lists_text_does(self):
        page = self.window.settings_page
        number = self._text_starts(page.interval)
        listed = self._text_starts(page.language_box)
        self.assertGreater(number, 0)
        # Where Qt keeps the padding the field sits a few pixels further in;
        # against the edge it was six off.
        self.assertLessEqual(abs(number - listed), 3, (number, listed))


if __name__ == "__main__":
    unittest.main()
