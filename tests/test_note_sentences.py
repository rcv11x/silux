"""A note's message is a sentence, and a sentence ends with its stop.

«El consumo de los núcleos no se enseña en este procesador», with no full
stop, in «Datos que faltan» and in the page's notice, where its hint went on
in the next sentence. A note's message is the body of a notice and a line
of the report: written whole, it ends as every other one does.
"""

import unittest

from silux import i18n
from tests.per_dump import per_dump
from tests.test_equipos import shared_snapshot

ENDS = (".", "?", "!", "»", ")", "”", '"')


class TestNoteSentences(unittest.TestCase):

    def _ends(self, folder):
        for language in ("es", "en"):
            i18n.set_language(language)
            self.addCleanup(i18n.set_language, "es")
            for note in shared_snapshot(folder).notes:
                with self.subTest(language=language, path=note.path):
                    self.assertTrue(note.message.rstrip().endswith(ENDS), note.message)


per_dump(TestNoteSentences, "notes", TestNoteSentences._ends)


if __name__ == "__main__":
    unittest.main()
