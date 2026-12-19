"""The terminal's dump never shows a translation key as it is.

An Arc A770 (December 2026), and every Intel GPU before it, showed its
engines as «engine.copy» and «engine.videoenhance» in `--cli`: the line
printed the engine's kind, which is a key, without translating it. The
window translated it. Every dump's dump, in both languages, is checked for
any key of the language files written as it is.
"""

import json
import pathlib
import re
import unittest

from silux import cli, i18n
from tests.per_dump import per_dump
from tests.test_equipos import shared_snapshot

LANG = pathlib.Path(__file__).resolve().parent.parent / "silux" / "db" / "lang"
KEYS = frozenset(json.loads((LANG / "en.json").read_text(encoding="utf-8")))
# What a key looks like: lowercase words joined by dots.
KEY_SHAPE = re.compile(r"(?<![\w./-])[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+(?![\w/-])")


def keys_in(text: str) -> list[str]:
    return sorted({m.group(0) for m in KEY_SHAPE.finditer(text)} & KEYS)


class TestNoKeyInTheDump(unittest.TestCase):

    def _every_dump(self, carpeta):
        for language in ("es", "en"):
            with i18n.speaking(language):
                text = cli.dump(shared_snapshot(carpeta), cli.Style(enabled=False))
            with self.subTest(equipo=carpeta.name, idioma=language):
                self.assertEqual(keys_in(text), [])

    def test_the_check_finds_one(self):
        self.assertIn("engine.copy", KEYS)
        self.assertEqual(keys_in("bcs0  —  engine.copy"), ["engine.copy"])
        self.assertEqual(keys_in("silux.example.com /sys/class/drm"), [])


per_dump(TestNoKeyInTheDump, "every_dump", TestNoKeyInTheDump._every_dump)


if __name__ == "__main__":
    unittest.main()
