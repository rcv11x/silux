"""An issue template that a text names is one GitHub offers.

After saving a report, the window sent people to the «Mi CPU y placa»
template, whose name had changed: nobody could find it on the page that
lists them.
"""

import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / ".github" / "ISSUE_TEMPLATE"
LANG = ROOT / "silux" / "db" / "lang"
# What stands between the word and the quoted name, in each language's order.
NAMED = {"es": re.compile(r"plantilla\s+«([^»]+)»"),
         "en": re.compile(r"[«“\"]([^«»“”\"]+)[»”\"]\s+template")}


def offered() -> dict[str, set[str]]:
    """The names GitHub lists, «English / Español» in each file."""
    names = {"en": set(), "es": set()}
    for path in TEMPLATES.glob("*.yml"):
        if path.name == "config.yml":
            continue
        name = re.search(r"(?m)^name: (.+)$", path.read_text(encoding="utf-8")).group(1)
        english, spanish = name.split(" / ")
        names["en"].add(english)
        names["es"].add(spanish)
    return names


class TestIssueTemplates(unittest.TestCase):

    def test_every_template_named_exists(self):
        names = offered()
        for language, pattern in NAMED.items():
            texts = json.loads((LANG / f"{language}.json").read_text(encoding="utf-8"))
            found = [(key, name) for key, text in texts.items()
                     for name in pattern.findall(text)]
            # The one shown once a report is saved, at least.
            self.assertIn("app.report.saved", [key for key, _name in found])
            for key, name in found:
                with self.subTest(language=language, key=key):
                    self.assertIn(name, names[language])

    def test_the_guides_link_to_one_that_exists(self):
        for guide in ("docs/uso.md", "docs/usage.md"):
            text = (ROOT / guide).read_text(encoding="utf-8")
            links = re.findall(r"issues/new\?template=([\w.-]+)", text)
            self.assertTrue(links, guide)
            for name in links:
                with self.subTest(guide=guide, template=name):
                    self.assertTrue((TEMPLATES / name).is_file())


if __name__ == "__main__":
    unittest.main()
