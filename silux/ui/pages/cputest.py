"""The processor test, at the top of Performance → Processor: what to run,
the picture as it renders with a frame on the tile of each CPU, the cores
beside it, and the result in their place when it ends.

The test lives apart from the tab (`CpuTestRun`): the window rebuilds its
pages when the theme, the font or the language change, and the test, in a
child process, carries on. The new tab picks it up with its picture, which
is in the shared memory.
"""

from __future__ import annotations

import collections
import functools
import pathlib
import threading
from typing import Optional, Sequence

from PySide6.QtCore import QEvent, QObject, QSize, Qt, Signal
from PySide6.QtGui import QFont, QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ... import cputest, render
from ...i18n import _
from ...settings import Preferences
from .. import theme
from ..corematrix import CoreMatrix
from ..renderview import RenderView
from ..theme import Palette, ui_font, value_font
from ..widgets import (
    Button,
    Card,
    Divider,
    ElidingComboBox,
    FoldingRow,
    Notice,
    ProgressLine,
    Series,
    Sparkline,
    paint_level,
    same_height,
)
from .cpulive import HISTORIAL, core_cells

TEASER = pathlib.Path(__file__).resolve().parent.parent / "assets" / "render-teaser.jpg"
# How many seconds of the rate its curve shows.
CURVE_SECONDS = 60
# The picture beside the panel only if it is at least this many times as
# wide as the panel; otherwise the panel goes under it.
PICTURE_TO_PANEL = 2


@functools.lru_cache(maxsize=1)
def teaser_image() -> QImage:
    """The finished scene, shown dimmed before a test."""
    return QImage(str(TEASER))


class CpuTestRun(QObject):
    """A processor test under way, apart from the tab that shows it: one
    run, or two one after the other (`cputest.BOTH`)."""

    # A test starts, with its picture cleared.
    started = Signal()
    # The tiles finished since the last report.
    progressed = Signal(object)
    # The next run of the test starts, by its index.
    phase_started = Signal(int)
    # Every result, when the last run ends.
    finished = Signal(object)
    # From the thread that runs the child, to this one.
    _message = Signal(object)
    _phase = Signal(int)
    _part = Signal(object)
    _done = Signal()

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self.plans: tuple[cputest.Plan, ...] = ()
        self.phase = 0
        self.live: Optional[cputest.Live] = None
        # One picture for the window's whole life: the views' images are
        # over its memory, so it is cleared for a new test, never replaced.
        self.picture: Optional[cputest.Picture] = None
        self.tile = 0
        self._tiles = 0
        self.results: list[cputest.Result] = []
        # The latest of the window's snapshots, and the conditions of the
        # run under way, which follow them.
        self._snapshot = None
        self._watch: Optional[cputest.Watch] = None
        self._message.connect(self._on_message)
        self._phase.connect(self._begin)
        self._part.connect(self._on_part)
        self._done.connect(self._on_done)

    @property
    def running(self) -> bool:
        # Until its end is handled here, not until its thread is gone: in
        # between, another test could start and that end would be taken
        # for the new one's.
        return self._thread is not None

    @property
    def cancelling(self) -> bool:
        return self.running and self._stop.is_set()

    @property
    def plan(self) -> Optional[cputest.Plan]:
        """The run under way, or the last one."""
        return self.plans[self.phase] if self.phase < len(self.plans) else None

    @property
    def result(self) -> Optional[cputest.Result]:
        """The last result."""
        return self.results[-1] if self.results else None

    def start(self, plans: Sequence[cputest.Plan]) -> bool:
        plans = tuple(plans)
        if self.running or not plans:
            return False
        self._stop.clear()
        self.plans = plans
        self.results = []
        module = cputest.native_module()
        picture = None
        if module is not None:
            info = module.cpu_info()
            self.tile = info["tile"]
            self._prepare_picture(info["width"], info["height"])
            self._tiles = -(-info["width"] // self.tile) * -(-info["height"] // self.tile)
            picture = self.picture
        self._begin(0, announce=False)

        def work() -> None:
            try:
                for index, plan in enumerate(plans):
                    if index:
                        if self._stop.is_set():
                            break
                        # Before the next child paints: a picture of one
                        # thread starts from nothing, as it would alone.
                        if picture is not None:
                            picture.clear()
                        self._phase.emit(index)
                    self._part.emit(cputest.run(plan, self._message.emit, self._stop, picture))
            finally:
                # Whatever happened, the test ends: or it would stay running.
                self._done.emit()

        self._thread = threading.Thread(target=work, daemon=True)
        self._thread.start()
        self.started.emit()
        return True

    def _prepare_picture(self, width: int, height: int) -> None:
        if self.picture is not None and (self.picture.width, self.picture.height) == (width, height):
            self.picture.clear()
            return
        try:
            self.picture = cputest.Picture(width, height)
        except OSError:
            # The test runs all the same: there is just nothing to see.
            self.picture = None

    def _begin(self, index: int, announce: bool = True) -> None:
        self.phase = index
        plan = self.plans[index]
        self.live = cputest.Live(plan.cpus, self._tiles) if self._tiles else None
        self._watch = cputest.Watch(self._snapshot)
        if announce:
            self.phase_started.emit(index)

    def cancel(self) -> None:
        self._stop.set()

    def take(self, snapshot) -> None:
        """One of the window's snapshots, whatever page is open: what the
        test ran in comes from them."""
        self._snapshot = snapshot
        if self._watch is not None:
            self._watch.take(snapshot)

    def _on_message(self, message: dict) -> None:
        if self.live is not None:
            self.progressed.emit(self.live.take(message))

    def _on_part(self, result: cputest.Result) -> None:
        if self._watch is not None:
            result = self._watch.apply(result)
            self._watch = None
        self.results.append(result)
        if result.measured:
            cputest.append_history(result)

    def _on_done(self) -> None:
        self._thread = None
        self.finished.emit(tuple(self.results))

    # -- how far it has got --------------------------------------------------

    def fraction(self) -> float:
        """How much of every run is done, from 0 to 1."""
        lengths = [plan.warmup + plan.seconds for plan in self.plans]
        if not lengths:
            return 0.0
        elapsed = self.live.elapsed_s if self.live is not None else 0.0
        done = sum(lengths[:self.phase]) + min(elapsed, lengths[self.phase])
        return done / sum(lengths)


class CoresPanel(Card):
    """The cores while the test runs, with the package's temperature and
    power, the rate of the moment and its curve."""

    def __init__(self, palette: Palette, prefs: Preferences, parent=None):
        super().__init__(_("cpu.card.cores"), parent)
        self._p = palette
        self._prefs = prefs
        self._history: dict[int, collections.deque] = collections.defaultdict(
            lambda: collections.deque(maxlen=HISTORIAL))
        m = theme.METRICS
        # Without each core's curve: the grid has to fit beside the picture.
        # And every core at 100 % is the test, not an alarm.
        self.cores = CoreMatrix(palette, history=False, busy_colours=False)
        self.body.addWidget(self.cores)

        self.package_temp = QLabel("")
        self.package_power = QLabel("")
        for label in (self.package_temp, self.package_power):
            # A value, so that its temperature takes the colour of its level.
            label.setObjectName("FieldValue")
            label.setFont(value_font(m.mono_pt + 1))
        package = QHBoxLayout()
        package.setSpacing(m.grid_hspace)
        package.addWidget(self._caption("cputest.panel.package"))
        package.addStretch(1)
        package.addWidget(self.package_temp)
        package.addWidget(self.package_power)
        self.body.addLayout(package)

        # The rate and its curve, only while a test runs.
        self.rate_part = QWidget()
        part = QVBoxLayout(self.rate_part)
        part.setContentsMargins(0, 0, 0, 0)
        part.setSpacing(self.body.spacing())
        self.rate = QLabel(render.DASH)
        self.rate.setFont(value_font(m.tile_value_pt, bold=True))
        rate = QHBoxLayout()
        rate.addWidget(self._caption("cputest.panel.rate"), 0, Qt.AlignmentFlag.AlignBottom)
        rate.addStretch(1)
        rate.addWidget(self.rate)
        part.addLayout(rate)
        self.curve = Sparkline(palette, capacity=CURVE_SECONDS)
        self.curve.set_series(Series("cputest/rate", "rays/s"))
        self.curve.set_formatter(render.rays_per_second)
        part.addWidget(self.curve)
        self.rate_part.hide()
        self.body.addWidget(self.rate_part)

    @staticmethod
    def _caption(key: str) -> QLabel:
        label = QLabel(_(key))
        label.setObjectName("Muted")
        label.setFont(ui_font(theme.METRICS.base_pt))
        return label

    def width_for(self, columns: int) -> int:
        """How wide it has to be for its grid to have `columns` cells a row."""
        if 0 < self.cores.width() < self.width():
            chrome = self.width() - self.cores.width()
        else:
            margins = self.layout().contentsMargins()
            chrome = margins.left() + margins.right() + 2 * self.frameWidth()
        return columns * theme.METRICS.cell_w + (columns - 1) * CoreMatrix.GAP + chrome

    def apply(self, snapshot) -> None:
        cpu = snapshot.cpu
        self.cores.set_cores(core_cells(snapshot, self._history, self._prefs.fahrenheit))
        self.package_temp.setText(render.temperature_whole(cpu.temperature_c,
                                                           self._prefs.fahrenheit))
        paint_level(self.package_temp, cpu.temp_level)
        self.package_temp.setVisible(cpu.temperature_c is not None)
        self.package_power.setText(render.watts(cpu.power.package_w))
        self.package_power.setVisible(cpu.power.package_w is not None)

    def show_rate(self, live: Optional[cputest.Live]) -> None:
        """The rate of the moment, and the seconds its curve doesn't have."""
        history = live.history if live is not None else []
        rate = live.rays_per_s if live is not None else None
        self.rate.setText(render.DASH if rate is None else render.rays_per_second(rate))
        if len(history) < self.curve.points:
            self.curve.clear()
        for value in history[self.curve.points:]:
            self.curve.push(value)
        self.curve.advance(1.0)

    def set_running(self, running: bool) -> None:
        """A test starts, or there is none: the rate and its curve go with it."""
        if running:
            self.rate.setText(render.DASH)
            self.curve.clear()
        self.rate_part.setVisible(running)


class ResultPanel(Card):
    """A finished test, big and plain: what was checked, the rate, what was
    measured and how it held."""

    def __init__(self, palette: Palette, prefs: Preferences, parent=None):
        super().__init__(_("memtest.card.result"), parent)
        self._prefs = prefs
        m = theme.METRICS
        # Green when every tile gave its fingerprint, red when one didn't.
        self.checked = QLabel("")
        self.checked.setObjectName("FieldValue")
        self.checked.setWordWrap(True)
        self.checked.setFont(ui_font(m.base_pt + 1, QFont.Weight.DemiBold))
        self.figure = QLabel("")
        self.figure.setWordWrap(True)
        self.figure.setFont(value_font(m.hero_pt, bold=True))
        self.what = QLabel("")
        self.what.setObjectName("Muted")
        self.held = QLabel("")
        self.second = QLabel("")
        self.scaling = QLabel("")
        self.scaling.setObjectName("Muted")
        for label in (self.what, self.held, self.second, self.scaling):
            label.setWordWrap(True)
            label.setFont(ui_font(m.base_pt))
        for label in (self.checked, self.figure, self.what, self.held, self.second,
                      self.scaling):
            self.body.addWidget(label)

    def show_results(self, results: Sequence[cputest.Result]) -> None:
        first = results[0]
        self.checked.setText(render.cpu_test_outcome(first))
        tone = "yes" if first.measured else ("no" if first.wrong else "")
        if self.checked.property("tone") != tone:
            self.checked.setProperty("tone", tone)
            self.checked.style().unpolish(self.checked)
            self.checked.style().polish(self.checked)
        self.figure.setText(render.rays_per_second(first.rays_per_s) if first.measured else "")
        self.figure.setVisible(first.measured)
        self.what.setText(render.cpu_test_what(first) if first.threads else "")
        self.what.setVisible(bool(first.threads))
        held = render.cpu_test_held(first, self._prefs.fahrenheit) if first.measured else ""
        self.held.setText(held)
        self.held.setVisible(bool(held))
        one = results[1] if len(results) > 1 else None
        if one is not None:
            self.second.setText(f"{_(render.CPU_TEST_RESULTS['one'])}: "
                                + (render.rays_per_second(one.rays_per_s) if one.measured
                                   else render.cpu_test_outcome(one)))
        self.second.setVisible(one is not None)
        scaling = render.cpu_test_scaling(first, one) if one is not None else ""
        self.scaling.setText(scaling)
        self.scaling.setVisible(bool(scaling))


class Stage(QWidget):
    """The picture and the panel beside it, or under it when there isn't
    room for both. The picture never gets taller than `set_room` says, so
    it fits in the window without scrolling."""

    def __init__(self, view: RenderView, side: QWidget, panel_width, parent=None):
        """`panel_width`: how wide the panel beside the picture has to be."""
        super().__init__(parent)
        self.view = view
        self.side = side
        self.panel_width = panel_width
        self._room = 10_000
        self.wide = True
        # Placed by hand: a layout would make the picture's width a minimum,
        # and the page could never narrow enough to put the panel under it.
        for child in (view, side):
            child.setParent(self)
        side.installEventFilter(self)

    def set_room(self, height: int) -> None:
        if height != self._room:
            self._room = max(1, height)
            self._arrange(self.width())

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._arrange(event.size().width())

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        # The panel changed what it holds: the cores for the result, a notice.
        if event.type() == QEvent.Type.LayoutRequest:
            self._arrange(self.width())
        return False

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.view.sizeHint().width(), self.minimumHeight())

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.view.minimumSizeHint().width(), self.minimumHeight())

    def _side_height(self, width: int) -> int:
        layout = self.side.layout()
        if layout.hasHeightForWidth():
            return layout.totalHeightForWidth(width)
        return layout.totalSizeHint().height()

    def _arrange(self, width: int) -> None:
        if width <= 0:
            return
        gap = theme.METRICS.section_gap
        panel = self.panel_width()
        self.wide = width - panel - gap >= PICTURE_TO_PANEL * panel
        across = width - panel - gap if self.wide else width
        height = min(self.view.heightForWidth(across), self._room)
        picture = QSize(self.view.widthForHeight(height), height)
        if self.wide:
            self.view.setGeometry(0, 0, picture.width(), picture.height())
            side_width = width - picture.width() - gap
            side_height = self._side_height(side_width)
            self.side.setGeometry(picture.width() + gap, 0, side_width, side_height)
            total = max(picture.height(), side_height)
        else:
            self.view.setGeometry((width - picture.width()) // 2, 0,
                                  picture.width(), picture.height())
            side_height = self._side_height(width)
            self.side.setGeometry(0, picture.height() + gap, width, side_height)
            total = picture.height() + gap + side_height
        if self.minimumHeight() != total or self.maximumHeight() != total:
            self.setFixedHeight(total)


class RenderWindow(QWidget):
    """The picture alone, in a window of its own or full screen (F11, Esc),
    with the time, the figure and the cores over it, small: for recording."""

    def __init__(self, palette: Palette, run: CpuTestRun, captions):
        """`captions`: what to write over the picture now, top and bottom."""
        super().__init__(None, Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(_("cputest.big.title"))
        self._run = run
        self._captions = captions
        self.view = RenderView(palette)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)
        self.view.set_teaser(teaser_image(), _("cputest.teaser"))
        if run.picture is not None:
            self.view.set_picture(run.picture, run.tile)
        for key, action in ((Qt.Key.Key_F11, self.toggle_full_screen),
                            (Qt.Key.Key_Escape, self.leave)):
            QShortcut(QKeySequence(key), self).activated.connect(action)
        run.started.connect(self._on_started)
        run.progressed.connect(self._on_progress)
        run.phase_started.connect(self._on_phase)
        run.finished.connect(self._on_finished)
        self.refresh()

    def toggle_full_screen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()
        self.refresh()

    def leave(self) -> None:
        """Out of full screen, or closed if it wasn't."""
        if self.isFullScreen():
            self.showNormal()
            self.refresh()
        else:
            self.close()

    def refresh(self) -> None:
        top, bottom = self._captions()
        if not self.isFullScreen():
            top = f"{top} · {_('cputest.big.hint')}" if top else _("cputest.big.hint")
        self.view.set_captions(top, bottom)

    def _on_started(self) -> None:
        if self._run.picture is not None:
            self.view.set_picture(self._run.picture, self._run.tile)
        self.refresh()

    def _on_phase(self, _index: int) -> None:
        self._on_started()

    def _on_progress(self, finished) -> None:
        live = self._run.live
        if live is not None:
            self.view.show_progress(finished, live.active, live.wrong)
        self.refresh()

    def _on_finished(self, _results) -> None:
        self.view.show_progress((), {})
        self.refresh()


class CpuTestSection(QWidget):
    """The test's header (what to run, Start, what it will do), and under
    it the picture with the cores or the result beside it."""

    # Whether a test is under way: the other tests wait for it.
    running_changed = Signal(bool)

    def __init__(self, palette: Palette, prefs: Preferences, parent=None,
                 run: Optional[CpuTestRun] = None):
        """`run`: the window's, which outlives this section; without one,
        its own."""
        super().__init__(parent)
        self._p = palette
        self._prefs = prefs
        self._run = run if run is not None else CpuTestRun(self)
        self._allowed: tuple[int, ...] = ()
        self._types: tuple = ()
        self._snapshot = None
        self._blocked: Optional[str] = None
        self._warned: tuple[str, ...] = ()
        self._after: Optional[Notice] = None
        self._before: Optional[Notice] = None
        self._scroll = None
        self.big: Optional[RenderWindow] = None

        m = theme.METRICS
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(m.section_gap)
        self.header = self._build_header()
        column.addWidget(self.header)

        self.view = RenderView(palette)
        self.view.set_teaser(teaser_image(), _("cputest.teaser"))
        side = QWidget()
        inside = QVBoxLayout(side)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(m.section_gap)
        self.cores_panel = CoresPanel(palette, prefs)
        self.result_panel = ResultPanel(palette, prefs)
        self.result_panel.hide()
        self._after_box = QVBoxLayout()
        self._after_box.setSpacing(6)
        inside.addWidget(self.cores_panel)
        inside.addWidget(self.result_panel)
        inside.addLayout(self._after_box)
        # Beside the picture, the cores two by two.
        self.stage = Stage(self.view, side, functools.partial(self.cores_panel.width_for, 2))
        column.addWidget(self.stage)
        self.header.installEventFilter(self)

        self._run.progressed.connect(self._on_progress)
        self._run.phase_started.connect(self._on_phase)
        self._run.finished.connect(self._on_finished)
        self._describe()
        if self._run.picture is not None:
            self.view.set_picture(self._run.picture, self._run.tile)
        if self._run.running:
            self._show_running()
            if self._run.cancelling:
                self._cancel()
            else:
                self._on_progress(())
        elif self._run.results:
            self._show_results(tuple(self._run.results))

    # -- building ------------------------------------------------------------

    def _build_header(self) -> Card:
        card = Card()
        m = theme.METRICS
        self.captions: list[QLabel] = []
        title = QLabel(_("cputest.title"))
        title.setObjectName("Headline")
        title.setWordWrap(True)
        intro = QLabel(_("cputest.intro"))
        intro.setObjectName("Subhead")
        intro.setWordWrap(True)

        self.test_box = ElidingComboBox()
        self.test_box.addItem(_("cputest.test.render"), "render")
        self.test_box.addItem(_("cputest.test.real"), "real")
        later = self.test_box.model().item(1)
        later.setEnabled(False)
        later.setToolTip(_("cputest.test.real.tip"))
        self.threads_box = ElidingComboBox()
        for threads in (cputest.ALL, cputest.ONE, cputest.BOTH):
            self.threads_box.addItem(render.cpu_test_threads(threads), threads)
        self.length_box = ElidingComboBox()
        for seconds in cputest.DURATIONS:
            self.length_box.addItem(render.cpu_test_length(seconds), seconds)
        self.length_box.setCurrentIndex(cputest.DURATIONS.index(cputest.STANDARD_S))
        for box in (self.threads_box, self.length_box):
            box.activated.connect(self._describe)

        self.options = options = FoldingRow()
        for caption, box in (("cputest.option.test", self.test_box),
                             ("cputest.option.threads", self.threads_box),
                             ("cputest.option.length", self.length_box)):
            pair = QWidget()
            inside = QHBoxLayout(pair)
            inside.setContentsMargins(0, 0, 8, 0)
            inside.setSpacing(6)
            inside.addWidget(self._caption(caption))
            inside.addWidget(box)
            options.add_widget(pair)
        options.add_stretch(1)
        options.folded_changed.connect(self._align_captions)
        self.big_button = Button(_("cputest.button.big"))
        self.big_button.setObjectName("GhostButton")
        self.big_button.clicked.connect(self.show_big)
        self.run_button = Button(_("cputest.button.run"))
        self.run_button.setObjectName("Primary")
        self.run_button.clicked.connect(self.start)
        self.cancel_button = Button(_("bench.button.cancel"))
        self.cancel_button.setObjectName("Danger")
        self.cancel_button.clicked.connect(self._cancel)
        self.cancel_button.hide()
        # The two buttons fold together, on one line.
        buttons = QWidget()
        pair = QHBoxLayout(buttons)
        pair.setContentsMargins(0, 0, 0, 0)
        pair.setSpacing(6)
        for button in (self.big_button, self.run_button, self.cancel_button):
            pair.addWidget(button)
        options.add_widget(buttons)
        same_height(self.test_box, self.threads_box, self.length_box, self.big_button,
                    self.run_button, self.cancel_button)

        self.about = QLabel("")
        self.about.setObjectName("Muted")
        self.about.setWordWrap(True)
        self.about.setFont(ui_font(m.base_pt))
        self._before_box = QVBoxLayout()
        self._before_box.setSpacing(6)
        self.blocked_note = QLabel("")
        self.blocked_note.setObjectName("Muted")
        self.blocked_note.setWordWrap(True)
        self.blocked_note.hide()
        self.progress = ProgressLine()
        self.progress.label.setFont(ui_font(m.base_pt))
        self.progress.hide()

        air = card.body.spacing()
        card.body.addWidget(title)
        rows = QVBoxLayout()
        rows.setSpacing(2 * air)
        rows.addWidget(intro)
        rows.addWidget(options)
        card.body.addLayout(rows)
        card.body.addSpacing(m.card_gap)
        card.body.addWidget(Divider())
        card.body.addSpacing(m.card_gap)
        card.body.addWidget(self.about)
        card.body.addLayout(self._before_box)
        card.body.addWidget(self.blocked_note)
        card.body.addWidget(self.progress)
        return card

    def _caption(self, key: str) -> QLabel:
        label = QLabel(_(key))
        label.setObjectName("Muted")
        label.setFont(ui_font(theme.METRICS.base_pt))
        self.captions.append(label)
        return label

    def _align_captions(self, *_folded) -> None:
        """In a column, every choice starts at the same place."""
        widest = (max(c.sizeHint().width() for c in self.captions)
                  if self.options.folded else 0)
        for caption in self.captions:
            caption.setMinimumWidth(widest)

    # -- fitting the window --------------------------------------------------

    def follow(self, scroll) -> None:
        """Keep the picture within the height `scroll`'s viewport shows."""
        self._scroll = scroll
        scroll.viewport().installEventFilter(self)
        self._fit()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.Resize:
            self._fit()
        return False

    def _fit(self) -> None:
        if self._scroll is None:
            return
        m = theme.METRICS
        room = (self._scroll.viewport().height() - 2 * m.page_margin
                - self.header.height() - m.section_gap)
        self.stage.set_room(max(room, self.view.minimumSizeHint().height()))

    # -- choosing ------------------------------------------------------------

    def plans(self, allowed: Optional[Sequence[int]] = None) -> tuple[cputest.Plan, ...]:
        """The runs the choices make, on the CPUs this process may use, or
        on `allowed`."""
        if allowed is None:
            module = cputest.native_module()
            allowed = tuple(module.allowed_cpus()) if module is not None else self._allowed
        return cputest.make_plans(allowed, self.threads_box.currentData(),
                                  self.length_box.currentData(), types=self._types)

    def _describe(self, *_index) -> None:
        """What the choices will do, in a line, and what would spoil it. Of
        the CPUs the snapshot has: the machine it describes."""
        plans = self.plans(self._allowed) if self._allowed else self.plans()
        count = len(plans[0].cpus) if plans else 0
        one = next((plan.cpus[0] for plan in plans if plan.threads == cputest.ONE and plan.cpus),
                   None)
        self.about.setText(render.cpu_test_about(self.threads_box.currentData(),
                                                 self.length_box.currentData(), count, one))
        self._warn_before()

    def _warn_before(self) -> None:
        codes = () if self.running else cputest.warnings_before(self._snapshot)
        usage = self._snapshot.cpu.usage_percent if self._snapshot is not None else None
        body = "\n".join(render.cpu_test_warning(code, usage) for code in codes)
        if codes != self._warned:
            self._warned = codes
            if self._before is not None:
                self._before.deleteLater()
                self._before = None
            if codes:
                self._before = Notice(_("cputest.warn.title"), body)
                self._before_box.addWidget(self._before)
        elif self._before is not None:
            label = self._before.findChild(QLabel, "NoticeBody")
            if label is not None and label.text() != body:
                label.setText(body)

    # -- running -------------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._run.running

    def set_blocked(self, by: Optional[str]) -> None:
        """Another test is under way, called `by`, or none is."""
        self._blocked = by
        self.run_button.setEnabled(by is None and not self.running)
        self.blocked_note.setText("" if by is None else _("bench.tabs.busy").format(test=by))
        self.blocked_note.setVisible(by is not None)

    def start(self) -> None:
        if self.running or not self.run_button.isEnabled():
            return
        if not self._run.start(self.plans()):
            return
        if self._run.picture is not None:
            self.view.set_picture(self._run.picture, self._run.tile)
        self._show_running()
        self.running_changed.emit(True)

    def _show_running(self) -> None:
        self.run_button.hide()
        self.cancel_button.setEnabled(True)
        self.cancel_button.show()
        for box in (self.test_box, self.threads_box, self.length_box):
            box.setEnabled(False)
        self.about.hide()
        self._warn_before()
        self.progress.show()
        self.progress.begin(_("bench.state.preparing"))
        self.result_panel.hide()
        self._clear_after()
        self.cores_panel.set_running(True)
        self.cores_panel.show()
        if self._snapshot is not None:
            self.cores_panel.apply(self._snapshot)

    def _cancel(self) -> None:
        self._run.cancel()
        self.cancel_button.setEnabled(False)
        self.progress.set_state(_("bench.state.cancelling"))

    def _on_phase(self, _index: int) -> None:
        if self._run.picture is not None:
            self.view.set_picture(self._run.picture, self._run.tile)
        self.cores_panel.set_running(True)

    def _on_progress(self, finished) -> None:
        live, plan = self._run.live, self._run.plan
        if live is None or plan is None:
            return
        self.view.show_progress(finished, live.active, live.wrong)
        if not self._run.cancelling:
            phase = plan.threads if len(self._run.plans) > 1 else None
            self.progress.set_state(render.cpu_test_progress(live, plan, phase),
                                    self._run.fraction(), percent=False)
        if self.cores_panel.isVisible():
            self.cores_panel.show_rate(live)

    def _on_finished(self, results) -> None:
        self.cancel_button.hide()
        self.run_button.show()
        self.run_button.setEnabled(self._blocked is None)
        for box in (self.test_box, self.threads_box, self.length_box):
            box.setEnabled(True)
        self.progress.hide()
        self.about.show()
        self.cores_panel.set_running(False)
        self.view.show_progress((), {}, self._run.live.wrong if self._run.live else {})
        if results:
            self._show_results(tuple(results))
        self._describe()
        self.running_changed.emit(False)

    def _show_results(self, results: tuple) -> None:
        self.result_panel.show_results(results)
        self.cores_panel.hide()
        self.result_panel.show()
        self._clear_after()
        codes = cputest.warnings_after(results[0])
        if codes:
            body = "\n".join(render.cpu_test_after(code, results[0]) for code in codes)
            self._after = Notice(_("cputest.after.title"), body)
            self._after_box.addWidget(self._after)

    def _clear_after(self) -> None:
        if self._after is not None:
            self._after.deleteLater()
            self._after = None

    # -- the big picture -----------------------------------------------------

    def show_big(self) -> None:
        if self.big is None:
            self.big = RenderWindow(self._p, self._run, self.captions_now)
            self.big.destroyed.connect(self._big_gone)
            # It writes what this section says: it goes when this does.
            self.destroyed.connect(self.big.close)
            self.big.resize(self.window().size())
        self.big.show()
        self.big.raise_()
        self.big.activateWindow()

    def _big_gone(self, *_args) -> None:
        self.big = None

    def captions_now(self) -> tuple[str, str]:
        """What the big picture says over it: the test, top left; the time,
        the rate and the temperature, or the result, at the bottom."""
        plan, live = self._run.plan, self._run.live
        top = _("cputest.big.title")
        if plan is not None:
            threads = len(plan.cpus)
            top = f"{top} · {render.counted('cputest.what.threads', threads, n=threads)}"
        if self._run.running and live is not None and plan is not None:
            parts = [render.cpu_test_progress(live, plan), render.rays_per_second(live.rays_per_s)]
            if self._snapshot is not None and self._snapshot.cpu.temperature_c is not None:
                parts.append(render.temperature_whole(self._snapshot.cpu.temperature_c,
                                                      self._prefs.fahrenheit))
            return top, " · ".join(parts)
        result = self._run.result
        if result is not None:
            bottom = render.cpu_test_outcome(result)
            if result.measured:
                bottom = f"{bottom} · {render.rays_per_second(result.rays_per_s)}"
            return top, bottom
        return top, ""

    # -- the window's snapshots ----------------------------------------------

    def apply(self, snapshot) -> None:
        self._snapshot = snapshot
        self._types = tuple(snapshot.cpu.types)
        allowed = tuple(sorted(cpu for core_type in self._types for cpu in core_type.cpus))
        if allowed != self._allowed:
            self._allowed = allowed
            self._describe()
        else:
            self._warn_before()
        if self.cores_panel.isVisible():
            self.cores_panel.apply(snapshot)
        if self.big is not None:
            self.big.refresh()

    def stop(self) -> None:
        self._run.cancel()
        if self.big is not None:
            self.big.close()
