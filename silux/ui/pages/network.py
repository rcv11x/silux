"""Página de red: qué interfaces hay y cuánto están moviendo.

Es la única sección cuyo dato principal no es un estado sino un ritmo, y por
eso las dos cifras grandes de arriba llevan su gráfica: en una red lo que
importa no es cuánto va ahora mismo sino la forma que dibuja (si sube en picos,
si se mantiene plana, si se ha caído del todo). El resto de la página es la
ficha de cada interfaz, que sí es información estable.

Las interfaces virtuales de Docker, libvirt o una VPN se enseñan igual que las
de verdad, pero después y marcadas: quien las tiene quiere verlas, y quien no,
no las tiene.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from ... import privacidad, render
from ...charts import ChartHistory, Series
from ...i18n import _
from ...model import NetworkInterface, Snapshot
from ...settings import Preferences
from .. import icons, theme
from ..labels import Label
from ..theme import Palette
from ..widgets import (
    Button,
    Card,
    FoldButton,
    InfoGrid,
    Notice,
    NoticeBlock,
    ResponsiveRow,
    ScrollPage,
    StatTile,
    Table,
    clear_layout,
    follow_charts,
    once_per_snapshot,
    tone_for,
)

INTERFACE_FIELDS = (
    "gpu.sensor.state", "memory.field.type", "net.field.ipv4",
    "net.field.mask", "net.field.gateway", "net.field.ipv6",
    "net.field.mac", "net.field.speed", "net.field.channel", "net.field.signal",
    "net.field.cardmax", "MTU", "gpu.field.driver",
    "storage.col.model", "net.field.slot", "net.field.usbport",
)

TRAFFIC_HEADERS = ("net.col.iface", "net.col.down", "net.col.up", "net.col.received",
                   "net.col.sent", "net.col.packets", "net.col.lost")
# Left out where the table doesn't fit: the packets first, which the tiles
# say, and then the ones lost.
SPARE_COLUMNS = (6, 5)

# En qué orden se enseñan: primero la que da servicio, al final lo virtual.
PRIORIDAD = {"ethernet": 0, "wifi": 1, "mobile": 2, "puente": 3, "virtual": 4,
             "otro": 5, "loopback": 6}


def _orden(interfaz: NetworkInterface) -> tuple:
    return (not interfaz.default_route, not interfaz.active,
            PRIORIDAD.get(interfaz.kind, 9), interfaz.name)


def is_physical(interfaz: NetworkInterface) -> bool:
    """Si detrás de la interfaz hay una tarjeta: de cable, wifi o en el bus PCI.

    Lo demás lo crea un programa —los puentes de Docker y de libvirt, los
    `veth` de cada contenedor, el túnel de Tailscale, el bucle local—. No
    son hardware, que es de lo que va este programa, y en un equipo con
    Docker son veinte.
    """
    return interfaz.kind in ("ethernet", "wifi") or bool(interfaz.pci_slot)


def link_ceiling(interfaz) -> Optional[float]:
    """The most an interface can move, in bytes a second, by its link speed
    (with a tenth more of headroom); None if it does not say."""
    if interfaz is None or not interfaz.speed_mbps or interfaz.speed_mbps <= 0:
        return None
    return interfaz.speed_mbps * 1e6 / 8 * 1.1


def series_name(interface) -> str:
    """The interface as its charts are keyed, which their history keeps on
    disk: never an address nor the network it joined. systemd names a USB
    adapter after its MAC («enx001122334455»): it goes by the USB port it
    is plugged into («usb1-3»), which tells two adapters apart and says
    nothing of them. ZeroTier names its interface after its network: «zt».
    Any other name as it is."""
    name = interface.name
    mac_named = privacidad.MAC_IN_NAME.fullmatch(name)
    if mac_named:
        return f"usb{interface.usb_port}" if interface.usb_port else mac_named.group(1)
    if privacidad.NETWORK_IN_NAME.fullmatch(name):
        return "zt"
    return name


def main_interface(interfaces) -> tuple:
    """La interfaz que da servicio, y todas en su orden.

    La que lleva la ruta por defecto; si ninguna, la primera con dirección.
    Lo usan esta página y la tarjeta de Inicio, para que no digan dos cosas.
    The loopback never serves: without a connection it was the only one
    with an address and passed for the machine's.
    """
    ordenadas = sorted(interfaces, key=_orden)
    salen = [i for i in ordenadas if i.kind != "loopback"]
    principal = next((i for i in salen if i.default_route),
                     next((i for i in salen if i.active), None))
    return principal, ordenadas


class _InterfaceCard(Card):
    """An interface's card, with what the page fills on it: they go with the
    card when the interfaces change and the cards are rebuilt."""

    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.grid = InfoGrid()
        for campo in INTERFACE_FIELDS:
            self.grid.add(_(campo))
        self.body.addWidget(self.grid)
        # That it goes through a port slower than it (`usb_narrower`).
        self.narrower = Label("")
        self.narrower.setObjectName("Muted")
        self.narrower.setWordWrap(True)
        self.narrower.hide()
        self.body.addWidget(self.narrower)


class NetworkPage(ScrollPage):
    # La unidad se cambia desde aquí y no desde Ajustes: se decide mirando la
    # cifra, comparándola con lo que dice otro programa, y hacer ese viaje a
    # otra pestaña para volver rompe la comparación.
    unit_changed = Signal(str)

    def __init__(self, palette: Palette, prefs: Preferences,
                 charts: Optional[ChartHistory] = None, parent=None):
        super().__init__(parent)
        self._p = palette
        self._prefs = prefs
        self._first_reading = False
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

        layout.addWidget(self._build_header())
        self.notices = NoticeBlock()
        self._notices_host = self.notices.add_host()
        layout.addWidget(self.notices)
        self._notice_signature: tuple = ()
        layout.addWidget(self._build_tiles())
        follow_charts(charts, {"network/down": self.tile_down.chart,
                               "network/up": self.tile_up.chart})

        traffic_card = Card(_("net.card.traffic"), kind="topic.traffic", color=self._p.muted)
        traffic_card.body.addLayout(self._build_unit_switch())
        # A rate at its widest, in both units: past it they change to GB/s.
        rates = [render.rate(999.9e6), render.rate(999.9e6 / 8, bits=True)]
        self.traffic = Table([_(h) for h in TRAFFIC_HEADERS],
                             numeric=(False, True, True, True, True, True, True),
                             spare=SPARE_COLUMNS, icon_color=palette.muted, widest={1: rates, 2: rates})
        traffic_card.body.addWidget(self.traffic)
        layout.addWidget(traffic_card)

        self._cards_host = QVBoxLayout()
        self._cards_host.setSpacing(m.section_gap)
        layout.addLayout(self._cards_host)

        # Las virtuales, debajo de las físicas y plegadas: un renglón que dice
        # cuántas hay y cuáles, y que se abre al pulsarlo.
        self.virtual_toggle = FoldButton()
        self.virtual_toggle.setObjectName("TextButton")
        self.virtual_toggle.setFlat(True)
        self.virtual_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.virtual_toggle.clicked.connect(self._alternar_virtuales)
        self.virtual_toggle.hide()
        fila = QHBoxLayout()
        # Where the cards' content starts, as every page's folded lines.
        fila.setContentsMargins(m.card_pad_h, 0, m.card_pad_h, 0)
        fila.addWidget(self.virtual_toggle)
        fila.addStretch(1)
        layout.addLayout(fila)

        self.virtual_box = QWidget()
        caja = QVBoxLayout(self.virtual_box)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.setSpacing(m.section_gap)
        virtual_card = Card(_("net.card.virtual"), kind="topic.virtual", color=self._p.muted)
        self.virtual_traffic = Table([_(h) for h in TRAFFIC_HEADERS],
                                     numeric=(False, True, True, True, True, True, True),
                                     spare=SPARE_COLUMNS)
        virtual_card.body.addWidget(self.virtual_traffic)
        caja.addWidget(virtual_card)
        self._virtual_cards_host = QVBoxLayout()
        self._virtual_cards_host.setSpacing(m.section_gap)
        caja.addLayout(self._virtual_cards_host)
        self.virtual_box.hide()
        layout.addWidget(self.virtual_box)
        self._virtuales_abiertas = False
        self._virtuales: tuple = ()

        layout.addStretch(1)

        self._bits = prefs.network_unit == "bits"
        # Each group's cards (the physical interfaces' and the virtual ones'),
        # by name, replaced whole when its interfaces change.
        self._groups: dict[str, dict[str, _InterfaceCard]] = {}

    # -- construcción -------------------------------------------------------

    def _build_header(self) -> QWidget:
        card = Card()
        self.title = Label(_("net.loading"))
        self.title.setObjectName("Headline")
        self.title.setWordWrap(True)
        self.title.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.subtitle = Label("")
        self.subtitle.setObjectName("Subhead")
        self.subtitle.setWordWrap(True)

        card.body.addWidget(self.title)
        card.body.addWidget(self.subtitle)
        return card

    def _build_unit_switch(self) -> QHBoxLayout:
        """Dos botones para pasar de bytes a bits y al revés."""
        fila = QHBoxLayout()
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(6)

        explicacion = Label(_("net.units.note"))
        explicacion.setObjectName("Muted")
        explicacion.setFont(theme.ui_font(theme.METRICS.small_pt))
        explicacion.setWordWrap(True)
        fila.addWidget(explicacion, 1)

        self._unit_buttons: dict[str, QPushButton] = {}
        for etiqueta, valor in (("MB/s", "bytes"), ("Mb/s", "bits")):
            boton = Button(etiqueta)
            boton.setCheckable(True)
            boton.setChecked(self._prefs.network_unit == valor)
            boton.setCursor(Qt.CursorShape.PointingHandCursor)
            boton.clicked.connect(lambda _checked, v=valor: self._pick_unit(v))
            fila.addWidget(boton)
            self._unit_buttons[valor] = boton
        return fila

    def _pick_unit(self, unidad: str) -> None:
        for valor, boton in self._unit_buttons.items():
            boton.setChecked(valor == unidad)
        if unidad != self._prefs.network_unit:
            self.unit_changed.emit(unidad)

    def _build_tiles(self) -> QWidget:
        fila = ResponsiveRow(min_item_width=150)
        self.tiles = fila
        self.tile_down = StatTile(_("net.col.down"), "", self._p)
        self.tile_up = StatTile(_("net.col.up"), "", self._p)
        self.tile_rx = StatTile(_("net.col.received"), "", self._p)
        self.tile_tx = StatTile(_("net.col.sent"), "", self._p)
        for tile in (self.tile_down, self.tile_up, self.tile_rx, self.tile_tx):
            fila.add(tile)
        # Lo más ancho que puede escribir cada una: un ritmo hasta los cien
        # gigabits, en bytes o en bits (se cambia desde esta misma página), y
        # un total hasta petabytes.
        ritmos = [texto for bits in (False, True) for texto in render.possible_texts(
            lambda valor, bits=bits: render.rate(valor, bits), 1.25e10)]
        for tile in (self.tile_down, self.tile_up):
            tile.reserve(ritmos)
        for tile in (self.tile_rx, self.tile_tx):
            tile.reserve(render.possible_texts(render.decimal_size, 1000 ** 5))
        # Las dos de totales no llevan gráfica: son contadores que solo suben,
        # y su curva sería siempre la misma recta sin decir nada.
        self.tile_rx.chart.hide()
        self.tile_tx.chart.hide()
        return fila

    def _refresh_formatters(self) -> None:
        """Que la cifra bajo el cursor lleve la misma unidad que la de arriba."""
        intervalo = self._prefs.interval_s
        for tile in (self.tile_down, self.tile_up):
            tile.chart.set_formatter(
                lambda valor: render.rate(valor, self._bits), intervalo)

    # -- actualización ------------------------------------------------------

    @once_per_snapshot
    def record(self, snapshot: Snapshot) -> None:
        """The main connection's two charts, also with the page out of
        sight."""
        main, _interfaces = main_interface(snapshot.network)
        traffic = main.traffic if main else None
        # The main interface's: when another one becomes it, they start over.
        name = series_name(main) if main else ""
        # Faster than its link, a rate is a raw byte counter.
        link = link_ceiling(main)
        for tile, kind, rate in ((self.tile_down, "down", traffic.rx_rate_bps if traffic else None),
                                 (self.tile_up, "up", traffic.tx_rate_bps if traffic else None)):
            tile.chart.add(Series(f"net:{name}/{kind}", "B/s", link), rate,
                           at=snapshot.monotonic_ns)

    def apply(self, snapshot: Snapshot) -> None:
        self.record(snapshot)
        self._bits = self._prefs.network_unit == "bits"
        self._first_reading = snapshot.first_reading
        for valor, boton in getattr(self, "_unit_buttons", {}).items():
            boton.setChecked(valor == self._prefs.network_unit)
        self._refresh_formatters()
        principal, interfaces = main_interface(snapshot.network)

        # The header looks at the physical ones: Docker's bridges aren't
        # what one comes to look at.
        self._apply_header(principal, [i for i in interfaces if is_physical(i)]
                           or interfaces)
        self._apply_tiles(principal)
        fisicas = [i for i in interfaces if is_physical(i)]
        virtuales = [i for i in interfaces if not is_physical(i)]
        kinds = [icons.network_icon(i, snapshot.cpu.in_virtual_machine) for i in fisicas]
        # The table has no column for the kind: its icon's word, on hover.
        words = {(index, 0): render.network_kind(interface.kind)
                 for index, (interface, kind) in enumerate(zip(fisicas, kinds)) if kind}
        self.traffic.set_rows(self._filas_de_trafico(fisicas), kinds=kinds,
                              cell_tips={**self._packet_tips(fisicas), **words})
        self._apply_cards(fisicas, self._cards_host, "fisicas")
        for interface, kind in zip(fisicas, kinds):
            # One whose kind isn't known is still a network: the section's.
            self._groups["fisicas"][interface.name].set_kind(kind or "nav.network", self._p.muted)
        self._apply_virtuales(virtuales)
        self._apply_notices(snapshot)

    def _apply_notices(self, snapshot: Snapshot) -> None:
        notes = snapshot.notes_for("network")
        signature = tuple((n.path, n.need, n.title, n.message, n.hint) for n in notes)
        if signature == self._notice_signature:
            return
        self._notice_signature = signature
        clear_layout(self._notices_host)
        for note in notes:
            self._notices_host.addWidget(
                Notice(render.note_title(note),
                       note.message, note.hint, tone=tone_for(note.need)))
        self.notices.settle()

    def _apply_header(self, principal, interfaces) -> None:
        if principal is None:
            # Interfaces there are, with no way out: offline, not «none».
            offline = any(i.kind != "loopback" for i in interfaces)
            self.title.setText(_("net.offline" if offline else "net.none"))
            self.subtitle.setText(_("net.none.body"))
            return
        # The headline is the connection, not the chip: the interface it goes
        # out by and its address. «RTL8125 2.5GbE Controller» at the very top
        # named a part where one looks for «am I online?». Under it, one line
        # (the author's review of the headers): the part and its speed. The
        # duplex, the gateway and each interface's state are in their cards.
        self.title.setText(" · ".join(p for p in (principal.name, principal.ipv4) if p))
        self.subtitle.setText(" · ".join(p for p in (
            render.network_model(principal),
            render.link_speed(principal)) if p))

    def _apply_tiles(self, principal) -> None:
        # Offline there is no connection to measure: the header says so, and
        # four dashes would only repeat it.
        self.tiles.setVisible(principal is not None)
        trafico = principal.traffic if principal else None
        bajada = trafico.rx_rate_bps if trafico else None
        subida = trafico.tx_rate_bps if trafico else None

        # La cifra y la unidad van juntas porque la unidad cambia sola: pasar de
        # KB/s a MB/s en mitad de una descarga es lo normal.
        primera = self._first_reading
        self.tile_down.update_value(render.first_or(bajada, render.rate(bajada, self._bits), primera),
                                    word=bajada is None and primera)
        self.tile_up.update_value(render.first_or(subida, render.rate(subida, self._bits), primera),
                                  word=subida is None and primera)
        self.tile_rx.update_value(render.decimal_size(trafico.rx_bytes) if trafico else render.DASH)
        self.tile_tx.update_value(render.decimal_size(trafico.tx_bytes) if trafico else render.DASH)

        if trafico:
            self.tile_rx.set_detail(render.packets(principal, received=True))
            self.tile_tx.set_detail(render.packets(principal, received=False))
            porque = render.packets_misfit(principal) or ""
            self.tile_rx.setToolTip("" if principal.received_packets_fit else porque)
            self.tile_tx.setToolTip("" if principal.sent_packets_fit else porque)
            for tile, received, problems, tip in (
                    (self.tile_down, True, trafico.rx_dropped + trafico.rx_errors,
                     _("net.tip.dropped")),
                    (self.tile_up, False, trafico.tx_dropped + trafico.tx_errors,
                     _("net.tip.dropped.sent"))):
                tile.set_detail(render.packet_problems(trafico, received))
                tile.setToolTip(tip if problems else "")

    def _alternar_virtuales(self) -> None:
        self._virtuales_abiertas = not self._virtuales_abiertas
        self._apply_virtuales(self._virtuales)

    def open_for_report(self) -> None:
        """The virtual interfaces, unfolded: the report carries everything. A
        tester's WireGuard tunnel was in Sensores and nowhere in its report."""
        if self._virtuales and not self._virtuales_abiertas:
            self._alternar_virtuales()

    def _apply_virtuales(self, virtuales) -> None:
        self._virtuales = tuple(virtuales)
        self.virtual_toggle.setVisible(bool(virtuales))
        if not virtuales:
            self.virtual_box.hide()
            return
        nombres = ", ".join(i.name for i in virtuales[:4])
        if len(virtuales) > 4:
            nombres += "…"
        clave = "net.virtual.one" if len(virtuales) == 1 else "net.virtual.many"
        flecha = "▾" if self._virtuales_abiertas else "▸"
        texto = f"{flecha}  " + _(clave).format(n=len(virtuales), nombres=nombres)
        self.virtual_toggle.set_full_text(texto)
        self.virtual_box.setVisible(self._virtuales_abiertas)
        if self._virtuales_abiertas:
            # Solo se pintan abiertas: plegadas, veinte tarjetas que nadie ve
            # no se montan ni se reescriben cada segundo.
            self.virtual_traffic.set_rows(self._filas_de_trafico(virtuales),
                                          cell_tips=self._packet_tips(virtuales))
            self._apply_cards(virtuales, self._virtual_cards_host, "virtuales")
            for card in self._groups["virtuales"].values():
                card.set_kind("topic.virtual", self._p.muted)

    def _filas_de_trafico(self, interfaces) -> list:
        d = render.DASH
        filas = [
            (interfaz.name,
             render.first_or(interfaz.traffic.rx_rate_bps,
                             render.rate(interfaz.traffic.rx_rate_bps, self._bits),
                             self._first_reading),
             render.first_or(interfaz.traffic.tx_rate_bps,
                             render.rate(interfaz.traffic.tx_rate_bps, self._bits),
                             self._first_reading),
             render.decimal_size(interfaz.traffic.rx_bytes),
             render.decimal_size(interfaz.traffic.tx_bytes),
             # Packets that don't add up: «—», why in its tooltip
             # (`_packet_tips`), not words where a figure goes.
             render.thousands(interfaz.traffic.rx_packets + interfaz.traffic.tx_packets)
             if interfaz.received_packets_fit and interfaz.sent_packets_fit
             else d,
             render.thousands(interfaz.traffic.dropped)
             + (" " + _("net.errors.short").format(n=render.thousands(interfaz.traffic.errors))
                if interfaz.traffic.errors else ""))
            for interfaz in interfaces
        ]
        return filas or [(_("net.none"), d, d, d, d, d, d)]

    @staticmethod
    def _packet_tips(interfaces) -> dict:
        """Why a row's packets show «—»: its driver counts more bytes per
        packet than fit in one (`render.packets_misfit`)."""
        column = TRAFFIC_HEADERS.index("net.col.packets")
        return {(index, column): why for index, interface in enumerate(interfaces)
                if (why := render.packets_misfit(interface))}

    def card(self, name: str) -> Optional[_InterfaceCard]:
        """The card of interface `name`, in whichever group it is."""
        return next((cards[name] for cards in self._groups.values() if name in cards), None)

    def _apply_cards(self, interfaces, host, grupo: str) -> None:
        # Una tarjeta por interfaz, creadas una vez y reescritas después: esta
        # página se repinta cada segundo como todas las demás.
        nombres = tuple(i.name for i in interfaces)
        if nombres != tuple(self._groups.get(grupo, ())):
            clear_layout(host)
            self._groups[grupo] = {name: _InterfaceCard(name) for name in nombres}
            fila = ResponsiveRow(min_item_width=300)
            for card in self._groups[grupo].values():
                fila.add(card)
            host.addWidget(fila)

        d = render.DASH
        for interfaz in interfaces:
            card = self._groups[grupo][interfaz.name]
            grid = card.grid
            f = grid.set
            f(_("gpu.sensor.state"), render.interface_state(interfaz))
            f(_("memory.field.type"), render.network_kind(interfaz.kind))
            f(_("net.field.ipv4"), interfaz.ipv4 or d)
            f(_("net.field.mask"), interfaz.netmask or d)
            f(_("net.field.gateway"), interfaz.gateway or d)
            f(_("net.field.ipv6"), interfaz.ipv6[0] if interfaz.ipv6 else d,
              tooltip="\n".join(interfaz.ipv6) if len(interfaz.ipv6) > 1 else "")
            f(_("net.field.mac"), interfaz.mac or d)
            f(_("net.field.speed"), render.link_summary(interfaz) or d,
              tooltip=_("net.wifi.speed.tip") if interfaz.wifi else "")
            channel, signal = render.wifi_channel(interfaz.wifi), render.wifi_signal(interfaz.wifi)
            f(_("net.field.channel"), channel or d)
            f(_("net.field.signal"), signal or d, tooltip=_("net.wifi.signal.tip"))
            # Una interfaz sin enlace no tiene dirección, puerta ni velocidad:
            # no son datos por leer. Cinco guiones seguidos no decían más que
            # el «sin cable» de la primera fila.
            for clave, valor in (("net.field.ipv4", interfaz.ipv4),
                                 ("net.field.mask", interfaz.netmask),
                                 ("net.field.gateway", interfaz.gateway),
                                 ("net.field.ipv6", interfaz.ipv6),
                                 ("net.field.speed", render.link_summary(interfaz)),
                                 ("net.field.channel", channel),
                                 ("net.field.signal", signal)):
                grid.set_visible(_(clave), bool(valor))
            narrower = render.usb_narrower(interfaz)
            card.narrower.setText(narrower or "")
            card.narrower.setVisible(narrower is not None)
            card_maximum = render.card_maximum(interfaz)
            asleep = _("board.pci.asleep") if interfaz.asleep else ""
            why = (_("net.na.cardmax.asleep") if asleep
                   else _("net.wifi.max.tip") if card_maximum and interfaz.kind == "wifi" else "")
            f(_("net.field.cardmax"), card_maximum or asleep or d, tooltip=why)
            grid.set_report_text(_("net.field.cardmax"), f"{asleep} ({why})" if asleep else "")
            grid.set_visible(_("net.field.cardmax"), card_maximum is not None or interfaz.asleep)
            f("MTU", str(interfaz.mtu) if interfaz.mtu else d)
            f(_("gpu.field.driver"), interfaz.driver or d)
            f(_("storage.col.model"), render.network_model(interfaz) or d,
              tooltip=render.network_model_source(interfaz) or None)
            f(_("net.field.slot"), interfaz.pci_slot or d)
            f(_("net.field.usbport"), render.usb_port(interfaz.usb_port) or d)
            # A device always has a model: unknown, «—» with why. The rest
            # may not exist (a raw-IP modem has no MAC, an SDIO
            # Wi-Fi no PCI slot, a virtual interface none of them): hidden,
            # and why on the card's title (docs/convenciones.md).
            missing = render.interface_missing(interfaz)
            virtual = render.interface_is_virtual(interfaz)
            dashed = [] if virtual else [k for k in missing if k == "storage.col.model"]
            hidden = [k for k in missing if k not in dashed]
            for key in dashed:
                f(_(key), d, tooltip=_("net.na.model.unknown"))
            for key in render.INTERFACE_DEVICE_FIELDS:
                if key != "net.field.slot":
                    grid.set_visible(_(key), key not in hidden)
            # Where it is plugged: a PCI slot or a USB port, each in its row.
            grid.set_visible(_("net.field.slot"),
                             bool(interfaz.pci_slot) or not interfaz.usb_port
                             and "net.field.slot" not in hidden)
            grid.set_visible(_("net.field.usbport"), bool(interfaz.usb_port))
            card.set_title_tooltip(render.interface_footnote(interfaz, hidden) or "")
