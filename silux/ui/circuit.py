"""The circuit traces at the right of Home's header.

A drawing of Silux's own (`assets/home-circuit.svg`), in the theme's grey and
its accent. It is decoration, and gives way to everything: it goes only in the
room the header's text and buttons leave free, whole or not at all, and is
laid by hand over the header, so nothing moves when it comes or goes. It says
nothing: no text, no focus, no clicks, and nothing of it in the report, which
walks the layouts.

It is drawn once for each size, theme and screen scale and kept as an image;
a reading that changes no text of the header doesn't touch it.
"""

from __future__ import annotations

import functools
import re

from PySide6.QtCore import QBuffer, QByteArray, QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QFontMetrics, QImage, QImageReader, QPainter
from PySide6.QtWidgets import QLabel, QWidget

from .icons import ASSETS
from .theme import Palette, ui_font

DRAWING = "home-circuit.svg"
# The colours the file is drawn in, for the theme's grey and its accent.
DRAWN_GREY, DRAWN_ACCENT = "#8792A2", "#F2994A"
# How strong the traces are: the share of their colours' own opacity.
STRENGTH = 0.30
# The drawing's own size, and how tall it is in lines of the page's letter.
SHAPE = QSize(400, 100)
LINES = 4.3
# The least room it keeps from any text, and from a button, in lines.
FROM_TEXT, FROM_BUTTON = 1.5, 0.5


@functools.lru_cache(maxsize=4)
def _drawn(width: int, height: int, grey: str, accent: str) -> QImage:
    """The traces at this many pixels of the screen, in these colours. An
    image and not a `QPixmap`, which can't outlive the application."""
    try:
        svg = (ASSETS / DRAWING).read_text(encoding="utf-8")
    except OSError:
        return QImage()
    svg = svg.replace(DRAWN_GREY, grey).replace(DRAWN_ACCENT, accent)
    buffer = QBuffer()
    buffer.setData(QByteArray(svg.encode()))
    buffer.open(QBuffer.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer, b"svg")
    reader.setScaledSize(QSize(width, height))
    # Null without the SVG plugin: then there are no traces.
    return reader.read()


def _says_up_to(label: QLabel) -> int:
    """Where the longest line of `label` ends, in the label's own pixels: its
    whole width when it wraps. Every digit counts as a nought, so a clock
    that moves on doesn't move the edge."""
    text = label.text()
    if not text:
        return label.width()
    wide = label.fontMetrics().size(0, re.sub(r"\d", "0", text)).width()
    frame = label.width() - label.contentsRect().width()
    return min(label.width(), wide + frame + 2 * label.margin() + max(0, label.indent()))


def free_room(host: QWidget, from_text: int, from_button: int) -> QRect:
    """The room at the right of `host` with nothing in it: from the end of
    its longest line to its edge, under any button and over any label of rich
    text. Empty if none.

    Over that one and not beside it: Qt repaints such a label, all its width,
    each time the page is laid out, and what is over it with it."""
    left = top = 0
    bottom = host.height()
    for widget in host.findChildren(QWidget):
        if isinstance(widget, CircuitTraces) or not widget.isVisibleTo(host):
            continue
        corner = widget.mapTo(host, QPoint(0, 0))
        if isinstance(widget, QLabel):
            if widget.textFormat() == Qt.TextFormat.RichText:
                bottom = min(bottom, corner.y())
            else:
                left = max(left, corner.x() + _says_up_to(widget) + from_text)
        elif not widget.findChildren(QWidget):
            top = max(top, corner.y() + widget.height() + from_button)
    return QRect(left, top, max(0, host.width() - left), max(0, bottom - top))


class CircuitTraces(QWidget):
    """The traces, in the free room of `host`, a page's header."""

    def __init__(self, host: QWidget, palette: Palette):
        super().__init__(host)
        self._p = palette
        self._line = QFontMetrics(ui_font()).height()
        height = round(self._line * LINES)
        self.resize(round(height * SHAPE.width() / SHAPE.height()), height)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.hide()
        host.installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        # A text that changes asks its header to be laid out again, and the
        # layout has already done it when this sees the event.
        if event.type() in (QEvent.Type.Resize, QEvent.Type.LayoutRequest, QEvent.Type.Show):
            self._settle()
        return super().eventFilter(watched, event)

    def _settle(self) -> None:
        """Against the right edge, under the button; out of sight where there
        isn't room for all of it."""
        room = free_room(self.parentWidget(), round(self._line * FROM_TEXT),
                         round(self._line * FROM_BUTTON))
        fits = room.width() >= self.width() and room.height() >= self.height()
        if fits:
            self.move(room.right() + 1 - self.width(), room.top())
        if fits == self.isHidden():
            self.setVisible(fits)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        # At the screen's own pixels and set on one of them, so a desktop
        # scaled to 125 % or 150 % doesn't blur it (`icons.paint_kind`).
        to_screen = painter.deviceTransform()
        scale = to_screen.m11() or 1.0
        image = _drawn(round(self.width() * scale), round(self.height() * scale),
                       self._p.muted, self._p.accent)
        if not image.isNull():
            corner = to_screen.map(QPointF(0, 0))
            from_screen, _invertible = to_screen.inverted()
            painter.setOpacity(STRENGTH)
            painter.drawImage(from_screen.mapRect(QRectF(
                round(corner.x()), round(corner.y()), image.width(), image.height())),
                image, QRectF(image.rect()))
        painter.end()
