"""Home: which machine this is and what it is doing, on one screen.

At the top, what doesn't move: the distribution's logo, the machine's name,
its processor, graphics, memory and system, and a line that says whether
something is wrong. Under it, what does: each part's figures and its curve.

A card leads to its section when clicked, so this page is an index too; one
with a curve opens its history instead, while Settings keeps it.
"""

from __future__ import annotations

import html
from typing import Optional, Sequence

from PySide6.QtCore import QCoreApplication, QEvent, QRect, QSize, Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ... import disk_health, render, thermal
from ...charts import ChartHistory, Series
from ...i18n import _
from ...kernel_log import HARDWARE_ERROR
from ...model import Need, Sensor, SensorKind, Snapshot
from ...settings import Preferences
from .. import theme
from ..brand import BrandLogo, LogoHeader
from ..circuit import CircuitTraces
from ..labels import Label, painted
from ..memory_bar import MemoryBar
from ..steady_figures import Figure, SteadyFigures
from ..theme import Palette
from ..widgets import (
    Button,
    Card,
    ChipRow,
    NoticeBlock,
    PermissionNotice,
    ResponsiveRow,
    ScrollPage,
    Sparkline,
    StackedBar,
    follow_charts,
    memory_segments,
    once_per_snapshot,
    ui_font,
)

# The rows of the card at the top, in order.
FACTS = ("home.card.cpu", "home.card.gpu", "nav.memory", "nav.system")
# Their letter, over the page's own; their names go a point smaller, so the
# title and what each says come first.
FACTS_LETTER = 1.1
# The distribution's logo beside them, in points of the page's letter.
LOGO_SIDE = 8
# How tall the charts are, in a tile's charts. The processor's and the
# graphics card's, which move most: enough for a curve and its guides on a
# laptop's screen, where the rows under them have to be seen too, and from
# that page's height (TALL_FROM, in pixels) up, this share of what is left
# over, to a limit. The others', this share of theirs.
TALL_LEAST, TALL_MOST = 2.6, 4.6
TALL_FROM, TALL_SHARE = 740, 0.15
LOW_SHARE = 0.5
# The axis of a power or of a clock with no maximum known: from zero up to
# what its points ask. A card's power cap isn't its top: a mean goes over it,
# and the curve would be cut there.
FROM_ZERO = (0.0, None)
NBSP = "\u00a0"


def _measures(sensor: Sensor) -> bool:
    """A reading of its own: not a fixed filler, nor another driver's copy,
    nor what the part can't read (`Sensor.plausible`)."""
    return not sensor.placeholder and sensor.mirror_of is None and sensor.plausible


def _has_a_limit(sensor: Sensor) -> bool:
    """A temperature whose part, or its maker's sheet, gives a limit: without
    one, nothing says whether it is past it."""
    return (sensor.kind is SensorKind.TEMPERATURE and thermal.headroom(
        sensor.value, sensor.high, sensor.critical, sensor.sheet_high) is not None)


# The widest each figure can be written, from `render.possible_texts`, as the
# big tiles do. It is the width of its place (`SteadyFigures`): without it,
# the card asked for what each sample's text took, and one getting wider
# shared the whole row out again.
def _percentages(whole: bool = False) -> list[str]:
    return render.possible_texts(render.whole_percent if whole else render.percent, 100.0)


def _clocks(top: Optional[float] = None) -> list[str]:
    """Up to this piece's own maximum when it's known: reserving 10 GHz for
    every processor wrapped the figures in half a row."""
    return render.possible_texts(render.hz, top or 10e9)


def _degrees(fahrenheit: bool, top: Optional[float] = None) -> list[str]:
    """Up to the piece's own limit, when it declares one."""
    return render.possible_texts(lambda v: render.temperature(v, fahrenheit), top or 200.0)


def _watts() -> list[str]:
    return render.possible_texts(render.watts, 1000.0)


def _rates(bits: bool) -> list[str]:
    return render.possible_texts(lambda v: render.rate(v, bits), 1.25e10)


class _TarjetaResumen(Card):
    """A part of the machine: what it is doing, in large type, what goes with
    it, and its curve or its bar."""

    pulsada = Signal(str)

    def __init__(self, title: str, section: str, palette: Palette,
                 body: Optional[str] = "chart", parent: Optional[QWidget] = None):
        """`body`: «chart», «bar» or none, what goes under the figures."""
        super().__init__(title, parent)
        self._section = section
        self._p = palette
        self._measure = ""
        self._first_reading = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # What a click does while its curve doesn't open the history.
        self.click_tip = _("home.goto").format(seccion=section)
        self.setToolTip(self.click_tip)

        self.nombre = SteadyFigures(palette, "—")
        self.nombre.setObjectName("Headline")
        self.nombre.setWordWrap(True)
        self.nombre.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.detalle = Label("")
        self.detalle.setObjectName("Subhead")
        self.detalle.setWordWrap(True)
        self.cifras = Label("")
        self.cifras.setObjectName("Subhead")
        self.cifras.setWordWrap(True)
        for label in (self.nombre, self.detalle, self.cifras):
            self.body.addWidget(label)

        self.grafica = Sparkline(palette) if body == "chart" else None
        self.barra = StackedBar(palette) if body == "bar" else None
        # What the curve draws and how far back it goes: three figures over
        # one line don't say which it is.
        self.chart_label = Label("")
        self.chart_label.setObjectName("Muted")
        self.chart_label.setFont(ui_font(theme.METRICS.small_pt))
        self.chart_label.setWordWrap(True)
        self.chart_label.setProperty("about_its_chart", True)
        self.chart_label.hide()
        if self.grafica is not None:
            self.grafica.set_marked()
            # The ⤢ level with the card's title: its first line.
            self.grafica.read_across(self, level_with=self._title_label)
            self.grafica.span_changed.connect(self._say_the_chart)
            self.body.addWidget(self.chart_label)
            # With all the height left, down to the foot of the card.
            self.body.addWidget(self.grafica, 1)
            self.layout().setStretchFactor(self.body, 1)
        elif self.barra is not None:
            # Its legend asks for more width the more it has: counted, the
            # row went from two columns to one with nothing new to say.
            policy = self.barra.sizePolicy()
            policy.setHorizontalPolicy(QSizePolicy.Policy.Ignored)
            self.barra.setSizePolicy(policy)
            self.body.addWidget(self.barra)

        # A line at the foot: what this part lacks, and so isn't above.
        self.pie = Label("")
        self.pie.setObjectName("Muted")
        self.pie.setWordWrap(True)
        self.pie.setFont(ui_font(theme.METRICS.small_pt))
        self.pie.hide()
        self.body.addWidget(self.pie)
        # Without its chart, what is left goes at the top; with it, the chart
        # takes the height.
        self.body.addStretch(0)

    # At the right of the figures (`set_beside`).
    _beside: Optional[MemoryBar] = None
    # How far from them, and at most this share of the card's width.
    BESIDE_AIR = 24
    BESIDE_SHARE = 0.42

    def set_beside(self, widget: MemoryBar) -> None:
        """`widget` in the room at the right of the figures, over the chart.
        Outside the layout: it comes and goes with its datum, and nothing of
        the card, nor of the row, moves for it."""
        self._beside = widget
        widget.setParent(self)
        self.place_beside()

    def place_beside(self) -> None:
        """Where it goes now, or nowhere: no datum, or no room beside the
        longest figures and the lines under them."""
        beside = self._beside
        if beside is None:
            return
        inner = self.contentsRect().marginsRemoved(self.layout().contentsMargins())
        lines = [label for label in (self.nombre, self.detalle, self.cifras, self.chart_label)
                 if not label.isHidden()]
        taken = max((label.fontMetrics().horizontalAdvance(label.text())
                     for label in lines if label is not self.nombre), default=0)
        taken = max(taken, self.nombre.reserved_width)
        width = min(inner.width() - taken - self.BESIDE_AIR,
                    round(inner.width() * self.BESIDE_SHARE))
        top = self.nombre.y()
        bottom = max((label.geometry().bottom() for label in lines), default=top)
        if self.grafica is not None and self.grafica.isHidden():
            # With no chart, the card's own height is free down to its foot.
            free = inner.bottom() if self.pie.isHidden() else self.pie.y() - 1
            bottom = max(bottom, min(free, top + beside.whole_height() - 1))
        height = bottom - top + 1
        shown = beside.has_data() and width > 0 and beside.fits(width, height)
        if shown:
            beside.setGeometry(inner.right() + 1 - width, top, width, height)
        beside.setVisible(shown)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._beside is not None:
            # Not here: the row is still sharing itself out, and a widget that
            # shows or hides halfway left the card before it with no height.
            QCoreApplication.postEvent(self, QEvent(QEvent.Type.LayoutRequest))

    def event(self, event) -> bool:  # noqa: N802
        handled = super().event(event)
        # The layout has already placed the labels: a line more or less moves
        # where it goes without the card changing size.
        if event.type() == QEvent.Type.LayoutRequest:
            self.place_beside()
        return handled

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.pulsada.emit(self._section)
        super().mouseReleaseEvent(event)

    def poner(self, headline: str, detail: str = "", more: str = "", foot: str = "",
              figures: Sequence[Figure] = ()) -> None:
        """What each line says. `figures`: the headline's, each to be painted
        in its own place (`SteadyFigures`)."""
        self.nombre.set_figures(figures)
        for label, text in ((self.nombre, headline), (self.detalle, detail),
                            (self.cifras, more), (self.pie, foot)):
            if label.text() != text:
                label.setText(text)
        # An empty line takes room too: those that say nothing aren't there.
        for label in (self.detalle, self.cifras, self.pie):
            label.setVisible(bool(label.text()))

    def set_measure(self, measure: str) -> None:
        """What the curve draws («uso»)."""
        self._measure = measure
        self._say_the_chart()

    def keep_the_chart(self, first_reading: bool) -> None:
        """No chart where nothing gives it a point (nouveau, an Intel without
        permissions or a clock): a tall empty box read as a fault. It comes
        back with the first point; on the first reading its room is kept, for
        the point that comes next. None either of what is no longer there (the
        last drive, the network): its old curve stayed, under «No drives»."""
        self._first_reading = first_reading
        self.grafica.setVisible(bool(self._measure)
                                and (first_reading or self.grafica.series is not None))
        self._say_the_chart()

    def _say_the_chart(self) -> None:
        """Its line is there from the first reading, as its room is: coming
        with the second, it moved everything under it."""
        shown = self.grafica is not None and (self._first_reading
                                              or self.grafica.series is not None)
        text = render.chart_line(self._measure, self.grafica.seconds_shown) if shown else ""
        if self.chart_label.text() != text:
            self.chart_label.setText(text)
        self.chart_label.setVisible(bool(text))


class _LastPieceWhole(Label):
    """A line whose last piece goes whole to the next one, «encendido 21 h
    43 min»: it broke inside it. Its spaces are non-breaking only where the
    label is wide enough for the piece, so a narrow window's page isn't
    pushed out; the report writes them plain."""

    def __init__(self) -> None:
        super().__init__("")
        self.setWordWrap(True)
        self._line, self._last = "", ""

    def set_line(self, line: str, last: str) -> None:
        """`line`, which ends with `last`."""
        self._line, self._last = line, last
        self._fit()

    def _at(self, width: int) -> str:
        if not self._last or self.fontMetrics().horizontalAdvance(self._last) > width:
            return self._line
        return self._line.removesuffix(self._last) + self._last.replace(" ", NBSP)

    def _fit(self) -> None:
        text = self._at(self.width())
        if self.text() != text:
            self.setText(text)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit()

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        advance = self.fontMetrics().horizontalAdvance
        # A figure and its unit are one word here: `split()` would part them.
        word = max(map(advance, painted(self._line, self.font()).split(" ")), default=0)
        return QSize(word, super().minimumSizeHint().height())

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        # Of what it will say at that width, not of what it says now.
        return self.fontMetrics().boundingRect(
            QRect(0, 0, max(1, width), 1 << 20), int(Qt.TextFlag.TextWordWrap),
            painted(self._at(width), self.font())).height()


class HomePage(ScrollPage):
    # The window asks for it: it has the snapshot and the palette.
    share_copy_requested = Signal()

    seccion_pedida = Signal(str)

    def __init__(self, palette: Palette, prefs: Preferences,
                 charts: Optional[ChartHistory] = None, parent=None):
        super().__init__(parent)
        self._p = palette
        self._prefs = prefs
        # Whether the graphics card's usage comes whole from its driver.
        self._whole_gpu = False
        m = theme.METRICS

        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        root = QWidget()
        root.setObjectName("Root")
        self.setWidget(root)

        layout = QVBoxLayout(root)
        layout.setContentsMargins(m.page_margin, m.page_margin,
                                  m.page_margin, m.page_margin)
        layout.setSpacing(m.section_gap)

        # Hidden until the window says something is missing. In one line now,
        # under the header with every page's notices, as on every page.
        self.permission_notice = PermissionNotice(palette,
                                                  compact=prefs.density == "compact")
        self.permission_notice.hide()

        layout.addWidget(self._build_header())
        # Home keeps its cards: its notices as wide as they are.
        self.notices = NoticeBlock(inset=False)
        self.notices.add_widget(self.permission_notice)
        layout.addWidget(self.notices)

        upper = ResponsiveRow(min_item_width=300)
        self.cpu = self._card(upper, _("home.card.cpu"), "nav.cpu")
        self.gpu = self._card(upper, _("home.card.gpu"), "nav.graphics")
        layout.addWidget(upper)

        lower = ResponsiveRow(min_item_width=240)
        # Memory hardly moves, and its bar (programs, cache, free) says more
        # than a flat line.
        self.memoria = self._card(lower, _("nav.memory"), "nav.memory", body="bar")
        self.discos = self._card(lower, _("nav.storage"), "nav.storage")
        self.red = self._card(lower, _("nav.network"), "nav.network")
        layout.addWidget(lower)
        self._rows_of_cards = (upper, lower)

        # Down to the foot of its card, whatever the lines above it.
        for card in (self.cpu, self.gpu, self.discos, self.red):
            card.grafica.setSizePolicy(QSizePolicy.Policy.Expanding,
                                       QSizePolicy.Policy.MinimumExpanding)
        # Only on the two big ones: the others are too low for two lines.
        for card in (self.cpu, self.gpu):
            card.grafica.set_guides(render.axis_figure, render.axis_figures)
        self.video_memory = MemoryBar(palette)
        self.gpu.set_beside(self.video_memory)
        self._fit_the_charts()
        self.cpu.set_measure(_("home.chart.usage"))
        self.discos.set_measure(_("home.chart.disks"))
        self.red.set_measure(_("home.chart.network"))

        layout.addStretch(1)
        follow_charts(charts, {"home/cpu": self.cpu.grafica, "home/gpu": self.gpu.grafica,
                               "home/disks": self.discos.grafica,
                               "home/network": self.red.grafica})
        self._set_formatters()
        self._chips: tuple = ()

    def _fit_the_charts(self) -> None:
        one = theme.METRICS.chart_height
        over = max(0, self.height() - TALL_FROM) * TALL_SHARE
        tall = round(min(TALL_MOST * one, TALL_LEAST * one + over))
        for card in (self.cpu, self.gpu):
            card.grafica.setMinimumHeight(tall)
        low = round(max(Sparkline.MARKED_HEIGHT * one, tall * LOW_SHARE))
        for card in (self.discos, self.red):
            card.grafica.setMinimumHeight(low)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "red"):
            self._fit_the_charts()

    def _set_formatters(self) -> None:
        """Under the cursor, each figure with its unit, as its card writes
        it; beside the peak, none: the cards are small."""
        interval = self._prefs.interval_s
        for chart, formatter in ((self.cpu.grafica, render.percent),
                                 (self.gpu.grafica, self._gpu_figure),
                                 (self.discos.grafica, render.rate),
                                 (self.red.grafica, self._rate_figure)):
            chart.set_formatter(formatter, interval, peak_figure=False)

    def _gpu_figure(self, value: float) -> str:
        series = self.gpu.grafica.series
        if series and series.unit == "Hz":
            return render.hz(value)
        if series and series.unit == "W":
            return render.watts(value)
        return render.whole_percent(value) if self._whole_gpu else render.percent(value)

    def _rate_figure(self, value: float) -> str:
        return render.rate(value, self._prefs.network_unit == "bits")

    def _card(self, host: ResponsiveRow, title: str, section: str,
              body: Optional[str] = "chart") -> _TarjetaResumen:
        card = _TarjetaResumen(title, _(section), self._p, body=body)
        # Home's summary keeps its cards.
        card.setProperty("keepcard", True)
        # The icon of the section it leads to, not Home's.
        card.setProperty("card_icon", section)
        card.setProperty("card_icon_color", self._p.muted)
        card.pulsada.connect(self.seccion_pedida)
        host.add(card)
        return card

    def _build_header(self) -> QWidget:
        """What the machine is, as fastfetch says it: the distribution's logo
        beside its name and four rows, and how it is under them."""
        m = theme.METRICS
        card = Card()
        self.title = Label(_("home.loading"))
        self.title.setObjectName("Headline")
        self.title.setWordWrap(True)
        # Here and not only in Settings: this page already is the machine's
        # summary, so it is where one thinks «this is what I want to show».
        self.share = Button(_("share.button.copy"))
        self.share.setToolTip(_("share.tip"))
        self.share.clicked.connect(self.share_copy_requested)

        self.brand = BrandLogo("nav.system", self._p)
        side = m.base_pt * LOGO_SIDE
        self.brand.setFixedSize(side, side)
        self.brand.set_distribution(())
        header = LogoHeader(self.brand)
        header.column.setSpacing(card.body.spacing())
        top = QHBoxLayout()
        top.setSpacing(max(6, m.card_gap))
        top.addWidget(self.title, 1)
        top.addWidget(self.share, 0, Qt.AlignmentFlag.AlignTop)
        header.column.addLayout(top)

        grid = QGridLayout()
        grid.setHorizontalSpacing(m.card_pad_h)
        grid.setVerticalSpacing(max(2, m.card_gap // 4))
        grid.setColumnStretch(1, 1)
        letter = round(m.base_pt * FACTS_LETTER)
        # {key: (its name, what it says)}.
        self.facts: dict[str, tuple[QLabel, QLabel]] = {}
        for row, key in enumerate(FACTS):
            name = Label(_(key))
            value = _LastPieceWhole() if key == "nav.system" else Label("")
            name.setObjectName("Muted")
            name.setFont(ui_font(letter - 1))
            value.setFont(ui_font(letter))
            value.setWordWrap(True)
            # On one baseline with its first line: the names' letter is
            # smaller.
            name.setContentsMargins(0, QFontMetrics(value.font()).ascent()
                                    - QFontMetrics(name.font()).ascent(), 0, 0)
            grid.addWidget(name, row, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(value, row, 1, Qt.AlignmentFlag.AlignTop)
            self.facts[key] = (name, value)
        header.column.addLayout(grid)

        # That this is a virtual machine: every other figure depends on it.
        self.badges = ChipRow(as_text=True)
        self.badges.hide()
        header.column.addWidget(self.badges)
        self.status = Label("")
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.RichText)
        self.status.setFont(ui_font(m.base_pt))
        # Its links with Tab and Enter too, not with the mouse alone.
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse
                                            | Qt.TextInteractionFlag.LinksAccessibleByKeyboard)
        self.status.linkActivated.connect(self._open_from_status)
        self.status.hide()
        header.column.addWidget(self.status)
        # Over the header, not in its layout: it takes what is left free.
        self.circuit = CircuitTraces(header, self._p)
        card.body.addWidget(header)
        return card

    def _open_from_status(self, section: str) -> None:
        self.seccion_pedida.emit(_(section))

    # -- update -------------------------------------------------------------

    def set_permission_notice(self, nombres, recaida: bool = False,
                              outdated: bool = False, failure=None) -> None:
        """What is missing for want of permissions, or nothing. The window
        decides, as it knows whether the notice was put aside: this page is
        built anew with each theme."""
        if nombres:
            self.permission_notice.set_missing(nombres, recaida, outdated, failure)
        self.permission_notice.setVisible(bool(nombres))
        self.notices.settle()

    @once_per_snapshot
    def record(self, snapshot: Snapshot) -> None:
        """The charts' points, also with the page out of sight: the window
        calls only this then, and the rest is painted when it is opened."""
        cpu = snapshot.cpu
        at = snapshot.monotonic_ns
        if cpu.types and cpu.usage_percent is not None:
            self.cpu.grafica.add(Series("cpu/usage", "%"), cpu.usage_percent, (0.0, 100.0), at)
        if snapshot.gpus:
            chart = self._gpu_figures(snapshot)[-1]
            if chart is not None:
                self.gpu.grafica.add(*chart, at=at)
        rates = [d.io.total_rate_bps for d in snapshot.disks]
        if any(rate is not None for rate in rates):
            self.discos.grafica.add(Series("disks/total", "B/s"),
                                    sum(rate or 0.0 for rate in rates), at=at)
        from .network import link_ceiling, main_interface, series_name

        main, _every = main_interface(snapshot.network)
        if main is not None and main.traffic.total_rate_bps is not None:
            link = link_ceiling(main)
            self.red.grafica.add(Series(f"net:{series_name(main)}/total", "B/s",
                                        2 * link if link else None),
                                 main.traffic.total_rate_bps, at=at)

    def apply(self, snapshot: Snapshot) -> None:
        self.record(snapshot)
        self._apply_header(snapshot)
        self._apply_status(snapshot)
        self._apply_cpu(snapshot)
        self._apply_gpu(snapshot)
        self._apply_memory(snapshot)
        self._apply_disks(snapshot)
        self._apply_network(snapshot)
        for card in (self.cpu, self.gpu, self.discos, self.red):
            card.keep_the_chart(snapshot.first_reading)
        if snapshot.first_reading:
            # The cards have just reserved what they will say: nothing has
            # changed size, and the rows had chosen their columns before.
            for row in self._rows_of_cards:
                row.recheck()

    def _apply_header(self, snapshot: Snapshot) -> None:
        system, cpu = snapshot.system, snapshot.cpu
        machine = snapshot.board.display_name if snapshot.board else None
        self.title.setText(machine or system.hostname or _("home.thispc"))
        self.brand.set_distribution(system.logo_files)

        # On a SoC the chip too, which its cores' name doesn't say.
        processor = [render.soc(snapshot.board), render.processors_name(cpu),
                     render.cores_by_type(cpu),
                     render.threads(cpu.total_threads)] if cpu.types else []
        # A hybrid laptop's other card, asleep, is still the machine's; alone,
        # its own card says it rests.
        several = len(snapshot.gpus) > 1
        graphics = []
        for gpu in render.cards_that_draw(snapshot.gpus):
            # A card without a name already says it: «AMD, gráfica integrada».
            named = gpu.display_name or not render.maker(gpu.vendor)
            notes = [note for note in (
                _("gpu.chip.integrated") if gpu.integrated and named else None,
                render.gpu_rest(gpu) if several and gpu.resting else None) if note]
            graphics.append(render.gpu_name(gpu) + (f" ({', '.join(notes)})" if notes else ""))
        total = system.memory.total_bytes
        memory = [render.size(total), _tipo_de_memoria(snapshot)] if total else []
        # Not twice: without a board's name the title is the machine's.
        host = system.hostname if machine else None
        why = "" if graphics else render.no_gpu_why(snapshot.notes)
        for key, parts in (("home.card.cpu", processor), ("home.card.gpu", graphics),
                           ("nav.memory", memory),
                           ("nav.system", [host, system.distribution,
                                           render.system_header_line(system)])):
            name, value = self.facts[key]
            text = " · ".join(p for p in parts if p) or render.DASH
            if key == "nav.system":
                value.set_line(text, text.split(" · ")[-1] if system.uptime_seconds else "")
            elif value.text() != text:
                value.setText(text)
            # A machine without graphics has no row for them; where they
            # can't be seen, «—» and why on hover.
            if key == "home.card.gpu":
                value.setToolTip(why)
                for label in (name, value):
                    label.setVisible(bool(graphics or why))

        chips = [c for c in (render.virtual_machine(cpu.types[0]) if cpu.types else None,) if c]
        if tuple(chips) != self._chips:
            self._chips = tuple(chips)
            self.badges.set_chips(chips, highlight_first=True)
        self.badges.setVisible(bool(chips))

    def _apply_status(self, snapshot: Snapshot) -> None:
        """At a glance whether something is wrong, each thing a link to the
        page that explains it. When nothing is, what was looked at is said:
        what couldn't be asked is left out, never called fine."""
        checked, issues = [], []
        readings = [s for s in snapshot.sensors if _measures(s)]
        levels = [s.alarm_level for s in readings if s.alarm_level != thermal.OK]
        if levels:
            critical = levels.count(thermal.CRITICAL)
            issues.append((
                _("home.alarm.crit.one" if critical == 1 else "home.alarm.crit.many").format(
                    n=critical) if critical else
                _("home.alarm.high.one" if len(levels) == 1 else "home.alarm.high.many").format(
                    n=len(levels)), "nav.sensors"))
        elif any(_has_a_limit(s) for s in readings):
            checked.append(_("home.status.temps.ok"))
        verdicts = [disk_health.verdict(d.health).level for d in snapshot.disks]
        flagged = sum(level in (disk_health.BACKUP, disk_health.WATCH) for level in verdicts)
        if flagged:
            issues.append((render.counted("home.status.disks", flagged), "nav.storage"))
        units = snapshot.system.failed_units
        failed = render.worth_a_warning(units, snapshot.network)
        if failed:
            said = render.counted("home.status.units.failed", len(failed))
            issues.append((f"{said}: {render.unit_in_brief(failed[0])}" if len(failed) == 1
                           else said, "nav.system"))
        elif failed is not None and not render.failed_services(units):
            # Nor is «no failed services» said of one that isn't warned of.
            checked.append(_("home.status.units.ok"))
        # Of the kernel's errors, only these: most of the others are noise (a
        # firmware table it doesn't like, a feature the board lacks).
        # The mark may come after who writes it: «mce: [Hardware Error]: …».
        if any(HARDWARE_ERROR in text for text, _times in snapshot.system.kernel_errors or ()):
            issues.append((_("home.status.hardware"), "nav.system"))
        # Not a throttled card: amdgpu says so of cards nearly idle and cool
        # (its hot spot's flag at 40 °C), and NVIDIA of one at its usual power
        # limit. Here it would read as a fault; Graphics says it with its why.
        if issues:
            text = f'<span style="color:{self._p.warn}">⚠ </span>' + " · ".join(
                f'<a href="{section}" style="color:{self._p.warn}">{html.escape(said)}</a>'
                for said, section in issues)
        elif checked:
            text = (f'<span style="color:{self._p.ok}">✓ {html.escape(_("home.status.ok"))}</span>'
                    f'<span style="color:{self._p.muted}">: '
                    + html.escape(" · ".join(checked)) + "</span>")
        else:
            text = ""
        if self.status.text() != text:
            self.status.setText(text)
            self.status.setFocusPolicy(Qt.FocusPolicy.TabFocus if issues
                                       else Qt.FocusPolicy.NoFocus)
        self.status.setVisible(bool(text))

    def _apply_cpu(self, snapshot: Snapshot) -> None:
        cpu = snapshot.cpu
        if not cpu.types:
            self.cpu.poner(render.DASH)
            return
        clocks = cpu.types[0].clocks
        pieces, moulds = [], []
        fahrenheit = self._prefs.fahrenheit
        if cpu.usage_percent is not None:
            pieces.append(render.percent(cpu.usage_percent))
            moulds.append(("usage", _percentages()))
        elif snapshot.first_reading:
            pieces.append(render.calculating())
            # Room for the percentage that comes next, not for a word shown
            # once: kept for good, it took two lines in half a row.
            moulds.append(("usage", _percentages()))
        if clocks.current_hz or clocks.at_rest:
            # At rest, the last one there was, in grey. Before any, the word
            # alone: in a line of figures, a dash between two reads as
            # something missing.
            old_hz = clocks.last_hz if clocks.at_rest else None
            pieces.append(_("cpu.clock.at_rest") if clocks.at_rest and not old_hz
                          else render.hz(old_hz or clocks.current_hz))
            said = _clocks(max(filter(None, (
                clocks.max_turbo_hz, clocks.max_hz, clocks.current_hz, old_hz)), default=None))
            if clocks.at_rest and not old_hz:
                said.append(pieces[-1])
            moulds.append(("clock", said))
        levels = [thermal.OK] * len(pieces)
        source = ""
        if (temp := cpu.temperature_c) is not None:
            pieces.append(render.temperature(temp, fahrenheit))
            moulds.append(("temperature", _degrees(fahrenheit,
                                                    cpu.temp_critical_c or cpu.temp_high_c)))
            levels.append(cpu.temp_level)
            # From an ACPI zone, not its own sensor: said.
            source = render.cpu_temperature_source(cpu) or ""
        figures = self._figures(pieces, moulds, levels)
        resting = ""
        if clocks.at_rest and clocks.last_hz:
            resting = render.last_clock_why(clocks.last_hz)
            figures = [figure._replace(colour=self._p.muted) if figure.kind == "clock"
                       else figure for figure in figures]
        self.cpu.poner(self._coloured(list(zip(pieces, levels)), "   ") or render.DASH,
                       figures=figures)
        self.cpu.nombre.setToolTip("\n".join(filter(None, (resting, source))))
        self.cpu.set_measure(_("home.chart.usage"))

    def _figures(self, pieces, moulds, levels) -> list[Figure]:
        """A card's figures with the place of each, coloured by its level.
        `moulds`: which figure it is, and all it can say."""
        return [Figure(piece, tuple(widest), self._p.for_level(level), kind=kind)
                for piece, (kind, widest), level in zip(pieces, moulds, levels)]

    def _gpu_figures(self, snapshot: Snapshot):
        """The working GPU's figures, their moulds, where its temperature is
        among them, and its chart's point as (series, value, range) or None:
        the card and `record` decide alike."""
        index = snapshot.working_gpu
        gpu = snapshot.gpus[index]
        pieces, moulds = [], []
        chart = None
        fahrenheit = self._prefs.fahrenheit
        whole = self._whole_gpu = render.gpu_usage_is_whole(gpu)
        if gpu.resting:
            # Only when all rest: the one that works is the one awake.
            pieces.append(render.gpu_rest(gpu))
            # Alone, it needs no place, and mustn't widen the usage's.
            moulds.append(("rest", ()))
        elif gpu.busy_percent is not None:
            pieces.append(render.gpu_usage(gpu, gpu.busy_percent))
            moulds.append(("usage", _percentages(whole)))
            chart = (Series(f"{gpu.pci_slot}/usage", "%"), gpu.busy_percent, (0.0, 100.0))
        elif (snapshot.first_reading and (not gpu.on_soc or gpu.usage_published)
              and not snapshot.permission_note(f"gpus.{index}.usage")):
            # Not of a SoC's GPU whose driver doesn't give it: the card came
            # up to go with the second reading.
            pieces.append(render.calculating())
            # Room for the percentage that comes next, not for a word shown
            # once: kept for good, it took two lines in half a row.
            moulds.append(("usage", _percentages(whole)))
        temp_at = None
        if gpu.temp_c is not None:
            temp_at = len(pieces)
            pieces.append(render.temperature(gpu.temp_c, fahrenheit))
            moulds.append(("temperature", _degrees(fahrenheit,
                                                    gpu.temp_critical_c or gpu.temp_high_c)))
        if gpu.power_w is not None:
            pieces.append(render.watts(gpu.power_w))
            moulds.append(("power", _watts()))
            if (chart is None and not gpu.resting and gpu.busy_percent is None
                    and (not snapshot.first_reading
                         or snapshot.permission_note(f"gpus.{index}.usage"))):
                # An Intel without permissions, whose power RAPL gives: with
                # no usage to draw, its card was tall and empty. The same
                # points as Graphics' own chart of it.
                chart = (Series(f"{gpu.pci_slot}/power", "W"), gpu.power_w, FROM_ZERO)
        if not pieces and gpu.clocks.core_hz:
            # An Intel without permissions gives no usage, no temperature and
            # no watts: they come from the kernel's PMU. Its clock is in sysfs
            # and read without asking, so at least it is seen to move.
            pieces.append(render.hz(gpu.clocks.core_hz))
            moulds.append(("clock", _clocks()))
            chart = (Series(f"{gpu.pci_slot}/clock", "Hz"), gpu.clocks.core_hz, FROM_ZERO)
            if ceiling := gpu.clocks.core_ceiling_hz:
                # With its ceiling beside it: 350 MHz alone doesn't say if
                # it is much. Not a clock it goes past.
                pieces.append(_("home.gpu.ofmax").format(max=render.hz(ceiling)))
                moulds.append(("top clock", (pieces[-1],)))
                chart = (*chart[:2], (0.0, ceiling))
        elif not pieces and gpu.clocks.core_hz == 0:
            # In a line of figures, one piece: «0 MHz en reposo».
            pieces.append(f"{render.hz(0)} {_('gpu.clock.idle')}")
            moulds.append(("clock", (pieces[-1], *_clocks())))
            # A reading like any other: with no point, the chart went each
            # time it stopped and came back with the next clock.
            chart = (Series(f"{gpu.pci_slot}/clock", "Hz"), 0,
                     (0.0, ceiling) if (ceiling := gpu.clocks.core_ceiling_hz) else FROM_ZERO)
        return pieces, moulds, temp_at, chart

    def _apply_gpu(self, snapshot: Snapshot) -> None:
        if not snapshot.gpus:
            # None found (docs/convenciones.md): on a machine that has none to
            # show, a server or a virtual machine with no emulated graphics,
            # the card goes. Where the graphics can't be seen (no DRM in sysfs,
            # a device tree's with its driver not loaded): «—», why on hover.
            why = render.no_gpu_why(snapshot.notes)
            self.gpu.setVisible(bool(why))
            self.gpu.poner(render.DASH)
            self.gpu.nombre.setToolTip(why)
            self.video_memory.set_gpu(None)
            self.gpu.place_beside()
            return
        index = snapshot.working_gpu
        gpu = snapshot.gpus[index]
        pieces, moulds, temp_at, chart = self._gpu_figures(snapshot)
        # A SoC's GPU whose driver gives no figure: a card with a dash and an
        # empty chart. Its name is in the heading, and its page says why.
        if gpu.on_soc and not pieces:
            self.gpu.setVisible(False)
            self.video_memory.set_gpu(None)
            self.gpu.place_beside()
            return
        self.gpu.setVisible(True)
        # What permissions would add is said, and only that: without it an
        # integrated GPU's card seemed to have nothing but a clock, and with
        # the power already shown it still said «usage and power».
        usage_locked = (gpu.busy_percent is None and not gpu.resting
                        and snapshot.permission_note(f"gpus.{index}.usage") is not None)
        power_locked = snapshot.gpu_power_lock(index) is not None
        locked = {(True, True): _("home.gpu.locked"),
                  (True, False): _("home.gpu.locked.usage"),
                  (False, True): _("home.gpu.locked.power")}.get(
                      (usage_locked, power_locked), "")
        # Awake with no figure at all because of its driver (nouveau): the
        # driver's own note says why.
        unread = ""
        if not pieces and not gpu.resting:
            unread = next((n.message for n in snapshot.notes
                           if n.path == f"gpus.{index}" and n.need is Need.DRIVER), "")
            # An old Radeon, an emulated card: their drivers leave no note.
            if not unread and gpu.driver and not (usage_locked or power_locked):
                unread = _("home.gpu.unread").format(driver=gpu.driver)
        levels = [gpu.temp_level if i == temp_at else thermal.OK for i in range(len(pieces))]
        self.gpu.poner(self._coloured(list(zip(pieces, levels)), "   ") or render.DASH,
                       # Of which one, with several: the one that works.
                       render.gpu_name(gpu) if len(snapshot.gpus) > 1 else "",
                       "", " ".join(p for p in (unread, locked) if p),
                       figures=self._figures(pieces, moulds, levels))
        # An APU whose driver reads the whole chip's temperature: said.
        whose = _("sensors.chip.apu") if gpu.temp_is_the_chips else ""
        self.gpu.nombre.setToolTip(whose if pieces else unread)
        series = self.gpu.grafica.series
        # What it drew is no longer read (the permissions were taken back): no
        # curve of before under figures of now. Asleep, its past is still its.
        # On the first reading, only a usage that is on its way keeps the room:
        # one that waits for permissions doesn't come with the second.
        coming = (snapshot.first_reading and gpu.busy_percent is None
                  and snapshot.permission_note(f"gpus.{index}.usage") is None)
        lost = chart is None and not gpu.resting and not coming
        self.gpu.set_measure("" if lost else _(
            {"Hz": "home.chart.clock", "W": "home.chart.power"}.get(
                series.unit if series else "", "home.chart.usage")))
        self.video_memory.set_gpu(gpu)
        self.gpu.place_beside()

    def _apply_memory(self, snapshot: Snapshot) -> None:
        memory = snapshot.system.memory
        if not memory.total_bytes:
            self.memoria.poner(render.DASH)
            return
        # Used and total on one line: on three («8.9 GB en uso», «31.3 GB»,
        # «28 % ocupada») they had to be put together in one's head.
        used = memory.used_bytes
        swap = (_("home.mem.swap").format(usada=render.size(memory.swap_used_bytes),
                                          total=render.size(memory.swap_total_bytes))
                if memory.swap_total_bytes else _("home.mem.noswap"))
        self.memoria.poner(
            _("home.mem.of").format(usada=render.size(used),
                                    total=render.size(memory.total_bytes)),
            _("home.mem.used").format(pct=f"{used / memory.total_bytes * 100:.0f}"),
            "", swap)
        # The same stretches and colours as Memory's page.
        self.memoria.barra.set_segments(memory_segments(memory),
                                        total=memory.total_bytes, formatter=render.size)

    def _apply_disks(self, snapshot: Snapshot) -> None:
        disks = snapshot.disks
        if not disks:
            self.discos.poner(_("home.storage.none"))
            self.discos.set_measure("")
            return
        total = sum(d.size_bytes or 0 for d in disks)
        free = sum(p.free_bytes or 0 for d in disks for p in d.mounted_partitions)
        # The free space is what the mounted partitions say: with none (a
        # live system from a USB disk), it isn't known, and it isn't zero.
        mounted = any(d.mounted_partitions for d in disks)
        # What isn't mounted, as Storage counts it: beside the free space and
        # the total alone, it read as taken. Not where something mounted isn't
        # in a single partition (a whole disk, a RAID): it would count as not
        # mounted, and how much it takes isn't read.
        told = mounted and not any(d.mounted_elsewhere for d in disks)
        unmounted = render.space(disks, snapshot.system.swaps)[-1] if told else 0

        def room(size) -> str:
            of_all = _("home.storage.total.one" if len(disks) == 1
                       else "home.storage.total").format(tam=size(total), n=len(disks))
            parts = [_("home.storage.free").format(tam=size(free)) if mounted
                     else _("home.storage.nomounted")]
            if unmounted:
                parts.append(_("home.storage.unmounted").format(tam=size(unmounted)))
            return " · ".join((*parts, of_all))

        # What they all read and write now.
        rates = {field: sum(getattr(d.io, field) or 0.0 for d in disks)
                 if any(getattr(d.io, field) is not None for d in disks) else None
                 for field in ("read_rate_bps", "write_rate_bps")}
        read, written = rates.values()
        moving = [said.format(rate=render.rate(value)) for said, value in (
            (_("home.disk.read"), read), (_("home.disk.write"), written)) if value is not None]
        figures = self._both_ways((_("home.disk.reads"), read), (_("home.disk.writes"), written),
                                  first_reading=snapshot.first_reading)
        if moving:
            headline, detail = "   ".join(moving), room(render.decimal_size)
        elif snapshot.first_reading:
            headline, detail = render.calculating(), room(render.decimal_size)
        else:
            headline, detail = room(render.decimal_size), ""

        warm = [d for d in disks if d.temp_c is not None]
        temperature, tip = "", ""
        if warm:
            # The one past its own limit, if any is; else the hottest.
            severity = {thermal.OK: 0, thermal.HIGH: 1, thermal.CRITICAL: 2}
            disk = max(warm, key=lambda d: (severity[d.temp_level], d.temp_c))
            degrees = render.temperature(disk.temp_c, self._prefs.fahrenheit)
            temperature = self._coloured([(
                _("home.temp.disks").format(grados=degrees) if len(warm) > 1
                else f"{_('home.temp.disk')} {degrees}", disk.temp_level)])
            tip = _("home.temp.disks.tip").format(n=len(warm)) if len(warm) > 1 else ""
        self.discos.poner(headline, detail, temperature, figures=figures)
        self.discos.detalle.setToolTip(room(render.size))
        self.discos.cifras.setToolTip(tip)
        self.discos.set_measure(_("home.chart.disks"))

    @staticmethod
    def _both_ways(*ways: tuple[str, Optional[float]], first_reading: bool,
                   bits: bool = False) -> list[Figure]:
        """The two directions of what a part moves, a column each with its
        name over it. One that isn't read says «—» in its place; with neither,
        there are no columns, but on the first reading: they come with the
        second, and their place is kept."""
        if not first_reading and all(value is None for _name, value in ways):
            return []
        widest = tuple(_rates(bits))
        return [Figure(render.rate(value, bits), widest, caption=name) for name, value in ways]

    def _coloured(self, pieces: list[tuple[str, str]], separator: str = " · ") -> str:
        """«7.1 %   3.67 GHz   56.8 °C», each temperature in its level's
        colour; plain text while none has one."""
        if all(level == thermal.OK for _text, level in pieces):
            return separator.join(text for text, _level in pieces)
        parts = []
        for text, level in pieces:
            colour = self._p.for_level(level)
            parts.append(f'<span style="color:{colour}">{html.escape(text)}</span>'
                         if colour else html.escape(text))
        # Rich text folds runs of spaces into one. The last stays a plain one:
        # it is where the line may break, between two figures.
        room, last = html.escape(separator[:-1]), separator[-1]
        return (room.replace(" ", "&nbsp;") + last).join(parts)

    def _apply_network(self, snapshot: Snapshot) -> None:
        from .network import main_interface

        main, every = main_interface(snapshot.network)
        self.red.set_measure(_("home.chart.network") if main is not None else "")
        if main is None:
            offline = any(i.kind != "loopback" for i in every)
            self.red.poner(_("net.offline" if offline else "net.none"), _("net.none.body"))
            return
        bits = self._prefs.network_unit == "bits"
        traffic = main.traffic
        moving = [(arrow, rate) for arrow, rate
                  in (("↓", traffic.rx_rate_bps), ("↑", traffic.tx_rate_bps))
                  if rate is not None]
        connection = " · ".join(p for p in (main.name, main.ipv4) if p)
        figures = self._both_ways((_("home.net.down"), traffic.rx_rate_bps),
                                  (_("home.net.up"), traffic.tx_rate_bps),
                                  first_reading=snapshot.first_reading, bits=bits)
        if moving:
            self.red.poner("   ".join(f"{arrow} {render.rate(rate, bits)}"
                                      for arrow, rate in moving), connection, figures=figures)
        elif snapshot.first_reading:
            self.red.poner(render.calculating(), connection, figures=figures)
        else:
            self.red.poner(connection)


def _tipo_de_memoria(snapshot: Snapshot) -> Optional[str]:
    """«DDR4-3200», where the modules' type is known."""
    # Of the slots with a module only: the table brings the empty ones too,
    # which don't say what is fitted.
    for module in snapshot.modules:
        if module.populated and module.type:
            kind = render.memory_type(module.type)
            speed = module.running_mts
            return f"{kind}-{render.memory_speed(speed)}" if speed else kind
    # Without the firmware's table, the modules' own chips say the type, and
    # not the speed they are set to.
    kinds = {info.dram_type for info in snapshot.spd if info.dram_type}
    return render.memory_type(kinds.pop()) if not snapshot.modules and len(kinds) == 1 else None
