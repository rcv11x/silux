"""In Spanish the interface says «voltaje», as PC hardware does in Spanish.

Sensores said «Tensión 3», Batería «Tensión nominal» and Gráficos
«Voltaje del SoC» beside «Tensión del PHY de memoria»: two words for the same
thing on one screen.
"""

import json
import pathlib
import re
import unittest

ES = pathlib.Path(__file__).parent.parent / "silux" / "db" / "lang" / "es.json"
WORD = re.compile(r"\btensi(?:ón|ones)\b", re.IGNORECASE)


class TestOneWord(unittest.TestCase):

    def test_no_tension_in_the_interface(self):
        texts = json.loads(ES.read_text(encoding="utf-8"))
        found = {key: text for key, text in texts.items()
                 if isinstance(text, str) and WORD.search(text)}
        self.assertEqual(found, {})


if __name__ == "__main__":
    unittest.main()
