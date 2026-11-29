"""The processor test's picture as it is rendered, with a frame on the tile
each CPU has in hand and that CPU's number.

One widget paints it all over the shared memory the child writes into
(`cputest.Picture`): no copy of the picture, and no widget per tile. It
repaints only what changed: the tiles finished, and the frames that moved
or are fading. A frame stays a moment on the tile its CPU left and fades
out; a unit that came out wrong keeps a red frame. Before any test it shows
the finished scene, dimmed, with a line that invites to start.
"""

from __future__ import annotations

import time
from typing import Callable, Iterable, Mapping, Optional

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPen, QRegion
from PySide6.QtWidgets import QSizePolicy, QWidget

from . import theme
from .theme import Palette, ui_font

# What the picture is until a test says otherwise: the test's layout.
DEFAULT_SIZE = (1280, 720, 40)
# More finished tiles than this in one report and the whole picture is
# repainted: the first passes finish hundreds at once.
MANY_TILES = 64
# A frame stays this long on the tile its CPU left, and then fades out in
# this long, from a little less than whole and without the CPU's number:
# the number is where the CPU is now. A CPU leaves at most this many behind.
HOLD_S = 0.15
FADE_S = 0.45
TRAIL_OPACITY = 0.7
TRAIL = 3
# How often a fading frame is repainted.
FRAME_MS = 33
# How much of the picture's width the line before a test may take.
TEASER_WIDTH = 0.5
# When what is shown starts again, the picture it had fades out over the new
# one for this long.
CROSSFADE_S = 1.5


class RenderView(QWidget):

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None,
                 clock: Callable[[], float] = time.monotonic):
        """`clock`: seconds, for the frames that fade."""
        super().__init__(parent)
        self._p = palette
        self._clock = clock
        self._picture = None
        self._image: Optional[QImage] = None
        # What it showed before the picture started again, and when.
        self._before: Optional[QImage] = None
        self._before_at = 0.0
        self._width, self._height, self._tile = DEFAULT_SIZE
        # The tile each CPU has in hand.
        self.active: dict[int, int] = {}
        # The frames left behind, by CPU and tile, with when they were left.
        self.fading: dict[tuple[int, int], float] = {}
        # The tiles of the units that came out wrong, with their CPU.
        self.wrong: dict[int, int] = {}
        # The CPU whose frame stands out, if one does.
        self.highlighted: Optional[int] = None
        # Frames and captions, or the picture alone.
        self.overlays = True
        self._teaser: Optional[QImage] = None
        self._teaser_text = ""
        # Discreet words over the picture, at its top left and its bottom.
        self._captions: tuple[str, str] = ("", "")
        self._backdrop: Optional[QColor] = None
        self._font = ui_font(theme.METRICS.small_pt, QFont.Weight.DemiBold)
        self._timer = QTimer(self)
        self._timer.setInterval(FRAME_MS)
        self._timer.timeout.connect(self._fade)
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
        self.active, self.fading, self.wrong = {}, {}, {}
        self._before = None
        if picture is None:
            self._image = None
        else:
            self._width, self._height, self._tile = picture.width, picture.height, tile
            self._image = QImage(picture.memory, picture.width, picture.height,
                                 picture.width * 4, QImage.Format.Format_RGB32)
        self.updateGeometry()
        self.update()

    def crossfade(self) -> None:
        """The picture is starting again: what it shows now fades out over
        the new one for `CROSSFADE_S`. Out of sight, there is nothing to
        fade."""
        if self._image is None or self._picture.memory.closed or not self.isVisible():
            return
        self._before = self._image.copy()
        self._before_at = self._clock()
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def set_teaser(self, image: Optional[QImage], text: str) -> None:
        """What it shows while there is no picture: `image`, dimmed, and
        `text` over it."""
        self._teaser, self._teaser_text = image, text
        if self._image is None:
            self.update()

    def set_backdrop(self, colour: Optional[QColor]) -> None:
        """What fills around the picture; the surface's colour without one."""
        self._backdrop = colour
        self.update()

    def set_overlays(self, shown: bool) -> None:
        """Frames and captions, or the picture alone, to record it clean."""
        if shown != self.overlays:
            self.overlays = shown
            self.update()

    def set_captions(self, top: str, bottom: str) -> None:
        """Words over the picture, small, at its top left and along its
        bottom; empty for none. Only where they were and are is repainted:
        they change with every report."""
        if (top, bottom) == self._captions:
            return
        before = self._caption_boxes()
        self._captions = (top, bottom)
        region = QRegion()
        for box in (*before, *self._caption_boxes()):
            region += box.toAlignedRect().adjusted(-1, -1, 1, 1)
        # The frames' numbers get out of their way: those may move too.
        for cpu, tile in self.active.items():
            region += self._frame_box(cpu, tile).toAlignedRect()
        if not region.isEmpty():
            self.update(region)

    def highlight(self, cpu: Optional[int]) -> None:
        """Make `cpu`'s frame stand out, or none."""
        if cpu == self.highlighted:
            return
        region = QRegion()
        for which in (self.highlighted, cpu):
            if which is not None and which in self.active:
                region += self._frame_box(which, self.active[which]).toAlignedRect()
        self.highlighted = cpu
        if not region.isEmpty():
            self.update(region)

    def show_progress(self, finished: Iterable[int], active: Mapping[int, int],
                      wrong: Optional[Mapping[int, int]] = None) -> None:
        """Tiles finished since the last call, the tile each CPU is on now
        and the tiles that came out wrong so far. Repaints those, and the
        frames that moved."""
        wrong = wrong or {}
        finished = tuple(finished)
        before, self.active = self.active, dict(active)
        now = self._clock()
        region = QRegion()
        for cpu, tile in before.items():
            if self.active.get(cpu) != tile:
                self.fading[(cpu, tile)] = now
                region += self._drop_oldest(cpu)
        # A CPU back on a tile it just left has its frame whole again.
        for cpu, tile in self.active.items():
            self.fading.pop((cpu, tile), None)
        new_wrong = {tile: cpu for tile, cpu in wrong.items() if self.wrong.get(tile) != cpu}
        self.wrong.update(wrong)
        if self.fading and not self._timer.isActive() and self.isVisible():
            self._timer.start()
        if not self.isVisible():
            return
        if len(finished) > MANY_TILES:
            self.update()
            return
        for tile in finished:
            region += self._tile_box(tile).toAlignedRect()
        for cpu, tile in (*before.items(), *self.active.items()):
            region += self._frame_box(cpu, tile).toAlignedRect()
        for tile, cpu in new_wrong.items():
            region += self._frame_box(cpu, tile).toAlignedRect()
        if not region.isEmpty():
            self.update(region)

    # -- fading ----------------------------------------------------------------

    def _drop_oldest(self, cpu: int) -> QRegion:
        """Forget what `cpu` left beyond the last `TRAIL`; where they were."""
        left = sorted((at, tile) for (owner, tile), at in self.fading.items() if owner == cpu)
        region = QRegion()
        for _at, tile in left[:-TRAIL]:
            del self.fading[(cpu, tile)]
            region += self._frame_box(cpu, tile).toAlignedRect()
        return region

    def _opacity(self, left_at: float, now: float) -> float:
        gone = now - left_at - HOLD_S
        whole = 1.0 if gone <= 0 else max(0.0, 1.0 - gone / FADE_S)
        return TRAIL_OPACITY * whole

    def _before_opacity(self, now: float) -> float:
        """How much of what it showed before is still over the new picture."""
        return max(0.0, 1.0 - (now - self._before_at) / CROSSFADE_S)

    def _fade(self) -> None:
        now = self._clock()
        region = QRegion()
        for (cpu, tile), left_at in list(self.fading.items()):
            region += self._frame_box(cpu, tile).toAlignedRect()
            if self._opacity(left_at, now) <= 0.0:
                del self.fading[(cpu, tile)]
        if self._before is not None:
            region += self._target().toAlignedRect()
            if self._before_opacity(now) <= 0.0:
                self._before = None
        if (not self.fading and self._before is None) or not self.isVisible():
            self._timer.stop()
        if not region.isEmpty():
            self.update(region)

    def hideEvent(self, event) -> None:  # noqa: N802
        self._timer.stop()
        # Hidden, the fade has no one to show it to.
        self._before = None
        super().hideEvent(event)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self.fading:
            self._timer.start()

    # -- size ----------------------------------------------------------------

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return round(width * self._height / self._width)

    def widthForHeight(self, height: int) -> int:  # noqa: N802
        return round(height * self._width / self._height)

    def sizeHint(self) -> QSize:  # noqa: N802
        # As wide as some eighty letters: it takes what it is given.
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
        """The CPU's number, in the middle of its tile. Under a caption, at
        the other end of the tile; and if that is under it too, nowhere (an
        empty box): never a number under the words."""
        metrics = QFontMetrics(self._font)
        pad = metrics.averageCharWidth() // 2
        width = metrics.horizontalAdvance(str(cpu)) + 2 * pad
        height = metrics.height()
        tile_box = self._tile_box(tile)
        middle = tile_box.center()
        box = QRectF(middle.x() - width / 2, middle.y() - height / 2, width, height)
        captions = [caption for caption in self._caption_boxes() if not caption.isEmpty()]
        for caption, at_top in zip(self._caption_boxes(), (True, False)):
            if not caption.isEmpty() and box.intersects(caption):
                if at_top:
                    box.moveBottom(tile_box.bottom() - 2)
                else:
                    box.moveTop(tile_box.top() + 2)
        if any(box.intersects(caption) for caption in captions):
            return QRectF()
        return box

    def _frame_box(self, cpu: int, tile: int) -> QRectF:
        line = self._line_width()
        box = self._tile_box(tile).adjusted(-line, -line, line, line)
        return box.united(self._label_box(cpu, tile))

    def _caption_boxes(self) -> list[QRectF]:
        """Where each caption's plate goes: the top one at the picture's top
        left, the bottom one in the middle of its bottom."""
        metrics = QFontMetrics(self._font)
        pad = metrics.averageCharWidth()
        target = self._target()
        boxes = []
        for text, at_top in zip(self._captions, (True, False)):
            if not text or not self.overlays:
                boxes.append(QRectF())
                continue
            width = min(target.width() - 2 * pad, metrics.horizontalAdvance(text) + 2 * pad)
            height = metrics.height() + pad
            y = target.top() + pad if at_top else target.bottom() - pad - height
            x = target.left() + pad if at_top else target.center().x() - width / 2
            boxes.append(QRectF(x, y, width, height))
        return boxes

    # -- painting --------------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), self._backdrop or self._p.q("surface_alt"))
        # The image is over the picture's memory: once that is unmapped,
        # reading it would bring the window down.
        if self._image is not None and not self._picture.memory.closed:
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            target = self._target()
            painter.drawImage(target, self._image)
            if self._before is not None:
                painter.setOpacity(self._before_opacity(self._clock()))
                painter.drawImage(target, self._before)
                painter.setOpacity(1.0)
            if self.overlays:
                # The frames of the tiles at its edges stay on the picture.
                painter.save()
                painter.setClipRect(target, Qt.ClipOperation.IntersectClip)
                self._paint_frames(painter)
                painter.restore()
        elif self._teaser is not None:
            self._paint_teaser(painter)
        if self.overlays:
            self._paint_captions(painter)
        painter.end()

    def _paint_frames(self, painter: QPainter) -> None:
        now = self._clock()
        accent = self._p.q("accent")
        for (cpu, tile), left_at in self.fading.items():
            opacity = self._opacity(left_at, now)
            if opacity > 0 and tile not in self.wrong:
                self._paint_frame(painter, cpu, tile, accent, opacity, number=False)
        for cpu, tile in self.active.items():
            if tile in self.wrong:
                continue
            if cpu == self.highlighted:
                painter.fillRect(self._tile_box(tile), self._p.q("accent", 0.35))
            self._paint_frame(painter, cpu, tile, accent, 1.0)
        for tile, cpu in self.wrong.items():
            self._paint_frame(painter, cpu, tile, self._p.q("crit"), 1.0)

    def _paint_frame(self, painter: QPainter, cpu: int, tile: int, colour: QColor,
                     opacity: float, number: bool = True) -> None:
        """Four corners on the tile, and the CPU's number."""
        painter.setOpacity(opacity)
        box = self._tile_box(tile)
        arm = min(box.width(), box.height()) / 3
        width = self._line_width() * (2 if cpu == self.highlighted and number else 1)
        painter.setPen(QPen(colour, width, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
        for x, y, dx, dy in ((box.left(), box.top(), 1, 1), (box.right(), box.top(), -1, 1),
                             (box.left(), box.bottom(), 1, -1),
                             (box.right(), box.bottom(), -1, -1)):
            corner = QPointF(x, y)
            painter.drawLine(corner, QPointF(x + dx * arm, y))
            painter.drawLine(corner, QPointF(x, y + dy * arm))
        label = self._label_box(cpu, tile)
        if not number or label.isEmpty():
            painter.setOpacity(1.0)
            return
        painter.fillRect(label, self._p.q("surface", 0.8))
        painter.setFont(self._font)
        painter.setPen(colour)
        painter.drawText(label, Qt.AlignmentFlag.AlignCenter, str(cpu))
        painter.setOpacity(1.0)

    def _paint_teaser(self, painter: QPainter) -> None:
        """The finished scene, dimmed, and the line over it."""
        target = self._target()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(target, self._teaser)
        painter.fillRect(target, theme.PICTURE_SCRIM)
        if not self._teaser_text:
            return
        # On a plate, in the middle: over the scene itself the words crossed
        # the S and read badly.
        font = ui_font(theme.METRICS.base_pt, QFont.Weight.DemiBold)
        painter.setFont(font)
        metrics = QFontMetrics(font)
        pad = metrics.height()
        flags = int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap)
        widest = max(1, round(min(target.width() * TEASER_WIDTH, target.width() - 4 * pad)))
        words = metrics.boundingRect(0, 0, widest, 10_000, flags, self._teaser_text)
        plate = QRectF(0, 0, words.width() + 1.5 * pad, words.height() + pad)
        plate.moveCenter(target.center())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme.PICTURE_PLATE)
        painter.drawRoundedRect(plate, pad / 2, pad / 2)
        painter.setPen(theme.PICTURE_WORDS)
        painter.drawText(plate, flags, self._teaser_text)

    def _paint_captions(self, painter: QPainter) -> None:
        if not any(self._captions):
            return
        painter.setFont(self._font)
        metrics = QFontMetrics(self._font)
        pad = metrics.averageCharWidth()
        for text, plate in zip(self._captions, self._caption_boxes()):
            if not text or plate.isEmpty():
                continue
            height = plate.height()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(theme.PICTURE_PLATE)
            painter.drawRoundedRect(plate, height / 2, height / 2)
            painter.setPen(theme.PICTURE_WORDS)
            painter.drawText(plate, int(Qt.AlignmentFlag.AlignCenter),
                             metrics.elidedText(text, Qt.TextElideMode.ElideRight,
                                                round(plate.width() - pad)))
