"""The memory and disk tests explain themselves with a «?», as the CPU test
does: what each figure is, for whoever doesn't know what they're looking
at."""

import unittest

from silux import render
from silux.i18n import _
from tests import qt

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "no PySide6")
class TestEachTabSaysWhatItMeasures(unittest.TestCase):

    def _marks(self, tab):
        from silux.ui.widgets import HelpMark

        tab.resize(1280, 900)
        tab.show()
        self.app.processEvents()
        return {mark.toolTip() for mark in tab.findChildren(HelpMark)
                if mark.isVisibleTo(tab)}

    def setUp(self):
        self.app = qt.app()

    def test_memory(self):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.memtest import MemoryTestTab

        tab = MemoryTestTab(theme.palette_for(self.app, "dark"), Preferences().normalized())
        self.addCleanup(tab.deleteLater)
        self.assertEqual(self._marks(tab), {render.memory_test_help()})

    def test_disk(self):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.disktest import DiskTestTab

        tab = DiskTestTab(theme.palette_for(self.app, "dark"), Preferences().normalized())
        self.addCleanup(tab.deleteLater)
        self.assertEqual(self._marks(tab), {_("disktest.help.profile")})
        # The queue's, with the custom test's choices.
        index = tab.profile_box.findData("custom")
        tab.profile_box.setCurrentIndex(index)
        # As a choice in the list does it.
        tab.profile_box.activated.emit(index)
        self.app.processEvents()
        self.assertEqual(self._marks(tab), {_("disktest.help.profile"), _("disktest.help.depth")})

    def test_short_enough_to_read_in_a_tooltip(self):
        for key in ("memtest.help.levels", "disktest.help.profile", "disktest.help.depth"):
            with self.subTest(key=key):
                self.assertNotEqual(_(key), key)
                self.assertLessEqual(len(_(key).splitlines()), 5)


if __name__ == "__main__":
    unittest.main()
