"""What a version brought, over the window: after an update, every version
it skipped, and from the sidebar's version, this one and those before it.

A card on a veil inside the window, not a window of its own: it can't end
up behind another or be placed away from Silux. It closes with its ×, with
«Cerrar», with Esc and with a click on the veil.
"""

from __future__ import annotations

from typing import Optional, Sequence

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import (
    QFontDatabase,
    QFontMetrics,
    QKeySequence,
    QPainter,
    QShortcut,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QTextBrowser,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import render, system_env, updates
from ..changelog import Entry
from ..i18n import _
from . import icons, theme
from .labels import Label
from .theme import Palette, ui_font
from .widgets import Button

# The card's width, in average characters of the text: a line that reads.
CARD_CHARACTERS = 64
# How much of the window's height the card may take, and the lines of text it
# keeps at least, however short its notes.
CARD_HEIGHT_SHARE = 0.82
MIN_LINES = 6


class WhatsNew(QWidget):
    """The veil over the whole window, and the card in its middle."""

    def __init__(self, entries: Sequence[Entry], palette: Palette, window: QWidget):
        super().__init__(window)
        self._p = palette
        self.entries = tuple(entries)
        m = theme.METRICS
        self.card = QFrame(self)
        self.card.setObjectName("Card")
        # With its box, as Home's: over the window it is what keeps the page
        # under it from showing through.
        self.card.setProperty("keepcard", True)
        column = QVBoxLayout(self.card)
        column.setContentsMargins(m.card_pad_h, m.card_pad_v, m.card_pad_h, m.card_pad_v)
        column.setSpacing(m.card_gap)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        single = len(self.entries) == 1
        self.title = Label(_("whatsnew.title").format(version=render.version(
            self.entries[0].version)) if single else _("whatsnew.title.many"))
        self.title.setObjectName("Headline")
        self.title.setWordWrap(True)
        titles.addWidget(self.title)
        self.date = Label(render.day(self.entries[0].day) if single else "")
        self.date.setObjectName("Muted")
        self.date.setFont(ui_font(m.base_pt))
        self.date.setVisible(single)
        titles.addWidget(self.date)
        head.addLayout(titles, 1)
        self.close_button = QToolButton()
        self.close_button.setAutoRaise(True)
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.setToolTip(_("whatsnew.close"))
        side = QFontMetrics(ui_font(m.base_pt)).height()
        self.close_button.setIconSize(QSize(side, side))
        self.close_button.setIcon(icons.foot_icon("close", palette.muted, side))
        self.close_button.clicked.connect(self.close)
        head.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)
        column.addLayout(head)

        self.text = QTextBrowser()
        self.text.setFrameShape(QFrame.Shape.NoFrame)
        # A link opens with the system's environment, as everything Silux
        # launches; Qt's own would carry the AppImage's.
        self.text.setOpenLinks(False)
        self.text.anchorClicked.connect(self._open_link)
        self.text.setFont(ui_font(m.base_pt))
        self._fill(self.text, single)
        column.addWidget(self.text, 1)

        foot = QHBoxLayout()
        self.github = Button(_("whatsnew.github"))
        self.github.setObjectName("GhostButton")
        self.github.clicked.connect(self._open_release)
        self.close_text = Button(_("whatsnew.close"))
        self.close_text.setObjectName("Primary")
        self.close_text.clicked.connect(self.close)
        foot.addWidget(self.github)
        foot.addStretch(1)
        foot.addWidget(self.close_text)
        column.addLayout(foot)

        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, self.close)
        window.installEventFilter(self)
        self.setGeometry(window.rect())
        self._place_card()

    def _fill(self, browser: QTextBrowser, single: bool) -> None:
        """Each version's notes, newest first; with several, each under its
        version and its day, in grey."""
        parts = []
        emoji = has_emoji_font()
        for entry in self.entries:
            # The version a level under the card's title, and its sections
            # a level under it (`render.changelog_markdown`).
            if not single:
                parts.append(f"### {render.version(entry.version)}\n\n{render.day(entry.day)}")
            parts.append(render.changelog_markdown(entry.body, emoji))
        document = browser.document()
        document.setDocumentMargin(0)
        document.setMarkdown("\n\n".join(parts))
        if not single:
            days = {render.day(entry.day) for entry in self.entries}
            grey = QTextCharFormat()
            grey.setForeground(self._p.q("muted"))
            block = document.begin()
            while block.isValid():
                if block.text() in days:
                    cursor = QTextCursor(block)
                    cursor.select(QTextCursor.SelectionType.BlockUnderCursor)
                    cursor.mergeCharFormat(grey)
                block = block.next()
        browser.moveCursor(QTextCursor.MoveOperation.Start)

    def _open_release(self) -> None:
        system_env.open_path(f"{updates.RELEASES_URL}/tag/{self.entries[0].version}")

    def _open_link(self, url) -> None:
        system_env.open_path(url.toString())

    def _place_card(self) -> None:
        """As tall as its text, from `MIN_LINES` of it up to its share of
        the window; only past that does the text scroll. Measured as laid
        out: estimated, the text wrapped to more lines than counted and a
        line of it took a scroll bar."""
        line = QFontMetrics(ui_font(theme.METRICS.base_pt)).height()
        average = QFontMetrics(ui_font(theme.METRICS.base_pt)).averageCharWidth()
        margin = 2 * theme.METRICS.page_margin
        width = min(CARD_CHARACTERS * average, self.width() - margin)
        tallest = min(round(self.height() * CARD_HEIGHT_SHARE), self.height() - margin)
        self.card.setGeometry(0, 0, width, tallest)
        self.card.layout().activate()
        # What the card spends on its title, buttons and margins, and what
        # its text asks for at the width it has.
        chrome = tallest - self.text.viewport().height()
        text = round(self.text.document().size().height())
        height = max(min(chrome + text, tallest), min(chrome + MIN_LINES * line, tallest))
        self.card.setGeometry((self.width() - width) // 2, (self.height() - height) // 2,
                              width, height)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        # Seen, its text has the width it wraps to.
        self._place_card()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.Resize and watched is self.parentWidget():
            self.setGeometry(watched.rect())
            self._place_card()
        return False

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if not self.card.geometry().contains(event.position().toPoint()):
            self.close()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), theme.VEIL)
        painter.end()

    def closeEvent(self, event) -> None:  # noqa: N802
        self.parentWidget().removeEventFilter(self)
        self.deleteLater()
        super().closeEvent(event)


def has_emoji_font() -> bool:
    """Whether the system has a font of emoji for the sections' (🚀 ✨ 🐛
    ⚠️); without one they come out as boxes, and the sections go without."""
    return any("emoji" in family.lower() for family in QFontDatabase.families())


def show(entries: Sequence[Entry], palette: Palette, window: QWidget) -> Optional[WhatsNew]:
    """The card over `window` with `entries`; nothing without any."""
    if not entries:
        return None
    card = WhatsNew(entries, palette, window)
    card.show()
    card.raise_()
    card.setFocus()
    return card
