"""Dispositivos: lo que hay enchufado al equipo.

USB, sonido, cámaras y el adaptador Bluetooth. No es hardware del equipo
sino de alrededor, y por eso no va en Placa base.

El USB es un árbol: cada cosa cuelga del concentrador al que está enchufada,
que es como se entiende por qué un disco va lento (cuelga de un concentrador
de USB 2). Los concentradores están en el árbol pero no cuentan como
dispositivos: nadie tiene «diecisiete dispositivos USB» por tener dos.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QBrush, QFontMetrics
from PySide6.QtWidgets import (
    QHeaderView,
    QLabel,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolTip,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ... import render
from ...i18n import _
from ...model import Snapshot
from ...settings import Preferences
from .. import icons, theme
from ..labels import Label
from ..theme import Palette, ui_font, value_font
from ..widgets import Card, ChipRow, InfoGrid, ResponsiveRow, ScrollPage, Table, let_go
from .board import PCI_KINDS

USB_HEADERS = ("dev.col.device", "dev.col.maker", "dev.col.kind", "dev.col.speed")
SOUND_HEADERS = ("dev.col.card", "dev.col.where")
CAMERA_HEADERS = ("dev.col.camera", "dev.col.type")
NODRIVER_HEADERS = ("dev.col.device", "dev.col.kind", "dev.col.id")
DONDE_SUENA = {"hdmi": "dev.sound.where.gpu", "board": "dev.sound.where.board",
               "usb": "dev.sound.where.usb", "virtual": "dev.sound.where.virtual"}

# Where a row of the USB tree keeps its icon (`icons.usb_icon`), if any.
ROLE_KIND = int(Qt.ItemDataRole.UserRole) + 1


class _KindDelegate(QStyledItemDelegate):
    """The USB tree's first column: each device's icon before its name, and
    the same room on a row without one, so that a level's names line up."""

    def __init__(self, color: str, tree: QTreeWidget):
        super().__init__(tree)
        self._color = color
        self._tree = tree
        # Whether room is kept for the icons (`_DeviceTree.fit`).
        self.room = False

    def initStyleOption(self, option, index) -> None:  # noqa: N802
        super().initStyleOption(option, index)
        if self.room:
            side = icons.kind_side(QFontMetrics(option.font).height())
            option.features |= QStyleOptionViewItem.ViewItemFeature.HasDecoration
            # Qt adds its own margin after it, before the text.
            option.decorationSize = QSize(side + 2, side)

    def paint(self, painter, option, index) -> None:
        super().paint(painter, option, index)
        kind = index.data(ROLE_KIND)
        if not kind or not self.room:
            return
        cell = QStyleOptionViewItem(option)
        self.initStyleOption(cell, index)
        box = self._tree.style().subElementRect(
            QStyle.SubElement.SE_ItemViewItemDecoration, cell, self._tree)
        icons.paint_kind(painter, kind, self._color, box.left(),
                         box.top() + box.height() / 2, cell.decorationSize.height())


class _DeviceTree(QTreeWidget):
    """The USB tree. In a narrow window its icons go first, as in a table
    (`widgets.Table`); then the maker's column is cut, and then the longest
    of the name and what it is. A cut text is whole on hover, and the speed
    is never cut. Only where nothing more can give does it scroll."""

    NAME, MAKER, KIND = 0, 1, 2

    def __init__(self, color: str):
        super().__init__()
        self.icons = _KindDelegate(color, self)
        self.setItemDelegateForColumn(self.NAME, self.icons)
        self._any_icon = False
        header = self.header()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setStretchLastSection(True)
        header.setMinimumSectionSize(1)

    def set_any_icon(self, any_icon: bool) -> None:
        """Whether any row has an icon; with none, the names keep the edge."""
        self._any_icon = any_icon
        self.fit()

    def _asked(self) -> dict[int, int]:
        """What each column shown asks for, whole."""
        header = self.header()
        return {c: max(self.sizeHintForColumn(c), header.sectionSizeHint(c))
                for c in range(self.columnCount()) if not self.isColumnHidden(c)}

    def fit(self) -> None:
        room = self.viewport().width()
        if room <= 0:
            return
        before = self.icons.room
        self.icons.room = self._any_icon
        widths = self._asked()
        if self._any_icon and sum(widths.values()) > room:
            self.icons.room = False
            widths = self._asked()
        least = self.fontMetrics().averageCharWidth() * 14
        floors = {c: min(widths[c], max(least, self.header().sectionSizeHint(c)))
                  for c in (self.NAME, self.MAKER, self.KIND) if c in widths}
        over = sum(widths.values()) - room
        for group in ((self.MAKER,), (self.NAME, self.KIND)):
            while over > 0:
                longer = [c for c in group if c in floors and widths[c] > floors[c]]
                if not longer:
                    break
                widest = max(longer, key=lambda c: widths[c])
                taken = min(over, widths[widest] - floors[widest], 8)
                widths[widest] -= taken
                over -= taken
        for column, width in widths.items():
            if self.columnWidth(column) != width:
                self.setColumnWidth(column, width)
        if self.icons.room != before:
            self.scheduleDelayedItemsLayout()

    def is_cut(self, index) -> bool:
        """Whether a cell's text doesn't fit whole in its column."""
        return self.sizeHintForIndex(index).width() > self.visualRect(index).width()

    def viewportEvent(self, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.ToolTip:
            index = self.indexAt(event.pos())
            if index.isValid() and self.is_cut(index):
                tip = "\n\n".join(t for t in (index.data(), index.data(
                    Qt.ItemDataRole.ToolTipRole)) if t)
                QToolTip.showText(event.globalPos(), tip, self.viewport())
                return True
        return super().viewportEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.fit()


class DevicesPage(ScrollPage):

    def __init__(self, palette: Palette, prefs: Preferences, parent=None):
        super().__init__(parent)
        self._p = palette
        self._prefs = prefs
        m = theme.METRICS

        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root = QWidget()
        root.setObjectName("Root")
        self.setWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(m.page_margin, m.page_margin, m.page_margin, m.page_margin)
        layout.setSpacing(m.section_gap)

        cabecera = Card()
        self.title = Label(_("dev.title.none"))
        self.title.setObjectName("Headline")
        self.title.setWordWrap(True)
        self.subtitle = Label("")
        self.subtitle.setObjectName("Subhead")
        self.subtitle.setWordWrap(True)
        self.badges = ChipRow(as_text=True)
        for widget in (self.title, self.subtitle, self.badges):
            cabecera.body.addWidget(widget)
        layout.addWidget(cabecera)

        self.usb_card = Card(_("dev.card.usb"))
        self.usb = _DeviceTree(self._p.muted)
        self.usb.setObjectName("DeviceTree")
        self.usb.setColumnCount(len(USB_HEADERS))
        # En mayúsculas pequeñas, como los títulos de columna de las demás
        # tablas de la página (`QLabel#ColumnTitle`).
        self.usb.setHeaderLabels([_(h) for h in USB_HEADERS])
        # Sin flechas: el árbol va siempre abierto. Lo que cuelga de un
        # concentrador se ve por el sangrado, y plegarlo no ahorra nada.
        self.usb.setRootIsDecorated(False)
        self.usb.setItemsExpandable(False)
        self.usb.setIndentation(22)
        self.usb.setSelectionMode(QTreeWidget.SelectionMode.NoSelection)
        self.usb.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.usb.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.usb.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # The page's width the tree's side bar was last needed at: with long
        # names it appears, and takes room under the rows (`_ajustar_alto`).
        self._side_bar_at = -1
        self.usb.horizontalScrollBar().rangeChanged.connect(self._ajustar_alto)
        # El árbol crece con lo que lleva, sin barra propia: dos zonas de
        # desplazamiento anidadas hacen cosas distintas con la misma rueda.
        self.usb.itemExpanded.connect(lambda _item: self._ajustar_alto())
        self.usb.itemCollapsed.connect(lambda _item: self._ajustar_alto())
        self.usb_card.body.addWidget(self.usb)
        # How the tree is read, on its title's tooltip, not a paragraph
        # under it.
        self.usb_card.set_title_tooltip(_("dev.usb.pie"))
        layout.addWidget(self.usb_card)
        self._usb_signature: tuple | None = None
        self._usb_items: dict[str, QTreeWidgetItem] = {}

        fila = ResponsiveRow(min_item_width=320, span_last=True)
        sonido = Card(_("dev.card.sound"))
        self.sound = Table([_(h) for h in SOUND_HEADERS], cede=(0,))
        sonido.body.addWidget(self.sound)
        self.sound_card = sonido
        fila.add(sonido)

        # Without cameras or Bluetooth their section isn't there at all
        # (docs/convenciones.md); they come and go live as they're plugged.
        camaras = Card(_("dev.card.cameras"))
        self.cameras = Table([_(h) for h in CAMERA_HEADERS], cede=(0,))
        camaras.body.addWidget(self.cameras)
        self.cameras_card = camaras
        fila.add(camaras)

        bluetooth = Card(_("dev.card.bluetooth"))
        self.bluetooth = InfoGrid()
        bluetooth.body.addWidget(self.bluetooth)
        self._bt_host = bluetooth.body
        self._bt_signature: tuple = ()
        self.bluetooth_card = bluetooth
        fila.add(bluetooth)
        layout.addWidget(fila)
        # Each section holds one kind of thing: its icon goes on the title
        # and not on every row, which would all carry the same.
        for card, kind in ((self.usb_card, "dev.usb"), (sonido, "dev.sound"),
                           (camaras, "dev.camera"), (bluetooth, "dev.bluetooth")):
            card.set_kind(kind, self._p.muted)

        # What has no driver bound, and what can be done about it.
        self.nodriver_card = Card(_("dev.card.nodriver"), kind="topic.nodriver",
                                  color=self._p.muted)
        self.nodriver = Table([_(h) for h in NODRIVER_HEADERS], cede=(0,),
                              icon_color=self._p.muted)
        self.nodriver_card.body.addWidget(self.nodriver)
        # A known device's own way out; the general sentence for the rest.
        self.nodriver_hints = self._nota("")
        self.nodriver_card.body.addWidget(self.nodriver_hints)
        self.nodriver_what = self._nota(_("dev.nodriver.what"))
        self.nodriver_card.body.addWidget(self.nodriver_what)
        self.nodriver_vendor = self._nota(_("dev.nodriver.usb.vendor"))
        self.nodriver_card.body.addWidget(self.nodriver_vendor)
        self.nodriver_card.hide()
        layout.addWidget(self.nodriver_card)
        layout.addStretch(1)

    @staticmethod
    def _nota(texto: str) -> QLabel:
        etiqueta = Label(texto)
        etiqueta.setObjectName("Muted")
        etiqueta.setWordWrap(True)
        etiqueta.setFont(ui_font(theme.METRICS.small_pt))
        return etiqueta

    # -- actualización ------------------------------------------------------

    def apply(self, snapshot: Snapshot) -> None:
        usb = snapshot.usb_devices
        aparatos = [u for u in usb if not u.is_hub]
        concentradores = len(usb) - len(aparatos)
        lentos = [u for u in aparatos if u.slower_than_capable]

        n = len(aparatos)
        self.title.setText(_("dev.title.none") if not n else
                           _("dev.title.one" if n == 1 else "dev.title.many").format(n=n))
        # A card made in software isn't a piece of the machine. What there's
        # none of isn't named: no «0 cámaras», no «sin Bluetooth».
        sound_cards = sum(1 for s in snapshot.sound_cards if s.kind != "virtual")
        self.subtitle.setText(render.devices_summary(
            sound_cards, len(snapshot.cameras), len(snapshot.bluetooth)))
        self.subtitle.setVisible(bool(self.subtitle.text()))
        insignias = []
        if lentos:
            insignias.append(_("dev.chip.slow").format(n=len(lentos)))
        # With nothing plugged in, the machine's own hubs are no news: their
        # tree goes, and so does their count.
        if concentradores and n:
            insignias.append(_("dev.chip.hubs.one" if concentradores == 1
                               else "dev.chip.hubs.many").format(n=concentradores))
        self.badges.set_chips(insignias, highlight_first=bool(lentos))
        self.badges.setVisible(bool(insignias))

        self._apply_usb(usb)
        sound_rows = []
        for s in snapshot.sound_cards:
            # An HDMI card says which graphics card it is, and where that one is.
            gpu = (render.sound_graphics(s.pci_slot, True, snapshot.gpus, snapshot.pci_devices)
                   if s.kind == "hdmi" else None)
            sound_rows.append((render.sound_card(s, gpu),
                               render.graphics_where(gpu) if gpu is not None
                               else _(DONDE_SUENA.get(s.kind, "dev.sound.where.board"))))
        self.sound.set_rows(sound_rows)
        self.sound_card.setVisible(bool(snapshot.sound_cards))

        self.cameras.set_rows([
            (c.name or _("dev.camera.generic"),
             _("dev.camera.virtual" if c.virtual else "dev.camera.real"))
            for c in snapshot.cameras])
        self.cameras_card.setVisible(bool(snapshot.cameras))

        self._apply_bluetooth(snapshot.bluetooth)

        sin_driver = snapshot.driverless_pci
        usb = snapshot.driverless_usb
        self.nodriver.set_rows([
            (d.name or render.DASH, _(PCI_KINDS[d.kind]) if d.kind in PCI_KINDS else d.kind,
             render.pci_id(d))
            for d in sin_driver] + [
            (render.usb_name(u), f"{render.usb_kind(u)} · USB", u.usb_id or render.DASH)
            for u in usb],
            kinds=[icons.PCI_ICONS.get(d.kind) for d in sin_driver]
            + [icons.usb_icon(u) for u in usb])
        hints = [render.driver_hint(d) for d in sin_driver]
        known = "\n".join(h for h in hints if h)
        if self.nodriver_hints.text() != known:
            self.nodriver_hints.setText(known)
        self.nodriver_hints.setVisible(bool(known))
        self.nodriver_what.setVisible(any(h is None for h in hints) or bool(usb))
        # It qualifies the sentence above: hidden on hover, that sentence
        # alone was false for a fingerprint reader libfprint drives.
        self.nodriver_vendor.setVisible(any(u.vendor_class_only for u in usb))
        self.nodriver_card.setVisible(bool(sin_driver or usb))

    def _apply_usb(self, usb) -> None:
        # Nothing plugged (only the machine's own hubs) is said as a state in
        # the header, «Nada enchufado por USB»: the tree of hubs alone goes.
        self.usb_card.setVisible(any(not u.is_hub for u in usb))
        signature = tuple(usb)
        if signature == self._usb_signature:
            return
        self._usb_signature = signature
        # Rows are updated in place, never cleared and rebuilt: `clear()`
        # followed by `expandAll()` is where Qt aborted twice in the CI, and
        # in the app that runs every time something is plugged or unplugged.
        devices = sorted(usb, key=lambda u: [int(x) for x in u.port.replace("-", ".").split(".")])
        present = {u.port for u in devices}
        for port in set(self._usb_items) - present:
            self._detach_usb(self._usb_items.pop(port), keep_children=True)
        placed: dict[str, int] = {}
        for device in devices:
            item = self._usb_items.get(device.port)
            if item is None:
                item = self._usb_items[device.port] = self._new_usb_row()
            self._fill_usb_row(item, device)
            parent_port = device.parent if device.parent in present else ""
            index = placed.get(parent_port, 0)
            placed[parent_port] = index + 1
            self._place_usb(item, self._usb_items.get(parent_port), index)
        for item in self._usb_items.values():
            if item.childCount() and not item.isExpanded():
                item.setExpanded(True)
        # Lo que no dice nada en ninguna fila no se enseña (regla 5). Pasa con
        # la foto anónima, que no lleva marcas ni modelos de lo enchufado: el
        # fabricante se queda vacío y «Qué es» repite el nombre («Teclado /
        # teclado»), porque el nombre ya es lo que es.
        self.usb.setColumnHidden(1, not any(render.usb_maker(u) for u in usb))
        self.usb.setColumnHidden(2, not any(u.product or u.ids_product for u in usb))
        self.usb.set_any_icon(any(icons.usb_icon(u) for u in usb))
        self._ajustar_alto()

    @staticmethod
    def _new_usb_row() -> QTreeWidgetItem:
        row = QTreeWidgetItem()
        row.setFont(0, ui_font(theme.METRICS.small_pt))
        for column in range(1, len(USB_HEADERS)):
            row.setFont(column, value_font())
        return row

    def _fill_usb_row(self, row: QTreeWidgetItem, device) -> None:
        # The figure alone in the cell: USB-IF's names («Hi-Speed»,
        # «SuperSpeed»), half translated and half not, go to the tooltip.
        named = render.usb_speed(device.speed_mbps)
        figure = render.usb_figure(device.speed_mbps) if device.speed_mbps else render.DASH
        texts = [render.usb_name(device), render.usb_maker(device),
                 render.usb_kind(device), figure]
        tip = _("dev.usb.tip").format(puerto=device.port, id=device.usb_id or render.DASH)
        speed_tone = "ink_dim"
        if device.slower_than_capable:
            # El aviso, solo cuando algo rápido negocia despacio. It names the
            # speed already: not said twice.
            slow = _("dev.usb.slow").format(version=device.version, velocidad=named)
            tip = f"{slow}\n\n{tip}"
            speed_tone = "warn"
            texts[3] = f"{texts[3]}  ⚠"
        elif device.speed_mbps and named != figure:
            tip = f"{named}\n{tip}"
        tones = ["muted" if device.is_hub else "ink", "ink_dim", "ink_dim", speed_tone]
        # Qt ignores a value equal to the one the cell already has.
        row.setData(0, ROLE_KIND, icons.usb_icon(device))
        for column, (text, tone) in enumerate(zip(texts, tones)):
            row.setText(column, text)
            row.setToolTip(column, tip)
            row.setForeground(column, QBrush(self._p.q(tone)))

    def _detach_usb(self, row: QTreeWidgetItem, keep_children: bool = False) -> None:
        """Takes the row out of the tree; its children, if kept, go out first
        so they can be placed again under whatever now holds them.

        `removeChild` and not `takeChild`: PySide keeps the parent's reference
        to a child taken with `takeChild`, so every unplugged row stayed alive.
        """
        if keep_children:
            for child in [row.child(i) for i in range(row.childCount())]:
                row.removeChild(child)
        parent = row.parent()
        if parent is not None:
            parent.removeChild(row)
        elif (index := self.usb.indexOfTopLevelItem(row)) >= 0:
            self.usb.takeTopLevelItem(index)

    def _place_usb(self, row: QTreeWidgetItem, parent, index: int) -> None:
        if parent is None:
            if self.usb.indexOfTopLevelItem(row) == index and row.parent() is None:
                return
            self._detach_usb(row)
            self.usb.insertTopLevelItem(index, row)
        else:
            if row.parent() is parent and parent.indexOfChild(row) == index:
                return
            self._detach_usb(row)
            parent.insertChild(index, row)

    def _ajustar_alto(self, *_range) -> None:
        visibles = 0
        pendientes = [self.usb.topLevelItem(i) for i in range(self.usb.topLevelItemCount())]
        while pendientes:
            item = pendientes.pop()
            visibles += 1
            if item.isExpanded():
                pendientes.extend(item.child(i) for i in range(item.childCount()))
        alto_fila = max(self.usb.sizeHintForRow(0), 20) if visibles else 20
        extra = self.usb.header().sizeHint().height() + 6
        bar = self.usb.horizontalScrollBar()
        if bar.maximum() > 0:
            self._side_bar_at = self.width()
        # Its room stays while the page is as wide: it can bring out the
        # page's own bar, which narrows the tree and brings out this one, and
        # taken back at once the two went round without end.
        if self._side_bar_at == self.width():
            extra += bar.sizeHint().height()
        self.usb.setFixedHeight(visibles * alto_fila + extra)

    def _apply_bluetooth(self, adaptadores) -> None:
        filas = tuple(
            (a.name, _("dev.bt.row").format(
                producto=a.product or _("dev.bt.generic"),
                donde=_("dev.sound.where.usb" if a.bus == "usb" else "dev.sound.where.board"),
                estado=_("dev.bt.on" if a.powered else "dev.bt.off")))
            for a in adaptadores)
        nombres = tuple(n for n, _v in filas)
        if nombres != self._bt_signature:
            self._bt_signature = nombres
            nueva = InfoGrid()
            for nombre, valor in filas:
                nueva.add(nombre)
                nueva.set(nombre, valor)
            self._bt_host.replaceWidget(self.bluetooth, nueva)
            let_go(self.bluetooth)
            self.bluetooth = nueva
        else:
            for nombre, valor in filas:
                self.bluetooth.set(nombre, valor)
        # What paired devices aren't shown, on the card's title.
        self.bluetooth_card.set_title_tooltip(_("dev.bt.pie"))
        self.bluetooth_card.setVisible(bool(filas))
