"""Figures that change every second and stay where they are.

A line of text moves whole when one of its figures gains a digit or changes
unit. Here each one has its own place, as wide as the longest it can come to
say, and every digit takes the same room.
"""

from __future__ import annotations

import re
from typing import NamedTuple, Optional, Sequence

from PySide6.QtCore import QEvent, QPointF, QSize
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter

from .. import render
from . import theme
from .theme import Palette, tabular, ui_font
from .widgets import ReservedLabel

# A digit, or what goes between two.
_PIECES = re.compile(r"\d|\D+")


class Figure(NamedTuple):
    """One figure: what it says now, all it can say (its place's width), its
    colour if it isn't the ink, the name over it, if it has one, and which
    figure it is («temperature»), where they aren't always the same ones."""

    text: str
    widest: tuple[str, ...]
    colour: Optional[str] = None
    caption: str = ""
    kind: str = ""


class Letter:
    """A font with every digit as wide as the widest: its tabular ones
    already are, and one that has none doesn't make a figure dance."""

    def __init__(self, font: QFont, metrics: Optional[QFontMetrics] = None):
        self.font = font
        self.metrics = metrics or QFontMetrics(font)
        advances = [self.metrics.horizontalAdvance(digit) for digit in "0123456789"]
        self.digit = max(advances)
        self.even = min(advances) == self.digit
        self.height, self.descent = self.metrics.height(), self.metrics.descent()

    def width(self, text: str) -> int:
        return sum(self.digit if piece.isdecimal() else self.metrics.horizontalAdvance(piece)
                   for piece in _PIECES.findall(text))

    def draw(self, painter: QPainter, x: float, foot: float, text: str) -> None:
        """`text` from `x`, with the painter's pen, down to `foot`."""
        painter.setFont(self.font)
        base = foot - self.descent
        if self.even:
            painter.drawText(QPointF(x, base), text)
            return
        for piece in _PIECES.findall(text):
            advance = self.metrics.horizontalAdvance(piece)
            room = self.digit if piece.isdecimal() else advance
            painter.drawText(QPointF(x + (room - advance) / 2, base), piece)
            x += room


class SteadyFigures(ReservedLabel):
    """A card's headline: its figures, each in its place, or a plain text.

    Without names they go one after another («37.4 %  4.55 GHz  44.1 °C»);
    with them, in equal columns («Lectura», «Escritura»). Where a line hasn't room
    for all the places, the last ones go under the first: whole places, never
    a figure cut or its unit on the next line, and decided by the width alone,
    whatever they say now. `text()` is still the line as it reads: the report,
    copying and the tests take that.
    """

    def __init__(self, palette: Palette, text: str = ""):
        super().__init__(text)
        self._p = palette
        self._figures: tuple[Figure, ...] = ()
        # Each place's width, by which figure it is: by position, whatever
        # was first for a moment (another card's clock) widened the first
        # place for good. It doesn't shrink: a figure that says a word now
        # and then («en reposo») would move the others.
        self._places: dict[str, int] = {}
        self._widest: list[tuple[str, tuple[str, ...]]] = []
        # The figures' letter and their names', kept until the font changes.
        self._letters: Optional[tuple[Letter, Letter]] = None

    def set_figures(self, figures: Sequence[Figure]) -> None:
        """What to paint in place of the text; nothing, the text."""
        figures = tuple(figures)
        if figures == self._figures:
            return
        self._figures = figures
        if figures:
            self._measure()
        self.update()

    def _measure(self) -> None:
        widest = [(self._which(index), figure.widest)
                  for index, figure in enumerate(self._figures)]
        if widest == self._widest:
            return
        self._widest = widest
        self.ensurePolished()
        letter, caption = self._both_letters()
        for index, figure in enumerate(self._figures):
            width = max([caption.width(figure.caption), *map(letter.width, figure.widest)])
            which = self._which(index)
            self._places[which] = max(self._places.get(which, 0), width)
        # What it asks doesn't shrink either: with fewer figures for a while,
        # the row would share its columns out again.
        self.reserved_width = max(self.reserved_width, self._asked())
        self.updateGeometry()

    def _which(self, index: int) -> str:
        """What its place is kept under: which figure it is, or its position."""
        figure = self._figures[index]
        return figure.kind or figure.caption or str(index)

    # -- letter and widths ------------------------------------------------------

    def _both_letters(self) -> tuple[Letter, Letter]:
        if self._letters is None:
            self._letters = (Letter(tabular(self.font())),
                             Letter(ui_font(theme.METRICS.small_pt)))
        return self._letters

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            # Measured again with the next figures, in the new letter.
            self._letters, self._widest = None, []

    def _gap(self) -> int:
        """Between two places: the three spaces of the line they read as."""
        return self._both_letters()[0].width("   ")

    def _in_columns(self) -> bool:
        return any(figure.caption for figure in self._figures)

    def _shown_places(self) -> list[int]:
        places = [self._places[self._which(index)] for index in range(len(self._figures))]
        return [max(places)] * len(places) if places and self._in_columns() else places

    def _asked(self) -> int:
        """All the places on a line."""
        places = self._shown_places()
        return sum(places) + self._gap() * max(0, len(places) - 1)

    def _rows(self, width: int) -> list[list[tuple[int, Figure]]]:
        """Each row's figures with where they start, at that width."""
        places, gap = self._shown_places(), self._gap()
        if self._in_columns():
            if self._asked() > width:
                return [[(0, figure)] for figure in self._figures]
            step = (width + gap) // len(places)
            return [[(index * step, figure) for index, figure in enumerate(self._figures)]]
        rows: list[list[tuple[int, Figure]]] = [[]]
        x = 0
        for place, figure in zip(places, self._figures):
            if rows[-1] and x + place > width:
                rows.append([])
                x = 0
            rows[-1].append((x, figure))
            x += place + gap
        return rows

    def _row_height(self) -> int:
        letter, caption = self._both_letters()
        return letter.height + (caption.height if self._in_columns() else 0)

    # -- geometry ----------------------------------------------------------------

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        if not self._figures:
            return super().heightForWidth(width)
        return len(self._rows(max(1, width))) * self._row_height()

    def sizeHint(self) -> QSize:  # noqa: N802
        if not self._figures:
            return super().sizeHint()
        return QSize(max(self.reserved_width, self._word()), self._row_height())

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        if not self._figures:
            return super().minimumSizeHint()
        return QSize(max(self._word(), *self._shown_places()), self._row_height())

    def _word(self) -> int:
        """A figure alone with no place of its own: «en reposo»."""
        if len(self._figures) > 1:
            return 0
        return self._both_letters()[0].width(self._figures[0].text)

    # -- paint -------------------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self._figures:
            super().paintEvent(event)
            return
        painter = QPainter(self)
        letter, caption = self._both_letters()
        ink, muted = self.palette().color(self.foregroundRole()), self._p.q("muted")
        height, gap = self._row_height(), self._gap()
        for number, row in enumerate(self._rows(self.width())):
            top = number * height
            free = 0
            for x, figure in row:
                # A word longer than its place, once («calculando…»): what
                # comes after waits for its end.
                x = max(x, free)
                free = x + letter.width(figure.text) + gap
                if figure.caption:
                    painter.setPen(muted)
                    caption.draw(painter, x, top + caption.height, figure.caption)
                painter.setPen(QColor(figure.colour) if figure.colour
                               else muted if figure.text == render.DASH else ink)
                letter.draw(painter, x, top + height, figure.text)
        painter.end()
