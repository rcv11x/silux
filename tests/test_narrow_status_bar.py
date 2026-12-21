"""In a narrow window the status bar keeps its words whole: the section
selector showed «Almacenam» and the text beside it «Se actualiza cad…»."""

import unittest

from tests import geometry, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheBarCountsTheWholeApp(unittest.TestCase):
    """The CPU page of a Ryzen 3 3100 said «Faltan 2 datos que necesitan
    permisos» and the bar below «Faltan 4 datos»: it read as one of them
    wrong. The bar counts the whole app's, and says so."""

    def test_it_says_in_total(self):
        from silux import i18n
        from tests import pantalla

        qt.app()
        language = i18n.current()
        self.addCleanup(i18n.set_language, language)
        i18n.set_language("es")
        snapshot = shared_snapshot(EQUIPOS / "ryzen3-3100")
        with pantalla.Ventana(snapshot) as window:
            window.resize(1400, 900)
            geometry.settle(qt.app())
            window._on_sample(snapshot)
            self.assertIn("4 datos en total", window._blocked.text())
            self.assertIn("toda la app", window._blocked.toolTip())


class TestNarrowStatusBar(unittest.TestCase):
    def test_the_selector_and_the_texts_beside_it_are_whole(self):
        from silux import i18n
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.app import MainWindow

        app = qt.app()
        language = i18n.current()
        self.addCleanup(i18n.set_language, language)
        snapshot = shared_snapshot(EQUIPOS / "i5-10400")
        for code in ("es", "en"):
            for scale in theme.FONT_SCALES:
                i18n.set_language(code)
                prefs = Preferences(language=code, font_scale=scale).normalized()
                theme.apply(app, "dark", prefs.density, scale)
                window = MainWindow(prefs)
                self.addCleanup(window.deleteLater)
                window.show()
                # Read wide, then narrowed with no sample since: at once.
                window.resize(1100, 800)
                geometry.settle(app)
                window._on_sample(snapshot)
                # As narrow as it goes, which is wider with a larger letter.
                window.resize(480, 800)
                geometry.settle(app)
                self.assertEqual(window.width(), window.minimumWidth())
                combo = window._compact_nav
                self.assertTrue(combo.isVisible())
                for index in range(combo.count()):
                    text = combo.itemText(index)
                    with self.subTest(language=code, scale=scale, section=text):
                        self.assertGreater(combo.width(),
                                           combo.fontMetrics().horizontalAdvance(text) + 20)
                for label in (window._status, window._blocked):
                    shown = label.text()
                    with self.subTest(language=code, scale=scale, text=shown):
                        self.assertTrue(shown)
                        self.assertFalse(shown.endswith(("…", "..")), shown)
                        self.assertGreaterEqual(
                            label.width(), label.fontMetrics().horizontalAdvance(shown))
                window.close()


if __name__ == "__main__":
    unittest.main()
