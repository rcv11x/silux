"""A figure that changes fades from the old one to the new one.

It never counts through values in between: they would be figures nobody
read. Both are pictures of the label as it is painted, on the ground under
it, and the new one comes in over the old: what is the same in both (the
unit, the digits that didn't change) stays exactly as it was, so a figure
that changes with every sample doesn't tremble, and a colour that changes
with its level goes softly from one to the other.

Only with «Smooth motion», and only what is on screen. One timer for all of
them, which runs while something fades: a quarter of a second per sample.
"""

from __future__ import annotations

from typing import Optional

import shiboken6
from PySide6.QtCore import QElapsedTimer, QObject, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPixmap, QRegion
from PySide6.QtWidgets import QApplication, QLabel, QWidget


class Fade(QObject):
    """One label's. Its owner calls `before_change` before giving it another
    text, and paints with `paint` while that says it did."""

    MS = 250
    # Between two steps: as the line charts, a figure needs no more.
    STEP_MS = 33
    # «Smooth motion», set by the window.
    on = False

    _timer: Optional[QTimer] = None
    _running: set["Fade"] = set()

    def __init__(self, label: QLabel, ground: str):
        """`ground`: the colour under the label, which it doesn't paint."""
        super().__init__(label)
        self._label = label
        self._ground = QColor(ground)
        self._before: Optional[QPixmap] = None
        self._after: Optional[QPixmap] = None
        self._clock = QElapsedTimer()
        # The label is painting its own picture.
        self._taking = False

    @property
    def running(self) -> bool:
        return self in Fade._running

    def before_change(self) -> None:
        """Keep how the label looks now, and start going to how it will."""
        label = self._label
        window = label.window().windowHandle()
        if (not Fade.on or not label.isVisible() or label.size().isEmpty()
                or window is None or not window.isExposed()):
            self.finish()
            return
        self._before, self._after = self._picture(), None
        self._clock.start()
        Fade._running.add(self)
        if Fade._timer is None or not shiboken6.isValid(Fade._timer):
            Fade._timer = QTimer(QApplication.instance())
            Fade._timer.setInterval(Fade.STEP_MS)
            Fade._timer.timeout.connect(Fade._step)
        if not Fade._timer.isActive():
            Fade._timer.start()

    def finish(self) -> None:
        """At once where it was going."""
        if self.running:
            Fade._running.discard(self)
            self._before = self._after = None
            self._label.update()

    @staticmethod
    def finish_all() -> None:
        """Before a picture of the window is taken: half way, two figures
        are one over the other."""
        for fade in list(Fade._running):
            if shiboken6.isValid(fade):
                fade.finish()
        Fade._running.clear()

    @staticmethod
    def _step() -> None:
        for fade in list(Fade._running):
            if not shiboken6.isValid(fade):
                Fade._running.discard(fade)
            elif fade._clock.elapsed() >= Fade.MS or not fade._label.isVisible():
                fade.finish()
            else:
                fade._take_the_new_one()
                fade._label.update()
        if not Fade._running and Fade._timer is not None:
            Fade._timer.stop()

    def _take_the_new_one(self) -> None:
        """How the label will look, once it has its text and its size: at
        the first step, never while it is being painted, which Qt forbids."""
        size = self._label.size() * self._label.devicePixelRatioF()
        if self._after is None or self._after.size() != size:
            self._after = self._picture()

    def _picture(self) -> QPixmap:
        label = self._label
        ratio = label.devicePixelRatioF()
        picture = QPixmap(round(label.width() * ratio), round(label.height() * ratio))
        picture.setDevicePixelRatio(ratio)
        # On its ground and not on nothing: the letters are smoothed against
        # what is under them.
        picture.fill(self._ground)
        self._taking = True
        try:
            label.render(picture, QPoint(), QRegion(), QWidget.RenderFlag(0))
        finally:
            self._taking = False
        return picture

    def paint(self) -> bool:
        """Paint the label on its way; False when it has to paint itself."""
        if self._taking or not self.running or self._before is None:
            return False
        label = self._label
        share = min(1.0, self._clock.elapsed() / Fade.MS)
        painter = QPainter(label)
        try:
            painter.fillRect(label.rect(), self._ground)
            painter.drawPixmap(self._place(self._before), self._before)
            if self._after is not None:
                painter.setOpacity(share)
                painter.drawPixmap(self._place(self._after), self._after)
        finally:
            painter.end()
        return True

    def _place(self, picture: QPixmap) -> QPoint:
        """Where a picture taken at another size goes in the label's size
        now, for both texts to be in the same place."""
        free = self._label.height() - round(picture.height() / picture.devicePixelRatio())
        middle = bool(self._label.alignment() & Qt.AlignmentFlag.AlignVCenter)
        return QRect(0, free // 2 if middle else 0, 1, 1).topLeft()
