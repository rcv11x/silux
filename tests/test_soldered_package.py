"""A soldered processor's package, in the interface's language.

An LG gram's report in English said «BGA (soldado)» on its CPU page
(December 2026): the processor table wrote the package in Spanish, and as
the snapshot's own data, no language check looked at it.
"""

import unittest

from silux import db, i18n, render
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheSolderedPackage(unittest.TestCase):

    def test_the_table_says_it_without_words(self):
        socket = shared_snapshot(EQUIPOS / "i5-1340p").cpu.types[0].socket
        self.assertEqual(socket, db.SOLDERED)

    def test_render_says_it_in_each_language(self):
        try:
            for language, text in (("en", "BGA (soldered)"), ("es", "BGA (soldado)")):
                i18n.set_language(language)
                with self.subTest(language=language):
                    self.assertEqual(render.cpu_socket(db.SOLDERED), text)
                    self.assertEqual(render.cpu_socket("AM5"), "AM5")
        finally:
            i18n.set_language("es")

    def test_on_the_cpu_page_in_english(self):
        from tests import pantalla, qt
        from tests.test_interface_language import visible_texts

        qt.app()
        i18n.set_language("en")
        try:
            with pantalla.Ventana(shared_snapshot(EQUIPOS / "i5-1340p")) as window:
                texts = next(visible_texts(window) for key, _page in pantalla.recorrer(window)
                             if key == "nav.cpu")
        finally:
            i18n.set_language("es")
        self.assertTrue(any("BGA (soldered)" in text for text in texts))
        self.assertFalse(any("soldado" in text for text in texts))


if __name__ == "__main__":
    unittest.main()
