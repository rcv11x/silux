"""Página de almacenamiento: qué unidades hay y qué están haciendo.

El orden responde a las preguntas por frecuencia: primero cuánto espacio queda,
que es lo que trae aquí a casi todo el mundo; después qué unidades hay y de qué
tipo; y al final la ficha de cada una.

Las particiones van en su propia tabla y no dentro de cada disco. Un equipo con
cinco unidades y doce particiones se vuelve ilegible si cada una cuelga de su
disco, y la pregunta «dónde está montado /home» no se hace por disco.
"""

from __future__ import annotations

import time
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ... import disk_health, render, thermal
from ...charts import ChartHistory, Series
from ...i18n import _
from ...model import DISK_KINDS, Disk, Snapshot
from ...settings import Preferences
from .. import icons, theme
from ..labels import Label
from ..theme import Palette, ui_font
from ..widgets import (
    Button,
    Card,
    ElidingComboBox,
    FoldingNotice,
    FoldingRow,
    InfoGrid,
    ModuleNotices,
    NoticeBlock,
    Plegable,
    ResponsiveRow,
    ScrollPage,
    StackedBar,
    StatTile,
    Table,
    boton_de_permiso_permanente,
    clear_layout,
    follow_charts,
    let_go,
    notice_label,
    once_per_snapshot,
    paint_level,
    unbroken,
)

DISK_HEADERS = ("storage.col.unit", "storage.col.model", "gpu.vram.type", "storage.col.size", "storage.col.used",
                "gpu.sensor.temp", "storage.tile.reading", "storage.tile.writing")
PART_HEADERS = ("storage.col.part", "storage.col.fs", "storage.col.mount", "storage.col.size2", "storage.col.used2", "storage.col.free")

# Dónde va la temperatura en la tabla de unidades (`DISK_HEADERS`).
COLUMNA_CAPACIDAD = 3
COLUMNA_OCUPADO = 4
COLUMNA_TEMPERATURA = 5
RATE_COLUMNS = (6, 7)

# Qué disco es y cómo está: lo que se mira. La salud va detrás de la
# identidad y no al final de catorce filas.
DISK_FIELDS = ("storage.col.model", "gpu.field.vendor", "gpu.vram.type", "storage.field.rpm",
               "storage.field.bus", "storage.field.bridge", "gpu.clock.link", "storage.col.size",
               "gpu.sensor.temp", "storage.field.templimits", "storage.field.hours",
               "storage.field.written", "storage.field.life")
# Cómo lo ve el kernel: se consulta una vez, si acaso. Va plegado.
DISK_DETAIL_FIELDS = ("storage.field.firmware", "storage.field.logical",
                      "storage.field.physical", "storage.field.scheduler",
                      "storage.field.trim")

# Los discos se ordenan por lo que le importa a quien mira: primero el que
# lleva el sistema, luego por tipo y al final los que se pueden desenchufar.
PRIORIDAD = {tipo: orden for orden, tipo in enumerate(DISK_KINDS)}


def _orden(disco: Disk) -> tuple:
    # On an image-based system the root's partition is on `/sysroot`.
    arranque = not any(p.mountpoint in ("/", "/sysroot") for p in disco.partitions)
    return (disco.removable, arranque, PRIORIDAD.get(disco.kind or "", 9), disco.name)


# The tiles' choice of every drive.
ALL_DISKS = ""


def disk_choice_key(disk: Disk, disks) -> str:
    """How a disk chosen for the tiles is found again: its model and size,
    since `sda` changes between boots and plugs; its name only between two
    alike. Its serial number isn't read."""
    base = f"{disk.model or ''}|{disk.size_bytes or 0}"
    twins = sum(1 for other in disks if f"{other.model or ''}|{other.size_bytes or 0}" == base)
    return f"{base}|{disk.name}" if twins > 1 else base


def _sum_known(rates) -> Optional[float]:
    """The sum of the rates measured, or None if none was: a disk with no
    rate yet is not «0 B/s»."""
    known = [r for r in rates if r is not None]
    return sum(known) if known else None


class _DiskCard(Card):
    """A drive's card, with every widget the page fills on it: they go with
    the card when the drives change and the cards are rebuilt."""

    test_requested = Signal(str)

    def __init__(self, disco: Disk, palette: Palette) -> None:
        super().__init__(render.disk_label(disco))
        self.name = disco.name
        # Its health at a glance, first: a level and why.
        self.level = Label("")
        self.level.setFont(ui_font(theme.METRICS.base_pt, QFont.Weight.DemiBold))
        self.why = _muted_label()
        self.body.addWidget(self.level)
        self.body.addWidget(self.why)
        self.bar = StackedBar(palette)
        self.grid = InfoGrid()
        for campo in DISK_FIELDS:
            self.grid.add(_(campo))
        self.body.addWidget(self.bar)
        self.body.addWidget(self.grid)
        # Lo que este disco no tiene, dicho en vez de un guion.
        self.pie = _muted_label()
        self.pie.hide()
        self.body.addWidget(self.pie)
        self.fold = Plegable(_("storage.card.details"))
        self.detail = InfoGrid()
        for campo in DISK_DETAIL_FIELDS:
            self.detail.add(_(campo))
        self.fold.body.addWidget(self.detail)
        self.body.addWidget(self.fold)
        # El diagnóstico entero, cuando se ha leído. Nace escondido: sin
        # permisos no hay nada que plegar.
        self.smart = Plegable(_("storage.card.smart"))
        self.smart.body.addWidget(InfoGrid())
        self.smart.hide()
        self.smart_signature: tuple = ()
        self.body.addWidget(self.smart)
        self.body.addWidget(self._last_test_line())

    def _last_test_line(self) -> QWidget:
        """Its last disk test, in short, and under it the way to its tab:
        beside it, the link took the sentence's room in a narrow card."""
        self.test_line = QWidget()
        column = QVBoxLayout(self.test_line)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.test_summary = _muted_label()
        self.test_link = Button(_("memory.lasttest.open"))
        self.test_link.setObjectName("TextButton")
        self.test_link.setProperty("flush", True)
        self.test_link.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_link.clicked.connect(self._ask_for_its_test)
        column.addWidget(self.test_summary)
        column.addWidget(self.test_link, 0, Qt.AlignmentFlag.AlignLeft)
        self.test_line.hide()
        return self.test_line

    def _ask_for_its_test(self) -> None:
        self.test_requested.emit(self.name)


def _muted_label() -> QLabel:
    label = Label("")
    label.setObjectName("Muted")
    label.setWordWrap(True)
    label.setFont(ui_font(theme.METRICS.small_pt))
    return label


class StoragePage(ScrollPage):
    # El diagnóstico de los discos exige permisos, igual que el detalle de la
    # memoria. Sin un botón aquí, los campos aparecían vacíos y sin explicación
    # y no había forma de adivinar que la contraseña se pedía en otra pestaña.
    elevation_requested = Signal()
    permanent_requested = Signal()
    explain_requested = Signal()
    # A disk's last test asked to be opened in Performance: its name.
    disk_test_requested = Signal(str)
    # The drive the tiles show was chosen: its key, ALL_DISKS for all.
    disk_chosen = Signal(str)

    def __init__(self, palette: Palette, prefs: Preferences,
                 charts: Optional[ChartHistory] = None, parent=None):
        super().__init__(parent)
        self._p = palette
        self._candado = None
        self._first_reading = False
        self._virtual_machine = False
        # Each drive's card, by name, rebuilt whole when the drives change.
        self._cards: dict[str, _DiskCard] = {}
        # The disk tests to say on each card, and each drive's model.
        self._disk_tests: tuple = ()
        self._models: dict = {}
        self._prefs = prefs
        # The drive the tiles show (its `disk_choice_key`), and where every
        # drive's reading, writing and temperature are kept, chosen or not:
        # choosing one shows its history since Silux opened. Its own history
        # when the page is built alone.
        self._chosen = prefs.storage_disk
        self._charts = charts if charts is not None else ChartHistory()
        self._recorded_disks: set[str] = set()
        # When the last sample was taken: a chart that starts over starts
        # from it.
        self._sample_at = 0
        self._choices: tuple = ()
        self._discos: list = []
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

        header = self._build_header()
        # What permissions would bring, a line of the header, as on Memory.
        header.body.addWidget(self._build_elevation())
        layout.addWidget(header)

        # Every notice together under the header, before the figures: a drive
        # running out of spare can't come out under its temperature and free
        # gigabytes.
        self.notices = NoticeBlock()
        self._avisos_host = self.notices.add_host()
        self.module_notices = ModuleNotices(frozenset({"drivetemp"}))
        self.notices.add_widget(self.module_notices)
        layout.addWidget(self.notices)

        layout.addWidget(self._build_tiles())
        follow_charts(self._charts, {"storage/read": self.tile_read.chart,
                                     "storage/write": self.tile_write.chart,
                                     "storage/temperature": self.tile_temp.chart})

        disk_card = Card(_("storage.card.disks"), kind="nav.storage", color=self._p.muted)
        self.disks = Table([_(h) for h in DISK_HEADERS],
                           numeric=(False, False, False, True, True, True, True, True),
                           # Where it doesn't fit, without the rates, which the
                           # tiles above say of the drive picked; then without
                           # what is used, which the partitions say; and the
                           # model cut, before any other figure.
                           cede=(1,), spare=(COLUMNA_OCUPADO, RATE_COLUMNS),
                           pick_rows=True, icon_color=self._p.muted,
                           # A rate at its widest: past it, it changes to GB/s.
                           widest={column: [render.rate(999.9e6)] for column in RATE_COLUMNS})
        self.disks.row_picked.connect(self._on_row_picked)
        self.disks.locked_clicked.connect(self.elevation_requested)
        disk_card.body.addWidget(self.disks)
        layout.addWidget(disk_card)

        part_card = Card(_("storage.card.parts"), kind="topic.partitions", color=self._p.muted)
        self.parts = Table([_(h) for h in PART_HEADERS],
                           numeric=(False, False, False, True, True, True),
                           # Without what is free where it doesn't fit: the
                           # size and what is used give it.
                           cede=(2,), spare=(5,))
        part_card.body.addWidget(self.parts)
        layout.addWidget(part_card)

        self._cards_host = QVBoxLayout()
        self._cards_host.setSpacing(m.section_gap)
        layout.addLayout(self._cards_host)
        layout.addStretch(1)

        self._orden_actual: tuple = ()
        self._avisos_signature: tuple = ()

    # -- construcción -------------------------------------------------------

    def _build_header(self) -> QWidget:
        card = Card()
        self.title = Label(_("storage.loading"))
        self.title.setObjectName("Headline")
        self.title.setWordWrap(True)
        self.subtitle = Label("")
        self.subtitle.setObjectName("Subhead")
        self.subtitle.setWordWrap(True)
        self.total_bar = StackedBar(self._p)

        card.body.addWidget(self.title)
        card.body.addWidget(self.subtitle)
        # A real gap between the header's line and the bar: in compact mode
        # they were five pixels apart and, with its legend below, the bar
        # read as one more line of text. A widget and not an `addSpacing`,
        # which Qt squeezes when height runs short.
        hueco = QWidget()
        hueco.setFixedHeight(theme.METRICS.card_gap // 2)
        card.body.addWidget(hueco)
        card.body.addWidget(self.total_bar)
        return card

    def _build_tiles(self) -> QWidget:
        fila = ResponsiveRow(min_item_width=150)
        self.tile_read = StatTile(_("storage.tile.reading"), "", self._p)
        self.tile_write = StatTile(_("storage.tile.writing"), "", self._p)
        self.tile_free = StatTile(_("storage.tile.free"), "", self._p)
        self.tile_temp = StatTile(_("storage.tile.temperature"), render.temperature_unit(), self._p)
        for tile in (self.tile_read, self.tile_write, self.tile_free, self.tile_temp):
            fila.add(tile)
        # Lo más ancho que puede escribir cada una: un ritmo hasta lo de un
        # NVMe de quinta generación, un espacio hasta petabytes y tres
        # cifras de grados (también en Fahrenheit).
        for tile in (self.tile_read, self.tile_write):
            tile.reserve(render.possible_texts(render.rate, 16e9))
        self.tile_free.reserve(render.possible_texts(render.decimal_size, 1000 ** 5))
        self.tile_temp.reserve([render.temperature_figure(999.9)])
        # El espacio libre no se mueve de un segundo a otro: su curva sería una
        # recta que no dice nada.
        self.tile_free.chart.hide()
        intervalo = self._prefs.interval_s
        self.tile_read.chart.set_formatter(render.rate, intervalo)
        self.tile_write.chart.set_formatter(render.rate, intervalo)
        self.tile_temp.chart.set_formatter(
            lambda v: render.temperature(v, self._prefs.fahrenheit), intervalo)
        # Which drive the tiles show, every one or one: a single list above
        # them, for all of them.
        self.choice_box = box = ElidingComboBox(widest=40)
        box.setToolTip(_("storage.disks.tip"))
        box.activated.connect(self._on_choice_box)
        caption = Label(_("storage.disks.label"))
        caption.setObjectName("Muted")
        caption.setFont(ui_font(theme.METRICS.base_pt))
        choice = QHBoxLayout()
        # In from the edge as a section's content is: outside any section, it
        # began left of everything under it (the author's review of design A).
        choice.setContentsMargins(theme.METRICS.card_pad_h, 0, 0, 0)
        choice.setSpacing(8)
        choice.addWidget(caption)
        choice.addWidget(box)
        choice.addStretch(1)
        self.choice_row = choice
        # Said once when the drive chosen goes.
        self.chosen_gone = Label("")
        self.chosen_gone.setObjectName("Muted")
        self.chosen_gone.setWordWrap(True)
        self.chosen_gone.hide()
        column = QWidget()
        inside = QVBoxLayout(column)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.addLayout(self.choice_row)
        inside.addWidget(fila)
        inside.addWidget(self.chosen_gone)
        return column

    def _build_elevation(self) -> FoldingNotice:
        """What permissions would bring, as a notice: one line and its
        button; why, and what the helper does, under «More information»."""
        self.elevation_text = notice_label(_("storage.health.body"), "NoticeBody")
        self.elevation_hint = notice_label(_("storage.health.hint"), "NoticeHint")

        self.elevation_button = Button(_("perm.read.button"))
        self.elevation_button.clicked.connect(self.elevation_requested)
        self.permanent_button = boton_de_permiso_permanente()
        self.permanent_button.clicked.connect(self.permanent_requested)
        # «Qué hace esto», como en el aviso de Inicio: lo que pasa al dar
        # permisos y cómo darlos para siempre se cuenta en un sitio solo.
        self.explain_button = Button(_("perm.notice.explain"))
        self.explain_button.setObjectName("GhostButton")
        self.explain_button.clicked.connect(self.explain_requested)

        # No «Not now» or «Don't show again»: they put away Home's notice,
        # and this line stays, as the page's only way to ask for permissions.
        fila = FoldingRow()
        fila.set_margins(0, 4, 0, 0)
        fila.add_widget(self.explain_button)
        fila.add_stretch(1)

        notice = FoldingNotice(_("storage.health.line"), tone="action")
        # A line of the page with its button, as on every page.
        notice.make_inline()
        # First, where the one that gives permissions goes: with the helper
        # out of date it's the only thing to do, as in Home's notice.
        notice.add_button(self.permanent_button)
        notice.add_button(self.elevation_button)
        notice.add_detail(self.elevation_text)
        notice.add_detail(self.elevation_hint)
        notice.add_detail(fila)
        self.elevation_card = notice
        return notice

    # -- actualización ------------------------------------------------------

    def apply(self, snapshot: Snapshot) -> None:
        discos = sorted(snapshot.disks, key=_orden)
        self._swaps = snapshot.system.swaps
        self._virtual_machine = snapshot.cpu.in_virtual_machine
        self._first_reading = snapshot.first_reading
        # El diagnóstico (SMART) lo guarda un permiso mientras exista esta
        # nota; de él salen las horas, lo escrito, la vida y, en un SATA sin
        # `drivetemp`, la temperatura.
        self._candado = snapshot.permission_note("disks.health")
        self._apply_header(discos)
        self.record(snapshot)
        self._apply_tables(discos)
        self._apply_cards(discos)
        self._apply_avisos(discos)
        self.module_notices.apply(snapshot.driver_hints)
        self.notices.settle()
        # La tarjeta solo estorba cuando ya no hace falta.
        # A virtual disk or an eMMC has no diagnosis to unlock.
        reales = [x for x in discos if x.keeps_smart]
        leidos = sum(1 for x in reales if x.health.power_on_hours is not None)
        self.elevation_card.setVisible(bool(reales) and leidos < len(reales))
        # En los dos sentidos: si el diagnóstico deja de estar (los permisos
        # eran de esta sesión y el ayudante se fue), la tarjeta vuelve a decir
        # lo del principio y no «leídos 2 de 5».
        outdated = snapshot.privileged.outdated
        self.elevation_text.setText(
            _("perm.outdated.body") if outdated
            else _("storage.health.read").format(n=leidos, total=len(reales)) if leidos
            else _("storage.health.body"))
        # Updating the helper is what brings it back: its button is the one
        # left, as in Home's notice; then the line is what is happening.
        self.elevation_card.set_line(self.elevation_text.text() if outdated
                                     else _("storage.health.line"))
        self.elevation_text.setVisible(not outdated)
        self.elevation_button.setVisible(not outdated)
        self.elevation_hint.setVisible(not outdated)
        self.explain_button.setVisible(not outdated)
        self.elevation_card.update_fold()

    @once_per_snapshot
    def record(self, snapshot: Snapshot) -> None:
        """The tiles at the top, which keep the history of reading and
        writing: with the page closed the window calls only this, and each
        drive's cards and tables catch up when it is opened."""
        self._first_reading = snapshot.first_reading
        self._sample_at = snapshot.monotonic_ns
        disks = sorted(snapshot.disks, key=_orden)
        self._remember(disks, self._sample_at)
        self._fill_choices(disks)
        self._apply_tiles(disks)

    # -- one drive at a time ---------------------------------------------------

    def _series(self, name: str) -> tuple[Series, Series, Optional[Series]]:
        """The reading, writing and temperature series of drive `name`;
        ALL_DISKS, every drive's sum, has no temperature."""
        if name == ALL_DISKS:
            return Series("disks/read", "B/s"), Series("disks/write", "B/s"), None
        return (Series(f"disk:{name}/read", "B/s"), Series(f"disk:{name}/write", "B/s"),
                Series(f"disk:{name}/temp", "°C"))

    def _remember(self, disks, at: int) -> None:
        """Each drive's reading, writing and temperature, and every drive's
        sum, kept whether or not the tiles show them."""
        for disk in disks:
            read, write, temperature = self._series(disk.name)
            self._charts.record(read, disk.io.read_rate_bps, at)
            self._charts.record(write, disk.io.write_rate_bps, at)
            if disk.temp_c is not None:
                self._charts.record(temperature, disk.temp_c, at)
        read, write, _none = self._series(ALL_DISKS)
        self._charts.record(read, _sum_known(disk.io.read_rate_bps for disk in disks), at)
        self._charts.record(write, _sum_known(disk.io.write_rate_bps for disk in disks), at)
        present = {disk.name for disk in disks}
        for gone in self._recorded_disks - present:
            for series in self._series(gone):
                self._charts.drop(series.key)
        self._recorded_disks = present

    def _chosen_disk(self, discos) -> Optional[Disk]:
        if self._chosen == ALL_DISKS:
            return None
        return next((x for x in discos if disk_choice_key(x, discos) == self._chosen), None)

    def _fill_choices(self, discos) -> None:
        """The choice boxes: rebuilt only when the drives change."""
        choices = tuple((disk_choice_key(x, discos), render.disk_label(x)) for x in discos)
        if choices != self._choices:
            self._choices = choices
            box = self.choice_box
            box.blockSignals(True)
            box.clear()
            box.addItem(_("storage.disks.all"), ALL_DISKS)
            for key, label in choices:
                box.addItem(label, key)
            box.blockSignals(False)
            box.updateGeometry()
        chosen = self._chosen_disk(discos)
        if self._chosen != ALL_DISKS and chosen is None:
            # Gone while shown: back to every drive, said once. Not there
            # when Silux opened: every drive, without a word.
            if any(key == self._chosen for key, _label in getattr(self, "_seen", ())):
                gone = next(label for key, label in self._seen if key == self._chosen)
                self.chosen_gone.setText(_("storage.disks.gone").format(disk=gone))
                self.chosen_gone.show()
            self._chosen = ALL_DISKS
        self._seen = choices
        box = self.choice_box
        index = box.findData(self._chosen)
        if index >= 0 and box.currentIndex() != index:
            box.blockSignals(True)
            box.setCurrentIndex(index)
            box.blockSignals(False)

    def _on_choice_box(self, index: int) -> None:
        box = self.sender()
        self.choose(box.itemData(index) if box is not None else ALL_DISKS)

    def _on_row_picked(self, row: int) -> None:
        if 0 <= row < len(self._discos):
            key = disk_choice_key(self._discos[row], self._discos)
            # The row already chosen, pressed again: every drive.
            self.choose(ALL_DISKS if key == self._chosen else key)

    def choose(self, key: str) -> None:
        """Show `key`'s drive in the tiles, ALL_DISKS for every one, with its
        history since Silux opened; remembered by the window."""
        if key == self._chosen:
            return
        self._chosen = key
        self.chosen_gone.hide()
        disks = self._discos
        self._fill_choices(disks)
        self._apply_tiles(disks)
        self._mark_row(disks)
        self.disk_chosen.emit(key)

    def _mark_row(self, discos) -> None:
        chosen = self._chosen_disk(discos)
        self.disks.set_picked(discos.index(chosen) if chosen is not None else None)

    def _apply_avisos(self, discos) -> None:
        """Above the tables, which drives need attention and how much, in
        one line: why, and what to do, go in each drive's card, once."""
        locked = self._candado is not None
        verdicts = [(disco, disk_health.verdict(disco.health, locked=locked)) for disco in discos]
        flagged = [(disco, verdict.level) for disco, verdict in verdicts
                   if verdict.level in (disk_health.BACKUP, disk_health.WATCH)]
        firma = tuple((d.name, d.model, level) for d, level in flagged)
        if firma == self._avisos_signature:
            return
        self._avisos_signature = firma

        clear_layout(self._avisos_host)
        if not flagged:
            return
        line, more = render.disk_attention(flagged)
        notice = FoldingNotice(
            line, tone="bad" if any(level == disk_health.BACKUP for _d, level in flagged)
            else "warn")
        notice.add_detail(notice_label(more, "NoticeBody"))
        self._avisos_host.addWidget(notice)

    def _apply_header(self, discos) -> None:
        if not discos:
            self.title.setText(_("storage.none"))
            self.subtitle.setText("")
            self.total_bar.hide()
            return

        total = sum(x.size_bytes or 0 for x in discos)
        usado = sum(x.used_bytes or 0 for x in discos)
        self.title.setText(_("storage.title.one" if len(discos) == 1
                             else "storage.title").format(
            tam=render.decimal_size(total), n=len(discos)))
        self.title.setToolTip(render.size(total))
        # One line (the author's review of the headers): the kinds and what
        # is used, «2 × NVMe · 2 × SSD · 2 × HDD · 1.8 TB ocupados». The
        # mounted partitions are in their table.
        montadas = sum(len(x.mounted_partitions) for x in discos)
        used = (_("storage.header.used").format(tam=render.decimal_size(usado)) if montadas
                else _("storage.subtitle.none"))
        self.subtitle.setText(" · ".join((*render.disk_kinds(discos), used)))
        self.subtitle.setToolTip(render.size(usado) if montadas else "")

        if total and usado:
            # Tres trozos, no dos. Restarle lo ocupado a la capacidad da un
            # «libre» que se cree que todo el disco está montado, y en un
            # equipo con Windows al lado eso son cientos de gigas contados
            # como libres que no lo están. Lo libre de verdad es lo que dicen
            # las particiones montadas; el resto del disco es otra cosa y se
            # dice aparte.
            self.total_bar.set_segments(
                self._segmentos(discos), total=total, formatter=render.decimal_size,
                hover=render.size)
            self.total_bar.show()
        else:
            self.total_bar.hide()

    def _segmentos(self, discos) -> list:
        usado, libre, reservado, swap, sin_montar = render.space(
            discos, getattr(self, "_swaps", ()))
        segmentos = [render.Segment("used", _("storage.col.used"), usado, "accent"),
                     render.Segment("free", _("storage.col.free"), libre, "line")]
        if reservado:
            segmentos.append(render.Segment("reserved", _("storage.bar.reserved"), reservado,
                                            "muted/0.45", _("storage.bar.reserved.tip")))
        if swap:
            segmentos.append(render.Segment("swap", _("storage.bar.swap"), swap,
                                            "accent/0.45", _("storage.bar.swap.tip")))
        if (zfs := render.in_zfs_pool(discos)):
            segmentos.append(render.Segment("zfs", _("storage.bar.zfs"), zfs,
                                            "accent/0.3", _("storage.bar.zfs.tip")))
        if sin_montar:
            segmentos.append(render.Segment("unmounted", _("storage.bar.unmounted"),
                                            sin_montar, "muted"))
        return segmentos

    def _apply_tiles(self, disks) -> None:
        """The tiles' figures, and their charts showing the history of the
        drive chosen (`_remember` keeps every drive's)."""
        self._discos = list(disks)
        chosen = self._chosen_disk(disks)
        first = self._first_reading
        if chosen is not None:
            reading, writing = chosen.io.read_rate_bps, chosen.io.write_rate_bps
            # Its box already names it.
            how_many = ""
        else:
            # Every drive's sum, not the system drive's: on a machine with five
            # disks the figure that matters is how much is moving in all.
            # Which one moves is in the table below.
            reading = _sum_known(disk.io.read_rate_bps for disk in disks)
            writing = _sum_known(disk.io.write_rate_bps for disk in disks)
            # Of a single one there is no sum: which it is.
            how_many = (disks[0].name if len(disks) == 1
                        else _("storage.tile.sum").format(n=len(disks)))
        read_series, write_series, _none = self._series(chosen.name if chosen else ALL_DISKS)
        self._charts.show("storage/read", read_series)
        self._charts.show("storage/write", write_series)
        self.tile_read.update_value(render.first_or(reading, render.rate(reading), first),
                                    word=reading is None and first)
        self.tile_write.update_value(render.first_or(writing, render.rate(writing), first),
                                     word=writing is None and first)
        self.tile_read.set_detail(how_many)
        self.tile_write.set_detail(how_many)

        free = [p.free_bytes for disk in disks for p in disk.mounted_partitions
                if p.free_bytes is not None]
        self.tile_free.update_value(render.decimal_size(sum(free)) if free else render.DASH)
        self.tile_free.setToolTip(render.size(sum(free)) if free else "")
        # Also cleared: with the last mounted partition gone, its count stayed.
        self.tile_free.set_detail(
            _("storage.tile.inparts.one" if len(free) == 1
              else "storage.tile.inparts").format(n=len(free)) if free else "")

        # The highest of the drives', or the one chosen's.
        temperatures = [(disk.temp_c, disk) for disk in ([chosen] if chosen is not None else disks)
                        if disk.temp_c is not None]
        # The unit with or without a figure: it kept «°C» in °F when no disk
        # gave its temperature.
        self.tile_temp.set_unit(render.temperature_unit(self._prefs.fahrenheit))
        if temperatures:
            # By the figure, not the whole pair: with two disks at the same
            # temperature Python goes on to compare the Disks, which can't be
            # ordered.
            celsius, disk = max(temperatures, key=lambda pair: pair[0])
            shown = render.in_temperature_unit(celsius, self._prefs.fahrenheit)
            series = self._series(disk.name)[2]
            if chosen is not None:
                self._charts.show("storage/temperature", series)
            else:
                # The hottest disk's: when another one is, the chart starts
                # over from this sample.
                self._charts.add("storage/temperature", series, None, at=self._sample_at)
            self.tile_temp.update_value(render.temperature_figure(shown))
            # Under it, whose it is; and with more than one to choose from,
            # that it is the highest: «Hottest» over 35 °C read as very hot.
            self.tile_temp.set_detail(
                disk.name if len(temperatures) == 1
                else _("storage.tile.highest").format(disk=disk.name))
            paint_level(self.tile_temp.value, disk.temp_level)
        else:
            self.tile_temp.update_value(render.DASH)
            self.tile_temp.set_detail(_("storage.notemp"))
            paint_level(self.tile_temp.value, thermal.OK)

    def _apply_tables(self, discos) -> None:
        d = render.DASH
        self._discos = list(discos)
        self.disks.set_rows([
            (x.name,
             x.model or d,
             render.disk_kind(x.kind),
             render.decimal_size(x.size_bytes),
             render.decimal_size(x.used_bytes) if x.used_bytes else d,
             render.temperature(x.temp_c, self._prefs.fahrenheit),
             render.first_or(x.io.read_rate_bps, render.rate(x.io.read_rate_bps),
                             self._first_reading),
             render.first_or(x.io.write_rate_bps, render.rate(x.io.write_rate_bps),
                             self._first_reading))
            for x in discos
        ] or [(_("storage.none"), d, d, d, d, d, d, d)],
            # The padlock its card has: with permissions, its SMART may say it.
            locked={(row, COLUMNA_TEMPERATURA): (self._p.info,
                                                 self._lock_tip("gpu.sensor.temp", x))
                    for row, x in enumerate(discos) if "gpu.sensor.temp" in self._candados_de(x)},
            kinds=[icons.drive_icon(x, self._virtual_machine) for x in discos])
        self._mark_row(discos)
        for fila, x in enumerate(discos):
            self.disks.set_cell_tooltip(fila, COLUMNA_TEMPERATURA,
                                        self._por_que_sin_temperatura(x))
            self.disks.set_cell_level(fila, COLUMNA_TEMPERATURA, x.temp_level)
            # The binary figures on hover, as the capacity in a disk's card.
            self.disks.set_cell_tooltip(fila, COLUMNA_CAPACIDAD, render.size(x.size_bytes))
            self.disks.set_cell_tooltip(fila, COLUMNA_OCUPADO,
                                        render.size(x.used_bytes) if x.used_bytes else "")

        filas = [
            (p.name, p.filesystem or d, p.mountpoint or d,
             render.decimal_size(p.size_bytes),
             _("sys.value.pct").format(valor=render.decimal_size(p.used_bytes),
                                       pct=render.whole_share(p.used_bytes, p.size_bytes))
             if p.used_percent is not None else d,
             render.decimal_size(p.free_bytes))
            for x in discos for p in x.mounted_partitions
        ]
        self.parts.set_rows(filas or [(_("storage.nomounted"), d, d, d, d, d)])
        montadas = [p for x in discos for p in x.mounted_partitions]
        for fila, p in enumerate(montadas):
            for columna, valor in ((3, p.size_bytes), (4, p.used_bytes), (5, p.free_bytes)):
                self.parts.set_cell_tooltip(fila, columna, render.size(valor) if valor else "")

    def _apply_cards(self, discos) -> None:
        nombres = tuple(x.name for x in discos)
        if nombres != self._orden_actual:
            self._orden_actual = nombres
            clear_layout(self._cards_host)
            self._cards = {}
            fila = ResponsiveRow(min_item_width=360)
            for disco in discos:
                card = _DiskCard(disco, self._p)
                card.grid.locked_clicked.connect(self.elevation_requested)
                card.test_requested.connect(self.disk_test_requested)
                self._cards[disco.name] = card
                fila.add(card)
            self._cards_host.addWidget(fila)

        for disco in discos:
            self._fill(disco)
            self._paint_health(disco)
        self._paint_disk_tests(discos)

    # A level's colour: the palette's own for fine, watch and back it up.
    HEALTH_COLOURS = {disk_health.FINE: "ok", disk_health.WATCH: "warn",
                      disk_health.BACKUP: "crit"}

    def _paint_health(self, disco: Disk) -> None:
        """The disk's health, from what it or the specification declares,
        never a threshold of ours (`disk_health`)."""
        card = self._cards.get(disco.name)
        if card is None:
            return
        level, why = card.level, card.why
        locked = self._candado is not None and disco.asks_for_smart
        verdict = disk_health.verdict(disco.health, locked=locked)
        text = f"● {render.disk_health_level(verdict.level)}"
        if level.text() != text:
            level.setText(text)
        colour = self.HEALTH_COLOURS.get(verdict.level, "muted")
        level.setStyleSheet(f"color: {getattr(self._p, colour)};")
        sentence = render.disk_health_text(verdict, virtual=disco.kind == "Virtual",
                                           mmc=disco.transport == "mmc",
                                           usb=disco.transport == "usb",
                                           sd=disco.kind == "SD")
        if why.text() != sentence:
            why.setText(sentence)

    def set_disk_tests(self, results) -> None:
        """The disk tests saved, newest first: each disk says its last."""
        self._disk_tests = tuple(results or ())
        self._paint_disk_tests()

    def _paint_disk_tests(self, discos=None) -> None:
        from ... import disktest
        from .disktest import PROFILE_NAMES

        models = {d.name: d.model for d in (discos or ())} or self._models
        self._models = models
        for name, card in self._cards.items():
            line, summary = card.test_line, card.test_summary
            last = next((r for r in self._disk_tests
                         if r.is_of((name,), models.get(name))), None)
            line.setVisible(last is not None)
            if last is None:
                continue
            figures = []
            for direction, key in (("read", "storage.lasttest.read"),
                                   ("write", "storage.lasttest.write")):
                measure = last.measure(disktest.headline_test(last.profile), direction)
                middle = measure.median if measure is not None else None
                if middle is not None:
                    figures.append(_(key).format(
                        rate=unbroken(render.disk_rate(middle.bytes_per_second))))
            # Another profile's figures aren't the standard's: it is named.
            summary.setText(_("storage.lasttest" if last.profile == "standard"
                              else "storage.lasttest.profile").format(
                figures=" · ".join(figures) or render.DASH, profile=_(PROFILE_NAMES.get(
                    last.profile, "disktest.profile.standard")).lower(),
                when=time.strftime("%d/%m/%Y %H:%M", time.localtime(last.timestamp))))

    def _fill(self, disco: Disk) -> None:
        d = render.DASH
        card = self._cards.get(disco.name)
        if card is None:
            return
        grid, barra = card.grid, card.bar
        # One whose kind isn't known is still a drive: the section's.
        card.set_kind(icons.drive_icon(disco, self._virtual_machine) or "nav.storage",
                      self._p.muted)

        usado = disco.used_bytes
        if disco.size_bytes and usado:
            # The same split as the bar above: the rest of the disk was all
            # «Libre» here, and above it was not.
            barra.set_segments(self._segmentos([disco]), total=disco.size_bytes,
                               formatter=render.decimal_size, hover=render.size)
            barra.show()
        else:
            barra.hide()

        f = grid.set
        # Every disk has a model; one the kernel doesn't publish shows «—»,
        # why on hover (docs/convenciones.md).
        f(_("storage.col.model"), disco.model or d,
          tooltip=None if disco.model else _("storage.na.model"))
        # A disk has a maker and a kind even when it doesn't say them: «—»,
        # the why on hover (docs/convenciones.md). A virtual disk has no maker.
        virtual_disk = disco.kind == "Virtual"
        f(_("gpu.field.vendor"), disco.vendor or d,
          tooltip=None if disco.vendor else _(
              "storage.na.vendor.mmc" if disco.transport == "mmc" else "storage.na.vendor"))
        grid.set_visible(_("gpu.field.vendor"), bool(disco.vendor) or not virtual_disk)
        # Over USB a fixed disk's kind can't be known.
        kind_unknown = disco.kind is None and disco.transport == "usb"
        f(_("gpu.vram.type"), render.disk_kind(disco.kind),
          tooltip=_("storage.na.kind.usb") if kind_unknown else _("storage.tip.kind"))
        # What the disk said of itself behind a USB bridge: how fast it spins
        # (a disk that doesn't spin has no row), and the bridge apart.
        spins = bool(disco.rotation_rpm)
        f(_("storage.field.rpm"), render.rpm(disco.rotation_rpm) if spins else d)
        grid.set_visible(_("storage.field.rpm"), spins)
        f(_("storage.field.bus"), render.disk_bus(disco.transport))
        f(_("storage.field.bridge"), render.maker(disco.usb_bridge) if disco.usb_bridge else d)
        grid.set_visible(_("storage.field.bridge"), bool(disco.usb_bridge))
        f(_("storage.col.size"), render.decimal_size(disco.size_bytes),
          tooltip=render.size(disco.size_bytes))
        # The link the disk runs over: an NVMe's PCIe one, a SATA port's own,
        # or the USB port's of a bridge. Without one (eMMC, a virtual disk)
        # the row doesn't exist, and doesn't show.
        link = render.disk_link(disco)
        note = render.disk_link_note(disco)
        f(_("gpu.clock.link"), render.disk_link_full(disco),
          tooltip=note or render.disk_port_spare(disco))
        why = render.disk_link_why(disco)
        grid.set_report_text(_("gpu.clock.link"), f"{link} ({why})" if why else "")
        grid.set_visible(_("gpu.clock.link"), link != d)
        t = card.detail.set
        t(_("storage.field.firmware"), disco.firmware or d)
        t(_("storage.field.logical"), f"{disco.logical_sector} B" if disco.logical_sector else d)
        t(_("storage.field.physical"), f"{disco.physical_sector} B" if disco.physical_sector else d,
          tooltip=_("storage.tip.physical"))
        t(_("storage.field.scheduler"), disco.scheduler or d,
          tooltip=_("storage.tip.scheduler"))
        descartes = render.trim(disco)
        t(_("storage.field.trim"), descartes or d, tooltip=_("storage.tip.trim"))
        card.detail.set_visible(_("storage.field.trim"), bool(descartes))
        self._fill_smart(card, disco)
        # Each field has its datum or its padlock, never both in one sample:
        # taken away and put back, it laid the whole page out again every
        # second.
        locked = self._candados_de(disco)

        def g(key: str, value: str, tooltip: Optional[str] = None) -> None:
            if key in locked:
                grid.set_locked(_(key), self._p.info, self._lock_tip(key, disco))
            else:
                grid.set(_(key), value, tooltip=tooltip)

        g("gpu.sensor.temp", render.temperature(disco.temp_c, self._prefs.fahrenheit),
          tooltip=self._por_que_sin_temperatura(disco))
        paint_level(grid.value_label(_("gpu.sensor.temp")), disco.temp_level)
        limits = render.temperature_limits(disco.temp_high_c, disco.temp_critical_c,
                                           self._prefs.fahrenheit)
        grid.set(_("storage.field.templimits"), limits or d,
                 tooltip=_("storage.tip.templimits"))
        grid.set_visible(_("storage.field.templimits"), bool(limits))

        health = disco.health
        g("storage.field.hours",
          f"{render.thousands(health.power_on_hours)} h" if health.power_on_hours else d)
        g("storage.field.written",
          render.decimal_size(health.written_bytes) if health.written_bytes else d,
          tooltip=_("storage.tip.written"))
        g("storage.field.life", render.disk_life(health), tooltip=_("storage.tip.life"))
        # The remaining life is the wear of an SSD's cells. A disk of platters
        # keeps no such count: neither a dash nor a padlock, it doesn't exist.
        platters = disco.kind == "HDD"
        # A virtual disk has no diagnosis, temperature or wear: what QEMU
        # answers is made up. An eMMC or an SD card keeps no SMART either.
        virtual = disco.kind == "Virtual"
        without_smart = not disco.keeps_smart
        # A counter in a unit nobody knows is not shown: it said less was
        # written than the disk holds.
        unit_unknown = health.counters_unit_unknown
        # A unit only guessed, and nothing mounted to check it against.
        unchecked = health.counters_unchecked
        # With its SMART read and no such counter, the disk does not keep it:
        # rule 5, hidden and named below instead of a dash.
        not_counted = (health.power_on_hours is not None and health.written_bytes is None
                       and not unit_unknown and not unchecked)
        # A flash drive over USB answered no diagnosis with the permissions
        # given: it keeps none, so its rows aren't dashes but absent.
        flash_without_smart = (disco.kind == "Flash" and not locked
                               and health.power_on_hours is None and disco.temp_c is None)
        # What the disk doesn't have (a virtual disk's, an eMMC's or an SD
        # card's diagnosis, a flash drive's) goes, its why on the card's title;
        # what it has and doesn't give is «—», its why on hover. Decided
        # once per sample: shown and then hidden, a pen drive's
        # row moved on every sample.
        absent = without_smart or flash_without_smart
        grid.set_visible(_("storage.field.written"), not absent)
        for key in ("gpu.sensor.temp", "storage.field.hours"):
            grid.set_visible(_(key), not absent)
        # Its diagnosis read and no temperature in it: the disk doesn't give
        # one there.
        no_temperature = (health.power_on_hours is not None and disco.temp_c is None
                          and not absent)
        # drivetemp reads a SATA disk by another command that some support.
        sata = disco.kind != "NVMe" and disco.transport != "usb"
        # An SSD whose SMART was read and gives no wear the way the standard
        # counts it (a KIOXIA's 173 at 141 % says nothing).
        no_life = (health.power_on_hours is not None and health.life_left_percent is None
                   and not (platters or absent))
        # A disk of platters has no «remaining life», which is an SSD's
        # cells' wear: the row isn't there (docs/convenciones.md).
        grid.set_visible(_("storage.field.life"), not (absent or platters))

        def dash(key: str, why: str) -> None:
            if why and key not in locked:
                grid.set(_(key), d, tooltip=why)

        if no_temperature:
            dash("gpu.sensor.temp", _("storage.na.temp.sata" if sata else "storage.na.temp"))
        if no_life:
            dash("storage.field.life", render.disk_life_missing(health))
        if not virtual:
            dash("storage.field.written", " ".join(t for t in (
                _("storage.na.written.unit") if unit_unknown else "",
                _("storage.na.written.unchecked") if unchecked else "",
                _("storage.na.written") if not_counted else "") if t))
        # An eMMC's or SD card's, its health block says in view
        # (`disk.health.mmc.text`): not again on the title.
        card.set_title_tooltip(" ".join(t for t in (
            _("storage.na.virtual") if virtual else "",
            _("storage.na.flash") if flash_without_smart else "",
            _("storage.na.read.unchecked") if health.read_unchecked else "") if t))
        # A slow USB link stays under the card: not a gap, something the user
        # can fix (another port).
        text = (note or "") if disco.transport == "usb" else ""
        card.pie.setText(text)
        card.pie.setVisible(bool(text))

    def _fill_smart(self, card: _DiskCard, disco: Disk) -> None:
        """La tabla entera del diagnóstico, plegada, cuando hay permisos."""
        pliegue = card.smart
        filas = tuple(render.smart_rows(disco.health, self._prefs.fahrenheit,
                                        spinning=disco.kind == "HDD")) \
            if disco.health.power_on_hours is not None else ()
        pliegue.setVisible(bool(filas))
        nombres = tuple(n for n, _v in filas)
        vieja = pliegue.body.itemAt(0).widget()
        if nombres != card.smart_signature:
            card.smart_signature = nombres
            nueva = InfoGrid()
            for nombre, valor in filas:
                nueva.add(nombre)
                nueva.set(nombre, valor)
            pliegue.body.replaceWidget(vieja, nueva)
            let_go(vieja)
        else:
            for nombre, valor in filas:
                vieja.set(nombre, valor)

    def _por_que_sin_temperatura(self, disco: Disk) -> str:
        """Lo que explica el guion de un disco que no da su temperatura, o
        que la que da no lleva color: no declara límites."""
        if disco.temp_c is not None:
            return ("" if disco.temp_high_c is not None or disco.temp_critical_c is not None
                    else _("storage.tip.nolimits"))
        if disco.kind == "NVMe":
            return _("storage.tip.notemp.nvme")
        # Its sentence is a SATA disk's (SMART or drivetemp). A flash drive,
        # a virtual disk, an eMMC or a disk behind USB has neither road: a
        # bare «—», its card says what it lacks.
        if (disco.transport == "usb" or disco.kind == "Flash"
                or not disco.keeps_smart):
            return ""
        # Its diagnosis already read: as its card says it.
        if disco.health.power_on_hours is not None:
            return _("storage.na.temp.sata")
        return _("storage.tip.notemp")

    def _lock_tip(self, key: str, disk: Disk) -> str:
        """A padlock's tooltip. A SATA disk's temperature also says its other
        road, which needs no permissions: drivetemp."""
        other = self._por_que_sin_temperatura(disk) if key == "gpu.sensor.temp" else ""
        return "\n\n".join(t for t in (render.lock_tooltip(self._candado), other) if t)

    def _candados_de(self, disco: Disk) -> set[str]:
        """Los campos que llevan candado, y no guion: lo que el diagnóstico
        daría con permisos.

        Mientras no se haya leído el de este disco: después, lo que siga
        faltando es que el disco no lo cuenta, y se esconde y se dice al pie.
        """
        if (self._candado is None or disco.health.power_on_hours is not None
                or not disco.asks_for_smart):
            return set()
        salud = disco.health
        faltan = {
            "gpu.sensor.temp": disco.temp_c is None,
            "storage.field.hours": True,
            "storage.field.written": not salud.written_bytes,
            # The kind, not `rotational`: the kernel sets it on almost
            # anything over USB.
            "storage.field.life": salud.life_left_percent is None
            and disco.kind != "HDD",
        }
        return {clave for clave, falta in faltan.items() if falta}
