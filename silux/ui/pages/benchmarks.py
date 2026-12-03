"""Performance: one tab per test, and one test at a time.

The side menu keeps a single entry however many tests there are. A tab that
doesn't exist yet isn't shown, greyed or announced.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QRectF, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...i18n import _
from ...settings import Preferences
from .. import theme
from ..theme import Palette, ui_font
from ..widgets import Button, Glide
from .cputest import CpuTestRun, CpuTestSection
from .disktest import DiskTestRun, DiskTestTab
from .memtest import MemoryTestRun, MemoryTestTab
from .performance import ClassicCpuTestRun, PerformancePage

# Each tab's key, which `--tab` takes, and its name.
TABS = (("cpu", "bench.tab.cpu"), ("memory", "bench.tab.memory"), ("disk", "bench.tab.disk"))
# The tests that aren't a tab of their own, with their name: the render, at
# the top of the processor's tab, over the test it replaces.
INNER_TESTS = (("render", "cputest.title"),)


class TabStrip(QWidget):
    """The tabs' row. It paints the accent's line under the open tab, so that
    the line can slide to the next one (`widgets.Glide`)."""

    LINE = 2

    def __init__(self, colour: QColor, parent=None):
        super().__init__(parent)
        self._colour = colour
        self._open: Optional[QPushButton] = None
        self.glide = Glide(self)

    def _line(self, button: Optional[QPushButton]) -> Optional[QRectF]:
        if button is None:
            return None
        box = button.geometry()
        return QRectF(box.left(), box.bottom() + 1 - self.LINE, box.width(), self.LINE)

    def show_open(self, button: QPushButton) -> None:
        self.glide.go(self._line(self._open), self._line(button))
        self._open = button

    def paintEvent(self, event) -> None:  # noqa: N802
        line = self.glide.place(self._line(self._open))
        if line is not None:
            painter = QPainter(self)
            painter.fillRect(line, self._colour)
            painter.end()


class BenchmarksPage(QWidget):
    # The tab shown changed, by key.
    tab_changed = Signal(str)

    def __init__(self, palette: Palette, prefs: Preferences, parent=None,
                 memory_run: Optional[MemoryTestRun] = None,
                 disk_run: Optional[DiskTestRun] = None,
                 cpu_run: Optional[CpuTestRun] = None,
                 classic_run: Optional[ClassicCpuTestRun] = None):
        """`memory_run`, `disk_run`, `cpu_run` and `classic_run`: the window's
        tests, which outlive this page when the window rebuilds it."""
        super().__init__(parent)
        self.cpu_tab = PerformancePage(palette, prefs, run=classic_run)
        self.render_test = CpuTestSection(palette, prefs, run=cpu_run)
        self.cpu_tab.add_first(self.render_test)
        self.render_test.follow(self.cpu_tab)
        self.memory_tab = MemoryTestTab(palette, prefs, run=memory_run)
        self.disk_tab = DiskTestTab(palette, prefs, run=disk_run)
        self._tabs = {"cpu": self.cpu_tab, "memory": self.memory_tab, "disk": self.disk_tab}
        # Every test, a tab's or not: one at a time.
        self._tests = {**self._tabs, "render": self.render_test}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.tab_strip = TabStrip(palette.q("accent"))
        bar = QHBoxLayout(self.tab_strip)
        m = theme.METRICS
        bar.setContentsMargins(m.page_margin, m.page_margin // 2, m.page_margin, 0)
        bar.setSpacing(4)
        self._group = QButtonGroup(self)
        self.buttons: dict[str, QPushButton] = {}
        self.stack = QStackedWidget()
        for key, name in TABS:
            button = Button(_(name))
            button.setObjectName("Tab")
            button.setCheckable(True)
            button.setFont(ui_font(m.base_pt))
            # As wide as its name in the bold it takes when open: measured in
            # the regular one, the open tab lost the edges of its letters.
            bold = QFont(button.font())
            bold.setWeight(QFont.Weight.DemiBold)
            button.setMinimumWidth(QFontMetrics(bold).horizontalAdvance(_(name))
                                   + 2 * theme.TAB_PAD_X + 2)
            button.clicked.connect(lambda _checked=False, k=key: self.select_tab(k))
            self._group.addButton(button)
            self.buttons[key] = button
            bar.addWidget(button)
            self.stack.addWidget(self._tabs[key])
        bar.addStretch(1)
        layout.addWidget(self.tab_strip)
        layout.addWidget(self.stack, 1)
        self.buttons["cpu"].setChecked(True)
        self.tab_strip.show_open(self.buttons["cpu"])

        # One test at a time: while one runs, the others can't start.
        for key, test in self._tests.items():
            test.running_changed.connect(
                lambda running, key=key: self._block_the_rest(key if running else None))
        running = self.running()
        if running is not None:
            self._block_the_rest(running)

    def _block_the_rest(self, running: Optional[str]) -> None:
        """Tell every other test that the one of `running` is under way, or
        that none is."""
        names = dict(TABS + INNER_TESTS)
        for key, test in self._tests.items():
            if key != running:
                test.set_blocked(_(names[running]) if running is not None else None)

    @property
    def tab(self) -> str:
        return TABS[self.stack.currentIndex()][0]

    def select_tab(self, key: str) -> bool:
        """Show that tab. Starts nothing."""
        key = key.lower()
        if key not in self._tabs:
            return False
        self.buttons[key].setChecked(True)
        self.tab_strip.show_open(self.buttons[key])
        if self.stack.currentWidget() is not self._tabs[key]:
            self.stack.setCurrentWidget(self._tabs[key])
            self.tab_changed.emit(key)
        return True

    def running(self) -> Optional[str]:
        """The key of the test under way, if any: a tab's, or "render"."""
        return next((key for key, test in self._tests.items() if test.running), None)

    def record(self, snapshot) -> None:
        """Out of sight, only what a test running meanwhile needs: which
        processor it is measured against. The memory and disk tabs catch up
        when the page is opened."""
        for tab in self._tabs.values():
            if hasattr(tab, "record"):
                tab.record(snapshot)

    def apply(self, snapshot) -> None:
        for test in self._tests.values():
            test.apply(snapshot)

    # The window treats each of its pages as a scroll area. This one's is the
    # tab shown.
    def verticalScrollBar(self):  # noqa: N802
        return self.stack.currentWidget().verticalScrollBar()

    def viewport(self):
        return self.stack.currentWidget().viewport()

    def ensureWidgetVisible(self, *args) -> None:  # noqa: N802
        self.stack.currentWidget().ensureWidgetVisible(*args)

    def stop(self) -> None:
        for test in self._tests.values():
            test.stop()
