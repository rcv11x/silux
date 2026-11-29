"""The processor test's picture as it is rendered, with a frame on the tile
each CPU has in hand and that CPU's number.

One widget paints it all over the shared memory the child writes into
(`cputest.Picture`): no copy of the picture, and no widget per tile. It
repaints only the tiles that changed.
"""

from __future__ import annotations

from typing import Iterable, Mapping, Optional

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QFont, QFontMetrics, QImage, QPainter, QPen, QRegion
from PySide6.QtWidgets import QSizePolicy, QWidget

from . import theme
from .theme import Palette, ui_font

# What the picture is until a test says otherwise: the test's layout.
DEFAULT_SIZE = (1280, 720, 40)
# More finished tiles than this in one report and the whole picture is
# repainted: the first passes finish hundreds at once.
MANY_TILES = 64


class RenderView(QWidget):

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._p = palette
        self._picture = None
        self._image: Optional[QImage] = None
        self._width, self._height, self._tile = DEFAULT_SIZE
        # The tile each CPU has in hand.
        self.active: dict[int, int] = {}
        self._font = ui_font(theme.METRICS.small_pt, QFont.Weight.DemiBold)
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)

    # -- what it shows ---------------------------------------------------------

    def set_picture(self, picture, tile: int) -> None:
        """Show `picture` (a `cputest.Picture`, or None), cut into tiles of
        `tile` pixels. The image is over the picture's memory: what the
        child paints is there at the next repaint."""
        self._picture = picture
        self.active = {}
        if picture is None:
            self._image = None
        else:
            self._width, self._height, self._tile = picture.width, picture.height, tile
            self._image = QImage(picture.memory, picture.width, picture.height,
                                 picture.width * 4, QImage.Format.Format_RGB32)
        self.updateGeometry()
        self.update()

    def show_progress(self, finished: Iterable[int], active: Mapping[int, int]) -> None:
        """Tiles finished since the last call, and the tile each CPU is on
        now. Repaints those, and the frames that moved."""
        finished = tuple(finished)
        before, self.active = self.active, dict(active)
        if not self.isVisible():
            return
        if len(finished) > MANY_TILES:
            self.update()
            return
        region = QRegion()
        for tile in finished:
            region += self._tile_box(tile).toAlignedRect()
        for cpu, tile in (*before.items(), *self.active.items()):
            region += self._frame_box(cpu, tile).toAlignedRect()
        if not region.isEmpty():
            self.update(region)

    # -- size ----------------------------------------------------------------

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return round(width * self._height / self._width)

    def sizeHint(self) -> QSize:  # noqa: N802
        # As wide as some eighty letters: it takes what the card gives it.
        width = QFontMetrics(self.font()).averageCharWidth() * 80
        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        width = QFontMetrics(self.font()).averageCharWidth() * 16
        return QSize(width, self.heightForWidth(width))

    # -- where things are ----------------------------------------------------

    def _target(self) -> QRectF:
        """Where the picture goes: as big as fits, in the middle."""
        scale = min(self.width() / self._width, self.height() / self._height)
        width, height = self._width * scale, self._height * scale
        return QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)

    def _tile_box(self, tile: int) -> QRectF:
        target = self._target()
        scale = target.width() / self._width
        columns = -(-self._width // self._tile)
        left, top = (tile % columns) * self._tile, (tile // columns) * self._tile
        width = min(self._tile, self._width - left)
        height = min(self._tile, self._height - top)
        return QRectF(target.left() + left * scale, target.top() + top * scale,
                      width * scale, height * scale)

    def _line_width(self) -> int:
        return max(2, QFontMetrics(self._font).lineWidth() * 2)

    def _label_box(self, cpu: int, tile: int) -> QRectF:
        """The CPU's number, in the middle of its tile."""
        metrics = QFontMetrics(self._font)
        pad = metrics.averageCharWidth() // 2
        width = metrics.horizontalAdvance(str(cpu)) + 2 * pad
        height = metrics.height()
        middle = self._tile_box(tile).center()
        return QRectF(middle.x() - width / 2, middle.y() - height / 2, width, height)

    def _frame_box(self, cpu: int, tile: int) -> QRectF:
        line = self._line_width()
        box = self._tile_box(tile).adjusted(-line, -line, line, line)
        return box.united(self._label_box(cpu, tile))

    # -- painting --------------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), self._p.q("surface_alt"))
        # The image is over the picture's memory: once that is unmapped,
        # reading it would bring the window down.
        if self._image is not None and not self._picture.memory.closed:
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawImage(self._target(), self._image)
            for cpu, tile in self.active.items():
                self._paint_frame(painter, cpu, tile)
        painter.end()

    def _paint_frame(self, painter: QPainter, cpu: int, tile: int) -> None:
        """Four corners in the accent on the tile, and the CPU's number."""
        box = self._tile_box(tile)
        arm = min(box.width(), box.height()) / 3
        accent = self._p.q("accent")
        painter.setPen(QPen(accent, self._line_width(), Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
        for x, y, dx, dy in ((box.left(), box.top(), 1, 1), (box.right(), box.top(), -1, 1),
                             (box.left(), box.bottom(), 1, -1),
                             (box.right(), box.bottom(), -1, -1)):
            corner = QPointF(x, y)
            painter.drawLine(corner, QPointF(x + dx * arm, y))
            painter.drawLine(corner, QPointF(x, y + dy * arm))
        label = self._label_box(cpu, tile)
        painter.fillRect(label, self._p.q("surface", 0.8))
        painter.setFont(self._font)
        painter.setPen(accent)
        painter.drawText(label, Qt.AlignmentFlag.AlignCenter, str(cpu))
