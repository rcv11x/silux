"""The first time Silux opens: how to see it, the report, the menu entry,
updates and permissions.

Three screens and a button to skip them. What the system already says comes
chosen: its language, and the desktop's theme. Each choice goes through the
same path as Settings, so the window behind changes as it is picked. Nothing
is written to the system unless the menu switch is turned on and «Start»
pressed; and permissions are only explained, never asked for.
"""

from __future__ import annotations

import dataclasses
from typing import Optional

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from .. import desktop, i18n
from ..i18n import _
from ..settings import Preferences
from . import theme
from .labels import Label
from .pages.settings import ACCENT_NAMES, FONT_SCALES, THEMES, Interruptor
from .theme import Palette, ui_font
from .widgets import Button, ElidingComboBox, clear_layout


def can_add_to_menu() -> bool:
    """Whether this copy can put itself in the applications menu, and isn't
    there yet."""
    launcher = desktop.current_launcher()
    return bool(launcher.command) and not desktop.in_menu(launcher.app_id)


class _Screens(QWidget):
    """One screen at a time, as tall as the one on show: a QStackedWidget
    measures its height with all of them."""

    def __init__(self):
        super().__init__()
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._screens: list[QWidget] = []
        self._current = 0

    def addWidget(self, screen: QWidget) -> None:  # noqa: N802
        screen.setVisible(not self._screens)
        self._screens.append(screen)
        self._layout.addWidget(screen)

    def setCurrentIndex(self, index: int) -> None:  # noqa: N802
        self._current = index
        # Hidden first: showing one lays out the window at once, and with
        # two on show its minimum height would be both.
        for number, screen in enumerate(self._screens):
            if number != index:
                screen.hide()
        self._screens[index].show()
        # Until the next turn of the event loop, the heights cached are the
        # ones from before.
        self._layout.invalidate()
        self.updateGeometry()

    def currentIndex(self) -> int:  # noqa: N802
        return self._current


class WelcomeDialog(QDialog):
    """A dialog of the main window, with the system's title bar: being its
    child is what lets the compositor centre it over the window (on Wayland
    a program can't place its own windows), and the bar what lets it be
    dragged and closed. Without a frame, to draw its own corners, it came
    out in a corner of the screen on a large window. Not modal: a window
    manager that leaves it in bad shape doesn't leave Silux unusable."""

    changed = Signal(object)           # Preferences, as they are picked
    report_requested = Signal()        # «Enviar mi informe», over this dialog

    def __init__(self, prefs: Preferences, palette: Palette,
                 parent: Optional[QWidget] = None, page: int = 0):
        super().__init__(parent)
        self.setObjectName("Welcome")
        self._prefs = prefs
        self._p = palette
        self._page = page
        self._menu_offered = can_add_to_menu()
        # Whether «Start» was pressed with the menu switch on.
        self.menu_wanted = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        panel = QFrame()
        panel.setObjectName("WelcomePanel")
        outer.addWidget(panel)
        self._root = QVBoxLayout(panel)
        self._build()

    def kept_from_elsewhere(self, prefs: Preferences) -> None:
        """Preferences the window changed: kept at once, or its next choice
        saved the old ones back; its switch set to them without sending
        anything. Not rebuilt: what needs that (a language, a theme) the
        window rebuilds after the signal that brought it."""
        self._prefs = prefs
        switch = self.updates_switch
        if switch.isChecked() != prefs.check_updates:
            switch.blockSignals(True)
            switch.setChecked(prefs.check_updates)
            switch.blockSignals(False)

    def rebuild(self, prefs: Preferences, palette: Palette) -> None:
        """Again, in the language and the theme just picked."""
        self._prefs, self._p = prefs, palette
        self._page = self.pages.currentIndex()
        menu_on = self.menu_switch.isChecked() if self.menu_switch is not None else False
        self._build()
        if self.menu_switch is not None:
            self.menu_switch.setChecked(menu_on)

    # -- building -----------------------------------------------------------

    def _build(self) -> None:
        clear_layout(self._root)
        m = theme.METRICS
        self.setWindowTitle(_("welcome.window"))
        self._root.setContentsMargins(m.page_margin + 8, m.page_margin + 6,
                                      m.page_margin + 8, m.page_margin + 4)
        self.setMinimumWidth(QFontMetrics(ui_font(m.base_pt)).horizontalAdvance("M") * 34)
        self.pages = _Screens()
        self.pages.addWidget(self._first())
        self.pages.addWidget(self._report())
        self.pages.addWidget(self._second())
        self._root.addWidget(self.pages)
        self._go(self._page)

    def _title(self, text: str) -> QLabel:
        label = Label(text)
        label.setObjectName("Headline")
        label.setWordWrap(True)
        return label

    def _paragraph(self, text: str) -> QLabel:
        label = Label(text)
        label.setWordWrap(True)
        label.setObjectName("Muted")
        label.setFont(ui_font(theme.METRICS.base_pt))
        return label

    def _buttons(self, left: tuple[str, object], right: tuple[str, object]) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(0, theme.METRICS.card_gap, 0, 0)
        back = Button(left[0])
        back.clicked.connect(left[1])
        forward = Button(right[0])
        forward.setObjectName("Primary")
        forward.setDefault(True)
        forward.clicked.connect(right[1])
        row.addWidget(back)
        row.addStretch(1)
        row.addWidget(forward)
        self._last_buttons = (back, forward)
        return row

    def _combo(self, options, current: str) -> QComboBox:
        box = ElidingComboBox()
        box.setFont(ui_font(theme.METRICS.base_pt))
        for label, value in options:
            box.addItem(label, value)
        box.setCurrentIndex(max(0, box.findData(current)))
        box.currentIndexChanged.connect(self._pick)
        return box

    def _first(self) -> QWidget:
        m = theme.METRICS
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(m.card_gap + 4)
        layout.addWidget(self._title(_("welcome.title")))

        dark = theme.system_prefers_dark(QApplication.instance())
        system = (f'{_("opt.theme.system")} '
                  f'({_("welcome.theme.dark" if dark else "welcome.theme.light")})')
        themes = [(system if value == "system" else _(key), value) for key, value in THEMES]
        self.language_box = self._combo(list((name, code) for code, name
                                             in i18n.available().items()),
                                        self._prefs.language)
        self.theme_box = self._combo(themes, self._prefs.theme)
        self.accent_box = self._combo([(_(key), value) for key, value in ACCENT_NAMES],
                                      self._prefs.accent)
        self.font_box = self._combo([(_(key), value) for key, value in FONT_SCALES],
                                    self._prefs.font_scale)
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(m.card_gap)
        for row, (key, box) in enumerate((("welcome.language", self.language_box),
                                          ("welcome.theme", self.theme_box),
                                          ("welcome.accent", self.accent_box),
                                          ("welcome.font", self.font_box))):
            name = Label(_(key))
            name.setFont(ui_font(m.base_pt))
            grid.addWidget(name, row, 0)
            grid.addWidget(box, row, 1)
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)
        layout.addWidget(self._paragraph(_("welcome.later")))
        layout.addStretch(1)
        layout.addLayout(self._buttons((_("welcome.skip"), self.reject),
                                       (_("welcome.next"), lambda: self._go(1))))
        self.skip_button, self.next_button = self._last_buttons
        return page

    def _report(self) -> QWidget:
        """What the report holds, and the button to send it now."""
        m = theme.METRICS
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(m.card_gap + 4)
        layout.addWidget(self._title(_("welcome.report.title")))
        layout.addWidget(self._paragraph(_("welcome.report")))
        self.report_button = Button(_("settings.report.send"))
        self.report_button.clicked.connect(self.report_requested.emit)
        row = QHBoxLayout()
        row.addWidget(self.report_button)
        row.addStretch(1)
        layout.addLayout(row)
        layout.addStretch(1)
        layout.addLayout(self._buttons((_("welcome.back"), lambda: self._go(0)),
                                       (_("welcome.next"), lambda: self._go(2))))
        self.report_back_button, self.report_next_button = self._last_buttons
        return page

    def _second(self) -> QWidget:
        m = theme.METRICS
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(m.card_gap + 4)
        layout.addWidget(self._title(_("welcome.before.title")))

        self.menu_switch: Optional[Interruptor] = None
        if self._menu_offered:
            row = QHBoxLayout()
            texts = QVBoxLayout()
            texts.setSpacing(2)
            name = Label(_("welcome.menu"))
            name.setFont(ui_font(m.base_pt))
            texts.addWidget(name)
            texts.addWidget(self._paragraph(_("welcome.menu.help")))
            row.addLayout(texts, 1)
            self.menu_switch = Interruptor(self._p)
            row.addWidget(self.menu_switch, 0, Qt.AlignmentFlag.AlignVCenter)
            layout.addLayout(row)

        # Applied as it is switched, like the choices of the first screen.
        row = QHBoxLayout()
        name = Label(_("settings.updates.label"))
        name.setFont(ui_font(m.base_pt))
        name.setWordWrap(True)
        row.addWidget(name, 1)
        self.updates_switch = Interruptor(self._p)
        self.updates_switch.setChecked(self._prefs.check_updates)
        self.updates_switch.toggled.connect(self._pick)
        row.addWidget(self.updates_switch, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(row)

        permissions = Label(_("welcome.permissions.title"))
        permissions.setFont(ui_font(m.base_pt, QFont.Weight.DemiBold))
        layout.addWidget(permissions)
        layout.addWidget(self._paragraph(_("welcome.permissions")))
        layout.addStretch(1)
        layout.addLayout(self._buttons((_("welcome.back"), lambda: self._go(1)),
                                       (_("welcome.start"), self._start)))
        self.back_button, self.start_button = self._last_buttons
        return page

    # -- what the user does -------------------------------------------------

    def _go(self, page: int) -> None:
        """To that screen, the dialog as tall as what it holds."""
        self.pages.setCurrentIndex(page)
        self._fit()

    def _fit(self) -> None:
        """As tall as what is on show now, and never less."""
        layout = self.layout()
        layout.activate()
        width = max(self.width() if self.isVisible() else self.sizeHint().width(),
                    self.minimumWidth())
        height = layout.totalHeightForWidth(width)
        if height < 0:
            height = layout.totalSizeHint().height()
        if (height, height) == (self.minimumHeight(), self.height()):
            return
        # As its minimum too: a window manager that gives it less than it
        # asks (a tiling one's rule) left a strip with only the title bar.
        self.setMinimumHeight(height)
        self.resize(width, height)

    def event(self, event) -> bool:
        # Whatever changes what it holds asks for a layout: screens built
        # again while on show (Qt shows them a turn later, and measured
        # before that they were nothing), a new style, a new font. It fits
        # then, whichever choice caused it.
        handled = super().event(event)
        if event.type() == QEvent.Type.LayoutRequest and hasattr(self, "pages"):
            self._fit()
        return handled

    def _pick(self, *_args) -> None:
        prefs = dataclasses.replace(
            self._prefs, language=self.language_box.currentData(),
            theme=self.theme_box.currentData(), accent=self.accent_box.currentData(),
            font_scale=self.font_box.currentData(),
            check_updates=self.updates_switch.isChecked()).normalized()
        if prefs != self._prefs:
            self._prefs = prefs
            self.changed.emit(prefs)

    def _start(self) -> None:
        self.menu_wanted = self.menu_switch is not None and self.menu_switch.isChecked()
        self.accept()
