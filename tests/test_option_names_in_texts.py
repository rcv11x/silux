"""Every option a text names is one the help shows.

The help of `--welcome` said «con --captura»: a hidden Spanish alias, which
the help never lists, so whoever read it looked for an option that isn't
there. A text names an option by its English name, the one in the help.
"""

import argparse
import json
import pathlib
import re
import unittest

from silux import cli

LANG = pathlib.Path(__file__).resolve().parent.parent / "silux" / "db" / "lang"
OPTION = re.compile(r"(?<![\w-])--[a-z][a-z0-9-]*")
# The AppImage's own: it starts the terminal (tools/build_appimage.py).
APPIMAGE_OPTIONS = {"--cli"}


def shown(parser) -> set[str]:
    """The options a parser lists in its help: not its hidden aliases."""
    return {s for action in parser._actions if action.help != argparse.SUPPRESS
            for s in action.option_strings}


class TestOptionNamesInTexts(unittest.TestCase):

    def test_every_option_named_is_in_the_help(self):
        from silux import options

        known = shown(cli.build_parser()) | shown(options.window_parser()) | APPIMAGE_OPTIONS
        for language in ("es", "en"):
            texts = json.loads((LANG / f"{language}.json").read_text(encoding="utf-8"))
            for key, text in texts.items():
                for option in OPTION.findall(text):
                    with self.subTest(language=language, key=key, option=option):
                        self.assertIn(option, known)

    def test_the_hidden_aliases_are_not_shown(self):
        """What the first test leans on: the Spanish aliases are hidden."""
        self.assertNotIn("--informe", shown(cli.build_parser()))
        self.assertIn("--report", shown(cli.build_parser()))


if __name__ == "__main__":
    unittest.main()
