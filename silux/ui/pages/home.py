"""La portada: qué equipo es esto y qué está haciendo, en una pantalla.

Antes el programa abría en la ficha del procesador, que es la respuesta a una
pregunta que nadie ha hecho todavía. Lo primero que quiere ver quien abre esto
—sobre todo la primera vez— es de qué equipo se trata: qué lleva dentro y si
algo está caliente o a tope ahora mismo.

Cada tarjeta lleva a su sección al pulsarla, así que esta página hace además
de índice: se mira, se elige y se entra.
"""

from __future__ import annotations

import html
from typing import Optional, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ... import render, thermal
from ...charts import ChartHistory, Series
from ...i18n import _
from ...model import CHIPSET_CHIPS, DeviceKind, Need, Sensor, SensorKind, Snapshot
from ...settings import Preferences
from .. import theme
from ..theme import Palette
from ..widgets import (
    ZERO_WIDTH_SPACE,
    Button,
    Card,
    ChipRow,
    NoticeBlock,
    PermissionNotice,
    ReservedLabel,
    ResponsiveRow,
    ScrollPage,
    Sparkline,
    StackedBar,
    follow_charts,
    memory_segments,
    once_per_snapshot,
    paint_level,
    ui_font,
)

# Cuántos grados tiene que sacarle una pieza a la que encabeza la tarjeta de
# temperaturas para quitarle el sitio.
MARGEN_DEL_TITULAR = 2.0

# Chassis types that say nothing as a board card's headline: SMBIOS's «Other»
# (what QEMU's machines declare) and «Unknown».
UNSAID_CHASSIS = frozenset({"chassis.other", "chassis.unknown"})

# Which limit a part's room is measured to, as the brackets name it.
LIMIT_NAMES = {
    thermal.HIGH: "home.temp.limit.high",
    thermal.CRITICAL: "home.temp.limit.critical",
    thermal.SHEET: "home.temp.limit.sheet",
}


def _measures(sensor: Sensor) -> bool:
    """A reading of its own: not a fixed filler, nor another driver's copy,
    nor what the part can't read (`Sensor.plausible`), nor an idle thread's
    clock."""
    return (not sensor.placeholder and not sensor.at_rest and sensor.mirror_of is None
            and sensor.plausible)


def _is_memory_temperature(sensor: Sensor) -> bool:
    """A memory module's own probe (DDR5's, or a DIMM's jc42)."""
    return (sensor.kind == SensorKind.TEMPERATURE and sensor.device_kind == DeviceKind.MEMORY
            and _measures(sensor))


def _is_chipset_temperature(sensor: Sensor) -> bool:
    return (sensor.kind == SensorKind.TEMPERATURE and bool(CHIPSET_CHIPS.match(sensor.chip))
            and _measures(sensor))


def _is_board_fan(sensor: Sensor) -> bool:
    """A fan the board drives and that turns: the graphics card's goes with
    its card, and at 0 RPM a fan that stopped can't be told from a header
    with none plugged in."""
    return (sensor.kind == SensorKind.FAN and sensor.device_kind == DeviceKind.BOARD
            and _measures(sensor) and sensor.value > 0)


# Lo más ancho que puede escribir cada cifra, de `render.possible_texts`,
# como las fichas grandes. La tarjeta reserva ese ancho: sin reserva medía lo
# que el texto de cada muestra, y al ensancharse una tarjeta se repartía de
# nuevo la fila entera (lo cazó `test_nada_se_mueve` en el CI, con DejaVu y
# un ritmo de red que dependía de lo rápido que fuera el runner).
def _porcentajes() -> list[str]:
    return render.possible_texts(render.percent, 100.0)


def _relojes(top: Optional[float] = None) -> list[str]:
    """Up to this piece's own maximum when it's known: reserving 10 GHz for
    every processor wrapped the figures in half a row."""
    return render.possible_texts(render.hz, top or 10e9)


def _grados(fahrenheit: bool, top: Optional[float] = None) -> list[str]:
    """Up to the piece's own limit, when it declares one."""
    return render.possible_texts(lambda v: render.temperature(v, fahrenheit), top or 200.0)


def _vatios() -> list[str]:
    return render.possible_texts(render.watts, 1000.0)


def _ritmos(bits: bool) -> list[str]:
    return render.possible_texts(lambda v: render.rate(v, bits), 1.25e10)


class _TarjetaResumen(Card):
    """Una pieza del equipo: qué es, cómo está y una curva de su historia."""

    pulsada = Signal(str)

    def __init__(self, titulo: str, seccion: str, palette: Palette,
                 cuerpo: Optional[str] = "grafica", parent: Optional[QWidget] = None):
        """`cuerpo`: «grafica», «barra» o nada, que es lo que lleva debajo."""
        super().__init__(titulo, parent)
        self._seccion = seccion
        self._p = palette
        # In a row that falls back to fewer columns when it wraps.
        self.whole_headline = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(_("home.goto").format(seccion=seccion))

        m = theme.METRICS
        self.nombre = QLabel("—")
        self.nombre.setObjectName("Headline")
        self.nombre.setWordWrap(True)
        self.detalle = QLabel("")
        self.detalle.setObjectName("Subhead")
        self.detalle.setWordWrap(True)

        self.cifras = ReservedLabel("")
        self.cifras.setObjectName("FieldValue")
        self.cifras.setWordWrap(True)
        self.cifras.setFont(ui_font(m.base_pt + 3))

        self.body.addWidget(self.nombre)
        self.body.addWidget(self.detalle)
        self.body.addWidget(self.cifras)

        self.grafica = Sparkline(palette) if cuerpo == "grafica" else None
        if self.grafica is not None:
            self.grafica.set_marked()
        self.barra = StackedBar(palette) if cuerpo == "barra" else None
        if self.grafica is not None:
            # The ⤢ level with the card's title: its first line.
            self.grafica.read_across(self, level_with=self._title_label)
        if (debajo := self.grafica or self.barra) is not None:
            self.body.addWidget(debajo)

        # Lo que esta pieza no tiene y por eso no sale arriba: se nombra aquí
        # en vez de dejar un guion entre las cifras.
        self.pie = QLabel("")
        self.pie.setObjectName("Muted")
        self.pie.setWordWrap(True)
        self.pie.setFont(ui_font(m.small_pt))
        self.pie.hide()
        self.body.addWidget(self.pie)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.pulsada.emit(self._seccion)
        super().mouseReleaseEvent(event)

    def column_width(self) -> int:
        """How wide a column must be for the headline to fit on one line
        (`ResponsiveRow`), where the card wants it whole; 0 otherwise."""
        if not self.whole_headline:
            return 0
        self.nombre.ensurePolished()
        text = QFontMetrics(self.nombre.font()).size(0, self.nombre.text()).width()
        margins = self.layout().contentsMargins()
        return text + margins.left() + margins.right() + 2 * self.frameWidth()

    def reservar(self, piezas: Sequence[Sequence[str]], separador: str = "   ") -> None:
        """Reserva para las cifras el ancho de lo más largo que pueden decir.

        `piezas`, las mismas que se van a pintar y en el mismo orden; de cada
        una, todo lo que puede llegar a poner. Se mide con la letra que la
        etiqueta tiene de verdad, después de la hoja de estilos.
        """
        self.cifras.ensurePolished()
        metricas = QFontMetrics(self.cifras.font())
        widest = separador.join(max(opciones, key=metricas.horizontalAdvance)
                                for opciones in piezas if opciones)
        # The whole line, measured as the label measures it: the sum of the
        # pieces' advances came out a pixel short, and the line wrapped.
        ancho = metricas.size(0, widest).width() if widest else 0
        # No encoge: una pieza que falta un momento (la gráfica que se duerme)
        # también movería la fila al volver. Preferred, not minimum: in a
        # narrow window the figures wrap instead of pushing the page out.
        if ancho > self.cifras.reserved_width:
            self.cifras.reserved_width = ancho
            # Its height too, where it would wrap (`ReservedLabel`).
            self.cifras.reserved_text = widest
            self.cifras.updateGeometry()

    def poner(self, nombre: str, detalle: str, cifras: str, pie: str = "") -> None:
        for etiqueta, texto in ((self.nombre, nombre), (self.detalle, detalle),
                                (self.cifras, cifras), (self.pie, pie)):
            if etiqueta.text() != texto:
                etiqueta.setText(texto)
        # Una línea vacía también ocupa: las que no dicen nada no se montan.
        for etiqueta in (self.detalle, self.cifras, self.pie):
            etiqueta.setVisible(bool(etiqueta.text()))


class HomePage(ScrollPage):
    # La pide la ventana, que es quien tiene la foto y la paleta.
    share_copy_requested = Signal()

    seccion_pedida = Signal(str)

    def __init__(self, palette: Palette, prefs: Preferences,
                 charts: Optional[ChartHistory] = None, parent=None):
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
        layout.setContentsMargins(m.page_margin, m.page_margin,
                                  m.page_margin, m.page_margin)
        layout.setSpacing(m.section_gap)

        # Hidden until the window says something is missing. In one line now,
        # under the header with every page's notices, as on every page.
        self.permission_notice = PermissionNotice(palette,
                                                  compact=prefs.density == "compact")
        self.permission_notice.hide()

        layout.addWidget(self._cabecera())
        # Home keeps its cards: its notices as wide as they are.
        self.notices = NoticeBlock(inset=False)
        self.notices.add_widget(self.permission_notice)
        layout.addWidget(self.notices)

        arriba = ResponsiveRow(min_item_width=300)
        self.cpu = self._tarjeta(arriba, _("home.card.cpu"), "nav.cpu")
        self.gpu = self._tarjeta(arriba, _("home.card.gpu"), "nav.graphics")
        layout.addWidget(arriba)

        abajo = ResponsiveRow(min_item_width=300)
        self.memoria = self._tarjeta(abajo, _("nav.memory"), "nav.memory", cuerpo="barra")
        self.discos = self._tarjeta(abajo, _("nav.storage"), "nav.storage",
                                    cuerpo="barra")
        layout.addWidget(abajo)

        # Con la ventana grande quedaba media página vacía debajo de las
        # cuatro. Tres más, de lo que se viene a mirar sin saber dónde está:
        # qué va caliente, por dónde sale la red y qué placa es.
        # Three columns only while every headline fits on one line; else two,
        # with the board's card under them across the row.
        tercera = ResponsiveRow(min_item_width=240, span_last=True)
        self.temperaturas = self._tarjeta(tercera, _("home.card.temps"), "nav.sensors")
        # Under the headline, the rest in the secondary letter: in the big one
        # of the other cards' figures it took three lines.
        self.temperaturas.cifras.setObjectName("Subhead")
        self.temperaturas.cifras.setFont(self.temperaturas.detalle.font())
        self.red = self._tarjeta(tercera, _("nav.network"), "nav.network")
        self.placa = self._tarjeta(tercera, _("nav.board"), "nav.board", cuerpo=None)
        for card in (self.temperaturas, self.red, self.placa):
            card.whole_headline = True
        self.tercera = tercera
        layout.addWidget(tercera)

        layout.addStretch(1)
        follow_charts(charts, {"home/cpu": self.cpu.grafica, "home/gpu": self.gpu.grafica,
                               "home/temperature": self.temperaturas.grafica,
                               "home/network": self.red.grafica})
        self._set_formatters()
        self._chips: tuple = ()
        self._titular_de_temperaturas: Optional[str] = None

    def _set_formatters(self) -> None:
        """Under the cursor, each figure with its unit, as its card writes
        it; beside the peak, none: the cards are small."""
        interval = self._prefs.interval_s
        for chart, formatter in ((self.cpu.grafica, render.percent),
                                 (self.gpu.grafica, self._gpu_figure),
                                 (self.temperaturas.grafica, self._temperature_figure),
                                 (self.red.grafica, self._rate_figure)):
            chart.set_formatter(formatter, interval, peak_figure=False)

    def _gpu_figure(self, value: float) -> str:
        series = self.gpu.grafica.series
        return render.hz(value) if series and series.unit == "Hz" else render.percent(value)

    def _temperature_figure(self, value: float) -> str:
        return render.temperature(value, self._prefs.fahrenheit)

    def _rate_figure(self, value: float) -> str:
        return render.rate(value, self._prefs.network_unit == "bits")

    def _tarjeta(self, host: ResponsiveRow, titulo: str, seccion: str,
                 cuerpo: Optional[str] = "grafica") -> _TarjetaResumen:
        tarjeta = _TarjetaResumen(titulo, _(seccion), self._p, cuerpo=cuerpo)
        # Prototype: Home's summary keeps its cards.
        tarjeta.setProperty("keepcard", True)
        # The icon of the section it leads to, not Home's.
        tarjeta.setProperty("card_icon", seccion)
        tarjeta.setProperty("card_icon_color", self._p.muted)
        tarjeta.pulsada.connect(self.seccion_pedida)
        host.add(tarjeta)
        return tarjeta

    def _cabecera(self) -> QWidget:
        card = Card()
        self.title = QLabel(_("home.loading"))
        self.title.setObjectName("Headline")
        self.title.setWordWrap(True)
        self.subtitle = QLabel("")
        self.subtitle.setObjectName("Subhead")
        self.subtitle.setWordWrap(True)
        self.badges = ChipRow(as_text=True)

        # Aquí y no solo en Ajustes: esta pantalla ya es el resumen del equipo,
        # con las mismas cuatro tarjetas que acaban en la imagen, así que es
        # donde alguien piensa «esto es lo que quiero enseñar». A Ajustes no se
        # entra con ganas de compartir nada.
        #
        # Va en la fila de las insignias, a la derecha: en una fila para él
        # solo se llevaba un renglón entero de la cabecera.
        self.share = Button(_("share.button.copy"))
        self.share.setToolTip(_("share.tip"))
        self.share.clicked.connect(self.share_copy_requested)
        fila = QHBoxLayout()
        fila.setSpacing(max(6, theme.METRICS.card_gap))
        fila.addWidget(self.badges, 1)
        fila.addWidget(self.share, 0, Qt.AlignmentFlag.AlignTop)

        card.body.addWidget(self.title)
        card.body.addWidget(self.subtitle)
        card.body.addLayout(fila)
        return card

    # -- actualización ------------------------------------------------------

    def set_permission_notice(self, nombres, recaida: bool = False,
                              outdated: bool = False, failure=None) -> None:
        """Qué falta por permisos, o nada. Lo decide la ventana, que es quien
        sabe si el aviso se apartó: esta página se rehace al cambiar de tema."""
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
        readings = self._temperature_readings(snapshot)
        if readings:
            disks = sum(1 for d in snapshot.disks if d.temp_c is not None)
            headline = self._choose_headline(readings, disks)
            degrees = next(reading[2] for reading in readings if reading[0] == headline)
            # The headline's: when another one takes it, the chart starts
            # over.
            self.temperaturas.grafica.add(Series(f"temp/{headline}", "°C"), degrees,
                                          (20.0, 100.0), at)
        from .network import link_ceiling, main_interface, series_name

        main, _every = main_interface(snapshot.network)
        if main is not None and main.traffic.total_rate_bps is not None:
            link = link_ceiling(main)
            self.red.grafica.add(Series(f"net:{series_name(main)}/total", "B/s",
                                        2 * link if link else None),
                                 main.traffic.total_rate_bps, at=at)

    def apply(self, snapshot: Snapshot) -> None:
        self.record(snapshot)
        self._cabecera_con(snapshot)
        self._procesador(snapshot)
        self._grafica(snapshot)
        self._memoria(snapshot)
        self._almacenamiento(snapshot)
        self._temperaturas(snapshot)
        self._red(snapshot)
        self._placa(snapshot)
        # Their headlines decide whether three columns fit.
        self.tercera.recheck()

    def _cabecera_con(self, snapshot: Snapshot) -> None:
        sistema = snapshot.system
        equipo = snapshot.board.display_name if snapshot.board else None
        self.title.setText(equipo or sistema.hostname or _("home.thispc"))

        # The machine's name first, then System's line (the author's review
        # of the headers): «silux-pc · CachyOS · Linux 7.3.9 · KDE Plasma ·
        # encendido 15 h 06 min». The session and the kernel's whole release
        # are on System.
        # Not twice: without a board's name the title is the machine's.
        host = sistema.hostname if equipo else None
        partes = [host, sistema.distribution, render.system_header_line(sistema)]
        self.subtitle.setText(" · ".join(p for p in partes if p))

        chips = []
        # La arquitectura no: está en CPU y en Sistema, y aquí era la tercera.
        if snapshot.cpu.types:
            chips.append(render.virtual_machine(snapshot.cpu.types[0]) or "")
        # Lo que falta por permisos no va aquí: lo dice el aviso de arriba,
        # con su lista y su botón, y el enlace de la barra de estado. Una
        # insignia más, sin nada que pulsar, solo lo repetía.

        # Lo que está fuera de umbral se dice en la portada, que es donde se
        # entra. Enterarse de que la GPU va a 100 grados solo si se abre la
        # pestaña de sensores y se despliega su rama es enterarse tarde.
        niveles = [s.alarm_level for s in snapshot.sensors if s.alarm_level != thermal.OK]
        if niveles:
            criticos = niveles.count(thermal.CRITICAL)
            chips.append(
                "⚠ " + (_("home.alarm.crit.one" if criticos == 1
                          else "home.alarm.crit.many").format(n=criticos)
                        if criticos else
                        _("home.alarm.high.one" if len(niveles) == 1
                          else "home.alarm.high.many").format(n=len(niveles))))
        chips = [c for c in chips if c]
        if tuple(chips) != self._chips:
            self._chips = tuple(chips)
            self.badges.set_chips(chips, highlight_first=True)

    def _procesador(self, snapshot: Snapshot) -> None:
        cpu = snapshot.cpu
        if not cpu.types:
            self.cpu.poner("—", "", "")
            return
        principal = cpu.types[0]
        detalle = " · ".join((render.cores_by_type(cpu), render.threads(cpu.total_threads)))
        if principal.codename:
            detalle += f" · {principal.codename}"

        piezas, moldes = [], []
        fahrenheit = self._prefs.fahrenheit
        if cpu.usage_percent is not None:
            piezas.append(render.percent(cpu.usage_percent))
            moldes.append(_porcentajes())
        elif snapshot.first_reading:
            piezas.append(render.calculating())
            # Room for the percentage that comes next, not for a word shown
            # once: kept for good, it took two lines in half a row.
            moldes.append(_porcentajes())
        if principal.clocks.current_hz or principal.clocks.at_rest:
            # In a line of pieces between «·», a dash between two reads as
            # something missing: at rest, the word alone.
            piezas.append(_("cpu.clock.at_rest") if principal.clocks.at_rest
                          else render.hz(principal.clocks.current_hz))
            moldes.append(_relojes(max(filter(None, (
                principal.clocks.max_turbo_hz, principal.clocks.max_hz,
                principal.clocks.current_hz)), default=None)))
        levels = [thermal.OK] * len(piezas)
        if (temp := cpu.temperature_c) is not None:
            piezas.append(render.temperature(temp, fahrenheit))
            moldes.append(_grados(fahrenheit, cpu.temp_critical_c or cpu.temp_high_c))
            levels.append(cpu.temp_level)
        self.cpu.reservar(moldes)
        self.cpu.poner(render.cpu_short_name(principal.brand), detalle,
                       self._coloured(list(zip(piezas, levels)), "   "))

    def _gpu_figures(self, snapshot: Snapshot):
        """The working GPU's figures, their moulds, where its temperature is
        among them, and its chart's point as (series, value, range) or None:
        the card and `record` decide alike."""
        indice = snapshot.working_gpu
        gpu = snapshot.gpus[indice]
        piezas, moldes = [], []
        chart = None
        fahrenheit = self._prefs.fahrenheit
        if gpu.resting:
            # Only when all rest: the one that works is the one awake.
            piezas.append(render.gpu_rest(gpu))
            moldes.append((piezas[-1],))
        elif gpu.busy_percent is not None:
            piezas.append(render.percent(gpu.busy_percent))
            moldes.append(_porcentajes())
            chart = (Series(f"{gpu.pci_slot}/usage", "%"), gpu.busy_percent, (0.0, 100.0))
        elif snapshot.first_reading and not snapshot.permission_note(f"gpus.{indice}.usage"):
            piezas.append(render.calculating())
            # Room for the percentage that comes next, not for a word shown
            # once: kept for good, it took two lines in half a row.
            moldes.append(_porcentajes())
        temp_at = None
        if gpu.temp_c is not None:
            temp_at = len(piezas)
            piezas.append(render.temperature(gpu.temp_c, fahrenheit))
            moldes.append(_grados(fahrenheit, gpu.temp_critical_c or gpu.temp_high_c))
        if gpu.power_w is not None:
            piezas.append(render.watts(gpu.power_w))
            moldes.append(_vatios())
        if not piezas and gpu.clocks.core_hz:
            # Una Intel sin permisos no da uso, ni temperatura, ni vatios: las
            # tres salen del PMU del kernel y la primera no existe siquiera.
            # La tarjeta se quedaba con el nombre y nada más, que parece un
            # fallo del programa. El reloj del motor gráfico está en sysfs y se
            # lee sin pedir nada, así que al menos se ve que la cosa se mueve.
            piezas.append(render.hz(gpu.clocks.core_hz))
            moldes.append(_relojes())
            chart = (Series(f"{gpu.pci_slot}/clock", "Hz"), gpu.clocks.core_hz, None)
            if gpu.clocks.core_max_hz:
                # Con su techo al lado: 350 MHz solos no dicen si es mucho.
                piezas.append(_("home.gpu.ofmax").format(
                    max=render.hz(gpu.clocks.core_max_hz)))
                moldes.append((piezas[-1],))
                chart = (*chart[:2], (0.0, gpu.clocks.core_max_hz))
        elif not piezas and gpu.clocks.core_hz == 0:
            # In a line of pieces between «·», one piece: «0 MHz en reposo».
            piezas.append(f"{render.hz(0)} {_('gpu.clock.idle')}")
            moldes.append((piezas[-1], *_relojes()))
        return piezas, moldes, temp_at, chart

    def _grafica(self, snapshot: Snapshot) -> None:
        if not snapshot.gpus:
            # None found (docs/convenciones.md): on a machine that has none to
            # show, a server or a virtual machine with no emulated graphics,
            # the card goes. Where the graphics can't be seen (no DRM in sysfs,
            # a device tree's with its driver not loaded): «—», why on hover.
            why = render.no_gpu_why(snapshot.notes)
            self.gpu.setVisible(bool(why))
            self.gpu.poner(render.DASH, "", "")
            self.gpu.nombre.setToolTip(why)
            return
        self.gpu.setVisible(True)
        self.gpu.nombre.setToolTip("")
        indice = snapshot.working_gpu
        gpu = snapshot.gpus[indice]
        piezas, moldes, temp_at, _chart = self._gpu_figures(snapshot)
        # Un guion aquí no es un dato: es el hueco de uno que falta, y en una
        # línea de tres piezas unidas por puntos se lee como si sobrara algo.
        # Una GTX con la memoria sin identificar salía «— · PCIe 1.0 × 16».
        #
        # De la memoria solo el tipo, que es de la tarjeta. Cuánta RAM del
        # equipo usa una integrada lo dice la página de Gráficos con su
        # explicación al lado; aquí, suelto, «usa 11 GB de la RAM» era un
        # susto y además no era lo que tiene cogido sino el tope.
        detalle = " · ".join(p for p in (
            _("gpu.chip.integrated") if gpu.integrated else None,
            render.vram_kind(gpu.memory) if gpu.memory.total_bytes else None,
            # «integrada» already says it isn't on a slot.
            None if gpu.integrated else render.gpu_link(gpu),
            render.compute_units(gpu) if gpu.compute_units else None,
        ) if p and p != render.DASH)

        self.gpu.reservar(moldes)
        # What permissions would add is said, and only that: without it an
        # integrated GPU's card seemed to have nothing but a clock, and with
        # the power already shown it still said «usage and power».
        usage_locked = (gpu.busy_percent is None and not gpu.resting
                        and snapshot.permission_note(f"gpus.{indice}.usage") is not None)
        power_locked = snapshot.gpu_power_lock(indice) is not None
        bloqueada = {(True, True): _("home.gpu.locked"),
                     (True, False): _("home.gpu.locked.usage"),
                     (False, True): _("home.gpu.locked.power")}.get(
                         (usage_locked, power_locked), "")
        # The card sums up the one that works; a hybrid laptop's other one,
        # asleep or without a driver, is still the machine's and is named.
        otras = [render.gpu_name(g) + (f" ({render.gpu_rest(g)})" if g.resting else "")
                 for i, g in enumerate(snapshot.gpus) if i != indice]
        tambien = _("home.gpu.also").format(tarjetas=" · ".join(otras)) if otras else ""
        # Awake with no figure at all because of its driver (nouveau): the
        # name alone read as a fault. The driver's own note says why.
        sin_cifras = ""
        if not piezas and not gpu.resting:
            sin_cifras = next((n.message for n in snapshot.notes
                               if n.path == f"gpus.{indice}" and n.need is Need.DRIVER), "")
        pie = " ".join(p for p in (sin_cifras, tambien, bloqueada) if p)
        levels = [gpu.temp_level if i == temp_at else thermal.OK for i in range(len(piezas))]
        self.gpu.poner(render.gpu_name(gpu), detalle,
                       self._coloured(list(zip(piezas, levels)), "   "), pie)
        self.gpu.detalle.setToolTip(
            "" if gpu.integrated else render.gpu_link_tip(gpu) or "")

    def _memoria(self, snapshot: Snapshot) -> None:
        memoria = snapshot.system.memory
        if not memoria.total_bytes:
            self.memoria.poner("—", "", "")
            return
        # Usado y total en el mismo renglón: en tres («8.9 GB en uso», «31.3
        # GB», «28 % ocupada») había que juntarlos de cabeza.
        usada = memoria.used_bytes
        detalle = " · ".join(p for p in (
            _("home.mem.used").format(pct=f"{usada / memoria.total_bytes * 100:.0f}"),
            _tipo_de_memoria(snapshot),
        ) if p)
        self.memoria.poner(
            _("home.mem.of").format(usada=render.size(usada),
                                    total=render.size(memoria.total_bytes)),
            detalle, "")
        # Los mismos tramos y colores que la página de Memoria: aquí la caché
        # iba con el color del fondo de la barra y no se veía dónde acababa.
        self.memoria.barra.set_segments(memory_segments(memoria),
                                        total=memoria.total_bytes, formatter=render.size)

    def _almacenamiento(self, snapshot: Snapshot) -> None:
        discos = snapshot.disks
        if not discos:
            self.discos.poner(_("home.storage.none"), "", "")
            return
        total = sum(d.size_bytes or 0 for d in discos)
        usado = sum(d.used_bytes or 0 for d in discos)
        libre = sum(p.free_bytes or 0 for d in discos for p in d.mounted_partitions)
        # The free space is what the mounted partitions say: with none (a
        # live system from a USB disk), it isn't known, and it isn't zero.
        montada = any(d.mounted_partitions for d in discos)
        tipos = render.disk_kinds(discos)
        self.discos.poner(
            _("home.storage.total.one" if len(discos) == 1
              else "home.storage.total").format(tam=render.decimal_size(total),
                                                n=len(discos)),
            " · ".join(tipos),
            _("home.storage.free").format(tam=render.decimal_size(libre)) if montada
            else _("home.storage.nomounted"))
        self.discos.nombre.setToolTip(render.size(total))
        self.discos.cifras.setToolTip(render.size(libre) if montada else "")
        _usado, _libre, reservado, swap, sin_montar = render.space(discos, snapshot.system.swaps)
        segmentos = [render.Segment("used", _("home.bar.used"), usado, "accent"),
                     render.Segment("free", _("home.bar.free"), libre, "line")]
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
            segmentos.append(render.Segment("unmounted", _("home.bar.unmounted"), sin_montar,
                                            "muted"))
        self.discos.barra.set_segments(segmentos, total=total, formatter=render.decimal_size,
                                       hover=render.size)


    def _temperaturas(self, snapshot: Snapshot) -> None:
        """On top, the part closest to its own limit, and how close; below,
        only what no other card of Home shows (the processor's and the
        graphics card's are in theirs). Each figure named: three loose
        numbers make you guess which is which.
        """
        # A graphics card without a temperature of its own isn't said here:
        # this card doesn't list it, and its own card and Graphics say why.
        lecturas = self._temperature_readings(snapshot)
        # A virtual machine has no temperature sensors: the card isn't there
        # (docs/convenciones.md). Elsewhere, none read is said.
        self.temperaturas.setVisible(bool(lecturas) or not snapshot.cpu.in_virtual_machine)
        if not lecturas:
            self.temperaturas.poner(_("home.temp.none"), "", "", "")
            return
        fahrenheit = self._prefs.fahrenheit
        por_clave = {lectura[0]: lectura for lectura in lecturas}
        # Chosen by `record`, with this same snapshot.
        actual = self._titular_de_temperaturas
        _key, nombre, grados, level, room = por_clave[actual]
        pieces, details = self._other_temperatures(snapshot, por_clave, actual)
        # The processor's figure from an ACPI zone, not its own sensor: said.
        if actual == "cpu" and (source := render.cpu_temperature_source(snapshot.cpu)):
            details.insert(0, source)
        self.temperaturas.poner(
            f"{nombre}  {render.temperature(grados, fahrenheit)}",
            self._room_text(grados, room) if room is not None else _("home.temp.hottest"),
            self._coloured(pieces),
            "")
        tip = "\n".join(details)
        if self.temperaturas.cifras.toolTip() != tip:
            self.temperaturas.cifras.setToolTip(tip)
        paint_level(self.temperaturas.nombre, level)

    def _room_text(self, celsius: float, room: tuple[float, str]) -> str:
        """«a 9 °C de su límite (80 °C, aviso)»: one sentence for every
        limit, which one it is in brackets, so two parts read one after the
        other say the same thing."""
        degrees, which = room
        fahrenheit = self._prefs.fahrenheit
        # Within half a degree, as shown, it is at it: «a 0 °C» reads wrong.
        if abs(degrees) * (1.8 if fahrenheit else 1.0) < 0.5:
            text = "home.temp.at"
        else:
            text = "home.temp.room" if degrees > 0 else "home.temp.past"
        return _(text).format(
            grados=render.temperature_difference(abs(degrees), fahrenheit),
            limite=render.temperature_whole(celsius + degrees, fahrenheit),
            cual=_(LIMIT_NAMES[which]))

    def _other_temperatures(self, snapshot: Snapshot, por_clave: dict,
                            actual: str) -> tuple[list[tuple[str, str]], list[str]]:
        """What goes under the headline, short: the disks, the memory, the
        chipset and the board's fans, those that are there; and its detail,
        for the tooltip (which disk of how many, how many fans). Never the
        processor or the graphics card, whose own cards show them."""
        fahrenheit = self._prefs.fahrenheit
        pieces, details = [], []
        for key in ("disk", "memory", "chipset"):
            if key not in por_clave or key == actual:
                continue
            _key, name, degrees, level, _room = por_clave[key]
            shown = render.temperature(degrees, fahrenheit)
            disks = sum(1 for d in snapshot.disks if d.temp_c is not None)
            if key == "disk" and disks > 1:
                pieces.append((_("home.temp.disks").format(grados=shown), level))
                details.append(_("home.temp.disks.tip").format(n=disks))
            else:
                pieces.append((f"{name} {shown}", level))
        fans = [s.value for s in snapshot.sensors if _is_board_fan(s)]
        if fans:
            fastest = render.rpm(max(fans))
            pieces.append((render.counted("home.temp.fans", len(fans), rpm=fastest),
                           thermal.OK))
            details.append(render.counted("home.temp.fans.tip", len(fans), rpm=fastest))
        return pieces, details

    def _temperature_readings(self, snapshot: Snapshot) -> list:
        """(what it is, raw; its name; °C; its `thermal` level; its room to
        its first declared limit, or None): the headline and its chart go by
        the first, which no language changes."""
        lecturas = []
        cpu = snapshot.cpu
        if (grados := cpu.temperature_c) is not None:
            # Where its high limit is where the firmware asks for every fan
            # (coretemp's), its room is measured to the critical one, its
            # junction's maximum; its colour still turns at the first.
            high = None if cpu.temp_high_is_fans else cpu.temp_high_c
            lecturas.append(("cpu", _("home.temp.cpu"), grados, cpu.temp_level,
                             thermal.headroom(grados, high, cpu.temp_critical_c,
                                              cpu.temp_sheet_high_c)))
        grafica = (snapshot.gpus[snapshot.working_gpu] if snapshot.gpus else None)
        if grafica is not None and (grados := grafica.temp_c) is not None:
            nombre = _("home.temp.gpu.shared" if grafica.temp_is_the_chips else "home.temp.gpu")
            lecturas.append(("gpu", nombre, grados, grafica.temp_level,
                             thermal.headroom(grados, grafica.temp_high_c,
                                              grafica.temp_critical_c)))
        disks = [d for d in snapshot.disks if d.temp_c is not None]
        if disks:
            # The one past its own limit, if any is; else the hottest.
            severity = {thermal.OK: 0, thermal.HIGH: 1, thermal.CRITICAL: 2}
            disk = max(disks, key=lambda d: (severity[d.temp_level], d.temp_c))
            lecturas.append(("disk", _("home.temp.disk"), disk.temp_c, disk.temp_level,
                             thermal.headroom(disk.temp_c, disk.temp_high_c,
                                              disk.temp_critical_c)))
        for key, name, belongs in (("memory", "home.temp.memory", _is_memory_temperature),
                                   ("chipset", "home.temp.chipset", _is_chipset_temperature)):
            sensors = [s for s in snapshot.sensors if belongs(s)]
            if sensors:
                hottest = max(sensors, key=lambda s: s.value)
                # A memory module's warning is its probe's alarm threshold
                # (DDR5's SPD hub starts at 55 °C), far below where the module
                # has to refresh twice as often: its critical limit. Its room
                # is measured to that one; its colour still turns at the first.
                high = None if key == "memory" else hottest.high
                lecturas.append((key, _(name), hottest.value,
                                 thermal.level(hottest.value, hottest.high, hottest.critical),
                                 thermal.headroom(hottest.value, high, hottest.critical)))
        return lecturas

    def _choose_headline(self, lecturas: list, disks: int = 0) -> str:
        """Which reading heads the card: the one with the least room to its
        own limit, among those that declare one; with none, the hottest. It
        doesn't change over tenths of a degree, or two readings close
        together swap every second and the card jumps: the one on top stays
        until another beats it by MARGEN_DEL_TITULAR degrees."""
        with_room = [lectura for lectura in lecturas if lectura[4] is not None]
        if with_room:
            score = {lectura[0]: -lectura[4][0] for lectura in with_room}
        else:
            score = {lectura[0]: lectura[2] for lectura in lecturas}
        candidato = max(score, key=score.get)
        actual = self._titular_de_temperaturas
        # A reading that appears or goes (a disk's, once permissions are
        # given, or a disk plugged in) starts the choice over: the page then
        # reads as if opened now.
        leidas = (frozenset(lectura[0] for lectura in lecturas), disks)
        if leidas != getattr(self, "_temperaturas_leidas", leidas):
            actual = None
        self._temperaturas_leidas = leidas
        if actual not in score or score[candidato] - score[actual] >= MARGEN_DEL_TITULAR:
            actual = self._titular_de_temperaturas = candidato
        return actual

    def _coloured(self, pieces: list[tuple[str, str]], separator: str = " · ") -> str:
        """«GPU 51.0 °C · Disco 39.0 °C», each temperature in its level's
        colour; plain text while none has one."""
        if all(level == thermal.OK for _text, level in pieces):
            return separator.join(text for text, _level in pieces)
        parts = []
        for text, level in pieces:
            colour = self._p.for_level(level)
            parts.append(f'<span style="color:{colour}">{html.escape(text)}</span>'
                         if colour else html.escape(text))
        # Rich text folds runs of spaces into one.
        return html.escape(separator).replace(" ", "&nbsp;").join(parts)

    def _red(self, snapshot: Snapshot) -> None:
        from .network import main_interface

        principal, todas = main_interface(snapshot.network)
        if principal is None:
            offline = any(i.kind != "loopback" for i in todas)
            self.red.poner(_("net.offline" if offline else "net.none"), _("net.none.body"), "")
            return
        bits = self._prefs.network_unit == "bits"
        trafico = principal.traffic
        presentes = [(flecha, ritmo) for flecha, ritmo
                     in (("↓", trafico.rx_rate_bps), ("↑", trafico.tx_rate_bps))
                     if ritmo is not None]
        cifras = "   ".join(f"{flecha} {render.rate(ritmo, bits)}" for flecha, ritmo in presentes)
        if not presentes and snapshot.first_reading:
            cifras = render.calculating()
        self.red.reservar([tuple(f"{flecha} {texto}" for texto in _ritmos(bits))
                           for flecha, _ritmo in presentes])
        # Lo mismo que el titular de la página de Red: la conexión primero
        # (interfaz y dirección) y la pieza debajo.
        self.red.poner(
            " · ".join(p for p in (principal.name, principal.ipv4) if p),
            " · ".join(p for p in (
                render.network_name(principal) if principal.model else None,
                render.link_summary(principal)) if p),
            cifras)

    def _placa(self, snapshot: Snapshot) -> None:
        placa = snapshot.board
        if placa is None or not placa.display_name:
            self.placa.poner(_("home.board.none"), "", "")
            return
        # A BIOS version is one long word («HPT.8xxx.SER8.V035.P8C0M0C15.14.Link»,
        # a mini PC's): it may break after each dot, or at the largest font it
        # pushed the page off the edge. The report reads it whole.
        version = (placa.bios_version.replace(".", "." + ZERO_WIDTH_SPACE)
                   if placa.bios_version else None)
        bios = " · ".join(p for p in (
            f"BIOS {version}" if version else None,
            render.bios_date(placa.bios_date)) if p)
        firmware = render.firmware_type(placa)
        rest = (placa.tpm_version, _("board.field.secureboot") if placa.secure_boot else None)
        arranque = " · ".join(p for p in (firmware, *rest) if p)
        # Si la placa ya es el titular de la página, aquí no se repite: manda
        # el chipset, que arriba no está. En un equipo de marca el titular es
        # el equipo y la placa sí es un dato nuevo.
        nombre = placa.display_name
        if nombre == self.title.text():
            if placa.chipset:
                nombre = placa.chipset
            elif placa.chassis and placa.chassis not in UNSAID_CHASSIS:
                # What the machine is («Portátil»): a laptop's board model is
                # an internal code nobody has seen («87B1»), and «UEFI (64
                # bits)» as a headline read as its name.
                nombre = _(placa.chassis)
            elif firmware:
                # The firmware's kind, and its version below: a BIOS version
                # is one long word («A1CN28WW(V1.16.COMP.01)») that a
                # headline can't wrap, and it pushed the page off the edge.
                nombre, arranque = firmware, " · ".join(p for p in rest if p)
            elif bios:
                nombre, bios = bios, ""
        self.placa.poner(nombre, bios, arranque)


def _tipo_de_memoria(snapshot: Snapshot) -> Optional[str]:
    """«DDR4-3200», si se sabe de qué son los módulos."""
    # Solo de los zócalos ocupados: la tabla trae también los vacíos, y de
    # uno vacío no se saca cómo es la memoria que hay puesta.
    for modulo in snapshot.modules:
        if modulo.populated and modulo.type:
            tipo = render.memory_type(modulo.type)
            velocidad = modulo.running_mts
            return f"{tipo}-{render.memory_speed(velocidad)}" if velocidad else tipo
    return None
