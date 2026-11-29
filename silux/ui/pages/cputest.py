"""The processor test in Performance, as a preview: the picture as it is
rendered, a frame on the tile each CPU has in hand, and the rate of the
moment. No score yet: there is no reference to set it against.
"""

from __future__ import annotations

import threading
from typing import Optional

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QLabel

from ... import cputest, render
from ...i18n import _
from ..renderview import RenderView
from ..theme import Palette
from ..widgets import Button, Card, FoldingRow

# How long the preview runs, on every thread.
PREVIEW_SECONDS = 60.0


class CpuTestRun(QObject):
    """A processor test under way, apart from the card that shows it.

    The window rebuilds its pages when the theme, the font or the language
    change; the test, in a child process, carries on, and the new card picks
    it up here, with its picture, which is in the shared memory.
    """

    # The tiles finished since the last report.
    progressed = Signal(object)
    # The result.
    finished = Signal(object)
    # From the thread that reads the child, to this one.
    _message = Signal(object)
    _done = Signal(object)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self.plan: Optional[cputest.Plan] = None
        self.live: Optional[cputest.Live] = None
        # One picture for the window's whole life: the card's image is over
        # its memory, so it is cleared for a new test, never replaced.
        self.picture: Optional[cputest.Picture] = None
        self.tile = 0
        self.result: Optional[cputest.Result] = None
        # The latest of the window's snapshots, and the conditions of the
        # test under way, which follow them.
        self._snapshot = None
        self._watch: Optional[cputest.Watch] = None
        self._message.connect(self._on_message)
        self._done.connect(self._on_done)

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def cancelling(self) -> bool:
        return self.running and self._stop.is_set()

    def start(self, plan: cputest.Plan) -> bool:
        if self.running:
            return False
        self._stop.clear()
        self.plan = plan
        self.result = None
        self.live = None
        self._watch = cputest.Watch(self._snapshot)
        module = cputest.native_module()
        if module is not None:
            info = module.cpu_info()
            self.tile = info["tile"]
            self._prepare_picture(info["width"], info["height"])
            tiles = -(-info["width"] // self.tile) * -(-info["height"] // self.tile)
            self.live = cputest.Live(plan.cpus, tiles)
        picture = self.picture if module is not None else None

        def work() -> None:
            self._done.emit(cputest.run(plan, self._message.emit, self._stop, picture))

        self._thread = threading.Thread(target=work, daemon=True)
        self._thread.start()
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

    def _on_done(self, result: cputest.Result) -> None:
        self._thread = None
        if self._watch is not None:
            result = self._watch.apply(result)
            self._watch = None
        self.result = result
        if result.measured:
            cputest.append_history(result)
        self.finished.emit(result)


class CpuTestCard(Card):
    """The test's row, Start or Cancel and how it goes, and the picture."""

    # Whether a test is under way: the other tests wait for it.
    running_changed = Signal(bool)

    def __init__(self, palette: Palette, parent=None, run: Optional[CpuTestRun] = None):
        """`run`: the window's, which outlives this card; without one, its own."""
        super().__init__(_("cputest.title"), parent)
        self._run = run if run is not None else CpuTestRun(self)
        self._allowed: tuple[int, ...] = ()
        self._types: tuple = ()

        intro = QLabel(_("cputest.intro"))
        intro.setObjectName("Muted")
        intro.setWordWrap(True)
        self.body.addWidget(intro)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.blocked_note = QLabel("")
        self.blocked_note.setObjectName("Muted")
        self.blocked_note.setWordWrap(True)
        self.blocked_note.hide()
        self.run_button = Button(_("cputest.button.run"))
        self.run_button.setObjectName("Primary")
        self.run_button.clicked.connect(self.start)
        self.cancel_button = Button(_("bench.button.cancel"))
        self.cancel_button.setObjectName("Danger")
        self.cancel_button.clicked.connect(self._cancel)
        self.cancel_button.hide()
        row = FoldingRow()
        row.add_widget(self.status, 1)
        row.add_widget(self.blocked_note, 1)
        row.add_widget(self.run_button)
        row.add_widget(self.cancel_button)
        self.body.addWidget(row)

        self.view = RenderView(palette)
        self.view.hide()
        self.body.addWidget(self.view)

        self._run.progressed.connect(self._on_progress)
        self._run.finished.connect(self._on_finished)
        if self._run.picture is not None:
            self.view.set_picture(self._run.picture, self._run.tile)
            self.view.show()
        if self._run.running:
            self._show_running()
            if self._run.cancelling:
                self._cancel()
            elif self._run.live is not None:
                self._on_progress(())
        elif self._run.result is not None:
            self.status.setText(render.cpu_test_outcome(self._run.result))

    # -- running -------------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._run.running

    def set_blocked(self, by: Optional[str]) -> None:
        """Another test is under way, called `by`, or none is."""
        self.run_button.setEnabled(by is None and not self.running)
        self.blocked_note.setText("" if by is None else _("bench.tabs.busy").format(test=by))
        self.blocked_note.setVisible(by is not None)

    def plan(self) -> cputest.Plan:
        module = cputest.native_module()
        allowed = tuple(module.allowed_cpus()) if module is not None else self._allowed
        return cputest.make_plan(allowed, cputest.ALL, PREVIEW_SECONDS, types=self._types,
                                 report=True)

    def start(self) -> None:
        if self.running or not self.run_button.isEnabled():
            return
        if not self._run.start(self.plan()):
            return
        if self._run.picture is not None:
            self.view.set_picture(self._run.picture, self._run.tile)
            self.view.show()
        self._show_running()
        self.running_changed.emit(True)

    def _show_running(self) -> None:
        self.run_button.hide()
        self.cancel_button.setEnabled(True)
        self.cancel_button.show()
        self.status.setText(_("bench.state.preparing"))

    def _cancel(self) -> None:
        self._run.cancel()
        self.cancel_button.setEnabled(False)
        self.status.setText(_("bench.state.cancelling"))

    def _on_progress(self, finished) -> None:
        live, plan = self._run.live, self._run.plan
        if live is None or plan is None:
            return
        self.view.show_progress(finished, live.active)
        if not self._run.cancelling:
            self.status.setText(render.cpu_test_live(live, plan))

    def _on_finished(self, result: cputest.Result) -> None:
        self.cancel_button.hide()
        self.run_button.show()
        self.run_button.setEnabled(True)
        self.view.show_progress((), {})
        self.view.update()
        self.status.setText(render.cpu_test_outcome(result))
        self.running_changed.emit(False)

    def apply(self, snapshot) -> None:
        """Which CPUs there are, for a window without the native module."""
        self._types = tuple(snapshot.cpu.types)
        self._allowed = tuple(sorted(cpu for core_type in self._types for cpu in core_type.cpus))

    def stop(self) -> None:
        self._run.cancel()
