"""In the terminal's view no figure moves out of its column.

The terminal lays its rows out as a column of names and the figures after
it: the dump's rows (`cli.LABEL_WIDTH`), its sensors (22, then the reading
right-aligned in 13) and `--sensors` (24, then 14). A longer name pushed its
figure out of line: «Base at the current TDP» (23), a Steam Deck's
«Negotiated voltage (USB-C PD)» (29), a camera's or a Bluetooth adapter's
name, a sensor its chip names («PECI/TSI Agent 0 Calibration», 28). Two
rules, on every dump, in English and Spanish, read from the text written:
- a name Silux writes fits its column, but for the one in `WHOLE`;
- a name the machine gives may be longer, and isn't cut: it goes whole on
  its own line, and its figure under the column, where every other one is.
"""

import json
import pathlib
import unittest
from unittest import mock

from silux import cli, i18n
from tests.per_dump import per_dump
from tests.test_equipos import shared_snapshot
from tests.test_terminal_sensors import sensor_section

# What Silux writes: every text of its language files. A sensor's name goes
# into the model already translated, so the model can't tell ours apart.
LANG = pathlib.Path(__file__).resolve().parent.parent / "silux" / "db" / "lang"
# Said whole, on its own line as a machine's long name: under a graphics card,
# «Cores (VDDCR_VDD)» would be read as the card's.
WHOLE = "sensor.vddcr"
OURS = frozenset(text for name in ("es.json", "en.json")
                 for key, text in json.loads((LANG / name).read_text(encoding="utf-8")).items()
                 if key != WHOLE)

# A sensor list: how far in its readings' lines start, and where each
# reading ends (indent, name, a space, the right-aligned reading).
DUMP_SENSORS = (6, 6 + 22 + 1 + 13)
SENSORS_VIEW = (4, 4 + 24 + 1 + 14)


def _rows(snapshot) -> list[tuple[str, int, bool]]:
    """Every row `_row` wrote: its name, its column's width, and whether its
    value starts at the column on the line written."""
    seen = []
    row = cli._row

    def watched(style, label, value, width=cli.LABEL_WIDTH):
        text = row(style, label, value, width)
        seen.append((label, width, not value or text.splitlines()[-1][2 + width + 1:] == value))
        return text

    with mock.patch.object(cli, "_row", watched):
        cli.dump(snapshot, cli.Style(enabled=False))
    return seen


def _without_mark(line: str) -> str:
    """A row without what follows its reading: past its limit, or at rest."""
    return line.rstrip().rstrip(f"⚠{cli.REST_MARK}").rstrip()


def _sensor_lines(text: str, indent: int, right: int) -> tuple[list[str], list[str]]:
    """The lines of a sensor list whose reading doesn't end at `right`, and
    the names that went on a line of their own."""
    moved, alone = [], []
    lines = text.splitlines()
    for at, line in enumerate(lines):
        if not line.startswith(" " * indent) or not line.strip():
            continue
        shown = _without_mark(line)
        if len(shown) == right:
            continue
        following = _without_mark(lines[at + 1]) if at + 1 < len(lines) else ""
        # A name alone: its reading is the next line, deeper, at the column.
        if (line[indent] != " " and following.startswith(" " * (indent + 1))
                and len(following) == right):
            alone.append(shown[indent:])
            continue
        moved.append(line)
    return moved, alone


class TestNoFigureMoves(unittest.TestCase):

    def _check(self, folder):
        """Each figure is in its column; only the machine's names are wider."""
        previous = i18n.current()
        self.addCleanup(i18n.set_language, previous)
        style = cli.Style(enabled=False)
        for language in ("en", "es"):
            with self.subTest(language=language):
                i18n.set_language(language)
                snapshot = shared_snapshot(folder)
                rows = _rows(snapshot)
                self.assertTrue(rows)
                self.assertEqual([label for label, _w, in_line in rows if not in_line], [])
                section = sensor_section(cli.dump(snapshot, style, ["sensors"]))
                # A machine with sensors has the block, or nothing was checked.
                self.assertEqual(bool(section.strip()), bool(snapshot.sensors))
                dump_moved, dump_alone = _sensor_lines(section, *DUMP_SENSORS)
                view_moved, view_alone = _sensor_lines(cli.sensors_text(snapshot, style),
                                                       *SENSORS_VIEW)
                self.assertEqual(dump_moved + view_moved, [])
                wide = [f"{label!r} ({len(label)} > {width})" for label, width, _l in rows
                        if len(label) > width and label in OURS]
                wide += [repr(name) for name in dump_alone + view_alone if name in OURS]
                self.assertEqual(sorted(set(wide)), [])


per_dump(TestNoFigureMoves, "figures_in_line", TestNoFigureMoves._check)


if __name__ == "__main__":
    unittest.main()
