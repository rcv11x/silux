"""The processor test's picture as it is rendered, with a frame on the tile
each CPU has in hand and that CPU's number.

One widget paints it all from the shared memory the child writes into
(`cputest.Picture`), and no widget per tile. It keeps a copy already scaled
to its size and scales into it only the tiles finished since, so a repaint
is a plain copy. What changed is gathered and repainted at most every
`PAINT_MS`, and only where it changed; the frames that fade, with the rest.
Out of sight it paints and scales nothing, and takes
the whole picture again when it is seen. A frame stays a moment on the tile
its CPU left and fades out; a unit that came out wrong keeps a red frame.
Before any test it shows the finished scene, dimmed, with a line that
invites to start.
"""

from __future__ import annotations

import functools
import random
import time
from typing import Callable, Iterable, Mapping, Optional

from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QPainter,
    QPen,
    QRegion,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from . import theme
from .theme import Palette, ui_font

# What the picture is until a test says otherwise: the test's layout.
DEFAULT_SIZE = (1280, 720, 40)
# More tiles than this to scale again and the whole picture is scaled in one
# go: the first passes finish hundreds at once.
MANY_TILES = 64
# The picture is repainted at most this often: the tiles finished since,
# the frames that moved and the captions, together. The child reports some
# fifteen times a second; repainting each one cost tens of percent of a core.
PAINT_MS = 200
# A frame stays this long on the tile its CPU left, and then fades out in
# this long, from a little less than whole and without the CPU's number:
# the number is where the CPU is now. A CPU leaves at most this many behind.
HOLD_S = 0.15
FADE_S = 0.45
TRAIL_OPACITY = 0.7
TRAIL = 3
# How many frames' boxes are kept before starting again.
FRAMES_KEPT = 4096
# How much of the picture's width the line before a test may take.
TEASER_WIDTH = 0.5
# When what is shown starts again, the picture it had fades out over the new
# one for this long.
CROSSFADE_S = 1.5
# The grain where no tile has arrived yet: a square of it, repeated.
GRAIN_SIDE = 128


@functools.cache
def grain() -> QImage:
    """Dark grey grain, as a render looks before its first pass: mostly dark
    dots and a few bright ones. The same every time; made once."""
    dots = random.Random(GRAIN_SIDE)
    pixels = bytearray()
    for _pixel in range(GRAIN_SIDE * GRAIN_SIDE):
        level = dots.randrange(70, 140) if dots.random() < 0.04 else dots.randrange(6, 30)
        pixels += bytes((level, level, level, 255))
    return QImage(bytes(pixels), GRAIN_SIDE, GRAIN_SIDE, GRAIN_SIDE * 4,
                  QImage.Format.Format_RGB32).copy()


def on_screen(widget: QWidget) -> bool:
    """Whether `widget` can be seen: shown, and its window not minimised,
    which Qt still counts as visible."""
    return widget.isVisible() and not widget.window().isMinimized()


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
        self._metrics = QFontMetrics(self._font)
        # The caption boxes, worked out once for each size and words.
        self._boxes_for: Optional[tuple] = None
        self._boxes: list[QRectF] = []
        # Each tile's box, and each CPU's number and frame on a tile, worked
        # out once for each size and captions: every report and repaint asks
        # for them, hundreds of times a second.
        self._geometry_for: Optional[tuple] = None
        self._tile_boxes: dict[int, QRectF] = {}
        self._frames: dict[tuple[int, int], tuple[QRectF, QRect]] = {}
        # The picture scaled to where it goes, and what of it is out of date:
        # some tiles, or all of it.
        self._scaled: Optional[QImage] = None
        self._stale_tiles: set[int] = set()
        self._stale_all = True
        # The tiles finished since the picture started, or started again:
        # the rest are still black in its memory, and show grain. None when
        # it is all there.
        self.arrived: Optional[set[int]] = None
        # Reports came while it couldn't be seen.
        self._missed = False
        # What to repaint at the next flush, and when the last one was.
        self._dirty = QRegion()
        self._flushed_at: Optional[float] = None
        self._flusher = QTimer(self)
        self._flusher.setSingleShot(True)
        self._flusher.timeout.connect(self.flush)
        # The fades move on with the rest of what is repainted, not on a
        # beat of their own: each repaint costs the same however little it
        # covers.
        self._timer = QTimer(self)
        self._timer.setInterval(PAINT_MS)
        self._timer.timeout.connect(self._fade)
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)

    # -- what it shows ---------------------------------------------------------

    def set_picture(self, picture, tile: int, arrived: Optional[Iterable[int]] = None) -> None:
        """Show `picture` (a `cputest.Picture`, or None), cut into tiles of
        `tile` pixels. The image is over the picture's memory: what the
        child paints is there at the next repaint. `arrived`: the tiles it
        already has, the rest grain; None for all of them."""
        self._picture = picture
        self.active, self.fading, self.wrong = {}, {}, {}
        self.arrived = set(arrived) if arrived is not None else None
        self._before = None
        self._scaled = None
        self._stale_all = True
        self._stale_tiles.clear()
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
        if self._image is None or self._picture.memory.closed:
            return
        seen = on_screen(self)
        if seen:
            self._before = self._scaled_picture().copy()
        # The child starts every tile again, from black: all of it is read
        # at the next repaint.
        if self.arrived is not None:
            self.arrived = set()
        self._stale_all = True
        if not seen:
            return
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
        bottom; empty for none. Only where they were and are is repainted,
        at the next flush: they change with every report."""
        if (top, bottom) == self._captions:
            return
        before = self._caption_boxes()
        self._captions = (top, bottom)
        region = QRegion()
        for box in (*before, *self._caption_boxes()):
            region += box.toAlignedRect().adjusted(-1, -1, 1, 1)
        # The frames' numbers get out of their way: those may move too.
        for cpu, tile in self.active.items():
            region += self._frame_box(cpu, tile)
        self._queue(region)

    def highlight(self, cpu: Optional[int]) -> None:
        """Make `cpu`'s frame stand out, or none."""
        if cpu == self.highlighted:
            return
        region = QRegion()
        for which in (self.highlighted, cpu):
            if which is not None and which in self.active:
                region += self._frame_box(which, self.active[which])
        self.highlighted = cpu
        if not region.isEmpty():
            self.update(region)

    def show_progress(self, finished: Iterable[int], active: Mapping[int, int],
                      wrong: Optional[Mapping[int, int]] = None) -> None:
        """Tiles finished since the last call, the tile each CPU is on now
        and the tiles that came out wrong so far. Those and the frames that
        moved are repainted at the next flush."""
        wrong = wrong or {}
        finished = tuple(finished)
        if self.arrived is not None:
            self.arrived.update(finished)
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
        # Out of sight nothing is scaled nor painted: all of it is read again
        # when it is seen.
        if not on_screen(self):
            self._missed = True
            return
        if self.fading and not self._timer.isActive():
            self._timer.start()
        self._stale_tiles.update(finished)
        if self._missed:
            self._missed = False
            self._stale_all = True
        if self._stale_all or len(self._stale_tiles) > MANY_TILES:
            region += self._target().toAlignedRect()
        else:
            for tile in finished:
                region += self._tile_box(tile).toAlignedRect()
        for cpu, tile in (*before.items(), *self.active.items()):
            region += self._frame_box(cpu, tile)
        for tile, cpu in new_wrong.items():
            region += self._frame_box(cpu, tile)
        self._queue(region)

    # -- repainting --------------------------------------------------------------

    def _queue(self, region: QRegion) -> None:
        """Repaint `region` at the next flush: right away if the last was
        `PAINT_MS` ago, or when that time is up."""
        if region.isEmpty() or not on_screen(self):
            return
        self._dirty += region
        if self._flusher.isActive():
            return
        wait = 0.0
        if self._flushed_at is not None:
            wait = PAINT_MS - (self._clock() - self._flushed_at) * 1000
        self._flusher.start(max(0, round(wait)))

    def flush(self) -> None:
        """Repaint what was gathered since the last flush."""
        self._flusher.stop()
        self._flushed_at = self._clock()
        region, self._dirty = self._dirty, QRegion()
        if not region.isEmpty() and on_screen(self):
            self.update(region)

    def _scaled_picture(self) -> QImage:
        """The picture at the size it is shown, up to date: the tiles
        finished since the last time, scaled into it, or all of it."""
        target = self._target()
        ratio = self.devicePixelRatioF()
        size = QSize(max(1, round(target.width() * ratio)), max(1, round(target.height() * ratio)))
        if (self._scaled is None or self._scaled.size() != size or self._stale_all
                or len(self._stale_tiles) > MANY_TILES):
            self._scaled = self._image.scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio,
                                              Qt.TransformationMode.SmoothTransformation)
            self._stale_all = False
            self._stale_tiles.clear()
            self._grain_where_missing(self._scaled)
            return self._scaled
        if not self._stale_tiles:
            return self._scaled
        sx, sy = size.width() / self._width, size.height() / self._height
        whole = QRect(0, 0, self._width, self._height)
        painter = QPainter(self._scaled)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        for tile in self._stale_tiles:
            own = self._tile_pixels(tile)
            # A pixel of the neighbours around it, so the smoothing at its
            # edge matches the rest; only its own square is written.
            source = own.adjusted(-1, -1, 1, 1).intersected(whole)
            painter.setClipRect(QRectF(own.x() * sx, own.y() * sy, own.width() * sx,
                                       own.height() * sy).toAlignedRect())
            painter.drawImage(QRectF(source.x() * sx, source.y() * sy, source.width() * sx,
                                     source.height() * sy), self._image, QRectF(source))
        painter.end()
        self._stale_tiles.clear()
        return self._scaled

    def _grain_where_missing(self, scaled: QImage) -> None:
        """Grain over the tiles that haven't arrived, in one go: only when
        the whole picture is scaled again, never at each repaint. A tile
        that arrives is scaled over it from the picture."""
        if self.arrived is None:
            return
        tiles = (-(-self._width // self._tile)) * (-(-self._height // self._tile))
        if len(self.arrived) >= tiles:
            return
        sx, sy = scaled.width() / self._width, scaled.height() / self._height
        missing = QRegion()
        for tile in range(tiles):
            if tile not in self.arrived:
                own = self._tile_pixels(tile)
                missing += QRectF(own.x() * sx, own.y() * sy, own.width() * sx,
                                  own.height() * sy).toAlignedRect()
        painter = QPainter(scaled)
        painter.setClipRegion(missing)
        painter.fillRect(scaled.rect(), QBrush(grain()))
        painter.end()

    # -- fading ----------------------------------------------------------------

    def _drop_oldest(self, cpu: int) -> QRegion:
        """Forget what `cpu` left beyond the last `TRAIL`; where they were."""
        left = sorted((at, tile) for (owner, tile), at in self.fading.items() if owner == cpu)
        region = QRegion()
        for _at, tile in left[:-TRAIL]:
            del self.fading[(cpu, tile)]
            region += self._frame_box(cpu, tile)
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
            region += self._frame_box(cpu, tile)
            if self._opacity(left_at, now) <= 0.0:
                del self.fading[(cpu, tile)]
        if self._before is not None:
            region += self._target().toAlignedRect()
            if self._before_opacity(now) <= 0.0:
                self._before = None
        if (not self.fading and self._before is None) or not on_screen(self):
            self._timer.stop()
        self._queue(region)

    def hideEvent(self, event) -> None:  # noqa: N802
        self._timer.stop()
        self._flusher.stop()
        self._dirty = QRegion()
        # Hidden, the fade has no one to show it to.
        self._before = None
        super().hideEvent(event)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        # What the child painted meanwhile wasn't followed.
        self._stale_all = True
        self.update()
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
        """Where the picture goes: as big as fits, in the middle, on whole
        pixels, so that its scaled copy is copied and not scaled again."""
        scale = min(self.width() / self._width, self.height() / self._height)
        width, height = round(self._width * scale), round(self._height * scale)
        return QRectF((self.width() - width) // 2, (self.height() - height) // 2, width, height)

    def _tile_pixels(self, tile: int) -> QRect:
        """The tile in the picture's own pixels."""
        columns = -(-self._width // self._tile)
        left, top = (tile % columns) * self._tile, (tile // columns) * self._tile
        return QRect(left, top, min(self._tile, self._width - left),
                     min(self._tile, self._height - top))

    def _geometry(self) -> None:
        """Forget the boxes worked out for another size or other captions."""
        key = (self.width(), self.height(), self._width, self._height, self._tile,
               self._captions, self.overlays)
        if key != self._geometry_for:
            self._geometry_for = key
            self._tile_boxes, self._frames = {}, {}

    def _tile_box(self, tile: int) -> QRectF:
        self._geometry()
        box = self._tile_boxes.get(tile)
        if box is None:
            box = self._tile_boxes[tile] = self._work_out_tile_box(tile)
        return box

    def _work_out_tile_box(self, tile: int) -> QRectF:
        target = self._target()
        scale = target.width() / self._width
        own = self._tile_pixels(tile)
        return QRectF(target.left() + own.x() * scale, target.top() + own.y() * scale,
                      own.width() * scale, own.height() * scale)

    def _line_width(self) -> int:
        return max(2, self._metrics.lineWidth() * 2)

    def _label_and_frame(self, cpu: int, tile: int) -> tuple[QRectF, QRect]:
        self._geometry()
        boxes = self._frames.get((cpu, tile))
        if boxes is None:
            # In a long test every CPU passes over every tile: what is shown
            # at once is a few frames a CPU.
            if len(self._frames) >= FRAMES_KEPT:
                self._frames.clear()
            label = self._work_out_label_box(cpu, tile)
            line = self._line_width()
            frame = self._tile_box(tile).adjusted(-line, -line, line, line).united(label)
            boxes = self._frames[(cpu, tile)] = (label, frame.toAlignedRect())
        return boxes

    def _label_box(self, cpu: int, tile: int) -> QRectF:
        return self._label_and_frame(cpu, tile)[0]

    def _frame_box(self, cpu: int, tile: int) -> QRect:
        """All a frame covers, its number too, on whole pixels."""
        return self._label_and_frame(cpu, tile)[1]

    def _work_out_label_box(self, cpu: int, tile: int) -> QRectF:
        """The CPU's number, in the middle of its tile. Under a caption, at
        the other end of the tile; and if that is under it too, nowhere (an
        empty box): never a number under the words."""
        metrics = self._metrics
        pad = metrics.averageCharWidth() // 2
        width = metrics.horizontalAdvance(str(cpu)) + 2 * pad
        height = metrics.height()
        tile_box = self._tile_box(tile)
        middle = tile_box.center()
        box = QRectF(middle.x() - width / 2, middle.y() - height / 2, width, height)
        boxes = self._caption_boxes()
        captions = [caption for caption in boxes if not caption.isEmpty()]
        for caption, at_top in zip(boxes, (True, False)):
            if not caption.isEmpty() and box.intersects(caption):
                if at_top:
                    box.moveBottom(tile_box.bottom() - 2)
                else:
                    box.moveTop(tile_box.top() + 2)
        if any(box.intersects(caption) for caption in captions):
            return QRectF()
        return box

    def _caption_boxes(self) -> list[QRectF]:
        """Where each caption's plate goes: the top one at the picture's top
        left, the bottom one in the middle of its bottom."""
        key = (self.width(), self.height(), self._width, self._height, self._captions,
               self.overlays)
        if key != self._boxes_for:
            self._boxes_for, self._boxes = key, self._work_out_caption_boxes()
        return list(self._boxes)

    def _work_out_caption_boxes(self) -> list[QRectF]:
        metrics = self._metrics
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
            target = self._target()
            scaled = self._scaled_picture()
            painter.drawImage(target, scaled)
            if self._before is not None and self._before.size() == scaled.size():
                painter.setOpacity(self._before_opacity(self._clock()))
                painter.drawImage(target, self._before)
                painter.setOpacity(1.0)
            if self.overlays:
                # The frames of the tiles at its edges stay on the picture.
                painter.save()
                painter.setClipRect(target, Qt.ClipOperation.IntersectClip)
                self._paint_frames(painter, event.region())
                painter.restore()
        elif self._teaser is not None:
            self._paint_teaser(painter)
        if self.overlays:
            self._paint_captions(painter)
        painter.end()

    def _paint_frames(self, painter: QPainter, exposed: QRegion) -> None:
        """The frames that fall in `exposed`, the part being repainted."""
        now = self._clock()
        accent = self._p.q("accent")

        def seen(cpu: int, tile: int) -> bool:
            return exposed.intersects(self._frame_box(cpu, tile))

        for (cpu, tile), left_at in self.fading.items():
            opacity = self._opacity(left_at, now)
            if opacity > 0 and tile not in self.wrong and seen(cpu, tile):
                self._paint_frame(painter, cpu, tile, accent, opacity, number=False)
        for cpu, tile in self.active.items():
            if tile in self.wrong or not seen(cpu, tile):
                continue
            if cpu == self.highlighted:
                painter.fillRect(self._tile_box(tile), self._p.q("accent", 0.35))
            self._paint_frame(painter, cpu, tile, accent, 1.0)
        for tile, cpu in self.wrong.items():
            if seen(cpu, tile):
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
        metrics = self._metrics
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
