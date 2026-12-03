"""glibc's malloc and Python's collector, kept small for a long session.

malloc keeps the memory freed in its arenas; the window gives it back after
it lets go of something big, except while a test runs. The
collector looked through every object of the window at each full pass: they
are frozen once the window has its first sample, and thawed before the pages
are thrown away, or they could never be collected.
"""

import dataclasses
import gc
import os
import unittest
from unittest import mock

from silux import heap
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


def _glibc() -> bool:
    try:
        return bool(os.confstr("CS_GNU_LIBC_VERSION"))
    except (ValueError, OSError):
        return False


@unittest.skipUnless(_glibc(), "not glibc")
class TestWithGlibc(unittest.TestCase):

    def test_what_is_free_is_given_back(self):
        self.assertIsInstance(heap.give_back(), bool)


class TestWithoutGlibc(unittest.TestCase):

    def test_nothing_is_called(self):
        with mock.patch.object(os, "confstr", side_effect=ValueError("musl")):
            heap._libc.cache_clear()
            self.addCleanup(heap._libc.cache_clear)
            self.assertFalse(heap.give_back())


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheWindow(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.snapshot = shared_snapshot(EQUIPOS / "5800x3d")

    def window(self):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        self.addCleanup(gc.unfreeze)
        window = MainWindow(Preferences(welcome_shown=True).normalized())
        self.addCleanup(window.deleteLater)
        window.show()
        return window

    def test_it_gives_back_after_rebuilding_its_pages(self):
        window = self.window()
        window._on_sample(self.snapshot)
        window._on_preferences(dataclasses.replace(window.prefs, density="compact"))
        self.assertTrue(window._give_back_soon.isActive())
        with mock.patch.object(heap, "give_back") as give_back:
            window._give_back_soon.timeout.emit()
        give_back.assert_called_once_with()

    def test_not_while_a_test_runs(self):
        window = self.window()
        window._on_sample(self.snapshot)
        with mock.patch.object(window.benchmarks_page, "running", return_value="cpu"), \
                mock.patch.object(heap, "give_back") as give_back:
            window._give_back_soon.timeout.emit()
        give_back.assert_not_called()

    def test_and_after_closing_the_report(self):
        window = self.window()
        window._on_sample(self.snapshot)
        window.open_report(send=False)
        self.app.processEvents()
        window._report_preview.cancel_annex()
        window._report_preview.close()
        self.assertTrue(window._give_back_soon.isActive())

    def test_frozen_after_the_first_sample_and_thawed_to_rebuild(self):
        window = self.window()
        window.freeze_after_the_first_sample()
        window._on_sample(self.snapshot)
        self.assertGreater(gc.get_freeze_count(), 0)
        window._on_preferences(dataclasses.replace(window.prefs, density="compact"))
        self.assertEqual(gc.get_freeze_count(), 0)
        window._on_sample(dataclasses.replace(self.snapshot))
        self.assertGreater(gc.get_freeze_count(), 0)
        window.close()
        self.assertEqual(gc.get_freeze_count(), 0)

    def test_not_frozen_unless_asked(self):
        window = self.window()
        window._on_sample(self.snapshot)
        self.assertEqual(gc.get_freeze_count(), 0)


if __name__ == "__main__":
    unittest.main()
