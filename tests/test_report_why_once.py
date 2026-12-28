"""In the report, a card's rows that lack their datum for one reason say it once.

On screen the why is on hover. The report has no hover and wrote it after
each «—»: an RX 570's eight rows of «Consumo y temperaturas» repeated two
hundred letters each, and a Ryzen with its base set by hand, its minimum's
in its maximum.
"""

import re
import unittest

from silux import render
from silux.i18n import _
from tests import screens
from tests.per_dump import per_dump

DASH_WHY = re.compile(r"^- [^:]+: — \((.+)\)$")


def cards(page: str) -> list[tuple[str, list[str]]]:
    """Each heading of a page of the report and the lines under it."""
    found: list[tuple[str, list[str]]] = [("", [])]
    for line in page.splitlines():
        if line.startswith("#"):
            found.append((line.lstrip("# "), []))
        else:
            found[-1][1].append(line)
    return found


def dashes(dump: str, page: str, title: str) -> list[str]:
    card = next(lines for name, lines in cards(screens.section(dump, page)) if name == title)
    return [line for line in card if f": {render.DASH}" in line]


class TestOnceInEachCard(unittest.TestCase):
    def test_an_rx_570_says_it_after_its_first_dash(self):
        rows = dashes("ryzen3-3100", _("nav.graphics"), _("gpu.card.sensors"))
        self.assertGreater(len(rows), 5)
        self.assertRegex(rows[0], DASH_WHY)
        self.assertEqual([row for row in rows[1:] if not row.endswith(f": {render.DASH}")], [])

    def test_a_base_set_by_hand_is_explained_once_in_clocks(self):
        rows = dashes("ryzen3-3100", _("nav.cpu"), _("cpu.card.clocks"))
        self.assertEqual(len(rows), 2)
        self.assertEqual(len([row for row in rows if DASH_WHY.match(row)]), 1, rows)


class TestNoCardOfGraphicsRepeatsOne(unittest.TestCase):
    """On every dump."""


def _none_repeated(self, folder) -> None:
    for title, lines in cards(screens.section(folder, _("nav.graphics"))):
        whys = [found[1] for found in map(DASH_WHY.match, lines) if found]
        with self.subTest(card=title):
            self.assertEqual(len(whys), len(set(whys)))


per_dump(TestNoCardOfGraphicsRepeatsOne, "once", _none_repeated)


if __name__ == "__main__":
    unittest.main()
