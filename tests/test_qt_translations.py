"""Qt's own texts follow the interface's language: the update dialog said
«Yes / No» with the interface in Spanish, because no Qt translation was
loaded, from source or from the AppImage."""

import pathlib
import tempfile
import unittest
from unittest import mock

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheStandardButtons(unittest.TestCase):

    def setUp(self):
        from silux import i18n
        from silux.ui import qt_translations
        from tests import qt

        qt.app()
        before = i18n.current()
        self.addCleanup(i18n.set_language, before)
        self.addCleanup(qt_translations.apply, "en")
        qt_translations.follow_the_interface()

    def _yes_no(self):
        from PySide6.QtWidgets import QMessageBox

        box = QMessageBox()
        self.addCleanup(box.deleteLater)
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        return (box.button(QMessageBox.StandardButton.Yes).text(),
                box.button(QMessageBox.StandardButton.No).text())

    def test_in_spanish_and_back_in_english(self):
        from silux import i18n

        i18n.set_language("es")
        self.assertEqual(self._yes_no(), ("&Sí", "&No"))
        i18n.set_language("en")
        self.assertEqual(self._yes_no(), ("&Yes", "&No"))
        i18n.set_language("es")
        self.assertEqual(self._yes_no()[0], "&Sí")


class TestTheAppImageCarriesThem(unittest.TestCase):
    """Built without them, the AppImage's dialogs stayed in English."""

    def setUp(self):
        import tools.build_appimage as build

        self.build = build
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        self.source = root / "translations"
        self.source.mkdir()
        for name in ("qtbase_es.qm", "qtbase_en.qm", "qtbase_de.qm", "qt_es.qm"):
            (self.source / name).write_bytes(b"<qm>")
        self.appdir = root / "silux.AppDir"
        for name, value in (("APPDIR", self.appdir),
                            ("qt_translations_dir", lambda: self.source)):
            patch = mock.patch.object(build, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_one_file_for_each_language_but_english(self):
        self.build.copy_qt_translations()
        copied = self.appdir / "usr" / "lib" / "python" / "PySide6" / "Qt" / "translations"
        self.assertEqual(sorted(p.name for p in copied.iterdir()), ["qtbase_es.qm"])

    def test_a_missing_one_stops_the_build(self):
        (self.source / "qtbase_es.qm").unlink()
        with self.assertRaises(SystemExit) as stop:
            self.build.copy_qt_translations()
        self.assertIn("qtbase_es.qm", str(stop.exception))


if __name__ == "__main__":
    unittest.main()
