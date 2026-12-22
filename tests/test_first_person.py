"""What the public reads speaks in the first person: Silux is the author's,
and its public text says «I» (decided by the author on 14 December).

The README, SECURITY.md, the documents GitHub shows and the app's own words
said «the author», «his server», «el autor». The published CHANGELOG
entries, AGENTS.md and the workflows are not public text of this kind, and
stay as they are.
"""

import pathlib
import re
import unittest

from silux import i18n
from silux.i18n import _

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUBLIC = ("README.md", "README.es.md", "SECURITY.md", "docs/uso.md", "docs/usage.md",
          "docs/arquitectura.md", "docs/convenciones.md", "docs/pendientes.md")
THIRD_PERSON = re.compile(r"\b(?:el|al|del) autor\b|\bthe author\b|\bauthor's\b|\bhis\b|\bhe\b",
                          re.IGNORECASE)


class TestThePublicDocuments(unittest.TestCase):

    def test_whole_words_only(self):
        # «his» isn't «this», «he» isn't «the» or «Hertz», «autor» isn't
        # «autores» or «autorizado».
        for text in ("this", "This report", "the", "there", "where", "here", "Hertz",
                     "autores", "el autorizado", "authors'"):
            with self.subTest(text=text):
                self.assertIsNone(THIRD_PERSON.search(text))
        for text in ("his server", "He keeps", "the author", "the author's server",
                     "al autor", "del autor de Silux"):
            with self.subTest(text=text):
                self.assertIsNotNone(THIRD_PERSON.search(text))

    def test_none_speaks_of_the_author_in_the_third_person(self):
        for name in PUBLIC:
            text = (ROOT / name).read_text(encoding="utf-8")
            with self.subTest(file=name):
                found = [line.strip() for line in text.splitlines() if THIRD_PERSON.search(line)]
                self.assertEqual(found, [])


class TestTheAppsWords(unittest.TestCase):

    TEXTS = {
        "es": {
            "about.donors.why": "Por invitarme a un café y ayudar a que Silux siga adelante. "
                                "Si quieres sumarte:",
            # The whole report reaches Discord (`notify` attaches it), not a
            # notice alone.
            "about.network": "Silux solo se conecta para buscar y bajar versiones nuevas (puedes "
                             "apagarlo en Ajustes) y para mandar tu informe si pulsas «Enviar». El "
                             "informe se guarda en mi servidor y me llega por un canal privado de "
                             "Discord. Tu IP no se guarda.",
            "report.upload.privacy": "Este informe anónimo me llega a mí, el autor de Silux. Mi "
                                     "servidor lo borra a los 90 días; guardo una copia anónima "
                                     "en mis notas privadas y en mi canal privado de Discord, "
                                     "para comprobar Silux con equipos reales. Tu IP no se "
                                     "guarda.",
            "settings.tip.send": "Abre el informe para que lo revises. Con «Enviar» me llega a "
                                 "mí, el autor de Silux; también puedes guardarlo o mandarlo por "
                                 "Discord.",
            "about.ai": "La uso para programar más rápido. Yo decido qué se hace y reviso cada "
                        "cambio.",
            "about.thanks.why": "Por mandar informes de sus equipos y ayudarme a probar Silux en "
                                "más máquinas.",
        },
        "en": {
            "about.donors.why": "For buying me a coffee and helping Silux keep going. If you'd "
                                "like to join them:",
            "about.network": "Silux only goes online to check for and download new versions (you "
                             "can turn this off in Settings), and to send your report if you press "
                             "\"Send\". Your report is kept on my server and reaches me through a "
                             "private Discord channel. Your IP isn't stored.",
            "report.upload.privacy": "This anonymous report comes to me, Silux's author. My "
                                     "server deletes it after 90 days; I keep an anonymous copy "
                                     "in my private notes and my private Discord channel, to "
                                     "test Silux against real machines. Your IP isn't stored.",
            "settings.tip.send": "Opens the report for you to check. \"Send\" sends it to me, "
                                 "Silux's author; you can also save it or send it on Discord.",
            "about.ai": "I use it to code faster. I decide what gets done and I review every "
                        "change.",
            "about.thanks.why": "For sending reports from their computers and helping me test "
                                "Silux on more machines.",
        },
    }

    def test_the_author_s_words(self):
        self.addCleanup(i18n.set_language, i18n.current())
        for language, texts in self.TEXTS.items():
            i18n.set_language(language)
            for key, said in texts.items():
                with self.subTest(language=language, key=key):
                    self.assertEqual(_(key), said)


if __name__ == "__main__":
    unittest.main()
