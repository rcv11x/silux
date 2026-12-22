"""La rejilla de núcleos: un cuadro por CPU lógica, con su curva y su reloj.

Solo la monta `pages/cpulive.py`. `pages/monitor.py` la importaba también,
pero no la usaba: era un import muerto de antes, y al repartir el archivo se
notó porque obligaba a esa página a cargar este módulo para nada.

`estrella` se viene con ella porque marca los núcleos que el firmware señala
como los mejores de la pieza y no la dibuja nadie más.

`curva_suave` se queda en `widgets.py`, que es de donde la usa también
`Sparkline`.
"""

from __future__ import annotations

from typing import Optional, Sequence

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from .. import render
from . import theme
from .theme import Palette, value_font
from .widgets import Deslizador, curva_suave


def estrella(centro: QPointF, radio: float) -> QPainterPath:
    """Una estrella de cinco puntas, apuntando hacia arriba.

    Dentro de la celda se dibuja en vez de escribir «★»: ahí hace falta un
    tamaño exacto —que crece con la letra— y un color que case con el fondo
    pintado a mano, y el carácter sale del tamaño que la fuente quiera. En un
    texto corrido el carácter vale y se usa.
    """
    import math

    camino = QPainterPath()
    for vertice in range(10):
        # -90° para que la punta mire arriba; el radio interior de una
        # estrella de cinco puntas es el exterior partido por phi².
        angulo = math.radians(-90 + vertice * 36)
        alcance = radio if vertice % 2 == 0 else radio * 0.382
        punto = QPointF(centro.x() + alcance * math.cos(angulo),
                        centro.y() + alcance * math.sin(angulo))
        camino.lineTo(punto) if vertice else camino.moveTo(punto)
    camino.closeSubpath()
    return camino


class CoreMatrix(QWidget):
    """Una celda por CPU lógica: barra de uso, frecuencia y temperatura.

    Se pinta entero en un solo widget en vez de crear uno por núcleo: un
    servidor de 128 hilos convertiría eso en 128 widgets a repintar cada
    segundo. Cuando la celda se queda estrecha, la temperatura se cae antes
    que dejar que el texto se recorte.
    """

    GAP = 6

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None,
                 history: bool = True):
        """`history`: room in each cell for its usage curve. Without it the
        cells are lower, for a grid that has to fit beside something."""
        super().__init__(parent)
        self._p = palette
        self._history = history
        self._cores: list[dict] = []
        # El largo que se ve de la barra de uso de cada hilo (`Deslizador`).
        self._usos: list[Deslizador] = []
        # Las curvas de historial ya trazadas, por hilo y recuadro. Solo
        # cambian con cada muestra (`set_cores`); las barras se mueven entre
        # medias, y rehacer dieciséis curvas en cada fotograma de una barra
        # era la mitad de lo que gastaba la página CPU.
        self._curvas: dict[tuple, tuple[QPainterPath, QPainterPath]] = {}
        # La imagen de lo que no se mueve entre muestra y muestra
        # (`_fondo_al_dia`), con la versión de los datos y el tamaño con que se
        # pintó. `_version` cambia con cada `set_cores`.
        self._version = 0
        self._fondo: Optional[tuple] = None
        self._cell_w = theme.METRICS.cell_w
        # La celda crece para dejar sitio al historial: una barra dice cómo
        # está el núcleo ahora, la curva dice si viene de estar cargado. Ese
        # hueco se mide en letra, no en píxeles sueltos, o con el texto grande
        # la gráfica se queda con lo que sobre.
        self._cell_h = theme.METRICS.cell_h + (max(10, theme.METRICS.mono_pt) if history else 0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(120)

    def set_cores(self, cores: Sequence[dict]) -> None:
        changed = len(cores) != len(self._cores)
        self._cores = list(cores)
        self._curvas.clear()
        self._version += 1
        if changed:
            # Uno por hilo, y solo cuando cambia cuántos hay: en cada muestra
            # se reutilizan.
            self._usos = [Deslizador(c.get("usage")) for c in self._cores]
        else:
            a_la_vista = self.isVisible()
            for deslizador, core in zip(self._usos, self._cores):
                if core.get("usage") is not None:
                    deslizador.fijar(core["usage"], animar=a_la_vista)
        if changed:
            self.setFixedHeight(self.sizeHint().height())
        self.update()

    def cell_rect(self, index: int) -> QRectF:
        """Where thread `index`'s cell is, as `_pintar_fondo` lays it out."""
        columns = self._columns()
        cell_width = (self.width() - (columns - 1) * self.GAP) / columns
        col, row = index % columns, index // columns
        return QRectF(col * (cell_width + self.GAP), row * (self._cell_h + self.GAP),
                      cell_width, self._cell_h)

    def tooltip_at(self, point: QPoint) -> Optional[str]:
        """The tooltip of the cell under `point`, if it has one."""
        for index, core in enumerate(self._cores):
            if self.cell_rect(index).contains(QPointF(point)):
                return core.get("tooltip")
        return None

    def event(self, event) -> bool:  # noqa: D102
        if event.type() == QEvent.Type.ToolTip:
            text = self.tooltip_at(event.pos())
            if text:
                QToolTip.showText(event.globalPos(), text, self)
            else:
                QToolTip.hideText()
                event.ignore()
            return True
        return super().event(event)

    def report_lines(self) -> list[str]:
        """What each thread says, for the report: painted by hand, it comes
        from its data, with the same `render` the painting uses."""
        return [f"- {c['name']}: " + " · ".join(
            x for x in (c.get("said") or c.get("detail", ""), render.percent(c.get("usage")))
            if x and x != render.DASH)
            for c in self._cores]

    def advance(self, phase: float) -> bool:
        """Un fotograma; dice si alguna barra sigue moviéndose (`LevelBar.advance`)."""
        if phase >= 1.0:
            moved = [i for i, d in enumerate(self._usos) if d.moviendose()]
            for i in moved:
                self._usos[i].terminar()
        else:
            moved = [i for i, d in enumerate(self._usos) if d.avanzar()]
        self._update_bars(moved)
        return any(d.moviendose() for d in self._usos)

    def _update_bars(self, threads: list[int]) -> None:
        """Repaint the bars of `threads` and nothing else: the rest of their
        cells only changes with a sample, which repaints it all."""
        if not threads:
            return
        key = (self._version, self.width(), self.height(), self.devicePixelRatioF())
        if self._fondo is None or self._fondo[0] != key:
            self.update()
            return
        moved = set(threads)
        for i, track in self._fondo[2]:
            if i in moved:
                # A pixel around it: its rounded ends are antialiased.
                self.update(track.toAlignedRect().adjusted(-1, -1, 1, 1))

    def _columns(self) -> int:
        """Cuántas celdas por fila, repartidas para no dejar un renglón cojo.

        Con lo que cabe a secas, dieciséis hilos salían doce arriba y cuatro
        abajo, y ocho salían seis y dos. Se prueba a quitar columnas —nunca a
        añadir, que no caben— buscando primero un reparto exacto: dieciséis en
        dos filas de ocho se lee de un vistazo como los dos chiplets o los dos
        hilos por núcleo que casi siempre son.

        Se elige el reparto que deje menos huecos en la última fila, y a
        igualdad de huecos el que use más columnas, que es el que aprovecha el
        ancho. Quitar columnas ensancha las celdas, así que hay suelo: no se
        baja del 60 % de lo que cabía.
        """
        import math

        usable = max(self.width(), self._cell_w)
        caben = max(1, int((usable + self.GAP) // (self._cell_w + self.GAP)))
        total = len(self._cores)
        if total <= caben or caben < 3:
            return caben

        suelo = max(2, math.ceil(caben * 0.6))
        return min(
            range(suelo, caben + 1),
            key=lambda c: ((c - total % c) % c, -c),
        )

    def sizeHint(self) -> QSize:  # noqa: N802
        if not self._cores:
            return QSize(self._cell_w, self._cell_h)
        columns = self._columns()
        rows = (len(self._cores) + columns - 1) // columns
        return QSize(self._cell_w, rows * self._cell_h + (rows - 1) * self.GAP)

    def resizeEvent(self, event) -> None:  # noqa: N802
        self.setFixedHeight(self.sizeHint().height())
        super().resizeEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        """Lo fijo, de una imagen; encima, el relleno de cada barra.

        Mientras las barras van hacia su dato (`advance`), cada fotograma
        repintaba las dieciséis celdas enteras —su nombre, su curva, su
        estrella— para mover dieciséis rellenos: con el movimiento fluido era
        un tercio de lo que gastaba la página CPU. Lo que no se mueve se pinta
        una vez por muestra y por tamaño (`_fondo_al_dia`).
        """
        if not self._cores:
            return
        fondo, pistas = self._fondo_al_dia()
        painter = QPainter(self)
        painter.drawPixmap(0, 0, fondo)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        for i, track in pistas:
            usage = self._cores[i].get("usage")
            if usage is None:
                continue
            # El largo se desliza; el color va con el dato.
            largo = self._usos[i].valor() if i < len(self._usos) else usage
            filled = QRectF(track)
            filled.setWidth(max(3.0, track.width() * min(100.0, max(0.0, largo)) / 100.0))
            painter.setBrush(QBrush(self._p.q("accent")))
            painter.drawRoundedRect(filled, 2, 2)
        painter.end()

    def _fondo_al_dia(self) -> tuple[QPixmap, list[tuple[int, QRectF]]]:
        """La imagen de lo que no se mueve entre muestra y muestra, y dónde va
        la barra de cada hilo."""
        escala = self.devicePixelRatioF()
        clave = (self._version, self.width(), self.height(), escala)
        if self._fondo is not None and self._fondo[0] == clave:
            return self._fondo[1], self._fondo[2]
        imagen = QPixmap(max(1, round(self.width() * escala)), max(1, round(self.height() * escala)))
        imagen.setDevicePixelRatio(escala)
        imagen.fill(Qt.GlobalColor.transparent)
        painter = QPainter(imagen)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Cerrado pase lo que pase: un pintor que se queda abierto sobre una
        # imagen que se destruye tumba el proceso más tarde, lejos de aquí
        # (con PySide6 6.11 y Python 3.10, en el CI).
        try:
            pistas = self._pintar_fondo(painter)
        finally:
            painter.end()
        self._fondo = (clave, imagen, pistas)
        return imagen, pistas

    def _pintar_fondo(self, painter: QPainter) -> list[tuple[int, QRectF]]:
        columns = self._columns()
        cell_width = (self.width() - (columns - 1) * self.GAP) / columns
        font = value_font(max(7, theme.METRICS.mono_pt - 1))
        painter.setFont(font)
        metrics = painter.fontMetrics()
        # Todo lo de dentro se mide contra la altura de línea, que es lo único
        # que crece cuando el usuario pide letra grande.
        linea = metrics.height()
        pad_h = max(5.0, linea * 0.45)
        pad_v = max(4.0, linea * 0.35)
        grosor = max(3.0, round(linea * 0.28))
        pistas: list[tuple[int, QRectF]] = []
        clock_width = metrics.horizontalAdvance(render.hz(9.99e9))

        for i, core in enumerate(self._cores):
            col, row = i % columns, i // columns
            cell = QRectF(col * (cell_width + self.GAP), row * (self._cell_h + self.GAP),
                          cell_width, self._cell_h)

            destacado = core.get("starred")
            # Design A (the author's review): no border per cell; each cell
            # is filled by how busy its thread is, a heat map, under its text.
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(self._p.q("surface_alt")))
            painter.drawRoundedRect(cell, 4, 4)
            usage = core.get("usage")
            if usage is not None:
                painter.setBrush(QBrush(self._fill_for(usage)))
                painter.drawRoundedRect(cell, 4, 4)


            inner = cell.adjusted(pad_h, pad_v, -pad_h, -pad_v)
            # La caja del texto la marca la fuente. Estaba fija en 12 px, y
            # con la letra al máximo la línea seguía ocupando doce mientras
            # las letras medían dieciocho: el nombre del núcleo se comía la
            # gráfica por arriba y quedaba un hueco por abajo.
            text_height = min(float(metrics.height()), inner.height() - pad_v * 2)

            # La estrella de los núcleos que el firmware marca como los
            # mejores de la pieza, delante del nombre. En la esquina de la
            # celda no cabe: ahí termina la frecuencia, que está alineada a la
            # derecha, y se pisaban.
            sangria = 0.0
            if destacado:
                radio = max(3.0, text_height * 0.26)
                sangria = radio * 2 + 4
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(self._p.q("accent")))
                painter.drawPath(estrella(
                    QPointF(inner.left() + radio, inner.top() + text_height / 2),
                    radio,
                ))

            name = core["name"]
            detail = core["detail"]
            clock = core.get("detail_short", detail)
            # Si no cabe todo, se sacrifica primero la temperatura y luego el
            # detalle entero, pero nunca se recorta a mitad de una cifra. With
            # room for a whole clock, also behind a thread's «—» at rest: its
            # temperature came and went with it.
            name_width = metrics.horizontalAdvance(name) + 6 + sangria
            missing = max(0, clock_width - metrics.horizontalAdvance(clock))
            if name_width + metrics.horizontalAdvance(detail) + missing > inner.width():
                detail = clock
            if name_width + metrics.horizontalAdvance(detail) > inner.width():
                detail = ""

            # Not in the grey of labels: over a busy cell's fill it read at
            # under 3:1. The name in the dimmer ink, the figures in the ink.
            painter.setPen(self._p.q("ink_dim"))
            painter.drawText(
                QRectF(inner.left() + sangria, inner.top(),
                       name_width - sangria, text_height),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), name,
            )
            if detail:
                room = QRectF(inner.left() + name_width, inner.top(),
                              inner.width() - name_width, text_height)
                flags = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                painter.setPen(self._p.q("ink"))
                if core.get("resting"):
                    # An idle thread's last clock in the labels' grey, with no
                    # fill under it; its temperature is of now.
                    temperature = detail[len(clock):]
                    painter.drawText(room, flags, temperature)
                    room.setRight(room.right() - metrics.horizontalAdvance(temperature))
                    painter.setPen(self._resting_ink())
                    detail = clock
                painter.drawText(room, flags, detail)

            history = (core.get("history") or ()) if self._history else ()
            if len(history) >= 2:
                self._draw_history(painter, QRectF(
                    inner.left(), inner.top() + text_height + 1,
                    inner.width(),
                    max(8.0, inner.height() - text_height - grosor - 3),
                ), history, i)

        # The cell's fill is its use: no bar to slide on top.
        return pistas

    # How far the labels' grey goes towards the dimmer ink for an idle
    # thread's last clock: on the cell's ground the grey alone gives
    # 4.46:1 in the light theme, under the 4.5 small text needs (WCAG 2.1
    # AA); at 15 % it is 4.9 light and 5.5 dark, and still reads as grey.
    RESTING_TOWARDS_INK = 0.15

    def _resting_ink(self) -> QColor:
        grey, ink = self._p.q("muted"), self._p.q("ink_dim")
        t = self.RESTING_TOWARDS_INK
        return QColor.fromRgbF(*(g * (1 - t) + i * t for g, i in (
            (grey.redF(), ink.redF()), (grey.greenF(), ink.greenF()),
            (grey.blueF(), ink.blueF()))))

    def _draw_history(self, painter: QPainter, rect: QRectF, values, hilo: int) -> None:
        """Curva de uso reciente, siempre en escala 0-100 para que las celdas
        se puedan comparar entre sí de un vistazo."""
        clave = (hilo, rect.x(), rect.y(), rect.width(), rect.height())
        if (caminos := self._curvas.get(clave)) is None:
            points = []
            step = rect.width() / (len(values) - 1)
            for i, value in enumerate(values):
                ratio = min(100.0, max(0.0, float(value))) / 100.0
                points.append(QPointF(rect.left() + i * step, rect.bottom() - ratio * rect.height()))
            caminos = (curva_suave(points, cerrar_en=rect.bottom()), curva_suave(points))
            self._curvas[clave] = caminos
        area, line = caminos
        painter.setPen(Qt.PenStyle.NoPen)
        painter.fillPath(area, QBrush(self._p.q("accent", 0.16)))

        painter.setPen(QPen(self._p.q("accent", 0.75), 1.1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(line)

    # How strong the accent fills a cell, idle to full: one tone, more or
    # less of it, as busy is not a warning. At the top the cell's text keeps
    # a contrast of 5:1 or more with every accent, in both themes.
    FILL_IDLE, FILL_FULL = 0.04, 0.30

    def _fill_for(self, usage: float) -> QColor:
        share = min(100.0, max(0.0, usage)) / 100.0
        return self._p.q("accent", self.FILL_IDLE + (self.FILL_FULL - self.FILL_IDLE) * share)
