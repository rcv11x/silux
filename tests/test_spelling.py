"""The texts keep the spelling the project chose.

«BIOS de video», «Memoria de video», «Uso del motor de video»: the
interface is in the Spanish of Spain that reads well in Latin America
(AGENTS.md, «Language»), and there it is «vídeo». The English is
American, as the terminal's help is: «color», «virtualization»
(«Accent colour» and «Virtualisation» were left in the window). A word
added here is looked for whole, in every text of its language, in any
case.
"""

import json
import pathlib
import re
import unittest

from silux import changelog

LANG = pathlib.Path(__file__).resolve().parent.parent / "silux" / "db" / "lang"
# For each language, the word as it must not be written, and as it is.
SPELLING = {"es": {"video": "vídeo", "videos": "vídeos"},
            "en": {"colour": "color", "colours": "colors", "recognise": "recognize",
                   "virtualisation": "virtualization", "authorisation": "authorization",
                   "authorised": "authorized", "summarising": "summarizing",
                   "cancelled": "canceled", "cancelling": "canceling",
                   "licence": "license", "licences": "licenses", "favoured": "favored",
                   "grey": "gray"}}


class TestTheSpelling(unittest.TestCase):

    def test_no_word_written_the_other_way(self):
        for language, words in SPELLING.items():
            texts = json.loads((LANG / f"{language}.json").read_text(encoding="utf-8"))
            for wrong, right in words.items():
                pattern = re.compile(rf"(?<![\w-]){wrong}(?![\w-])", re.IGNORECASE)
                for key, text in texts.items():
                    with self.subTest(key=key, word=wrong):
                        self.assertIsNone(pattern.search(text),
                                          f"«{right}», not «{wrong}»: {text}")

    def test_nor_in_the_changelogs_newest_entry(self):
        """The app shows it as its news. The entries before stay as they
        were published."""
        for language, words in SPELLING.items():
            text = (LANG.parents[2] / changelog.FILES[language]).read_text(encoding="utf-8")
            newest = re.split(r"(?m)^## ", text)[1]
            for wrong, right in words.items():
                pattern = re.compile(rf"(?<![\w-]){wrong}(?![\w-])", re.IGNORECASE)
                for line in newest.splitlines():
                    with self.subTest(language=language, word=wrong):
                        self.assertIsNone(pattern.search(line),
                                          f"«{right}», not «{wrong}»: {line}")


if __name__ == "__main__":
    unittest.main()
