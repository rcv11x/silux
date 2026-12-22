"""Python's garbage collector, in the interface's thread only.

Left to itself, it passes in whichever thread happens to allocate: the one
that samples, the one that writes the charts' history, one that waits for a
command. If it finds there a window or a page let go of in a cycle, PySide
puts off deleting its widgets until the interface's thread gets to it, and
that took the whole process down (`runDeletionInMainThread`, in a widget's
destructor). So it is switched off, and passed from here.
"""

from __future__ import annotations

import gc
from typing import Optional

from PySide6.QtCore import QObject, Qt, QTimer

# How many passes of one generation bring the next one's: the interpreter's
# own. Counted here and not read from `gc.get_count`: in the first 3.14s the
# oldest's count never moves, and it would never have been passed.
NEXT_AFTER = 10


class Passes:
    """The collector's passes, each for the generation whose turn it is."""

    def __init__(self) -> None:
        self._made = 0

    def pass_if_due(self) -> Optional[int]:
        """Pass once there is enough to look at. To be called from the
        interface's thread. The generation passed, None if none."""
        if gc.get_count()[0] <= gc.get_threshold()[0]:
            return None
        self._made += 1
        if self._made % NEXT_AFTER:
            generation = 0
        elif self._made % NEXT_AFTER ** 2:
            generation = 1
        else:
            generation = 2
        gc.collect(generation)
        return generation


class CollectingHere(QObject):
    """While it lives, the collector passes in the thread it was made in."""

    # Often enough for what a sample leaves behind; looking costs nothing.
    EVERY_MS = 2000

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._was_on = gc.isenabled()
        gc.disable()
        self._passes = Passes()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.CoarseTimer)
        self._timer.setInterval(self.EVERY_MS)
        self._timer.timeout.connect(self._look)
        self._timer.start()

    def _look(self) -> None:
        self._passes.pass_if_due()

    def stop(self) -> None:
        self._timer.stop()
        if self._was_on:
            gc.enable()
