"""The compatibility page keeps up with the dumps.

It said «❔ not tested» of Zen 5 with six machines of it in the suite: each
new dump went into the list of tested machines and nobody looked at the
page people read.
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCREENS = ROOT / "tests" / "fixtures" / "screens"
PAGES = {"es": "docs/compatibilidad.md", "en": "docs/compatibility.md"}
MARKS = ("✅", "⚠️", "❌", "❔")
# What a console's processor calls itself, and what its owner knows it by.
KNOWN_AS = {"custom apu 0405": "steam deck lcd",
            "arm cortex-a53 r0p4": "cortex-a53 (raspberry pi 3 b+)",
            "arm cortex-a76 r4p0": "cortex-a76 (orange pi 5 pro)",
            "qualcomm oryon": "snapdragon x plus x1p-64-100 (surface pro 11)"}
UNTESTED = "❔"


def rows_with_machines(language: str) -> list[tuple[str, tuple[str, ...], str]]:
    """The rows of the tables with a «tested on» column: what, on which, mark."""
    found = []
    for line in (ROOT / PAGES[language]).read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
        if line.startswith("|") and len(cells) == 4 and cells[2] in MARKS:
            names = () if cells[1] == "—" else tuple(n.casefold() for n in cells[1].split(", "))
            found.append((cells[0], names, cells[2]))
    return found


def processors() -> dict[tuple[str, str], set[str]]:
    """The dumped processors by family and model, named as the page names
    them. A virtual machine's isn't one somebody has."""
    found: dict[tuple[str, str], set[str]] = {}
    for path in SCREENS.glob("*.md"):
        if path.stem.startswith("qemu-"):
            continue
        text = path.read_text(encoding="utf-8")
        name = re.search(r"\n## CPU\n\n(.+)\n", text).group(1).casefold()
        name = re.sub(r"^(\d+ × )?(amd|intel) ", r"\1", name).replace("core2", "core 2")
        name = re.sub(r"^core (?=[im]\d)", "", name)
        # An ARM has neither: its core's name is what tells it.
        family = re.search(r"- Familia: (\d+)", text)
        model = re.search(r"- Modelo: (\d+) \(0x", text)
        kind = (family[1], model[1]) if family and model else ("ARM", name)
        self_named = kind[0] != "ARM" or "- MIDR: 0x" in text
        assert self_named, f"{path.stem}: no family nor model, and it isn't an ARM"
        found.setdefault(kind, set()).add(KNOWN_AS.get(name, name))
    return found


class TestCompatibilityTable(unittest.TestCase):

    def test_every_kind_of_processor_dumped_is_in_a_tested_row(self):
        kinds = processors()
        self.assertGreater(len(kinds), 20)
        for language in PAGES:
            named = {n for _what, names, mark in rows_with_machines(language)
                     if mark != UNTESTED for n in names}
            for kind, names in sorted(kinds.items()):
                with self.subTest(language=language, family_model=kind):
                    self.assertTrue(names & named, f"none of {sorted(names)} is in the page")

    def test_untested_is_what_names_no_machine(self):
        for language in PAGES:
            for what, names, mark in rows_with_machines(language):
                with self.subTest(language=language, row=what):
                    self.assertEqual(mark == UNTESTED, not names)

    def test_both_languages_say_the_same_of_each_row(self):
        spanish, english = rows_with_machines("es"), rows_with_machines("en")
        self.assertGreater(len(spanish), 20)
        self.assertEqual([mark for _w, _n, mark in spanish], [mark for _w, _n, mark in english])
        # The names of the processors are the same words in both.
        first_graphics = next(i for i, row in enumerate(english) if "amdgpu" in row[0])
        self.assertEqual([names for _w, names, _m in spanish[:first_graphics]],
                         [names for _w, names, _m in english[:first_graphics]])


if __name__ == "__main__":
    unittest.main()
