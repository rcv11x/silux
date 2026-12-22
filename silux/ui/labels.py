"""The label every text of the window is in."""

from __future__ import annotations

import functools
from typing import Optional

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFont, QRawFont
from PySide6.QtWidgets import QFrame, QLabel, QWidget

from .. import render

# Characters of no width that a line isn't broken at: the word joiner, the
# old no-break space of no width and the joiner of emoji.
JOINERS = ("\u2060", "\ufeff", "\u200d")


@functools.lru_cache(maxsize=32)
def _joiner(family: str) -> str:
    """The first of `JOINERS` the letter itself has, or nothing.

    One it lacks comes from another font, whose line is taller: with GNOME's
    (Adwaita Sans has no U+2060) «2.9 kB/s» sat lower than the «4.1 GB»
    beside it. Cantarell has none of them, and there a line may still break
    after the slash.
    """
    raw = QRawFont.fromFont(QFont(family))
    return next((c for c in JOINERS if raw.supportsCharacter(ord(c))), "")


def painted(text: str, font: QFont) -> str:
    """`text` as it is painted in `font`: each figure held to its unit
    (`render.keep_units`)."""
    return render.keep_units(text, _joiner(font.family()))


class Label(QLabel):
    """A `QLabel` that never leaves a figure on one line and its unit on the
    next.

    What it paints isn't quite what it was given, so `text()` gives back the
    latter: the report, copying and whoever compares it see a plain space.
    Whoever works out its lines on their own needs `painted_text()`, or
    `painted` for a text it isn't showing.
    """

    def __init__(self, text: str = "", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._given = ""
        if text:
            self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802
        self.set_painted(text, painted(text, self.font()))

    def set_painted(self, text: str, shown: str) -> None:
        """`text` is what it says; `shown`, how that is put on screen."""
        self._given = text
        super().setText(shown)

    def text(self) -> str:
        # A picture or `clear()` takes the text away without passing here.
        return self._given if super().text() else ""

    def painted_text(self) -> str:
        return super().text()

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        # What joins a unit depends on the letter, and only its slash needs it.
        if event.type() == QEvent.Type.FontChange and "/" in self.text():
            self.setText(self._given)

    def focusNextPrevChild(self, forward: bool) -> bool:  # noqa: N802
        """Shift+Tab leaves the label from a link that is its first text: Qt
        looks for the one before from there, finds the same and never leaves."""
        if not forward and self.hasSelectedText() and self.selectionStart() == 0:
            return QFrame.focusNextPrevChild(self, False)
        return super().focusNextPrevChild(forward)

    def focusInEvent(self, event) -> None:  # noqa: N802
        """With links the keyboard reaches, Tab goes straight to the first
        one: Qt first stops at the label with none marked, and Enter there
        does nothing."""
        super().focusInEvent(event)
        forward = event.reason() == Qt.FocusReason.TabFocusReason
        if (self.textInteractionFlags() & Qt.TextInteractionFlag.LinksAccessibleByKeyboard
                and (forward or event.reason() == Qt.FocusReason.BacktabFocusReason)
                and "<a " in self._given):
            self.focusNextPrevChild(forward)
