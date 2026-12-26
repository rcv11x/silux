"""El árbol de sensores: la tabla de la página de Sensores.

Vivía en `widgets.py` y ocupaba ahí ochocientas líneas de las dos mil
quinientas, con dos clases más —`ResizableHeader` y `SparklineDelegate`— que
no usa nadie más y que desde fuera parecían primitivas de uso general. Solo
lo monta `pages/monitor.py`.

`COLUMNS` está declarada en `tools/gen_lang.py`: sus claves se traducen con
`_(c)` sobre una variable, y el extractor no ve eso. Si esta clase se muda
otra vez, esa entrada se muda con ella o la siguiente poda se lleva las seis
cabeceras.
"""

from __future__ import annotations

import math
from typing import Iterable, NamedTuple, Optional

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QHeaderView,
    QMenu,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

from .. import render
from ..i18n import _
from ..model import Snapshot
from ..tracking import HISTORY_LENGTH
from . import theme
from .theme import Palette, ui_font, value_font
from .widgets import CurveImages, Glide, _rango_redondo, from_the_right, glide_offset


def _cifra(texto: str) -> float:
    """La cifra que lleva dentro una celda, para poder ordenar por ella.

    Las celdas traen su unidad pegada —«82.5 °C», «1470 RPM»— y algunas están
    vacías. Lo que no tiene número se va al final ordene como ordene: un
    sensor sin lectura no es ni el más alto ni el más bajo.
    """
    import math

    for trozo in texto.replace(",", ".").split():
        try:
            return float(trozo)
        except ValueError:
            continue
    return -math.inf


# Where each row keeps its recent series, for its curve.
ROL_SERIE = int(Qt.ItemDataRole.UserRole) + 1
# A row whose reading is no measurement (`Sensor.placeholder`): greyed here,
# and said in words where there is no colour (the report).
ROLE_PLACEHOLDER = int(Qt.ItemDataRole.UserRole) + 2
# The end of a row's name that is painted in grey: a pinned sensor's
# " · device", so the sensor is read first. The text keeps it whole, for the
# search and the copy.
ROLE_GREY_TAIL = int(Qt.ItemDataRole.UserRole) + 3
# A thread's clock at rest (`Sensor.at_rest`): the figure is the last one
# measured, greyed here, and the report says it rests instead.
ROLE_RESTING = int(Qt.ItemDataRole.UserRole) + 4
# Which points of its series are that figure held while the thread rested
# (`tracking.Extremes.rested`); none kept for a sensor that never rests.
ROLE_RESTED = int(Qt.ItemDataRole.UserRole) + 5


def without_note(text: str) -> str:
    """A reading without what follows it: «0 MHz (en reposo)» -> «0 MHz»."""
    return text.partition(" (")[0]


class RowDelegate(QStyledItemDelegate):
    """Every cell but the curve's: each row `SensorTree.row_height` tall, and
    a name's grey end (`ROLE_GREY_TAIL`)."""

    def __init__(self, palette: Palette, tree: "SensorTree"):
        super().__init__(tree)
        self._p = palette
        self._tree = tree

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return QSize(super().sizeHint(option, index).width(), self._tree.row_height())

    def initStyleOption(self, option, index) -> None:  # noqa: N802
        super().initStyleOption(option, index)
        # A reading's note («(en reposo)») goes whole or not at all: cut in
        # the middle it would read as part of the figure. The row stays grey,
        # and its tooltip says why.
        if index.column() == 1 and self._text_room(option) < \
                QFontMetrics(option.font).horizontalAdvance(option.text):
            option.text = without_note(option.text)

    def _text_room(self, option) -> int:
        return option.rect.width() - 2 * (theme.RELLENO_DE_CELDA + theme.ITEM_TEXT_MARGIN)

    def paint(self, painter: QPainter, option, index) -> None:
        tail = index.data(ROLE_GREY_TAIL) if index.column() == 0 else None
        if not tail:
            if index.column():
                # Over its own left padding: the figures end at the right,
                # and in a narrow window that room is the name's.
                option.rect.adjust(-theme.RELLENO_DE_CELDA - 2 * theme.ITEM_TEXT_MARGIN, 0, 0, 0)
            super().paint(painter, option, index)
            return
        cell = QStyleOptionViewItem(option)
        self.initStyleOption(cell, index)
        style = self._tree.style()
        box = style.subElementRect(QStyle.SubElement.SE_ItemViewItemText, cell, self._tree)
        text, cell.text = cell.text, ""
        # The icon and the background, without the text.
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, cell, painter, self._tree)

        head = text[:len(text) - len(tail)]
        metrics = QFontMetrics(cell.font)
        flags = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        painter.save()
        painter.setFont(cell.font)
        painter.setPen(index.data(Qt.ItemDataRole.ForegroundRole).color())
        shown = metrics.elidedText(head, Qt.TextElideMode.ElideRight, box.width())
        painter.drawText(box, flags, shown)
        if shown == head:
            rest = box.adjusted(metrics.horizontalAdvance(head), 0, 0, 0)
            painter.setPen(self._p.q("muted"))
            painter.drawText(rest, flags,
                             metrics.elidedText(tail, Qt.TextElideMode.ElideRight, rest.width()))
        painter.restore()


class CurvePlacing(NamedTuple):
    """Where a frame's curves go, relative to their row: the curve's box,
    its image's size and sub-pixel `fraction`, the x it is drawn from
    (`origin`), the x it is placed at, the part of it shown (`source`), how
    far right of its place it still is (`offset`) and its `step`."""

    box: QRectF
    size: tuple
    fraction: float
    origin: int
    x: float
    source: QRectF
    offset: float
    step: float


class SparklineDelegate(QStyledItemDelegate):
    """Each sensor's recent series, in the trend column.

    Qt's call per cell paints nothing: `TrendCurves` paints every row's
    curve in one go over the tree, so a frame of smooth motion is one paint
    and not one call per row. The cell keeps this delegate and not Qt's,
    which would give it the hover background the others take.

    A curve is scaled against its own minimum and maximum, not the sensor's
    since the program started: what matters here is the shape of the last
    minute, and against a far historic peak every series flattens to a line.
    """

    ALTO = 0.62          # fracción de la celda que ocupa la curva
    MARGEN = 12          # aire entre la última cifra y el arranque de la curva
    PLANO = 1e-9
    # How strong the line is where the sensor rested, in the palette's grey:
    # there to be followed, and quieter than any reading.
    RESTED_ALPHA = 0.7
    # Room around the curve in its image: the line's width and the last dot.
    PAD = 3

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._p = palette
        self._phase = 1.0
        # Each row's curve already drawn, by its series, size and position.
        self._layers = CurveImages()

    def start_glide(self) -> None:
        """A sample came: every curve has a new point, which comes in from
        beyond the right edge if they glide (`widgets.glide_offset`)."""
        self._layers.renew()
        self._phase = 0.0 if Glide.on else 1.0

    def forget(self) -> None:
        """Out of sight the images are only memory: the next paint draws them."""
        self._layers.forget()

    def advance(self, phase: float, column_width: float) -> bool:
        """Slide the curves to `phase`; whether that changes what is seen."""
        step = self._step(self._box_width(column_width))
        before = glide_offset(self._phase, step)
        self._phase = max(0.0, min(1.0, phase))
        return glide_offset(self._phase, step) != before

    def gliding(self) -> bool:
        return self._phase < 1.0

    def _box_width(self, cell_width: float) -> float:
        # Up to the cell's last pixel, as a chart reaches its right edge.
        return max(1.0, cell_width - self.MARGEN - 1)

    @staticmethod
    def _step(box_width: float) -> float:
        """How far apart two points are: by the history's length, also while
        it fills (`widgets.from_the_right`)."""
        return from_the_right(0.0, box_width, HISTORY_LENGTH, HISTORY_LENGTH)[1]

    def paint(self, painter: QPainter, option, index) -> None:
        return

    def placing(self, cell: QRect, scale: float) -> CurvePlacing:
        """Where this frame's curves go in a trend cell like `cell`: the
        same for every row, so it is worked out once per paint."""
        # The room on the left keeps the curve off the figure of the column
        # before, which ends flush against its right edge: without it the
        # line starts at the last digit and seems to come out of it.
        height = cell.height()
        curve_height = height * self.ALTO
        box = QRectF(cell.left() + self.MARGEN, height / 2 - curve_height / 2,
                     self._box_width(cell.width()), curve_height)
        step = self._step(box.width())
        whole, fraction = glide_offset(self._phase, step)
        # A step of room on the left: what comes in from there as it glides.
        origin = math.floor(box.left()) - self.PAD - math.ceil(step)
        width = math.ceil(box.width()) + 2 * self.PAD + 1 + math.ceil(step)
        size = (width, height, scale)
        # Only the part inside the cell, from the box's left edge: what slides
        # past it doesn't reach the figures, and the new point comes in from
        # beyond the right. Whole pixels only: an image placed between two
        # would be resampled.
        placed = origin + whole
        left = max(0.0, box.left() - 1 - placed)
        right = min(float(width), cell.left() + cell.width() - placed)
        source = QRectF(left * scale, 0, (right - left) * scale, round(height * scale))
        return CurvePlacing(box, size, fraction, origin, placed + left, source,
                            whole + fraction, step)

    def paint_row(self, painter: QPainter, top: int, series: tuple,
                  placing: CurvePlacing, rested: tuple = ()) -> None:
        """The curve of the row that starts at `top`, and the dot where it
        ends on the right edge. `rested`, point by point, those that hold the
        last value measured (`ROLE_RESTED`), or none."""
        def draw(image_painter: QPainter) -> None:
            image_painter.translate(-placing.origin + placing.fraction, 0)
            self._draw_curve(image_painter, series, placing.box, rested)

        # Drawn relative to its row, so an image is the same wherever the row
        # is, and two rows with the same series share it.
        image = self._layers.image((series, rested, placing.size, placing.fraction),
                                   placing.size, draw)
        painter.drawPixmap(QPointF(placing.x, top), image, placing.source)
        self._draw_end(painter, top, series, placing, bool(rested) and rested[-1])

    def _draw_end(self, painter: QPainter, top: int, series: tuple,
                  placing: CurvePlacing, resting: bool = False) -> None:
        """The dot where the line ends: with a hundred rows alike, it is what
        lets the eye follow a row without slipping to the next. On the
        newest reading at rest; while that one comes in from beyond the edge,
        where the line crosses it. As grey as the line if the sensor rests."""
        coming = placing.offset / placing.step
        value = series[-1] - (series[-1] - series[-2]) * coming
        low, high = self._heights(series)
        box = placing.box
        if high - low < self.PLANO:
            height = box.center().y()
        else:
            height = box.bottom() - (value - low) / (high - low) * box.height()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(self._p.q("muted", self.RESTED_ALPHA) if resting
                                else self._p.q("accent")))
        painter.drawEllipse(QPointF(box.right(), top + height), 1.8, 1.8)

    @classmethod
    def _heights(cls, series: tuple) -> tuple[float, float]:
        """The two ends of a curve's scale: its own minimum and maximum, on
        round values. Fitted to the last decimal, the whole curve moved each
        time one of them came or went."""
        low, high = min(series), max(series)
        return (low, high) if high - low < cls.PLANO else _rango_redondo(low, high)

    def _draw_curve(self, painter: QPainter, series: tuple, box: QRectF,
                    rested: tuple = ()) -> None:
        """One line from end to end, grey where the sensor rested: flat
        there, on the last value measured."""
        low, high = self._heights(series)
        span = high - low
        start, step = from_the_right(box.left(), box.width(), HISTORY_LENGTH, len(series))
        if span < self.PLANO:
            # A sensor standing still is a line through the middle, not an
            # empty series: "it hasn't moved for a minute" is news too.
            points = [QPointF(start + n * step, box.center().y())
                      for n in range(len(series))]
        else:
            points = [
                QPointF(start + n * step,
                        box.bottom() - (value - low) / span * box.height())
                for n, value in enumerate(series)
            ]

        # A stretch is what its right end is: the one that wakes the thread
        # up already goes to a reading.
        measured, held, before = QPainterPath(), QPainterPath(), None
        for n in range(1, len(points)):
            path = held if rested and rested[n] else measured
            if path is not before:
                path.moveTo(points[n - 1])
                before = path
            path.lineTo(points[n])

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for path, colour in ((held, self._p.q("muted", self.RESTED_ALPHA)),
                             (measured, self._p.q("accent", 0.85))):
            if not path.isEmpty():
                painter.setPen(QPen(colour, 1.4))
                painter.drawPath(path)
        painter.restore()


class TrendCurves(QWidget):
    """Every row's curve, painted in one go on top of the tree's rows.

    It lies over the viewport, a sibling above it and not its child, so
    scrolling doesn't carry it along; the mouse goes through it. Whatever
    repaints the rows repaints it there too, and a frame of smooth motion
    updates only the trend column.
    """

    def __init__(self, tree: "SensorTree", curves: SparklineDelegate):
        super().__init__(tree)
        self._tree = tree
        self._curves = curves
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        tree.viewport().installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if event.type() in (event.Type.Resize, event.Type.Move):
            self.setGeometry(watched.geometry())
        return False

    def paintEvent(self, event) -> None:  # noqa: N802
        tree, column = self._tree, self._tree.TREND_COLUMN
        area = event.rect()
        index = tree.indexAt(QPoint(tree.columnViewportPosition(column), area.top()))
        if not index.isValid():
            return
        # The column's own place: a device's row is one cell from end to end,
        # and with one at the top every curve was drawn across the names.
        cell = tree.visualRect(index.siblingAtColumn(column))
        cell.setLeft(tree.columnViewportPosition(column))
        cell.setWidth(tree.columnWidth(column))
        placing = self._curves.placing(cell, self.devicePixelRatioF())
        # Every row is as tall as the first (`setUniformRowHeights`).
        top, height = cell.top(), cell.height()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        try:
            while index.isValid() and top <= area.bottom():
                trend = index.siblingAtColumn(column)
                series = trend.data(ROL_SERIE)
                if series and len(series) >= 2:
                    self._curves.paint_row(painter, top, series, placing,
                                           trend.data(ROLE_RESTED) or ())
                index = tree.indexBelow(index)
                top += height
        finally:
            painter.end()


class ResizableHeader(QHeaderView):
    """A header that shows where a column can be dragged: a thin line the
    header's whole height between two columns that can, barely there at
    rest, and in the accent under the pointer, with Qt's resize cursor.

    A short mark in the middle of the header read as a stray tick, the one
    after the names far from any figure."""

    GRAB_MARGIN = 4

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self._p = palette
        self._hovered = -1
        self.setMouseTracking(True)

    def paintSection(self, painter: QPainter, rect, index: int) -> None:  # noqa: N802
        super().paintSection(painter, rect, index)

        # La última columna es el hueco que absorbe el sobrante: su borde
        # izquierdo ya lo dibuja la anterior, y por la derecha no hay nada.
        if index >= self.count() - 1:
            return
        if self.sectionResizeMode(index) != QHeaderView.ResizeMode.Interactive:
            return

        active = index == self._hovered
        painter.save()
        # Qt 6.9's own section painting leaves an empty clip on: without
        # this the lines drew nowhere (6.12 doesn't).
        painter.setClipRect(rect)
        # Above the header's bottom border, which runs under every column.
        bottom = rect.bottom() - 1
        if active:
            painter.setPen(QPen(self._p.q("accent"), 1))
            for x in (rect.right() - 1, rect.right()):
                painter.drawLine(x, rect.top(), x, bottom)
        else:
            painter.setPen(QPen(self._p.q("line"), 1))
            painter.drawLine(rect.right(), rect.top(), rect.right(), bottom)
        painter.restore()

    def _divider_at(self, x: int) -> int:
        for index in range(self.count() - 1):
            edge = self.sectionViewportPosition(index) + self.sectionSize(index)
            if abs(x - edge) <= self.GRAB_MARGIN:
                return index
        return -1

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        hovered = self._divider_at(int(event.position().x()))
        if hovered != self._hovered:
            self._hovered = hovered
            self.viewport().update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        if self._hovered != -1:
            self._hovered = -1
            self.viewport().update()
        super().leaveEvent(event)


class SensorTree(QTreeWidget):
    """El árbol de sensores, al estilo de HWMonitor y HWiNFO.

    Aparato → categoría → sensor, con las columnas Actual, Mín, Máx y Media.
    Se usa un QTreeWidget de verdad y no un dibujo propio porque aquí sí
    compensa: plegar ramas, recorrer con el teclado, seleccionar y copiar
    vienen de serie, y son justo las cosas que la gente hace con una lista
    larga de sensores.

    El árbol se construye una vez y luego solo se cambian textos. Reconstruirlo
    en cada muestreo perdería el estado de las ramas plegadas y la selección,
    que es exactamente lo que uno acaba de ajustar antes de mirar.
    """

    # La última columna está vacía a propósito: absorbe el ancho sobrante.
    # Sin ella, la columna de nombres se estiraba hasta llenar la ventana y en
    # pantalla completa dejaba las cifras a un palmo de distancia del nombre,
    # que es justo lo que uno quiere comparar de un vistazo.
    # Claves, no texto: se traducen al montar la cabecera. Como constantes de
    # clase se evaluarían al importar, cuando todavía no se sabe el idioma.
    COLUMNS = ("sensors.col.name", "sensors.col.current", "sensors.col.min",
               "sensors.col.max", "sensors.col.avg", "sensors.col.trend", "")
    VALUE_COLUMNS = 4
    # What a screen reader says besides the figure.
    ACCESSIBLE_DESCRIPTION = Qt.ItemDataRole.AccessibleDescriptionRole
    # Dónde va la curva. Las cuatro de cifras son las que hay entre el nombre
    # y esta.
    TREND_COLUMN = 5

    columnsResized = Signal(tuple)
    branchesChanged = Signal(tuple, tuple)
    # The sensors pinned on top changed: their keys, in their order.
    pinnedChanged = Signal(tuple)
    # Whether the window has room for the curves changed.
    curvesFit = Signal(bool)

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._p = palette
        self._rows: dict[str, QTreeWidgetItem] = {}
        # The sensors pinned on top, and their rows in that branch.
        self._pinned: tuple[str, ...] = ()
        self._pinned_rows: dict[str, QTreeWidgetItem] = {}
        self.pinned_branch: Optional[QTreeWidgetItem] = None
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._row_menu)
        # The name each device branch is painted with, by its raw key.
        self._nombres: dict[str, str] = {}
        self._structure: tuple = ()

        self.setColumnCount(len(self.COLUMNS))
        self.setHeaderLabels([_(c) if c else "" for c in self.COLUMNS])
        # La cabecera se alinea como los datos que hay debajo: el nombre a la
        # izquierda y las cifras a la derecha. Centrada (que es lo que hace Qt
        # por omisión) no cuadra con ninguna de las dos columnas.
        header_item = self.headerItem()
        header_item.setTextAlignment(0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        for column in range(1, len(self.COLUMNS)):
            # La de la curva se alinea con la curva, que arranca por la
            # izquierda; las de cifras con sus cifras, que terminan a la derecha.
            lado = (Qt.AlignmentFlag.AlignLeft if column == self.TREND_COLUMN
                    else Qt.AlignmentFlag.AlignRight)
            header_item.setTextAlignment(column, lado | Qt.AlignmentFlag.AlignVCenter)
        # For its own rules in the style sheet: the header, and no hover per
        # cell (`drawRow` paints it across the row).
        self.setObjectName("SensorTree")
        # No zebra: a device is a band across the table (`drawRow`), and the
        # rows of its sensors are read by their height and their figures.
        self.setAlternatingRowColors(False)
        self.setRootIsDecorated(True)
        self.setUniformRowHeights(True)
        # Sin selección: esto es una tabla de lectura, no una lista de la que
        # se elige algo. Un clic dejaba la fila marcada en azul hasta que se
        # pulsaba otra, y esa marca no significa nada. El resaltado al pasar
        # el cursor sí se queda, que ese ayuda a seguir el renglón.
        self.setSelectionMode(QTreeWidget.SelectionMode.NoSelection)
        self.setSelectionBehavior(QTreeWidget.SelectionBehavior.SelectRows)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setEditTriggers(QTreeWidget.EditTrigger.NoEditTriggers)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        # En una ventana estrecha (o en densidad amplia) las columnas suman
        # más que el ancho disponible. Antes se recortaba la última en
        # silencio; ahora el árbol se desplaza dentro de su tarjeta, que es lo
        # que se espera de una tabla ancha.
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollMode(QTreeWidget.ScrollMode.ScrollPerPixel)

        self.setItemDelegate(RowDelegate(palette, self))
        self._sparkline = SparklineDelegate(palette, self)
        self.setItemDelegateForColumn(self.TREND_COLUMN, self._sparkline)
        self._trend_curves = TrendCurves(self, self._sparkline)

        self.setHeader(ResizableHeader(palette, self))
        header = self.header()
        # Todas las columnas visibles se arrastran. Antes las de cifras se
        # ajustaban solas al contenido y no se dejaban tocar, que es justo lo
        # que uno quiere hacer cuando le parecen apretadas.
        for column in range(len(self.COLUMNS) - 1):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
        # The curve takes what's left, up to the edge: it isn't dragged.
        header.setSectionResizeMode(self.TREND_COLUMN, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(len(self.COLUMNS) - 1, QHeaderView.ResizeMode.Stretch)
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(40)
        header.setSectionsMovable(False)
        header.setToolTip(
            _("sensors.header.tip")
        )
        header.setSectionsClickable(True)
        header.sectionClicked.connect(self._ordenar_por)
        header.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        header.customContextMenuRequested.connect(self._header_menu)
        header.sectionResized.connect(self._on_section_resized)
        self._preferred_widths: tuple[int, ...] = ()
        self._applying_widths = False
        # What the name and each figure ask for, the widest figure of each
        # column, and how wide the tree was when a column was last dragged,
        # with the widths it left.
        self._wished: list[int] = []
        self._figure_widths = [0] * self.VALUE_COLUMNS
        # The longest the rows usually say, and the longest they rarely do,
        # each by column: readings, and minimums, maximums and means
        # (`rebuild`).
        self._usual = self._rare = (frozenset(), frozenset())
        self._dragged: Optional[tuple[int, list[int]]] = None
        self._curves_on = True
        self.curves_fit = True
        self._filtro = ""
        # `None` = no hay nada guardado todavía, que no es lo mismo que «no
        # había ninguna plegada»: en el primer caso se abren todas.
        # Lo que el usuario cerró y abrió a mano. Lo demás sigue la regla.
        self._cerradas_a_mano: set = set()
        self._abiertas_a_mano: set = set()
        # Cómo nace cada rama según la regla, para saber qué es una elección.
        self._abierta_por_regla: dict[str, bool] = {}
        # Mientras el árbol abre y cierra ramas por su cuenta (al montarse, al
        # filtrar), eso no es una elección de nadie y no se apunta.
        self._por_programa = False
        self.itemExpanded.connect(lambda item: self._movida(item, True))
        self.itemCollapsed.connect(lambda item: self._movida(item, False))
        # (columna, ascendente) o None mientras se respete el orden natural.
        self._orden: Optional[tuple[int, bool]] = None
        # Cómo estaba cada categoría al montarse, para poder volver.
        self._orden_natural: dict[int, tuple[str, ...]] = {}

        # The names and the reading in the text's size; the figures that
        # aren't the reading lighter, so the reading is what is read first.
        self._label_font = ui_font(theme.METRICS.base_pt)
        self._value_font = value_font(theme.METRICS.base_pt)
        self._quiet_value_font = value_font(theme.METRICS.base_pt)
        self._quiet_value_font.setWeight(QFont.Weight.Normal)
        self._branch_font = ui_font(theme.METRICS.base_pt, QFont.Weight.DemiBold)
        self._category_font = ui_font(theme.METRICS.small_pt, QFont.Weight.DemiBold)
        self._icons: dict[str, QIcon] = {}
        self.setIconSize(QSize(13, 13))
        # El sangrado por omisión de Qt son 20 px por nivel: con tres niveles
        # se come cien píxeles de la columna que menos sobra.
        self.setIndentation(14)

    def _icon(self, kind: str) -> QIcon:
        if kind not in self._icons:
            self._icons[kind] = QIcon(theme.sensor_icon(kind, self._p))
        return self._icons[kind]

    def row_height(self) -> int:
        """Every row's height: some lines of its text, by density, so it
        grows with the font chosen."""
        return round(QFontMetrics(self._label_font).height() * theme.METRICS.row_lines)

    def drawRow(self, painter: QPainter, option, index) -> None:  # noqa: N802
        """A device as a band across the table, and the row under the
        cursor marked whole, the curve's column too."""
        row = QRectF(0, option.rect.top(), self.viewport().width(), option.rect.height())
        colour = None
        if not index.parent().isValid():
            colour = self._p.q("surface_alt")
        elif index.row() == self._hovered_row(index):
            colour = self._p.q("accent_wash")
        if colour is not None:
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(colour)
            radius = theme.METRICS.grid_vspace + 1
            painter.drawRoundedRect(row.adjusted(1, 1, -1, -1), radius, radius)
            painter.restore()
        super().drawRow(painter, option, index)

    def _hovered_row(self, index) -> int:
        """The row under the cursor if it is one of `index`'s siblings (a
        sensor or a kind), or -1."""
        under = self.indexAt(self.viewport().mapFromGlobal(QCursor.pos()))
        if not self.viewport().underMouse() or not under.isValid() \
                or under.parent() != index.parent():
            return -1
        return under.row()

    def set_curves_shown(self, shown: bool) -> None:
        """Show or hide every row's curve. Hidden, none is drawn, and their
        points are still kept for when they come back. Shown, they are drawn
        where they fit (`curves_fit`)."""
        self._curves_on = shown
        self.setColumnHidden(self.TREND_COLUMN, not shown)
        self._trend_curves.setVisible(shown)
        if not shown:
            self._sparkline.forget()
        self._repartir_sobrante()

    # -- construcción -------------------------------------------------------

    def set_column_widths(self, widths) -> None:
        """Aplica anchos guardados. Una tupla vacía = calcularlos del contenido."""
        self._preferred_widths = tuple(widths or ())
        if self._preferred_widths:
            self._apply_widths(self._preferred_widths)

    def column_widths(self) -> tuple[int, ...]:
        return tuple(self.columnWidth(c) for c in range(len(self.COLUMNS) - 1))

    def reset_column_widths(self) -> None:
        self._preferred_widths = ()
        self._dragged = None
        self._autosize_columns()
        self.columnsResized.emit(())

    NAME_FLOOR = 150
    # In a window too narrow for every column (`_repartir_sobrante`): the
    # least the name keeps, and the room between two figures. Each figure is
    # painted over its cell's left padding (`RowDelegate`), so that room is
    # between the figures and not also inside each cell.
    NAME_CHARACTERS = 6
    TIGHT_GAP = 12
    # The icon and the padding around a name, its indentation aside.
    NAME_EXTRAS = 46

    # Lo que se deja entre una columna de cifras y la siguiente. Va aparte del
    # respiro general porque estas columnas no tienen nada que las separe: el
    # texto de todas termina en el mismo sitio, pegado al borde derecho, y sin
    # este hueco la marca de arrastre de la cabecera cae encima del número.
    # Se suma al de la densidad elegida en vez de sustituirlo, que quien pide
    # compacta lo pide también aquí.
    RESPIRO_EXTRA = 18

    # Lo que se le da a la curva. Es ancho fijo y no medido porque no hay
    # texto que medir: es el tramo de tiempo que se quiere ver de un vistazo.
    TREND_WIDTH = 120
    # Cuando sobra sitio, la curva se lo queda todo: en una pantalla de 2560
    # el hueco de la derecha era de más de mil píxeles vacíos, y una curva
    # más ancha son más muestras distinguibles. Tuvo un tope de 460 px y a
    # esa anchura de ventana seguía quedando media tarjeta en blanco. Solo se
    # reparte lo que sobra: las columnas de cifras no se tocan, que es lo que
    # las mantiene pegadas al nombre. Detrás queda este margen.
    TREND_MARGIN = 12

    @property
    def RESPIRO_CIFRAS(self) -> int:  # noqa: N802
        return theme.METRICS.grid_hspace + self.RESPIRO_EXTRA

    def _apply_widths(self, widths) -> None:
        """Aplica anchos con un suelo en la columna de nombres.

        Sin él, unos anchos guardados con otra densidad (o un arrastre
        demasiado entusiasta) dejan la columna tan estrecha que el sangrado y
        el icono se la comen entera y las etiquetas desaparecen.

        El suelo de la primera cuenta además lo que de verdad hay escrito: unos
        anchos guardados cuando la tabla vivía en media pantalla dejaban
        «Intercam…» y «Temperat…» al mudarla a una pantalla entera. Se respeta
        lo que el usuario haya arrastrado, pero nunca por debajo de lo legible.

        Las de cifras tienen el mismo suelo por el mismo motivo, con el
        respiro incluido: cuatro columnas de números alineados a la derecha y
        en monoespaciada, sin hueco entre ellas, se leen como un número largo.
        """
        medidos = self._measure_columns() if self.topLevelItemCount() else []
        # Unos anchos guardados antes de que existiera una columna vienen
        # cortos. Las que falten se calculan en vez de quedarse con lo que Qt
        # tuviera puesto, que es cero hasta que alguien mide.
        anchos = list(widths)
        while len(anchos) < len(self.COLUMNS) - 1:
            columna = len(anchos)
            anchos.append(self.TREND_WIDTH if columna == self.TREND_COLUMN
                          else self.header().minimumSectionSize())

        self._applying_widths = True
        try:
            for column, width in enumerate(anchos):
                if column >= len(self.COLUMNS) - 1:
                    break
                if column == 0:
                    natural = medidos[0] + self.NAME_EXTRAS if medidos else 0
                    floor = min(max(self.NAME_FLOOR, natural), 460)
                elif column == self.TREND_COLUMN:
                    floor = 60
                elif medidos:
                    floor = min(medidos[column] + self.RESPIRO_CIFRAS, 220)
                else:
                    floor = self.header().minimumSectionSize()
                self.setColumnWidth(column, max(floor, int(width)))
        finally:
            self._applying_widths = False
        self._wished = [self.columnWidth(c) for c in range(self.TREND_COLUMN)]
        # The curve's saved width is of the window it was saved in: it takes
        # what the others leave in this one.
        self._repartir_sobrante()

    def _autosize_columns(self) -> None:
        """Ancho natural de cada columna más un respiro que sigue a la densidad.

        El contenido a secas queda incómodo de leer: las cifras se pegan unas
        a otras. El margen sale de las métricas para que la densidad amplia
        respire de verdad y la compacta apriete.
        """
        if self._preferred_widths:
            self._apply_widths(self._preferred_widths)
            return

        breathing = theme.METRICS.grid_hspace
        widest = self._measure_columns()

        self._applying_widths = True
        try:
            # La primera lleva icono y sangrado, así que necesita más margen.
            self.setColumnWidth(
                0, max(self.NAME_FLOOR, min(widest[0] + breathing + self.NAME_EXTRAS, 460))
            )
            for column in range(1, 1 + self.VALUE_COLUMNS):
                self.setColumnWidth(
                    column,
                    max(52, min(widest[column] + self.RESPIRO_CIFRAS, 220)),
                )
            self.setColumnWidth(self.TREND_COLUMN, self.TREND_WIDTH)
        finally:
            self._applying_widths = False
        self._wished = [self.columnWidth(c) for c in range(self.TREND_COLUMN)]
        self._repartir_sobrante()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._repartir_sobrante()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._repartir_sobrante()

    def _name_least(self) -> int:
        """The least a name can be told by: its icon, its indentation and
        `NAME_CHARACTERS` of the letter it has."""
        return (2 * self.indentation() + self.NAME_EXTRAS + self.NAME_CHARACTERS
                * QFontMetrics(self._label_font).averageCharWidth())

    def _repartir_sobrante(self) -> None:
        """Fit the columns in the room there is, each as wide as it asks
        (`_wished`) while they all fit, the curve up to the edge.

        In a window too narrow for that, so that no figure is left out of
        sight: the name gives way first, down to `NAME_FLOOR`; then the
        curve goes; then the figures stand closer, `TIGHT_GAP` apart. A name
        is never cut to where it can't be told (`_name_least`): with a large
        letter in a small window the side bar comes back instead. Widths
        dragged stay as they were left while the window keeps its size.
        """
        if self._applying_widths or not self.isVisible() or not self._wished:
            return
        room = self.viewport().width()
        tight = [width + self.TIGHT_GAP for width in self._figure_widths]
        dragged = self._dragged is not None and self._dragged[0] == room
        name, *figures = self._dragged[1] if dragged else self._wished
        if dragged:
            figures = [max(width, least) for width, least in zip(figures, tight)]
        left = room - sum(figures) - self.TREND_WIDTH - self.TREND_MARGIN
        least_name = min(name, self._name_least())
        curves = left >= (name if dragged else min(name, max(self.NAME_FLOOR, least_name)))
        if curves and self._curves_on:
            name = min(name, left)
        elif not dragged and name + sum(figures) > room:
            spare = max(0, room - name - sum(tight)) // len(tight)
            figures = [min(width, least + spare) for width, least in zip(figures, tight)]
            name = max(least_name, min(name, room - sum(figures)))
        shown = curves and self._curves_on
        self._applying_widths = True
        try:
            for column, width in enumerate((name, *figures)):
                self.setColumnWidth(column, width)
            if shown == self.isColumnHidden(self.TREND_COLUMN):
                self.setColumnHidden(self.TREND_COLUMN, not shown)
                self._trend_curves.setVisible(shown)
                if not shown:
                    self._sparkline.forget()
            over = room - name - sum(figures)
            if shown:
                self.setColumnWidth(self.TREND_COLUMN, over - self.TREND_MARGIN)
                over = self.TREND_MARGIN
            # Narrower than a column can be, the empty one at the end would
            # bring the side bar out.
            self.setColumnHidden(len(self.COLUMNS) - 1,
                                 over < self.header().minimumSectionSize())
        finally:
            self._applying_widths = False
        if curves != self.curves_fit:
            self.curves_fit = curves
            self.curvesFit.emit(curves)

    def _measure_columns(self) -> list[int]:
        """Mide el texto más ancho de cada columna, cabecera incluida.

        `sizeHintForColumn` no vale aquí: en un árbol solo tiene en cuenta los
        elementos de primer nivel, y los nuestros son los aparatos, que tienen
        vacías todas las columnas de cifras. Medir a mano da anchos reales.
        """
        label_metrics = QFontMetrics(self._label_font)
        value_metrics = QFontMetrics(self._value_font)
        # As the style sheet paints the header: the widget's own font says the
        # desktop's size, and with a wide letter «Average» was cut.
        header_metrics = QFontMetrics(theme.ui_font(theme.METRICS.base_pt, QFont.Weight.Medium))
        around = 2 * theme.RELLENO_DE_CELDA + theme.ITEM_TEXT_MARGIN + 1

        widest = [header_metrics.horizontalAdvance(_(name) if name else "") + around
                  for name in self.COLUMNS]
        # In a narrow window each gets `TIGHT_GAP` more, which a title has in
        # its own margins.
        figures = [width - self.TIGHT_GAP for width in widest[1:1 + self.VALUE_COLUMNS]]

        stack = [self.topLevelItem(i) for i in range(self.topLevelItemCount())]
        while stack:
            item = stack.pop()
            depth = 0
            walker = item
            while (walker := walker.parent()) is not None:
                depth += 1
            # Without a pinned sensor's grey « · device»: it is cut when it
            # doesn't fit, and measured it took the curve's room.
            name = item.text(0)
            tail = item.data(0, ROLE_GREY_TAIL)
            if tail:
                name = name[:len(name) - len(tail)]
            widest[0] = max(
                widest[0],
                label_metrics.horizontalAdvance(name) + depth * self.indentation(),
            )
            for column in range(1, len(self.COLUMNS) - 1):
                text = item.text(column)
                if text:
                    widest[column] = max(widest[column],
                                         value_metrics.horizontalAdvance(text))
                    if column <= self.VALUE_COLUMNS:
                        figures[column - 1] = max(
                            figures[column - 1],
                            value_metrics.horizontalAdvance(without_note(text)))
            stack.extend(item.child(i) for i in range(item.childCount()))
        # And what they usually come to say: a column measured on what it says
        # now moved with the first longer figure.
        for column in range(1, 1 + self.VALUE_COLUMNS):
            for text in self._usual[column > 1]:
                widest[column] = max(widest[column], value_metrics.horizontalAdvance(text))
                figures[column - 1] = max(figures[column - 1], value_metrics.horizontalAdvance(
                    without_note(text)))
            # What they rarely do (a fast download) only has to fit, without
            # the usual air between two figures.
            rare = max(map(value_metrics.horizontalAdvance, self._rare[column > 1]), default=0)
            widest[column] = max(widest[column], rare + self.TIGHT_GAP - self.RESPIRO_CIFRAS)
            # In a narrow window too: there is no air there to take it from.
            figures[column - 1] = max(figures[column - 1], rare)
        self._figure_widths = figures
        return widest

    def _on_section_resized(self, index: int, _old: int, _new: int) -> None:
        """Se apunta el ancho solo cuando lo ha movido una persona.

        La última columna es la que absorbe el sobrante, así que Qt la estira
        sola cada vez que cambia el tamaño de la ventana. Eso llegaba aquí
        igual que un arrastre y dejaba los anchos guardados como si alguien
        los hubiera puesto a mano: bastaba con maximizar la ventana una vez
        para que el árbol dejara de ajustarse solo nunca más.
        """
        if (self._applying_widths or not self.isVisible()
                or index >= self.TREND_COLUMN):
            return
        # What is kept is the one dragged: a narrow window may have the others
        # squeezed, and they would stay so in a large one.
        shown = self.column_widths()
        self._wished = [shown[column] if column == index or column >= len(self._wished)
                        else self._wished[column] for column in range(self.TREND_COLUMN)]
        self._preferred_widths = (*self._wished, shown[self.TREND_COLUMN])
        self._dragged = (self.viewport().width(), list(shown[:self.TREND_COLUMN]))
        self.columnsResized.emit(self._preferred_widths)

    # -- ordenar ------------------------------------------------------------

    def _ordenar_por(self, columna: int) -> None:
        """Ordena las hojas de cada rama por una columna, o vuelve al orden
        natural si ya estaba ordenado por ella.

        Se ordena **dentro de cada aparato** y no la lista entera: sacar la
        temperatura de un disco de debajo de su disco para ponerla entre las
        de la placa deja de decir de quién es cada cosa, que es justo lo que
        hace legible un árbol de noventa y nueve sensores.

        La columna del nombre vuelve al orden de siempre, que ya es el suyo.
        """
        if columna >= 1 + self.VALUE_COLUMNS:
            return
        # Tres estados y no dos: de mayor a menor es lo que se quiere casi
        # siempre («cuál está más caliente»), pero hay que poder volver al
        # orden por aparato, que es el que dice de quién es cada sensor.
        if columna == 0:
            self._orden = None
        elif self._orden is None or self._orden[0] != columna:
            self._orden = (columna, False)          # de mayor a menor
        elif self._orden[1] is False:
            self._orden = (columna, True)           # de menor a mayor
        else:
            self._orden = None                      # como estaba
        self._aplicar_orden()

    def _aplicar_orden(self) -> None:
        from PySide6.QtCore import Qt as _Qt

        cabecera = self.header()
        if self._orden is None:
            cabecera.setSortIndicatorShown(False)
            for _descarte, categoria, hojas in self._recorrer():
                # El orden natural es el que tenía al montarse, no el que
                # tenga ahora: reinsertar lo que ya está ordenado lo deja
                # exactamente igual.
                natural = self._orden_natural.get(id(categoria))
                if not natural:
                    continue
                for hoja in hojas:
                    categoria.removeChild(hoja)
                for clave in natural:
                    if (hoja := self._rows.get(clave)) is not None:
                        categoria.addChild(hoja)
            return

        columna, ascendente = self._orden
        cabecera.setSortIndicatorShown(True)
        cabecera.setSortIndicator(
            columna, _Qt.SortOrder.AscendingOrder if ascendente
            else _Qt.SortOrder.DescendingOrder)

        for aparato, categoria, hojas in self._recorrer():
            # A clock at rest has no reading now: with those that have none.
            ordenadas = sorted(
                hojas, key=lambda h: (-math.inf if columna == 1 and h.data(1, ROLE_RESTING)
                                      else _cifra(h.text(columna))),
                reverse=not ascendente)
            for hoja in hojas:
                categoria.removeChild(hoja)
            for hoja in ordenadas:
                categoria.addChild(hoja)

    def _recorrer(self):
        """Cada categoría con sus hojas, tal y como están montadas ahora."""
        for i in range(self.topLevelItemCount()):
            aparato = self.topLevelItem(i)
            for j in range(aparato.childCount()):
                categoria = aparato.child(j)
                hojas = [categoria.child(k) for k in range(categoria.childCount())]
                yield aparato, categoria, hojas

    def _header_menu(self, position) -> None:
        menu = QMenu(self)
        action = menu.addAction(_("sensors.header.reset"))
        action.triggered.connect(self.reset_column_widths)
        menu.exec(self.header().mapToGlobal(position))

    # Con qué nombre se aparta, dentro de una categoría, lo que no hace nada.
    APARTADOS = {"cat.fan": "sensors.fans.stopped",
                 "cat.temperature": "sensors.temps.fixed"}
    # The categories that, with all of them set apart, take that name.
    RENAMED_WHOLE = frozenset({"cat.temperature"})

    def rebuild(self, tree: dict, inactivos=frozenset(),
                usual: Iterable[tuple[str, str]] = (),
                rare: Iterable[tuple[str, str]] = ()) -> None:
        """Rehace la estructura. Solo se llama cuando cambia qué hay, no
        cuánto vale.

        `usual` and `rare`: the longest each sensor can say, its reading and
        its other figures (`render.sensor_widest`), whose room is kept from
        the start; `rare`, of those that seldom get there.

        `inactivos` son las claves de los sensores que ahora mismo no miden
        nada que mirar: un ventilador a 0 RPM, una interfaz de red por la que
        no pasa tráfico. No se esconden, se pliegan: una rama que solo tiene
        de esos nace cerrada, y los de una categoría que también tiene de los
        otros se apartan en una rama propia, cerrada y con su cuenta. En una
        placa con cinco conectores y dos ventiladores, tres renglones a cero
        iban delante de las tensiones; con seis puentes de Docker, la página
        acababa en veinticuatro renglones de ceros.
        """
        self._usual, self._rare = (
            (frozenset(reading for reading, _figure in said),
             frozenset(figure for _reading, figure in said))
            for said in (list(usual), list(rare)))
        self._por_programa = True
        self._abierta_por_regla.clear()
        self.clear()
        self._rows.clear()
        self._pinned_rows.clear()
        self.pinned_branch = None
        self._nombres.clear()
        self._orden_natural.clear()
        self._build_pinned(tree)

        partido: dict = {}
        for device, categories in tree.items():
            partido[device] = {}
            for category, sensors in categories.items():
                quietos = [s for s in sensors if s.key in inactivos]
                if quietos and len(quietos) < len(sensors):
                    partido[device][category] = (
                        [s for s in sensors if s.key not in inactivos], "", False)
                    partido[device][f"{category}/idle"] = (quietos, category, True)
                else:
                    # Only fixed values: nothing there is a temperature, so
                    # it takes their name, «Valores fijos del firmware · 2».
                    # All its fans stopped, it is still «Ventiladores».
                    whole = (category if quietos and category in self.RENAMED_WHOLE
                             else "")
                    partido[device][category] = (sensors, whole, bool(quietos))

        for device, categories in partido.items():
            aparato_inactivo = all(inactiva for _s, _c, inactiva in categories.values())
            # `device` is the raw key its rows go by and its folds are kept
            # under; what is painted is its name.
            self._nombres[device] = Snapshot.device_name(tree[device])
            device_item = QTreeWidgetItem([self._nombres[device]])
            device_item.setFont(0, self._branch_font)
            device_item.setForeground(0, self._p.q("ink"))
            if tip := render.ec_tip(tree[device]):
                device_item.setToolTip(0, tip)
            self.addTopLevelItem(device_item)
            # Once in the tree: before, Qt takes no notice of it.
            device_item.setFirstColumnSpanned(True)
            self._rows[f"::{device}"] = device_item

            for category, (sensors, apartada_de, inactiva) in categories.items():
                # Con cuántos lleva, si es de las largas: nace plegada, y sin
                # la cuenta «Relojes» a secas no dice si dentro hay dos o
                # treinta y dos.
                if apartada_de:
                    titulo = _(self.APARTADOS.get(apartada_de, "sensors.branch.idle")).format(
                        categoria=_(apartada_de), n=len(sensors))
                else:
                    titulo = _(category)
                    if len(sensors) > self.RAMA_LARGA:
                        titulo = f"{titulo} · {len(sensors)}"
                # A quiet title: each of its sensors carries the kind's icon.
                category_item = QTreeWidgetItem([titulo])
                category_item.setFont(0, self._category_font)
                for column in range(len(self.COLUMNS)):
                    category_item.setForeground(column, self._p.q("muted"))
                device_item.addChild(category_item)
                category_item.setFirstColumnSpanned(True)
                self._rows[f"::{device}/{category}"] = category_item

                # Cuando en una categoría dos lecturas se llaman igual
                # («Temperatura 1» del Super I/O y «Temperatura 1» de ACPI),
                # todas sus filas dicen de qué chip son. Todas o ninguna:
                # marcando solo las repetidas, «Temperatura 1 (it8688)» iba
                # seguida de «Temperatura 4» a secas, que era del mismo chip.
                # Donde ningún nombre se repite, el chip sobra: en la gráfica
                # «Borde (amdgpu)» no dice nada que «Borde» no diga.
                nombres = [render.sensor_label(x) for x in sensors]
                varios_chips = any(
                    len({s.chip for s, n in zip(sensors, nombres) if n == nombre}) > 1
                    for nombre in set(nombres))
                # Two readings of one chip with the same name («CPU» twice in
                # a Dell's firmware) are told apart by their order: the chip's
                # name would say nothing.
                vistos: dict = {}
                repetidos = {(n, s.chip) for s, n in zip(sensors, nombres)
                             if sum(1 for t, m in zip(sensors, nombres)
                                    if m == n and t.chip == s.chip) > 1}

                for sensor, etiqueta in zip(sensors, nombres):
                    if (etiqueta, sensor.chip) in repetidos:
                        vistos[(etiqueta, sensor.chip)] = vistos.get((etiqueta, sensor.chip), 0) + 1
                        etiqueta = f"{etiqueta} {vistos[(etiqueta, sensor.chip)]}"
                    nombre = (f"{etiqueta} ({render.chip_name(sensor.chip)})"
                              if varios_chips else etiqueta)
                    row = self._sensor_row(nombre, sensor.kind.value)
                    category_item.addChild(row)
                    self._rows[sensor.key] = row

                self._orden_natural[id(category_item)] = tuple(
                    s.key for s in sensors)
                category_item.setExpanded(
                    self._nace_abierta(f"::{device}/{category}",
                                       larga=len(sensors) > self.RAMA_LARGA,
                                       # Dentro de un aparato que ya nace
                                       # cerrado no hace falta cerrar más.
                                       inactiva=inactiva and not aparato_inactivo))
            device_item.setExpanded(self._nace_abierta(
                f"::{device}", inactiva=aparato_inactivo))

        self._por_programa = False
        self._autosize_columns()
        self._fit_height()
        if self._filtro:
            self._aplicar_filtro()

    def _sensor_row(self, nombre: str, kind: str) -> QTreeWidgetItem:
        row = QTreeWidgetItem([nombre] + ["—"] * self.VALUE_COLUMNS)
        row.setFont(0, self._label_font)
        row.setIcon(0, self._icon(kind))
        for column in range(1, len(self.COLUMNS)):
            row.setFont(column, self._value_font if column == 1 else self._quiet_value_font)
            # Sin int(): la sobrecarga con entero está obsoleta
            # desde PySide6 6.11 y avisa por cada celda.
            row.setTextAlignment(
                column,
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            )
        # El color base de la fila lo pone el árbol y no la hoja
        # de estilos: declararlo allí pisaría el de las celdas que
        # piden otro, que es justo lo que tiene que poder pasar.
        row.setForeground(0, self._p.q("ink_dim"))
        # The reading in ink, the minimum, maximum and average in grey: the
        # maximum takes its level's colour when it has one (`_paint_row`).
        row.setForeground(1, self._p.q("ink"))
        for column in range(2, len(self.COLUMNS)):
            row.setForeground(column, self._p.q("muted"))
        return row

    # -- pinned on top ---------------------------------------------------------

    def set_pinned(self, keys) -> None:
        """The sensors pinned on top, by key: drawn at the next rebuild."""
        self._pinned = tuple(keys)

    @property
    def pinned(self) -> tuple[str, ...]:
        return self._pinned

    def toggle_pinned(self, key: str) -> None:
        """Pin `key` on top, or take it off if it was."""
        self._pinned = (tuple(k for k in self._pinned if k != key) if key in self._pinned
                        else self._pinned + (key,))
        self.pinnedChanged.emit(self._pinned)

    def _build_pinned(self, tree: dict) -> None:
        """A branch above every device with the pinned sensors this machine
        has, named with their device. One it doesn't have is kept, unseen."""
        present = {sensor.key: (device, sensor) for device, categories in tree.items()
                   for sensors in categories.values() for sensor in sensors}
        pinned = [present[key] for key in self._pinned if key in present]
        if not pinned:
            return
        # A band like a device's, with a pin in the accent.
        branch = QTreeWidgetItem([_("sensors.pinned")])
        branch.setFont(0, self._branch_font)
        branch.setForeground(0, self._p.q("ink"))
        branch.setIcon(0, self._icon("pin"))
        branch.setToolTip(0, _("sensors.pin.tip"))
        self.addTopLevelItem(branch)
        branch.setFirstColumnSpanned(True)
        for device, sensor in pinned:
            device_part = f" · {Snapshot.device_name(tree[device])}"
            row = self._sensor_row(render.sensor_label(sensor) + device_part, sensor.kind.value)
            row.setData(0, ROLE_GREY_TAIL, device_part)
            branch.addChild(row)
            self._pinned_rows[sensor.key] = row
        branch.setExpanded(True)
        self.pinned_branch = branch

    def _key_of(self, item) -> Optional[str]:
        for rows in (self._pinned_rows, self._rows):
            for key, row in rows.items():
                if row is item and not key.startswith("::"):
                    return key
        return None

    def pin_menu(self, item) -> Optional[QMenu]:
        """The menu of a sensor's row: pin it on top, or take it off. None
        for a branch."""
        key = self._key_of(item) if item is not None else None
        if key is None:
            return None
        menu = QMenu(self)
        action = menu.addAction(_("sensors.unpin") if key in self._pinned else _("sensors.pin"))
        action.triggered.connect(lambda _checked=False, k=key: self.toggle_pinned(k))
        return menu

    def _row_menu(self, position) -> None:
        menu = self.pin_menu(self.itemAt(position))
        if menu is not None:
            menu.exec(self.viewport().mapToGlobal(position))

    # -- ramas plegadas -----------------------------------------------------

    # A partir de cuántas filas una rama nace plegada si nadie ha dicho otra
    # cosa: un reloj o un uso por hilo, que en un procesador de dieciséis
    # son dieciséis renglones iguales delante de todo lo demás.
    RAMA_LARGA = 12

    def _nace_abierta(self, clave: str, larga: bool = False,
                      inactiva: bool = False) -> bool:
        """Si una rama arranca desplegada.

        Manda lo que el usuario hizo a mano con esa rama, en esta sesión o en
        otra. Para las demás hay una regla: abiertas, que es lo que deja ver
        de qué va la página sin tocarla; menos las largas, que con su título
        y su cuenta ya dicen qué hay dentro, y menos las que no tienen nada
        que enseñar.

        La regla se vuelve a aplicar cada vez que se rehace el árbol: en la
        primera muestra ninguna interfaz de red tiene todavía ritmo, y la que
        resulta tener tráfico en la segunda no puede quedarse cerrada por eso.
        """
        self._abierta_por_regla[clave] = not (larga or inactiva)
        if clave in self._cerradas_a_mano:
            return False
        if clave in self._abiertas_a_mano:
            return True
        return self._abierta_por_regla[clave]

    def _movida(self, item, abierta: bool) -> None:
        """Una rama abierta o cerrada. Solo cuenta si lo hizo el usuario.

        Se apunta lo que se aparta de la regla y nada más: quien cierra una
        rama y la vuelve a abrir no ha elegido nada, y así lo que queda
        guardado no congela cómo nace el resto. Guardando el estado entero,
        la primera vez que se montaba el árbol todas sus ramas pasaban a ser
        «elección del usuario», y una regla nueva no llegaba a nadie.
        """
        if self._por_programa:
            return
        clave = next((c for c, fila in self._rows.items()
                      if fila is item and c.startswith("::")), None)
        if clave is None:
            return
        self._cerradas_a_mano.discard(clave)
        self._abiertas_a_mano.discard(clave)
        if abierta != self._abierta_por_regla.get(clave, True):
            (self._abiertas_a_mano if abierta else self._cerradas_a_mano).add(clave)
        self.branchesChanged.emit(self.collapsed(), self.expanded())

    def set_collapsed(self, claves, abiertas=()) -> None:
        """Lo que el usuario dejó cerrado y abierto a mano en otra sesión."""
        self._cerradas_a_mano = set(claves or ())
        self._abiertas_a_mano = set(abiertas or ()) - self._cerradas_a_mano

    def collapsed(self) -> tuple[str, ...]:
        """Las que el usuario cerró a mano, para guardarlas."""
        return tuple(sorted(self._cerradas_a_mano))

    def expanded(self) -> tuple[str, ...]:
        """Las que abrió a mano de entre las que nacen cerradas."""
        return tuple(sorted(self._abiertas_a_mano))

    # -- filtro -------------------------------------------------------------

    def set_filter(self, texto: str) -> None:
        """Deja a la vista solo lo que casa. Vacío = todo.

        Con noventa y nueve sensores en ocho aparatos, encontrar «el de la
        VRAM» es plegar y desplegar ramas hasta dar con él. Se busca en el
        nombre del sensor y también en el del aparato, que es como la gente lo
        pide: «los del 9070» tanto como «temperatura».
        """
        nuevo = texto.strip().lower()
        if nuevo == self._filtro:
            return
        self._filtro = nuevo
        self._aplicar_filtro()

    def _aplicar_filtro(self) -> None:
        # Buscando, las ramas se abren solas: eso no lo ha elegido nadie.
        self._por_programa = True
        for indice in range(self.topLevelItemCount()):
            aparato = self.topLevelItem(indice)
            if aparato is self.pinned_branch:
                # Its rows hang from it straight, with no category between.
                visibles = 0
                for j in range(aparato.childCount()):
                    fila = aparato.child(j)
                    visible = not self._filtro or self._filtro in fila.text(0).lower()
                    fila.setHidden(not visible)
                    visibles += visible
                aparato.setHidden(visibles == 0)
                continue
            self._filtrar_rama(aparato, aparato.text(0).lower())
        self._por_programa = False
        self._fit_height()

    def _filtrar_rama(self, aparato, texto_aparato: str) -> None:
        """Un aparato entero casa si su nombre casa; si no, decide cada hijo."""
        aparato_casa = not self._filtro or self._filtro in texto_aparato
        visibles_aparato = 0

        for i in range(aparato.childCount()):
            categoria = aparato.child(i)
            casa_categoria = aparato_casa or self._filtro in categoria.text(0).lower()
            visibles = 0
            for j in range(categoria.childCount()):
                fila = categoria.child(j)
                visible = casa_categoria or self._filtro in fila.text(0).lower()
                fila.setHidden(not visible)
                visibles += visible
            categoria.setHidden(visibles == 0)
            # Buscando, las ramas se abren solas: filtrar y dejar el resultado
            # escondido dentro de una rama plegada no encuentra nada.
            if self._filtro and visibles:
                categoria.setExpanded(True)
            visibles_aparato += visibles

        aparato.setHidden(visibles_aparato == 0)
        if self._filtro and visibles_aparato:
            aparato.setExpanded(True)

    def coincidencias(self) -> int:
        """Cuántos sensores quedan a la vista. Cero es un resultado, no un
        fallo: hay que poder decirlo."""
        return sum(1 for clave, item in self._rows.items()
                   if not clave.startswith("::") and not item.isHidden())

    def marcar_aviso(self, device: str, cuantos: int, critico: bool) -> None:
        """Pone en la rama del aparato cuántos de sus sensores están fuera.

        Sin esto, un aviso solo se ve desplegando la rama que lo tiene, y con
        ocho aparatos y noventa y nueve sensores eso es no verlo. La rama va
        cerrada casi siempre; el aviso tiene que llegar hasta arriba.
        """
        item = self._rows.get(f"::{device}")
        if item is None:
            return
        # `device` is its raw key: what is written is its name.
        nombre = self._nombres.get(device, device)
        texto = nombre if not cuantos else f"{nombre}   ⚠ {cuantos}"
        if item.text(0) != texto:
            item.setText(0, texto)
        item.setForeground(0, self._p.q("crit") if critico
                           else self._p.q("warn") if cuantos
                           else self._p.q("ink"))

    def start_glide(self) -> None:
        """Before a sample's rows: their curves take the new step at once.

        They don't glide: the curves lie over the rows, so each frame of it
        repainted every row under them, which cost several times what the
        rest of the page does (docs/pendientes.md).
        """
        self._sparkline.start_glide()
        self._sparkline.advance(1.0, self.columnWidth(self.TREND_COLUMN))

    def hideEvent(self, event) -> None:  # noqa: N802
        self._sparkline.forget()
        super().hideEvent(event)

    def update_row(self, key: str, values: list[str], tooltip: str = "",
                   alarm: str = "ok", history=None, alarm_max: str = "ok",
                   apagada: bool = False, resting: str = "", rested=()) -> None:
        """`resting`: what the reading of a thread at rest is, for its
        tooltip and a screen reader; "" for any other sensor. `rested`:
        which points of `history` are of a rest (`ROLE_RESTED`)."""
        rests = tuple(rested) if any(rested) else None
        for rows in (self._rows, self._pinned_rows):
            item = rows.get(key)
            if item is not None:
                self._paint_row(item, values, tooltip, alarm, history, alarm_max, apagada,
                                resting, rests)

    def _paint_row(self, item, values: list[str], tooltip: str, alarm: str, history,
                   alarm_max: str, apagada: bool, resting: str,
                   rests: Optional[tuple]) -> None:
        for column, text in enumerate(values, start=1):
            if item.text(column) != text:
                item.setText(column, text)
                self._ensanchar_para(column, text)
        # La serie va como dato de la fila, no como texto: la pinta el
        # delegate de esa columna. Se guarda una tupla y no el deque del
        # seguidor para que la vista no dependa de algo que muta bajo sus pies.
        if history is not None:
            item.setData(self.TREND_COLUMN, ROL_SERIE, tuple(history))
            if item.data(self.TREND_COLUMN, ROLE_RESTED) != rests:
                item.setData(self.TREND_COLUMN, ROLE_RESTED, rests)
        # Tres estados y no dos: «alto» es donde el fabricante empieza a
        # incomodarse y «crítico» donde el equipo se protege solo. Pintarlos
        # igual deja sin saber si hay que hacer algo ahora o solo mirarlo. Sin
        # límites que declare la pieza, su color: nada se pinta por cercanía
        # a un umbral que no existe.
        colour = self._p.for_level(alarm)
        colour = QColor(colour) if colour else self._p.q("ink")
        # Una lectura que no es una medida (`Sensor.placeholder`) no puede
        # pesar en la lista lo mismo que las que sí. Nor one of before.
        if apagada or resting:
            colour = self._p.q("muted")
        item.setForeground(1, colour)
        item.setData(1, ROLE_PLACEHOLDER, apagada)
        if bool(item.data(1, ROLE_RESTING)) != bool(resting):
            item.setData(1, ROLE_RESTING, bool(resting))
        if (item.data(1, self.ACCESSIBLE_DESCRIPTION) or "") != resting:
            item.setData(1, self.ACCESSIBLE_DESCRIPTION, resting)

        # El máximo se pinta con su propio nivel y no con el de ahora. Es el
        # dato que sobrevive al pico: quien lanza una prueba de dos minutos y
        # va a mirar después encuentra la columna «Actual» ya fría, y lo que
        # quiere ver es hasta dónde llegó.
        # With no level it is as grey as the minimum and the average; with
        # one, in its colour and as heavy as the reading.
        peak = self._p.for_level(alarm_max)
        item.setForeground(3, QColor(peak) if peak else self._p.q("muted"))
        font = self._value_font if peak else self._quiet_value_font
        if item.font(3) != font:
            item.setFont(3, font)
        if tooltip:
            for column in range(len(self.COLUMNS)):
                # On the grey figure, first what the grey means. Only there:
                # a thread rests and wakes every second, and each cell changed
                # costs.
                item.setToolTip(column, f"{resting}\n\n{tooltip}" if resting and column == 1
                                else tooltip)
            # A name cut by a narrow window, whole on hover.
            if (QFontMetrics(self._label_font).horizontalAdvance(item.text(0))
                    + 2 * self.indentation() + self.NAME_EXTRAS > self.columnWidth(0)):
                item.setToolTip(0, f"{item.text(0)}\n{tooltip}")

    def _ensanchar_para(self, column: int, text: str) -> None:
        """Da sitio a un valor que ha crecido después de medir las columnas.

        Los anchos se calculan al montar el árbol, cuando muchas celdas están
        todavía vacías o traen un guion. Luego llegan los valores de verdad y
        alguno ya no cabe: la columna del reloj enseñaba «800.0 M…» porque se
        midió antes de que hubiera ningún reloj que medir.

        Solo ensancha, nunca encoge, o la tabla bailaría a cada muestreo.

        Ensancha también cuando el usuario ha puesto los anchos a mano, por el
        mismo motivo que el suelo de la columna de nombres: se respeta lo que
        arrastre, pero no hasta el punto de recortar una cifra. Con los anchos
        guardados de una sesión anterior, los relojes de núcleo salían como
        «3738.5 M…», y un ancho a medida no es una orden de esconder datos.
        """
        if not text:
            return
        # Only what doesn't fit: a longer figure takes first the air before it,
        # and no column moves for it.
        metrics = QFontMetrics(self._value_font)
        necesario = min(metrics.horizontalAdvance(text) + self.TIGHT_GAP, 220)
        figure = metrics.horizontalAdvance(without_note(text))
        grown = figure > self._figure_widths[column - 1]
        if grown:
            self._figure_widths[column - 1] = figure
        if necesario > self.columnWidth(column) and not self.isVisible():
            self.setColumnWidth(column, necesario)
        if self._wished and necesario > self._wished[column]:
            self._wished[column] = necesario
            grown = True
        # What the figure took, the curve or the name gives back.
        if grown:
            self._repartir_sobrante()

    def has(self, key: str) -> bool:
        return key in self._rows

    # -- geometría ----------------------------------------------------------

    def _fit_height(self) -> None:
        """El árbol crece con su contenido en vez de tener su propio scroll.

        Dos zonas de desplazamiento anidadas (la página y el árbol) hacen que
        la rueda del ratón haga cosas distintas según dónde esté el puntero,
        que es de las cosas que más molestan de una interfaz.
        """
        visible = self._count_visible()
        row_height = max(self.sizeHintForRow(0), 20) if visible else 20
        extra = self.header().height() + 6
        if self.horizontalScrollBar().isVisible():
            extra += self.horizontalScrollBar().height()
        self.setFixedHeight(visible * row_height + extra)

    def _count_visible(self) -> int:
        total = 0
        stack = [self.topLevelItem(i) for i in range(self.topLevelItemCount())]
        while stack:
            item = stack.pop()
            total += 1
            if item.isExpanded():
                stack.extend(item.child(i) for i in range(item.childCount()))
        return total

    def refresh_height(self) -> None:
        self._fit_height()
