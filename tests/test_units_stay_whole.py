"""A figure and its unit are never on two lines.

Graphics, at 900×680, ended a line with «punto caliente 33.0» and began the
next with «°C». Any label that wraps could do it, on any page.
"""

import pathlib
import re
import unittest
from unittest import mock

from PySide6.QtCore import QRect
from PySide6.QtGui import QFont, QFontDatabase, QRawFont, Qt, QTextLayout, QTextOption
from PySide6.QtWidgets import QLabel

from silux import render
from silux.settings import Preferences
from silux.ui import labels
from silux.ui.app import SECTIONS, MainWindow
from silux.ui.labels import Label, painted
from tests import qt
from tests.test_equipos import EQUIPOS, foto

UI = pathlib.Path(render.__file__).parent / "ui"
# Written apart from the program's own rule, so that one missing there shows.
PAIR = re.compile(r"\d (?:°C|%|[kMG]?Hz|m?[WVA]|m?Wh|RPM|[KMGT]iB|[kMGT]?B(?:/s)?|[MG]b/s"
                  r"|[MG]T/s|[mnµ]?s|min|h|nm|mm|bits?|IOPS|[GT]FLOPS)(?![\w/])")


def lines_of(text: str, font, width: int) -> list[str]:
    """The lines a wrapping label breaks `text` into."""
    layout = QTextLayout(text, font)
    option = QTextOption()
    option.setWrapMode(QTextOption.WrapMode.WordWrap)
    layout.setTextOption(option)
    layout.beginLayout()
    lines = []
    while (line := layout.createLine()).isValid():
        line.setLineWidth(width)
        lines.append(text[line.textStart():line.textStart() + line.textLength()])
    layout.endLayout()
    return lines


class TestTheRule(unittest.TestCase):

    def test_a_figure_holds_its_unit(self):
        for text in ("33.0 °C", "91.4 °F", "15 mJ", "100 %", "2.10 GHz", "303 W", "1.35 V", "12.5 A", "50.2 Wh",
                     "1439 RPM", "3200 MT/s", "724 KiB", "0 B", "3.5 GB/s", "480 Mb/s",
                     "256 bits", "15.1 TFLOPS", "64.5 µs", "90 s", "13 min", "21 h", "7 nm",
                     "598 mm", "900 IOPS", "336.0 Gtexels/s"):
            with self.subTest(text=text):
                self.assertNotIn(" ", render.keep_units(text))

    def test_only_a_unit_and_only_after_a_figure(self):
        for text in ("16 hilos", "2 módulos", "1920 × 1080", "Core 2 Duo", "RTX 5060 Ti",
                     "5 minutos", "Tjmax °C", "10 Gigabit", "4 MBps", "3 GB/día"):
            with self.subTest(text=text):
                self.assertEqual(render.keep_units(text), text)

    def test_the_rest_of_the_line_breaks_as_before(self):
        self.assertEqual(render.keep_units("borde 31.0 °C · punto caliente 33.0 °C"),
                         "borde 31.0\u00a0°C · punto caliente 33.0\u00a0°C")


class TestTheLabel(unittest.TestCase):

    def setUp(self):
        qt.app()

    def test_it_is_no_taller_for_it_in_any_letter(self):
        """GNOME's has no U+2060: taken from another font, it made the line
        taller and the text sat lower than the one beside it."""
        text = "2.9 kB/s"
        for family in QFontDatabase.families():
            if not QFontDatabase.isSmoothlyScalable(family) or QFontDatabase.isPrivateFamily(family):
                continue
            font = QFont(family, 14)
            if not all(QRawFont.fromFont(font).supportsCharacter(ord(c)) for c in text + "\u00a0"):
                continue
            with self.subTest(family=family):
                heights = []
                for said in (text, painted(text, font)):
                    layout = QTextLayout(said, font)
                    layout.beginLayout()
                    line = layout.createLine()
                    line.setLineWidth(1000)
                    heights.append(line.height())
                    layout.endLayout()
                self.assertGreater(heights[0], 0)
                self.assertEqual(heights[1], heights[0])

    def test_a_new_letter_joins_with_what_it_has(self):
        with mock.patch.object(labels, "_joiner", side_effect=lambda family: f"<{family}>"):
            label = Label("2.9 kB/s")
            label.setFont(QFont("One"))
            self.assertEqual(label.painted_text(), "2.9\u00a0kB/<One>s")
            label.setFont(QFont("Other"))
            self.assertEqual(label.painted_text(), "2.9\u00a0kB/<Other>s")
            self.assertEqual(label.text(), "2.9 kB/s")

    def test_it_gives_back_what_it_was_given(self):
        label = Label("33.0 °C")
        self.assertEqual(label.text(), "33.0 °C")
        self.assertEqual(label.painted_text(), "33.0\u00a0°C")
        label.clear()
        self.assertEqual(label.text(), "")

    def test_no_width_splits_it(self):
        """Nor the unit itself, which breaks after its slash."""
        for text in ("borde 31.0 °C · punto caliente 33.0 °C · consumo 32 W",
                     "lee 63.5 MB/s   escribe 21.4 MB/s a 6000 MT/s y 2.5 Gb/s"):
            label = Label(text)
            label.setWordWrap(True)
            self.assertEqual(label.text(), text)
            for width in range(label.minimumSizeHint().width(), 500, 3):
                for line in lines_of(label.painted_text(), label.font(), width):
                    self.assertNotRegex(line.rstrip(" \u2060"), r"[\d/]$", f"{width} px")

    def test_one_of_several_lines_doesnt_pass_for_cut(self):
        """Its text on screen compared with the whole one tells whether it
        was cut, and then its tooltip gives the whole."""
        from silux.ui.widgets import ElidingLabel
        for lines in (1, 2, 3):
            with self.subTest(lines=lines):
                label = ElidingLabel("según el sistema · 9.8 °C a 5.2 s")
                self.addCleanup(label.deleteLater)
                label.permitir_lineas(lines)
                label.resize(600, 60)
                label.show()
                self.assertEqual(label.text(), label.full_text())
                self.assertEqual(label.toolTip(), "")
                self.assertIn("9.8\u00a0°C", label.painted_text())
                label.resize(60, 20)
                self.assertNotEqual(label.text(), label.full_text())
                self.assertEqual(label.toolTip(), label.full_text())

    def test_wider_than_its_cell_it_breaks_and_isnt_lost_past_the_edge(self):
        from silux.ui.widgets import ElidingLabel
        label = ElidingLabel("336.0 Gtexels/s")
        self.addCleanup(label.deleteLater)
        label.permitir_lineas(2)
        width = label.fontMetrics().horizontalAdvance("336.0 Gtexels/s") - 15
        label.resize(width, 60)
        label.show()
        for line in lines_of(label.painted_text(), label.font(), width):
            self.assertLessEqual(label.fontMetrics().horizontalAdvance(line), width)

    def test_every_label_of_the_window_is_one(self):
        """A bare `QLabel(…)` would bring it back wherever it is used. A
        maker's logo is a picture, with no text."""
        bare = [f"{path.relative_to(UI)}:{number}"
                for path in sorted(UI.rglob("*.py")) if path.name != "labels.py"
                for number, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1)
                if re.search(r"(?<![\w.])QLabel\(|class (?!BrandLogo)\w+\(QLabel\)", line)]
        self.assertEqual(bare, [])


class TestOnEveryPage(unittest.TestCase):
    """The window as it opens and narrower, with what each page says."""

    def _split(self, window) -> list[str]:
        split = []
        for label in window.findChildren(QLabel):
            if not label.wordWrap() or not label.isVisibleTo(window):
                continue
            painted = label.painted_text() if isinstance(label, Label) else label.text()
            if Qt.mightBeRichText(painted):
                split += [painted[:60]] if PAIR.search(re.sub(r"<[^>]*>", "", painted)) else []
                continue
            width = max(1, label.contentsRect().width())
            for piece in painted.split("\n"):
                lines = lines_of(piece, label.font(), width)
                for first, second in zip(lines, lines[1:]):
                    joint = first.rstrip()[-1:] + " " + second
                    if PAIR.match(joint) or re.search(r"\d\s\w+/\u2060?$", first):
                        split.append(f"{first!r} / {second!r}")
        return split

    def _check(self, name: str):
        app = qt.app()
        snapshot = foto(EQUIPOS / name)[0]
        window = MainWindow(Preferences().normalized())
        self.addCleanup(qt.close_and_delete, window)
        window.show()
        window._on_sample(snapshot)
        window._on_sample(snapshot)
        for width in (900, 760, 640):
            window.resize(width, 680)
            for row, (section, _active) in enumerate(SECTIONS):
                window.nav.setCurrentRow(row)
                app.processEvents()
                with self.subTest(section=section, width=width):
                    self.assertEqual(self._split(window), [])

    def test_a_desktop_with_a_radeon(self):
        self._check("7800x3d")

    def test_a_laptop(self):
        self._check("i7-3517u")

    def test_two_graphics_cards(self):
        self._check("core-ultra9-285k")

    def test_a_server_of_disks(self):
        self._check("ryzen9-7950x")

    def test_the_check_sees_one(self):
        """Without it, a check that looked at nothing would pass."""
        app = qt.app()
        window = MainWindow(Preferences().normalized())
        self.addCleanup(qt.close_and_delete, window)
        window.show()
        page = window.stack.currentWidget()
        plain = QLabel("consumo 303 W", page)
        plain.setWordWrap(True)
        room = plain.fontMetrics().horizontalAdvance("consumo 303 ") + 2
        plain.setGeometry(QRect(0, 0, room, 60))
        plain.show()
        app.processEvents()
        self.assertTrue(self._split(window))


if __name__ == "__main__":
    unittest.main()
