"""The label every text of the window is in."""

from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import QLabel, QWidget

from .. import render


class Label(QLabel):
    """A `QLabel` that never leaves a figure on one line and its unit on the
    next (`render.keep_units`).

    What it paints isn't quite what it was given, so `text()` gives back the
    latter: the report, copying and whoever compares it see a plain space.
    Whoever works out its lines on their own needs `painted_text()`.
    """

    def __init__(self, text: str = "", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._given = ""
        if text:
            self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802
        self.set_painted(text, render.keep_units(text))

    def set_painted(self, text: str, painted: str) -> None:
        """`text` is what it says; `painted`, how that is put on screen."""
        self._given = text
        super().setText(painted)

    def text(self) -> str:
        # A picture or `clear()` takes the text away without passing here.
        return self._given if super().text() else ""

    def painted_text(self) -> str:
        return super().text()
