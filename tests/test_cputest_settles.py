"""The CPU test tab settles at every window size.

Its picture keeps its proportion, so it is taller the wider it is. At the
height where the tab just fits, the scroll bar appearing narrowed the
picture enough to fit, which hid the bar, which widened the picture again:
the window shook, and a long run of it overflowed the stack and closed
Silux. A tiling window manager can give a window exactly that size. The
size depends on the machine (the panel grows with the threads), so it is
looked for in each dump: for each width, the height where the bar stops
being needed, and the heights around it.
"""

import unittest

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QScrollBar

from silux.ui import theme
from silux.ui.pages import cputest
from tests import pantalla, qt
from tests.per_dump import per_dump
from tests.test_equipos import shared_snapshot

# The panel under the picture and, from about 900 px, beside it.
WIDTHS = range(560, 1500, 60)
AROUND = 4
SETTLE_ROUNDS = 12
WATCH_ROUNDS = 30


class _Toggles(QObject):
    """Scroll bars shown or hidden while it watches."""

    def __init__(self):
        super().__init__()
        self.watching = False
        self.count = 0

    def eventFilter(self, obj, event):  # noqa: N802
        if self.watching and event.type() in (QEvent.Type.Show, QEvent.Type.Hide) \
                and isinstance(obj, QScrollBar):
            self.count += 1
        return False


def _rounds(app, count: int) -> None:
    for _turn in range(count):
        app.processEvents()


def _bar_needed(app, window, bar, width: int, height: int) -> bool:
    window.resize(width, height)
    _rounds(app, SETTLE_ROUNDS)
    return bar.isVisible()


def _threshold(app, window, bar, width: int) -> int:
    """The lowest height at which the tab needs no scroll bar."""
    low, high = 380, 3000
    while high - low > 1:
        middle = (low + high) // 2
        if _bar_needed(app, window, bar, width, middle):
            low = middle
        else:
            high = middle
    return high


def _settles(self, folder):
    """No scroll bar comes and goes, and the stage is never arranged inside
    its own arranging, at any height around where the tab just fits."""
    app = qt.app()
    toggles = _Toggles()
    depth = {"now": 0, "most": 0}
    place = cputest.Stage._place

    def counted(stage, width):
        depth["now"] += 1
        depth["most"] = max(depth["most"], depth["now"])
        try:
            place(stage, width)
        finally:
            depth["now"] -= 1

    with pantalla.Ventana(shared_snapshot(folder)) as window:
        window.select_section("Rendimiento")
        window.stack.currentWidget().select_tab("cpu")
        bar = window.stack.currentWidget().verticalScrollBar()
        app.installEventFilter(toggles)
        self.addCleanup(app.removeEventFilter, toggles)
        cputest.Stage._place = counted
        self.addCleanup(setattr, cputest.Stage, "_place", place)
        for width in WIDTHS:
            threshold = _threshold(app, window, bar, width)
            for height in range(threshold - AROUND, threshold + AROUND + 1):
                window.resize(width, height)
                _rounds(app, SETTLE_ROUNDS)
                toggles.watching, toggles.count = True, 0
                _rounds(app, WATCH_ROUNDS)
                toggles.watching = False
                with self.subTest(width=width, height=height):
                    self.assertEqual(toggles.count, 0)
    self.assertEqual(depth["most"], 1)


class TestTheCpuTestTabSettles(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        theme.apply(qt.app(), "dark", "normal")


per_dump(TestTheCpuTestTabSettles, "settles", _settles)


if __name__ == "__main__":
    unittest.main()
