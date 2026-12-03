"""What the helper said when it closed without answering, where permissions
were asked for: Home's notice and the permissions dialog, not only Memory.

The failure comes from the real client: the helper is run by its shebang,
with `env` standing in for pkexec, as in `test_helper_runs_for_real`.
"""

import dataclasses
import os
import tempfile
import unittest
from unittest import mock

from silux import i18n
from silux.model import Need
from silux.privileged import client
from tests import qt
from tests.test_equipos import EQUIPOS, foto
from tests import test_helper_runs_for_real as runs_for_real

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

DUMP = "i5-10400"


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheHelpersLastWords(runs_for_real.TestAnInstalledHelperThatDies):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.dump = foto(EQUIPOS / DUMP)[0]

    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for patch in (mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp.name}),
                      mock.patch("silux.providers.privileged_memory.already_root",
                                 return_value=False)):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(i18n.set_language, i18n.current())

    # The parent's tests run once, there.
    test_the_error_says_what_python_said = None
    test_it_is_offered_for_reinstalling = None
    test_and_the_next_try_does_not_run_it = None
    test_reinstalled_it_is_used_again = None
    test_the_memory_page_hears_both = None
    test_a_password_window_left_open_is_not_a_broken_helper = None

    def _after_asking(self):
        """The dump as it is after giving permissions with this helper."""
        from silux.providers.base import Draft
        from silux.providers.privileged_memory import PrivilegedMemory

        provider = PrivilegedMemory(client.PrivilegedClient())
        provider.requested = True
        draft = Draft()
        provider.collect(draft)
        notes = tuple(n for n in self.dump.notes if n.path != "modules") + tuple(
            n for n in draft.notes if n.path == "modules")
        return dataclasses.replace(self.dump, notes=notes, privileged=draft.privileged)

    def _window(self):
        from silux import settings
        from silux.ui.app import MainWindow

        window = MainWindow(settings.load().normalized())
        window.show()
        self.addCleanup(window.close)
        return window

    def _dialog(self, window):
        window._explicar_permisos()
        dialog = window._dialogo_permisos
        self.addCleanup(dialog.close)
        return dialog

    def test_home_says_it_and_asks_to_reinstall(self):
        window = self._window()
        window._on_sample(self._after_asking())
        notice = window.home_page.permission_notice
        self.assertFalse(notice.isHidden())
        self.assertEqual(notice.title.text(), i18n._("perm.broken.home"))
        self.assertFalse(notice.failure.isHidden())
        self.assertIn("(código 2)", notice.failure.text())
        self.assertIn("Unknown option", notice.failure.text())
        self.assertEqual(notice.grant_button.text(), i18n._("perm.replace.button"))

    def test_the_dialog_says_it_first(self):
        window = self._window()
        window._on_sample(self._after_asking())
        dialog = self._dialog(window)
        self.assertFalse(dialog.failure.isHidden())
        self.assertIn("Unknown option", dialog.failure.text())
        self.assertTrue(dialog.permanent_button.isVisibleTo(dialog))

    def test_a_one_use_helper_that_dies_says_it_too(self):
        """Not installed: the notice still offers permissions, with what the
        helper said."""
        C = client.PrivilegedClient
        for patch in (mock.patch.object(C, "installed", staticmethod(lambda: False)),
                      mock.patch.object(C, "_helper_source",
                                        staticmethod(lambda: "import sys\nsys.exit('boom')\n"))):
            patch.start()
            self.addCleanup(patch.stop)
        window = self._window()
        window._on_sample(self._after_asking())
        notice = window.home_page.permission_notice
        self.assertNotEqual(notice.title.text(), i18n._("perm.broken.home"))
        self.assertEqual(notice.grant_button.text(), i18n._("perm.notice.grant"))
        self.assertIn("boom", notice.failure.text())
        self.assertIn("boom", self._dialog(window).failure.text())

    def test_it_goes_when_a_reading_comes_without_it(self):
        window = self._window()
        window._on_sample(self._after_asking())
        window._on_sample(self.dump)
        notice = window.home_page.permission_notice
        self.assertTrue(notice.failure.isHidden())
        self.assertNotEqual(notice.title.text(), i18n._("perm.broken.home"))
        self.assertTrue(self._dialog(window).failure.isHidden())

    def test_in_english_it_is_all_in_english(self):
        i18n.set_language("en")
        snapshot = self._after_asking()
        window = self._window()
        window._on_sample(snapshot)
        texts = [window.home_page.permission_notice.failure.text(),
                 self._dialog(window).failure.text(),
                 next(n.message for n in snapshot.notes
                      if n.path == "modules" and n.need is Need.ROOT)]
        for text in texts:
            with self.subTest(text=text):
                self.assertIn("(exit code 2)", text)
                self.assertNotIn("ayudante", text)


if __name__ == "__main__":
    unittest.main()
