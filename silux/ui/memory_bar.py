"""How much of a graphics card's video memory is taken, beside its figures on
Home: the name Graphics gives it, a bar and both figures.

Painted by hand in one widget, and only again when what it says has changed.
Its card places it in the room its figures leave (`home._TarjetaResumen`) and
no layout counts it: with a datum missing, or no room, the card is as tall
and as wide as it was.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import QWidget

from .. import render
from ..i18n import _
from . import theme
from .theme import Palette, ui_font


class MemoryBar(QWidget):
    """Only with both figures read from the driver: an integrated Intel has
    no memory of its own, and an Arc's driver doesn't say how much is in use.
    An integrated AMD's is the RAM kept for it, and its tooltip says so."""

    BAR = 8
    # Between the bar and each line of text, where the height allows it.
    AIR = 6

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._p = palette
        self._share = 0.0
        self._figure = ""
        self._total = 0
        self._widest = 0
        self._drawn: Optional[tuple] = None
        self.hide()

    @staticmethod
    def _font() -> QFont:
        return ui_font(theme.METRICS.small_pt)

    @staticmethod
    def _line(used: str, total_bytes: int) -> str:
        return _("gpu.vram.of").format(usado=used, total=render.size(total_bytes))

    def set_gpu(self, gpu) -> None:
        """The card's `Gpu`, or None."""
        memory = gpu.memory if gpu is not None else None
        if memory is None or not memory.total_bytes or memory.used_bytes is None:
            self._figure = ""
            return
        self._share = max(0.0, min(1.0, memory.used_bytes / memory.total_bytes))
        self._figure = self._line(render.size(memory.used_bytes), memory.total_bytes)
        if memory.total_bytes != self._total:
            self._total = memory.total_bytes
            advance = QFontMetrics(self._font()).horizontalAdvance
            # The widest it can say: a digit more mustn't take the bar away
            # from a narrow card.
            self._widest = max(map(advance, [_("gpu.now.vram"), *(
                self._line(used, self._total)
                for used in render.possible_texts(render.size, self._total))]))
        tip = _("home.vram.integrated.tip") if gpu.integrated else render.vram_tip(gpu) or ""
        if self.toolTip() != tip:
            self.setToolTip(tip)
        self._refresh()

    def has_data(self) -> bool:
        return bool(self._figure)

    def whole_height(self) -> int:
        """The one it takes with all its air."""
        return 2 * QFontMetrics(self._font()).height() + self.BAR + 2 * self.AIR

    def fits(self, width: int, height: int) -> bool:
        line = QFontMetrics(self._font()).height()
        return width >= self._widest and height >= 2 * line + self.BAR

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refresh()

    def _refresh(self) -> None:
        drawn = (self._figure, round(self._share * self.width() * self.devicePixelRatioF()),
                 self.width(), self.height())
        if drawn != self._drawn:
            self._drawn = drawn
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self._figure:
            return
        painter = QPainter(self)
        painter.setFont(self._font())
        line = painter.fontMetrics().height()
        width, height = self.width(), self.height()
        # Its name over the bar and the figures under it, the three as one
        # block in the middle of the height there is.
        air = min(self.AIR, (height - 2 * line - self.BAR) / 2)
        top = (height - 2 * line - self.BAR - 2 * air) / 2
        painter.setPen(self._p.q("muted"))
        painter.drawText(QRectF(0, top, width, line), int(Qt.AlignmentFlag.AlignLeft),
                         _("gpu.now.vram"))
        bar = QRectF(0, top + line + air, width, self.BAR)
        painter.setPen(self._p.q("ink_dim"))
        painter.drawText(QRectF(0, bar.bottom() + air, width, line),
                         int(Qt.AlignmentFlag.AlignLeft), self._figure)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._p.q("track"))
        painter.drawRoundedRect(bar, self.BAR / 2, self.BAR / 2)
        painter.setBrush(self._p.q("accent"))
        painter.setClipRect(QRectF(0, bar.top(), width * self._share, self.BAR))
        painter.drawRoundedRect(bar, self.BAR / 2, self.BAR / 2)
        painter.end()
