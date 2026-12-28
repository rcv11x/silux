"""«About Silux», the sidebar's last entry: which version this is, who makes it
and on what, whom it thanks, where people talk about it and whose data it
carries.

It says nothing of the machine: it stays out of the report, of «Copy as text»
and of the JSON (`full_report.FUERA`).
"""

from __future__ import annotations

import html
import math
import pathlib
import platform
from typing import Optional

import PySide6
from PySide6.QtCore import Qt, Signal, qVersion
from PySide6.QtGui import QColor, QTextCursor, QTextDocument
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QTextBrowser, QVBoxLayout, QWidget

from ... import __version__, build_id, db, logfile, render, system_env, updates
from ...i18n import _
from .. import theme
from ..labels import Label
from ..theme import Palette, ui_font
from ..widgets import Button, Card, Divider, Plegable, ResponsiveRow, ScrollPage

# The UniversoLinux Discord server, where Silux has its channel.
COMMUNITY_URL = "https://discord.gg/YEctcwHZCQ"
# The author's Ko-fi: only opened in the browser, nothing loaded from it.
COFFEE_URL = "https://ko-fi.com/rcv11x"

# Silux itself: its code, where to say that something is wrong and its licence.
CODE_URL = f"https://github.com/{updates.REPO}"
BUG_URL = f"{CODE_URL}/issues/new/choose"
LICENCE_URL = f"{CODE_URL}/blob/master/LICENSE"

# The names in these tables that are said in the interface's language.
TRANSLATED_NAMES = ("about.ai.name", "about.ctypes.name", "about.logos.name")
CREDITS = (
    ("rcv11x", "about.author"),
    ("about.ai.name", "about.ai"),
)

# The versions this copy runs on: an AppImage carries its own Python and Qt.
BUILT_WITH = (
    (f"Python {platform.python_version()}", "about.python"),
    ("Rust", "about.rust"),
    (f"PySide6 {PySide6.__version__} / Qt {qVersion()}", "about.qt"),
    ("about.ctypes.name", "about.ctypes"),
    ("polkit", "about.polkit"),
)

THIRD_PARTY = (
    ("libcpuid", "about.libcpuid"),
    ("CPU-X", "about.cpux"),
    ("Linux", "about.linux"),
    ("AMD", "about.amdcom"),
    ("Intel ARK", "about.ark"),
    ("cpuid", "about.cpuid"),
    ("hwdata", "about.hwdata"),
    ("smartmontools", "about.smartmontools"),
    ("OpenOCD", "about.openocd"),
    ("Mesa", "about.mesa"),
    ("libdrm", "about.libdrm"),
    ("it87", "about.it87"),
    ("PyO3", "about.pyo3"),
    ("about.logos.name", "about.logos"),
)

NOTICES = pathlib.Path(db.__file__).parent / "THIRD_PARTY_NOTICES.md"


def _paint_links(document: QTextDocument, color: str) -> None:
    """The links in the accent: Qt's own blue can't be read on the dark
    background. With Markdown, Qt fixes each link's colour as it reads the
    text, and neither the palette nor a style sheet changes it afterwards:
    each fragment has to be touched."""
    block = document.begin()
    while block.isValid():
        piece = block.begin()
        while not piece.atEnd():
            fragment = piece.fragment()
            style = fragment.charFormat()
            if style.isAnchor():
                cursor = QTextCursor(document)
                cursor.setPosition(fragment.position())
                cursor.setPosition(fragment.position() + fragment.length(),
                                   QTextCursor.MoveMode.KeepAnchor)
                style.setForeground(QColor(color))
                cursor.setCharFormat(style)
            piece += 1
        block = block.next()


class NoticesDialog(QDialog):
    """The licence notices of what Silux carries from others, whole."""

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(_("about.notices.button"))
        m = theme.METRICS
        column = QVBoxLayout(self)
        column.setContentsMargins(m.page_margin, m.page_margin, m.page_margin, m.page_margin)
        column.setSpacing(m.card_gap)
        self.text = QTextBrowser()
        # Through xdg-open with the system's environment, not the AppImage's.
        self.text.setOpenLinks(False)
        self.text.anchorClicked.connect(self._open)
        try:
            self.text.setMarkdown(NOTICES.read_text(encoding="utf-8"))
            _paint_links(self.text.document(), palette.accent)
        except OSError:
            self.text.setPlainText(_("about.notices.missing"))
        column.addWidget(self.text)
        close = Button(_("perm.explain.close"))
        close.clicked.connect(self.close)
        foot = QHBoxLayout()
        foot.addStretch(1)
        foot.addWidget(close)
        column.addLayout(foot)
        self.resize(760, 640)
        from ..dialogs import keep_readable
        keep_readable(self)

    def _open(self, url) -> None:
        if url.scheme() in ("http", "https"):
            system_env.open_path(url.toString())


class AboutPage(ScrollPage):

    whats_new_requested = Signal()

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._p = palette
        self._notices: Optional[NoticesDialog] = None
        self.compat_note: Optional[QLabel] = None
        m = theme.METRICS

        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root = QWidget()
        root.setObjectName("Root")
        self.setWidget(root)
        column = QVBoxLayout(root)
        column.setContentsMargins(m.page_margin, m.page_margin, m.page_margin, m.page_margin)
        column.setSpacing(m.section_gap)

        header = Card()
        self._add_version(header)
        column.addWidget(header)

        people = Card(_("about.card.people"))
        first = ResponsiveRow(min_item_width=220)
        first.add(self._block(_("about.credits"), CREDITS))
        first.add(self._block(_("about.builtwith"), BUILT_WITH))
        people.body.addWidget(first)
        second = ResponsiveRow(min_item_width=220)
        if names := db.thanks():
            box, self.thanks_names = self._named(_("about.thanks"), names,
                                                 html.escape(_("about.thanks.why")))
            second.add(box)
        if names := db.donors():
            # Who supports Silux, as each asked to be named, and where to
            # join them.
            box, self.donor_names = self._named(
                _("about.donors"), names,
                f'{html.escape(_("about.donors.why"))} {self._link(COFFEE_URL, "Ko-fi")}')
            second.add(box)
        second.add(self._community())
        people.body.addWidget(second)
        column.addWidget(people)

        column.addWidget(self._build_third_party())
        column.addStretch(1)

    # -- pieces ---------------------------------------------------------------

    @staticmethod
    def _label(text: str, name: str, size: Optional[int] = None,
               selectable: bool = False) -> QLabel:
        label = Label(text)
        label.setObjectName(name)
        label.setWordWrap(True)
        if size is not None:
            label.setFont(ui_font(size))
        if selectable:
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        return label

    def _link(self, url: str, text: str) -> str:
        return f'<a href="{url}" style="color: {self._p.info};">{html.escape(text)}</a>'

    @staticmethod
    def _opens_links(label: QLabel) -> QLabel:
        """Through xdg-open with the system's environment, not the
        AppImage's; with Tab and Enter as well as with the mouse."""
        label.setTextFormat(Qt.TextFormat.RichText)
        label.setOpenExternalLinks(False)
        # Only with a link in it: Tab would stop at a text with nothing to open.
        if "<a " in label.text():
            label.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse
                                          | Qt.TextInteractionFlag.LinksAccessibleByKeyboard)
        label.linkActivated.connect(system_env.open_path)
        return label

    def _add_version(self, card: Card) -> None:
        small = theme.METRICS.small_pt
        self.version_label = self._label(f"Silux {render.version(__version__)}", "Headline",
                                         selectable=True)
        card.body.addWidget(self.version_label)
        card.body.addWidget(self._label(_("about.tagline"), "Subhead"))
        # Which copy exactly this is, to copy: a capture of a fault already
        # fixed is otherwise looked into again from the start.
        self.build_label = self._label(build_id(), "Muted", small, selectable=True)
        self.build_label.setToolTip(_("app.build.tip"))
        self.build_label.setVisible(bool(build_id()))
        card.body.addWidget(self.build_label)
        self.whats_new_button = Button(_("sidebar.version.tip"))
        self.whats_new_button.clicked.connect(self.whats_new_requested)
        self.log_button = Button(_("about.log.button"))
        self.log_button.setToolTip(_("about.log.tip"))
        self.log_button.clicked.connect(self.open_log)
        row = QHBoxLayout()
        row.addWidget(self.whats_new_button)
        row.addWidget(self.log_button)
        row.addStretch(1)
        card.body.addLayout(row)
        # Why it didn't open, once asked.
        self.log_note = self._label("", "Muted", small, selectable=True)
        self.log_note.hide()
        card.body.addWidget(self.log_note)
        self.project_links = self._opens_links(self._label(" · ".join((
            self._link(LICENCE_URL, _("about.licence")),
            self._link(CODE_URL, _("about.code")),
            self._link(BUG_URL, _("about.bug")))), "", small))
        card.body.addWidget(self.project_links)
        # The two things that go on the network, both asked for or switched off.
        self.network_note = self._label(_("about.network"), "Muted", small)
        card.body.addWidget(self.network_note)
        if updates.is_trial():
            card.body.addWidget(self._label(_("about.trial"), "Muted", small))
        elif updates.asset_name() == updates.ARM:
            card.body.addWidget(self._label(_("about.arm"), "Muted", small))
        if updates.normal_would_run():
            self.compat_note = self._label(
                _("about.compat.normal").format(archivo=updates.NORMAL), "Muted", small)
            card.body.addWidget(self.compat_note)

    def _build_third_party(self) -> Card:
        m = theme.METRICS
        card = Card(_("about.card.data"))
        # Folded: a list as long as the rest of the page, which few open.
        self.third_party = Plegable(_("about.thirdparty.fold"))
        row = ResponsiveRow(min_item_width=220)
        size = math.ceil(len(THIRD_PARTY) / 3)
        for start in range(0, len(THIRD_PARTY), size):
            row.add(self._block(None, THIRD_PARTY[start:start + size]))
        self.third_party.body.addWidget(row)
        # What the processor table holds and where from, with the sources it
        # counts.
        self.db_info = self._label(self._database_text(), "Muted", m.small_pt, selectable=True)
        self.third_party.body.addWidget(self.db_info)
        card.body.addWidget(self.third_party)
        card.body.addWidget(Divider())
        # The whole notices, as the licences of what goes inside ask: in an
        # AppImage the file is in a temporary mount, and its path helps nobody.
        self.notices_button = Button(_("about.notices.button"))
        self.notices_button.clicked.connect(self.show_notices)
        foot = QHBoxLayout()
        foot.addWidget(self.notices_button)
        foot.addStretch(1)
        card.body.addLayout(foot)
        return card

    def open_log(self) -> None:
        why_not = logfile.open_it()
        self.log_note.setText(why_not or "")
        self.log_note.setVisible(bool(why_not))

    def show_notices(self) -> None:
        if self._notices is None:
            self._notices = NoticesDialog(self._p, self)
        self._notices.show()
        self._notices.raise_()

    @property
    def notices(self) -> Optional[NoticesDialog]:
        return self._notices

    @staticmethod
    def _database_text() -> str:
        if not db.available():
            return _("settings.db.none")
        data = db.load()
        counts = data.get("counts", {})
        sources = data.get("sources", {})
        # Each number with the source it comes from: they count different
        # things (rules, families, models, nodes) and do not add up.
        return _("settings.db.counts").format(
            intel=counts.get("x86_intel", 0),
            amd=counts.get("x86_amd", 0),
            arm=counts.get("arm_parts", 0),
            commit=sources.get("libcpuid", {}).get("commit", "?"),
            fecha=sources.get("libcpuid", {}).get("date", "?"),
            familias=counts.get("intel_family", 0),
            kernel=sources.get("linux", {}).get("tag", "?"),
            modelos=counts.get("amd_models", 0),
            nodos=counts.get("cpuid_nodes", 0),
            cpuid=sources.get("cpuid", {}).get("version", "?"),
            sockets=counts.get("sockets", 0),
            cpux=sources.get("cpu-x", {}).get("commit", "?"))

    @staticmethod
    def _column(title: Optional[str], top: int = 0) -> tuple[QWidget, QVBoxLayout]:
        box = QWidget()
        column = QVBoxLayout(box)
        # Room on the right: a line as long as its column read on into the
        # next one's.
        column.setContentsMargins(0, top, 2 * theme.METRICS.page_margin, 0)
        column.setSpacing(3)
        if title is not None:
            heading = Label(title)
            heading.setObjectName("ColumnTitle")
            column.addWidget(heading)
            column.addSpacing(2)
        return box, column

    def _named(self, title: str, names: tuple[str, ...], why: str) -> tuple[QWidget, QLabel]:
        """People by name, with their permission (`db.thanks`, `db.donors`),
        as text: in badges they read as tags. `why` is rich text."""
        m = theme.METRICS
        box, column = self._column(title, m.card_gap)
        named = self._label(", ".join(names), "FieldValue", m.small_pt, selectable=True)
        named.setTextFormat(Qt.TextFormat.PlainText)
        column.addWidget(named)
        column.addWidget(self._opens_links(self._label(why, "Muted", max(7, m.small_pt - 1))))
        column.addStretch(1)
        return box, named

    def _community(self) -> QWidget:
        """Where people who use Silux talk about it, as a link."""
        m = theme.METRICS
        box, column = self._column(_("about.community"), m.card_gap)
        self.community_link = self._opens_links(self._label(
            self._link(COMMUNITY_URL, _("about.community.discord")), "", m.small_pt))
        self.community_link.setToolTip(COMMUNITY_URL)
        column.addWidget(self.community_link)
        column.addStretch(1)
        return box

    def _block(self, title: Optional[str], lines: tuple[tuple[str, str], ...]) -> QWidget:
        """A column of «thing, what for», under its heading if it has one.
        A name that is a language key is said in the interface's language."""
        m = theme.METRICS
        box, column = self._column(title)
        for name, key in lines:
            if name in TRANSLATED_NAMES:
                name = _(name)
            column.addWidget(self._label(name, "FieldValue", m.small_pt, selectable=True))
            what_for = self._label(_(key), "Muted", max(7, m.small_pt - 1), selectable=True)
            what_for.setContentsMargins(0, 0, 0, m.card_gap - 2)
            column.addWidget(what_for)
        column.addStretch(1)
        return box
