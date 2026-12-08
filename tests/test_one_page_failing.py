"""A page that raises with a snapshot doesn't keep it from the others.

Each sample goes to every page in turn: one that raised cut the round short,
and with Home, the first, no page was brought up to date again. The failure
goes to the report, with where it broke, and the round goes on.
"""

import contextlib
import io
import os
import tempfile
import unittest
from unittest import mock

from silux import __version__
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "no PySide6")
class TestOnePageFailing(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.snapshot = shared_snapshot(EQUIPOS / "5800x3d")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": f"{tmp.name}/config",
                                             "XDG_DATA_HOME": f"{tmp.name}/data"})
        patch.start()
        self.addCleanup(patch.stop)

    def window(self):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow
        prefs = Preferences(welcome_shown=True, last_run_version=__version__).normalized()
        window = MainWindow(prefs)
        self.addCleanup(window.close)
        window.show()
        return window

    def test_the_others_still_get_it(self):
        window = self.window()
        self.assertTrue(window.select_section("CPU"))
        self.app.processEvents()

        def broken(_snapshot):
            raise RuntimeError("a page that breaks")

        stderr = io.StringIO()
        with mock.patch.object(window.home_page, "record", broken), \
                mock.patch.object(window.home_page, "apply", broken), \
                mock.patch.object(window.cpu_page, "apply",
                                  wraps=window.cpu_page.apply) as cpu, \
                contextlib.redirect_stderr(stderr):
            window._distribute(self.snapshot)
        cpu.assert_called_once_with(self.snapshot)
        # In the report, with the innermost of Silux's own frames: whether
        # this test's function is one depends on the checkout's folder
        # (`failures._where`); and still to the terminal.
        (failure,) = window.failures.recent()
        self.assertIn(failure.where, {"ui.broken", "ui._distribute"})
        self.assertEqual(failure.error, "RuntimeError: a page that breaks")
        self.assertIn("a page that breaks", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
