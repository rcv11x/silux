"""Applying a theme sets Qt's style only when it isn't Fusion already.

`theme.apply` set «Fusion» on every call. Setting a style, even the same
one, creates a new one and repolishes every widget alive: a change of theme
paid for it, and the suite, which applies themes thousands of times with
windows alive, walked that path each time (a «Segmentation fault» in
`theme.apply` came from inside it). The palette and the style sheet carry a
theme; the style only has to be Fusion.

The cases: the same theme twice (no second setStyle); another style in place,
as on a desktop that starts with Breeze or Windows (Fusion set once, then
kept); a different theme after that (no setStyle, the palette changes).
"""

import unittest
from unittest import mock

from tests import qt

try:
    from PySide6.QtWidgets import QApplication, QStyleFactory
except ImportError:                                    # pragma: no cover
    QApplication = None


def _base_style(app) -> str:
    """The style under the style sheet's nameless QStyleSheetStyle."""
    from PySide6.QtWidgets import QStyle
    style = app.style()
    under = [c for c in style.children() if isinstance(c, QStyle)]
    return (under[0] if not style.name() and under else style).name().lower()


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestTheStyleIsSetOnce(unittest.TestCase):

    def setUp(self):
        from silux.ui import theme
        self.theme = theme
        self.app = qt.app()
        self.addCleanup(qt.reset_theme)
        spy = mock.patch.object(QApplication, "setStyle", wraps=QApplication.setStyle)
        self.set_style = spy.start()
        self.addCleanup(spy.stop)

    def test_the_same_theme_twice_sets_no_style_again(self):
        self.theme.apply(self.app, "dark", "normal")
        before = self.set_style.call_count
        self.theme.apply(self.app, "dark", "normal")
        self.assertEqual(self.set_style.call_count, before)
        self.assertEqual(_base_style(self.app), "fusion")

    def test_another_style_becomes_fusion_once(self):
        other = next(k for k in QStyleFactory.keys() if k.lower() != "fusion")
        QApplication.setStyle(other)
        self.set_style.reset_mock()
        self.theme.apply(self.app, "dark", "normal")
        self.assertEqual(self.set_style.call_count, 1)
        self.assertEqual(_base_style(self.app), "fusion")
        palette = self.app.palette()
        self.theme.apply(self.app, "light", "normal")
        self.assertEqual(self.set_style.call_count, 1)
        self.assertNotEqual(self.app.palette(), palette)


if __name__ == "__main__":
    unittest.main()
