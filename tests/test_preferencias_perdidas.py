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
- Home's permissions notice put away (fixed alone in the 1.1);
- a choice in the welcome, as «Check for updates», that Settings also
  shows: its switch stayed as it was, and a change there undid it.

Now the window hands the preferences to both copies every time it changes
them (`_keep_prefs`), and Settings sets its controls to them.

The cases, each one changed by the window, then a real control of Settings
changed: the drive, the sidebar, Sensors (branches, pins, curves, columns),
the version at start, the report answered, the welcome's updates switch.
"""

import dataclasses
import os
import tempfile
import unittest
from unittest import mock

from tests import qt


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

        box = window.settings_page.interval
        box.setValue(box.value() + 0.1)
        self.app.processEvents()
        return settings.load()

    def test_the_drive_chosen(self):
        window = self._window()
        window._on_storage_disk("sdb")
        self.assertEqual(self._change_in_settings(window).storage_disk, "sdb")

    def test_the_sidebar_folded(self):
        window = self._window()
        window.set_nav_folded(True)
        self.assertTrue(self._change_in_settings(window).nav_folded)

    def test_sensors(self):
        window = self._window()
        window._on_branches_changed(("cpu",), ("gpu",))
        window._on_sensors_pinned(("cpu/temp",))
        window._on_sensor_curves(False)
        window._on_columns_resized((200, 80, 80))
        saved = self._change_in_settings(window)
        self.assertEqual((saved.sensor_collapsed, saved.sensor_expanded),
                         (("cpu",), ("gpu",)))
        self.assertEqual(saved.sensor_pinned, ("cpu/temp",))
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


if __name__ == "__main__":
    unittest.main()
