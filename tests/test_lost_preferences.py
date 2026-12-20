"""What the window changes in the preferences survives a change in Settings.

The window owns the preferences, but Settings and the welcome keep a copy
of their own, and build what they send from it: Settings with its controls
over its copy (`current`), the welcome with its choices over its own. The
window changed fields neither of them heard of, and the next change in
Settings or the welcome saved the old values back:
- the sidebar folded, Sensors' branches, pinned rows, curves and columns,
  and the drive Storage's tiles show (kept for when the window closes);
- the version last run and the report asked for, written at start: after an
  update, a change in Settings saved the old version back, and «What's new»
  and the report were asked for again at the next start;
- the report answered;
- a choice in the welcome, as «Check for updates», that Settings also
  shows: its switch stayed as it was, and a change there undid it.

Now the window hands the preferences to both copies every time it changes
them (`_keep_prefs`), and Settings sets its controls to them; never back to
Settings what came from it, where it rewrote the number being typed.

The cases: each one changed through the page's own signal, with keys as the
pages make them, then a real control of Settings changed; the version at
start; the report answered; the welcome's updates switch; «2.5» typed in
the interval; «Restablecer».
"""

import dataclasses
import os
import tempfile
import unittest
from unittest import mock

from tests import qt

# As the pages make them: a drive by its model and size, a branch of the
# sensor tree by its «::» key.
DISK = "WD_BLACK SN850X HS 1000GB|1000204886016"
BRANCH = "::cpu/cat.clock"


class TestWhatTheWindowChanges(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp.name})
        patch.start()
        self.addCleanup(patch.stop)

    def _window(self, **prefs):
        from silux import settings
        from silux.ui.app import MainWindow

        window = MainWindow(dataclasses.replace(settings.load(), **prefs).normalized())
        window.show()
        self.addCleanup(window.close)
        return window

    def _change_in_settings(self, window):
        """A real control of Settings changed: what it sends is saved."""
        from silux import settings

        switch = window.settings_page.fluid_charts
        switch.setChecked(not switch.isChecked())
        self.app.processEvents()
        return settings.load()

    def test_the_drive_chosen(self):
        window = self._window()
        window.storage_page.disk_chosen.emit(DISK)
        self.assertEqual(self._change_in_settings(window).storage_disk, DISK)

    def test_the_sidebar_folded(self):
        window = self._window()
        window.set_nav_folded(True)
        self.assertTrue(self._change_in_settings(window).nav_folded)

    def test_sensors(self):
        window = self._window()
        page = window.monitor_page
        page.branches_changed.emit((BRANCH,), ())
        page.pinned_changed.emit(("k10temp/temp1",))
        page.curves_changed.emit(False)
        page.columns_resized.emit((200, 80, 80))
        saved = self._change_in_settings(window)
        self.assertEqual((saved.sensor_collapsed, saved.sensor_expanded), ((BRANCH,), ()))
        self.assertEqual(saved.sensor_pinned, ("k10temp/temp1",))
        self.assertFalse(saved.sensor_curves)
        self.assertEqual(saved.sensor_columns, (200, 80, 80))

    def test_the_version_last_run(self):
        # After an update: the start writes this version and asks for its
        # report; a change in Settings wrote the old version back.
        from silux import __version__

        window = self._window(last_run_version="2026.11.28", welcome_shown=True)
        with mock.patch("silux.ui.app.QTimer.singleShot"):
            window._note_this_version()
        saved = self._change_in_settings(window)
        self.assertEqual(saved.last_run_version, __version__)
        self.assertEqual(saved.report_pending, __version__)

    def test_the_report_answered(self):
        window = self._window(report_pending="2026.12.19")
        window.report_answered()
        self.assertEqual(self._change_in_settings(window).report_pending, "")

    def test_a_choice_in_the_welcome_that_settings_shows(self):
        window = self._window()
        welcome = window.show_welcome()
        self.addCleanup(welcome.close)
        before = window.prefs.check_updates
        welcome.updates_switch.setChecked(not before)
        self.app.processEvents()
        self.assertEqual(window.settings_page.check_updates.isChecked(), not before)
        self.assertEqual(self._change_in_settings(window).check_updates, not before)

    def test_the_interval_typed(self):
        # Handed back its own preferences on every key, the box was rewritten
        # («2» to «2.0 s») and the «.5» after it didn't fit.
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        from silux import settings

        window = self._window()
        window.select_section("Ajustes")
        box = window.settings_page.interval
        box.setFocus()
        box.lineEdit().selectAll()
        QTest.keyClicks(box.lineEdit(), "2.5")
        QTest.keyClick(box.lineEdit(), Qt.Key.Key_Return)
        self.app.processEvents()
        self.assertEqual(box.value(), 2.5)
        self.assertEqual(settings.load().interval_s, 2.5)

    def test_reset_leaves_its_controls_as_saved(self):
        # Its number box stayed at the old interval, and the next change in
        # Settings saved it back.
        from silux import settings

        window = self._window(interval_s=3.0)
        page = window.settings_page
        with mock.patch("silux.ui.dialogs.confirm", return_value=True):
            page._reset()
        self.app.processEvents()
        self.assertEqual(page.interval.value(), settings.load().interval_s)
        self.assertEqual(self._change_in_settings(window).interval_s, 1.0)

    def test_a_change_in_settings_doesnt_rebuild_the_pages(self):
        # With the curves off, the trend column is hidden and measures 0;
        # Settings sends its preferences normalized (0 becomes 30), so the
        # widths seemed to change and every page was built anew, with
        # Settings back at its top. Same with a column past 900 px.
        window = self._window(sensor_curves=False)
        page = window.monitor_page
        page.columns_resized.emit((100, 125, 100, 100, 100, 0))
        self._change_in_settings(window)
        self.assertIs(window.monitor_page, page)
        page.columns_resized.emit((950, 125, 100, 100, 100, 1018))
        self._change_in_settings(window)
        self.assertIs(window.monitor_page, page)

    def test_reset_keeps_state_and_undoes_the_rest(self):
        # What records what happened (the welcome seen, the version last run,
        # the report asked for) isn't a setting: reset, «What's new», the
        # welcome and the report came back at the next start. What the user
        # chose by hand goes back to its default, in the window at once.
        from silux import settings

        window = self._window(welcome_shown=True, last_run_version="2026.12.19",
                              report_pending="2026.12.19", nav_folded=True,
                              storage_disk=DISK, sensor_pinned=("k10temp/temp1",),
                              sensor_collapsed=(BRANCH,), sensor_curves=False,
                              sensor_columns=(200, 80, 80))
        with mock.patch("silux.ui.dialogs.confirm", return_value=True):
            window.settings_page._reset()
        self.app.processEvents()
        saved = settings.load()
        self.assertTrue(saved.welcome_shown)
        self.assertEqual(saved.last_run_version, "2026.12.19")
        self.assertEqual(saved.report_pending, "2026.12.19")
        self.assertFalse(saved.nav_folded)
        self.assertEqual(saved.storage_disk, "")
        self.assertEqual((saved.sensor_pinned, saved.sensor_collapsed, saved.sensor_columns),
                         ((), (), ()))
        self.assertTrue(saved.sensor_curves)
        # In the window, not only in the file.
        self.assertFalse(window._nav_delegate.folded)
        self.assertEqual(window.storage_page._chosen, "")
        self.assertTrue(window.monitor_page.curves_button.isChecked())


if __name__ == "__main__":
    unittest.main()
