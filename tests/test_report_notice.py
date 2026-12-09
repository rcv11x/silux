"""The sidebar's ask for the report, in two lines that fit.

«¿Mandas tu informe?» said too little: «Ayuda a mejorar Silux» on top and,
smaller, «Manda tu informe anónimo con un botón». Both whole in the bar,
broken only between words, in both languages and at every text size; with
the bar folded to icons, its icon.
"""

import os
import tempfile
import unittest
from unittest import mock

from silux import i18n
from silux.i18n import _
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtGui import QFontMetricsF, QPalette
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheNotice(unittest.TestCase):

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
        self.addCleanup(i18n.set_language, "es")

    def window(self, scale: str, language: str, height: int = 1000):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.app import MainWindow

        saved = (theme.METRICS, self.app.styleSheet(), QPalette(self.app.palette()),
                 self.app.style().name())

        def restore():
            theme.METRICS = saved[0]
            self.app.setStyle(saved[3])
            self.app.setPalette(saved[2])
            self.app.setStyleSheet(saved[1])

        # The window before this one was checked already: deleted before the
        # next theme, which repolished every window left alive
        # (`qt.close_and_delete`), and the theme put back once per test.
        qt.close_and_delete(getattr(self, "_window", None))
        if getattr(self, "_window", None) is None:
            self.addCleanup(restore)
        i18n.set_language(language)
        theme.set_density("normal", scale)
        prefs = Preferences(language=language, font_scale=scale, welcome_shown=True,
                            last_run_version="2026.11.20").normalized()
        theme.apply(self.app, prefs.theme, prefs.density, prefs.font_scale)
        window = MainWindow(prefs)
        if getattr(self, "_window", None) is None:
            self.addCleanup(lambda: qt.close_and_delete(self._window))
        self._window = window
        window.resize(1100, height)
        window.show()
        window._on_sample(self.snapshot)
        window._note_this_version()
        for _turn in range(4):
            self.app.processEvents()
        return window

    def test_two_lines_whole_in_the_bar(self):
        from silux.ui import theme

        for language in ("es", "en"):
            for scale in theme.FONT_SCALES:
                with self.subTest(language=language, scale=scale):
                    window = self.window(scale, language)
                    notice = window.report_ask
                    self.assertTrue(notice.isVisibleTo(window.nav_panel))
                    self.assertEqual(notice.label.text(), _("sidebar.report.ask"))
                    self.assertEqual(notice.detail.text(), _("sidebar.report.ask.detail"))
                    # Smaller under the title.
                    self.assertLess(notice.detail.font().pointSizeF(),
                                    notice.label.font().pointSizeF())
                    panel = window.nav_panel.rect()
                    for label in (notice.label, notice.detail):
                        self.assertTrue(label.isVisibleTo(window.nav_panel))
                        # No word wider than its line: broken between words.
                        metrics = QFontMetricsF(label.font())
                        widest = max(metrics.horizontalAdvance(word)
                                     for word in label.text().split())
                        self.assertLessEqual(widest, label.width(), label.text())
                        # Tall enough for all its lines, and inside the bar.
                        self.assertGreaterEqual(label.height(),
                                                label.heightForWidth(label.width()))
                        where = label.mapTo(window.nav_panel, label.rect().topLeft())
                        self.assertGreaterEqual(where.x(), 0)
                        self.assertLessEqual(where.x() + label.width(), panel.width())
                    window.close()

    def state(self, window) -> str:
        panel = window.nav_panel
        if window.report_icon.isVisibleTo(panel):
            self.assertFalse(window.report_ask.isVisibleTo(panel))
            # The coffee, on its line or beside the ask's icon: never both,
            # never neither.
            tight = window.coffee_icon.isVisibleTo(panel)
            self.assertNotEqual(tight, window.coffee_button.isVisibleTo(panel))
            return "tight" if tight else "icon"
        self.assertTrue(window.coffee_button.isVisibleTo(panel))
        self.assertTrue(window.report_ask.label.isVisibleTo(panel))
        return "full" if window.report_ask.detail.isVisibleTo(panel) else "title"

    def test_a_low_window_puts_the_sections_first(self):
        """Too low for every section and both lines, the ask keeps its
        title, lower still its icon, and lowest, the coffee's line goes
        beside that icon. Its words show only where the sections all fit,
        the ask grows back as the window does, and what it leaves out is in
        its tooltip."""
        from silux.ui.app import MainWindow

        for language in ("es", "en"):
            for scale in ("normal", "máximo"):
                window = self.window(scale, language, height=1000)
                for widget in (window.report_ask, window.report_icon):
                    self.assertIn(_("sidebar.report.ask.detail"), widget.toolTip())
                seen = []
                for height in range(500, 1001, 20):
                    with self.subTest(language=language, scale=scale, height=height):
                        window.resize(1100, height)
                        for _turn in range(4):
                            self.app.processEvents()
                        state = self.state(window)
                        if state != "tight":
                            self.assertEqual(window.nav.verticalScrollBar().maximum(), 0)
                        if seen:
                            # Taller, never less of it.
                            self.assertLessEqual(MainWindow.ASK_STATES.index(state),
                                                 MainWindow.ASK_STATES.index(seen[-1]))
                        seen.append(state)
                self.assertEqual(seen[-1], "full")
                if scale == "normal":
                    # «icon» only where the title takes more than its icon's
                    # height: here a title that fits leaves room for the icon.
                    self.assertLessEqual({"full", "title", "tight"}, set(seen))
                window.close()

    def test_folded_it_is_its_icon(self):
        window = self.window("máximo", "es")
        window.set_nav_folded(True)
        self.app.processEvents()
        self.assertFalse(window.report_ask.isVisibleTo(window.nav_panel))
        self.assertTrue(window.report_icon.isVisibleTo(window.nav_panel))
        self.assertTrue(window.report_icon.toolTip())


if __name__ == "__main__":
    unittest.main()
