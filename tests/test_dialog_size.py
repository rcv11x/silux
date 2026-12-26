"""The small dialogs are measured with the theme's letter and buttons.

Their size is worked out just before they are shown, and Qt gives a widget its
style when it is shown: measured with Qt's own, «Move and add (recommended)»
came out cut on the right, and the last line under the buttons. With a fixed
size they can't be stretched either.
"""

import pathlib
import unittest

from silux import i18n
from tests import qt

try:
    from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel
except ImportError:
    QApplication = None

# A long path, as in a home folder with a long name.
PROGRAM = "/home/user/Descargas/una carpeta con un nombre largo/silux-x86_64-compat.AppImage"


def _dialogs():
    from silux import desktop
    from silux.ui import dialogs

    yield "permissions", dialogs.PermissionsDialog
    yield "shortcut", lambda: dialogs.MoveAppImageDialog(PROGRAM)
    # With all it can say.
    yield "uninstall", lambda: dialogs.UninstallDialog(
        pathlib.Path(PROGRAM), True, shortcuts=desktop.Shortcuts(own=True, other=PROGRAM), saved=(12, 7),
        other_copy=PROGRAM)


def cut(dialog) -> list[str]:
    """The texts with less room than they ask for, or past the edge."""
    found = []
    for widget in dialog.findChildren(QLabel) + dialog.findChildren(QAbstractButton):
        if not widget.isVisible():
            continue
        end = widget.mapTo(dialog, widget.rect().bottomRight())
        if end.x() >= dialog.width() or end.y() >= dialog.height():
            found.append(f"past the edge: {widget.text()[:40]}")
        if isinstance(widget, QAbstractButton):
            if widget.width() < widget.sizeHint().width():
                found.append(f"narrow: {widget.text()[:40]}")
        elif widget.wordWrap() and widget.height() < widget.heightForWidth(widget.width()):
            found.append(f"short: {widget.text()[:40]}")
    return found


@unittest.skipIf(QApplication is None, "no PySide6")
class TestNothingIsCut(unittest.TestCase):

    def test_with_every_letter_and_in_both_languages(self):
        from silux.ui import theme

        app = qt.app()
        self.addCleanup(qt.reset_theme)
        for scale in theme.FONT_SCALES:
            theme.apply(app, "dark", "comfortable", scale)
            for language in ("es", "en"):
                with i18n.speaking(language):
                    for name, make in _dialogs():
                        with self.subTest(dialog=name, letter=scale, language=language):
                            dialog = make()
                            dialog.show()
                            app.processEvents()
                            self.assertEqual(cut(dialog), [])
                            # What a Steam Deck's screen has.
                            self.assertLessEqual(dialog.width(), 1280)
                            self.assertLessEqual(dialog.height(), 800)
                            qt.close_and_delete(dialog)


if __name__ == "__main__":
    unittest.main()
