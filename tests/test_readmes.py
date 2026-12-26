"""The README and the documents for users say the same thing in two languages.

Whoever edits one tends to forget the other. This compares what can be
compared without reading either language: the sections, in order and at the
same level, and the links and images each one carries, a document in one
language linking to its pair in the other.
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Each document for users in English and in Spanish, the English first: the
# README opens in English.
PAIRS = (("README.md", "README.es.md"),
         ("docs/usage.md", "docs/uso.md"),
         ("docs/compatibility.md", "docs/compatibilidad.md"))
READMES = {"en": "README.md", "es": "README.es.md"}
TARGET = re.compile(r"\]\(([^)\s]+)\)|\b(?:src|href)=\"([^\"]+)\"")
# What a badge says on its left, in its document's language.
BADGE_LABEL = re.compile(r"(?<=[?&]label=)[^&]*")


def switcher(english: str, spanish: str, language: str) -> str:
    """The first line of each: the other language's link and its own name."""
    other = pathlib.Path(spanish if language == "en" else english).name
    return (f"**English** · [Español]({other})" if language == "en"
            else f"[English]({other}) · **Español**")


def english_target(target: str) -> str:
    """A link of a Spanish document as its English pair would write it: its
    pair, or the same capture in English."""
    if "capturas/es/" in target:
        return target.replace("capturas/es/", "capturas/en/")
    if target == "CHANGELOG.md":
        return "CHANGELOG.en.md"
    for english, spanish in PAIRS:
        for name_en, name_es in ((english, spanish),
                                 (pathlib.Path(english).name, pathlib.Path(spanish).name)):
            if target == name_es:
                return name_en
    return target


def comparable(target: str, spanish: bool) -> str:
    """A link as the comparison sees it. An anchor is a heading's text in its
    own language («#on-a-server», «#en-un-servidor»), so only whether the link
    has one is compared."""
    path, anchor, _heading = target.partition("#")
    if path.startswith("https://img.shields.io/"):
        path = BADGE_LABEL.sub("", path)
    return (english_target(path) if spanish else path) + anchor


def sections(text: str, spanish: bool = False) -> list[tuple[int, list[str]]]:
    """(heading level, link targets) per section; the part above the first
    heading is level 0. Code blocks are left out: their comments are prose,
    and so is the first line, which links to the other language."""
    text = re.sub(r"^```.*?^```", "", text, flags=re.S | re.M)
    found: list[tuple[int, list[str]]] = [(0, [])]
    for line in text.splitlines()[1:]:
        if heading := re.match(r"(#+)\s", line):
            found.append((len(heading.group(1)), []))
        targets = [a or b for a, b in TARGET.findall(line)]
        found[-1][1].extend(comparable(t, spanish) for t in targets)
    return found


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


class TestEachPairMatches(unittest.TestCase):

    def test_same_sections_at_the_same_level(self):
        for english, spanish in PAIRS:
            with self.subTest(document=english):
                self.assertEqual([level for level, _links in sections(read(english))],
                                 [level for level, _links in sections(read(spanish), True)])

    def test_same_links_and_images_in_each_section(self):
        for english, spanish in PAIRS:
            pairs = zip(sections(read(english)), sections(read(spanish), True))
            for number, ((_l1, en_links), (_l2, es_links)) in enumerate(pairs):
                with self.subTest(document=english, section=number):
                    self.assertEqual(en_links, es_links)

    def test_each_one_opens_with_the_language_switcher(self):
        for english, spanish in PAIRS:
            for language, path in (("en", english), ("es", spanish)):
                with self.subTest(document=path):
                    first = next(l for l in read(path).splitlines() if l.strip())
                    self.assertEqual(first, switcher(english, spanish, language))


def _spanish_only() -> set[str]:
    """The documents docs/README.md lists in Spanish alone."""
    index = read("docs/README.md")
    found = set(re.findall(r"(?m)^\| \[[^]]+\]\(([^)]+)\) \| Spanish \|", index))
    found |= set(re.findall(r"(?m)^\| \| \[[^]]+\]\(([^)]+)\) \|", index))
    return {"docs/" + name for name in found}


class TestTheEnglishReadmeSaysWhatIsInSpanish(unittest.TestCase):
    """Whoever reads the README in English is told before clicking that a
    document is in Spanish, and gets the changelog in English."""

    def test_each_link_to_a_spanish_document_says_so(self):
        spanish = _spanish_only()
        self.assertIn("docs/pendientes.md", spanish)
        self.assertIn("docs/dependencias.md", spanish)
        self.assertNotIn("docs/usage.md", spanish)
        for line in read("README.md").splitlines():
            if "is in Spanish" in line:
                continue
            for link in re.finditer(r"\]\((docs/[^)#]+)[^)]*\)", line):
                if link.group(1) in spanish:
                    with self.subTest(link=link.group(1)):
                        self.assertTrue(line[link.end():].startswith(" (in Spanish)"), line)

    def test_its_changelog_is_the_english_one(self):
        self.assertIn("(CHANGELOG.en.md)", read("README.md"))
        self.assertNotIn("(CHANGELOG.md)", read("README.md"))


def heading_anchor(heading: str) -> str:
    """The anchor GitHub gives a heading: lowercase, without punctuation, and
    with a hyphen for each space."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def anchors(text: str) -> set[str]:
    text = re.sub(r"^```.*?^```", "", text, flags=re.S | re.M)
    return {heading_anchor(m) for m in re.findall(r"^#+\s+(.*)$", text, flags=re.M)}


def broken_anchors(document: str, text: str) -> list[str]:
    """The links of `document` to a section of a document of this repository
    whose heading isn't there."""
    broken = []
    for a, b in TARGET.findall(re.sub(r"^```.*?^```", "", text, flags=re.S | re.M)):
        path, _, anchor = (a or b).partition("#")
        if not anchor or "://" in path:
            continue
        target = (ROOT / document).parent / path if path else ROOT / document
        if anchor not in anchors(target.read_text(encoding="utf-8")):
            broken.append(a or b)
    return broken


class TestTheAnchorsLeadSomewhere(unittest.TestCase):
    """The comparison above leaves out each anchor's text, which changes with
    the language. Each one is checked here against its document's headings."""

    def test_each_anchor_names_a_heading(self):
        for document in (path for pair in PAIRS for path in pair):
            with self.subTest(document=document):
                self.assertEqual(broken_anchors(document, read(document)), [])

    def test_a_heading_gets_githubs_anchor(self):
        self.assertEqual(heading_anchor("En un servidor"), "en-un-servidor")
        self.assertEqual(heading_anchor("Que el tabulador complete las opciones"),
                         "que-el-tabulador-complete-las-opciones")
        self.assertEqual(heading_anchor("Lo que necesita permisos de administrador"),
                         "lo-que-necesita-permisos-de-administrador")

    def test_a_wrong_anchor_is_noticed(self):
        text = read("README.md").replace("#on-a-server", "#on-the-server")
        self.assertEqual(broken_anchors("README.md", text), ["docs/usage.md#on-the-server"])


class TestTheComparisonNoticesADifference(unittest.TestCase):
    """The check above, against the two kinds of drift it is there for."""

    def test_a_missing_link(self):
        text = read("README.md").replace("[LICENSE](LICENSE)", "LICENSE")
        self.assertNotEqual(sections(read("README.es.md"), True), sections(text))

    def test_a_link_to_the_other_language(self):
        text = read("README.es.md").replace("(docs/uso.md)", "(docs/usage.md)", 1)
        self.assertNotEqual(sections(read("README.md")), sections(text))
        self.assertEqual(english_target("docs/uso.md"), "docs/usage.md")
        self.assertEqual(english_target("docs/usage.md"), "docs/usage.md")
        self.assertEqual(english_target("../capturas/es/cpu.webp"), "../capturas/en/cpu.webp")

    def test_a_capture_in_the_other_language(self):
        self.assertIn("capturas/es/cpu.webp", read("README.es.md"))
        text = read("README.es.md").replace("capturas/es/cpu.webp", "capturas/en/cpu.webp")
        self.assertEqual(sections(read("README.md")), sections(text, True))
        text = read("README.es.md").replace("capturas/es/cpu.webp", "capturas/es/placa.webp")
        self.assertNotEqual(sections(read("README.md")), sections(text, True))

    def test_a_link_written_in_html(self):
        """The heading's are: Markdown isn't read inside a centred paragraph."""
        text = read("README.md")
        self.assertIn('href="LICENSE"', text)
        for changed in (text.replace('href="LICENSE"', 'href="NOTICE"'),
                        text.replace('href="#download"', 'href="docs/usage.md"')):
            self.assertNotEqual(sections(read("README.es.md"), True), sections(changed))

    def test_the_button_downloads_and_the_line_under_it_says_which_one(self):
        """The button gives the normal AppImage; who needs the other is sent
        to the section that tells them apart."""
        releases = "https://github.com/rcv11x/silux/releases"
        for language, section in (("en", "#download"), ("es", "#descargar")):
            lines = read(READMES[language]).splitlines()
            button = next(n for n, line in enumerate(lines) if "download.svg" in line)
            with self.subTest(language=language):
                self.assertIn(f'<a href="{releases}/latest/download/silux-x86_64.AppImage">'
                              f'<img src="capturas/{language}/download.svg"', lines[button])
                self.assertEqual(re.findall(r'href="([^"]+)"', lines[button + 1]),
                                 [section, releases])

    def test_a_badge_may_say_it_in_its_language_and_nothing_else(self):
        text = read("README.es.md")
        self.assertIn("label=descargas&", text)
        self.assertEqual(sections(read("README.md")), sections(text, True))
        for changed in (text.replace("color=B04E0C", "color=blue", 1),
                        text.replace("/downloads/rcv11x/silux/total", "/stars/rcv11x/silux")):
            self.assertNotEqual(sections(read("README.md")), sections(changed, True))

    def test_an_anchor_counts_by_being_there(self):
        english = "switcher\n## Download\n[on a server](docs/usage.md#on-a-server)"
        spanish = "switcher\n## Descargar\n[en un servidor](docs/uso.md#en-un-servidor)"
        self.assertEqual(sections(english), sections(spanish, True))
        self.assertNotEqual(sections(english), sections(spanish.replace("#en-un-servidor", ""), True))
        self.assertNotEqual(sections(english.replace("#on-a-server", "")), sections(spanish, True))

    def test_a_missing_section(self):
        text = read("README.md").replace("## Roadmap", "Roadmap")
        self.assertNotEqual([l for l, _x in sections(read("README.es.md"), True)],
                            [l for l, _x in sections(text)])


RELEASE_NOTES = ".github/release-notes.md"
GLIBC = re.compile(r"glibc (\d+\.\d+)")


def _notes_in(language: str, notes: str = "") -> str:
    """The template's part in `language`: English above the <details>,
    Spanish inside it."""
    notes = notes or (ROOT / RELEASE_NOTES).read_text(encoding="utf-8")
    english, _, spanish = notes.partition("<details><summary>Español</summary>")
    return {"en": english, "es": spanish}[language]


class TestTheReleaseNotesMatchTheReadme(unittest.TestCase):
    """The release notes template repeats which glibc each AppImage needs,
    in each language as its README says it. It said 2.35 for the compat one
    long after the README said 2.30."""

    def test_same_glibc_floors_in_the_same_order(self):
        for language, path in READMES.items():
            with self.subTest(readme=path):
                self.assertEqual(GLIBC.findall(_notes_in(language)), GLIBC.findall(read(path)))

    def test_the_comparison_notices_a_different_floor(self):
        notes = (ROOT / RELEASE_NOTES).read_text(encoding="utf-8")
        changed = notes.replace("glibc 2.34", "glibc 2.36")
        for language, path in READMES.items():
            with self.subTest(readme=path):
                self.assertNotEqual(GLIBC.findall(_notes_in(language, changed)),
                                    GLIBC.findall(read(path)))

    def test_each_language_links_its_whole_changelog_at_the_tag(self):
        """«Full list» was typed by hand in every release."""
        for language, line in (("en", "Full list: [CHANGELOG.en.md]"
                                      "(https://github.com/rcv11x/silux/blob/VERSION/CHANGELOG.en.md)"),
                               ("es", "Lista completa: [CHANGELOG.md]"
                                      "(https://github.com/rcv11x/silux/blob/VERSION/CHANGELOG.md)")):
            with self.subTest(language=language):
                self.assertIn(line, _notes_in(language))


if __name__ == "__main__":
    unittest.main()
