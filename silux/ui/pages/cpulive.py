"""Lo que el procesador está haciendo ahora mismo: cifras vivas y núcleos.

Vivía dentro de la página de sensores, y su sitio es la de CPU: quien mira la
ficha del procesador quiere ver a cuánto va, no solo qué modelo es. En
Sensores ocupaba la mitad de la pantalla y dejaba el árbol —que es lo que esa
página tiene de propio— reducido a una rendija.

Está aparte porque lo usan dos sitios y porque el estado que guarda (el
historial de cada núcleo) tiene que sobrevivir entre muestreos.
"""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Optional

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ... import render
from ...charts import ChartHistory, Series
from ...i18n import _
from ...model import Need, Snapshot, thread_name
from ...settings import Preferences
from .. import theme
from ..corematrix import CoreMatrix
from ..labels import Label
from ..theme import Palette, ui_font
from ..widgets import (
    Card,
    ResponsiveRow,
    StatTile,
    clear_layout,
    follow_charts,
    guide_the_tiles,
    once_per_snapshot,
    paint_level,
)

# Cuántas muestras guarda la curva de cada núcleo. Cuarenta a un segundo son
# cuarenta segundos, que es lo que cabe en un cuadro de ese tamaño sin que la
# línea se convierta en un borrón.
HISTORIAL = 40


def core_cells(snapshot: Snapshot, history: dict[int, deque],
               fahrenheit: bool = False, package: Optional[int] = None) -> list[dict]:
    """A `CoreMatrix` cell for each logical CPU of `snapshot`, or of one
    `package`: its usage, clock and temperature. Each curve comes from
    `history`, by CPU, which `CpuLiveSection.record` fills."""
    threads = [logical for logical in snapshot.cpu.logical
               if package is None or logical.package_id == package]
    # Los núcleos que el firmware marca como los mejores de la pieza. Se
    # marcan los dos hilos del mismo núcleo porque el silicio es el mismo.
    # Not with several processors: the line under the grid that says what the
    # star is names cores by a number that repeats in each.
    cabeza = render.best_core_ids(threads) if package is None else set()

    cells = []
    for logical in threads:
        resting = logical.clock_at_rest
        # At rest, the last clock measured on it, or a dash before any.
        freq = render.hz(logical.last_clock_hz if resting else logical.freq_hz)
        temperature = ""
        if logical.temp_c is not None:
            shown = render.in_temperature_unit(logical.temp_c, fahrenheit)
            temperature = f"  {shown:.0f}°"
        cell = {
            "name": thread_name(logical.index),
            "detail": freq + temperature,
            "detail_short": freq,
            "usage": logical.usage_percent,
            "history": tuple(history[logical.index]),
            "starred": logical.core_id in cabeza,
            # That clock goes in grey: it isn't of now.
            "resting": resting,
        }
        if resting:
            # The report has no grey: it says it rests, as it is in a photo.
            cell["said"] = render.cpu_clock(None, at_rest=True) + temperature
            # «At rest» is this instant's and the usage the last interval's:
            # true both, and side by side a contradiction. What it did over
            # the interval goes in its tooltip.
            cell["usage"] = None
            cell["tooltip"] = render.last_clock_why(logical.last_clock_hz)
            if logical.usage_percent is not None:
                cell["tooltip"] += " " + _("cpu.thread.at_rest.tip").format(
                    usage=render.percent(logical.usage_percent))
        elif logical.usage_percent is not None:
            # What the cell's fill says: how busy, not how hot.
            cell["tooltip"] = _("cpu.thread.busy.tip").format(
                usage=render.percent(logical.usage_percent))
        cells.append(cell)
    return cells


class CpuLiveSection(QWidget):
    """Las cuatro cifras del procesador y la rejilla de núcleos."""

    # A tile's padlock asks for permissions. Unconnected, the power tile's
    # said «Pulsa el candado» and did nothing wherever RAPL is root's.
    locked_clicked = Signal()

    def __init__(self, palette: Palette, prefs: Preferences,
                 charts: Optional[ChartHistory] = None, parent=None):
        super().__init__(parent)
        self._p = palette
        self._prefs = prefs
        self._core_history: dict[int, deque] = defaultdict(
            lambda: deque(maxlen=HISTORIAL))

        m = theme.METRICS
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(m.section_gap)

        column.addWidget(self._build_tiles())
        follow_charts(charts, {"cpu/clock": self.tile_freq.chart,
                               "cpu/usage": self.tile_usage.chart,
                               "cpu/temperature": self.tile_temp.chart,
                               "cpu/power": self.tile_power.chart})

        cores_card = Card(_("cpu.card.cores"), kind="topic.cores", color=palette.muted)
        self.cores = CoreMatrix(palette)
        cores_card.body.addWidget(self.cores)
        # With several processors, a grid for each under its name; the one
        # above goes unused (`_apply_each_ones_cores`).
        self._each_ones_cores = QVBoxLayout()
        self._each_ones_cores.setSpacing(4)
        cores_card.body.addLayout(self._each_ones_cores)
        self.processor_cores: dict[int, CoreMatrix] = {}
        # El punto de acento de las celdas no significa nada por sí solo. Esta
        # línea es la que lo traduce, y por eso va debajo de la rejilla y no en
        # la ficha de arriba: separadas, el punto se queda sin explicar.
        self.calidad = Label()
        self.calidad.setObjectName("Muted")
        self.calidad.setFont(ui_font(max(7, m.small_pt - 1)))
        self.calidad.setWordWrap(True)
        self.calidad.hide()
        cores_card.body.addWidget(self.calidad)
        column.addWidget(cores_card)

    def _build_tiles(self) -> QWidget:
        row = ResponsiveRow(min_item_width=150)
        self.tile_freq = StatTile(_("gpu.tile.clock"), "GHz", self._p)
        self.tile_usage = StatTile(_("gpu.tile.usage"), "%", self._p)
        self.tile_temp = StatTile(_("gpu.tile.temp"), render.temperature_unit(), self._p)
        self.tile_power = StatTile(_("gpu.tile.power"), "W", self._p)
        # The widest each one can write: «0.00» gigahertz, the usage up to
        # «100.0», three figures for the watts, and the degrees with their
        # decimal (in Fahrenheit too).
        self.tile_freq.reserve([render.figure(9.99, 2)])
        self.tile_usage.reserve([render.percent_figure(100.0)])
        self.tile_power.reserve([render.figure(999)])
        self.tile_temp.reserve([render.temperature_figure(999.9)])

        # Cada gráfica sabe escribir su propia cifra cuando se la señala.
        intervalo = self._prefs.interval_s
        self.tile_freq.chart.set_formatter(render.hz, intervalo)
        self.tile_usage.chart.set_formatter(render.percent, intervalo)
        self.tile_temp.chart.set_formatter(
            lambda v: render.temperature(v, self._prefs.fahrenheit), intervalo)
        self.tile_power.chart.set_formatter(render.watts, intervalo)
        self.tiles = (self.tile_freq, self.tile_usage, self.tile_temp, self.tile_power)
        guide_the_tiles(self.tiles, lambda: self._prefs.fahrenheit)
        for tile in self.tiles:
            row.add(tile)
            tile.locked_clicked.connect(self.locked_clicked)
        return row

    # -- actualización ------------------------------------------------------

    @once_per_snapshot
    def record(self, snapshot: Snapshot) -> None:
        """The tiles' charts and each thread's history, also with the page
        out of sight."""
        cpu = snapshot.cpu
        for logical in cpu.logical:
            if logical.usage_percent is not None:
                self._core_history[logical.index].append(logical.usage_percent)
        if not cpu.types:
            return
        clocks = cpu.types[0].clocks
        at = snapshot.monotonic_ns
        if clocks.current_hz:
            # From zero to a round figure over what is measured
            # (`charts.guided_ends`). Not from the kernel's floor, or half of
            # the height wasn't half of anything; nor to its ceiling, which
            # it moves when turbo goes off and on: samples at 4.0 GHz were
            # drawn at 2.9's height.
            self.tile_freq.chart.add(Series("cpu/clock", "Hz"), clocks.current_hz,
                                     (0.0, None), at)
        if cpu.usage_percent is not None:
            self.tile_usage.chart.add(Series("cpu/usage", "%"), cpu.usage_percent,
                                      (0.0, 100.0), at)
        if cpu.temperature_c is not None:
            self.tile_temp.chart.add(Series("cpu/temp", "°C"), cpu.temperature_c, at=at)
        if cpu.power.package_w is not None:
            self.tile_power.chart.add(Series("cpu/power", "W"), cpu.power.package_w,
                                      (0.0, cpu.power.sustained_limit_w), at)

    @staticmethod
    def _clock_range(cpu) -> tuple:
        primary = cpu.types[0]
        return (primary.clocks.min_hz or primary.clocks.base_hz, render.highest_clock_hz(
            primary, render.has_top_ceiling(cpu.types, primary)))

    def apply(self, snapshot: Snapshot) -> None:
        self.record(snapshot)
        self._apply_tiles(snapshot)
        self._apply_cores(snapshot)

    def _temp(self, celsius: float) -> float:
        return render.in_temperature_unit(celsius, self._prefs.fahrenheit)

    @staticmethod
    def _absent(snapshot: Snapshot, path: str) -> bool:
        """Whether the datum doesn't exist on this machine, by its notice."""
        return any(n.path == path and n.need is Need.HARDWARE for n in snapshot.notes)

    def _apply_tiles(self, snapshot: Snapshot) -> None:
        cpu = snapshot.cpu
        if not cpu.types:
            return
        primary = cpu.types[0]
        clocks = primary.clocks

        # A clock or a temperature that doesn't exist here (a virtual
        # machine's) goes with its tile, like the power's: its notice says
        # why. A missing driver or permission keeps the tile.
        self.tile_freq.setVisible(not (clocks.current_hz is None and not clocks.at_rest
                                       and self._absent(snapshot, "cpu.clocks.current_hz")))
        self.tile_temp.setVisible(not (cpu.temperature_c is None
                                       and self._absent(snapshot, "cpu.temp_c")))

        # The why of an idle «—», only while it is one.
        self.tile_freq.setProperty("dash_why", "")
        # At rest, the last one there was, in grey: it isn't of now.
        old_hz = clocks.last_hz if clocks.at_rest else None
        self.tile_freq.set_tooltip(render.last_clock_why(old_hz) if old_hz else "")
        if hz := clocks.current_hz or old_hz:
            self.tile_freq.update_value(render.figure(hz / 1e9, 2), old=bool(old_hz))
            suelo, techo = self._clock_range(cpu)
            # Its floor and its ceiling. With base and maximum it read «2.60 –
            # 2.60 GHz» on a Xeon with turbo off: true, and said nothing.
            if techo and clocks.current_from != "cpufreq":
                # Without a frequency driver its floor is unknown: not fixed.
                self.tile_freq.set_detail(_("cpu.tile.upto").format(valor=render.hz(techo)))
            elif suelo and techo:
                if abs(techo - suelo) < 1e7:          # menos de 10 MHz: es fijo
                    self.tile_freq.set_detail(_("cpu.tile.fixed").format(valor=render.hz(techo)))
                else:
                    self.tile_freq.set_detail(f"{render.hz(suelo)} – {render.hz(techo)}")
        elif clocks.at_rest:
            # None measured yet: a dash, «en reposo» under it, and why on
            # hover and in the report.
            self.tile_freq.update_value(render.DASH)
            self.tile_freq.set_detail(_("cpu.clock.at_rest"))
            why = render.cpu_clock_why(True)
            self.tile_freq.setProperty("dash_why", why)
            self.tile_freq.set_tooltip(why)

        if cpu.usage_percent is not None:
            self.tile_usage.update_value(render.percent_figure(cpu.usage_percent))
            if cpu.load_average:
                self.tile_usage.set_detail(_("cpu.tile.load").format(v=f"{cpu.load_average[0]:.2f}"))
        elif snapshot.first_reading:
            self.tile_usage.update_value(render.calculating(), word=True)
        elif self.tile_usage.value.text() == render.calculating():
            self.tile_usage.update_value(render.DASH)

        # La misma que Inicio: la decide el modelo. Debajo, la media de los
        # núcleos cuando la cifra grande es la del encapsulado.
        temperature = cpu.temperature_c
        unit = render.temperature_unit(self._prefs.fahrenheit)
        self.tile_temp.set_unit(unit)
        paint_level(self.tile_temp.value, cpu.temp_level)
        limits = render.temperature_limits(cpu.temp_high_c, cpu.temp_critical_c,
                                           self._prefs.fahrenheit, fans=cpu.temp_high_is_fans)
        if limits and render.limits_name_the_fan_point(
                cpu.temp_high_c, cpu.temp_critical_c, cpu.temp_high_is_fans):
            # Amber from the fan point: there's no warning among them.
            limits_tip = _("temp.limits.declared.fans").format(limits=limits)
        elif limits:
            limits_tip = _("temp.limits.declared").format(limites=limits)
        elif cpu.temp_sheet_high_c is not None:
            limits_tip = _("temp.limits.sheet").format(
                v=render.temperature_whole(cpu.temp_sheet_high_c, self._prefs.fahrenheit))
        else:
            limits_tip = ""
        # Where the figure comes from when it isn't the processor's own
        # sensor, an ACPI zone, first.
        self.tile_temp.set_tooltip("\n".join(
            t for t in (render.cpu_temperature_source(cpu), limits_tip) if t))
        if temperature is not None:
            self.tile_temp.update_value(render.temperature_figure(self._temp(temperature)))
            # La media de los núcleos, debajo de la del encapsulado, solo si
            # hay sensores por núcleo. En AMD no los hay: `temp_c` del tipo es
            # entonces la misma Tctl de arriba, y «núcleos 59 °C» la repetía
            # con un nombre que no era el suyo.
            por_nucleo = any(l.temp_c is not None for l in cpu.logical)
            nucleos = cpu.cores_temp_c
            self.tile_temp.set_detail(
                _("cpu.tile.cores").format(
                    v=render.temperature(nucleos, self._prefs.fahrenheit))
                if por_nucleo and cpu.package_temp_c is not None
                and nucleos is not None else "")

        power = cpu.power
        # No energy counter at all (a Core 2, ARM): the page's folded line of
        # what can't be read says so, and a big figure with a dash for ever
        # looked broken (the author's decision).
        absent = power.package_w is None and any(
            n.path == "cpu.power" and n.need is not Need.ROOT for n in snapshot.notes)
        self.tile_power.setVisible(not absent)
        if power.package_w is not None:
            self.tile_power.update_value(render.power_figure(power.package_w))
            self.tile_power.set_detail(
                render.power_headline(power) or render.power_breakdown(power),
                render.power_tooltip(power),
            )
        else:
            # El contador de energía existe en casi todos los procesadores,
            # pero muchas distribuciones lo reservan a root desde CVE-2020-8694.
            # Sin esto la ficha se quedaba con «— W» y ni una palabra, que se
            # lee como que el programa no sabe leerlo. El motivo ya está abajo,
            # en su aviso; aquí va la mitad que se ve sin bajar.
            # Un dato, un motivo: el candado solo si lo que falta es un
            # permiso. Si el motivo es otro, ya lo dice su aviso, y aquí no
            # se da uno distinto.
            nota = snapshot.permission_note("cpu.power")
            if nota is not None:
                self.tile_power.set_locked(_("lock.detail"), render.lock_tooltip(nota))
            else:
                # No note, no reason to give: on the first reading power is
                # still coming (it subtracts two); otherwise, a dump.
                if snapshot.first_reading:
                    self.tile_power.update_value(render.calculating(), word=True)
                else:
                    self.tile_power.update_value(render.DASH)
                self.tile_power.set_detail("")

    def _apply_each_ones_cores(self, snapshot: Snapshot) -> None:
        """A grid for each processor: the kernel deals their threads out in
        turns, and in one grid every other cell was the other's."""
        self.cores.hide()
        packages = sorted({logical.package_id for logical in snapshot.cpu.logical})
        if list(self.processor_cores) != packages:
            clear_layout(self._each_ones_cores)
            self.processor_cores = {package: CoreMatrix(self._p) for package in packages}
            for number, grid in enumerate(self.processor_cores.values(), 1):
                name = Label(_("cpu.processor.n").format(n=number))
                name.setObjectName("Muted")
                # Nearer its own grid than the one above.
                name.setContentsMargins(0, theme.METRICS.section_gap // 2 if number > 1 else 0, 0, 0)
                self._each_ones_cores.addWidget(name)
                self._each_ones_cores.addWidget(grid)
        for package, grid in self.processor_cores.items():
            grid.set_cores(core_cells(snapshot, self._core_history, self._prefs.fahrenheit, package))

    def _apply_cores(self, snapshot: Snapshot) -> None:
        cabeza = render.best_core_ids(snapshot.cpu.logical)
        if snapshot.cpu.processors > 1:
            cabeza = set()
            self._apply_each_ones_cores(snapshot)
        else:
            self.cores.set_cores(core_cells(snapshot, self._core_history, self._prefs.fahrenheit))

        if cabeza:
            reparto = render.core_quality_spread(snapshot.cpu.logical)
            hilos = render.starred_cpus(snapshot.cpu.logical)
            # Con SMT las estrellas son el doble que los núcleos, y sin decirlo
            # quien mira cuenta cuatro y lee dos.
            aclaracion = (_("cpu.best.threads").format(hilos=hilos)
                          if hilos else "")
            # Una frase que diga qué es la estrella, y el porqué al pasar el
            # ratón: entero eran dos renglones de letra pequeña a todo el ancho
            # debajo de la rejilla.
            self.calidad.setText(
                f'<span style="color:{self._p.accent}">&#9733;</span> '
                + _("cpu.best.short").format(
                    nucleos=render.best_cores(snapshot.cpu.logical),
                    hilos=aclaracion)
            )
            self.calidad.setToolTip(_("cpu.best.tip").format(
                reparto=f"{reparto[0].upper()}{reparto[1:]}"))
            self.calidad.show()
        else:
            self.calidad.hide()
