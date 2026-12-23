"""The Network page in the interface's language, and what a drive reads and
writes and a network brings and sends, said in the same words everywhere.

Its traffic headers and its four tiles were Spanish literals: in English
they still read in Spanish. And Home said «Lee» and «Baja», Storage
«Leyendo», Network «Bajando» and Sensors «Bajada».
"""

import unittest

from silux import i18n
from silux.i18n import _
from silux.settings import Preferences
from silux.ui import theme
from silux.ui.widgets import ElidingLabel, StatTile
from tests import geometry, pantalla, qt
from tests.test_equipos import EQUIPOS, foto, shared_snapshot

SPANISH = ("Interfaz", "Bajada", "Subida", "Recibido", "Enviado", "Paquetes", "Perdidos")
# Every place that names one of the four, a rate's included.
SAME = {("Lectura", "Read"): ("home.disk.reads", "storage.tile.reading", "disktest.col.read",
                              "memory.traffic.read"),
        ("Escritura", "Write"): ("home.disk.writes", "storage.tile.writing", "disktest.col.write",
                                 "memory.traffic.write"),
        ("Bajada", "Download"): ("home.net.down", "net.col.down", "sensor.net.down"),
        ("Subida", "Upload"): ("home.net.up", "net.col.up", "sensor.net.up")}


class TestTheSameWords(unittest.TestCase):

    def setUp(self):
        qt.app()
        self.addCleanup(i18n.set_language, "es")
        self.addCleanup(qt.reset_theme)

    def test_on_every_page_and_in_both_languages(self):
        for n, language in enumerate(("es", "en")):
            i18n.set_language(language)
            for words, keys in SAME.items():
                self.assertEqual({_(key) for key in keys}, {words[n]})
        self.assertEqual(_("home.disk.read").format(rate="1 MB/s"), "read 1 MB/s")

    def test_whole_in_a_small_window_with_the_largest_letter(self):
        """Storage's and Network's tiles and headers; Home's, in
        `test_home_steady_figures`."""
        from silux.ui.app import MainWindow

        for language, words in (("es", ("Lectura", "Escritura", "Bajada", "Subida")),
                                ("en", ("Read", "Write", "Download", "Upload"))):
            for letter in ("normal", "máximo"):
                i18n.set_language(language)
                prefs = Preferences(window_width=900, window_height=680, font_scale=letter,
                                    language=language).normalized()
                theme.apply(qt.app(), "dark", "normal", theme.letter_size(letter, 900, 680))
                window = MainWindow(prefs)
                window.resize(900, 680)
                window.show()
                window._on_sample(shared_snapshot(EQUIPOS / "5800x3d"))
                for section, wanted in (("nav.storage", words[:2]), ("nav.network", words[2:])):
                    window.select_section(section)
                    geometry.settle(qt.app(), 6)
                    page = window.stack.currentWidget()
                    names = {tile.caption.text(): tile.caption for tile in
                             page.findChildren(StatTile) if tile.isVisibleTo(page)}
                    with self.subTest(language=language, letter=letter, section=section):
                        self.assertLessEqual(set(wanted), set(names))
                        for word in wanted:
                            self.assertLessEqual(names[word].fontMetrics().horizontalAdvance(word),
                                                 names[word].width())
                        self.assertLessEqual(page.widget().width(), page.viewport().width())
                        for label in page.findChildren(ElidingLabel):
                            if label.isVisibleTo(page) and label.full_text() in wanted:
                                self.assertEqual(label.text(), label.full_text())
                qt.close_and_delete(window)


class TestTheNetworkPageInEnglish(unittest.TestCase):

    def test_its_headers_and_tiles_are_translated(self):
        qt.app()
        i18n.set_language("en")
        try:
            snapshot = foto(EQUIPOS / "i5-10400")[0]
            with pantalla.Ventana(snapshot) as ventana:
                ventana.select_section("Red")
                pagina = ventana.stack.currentWidget()
                textos = pantalla.textos_de(pagina)
                cabeceras = [pagina.traffic.horizontalHeaderItem(c).text()
                             for c in range(pagina.traffic.columnCount())] \
                    if hasattr(pagina.traffic, "horizontalHeaderItem") else []
            esperados = [_("net.col.down"), _("net.col.up"), _("net.col.received"), _("net.col.sent")]
        finally:
            i18n.set_language("es")
        self.assertEqual(esperados, ["Download", "Upload", "Received", "Sent"])
        for texto in esperados:
            self.assertIn(texto, textos)
        self.assertFalse([t for t in textos + cabeceras if t in SPANISH])


if __name__ == "__main__":
    unittest.main()
