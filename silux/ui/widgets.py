"""Piezas visuales reutilizables.

Todas son widgets de Qt normales; las que dibujan datos (la gráfica y la
matriz de núcleos) usan QPainter directamente, que para esto es más rápido y
más controlable que componer decenas de widgets pequeños.

Dos piezas existen para que la ventana aguante tamaños pequeños:
`ResponsiveRow`, que reparte sus hijos en las columnas que quepan, y
`ElidingLabel`, que recorta el texto con puntos suspensivos en vez de dejar
que se salga de la tarjeta. Sin ellas, encoger la ventana cortaba datos.

Ninguna de estas clases sabe leer hardware.
"""

from __future__ import annotations

import contextlib
import functools
import math
import statistics
import time
from typing import Callable, Iterable, Optional, Sequence, Union

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QMargins,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QScreen,
    QTextLayout,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QBoxLayout,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QMenu,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStyle,
    QStyleOptionComboBox,
    QStylePainter,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from .. import render
from ..charts import (
    ChartHistory,
    Guides,
    Series,
    Shown,
    five_marks,
    guide_top,
    guided_ends,
    home_end,
)
from ..i18n import _
from ..model import Need
from . import icons, theme
from .labels import Label, painted
from .theme import Palette, mono_font, ui_font, value_font

# --------------------------------------------------------------------------
# texto que se adapta
# --------------------------------------------------------------------------


# Every screen `screen_of` gave, for as long as the program runs.
_SCREENS: list[QScreen] = []


def screen_of(widget: QWidget) -> Optional[QScreen]:
    """The screen a widget is on; the main one if it is on none. Always asked
    here: PySide takes what `widget.screen()` returns for the widget's own
    and, up to 6.9 (the compat AppImage's), deletes it with the widget when
    Python collects that one. The next window opened then crashed. A screen
    something still refers to isn't deleted."""
    screen = widget.screen() or QApplication.primaryScreen()
    if screen is not None and not any(known is screen for known in _SCREENS):
        _SCREENS.append(screen)
    return screen


def avisar_copiado(cerca_de: QLabel, texto: str = "") -> None:
    """Un «copiado» pequeño donde acaba de hacer clic el usuario.

    Va flotando sobre la ventana y no en la barra de estado: quien acaba de
    hacer clic está mirando el valor, no el borde inferior de la pantalla, y
    un aviso que aparece donde no se está mirando no confirma nada.

    Se destruye solo. No se reutiliza uno guardado porque dos clics seguidos
    en dos filas distintas tienen que poder solaparse sin que el primero le
    robe el sitio al segundo.
    """
    ventana = cerca_de.window()
    if ventana is None:
        return
    globo = Label(texto or _("app.copied"), ventana)
    globo.setObjectName("Toast")
    globo.setFont(ui_font(max(7, theme.METRICS.small_pt - 1)))
    globo.setAlignment(Qt.AlignmentFlag.AlignCenter)
    # It sits over other values for a moment, and a click on one of them
    # has to reach it.
    globo.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    globo.adjustSize()
    globo.move(*_toast_position(cerca_de, ventana, globo.size()))
    globo.show()
    globo.raise_()

    QTimer.singleShot(MILISEGUNDOS_DEL_AVISO, globo.deleteLater)


def _toast_position(label: QLabel, window: QWidget, size: QSize) -> tuple[int, int]:
    """Where the «copied» goes: beside the text on the side the label leaves
    empty, at its height, so it lands in the same place wherever the row was
    clicked; above the text if that side has no room. Never over the value
    just copied, which is what one looks at to check it, and never outside
    the window."""
    corner = label.mapTo(window, QPoint(0, 0))
    text_width = min(label.fontMetrics().horizontalAdvance(label.text()), label.width())
    right_aligned = bool(label.alignment() & Qt.AlignmentFlag.AlignRight)
    text_left = corner.x() + (label.width() - text_width if right_aligned else 0)
    text = QRect(text_left, corner.y(), text_width, label.height())
    gap = 8
    if right_aligned:
        # Within its own cell: further left is the value of the next column.
        x = text.left() - gap - size.width()
        fits = x >= corner.x()
    else:
        x = text.right() + gap
        fits = x + size.width() <= window.width() - 4
    y = text.top() + (text.height() - size.height()) // 2
    if not fits:
        x = text.right() - size.width() if right_aligned else text.left()
        y = text.top() - size.height() - 2
        if y < 0:
            y = text.bottom() + 2
    x = min(max(0, x), max(0, window.width() - size.width() - 4))
    y = min(max(0, y), max(0, window.height() - size.height() - 4))
    return x, y


# Cuánto dura el «copiado». Lo justo para verlo sin que estorbe: por debajo de
# un segundo no da tiempo a leerlo si uno mueve la vista, y por encima de dos
# se queda ahí molestando cuando ya se ha entendido.
MILISEGUNDOS_DEL_AVISO = 1400


# A break opportunity that isn't seen: where a word may be split.
ZERO_WIDTH_SPACE = "\u200b"

# The widest a page's content goes (`page_width`): this much in a page up to
# a Full HD screen's width, sidebar folded or not, and in a wider one this
# share of the page, so it doesn't leave a third of the screen empty: it gets
# there `PAGE_GROWTH` px for each one the page gains. Never past `PAGE_WIDEST`
# with the normal letter, and more with a larger one: on an ultrawide screen
# the bars ran the whole width and a notice's buttons ended up far from its
# text.
PAGE_MAX_WIDTH = 1600
PAGE_SHARE = 0.94
PAGE_GROWTH = 1.5
PAGE_WIDEST = 2050


def page_width(room: int) -> int:
    """The widest the content of a page `room` px wide goes."""
    letter = theme.METRICS.base_pt / theme.NORMAL_LETTER.base_pt
    growing = PAGE_MAX_WIDTH + max(0, room - theme.FULL_HD[0]) * PAGE_GROWTH
    return max(PAGE_MAX_WIDTH,
               round(min(room * PAGE_SHARE, growing, PAGE_WIDEST * letter)))


class ElidingLabel(Label):
    """Recorta con puntos suspensivos y deja el texto completo en el tooltip.

    QLabel no sabe hacer esto por sí solo: o desborda la tarjeta o fuerza a
    la ventana a ser más ancha. Aquí el texto se recorta al ancho disponible
    y sigue siendo accesible al pasar el ratón y al copiar.

    Not selectable with the mouse: that keeps a text document in each label,
    and there are near a thousand. The right button copies the whole text.
    """

    def __init__(self, text: str = "", parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._full = ""
        # El tooltip que puso quien usa la etiqueta: de dónde sale el dato,
        # por qué falta. Manda sobre el del recorte.
        self._explicacion = ""
        # Whether that tooltip is a table row's, on each of its cells (a
        # device's PCI address, a cache's CPUs): it says nothing of this value.
        self._of_the_row = False
        self._copiable = False
        self._lineas = 1
        # What to say where the whole doesn't fit, instead of cutting it.
        self._shorter = ""
        self._always_shorter = False
        self.set_full_text(text)

    def set_shorter(self, text: str, always: bool = False) -> None:
        """What to show where the whole text doesn't fit, whole itself: the
        rest stays on hover. Set before the whole one. `always`: also where
        it fits, beside others that don't."""
        if (text, always) != (self._shorter, self._always_shorter):
            self._shorter, self._always_shorter = text, always
            self._refresh()

    def permitir_lineas(self, cuantas: int) -> None:
        """Deja que el texto ocupe varias líneas antes de recortarlo.

        Para lo que es una frase y no una cifra: la especificación de un
        procesador («AMD Ryzen 7 5800X3D 8-Core Processor») salía cortada en
        compacto con un renglón entero libre debajo.
        """
        if max(1, cuantas) == self._lineas:
            return
        self._lineas = max(1, cuantas)
        self.setWordWrap(self._lineas > 1)
        self._refresh()
        self.updateGeometry()

    def hacer_copiable(self) -> None:
        """Un clic deja el texto completo en el portapapeles.

        Se copia lo entero y no lo que se ve: la gracia de esto es justo la
        fila que no cabe y sale con puntos suspensivos, que es la que uno no
        puede transcribir a mano.
        """
        self._copiable = True
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _has_something_to_copy(self) -> bool:
        # Un guion no es un valor: es la marca de uno que falta, y copiarlo
        # deja en el portapapeles algo que no significa nada.
        return bool(self._full) and self._full != "—"

    # What is copied when it isn't the text: a figure whose colour says
    # something the clipboard can't carry (`InfoGrid.set_old`).
    copied_as = ""

    def copy(self) -> None:
        QApplication.clipboard().setText(self.copied_as or self._full)
        avisar_copiado(self)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if (self._copiable and event.button() == Qt.MouseButton.LeftButton
                and self._has_something_to_copy()):
            self.copy()
        super().mouseReleaseEvent(event)

    def copy_menu(self) -> Optional[QMenu]:
        if not self._has_something_to_copy():
            return None
        menu = QMenu(self)
        menu.addAction(_("app.copy")).triggered.connect(self.copy)
        return menu

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = self.copy_menu()
        if menu is None:
            event.ignore()
            return
        menu.exec(event.globalPos())
        menu.deleteLater()

    def set_full_text(self, text: str) -> None:
        if text == self._full:
            return
        self._full = text
        # The explanation was the previous value's: whoever changes the value
        # sets its own afterwards, if it has one.
        self._explicacion = ""
        self._refresh()
        self._mark_explained()

    def setToolTip(self, text: str) -> None:  # noqa: N802
        self._explicacion = text or ""
        self._of_the_row = False
        self._poner_tooltip()
        self._mark_explained()

    def set_row_tooltip(self, text: str) -> None:
        """A tooltip of the whole row this cell is in: shown, but not this
        value's explanation: the pointer doesn't say there is one, nor does
        the report write it after a «—»."""
        self.setToolTip(text)
        self._of_the_row = bool(text)
        self._mark_explained()

    def explanation(self) -> str:
        """The tooltip set by whoever shows it, not the cut text's."""
        return self._explicacion

    def explained(self) -> bool:
        """Whether its tooltip says something of the datum (where it comes
        from, why it's missing), not just the whole of a cut text or its
        row's."""
        return bool(self._explicacion) and bool(self._full) and not self._of_the_row

    # The pointer it had before `_mark_explained` changed it: a shape, None for
    # its parent's, or not changed.
    _NOT_CHANGED = object()
    _pointer_before = _NOT_CHANGED

    def _mark_explained(self) -> None:
        """The pointer asks, over a «—» whose why is on hover (the author's
        decision): nothing else says the why is there. Only a «—»: a figure
        that says where it comes from keeps its own. Not reached with Tab
        yet: a label that takes focus gets a whole text document from QLabel,
        and the first one took a window's initial focus."""
        asks = self.explained() and self._full.strip() == render.DASH
        if asks == (self._pointer_before is not self._NOT_CHANGED):
            return
        if asks:
            self._pointer_before = (self.cursor().shape() if self.testAttribute(
                Qt.WidgetAttribute.WA_SetCursor) else None)
            self.setCursor(Qt.CursorShape.WhatsThisCursor)
            return
        before, self._pointer_before = self._pointer_before, self._NOT_CHANGED
        if before is None:
            self.unsetCursor()
        else:
            self.setCursor(before)

    def _poner_tooltip(self) -> None:
        """La explicación de fuera, o el texto entero si sale recortado.

        `_refresh` corre en cada redimensionado: si pusiera aquí solo lo del
        recorte, borraría la explicación en cuanto la ventana cambia de tamaño.
        """
        recortado = self.text() != self._full
        super().setToolTip(self._explicacion or (self._full if recortado else ""))

    def full_text(self) -> str:
        return self._full

    @staticmethod
    def _breakable(text: str, metrics: QFontMetrics, available: int) -> str:
        """The text with a zero-width space between the characters of each
        word wider than the label: word wrap never breaks inside a word, and
        «BOOT_IMAGE=/arch/boot/…» came out cut at the edge with no «…». Only
        what is painted: copying and the tooltip keep the text as it is."""
        # At plain spaces only: a figure and its unit are one word.
        if not text or max(map(metrics.horizontalAdvance, text.split(" "))) <= available:
            return text
        return " ".join(ZERO_WIDTH_SPACE.join(word)
                        if metrics.horizontalAdvance(word) > available else word
                        for word in text.split(" "))

    def _text_room(self) -> int:
        """How wide the text may be."""
        return self.width()

    def _refresh(self) -> None:
        available = max(self._text_room(), 1)
        metricas = self.fontMetrics()
        if self._shorter:
            whole = (not self._always_shorter
                     and metricas.horizontalAdvance(self._full) <= available)
            elided = self._full if whole else metricas.elidedText(
                self._shorter, Qt.TextElideMode.ElideRight, available)
        elif self._lineas > 1:
            # Entero si cabe en sus líneas partiendo por palabras; si no, se
            # recorta lo que cabría en ellas, con algo de margen porque las
            # líneas no se llenan hasta el borde.
            said = self._breakable(self._full, metricas, available)
            shown = self._breakable(painted(self._full, self.font()), metricas, available)
            alto = metricas.boundingRect(0, 0, available, 100000,
                                         int(Qt.TextFlag.TextWordWrap), shown).height()
            if alto > metricas.lineSpacing() * self._lineas + 1:
                room = int(available * (self._lineas - 0.25))
                said, shown = (metricas.elidedText(text, Qt.TextElideMode.ElideRight, room)
                               for text in (said, shown))
            # What it says keeps its plain spaces: compared with the whole
            # text, it tells whether something was cut.
            self.set_painted(said, shown)
            self._poner_tooltip()
            return
        else:
            elided = metricas.elidedText(self._full, Qt.TextElideMode.ElideRight, available)
        super().setText(elided)
        self._poner_tooltip()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refresh()

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        # Un ancho mínimo pequeño es lo que permite que la ventana encoja.
        hint = super().minimumSizeHint()
        return QSize(min(hint.width(), 48), hint.height())


def paint_level(label: QWidget, level: str) -> None:
    """Colour a temperature by its `thermal.level`: amber, red or its own.

    Through the style sheet's «level» property, so the theme decides the
    colours; and only when it changes, as polishing costs a relayout.
    """
    value = theme.LEVEL_PROPERTY.get(level, "")
    if (label.property("level") or "") != value:
        label.setProperty("level", value)
        label.style().unpolish(label)
        label.style().polish(label)


class FoldingRow(QWidget):
    """A row that turns into a column when it doesn't fit.

    Laid out as a row while the window has room, and as narrow as its widest
    piece when it hasn't: a row of buttons with a large font asked more than
    a narrow window had, and the page ran off the right edge. Pieces go in
    with `add_widget`, `add_layout` and `add_stretch`, as in a QHBoxLayout.
    """

    # True when it has just turned into a column, False when back to a row.
    folded_changed = Signal(bool)

    def __init__(self, parent: Optional[QWidget] = None, spacing: Optional[int] = None,
                 whole: bool = False):
        """`whole`: every piece counts at its natural width, also one that
        holds a list or a button inside (a caption beside its list)."""
        super().__init__(parent)
        self._whole = whole
        self._box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self._box.setContentsMargins(0, 0, 0, 0)
        if spacing is not None:
            self._box.setSpacing(spacing)
        # Each widget's alignment as a row, given back when it unfolds.
        self._alignments: dict[QWidget, Qt.AlignmentFlag] = {}

    def add_widget(self, widget: QWidget, stretch: int = 0,
                   alignment: Qt.AlignmentFlag = Qt.AlignmentFlag(0)) -> None:
        self._box.addWidget(widget, stretch, alignment)
        self._alignments[widget] = alignment

    def add_layout(self, layout: QLayout, stretch: int = 0) -> None:
        self._box.addLayout(layout, stretch)

    def insert_before(self, before: QWidget, widget: QWidget) -> None:
        """`widget` just before `before`, which is already in the row."""
        self._box.insertWidget(self._box.indexOf(before), widget)
        self._alignments[widget] = Qt.AlignmentFlag(0)

    def add_stretch(self, stretch: int = 1) -> None:
        self._box.addStretch(stretch)

    def has_widget(self, widget: QWidget) -> bool:
        return self._box.indexOf(widget) >= 0

    def remove_widget(self, widget: QWidget) -> None:
        self._box.removeWidget(widget)
        self._alignments.pop(widget, None)
        self.updateGeometry()

    def set_margins(self, left: int, top: int, right: int, bottom: int) -> None:
        self._box.setContentsMargins(left, top, right, bottom)

    def _pieces(self) -> list:
        """The items that take room: not the stretches, nor what's hidden."""
        items = (self._box.itemAt(i) for i in range(self._box.count()))
        return [item for item in items if item.spacerItem() is None
                and not (item.widget() is not None and item.widget().isHidden())]

    def row_width(self) -> int:
        """How wide it has to be to stay a row."""
        pieces = self._pieces()
        margins = self._box.contentsMargins()
        # A button or a list counts whole: the row becomes a column before a
        # button breaks its words or a list cuts its choice.
        return (sum(p.sizeHint().width()
                    if self._whole or isinstance(p.widget(), (Button, ElidingComboBox))
                    else p.minimumSize().width() for p in pieces)
                + self._box.spacing() * max(len(pieces) - 1, 0)
                + margins.left() + margins.right())

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        margins = self._box.contentsMargins()
        width = max((p.minimumSize().width() for p in self._pieces()), default=0)
        return QSize(width + margins.left() + margins.right(),
                     super().minimumSizeHint().height())

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        row = self.width() >= self.row_width()
        direction = (QBoxLayout.Direction.LeftToRight if row
                     else QBoxLayout.Direction.TopToBottom)
        if self._box.direction() != direction:
            self._box.setDirection(direction)
            for piece in self._pieces():
                if not row and piece.layout() is None:
                    # In a column each control keeps its own width, on the left.
                    piece.setAlignment(Qt.AlignmentFlag.AlignLeft)
                else:
                    # A block of text takes the column's whole width: aligned,
                    # it would get its narrower hint width while its height
                    # was worked out for the whole one, and spill over.
                    piece.setAlignment(self._alignments.get(piece.widget(), Qt.AlignmentFlag(0)))
            self.updateGeometry()
            self.folded_changed.emit(not row)

    @property
    def folded(self) -> bool:
        return self._box.direction() == QBoxLayout.Direction.TopToBottom


class FlowLayout(QLayout):
    """Its widgets in a line, and on as many lines as the width asks: a row of
    pills that a narrow window can't hold in one. It asks for one line
    (`sizeHint`) and makes do with its widest widget (`minimumSize`); its
    height follows the width (`heightForWidth`)."""

    def __init__(self, parent: Optional[QWidget] = None, spacing: int = 6) -> None:
        super().__init__(parent)
        self._items: list = []
        self._gap = spacing

    def addItem(self, item) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):  # noqa: N802
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self) -> Qt.Orientation:  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._lay_out(QRect(0, 0, width, 0), place=False)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._lay_out(rect, place=True)

    def _shown(self) -> list:
        return [item for item in self._items
                if not (item.widget() is not None and item.widget().isHidden())]

    def sizeHint(self) -> QSize:  # noqa: N802
        shown = self._shown()
        margins = self.contentsMargins()
        width = (sum(item.sizeHint().width() for item in shown)
                 + self._gap * max(len(shown) - 1, 0))
        height = max((item.sizeHint().height() for item in shown), default=0)
        return QSize(width + margins.left() + margins.right(),
                     height + margins.top() + margins.bottom())

    def minimumSize(self) -> QSize:  # noqa: N802
        margins = self.contentsMargins()
        widest = max((item.sizeHint().width() for item in self._shown()), default=0)
        return QSize(widest + margins.left() + margins.right(),
                     self.heightForWidth(widest + margins.left() + margins.right()))

    def _lay_out(self, rect: QRect, place: bool) -> int:
        """Places the widgets in `rect`, line after line (or only measures,
        without `place`), and says how tall that comes."""
        margins = self.contentsMargins()
        left, top = rect.x() + margins.left(), rect.y() + margins.top()
        right = rect.right() - margins.right()
        x, y, line = left, top, 0
        for item in self._shown():
            size = item.sizeHint()
            if x > left and x + size.width() - 1 > right:
                x, y, line = left, y + line + self._gap, 0
            if place:
                item.setGeometry(QRect(QPoint(x, y), size))
            x += size.width() + self._gap
            line = max(line, size.height())
        return y + line - rect.y() + margins.bottom()


def same_height(*widgets: QWidget) -> None:
    """Give a row's controls the height of the tallest: a list, a button
    and the rest, each its own, left the row ragged."""
    for widget in widgets:
        widget.ensurePolished()
    tallest = max(widget.sizeHint().height() for widget in widgets)
    for widget in widgets:
        widget.setFixedHeight(tallest)


def balanced_columns(count: int, fits: int) -> int:
    """Cuántas columnas usar para `count` elementos si caben `fits`.

    Cuatro fichas en tres columnas dejan una sola en la segunda fila, que se
    ve desequilibrada. Si hay un divisor exacto que da el mismo número de
    filas, se prefiere ese; si no, se usan todas las que quepan.
    """
    if count <= 0:
        return 1
    fits = max(1, min(fits, count))
    if count % fits == 0:
        return fits

    rows_needed = -(-count // fits)              # división entera hacia arriba
    for candidate in range(fits - 1, 0, -1):
        if count % candidate == 0 and -(-count // candidate) == rows_needed:
            return candidate
    return fits


class ResponsiveRow(QWidget):
    """Coloca sus hijos en tantas columnas como quepan y reparte el resto.

    Con la ventana ancha, las cuatro fichas van en fila; al encogerla pasan a
    dos y luego a una, en vez de comprimirse hasta quedar ilegibles.

    Una columna solo cabe si caben sus hijos. `min_item_width` es lo que quien
    la monta cree que necesita cada uno, y no siempre acierta: en Ajustes la
    tarjeta de Apariencia lleva una fila de tres botones que pide 529 px, y a
    900×680 en compacto se repartía en dos columnas de 360. La rejilla exigía
    entonces el doble de ese mínimo, la fila se ensanchaba para dárselo y el
    área de desplazamiento, que no tiene barra horizontal, cortaba lo que
    sobraba por la derecha sin avisar. Por eso un reparto solo vale si la suma
    de lo que pide cada columna —lo que pide su hijo más ancho, y nunca menos
    de `min_item_width`— cabe en el ancho de la fila. Y la fila no le pide a
    quien la contiene más que el ancho de su hijo más ancho: si pidiera el de
    la rejilla montada, su propia anchura le diría que caben dos columnas y
    nunca bajaría a una.

    Un hijo escondido no ocupa celda. En la gráfica integrada de Intel la
    ficha de la temperatura se esconde porque esa tarjeta no la publica, y
    con su celda reservada quedaba un hueco del ancho de una ficha entre
    Frecuencia y Consumo: las que hay se reparten el ancho entero.
    """

    def __init__(self, min_item_width: int = 200, parent: Optional[QWidget] = None,
                 span_last: bool = False, lone_keeps_its_column: bool = False):
        """`span_last`: si la última fila queda a medias, su último hijo se
        estira hasta el borde en vez de dejar un hueco a su derecha.

        `lone_keeps_its_column`: a single child left visible takes the column
        it would have with all of them, not the whole row. Stat tiles want
        it: a lone one across the page is a wide empty box."""
        super().__init__(parent)
        self._span_last = span_last
        self._lone_keeps_its_column = lone_keeps_its_column
        # What holds the empty columns beside a lone child: the grid leaves
        # no gap around an empty column, and the child came out wider.
        self._fillers: list[QWidget] = []
        # El ancho mínimo se da en unidades de densidad normal y se escala con
        # la densidad activa, o en modo compacto sobrarían columnas vacías.
        scale = theme.METRICS.cell_w / theme.NORMAL.cell_w
        self._min_item_width = max(110, int(min_item_width * scale))
        self._items: list[QWidget] = []
        self._columns = 0
        self._colocados: list[QWidget] = []

        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(theme.METRICS.section_gap)
        # El mínimo lo decide `minimumSizeHint`, no la rejilla montada.
        self._grid.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)

    def _column_width(self, widget: QWidget) -> int:
        """What a column needs to hold this child. Figures with a width
        reserved so they don't jump (`ReservedLabel`) get it while the
        columns are chosen; only a single column lets them wrap."""
        width = max(self._min_item_width, widget.minimumSizeHint().width())
        if widget.findChild(ReservedLabel) is not None:
            width = max(width, widget.sizeHint().width())
        return max(width, self._asked(widget))

    def _asked(self, widget: QWidget) -> int:
        """What a child asks of a column over its minimum, for choosing
        columns only: a card whose headline would wrap (`column_width`), and
        a table of names and values, room for both side by side. With three
        network cards in a row, the one with the longest names had its
        values under them, and the other two beside. Its minimum still rules
        a single column, or a narrow window ran off the edge."""
        asks = getattr(widget, "column_width", None)
        width = asks() if callable(asks) else 0
        # Before the page is shown it has no width of its own to choose by.
        for grid in widget.findChildren(InfoGrid) if self.isVisible() else ():
            # Not one folded away (a disk's whole diagnosis).
            if grid.isVisibleTo(widget):
                width = max(width, grid.width_beside() + self._side_margins(grid, widget))
        return width

    @staticmethod
    def _side_margins(inner: QWidget, outer: QWidget) -> int:
        """What the layouts between `inner` and `outer` leave at the sides."""
        taken, holder = 0, inner.parentWidget()
        while holder is not None:
            if (layout := holder.layout()) is not None:
                margins = layout.contentsMargins()
                taken += margins.left() + margins.right()
            if holder is outer:
                break
            holder = holder.parentWidget()
        return taken

    def recheck(self) -> None:
        """Choose the columns again: a child's text changed what it asks
        (`column_width`) without anything resizing."""
        self._relayout()

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        alto = super().minimumSizeHint().height()
        # What its widest child really needs. `min_item_width` decides how
        # many columns fit; as a floor, scaled with a large font, it asked
        # 600 px of a narrow window and the page ran off the right.
        width = max((w.minimumSizeHint().width() for w in self._items
                     if not self._escondido(w)), default=0)
        return QSize(width, max(alto, 0))

    def add(self, widget: QWidget) -> None:
        self._items.append(widget)
        widget.setParent(self)
        self._relayout(force=True)

    @staticmethod
    def _escondido(widget: QWidget) -> bool:
        """Si alguien lo escondió a propósito.

        `isHidden` a secas no vale: un widget recién creado también lo está
        hasta que se enseña por primera vez. Con la página ya abierta, las
        tarjetas que nacían después (los módulos de memoria al dar permisos)
        contaban como escondidas, no entraban en la rejilla y nadie las
        enseñaba: no salían hasta cambiar de página y volver.
        """
        return widget.isHidden() and widget.testAttribute(
            Qt.WidgetAttribute.WA_WState_ExplicitShowHide)

    def _a_la_vista(self) -> list[QWidget]:
        return [w for w in self._items if not self._escondido(w)]

    def _wanted_columns(self, everyone: bool = False) -> int:
        """How many columns fit the visible children; with `everyone`, all
        of them, the hidden ones at the minimum width."""
        visibles = self._items if everyone else self._a_la_vista()
        count = len(visibles)
        if not count:
            return 1
        gap = self._grid.spacing()
        anchos = [self._min_item_width if self._escondido(w) else self._column_width(w)
                  for w in visibles]
        usable = max(self.width(), max(anchos))
        fits = int(max(1, (usable + gap) // (self._min_item_width + gap)))
        for tope in range(fits, 0, -1):
            columnas = balanced_columns(count, tope)
            pide = sum(max(anchos[i] for i in range(columna, count, columnas))
                       for columna in range(columnas))
            if columnas == 1 or (pide + gap * (columnas - 1) <= usable
                                 and self._asks_fit(visibles, columnas, usable)):
                return columnas
        return 1

    def _asks_fit(self, children: list[QWidget], columns: int, usable: int) -> bool:
        """Whether what each child asks (`_asked`) fits the cell it would
        get. The columns are stretched alike, so a cell is a share of the
        row, or more where the last child spans what is left."""
        gap = self._grid.spacing()
        share = (usable - gap * (columns - 1)) / columns
        for index, widget in enumerate(children):
            last = index == len(children) - 1
            span = (columns - index % columns) if (self._span_last and last) else 1
            if self._asked(widget) > share * span + gap * (span - 1):
                return False
        return True

    def _relayout(self, force: bool = False) -> None:
        columns = self._wanted_columns()
        visibles = self._a_la_vista()
        if self._lone_keeps_its_column and len(visibles) == 1:
            columns = max(columns, self._wanted_columns(everyone=True))
        if columns == self._columns and visibles == self._colocados and not force:
            return
        self._columns = columns
        self._colocados = visibles

        # `removeWidget` y no `takeAt`: desde Python el segundo no destruye
        # la celda, y un widget avisa de que cambió de tamaño a la primera
        # celda que tuvo. La nueva se quedaba con la altura de la primera
        # medida, y un texto que después pasaba a dos líneas salía cortado.
        while self._grid.count():
            self._grid.removeWidget(self._grid.itemAt(0).widget())
        for index in range(self._grid.columnCount()):
            self._grid.setColumnStretch(index, 0)

        for index, widget in enumerate(visibles):
            ultimo = index == len(visibles) - 1
            ancho = (columns - index % columns) if (self._span_last and ultimo) else 1
            self._grid.addWidget(widget, index // columns, index % columns, 1, ancho)
        empty = range(len(visibles), columns) if len(visibles) == 1 else range(0)
        while len(self._fillers) < len(empty):
            self._fillers.append(QWidget(self))
        for index, filler in enumerate(self._fillers):
            if index < len(empty):
                self._grid.addWidget(filler, 0, empty[index])
            filler.setVisible(index < len(empty))
        for column in range(columns):
            self._grid.setColumnStretch(column, 1)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._relayout()

    def showEvent(self, event) -> None:  # noqa: N802
        # Lo que se escondió con la página cerrada no avisa a nadie.
        super().showEvent(event)
        self._relayout()

    def event(self, event) -> bool:  # noqa: N802
        # Un hijo que crece con el dato nuevo —un nombre más largo— no cambia
        # el ancho de la fila, así que no llega ningún `resizeEvent`; lo que
        # llega es la petición de recolocar. Ahí se vuelve a mirar si caben.
        # Es también lo que llega cuando uno de ellos se esconde o vuelve.
        resultado = super().event(event)
        if event.type() == QEvent.Type.LayoutRequest:
            self._relayout()
        return resultado


# --------------------------------------------------------------------------
# contenedores
# --------------------------------------------------------------------------


class KindMark(QWidget):
    """The icon of a kind of thing (`icons.KINDS`) beside a title, in the
    middle of its first line. It says nothing the text doesn't."""

    def __init__(self, color: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.kind: Optional[str] = None
        self._color = color

    def set_kind(self, kind: Optional[str]) -> None:
        if kind != self.kind:
            self.kind = kind
            self.update()
        self.setVisible(kind is not None)

    def fit(self, line_height: int) -> None:
        """Its size beside a line of text this tall."""
        self.setFixedSize(icons.kind_side(line_height), line_height)

    def paintEvent(self, event) -> None:  # noqa: N802
        if self.kind is not None:
            painter = QPainter(self)
            icons.paint_kind(painter, self.kind, self._color, 0, self.height() / 2, self.width())
            painter.end()


class Card(QFrame):
    """Panel con título opcional. El contenido va en `body`.

    `kind` is what the section is about, as `icons.KINDS` draws it, and
    `color` the theme's for its icon."""

    def __init__(self, title: str = "", parent: Optional[QWidget] = None, flat: bool = False,
                 kind: Optional[str] = None, color: str = ""):
        super().__init__(parent)
        self.setObjectName("CardFlat" if flat else "Card")
        m = theme.METRICS

        outer = QVBoxLayout(self)
        outer.setContentsMargins(m.card_pad_h, m.card_pad_v, m.card_pad_h, m.card_pad_v)
        outer.setSpacing(m.card_gap)

        self._title_label: Optional[QLabel] = None
        self._icon_label: Optional[QLabel] = None
        # The icon of the kind of thing it is about (`set_kind`).
        self.kind_mark: Optional[KindMark] = None
        # The section whose icon the title took.
        self.icon_section: Optional[str] = None
        if title:
            # Como viene escrito, sin pasarlo a mayúsculas: «nvme0n1» y
            # «enp6s0» son nombres, y «NVME0N1» no lo es de nada.
            self._title_label = Label(title)
            self._title_label.setObjectName("CardTitle")
            # No indent: with the style sheet's padding the label has a frame,
            # and QLabel then indents by half an «x», about 5 px off the content
            # under it (the author's review of design A).
            self._title_label.setIndent(0)
            # A long title in a wide font is wider than a narrow window's
            # page: in two lines rather than pushing the page off the edge.
            self._title_label.setWordWrap(True)
            # A section's icon, small and grey, as in the sidebar, when the
            # card or a widget holding it names one (`card_icon`): Home's
            # cards, each a different section. On a section's own page every
            # card would carry the same one: there each has its subject's
            # (`kind`).
            self._icon_label = Label()
            self._icon_label.setObjectName("CardIcon")
            self._icon_label.hide()
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            # No more than 8: the icons have their own margin, and in the
            # roomiest layout a long title went down a line for it.
            row.setSpacing(max(6, min(8, m.card_gap - 2)))
            row.addWidget(self._icon_label, 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(self._title_label, 1)
            outer.addLayout(row)
            self._title_row = row
            self.set_kind(kind, color)
            # Prototype: a section is its title and a rule under it.
            rule = QFrame()
            rule.setObjectName("SectionRule")
            rule.setFixedHeight(1)
            outer.addWidget(rule)
        # Prototype: what the style tells a section from the page's header.
        self.setProperty("titled", bool(title))

        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(max(4, m.card_gap - 2))
        outer.addLayout(self.body)
        # Sin este muelle, el espacio sobrante se reparte entre el título y el
        # contenido, y el título acaba flotando a media altura.
        outer.addStretch(0)

    def set_title_tooltip(self, text: str) -> None:
        """What the card as a whole leaves out, on hovering its title."""
        if self._title_label is not None and self._title_label.toolTip() != text:
            self._title_label.setToolTip(text)

    def set_kind(self, kind: Optional[str], color: str) -> None:
        """The icon of what the card is about (`icons.KINDS`): its subject, or
        a disk's or an interface's kind. Before its title; None for no icon."""
        if self._title_label is None or (kind is None and self.kind_mark is None):
            return
        if self.kind_mark is None:
            self.kind_mark = KindMark(color)
            self._title_row.insertWidget(0, self.kind_mark, 0, Qt.AlignmentFlag.AlignTop)
            self._fit_kind_mark()
        self.kind_mark.set_kind(kind)

    def _fit_kind_mark(self) -> None:
        # The title's font is the style sheet's: known once polished.
        self._title_label.ensurePolished()
        self.kind_mark.fit(self._title_label.fontMetrics().height())

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self.kind_mark is not None:
            self._fit_kind_mark()
        if self._icon_label is not None and self._icon_label.pixmap().isNull():
            self._take_icon()

    def _take_icon(self) -> None:
        """The section's icon of the nearest widget that names one."""
        holder: Optional[QWidget] = self
        while holder is not None and not holder.property("card_icon"):
            holder = holder.parentWidget()
        if holder is None or not holder.property("card_icon_color"):
            return
        side = card_icon_side(self._title_label)
        pixmap = icons.nav_pixmap(holder.property("card_icon"),
                                  holder.property("card_icon_color"), side)
        if pixmap is None:
            return
        self.icon_section = holder.property("card_icon")
        self._icon_label.setPixmap(pixmap)
        # As tall as the title's first line, the icon in its middle.
        self._icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_label.setFixedSize(side, max(side, self._title_label.fontMetrics().height()))
        self._icon_label.show()


def card_icon_side(title: QLabel) -> int:
    """As tall as the title's capitals and a little more, from its font."""
    return max(12, round(title.fontMetrics().height() * 0.8))


class Badge(Label):
    """A label in a `ChipRow`: a pill by default; `kind` gives another look
    («HeaderText», «LegendItem»: plain text)."""

    def __init__(self, text: str = "", quiet: bool = False, parent: Optional[QWidget] = None,
                 kind: Optional[str] = None):
        super().__init__(text, parent)
        self.setObjectName(kind or ("BadgeQuiet" if quiet else "Badge"))
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Maximum)
        self._muestra: Optional[QColor] = None
        self._borde: Optional[QColor] = None
        self._separated = False

    def set_separated(self, separated: bool) -> None:
        """A «·» before the text, in its indent: it separates it from the one
        before in a line of plain labels, and isn't part of its text (the
        report joins them with its own)."""
        if separated == self._separated:
            return
        self._separated = separated
        self._indent_separator()

    def _indent_separator(self) -> None:
        # With the style's font, not the default one it has until polished.
        self.ensurePolished()
        self.setIndent(self._separator_width() if self._separated else -1)
        self.updateGeometry()
        self.update()

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        if self._separated and event.type() in (QEvent.Type.FontChange,
                                                 QEvent.Type.StyleChange):
            self._indent_separator()

    def _separator_width(self) -> int:
        return self.fontMetrics().horizontalAdvance(" · ")

    def set_swatch(self, color: Optional[QColor], borde: Optional[QColor] = None) -> None:
        """Un cuadrado de color delante del texto: de qué tramo habla.

        En la leyenda de una barra, sin él hay que contar tramos para saber
        cuál es «Caché». Lleva borde porque el tramo libre es del color del
        fondo de la barra, y sin borde su cuadrado no se vería.
        """
        if color == self._muestra:
            return
        self._muestra, self._borde = color, borde
        self.setIndent(self._lado() + 6 if color is not None else -1)
        self.updateGeometry()
        self.update()

    def swatch(self) -> Optional[QColor]:
        return self._muestra

    def _lado(self) -> int:
        return max(7, int(self.fontMetrics().ascent() * 0.8))

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if self._separated:
            painter = QPainter(self)
            # Its own text's colour: the secondary grey its style gives it.
            painter.setPen(self.palette().color(self.foregroundRole()))
            zona = self.contentsRect()
            painter.drawText(QRectF(zona.left(), zona.top(), self._separator_width(),
                                    zona.height()),
                             Qt.AlignmentFlag.AlignCenter, "·")
            painter.end()
        if self._muestra is None:
            return
        lado = self._lado()
        zona = self.contentsRect()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(self._borde, 1.0) if self._borde is not None
                       else Qt.PenStyle.NoPen)
        painter.setBrush(self._muestra)
        painter.drawRoundedRect(
            QRectF(zona.left() + 0.5, zona.center().y() - lado / 2 + 0.5, lado, lado), 2, 2)
        painter.end()


class HelpMark(QWidget):
    """A small «?» in a ring beside a choice: what its options are, under
    the pointer or on a click. Drawn, as tall as the letter beside it."""

    def __init__(self, palette: Palette, text: str, parent=None):
        super().__init__(parent)
        self._p = palette
        self._font = ui_font(theme.METRICS.small_pt, QFont.Weight.DemiBold)
        side = QFontMetrics(ui_font(theme.METRICS.base_pt)).height()
        self.setFixedSize(side, side)
        self.setToolTip(text)
        self.setCursor(Qt.CursorShape.WhatsThisCursor)
        self.setAccessibleName(text)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            QToolTip.showText(self.mapToGlobal(self.rect().bottomLeft()), self.toolTip(), self)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        ring = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        painter.setPen(QPen(self._p.q("muted"), 1.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(ring)
        painter.setFont(self._font)
        painter.drawText(ring, int(Qt.AlignmentFlag.AlignCenter), "?")
        painter.end()


class Button(QPushButton):
    """The interface's push button: one line while it fits, its words on
    more lines when the row is narrower.

    With the largest font, «Leer con permisos de administrador» was wider
    than a notice at the narrowest window, and a push button never shrinks
    below its text. `text()` gives the whole text, however it is broken.
    """

    def __init__(self, text: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._whole = ""
        self._lines = 1
        # Below its one line's width when it has to: a push button's own
        # policy never shrinks. Its height is its lines'.
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802
        self._whole = text or ""
        self._lines = 1
        super().setText(self._whole)
        self.updateGeometry()

    def text(self) -> str:
        return self._whole

    def _letter(self) -> QFontMetrics:
        """The letter it is drawn with. One that can be on is semibold while
        it is (`:checked` in the style sheet), which its font doesn't say: it
        always has that room, so it isn't cut nor moves the rest."""
        if not self.isCheckable():
            return self.fontMetrics()
        font = QFont(self.font())
        font.setWeight(QFont.Weight.DemiBold)
        return QFontMetrics(font)

    def _size_for(self, lines: list[str]) -> QSize:
        from PySide6.QtWidgets import QStyleOptionButton

        metrics = self._letter()
        option = QStyleOptionButton()
        self.initStyleOption(option)
        option.text = "\n".join(lines)
        inside = QSize(max((metrics.horizontalAdvance(line) for line in lines), default=0),
                       metrics.height() * max(1, len(lines)))
        return self.style().sizeFromContents(
            QStyle.ContentsType.CT_PushButton, option, inside, self)

    def _lines_for(self, width: int) -> list[str]:
        """The text broken by words so that it fits in `width` pixels."""
        words = self._whole.split()
        if not words or self._size_for([self._whole]).width() <= width:
            return [self._whole]
        room = width - self._size_for([""]).width()
        metrics = self._letter()
        lines: list[str] = []
        for word in words:
            if lines and metrics.horizontalAdvance(f"{lines[-1]} {word}") <= room:
                lines[-1] = f"{lines[-1]} {word}"
            else:
                lines.append(word)
        return lines

    def _height(self) -> int:
        lines = [self._whole] if self._lines == 1 else ["x"] * self._lines
        return self._size_for(lines).height()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self._size_for([self._whole]).width(), self._height())

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        widest = max(self._whole.split() or [""], key=self.fontMetrics().horizontalAdvance)
        return QSize(self._size_for([widest]).width(), self._height())

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        lines = self._lines_for(self.width())
        shown = "\n".join(lines)
        if super().text() != shown:
            super().setText(shown)
        if len(lines) != self._lines:
            self._lines = len(lines)
            self.updateGeometry()


class FoldButton(QPushButton):
    """A fold's button: its title cut with an ellipsis where it doesn't fit,
    whole on hover. A long one («6 interfaces virtuales: …») set the width of
    the page in a narrow window."""

    def __init__(self) -> None:
        super().__init__("")
        self._full = ""
        self.setProperty("fold", True)
        # Below its preferred width: a QPushButton's own policy won't shrink.
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def full_text(self) -> str:
        return self._full

    def set_full_text(self, text: str) -> None:
        if text != self._full:
            self._full = text
            self._elide()
            self.updateGeometry()

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        hint = super().minimumSizeHint()
        return QSize(min(hint.width(), self.fontMetrics().horizontalAdvance("▸ …") + 16),
                     hint.height())

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.fontMetrics().horizontalAdvance(self._full) + 16,
                     super().sizeHint().height())

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        shown = self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideRight,
                                              max(self.width() - 12, 1))
        if self.text() != shown:
            self.setText(shown)
        self.setToolTip(self._full if shown != self._full else "")


class Plegable(QWidget):
    """Un bloque que nace cerrado: un renglón que lo nombra y lo abre.

    Para lo que hay que tener y casi nadie mira —los identificadores PCI de
    una gráfica, la firma CPUID—. Sigue estando a un clic, pero no se lleva
    media tarjeta por delante de lo que sí se mira.
    """

    def __init__(self, titulo: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._title = titulo
        columna = QVBoxLayout(self)
        columna.setContentsMargins(0, 0, 0, 0)
        columna.setSpacing(theme.METRICS.grid_vspace)

        self.boton = FoldButton()
        self.boton.setObjectName("TextButton")
        self.boton.setFlat(True)
        self.boton.setCursor(Qt.CursorShape.PointingHandCursor)
        self.boton.clicked.connect(lambda: self.set_abierto(not self.abierto()))
        fila = QHBoxLayout()
        fila.setContentsMargins(0, 0, 0, 0)
        fila.addWidget(self.boton)
        fila.addStretch(1)
        columna.addLayout(fila)

        self._caja = QWidget()
        self.body = QVBoxLayout(self._caja)
        self.body.setContentsMargins(0, 0, 0, 0)
        columna.addWidget(self._caja)
        self.set_abierto(False)

    def set_title(self, title: str) -> None:
        if title != self._title:
            self._title = title
            self.set_abierto(self.abierto())

    def abierto(self) -> bool:
        return not self._caja.isHidden()

    def set_abierto(self, abierto: bool) -> None:
        self._caja.setVisible(abierto)
        self.boton.set_full_text(f"{'▾' if abierto else '▸'} {self._title}")
        self.updateGeometry()


class Divider(QFrame):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("Divider")
        self.setFixedHeight(1)


# --------------------------------------------------------------------------
# rejilla de campos
# --------------------------------------------------------------------------


# A value of a name-and-value table takes the lines it needs: it goes down a
# line, never cut. (A limit only so the measure has an end.)
VALUE_LINES = 1000
# Below this many characters of room for its values, a table puts each name
# above its value: with the largest font in a narrow window, the names took
# half the card and «Linux 7.3.5-2-cachyos» was broken in three.
VALUE_MIN_CHARACTERS = 18


class InfoGrid(QWidget):
    """Filas de nombre y valor, con los valores en tipografía monoespaciada
    para que las cifras queden alineadas al refrescar."""

    # Alguien ha pulsado el candado de un campo que falta por permisos.
    locked_clicked = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._filas: dict[str, int] = {}
        self._candados: dict[str, "LockMark"] = {}
        # Dos estados de cada fila, y de los dos sale qué se ve (`_mostrar`):
        # si está escondida entera y si su valor lo guarda un permiso.
        self._ocultas: set[str] = set()
        self._bloqueadas: set[str] = set()
        m = theme.METRICS
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(m.grid_hspace)
        self._grid.setVerticalSpacing(m.grid_vspace)
        self._grid.setColumnStretch(1, 1)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self._values: dict[str, ElidingLabel] = {}
        self._names: dict[str, ElidingLabel] = {}
        self._rows = 0
        # Each name above its value, where the values have no room beside.
        self._stacked = False

    def _place(self, name: str) -> None:
        """Put a row's widgets where the current arrangement wants them."""
        row = self._filas[name]
        widgets = [(self._names[name], Qt.AlignmentFlag.AlignTop),
                   (self._values[name], Qt.AlignmentFlag(0))]
        if (candado := self._candados.get(name)) is not None:
            widgets.append((candado, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter))
        for widget, _alignment in widgets:
            self._grid.removeWidget(widget)
        name_label, value = widgets[0][0], widgets[1:]
        if self._stacked:
            self._grid.addWidget(name_label, 2 * row, 0, 1, 2, Qt.AlignmentFlag.AlignTop)
            for widget, alignment in value:
                self._grid.addWidget(widget, 2 * row + 1, 0, 1, 2, alignment)
        else:
            self._grid.addWidget(name_label, row, 0, Qt.AlignmentFlag.AlignTop)
            for widget, alignment in value:
                self._grid.addWidget(widget, row, 1, alignment)

    def width_beside(self) -> int:
        """The least width that leaves the values room beside their names; 0
        with no row to show."""
        names = [label.sizeHint().width() for name, label in self._names.items()
                 if name not in self._ocultas]
        if not names:
            return 0
        sample = next(iter(self._values.values()))
        return (max(names) + self._grid.horizontalSpacing()
                + sample.fontMetrics().averageCharWidth() * VALUE_MIN_CHARACTERS)

    def _wants_stacked(self, width: int) -> bool:
        return width < self.width_beside()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        stacked = self._wants_stacked(event.size().width())
        if stacked != self._stacked:
            self._stacked = stacked
            for name in self._filas:
                self._place(name)

    def add(self, name: str, value: str = "—", tooltip: str = "") -> ElidingLabel:
        name_label = ElidingLabel(name)
        name_label.setObjectName("FieldName")
        name_label.setFont(ui_font(theme.METRICS.small_pt))

        value_label = ElidingLabel(value)
        value_label.setObjectName("FieldValue")
        value_label.setFont(value_font())
        value_label.hacer_copiable()
        # In a narrow window with a large font a value goes down a line
        # instead of being cut: «Linux 7.…» said nothing.
        value_label.permitir_lineas(VALUE_LINES)

        # Sin altura mínima, el layout comprime la tarjeta con más filas para
        # igualar la de al lado y las filas acaban solapándose.
        line_height = max(name_label.fontMetrics().height(), value_label.fontMetrics().height())
        name_label.setMinimumHeight(line_height)
        value_label.setMinimumHeight(line_height)

        if tooltip:
            name_label.setToolTip(tooltip)

        self._values[name] = value_label
        self._names[name] = name_label
        self._filas[name] = self._rows
        self._rows += 1
        self._place(name)
        return value_label

    def set_locked(self, name: str, color: str, tooltip: str = "") -> None:
        """El cuarto estado de un campo: está, y lo guarda un permiso.

        Los otros tres ya existían: el dato, el guion de «no lo sé» y el campo
        escondido y nombrado al pie porque no existe. Un dato que falta por
        permisos salía con el mismo guion que uno que no se pudo leer, y no
        son lo mismo: este tiene arreglo, y el arreglo es pulsar aquí.
        """
        label = self._values.get(name)
        if label is None:
            return
        candado = self._candados.get(name)
        if candado is None:
            candado = LockMark(color, max(10, label.fontMetrics().ascent()))
            candado.hacer_pulsable()
            candado.clicked.connect(self.locked_clicked)
            candado.hide()
            self._candados[name] = candado
            self._place(name)
        candado.setToolTip(tooltip)
        self._bloqueadas.add(name)
        label.set_full_text("")
        self._mostrar(name)

    def is_locked(self, name: str) -> bool:
        return name in self._bloqueadas

    def value_label(self, name: str) -> ElidingLabel:
        return self._values[name]

    def is_blank(self, name: str) -> bool:
        """The row holds a dash, not a value nor a padlock."""
        label = self._values.get(name)
        return (label is not None and name not in self._bloqueadas
                and label.full_text() == "—")

    def set(self, name: str, value: str, tooltip: Optional[str] = None) -> None:
        label = self._values.get(name)
        if label is None:
            return
        if name in self._bloqueadas:
            self._bloqueadas.discard(name)
            self._mostrar(name)
        label.set_full_text(value)
        if tooltip:
            label.setToolTip(f"{value}\n\n{tooltip}" if value else tooltip)

    def set_report_text(self, name: str, text: str) -> None:
        """What the report writes for a row's value, where the window leaves
        part of it for hovering; "" for the same as the window."""
        if (label := self._values.get(name)) is not None:
            label.setProperty("report_text", text)

    def set_old(self, name: str, copied_as: str = "") -> None:
        """Grey a row's value that isn't of now, a clock at rest, which keeps
        the last one measured, and say so in what is copied of it; "" for one
        of now. Before its `set`: the same figure may be of now again, and
        its old tooltip would stay."""
        label = self._values.get(name)
        if label is None:
            return
        label.copied_as = copied_as
        old = bool(copied_as)
        # Only when it changes, as polishing costs.
        if bool(label.property("resting")) != old:
            label.setToolTip("")
            label.setProperty("resting", old)
            label.style().unpolish(label)
            label.style().polish(label)

    def set_name_text(self, name: str, text: str) -> None:
        """What the row added as `name` is called on screen, for a datum
        whose name depends on what it holds; it's still found by `name`."""
        label = self._names.get(name)
        if label is not None and label.full_text() != text:
            label.set_full_text(text)

    def set_visible(self, name: str, visible: bool) -> None:
        """Esconde o enseña una fila entera, nombre incluido.

        Se ocultan, no se destruyen: crear widgets en cada muestreo es lo que
        hacía crecer la memoria medio megabyte por minuto. Y el candado se
        va con la fila: escondida, no queda suelto en la tarjeta.
        """
        if name not in self._names:
            return
        if visible:
            self._ocultas.discard(name)
        else:
            self._ocultas.add(name)
        self._mostrar(name)

    def _mostrar(self, name: str) -> None:
        """Lo que se ve de la fila, sacado de sus dos estados.

        Cada widget se toca solo si cambia (`setVisible` no hace nada si ya
        está así): quien rellena la tarjeta en cada muestreo no la recoloca
        si nada ha cambiado.
        """
        fila = name not in self._ocultas
        bloqueada = name in self._bloqueadas
        self._names[name].setVisible(fila)
        self._values[name].setVisible(fila and not bloqueada)
        if (candado := self._candados.get(name)) is not None:
            candado.setVisible(fila and bloqueada)

    def reset(self) -> None:
        clear_layout(self._grid)
        self._values.clear()
        self._names.clear()
        self._filas.clear()
        self._candados.clear()
        self._ocultas.clear()
        self._bloqueadas.clear()
        self._rows = 0
        self._stacked = False


# --------------------------------------------------------------------------
# gráfica
# --------------------------------------------------------------------------


def _rango_redondo(low: float, high: float) -> tuple[float, float]:
    """Redondea los extremos del eje a cifras que no bailen.

    Es lo que de verdad quita el tirón. Ajustar el eje al milímetro de lo
    medido significa moverlo en cuanto una muestra sube medio grado, y cada
    movimiento reescala la curva entera. Redondeando a pasos legibles, una
    temperatura que va de 45 a 52 se dibuja con el mismo eje todo el rato y
    la gráfica solo se reajusta cuando de verdad cambia el orden de magnitud.

    No se recorta nada: el redondeo siempre va hacia fuera.
    """
    span = high - low
    if span <= 0:
        return low, high
    # Un paso de la familia 1-2-5 por década, que es la que se lee sin pensar.
    import math
    decada = 10 ** math.floor(math.log10(span))
    for multiplo in (1, 2, 5, 10):
        paso = decada * multiplo
        if span / paso <= 4:
            break
    return math.floor(low / paso) * paso, math.ceil(high / paso) * paso


def curva_suave(points, cerrar_en=None) -> QPainterPath:
    """Una polilínea convertida en curva, sin inventarse lo que no midió.

    Unir las muestras con rectas deja una línea de sierra que cansa de mirar,
    sobre todo con el muestreo a un segundo. La curva se traza con el método
    de Catmull-Rom, que pasa por todos los puntos —eso no es negociable: son
    lecturas, no una tendencia—, y con los tiradores recortados para que no
    se salga por arriba ni por abajo de lo que hay medido.

    Sin ese recorte, una curva entre dos valores iguales y un tercero más alto
    se abomba por encima del máximo, y quien lo mira ve un pico de temperatura
    que nunca ocurrió.

    `cerrar_en` es la y donde bajar al terminar, para el relleno bajo la línea.
    """
    if len(points) < 2:
        camino = QPainterPath(points[0]) if points else QPainterPath()
        return camino

    inicio = QPointF(points[0].x(), cerrar_en) if cerrar_en is not None else points[0]
    camino = QPainterPath(inicio)
    if cerrar_en is not None:
        camino.lineTo(points[0])

    for i in range(len(points) - 1):
        c1, c2 = _handles(points, i)
        camino.cubicTo(c1, c2, points[i + 1])

    if cerrar_en is not None:
        camino.lineTo(points[-1].x(), cerrar_en)
        camino.closeSubpath()
    return camino


def _handles(points, i: int) -> tuple[QPointF, QPointF]:
    """The two handles of `curva_suave`'s piece from point `i` to the next."""
    p0 = points[i - 1] if i else points[0]
    p1, p2 = points[i], points[i + 1]
    p3 = points[i + 2] if i + 2 < len(points) else p2

    c1 = QPointF(p1.x() + (p2.x() - p0.x()) / 6.0,
                 p1.y() + (p2.y() - p0.y()) / 6.0)
    c2 = QPointF(p2.x() - (p3.x() - p1.x()) / 6.0,
                 p2.y() - (p3.y() - p1.y()) / 6.0)
    # The handles can't leave the piece's heights: that is what keeps a peak
    # from being made up between two equal readings.
    top, bottom = min(p1.y(), p2.y()), max(p1.y(), p2.y())
    c1.setY(max(top, min(bottom, c1.y())))
    c2.setY(max(top, min(bottom, c2.y())))
    return c1, c2


def curve_height_at(points, x: float) -> float:
    """The height of `curva_suave(points)` where it crosses `x`: where the
    curve meets a chart's right edge while it glides in.

    Searched from the end: it runs at every frame, and the edge is in the
    last piece."""
    i = next((n for n in range(len(points) - 2, 0, -1) if points[n].x() < x), 0)
    p1, p2 = points[i], points[i + 1]
    c1, c2 = _handles(points, i)

    def at(t: float, a: float, b: float, c: float, d: float) -> float:
        u = 1.0 - t
        return u * u * u * a + 3 * u * u * t * b + 3 * u * t * t * c + t * t * t * d

    # Its x grows with t within a piece: halving finds the crossing.
    xs = (p1.x(), c1.x(), c2.x(), p2.x())
    low, high = 0.0, 1.0
    for _halving in range(24):
        middle = (low + high) / 2
        if at(middle, *xs) < x:
            low = middle
        else:
            high = middle
    return at((low + high) / 2, p1.y(), c1.y(), c2.y(), p2.y())


def from_the_right(left: float, width: float, capacity: int,
                   points: int) -> tuple[float, float]:
    """Where a chart's first point goes and the step between points.

    The step is set by how many points fit, not by how many there are: a
    chart that is filling grows from the right at its final step, instead
    of every point moving over with each new one until it is full.
    """
    step = width / max(1, capacity - 1)
    return left + width - (points - 1) * step, step


def glide_offset(phase: float, step: float) -> tuple[int, float]:
    """How far right of its place a curve `step` pixels a sample still is at
    `phase`: whole pixels and the fraction left. A whole step when a sample
    has just come, nothing at rest, and in between it moves a whole pixel at
    a time. The fraction stays the same through the sample: the curve is
    drawn once and placed, and repainted only when it reaches another pixel.
    A quarter of a pixel at a time drew up to four images a sample and
    repainted up to thirty times a second.

    A new point comes in from beyond the right edge over the interval, and
    the oldest goes out by the left: there is never a gap at either edge, at
    the price of the curve's end being one sample behind its figure.
    """
    if phase >= 1.0:
        return 0, 0.0
    fraction = step % 1.0
    return round(step - round(phase * step) - fraction), fraction


def once_per_snapshot(record):
    """For a page's `record`: the window and the page's own `apply` both call
    it, and a snapshot's points go into the charts once."""
    @functools.wraps(record)
    def record_once(page, snapshot) -> None:
        if getattr(page, "_recorded", None) is snapshot:
            return
        page._recorded = snapshot
        record(page, snapshot)
    return record_once


class CurveImages:
    """A curve already drawn at each sub-pixel position it can sit at.

    Tracing a smooth antialiased curve is what costs; placing an image is a
    hundredth of it. Each position is drawn once per sample and placed in
    every frame, and with a new sample (`renew`) the last one's images are
    drawn on again instead of allocated.
    """

    def __init__(self) -> None:
        # key -> (size, image); size is (width, height, scale), logical.
        self._drawn: dict[tuple, tuple[tuple, QPixmap]] = {}
        self._spare: dict[tuple, list[QPixmap]] = {}

    def image(self, key: tuple, size: tuple, draw) -> QPixmap:
        """The image for `key`; `draw(painter)` paints it the first time."""
        drawn = self._drawn.get(key)
        if drawn is None:
            drawn = self._drawn[key] = (size, self._draw(size, draw))
        return drawn[1]

    def renew(self) -> None:
        """A new sample: what was drawn is only room to draw on. Room of
        another size (the widget resized) is let go."""
        self._spare = {}
        for size, image in self._drawn.values():
            self._spare.setdefault(size, []).append(image)
        self._drawn = {}

    def forget(self) -> None:
        self._drawn, self._spare = {}, {}

    def _draw(self, size: tuple, draw) -> QPixmap:
        spare = self._spare.get(size)
        if spare:
            image = spare.pop()
        else:
            width, height, scale = size
            image = QPixmap(max(1, round(width * scale)), max(1, round(height * scale)))
            image.setDevicePixelRatio(scale)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            draw(painter)
        finally:
            painter.end()
        return image


def follow_charts(history: Optional[ChartHistory], charts: dict) -> None:
    """Each chart of `charts` ({name: chart}) draws what `history` keeps
    under its name; without one (a page built alone), its own."""
    if history is not None:
        for name, chart in charts.items():
            chart.follow(history, name)


class _OpenMark(QWidget):
    """⤢ at the top right of a chart's card, level with its big figure,
    while the pointer is over the card: a click opens the chart big. On the
    chart it covered the end of the curve, what is happening now. Drawn in
    lines, not a glyph: not every font has it. Clicks go through it to the
    card."""

    SIDE = 10

    def __init__(self, palette: Palette, parent: QWidget,
                 level_with: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._p = palette
        self._level_with = level_with
        self.setFixedSize(self.SIDE + 2, self.SIDE + 2)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()

    def place(self) -> None:
        """At the card's right edge, inside its padding, and level with
        `level_with` (a tile's big figure, a card's title); with the card's
        top when there is none to see."""
        host = self.parentWidget()
        layout = host.layout()
        margins = layout.contentsMargins() if layout is not None else QMargins()
        top = margins.top()
        beside = self._level_with
        if beside is not None and beside.isVisibleTo(host):
            middle = beside.mapTo(host, beside.rect().center()).y()
            top = max(0, middle - self.height() // 2)
        self.move(host.width() - margins.right() - self.width(), top)
        self.raise_()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(self._p.q("muted"), 1.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        rect = QRectF(1, 1, self.SIDE, self.SIDE)
        low, high = rect.bottomLeft(), rect.topRight()
        head = self.SIDE * 0.4
        painter.drawLine(low, high)
        painter.drawLine(high, high + QPointF(-head, 0))
        painter.drawLine(high, high + QPointF(0, head))
        painter.drawLine(low, low + QPointF(head, 0))
        painter.drawLine(low, low + QPointF(0, -head))
        painter.end()


class Sparkline(QWidget):
    """Serie temporal compacta: relleno de área, línea y punto en el extremo.

    Con el ratón encima se puede leer cualquier punto de la curva, no solo el
    último. Una gráfica de este tamaño enseña la forma (si hubo un pico, si se
    mantiene plana) pero el pico sin su cifra deja a medias: se ve que pasó
    algo y no cuánto. Con el cursor aparece la guía, el valor y hace cuánto fue.
    """

    # It shows another stretch of time (`seconds_shown`).
    span_changed = Signal()

    def __init__(self, palette: Palette, capacity: int = 90, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._p = palette
        self._capacity = capacity
        # Its points live in a history (`charts.ChartHistory`), its own until
        # a page has it follow the window's (`follow`), which outlives the
        # pages. What it shows of it, copied at each change: one point more
        # than it shows, the one going out by the left while the newest comes
        # in by the right (`glide_offset`).
        self._history = ChartHistory()
        self._chart = "chart"
        self._history.watch(self._chart, self._told)
        self._values: list[float] = []
        self._shown: Optional[Shown] = None
        # The range the page fixed when it built the chart, until its
        # history says another.
        self._floor: Optional[float] = None
        self._ceiling: Optional[float] = None
        self._hover: Optional[int] = None
        self._formatter = None
        self._peak_figure = True
        self._marked = False
        # The guides (`set_guides`): what writes their figures, the column
        # these take on the left, and the ones drawn now with their axis.
        self._guide_figure = None
        self._guide_widest = None
        # What is read of its values (`render.shown_unit`), where its scale is
        # the one of a part's page (`charts.guided_ends`); None on Home.
        self._guide_shown: Optional[Callable[[], tuple[float, float]]] = None
        self._guide_room = 0.0
        self._guide_under = 0
        self._guides: Optional[tuple[tuple, list]] = None
        self._guide_image: Optional[QPixmap] = None
        # Whether the scale of now is one with guides (`_guided_scale`).
        self._guided = False
        self._interval_s = 1.0
        # How far it has gone toward the next sample, from 0 to 1: the line
        # glides instead of jumping once a second.
        self._phase = 1.0
        # The vertical scale in use now, not always the one the data asks
        # for: see _escala_visible.
        self._escala: Optional[tuple[float, float]] = None
        # What is drawn, worked out once per sample and size (`_base`).
        # `_version` changes with every datum.
        self._version = 0
        self._cache: Optional[tuple] = None
        # The curve already drawn at each sub-pixel position (`_layer`), for
        # this sample and size.
        self._layers = CurveImages()
        self._layers_key: Optional[tuple] = None
        self.setMinimumHeight(theme.METRICS.chart_height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        # The wheel's stretch (`SPANS`), and what it shows: each point the
        # mean of its stretch of the history on disk, and where the highest
        # sample of all was, with its value.
        self._span = 0
        self._span_peak: Optional[tuple[int, float]] = None
        # How many stretches before now's each of its points is there, how
        # many fit across, and how many seconds each covers (`_read_span`).
        self._span_back: list[int] = []
        self._span_slots = 1
        self._span_width = 1

    # The wheel over a small chart (decided by the author on 13 December):
    # live, then 5, 15 and 30 minutes from the history on disk, each point the
    # mean of its stretch and the peak marked; with the pointer away, live.
    SPANS = (None, 5 * 60, 15 * 60, 30 * 60)
    SPAN_KEYS = {5 * 60: "history.span.5m", 15 * 60: "history.span.15m",
                 30 * 60: "history.span.30m"}

    def _store(self):
        """The window's history on disk, if this chart draws the window's
        charts (`MainWindow.history_store`)."""
        store = getattr(self.window(), "history_store", None)
        charts = getattr(self.window(), "_charts", None)
        if store is None or store.mode == "off" or charts is not self._history:
            return None
        return store

    def wheelEvent(self, event) -> None:  # noqa: N802
        store = self._store()
        if store is None or self.series is None:
            event.ignore()
            return
        if not self._span and self._page_is_on_its_way():
            # Live, and the page brought it under the pointer: it goes on.
            event.ignore()
            return
        if not event.angleDelta().y():
            # Sideways, or a touchpad's gesture that only begins or ends.
            event.setAccepted(bool(self._span))
            return
        towards = -1 if event.angleDelta().y() > 0 else 1
        span = max(0, min(len(self.SPANS) - 1, self._span + towards))
        if span == self._span:
            # Back in time the wheel is the chart's until the pointer leaves,
            # past the longest stretch too: one notch more moved the page.
            event.setAccepted(bool(self._span))
            return
        self._span = span
        self._escala = None
        self._told(new_point=False)
        self.span_changed.emit()
        event.accept()

    def _page_is_on_its_way(self) -> bool:
        """Whether the wheel was moving the page it is in a moment ago."""
        widget = self.parentWidget()
        while widget is not None and not isinstance(widget, ScrollPage):
            widget = widget.parentWidget()
        return widget is not None and widget.on_its_way()

    @property
    def seconds_shown(self) -> float:
        """How far back it goes: the wheel's stretch, or its samples live."""
        return self.span_s or self._capacity * self._interval_s

    @property
    def span_s(self) -> Optional[int]:
        """The wheel's stretch in seconds; None live."""
        return self.SPANS[self._span]

    def _read_span(self) -> list[float]:
        """The stretch's means, from the history on disk: the last run
        without a gap, since a gap can't be drawn here and joining across it
        would make one up. Each goes where its time is, now at the right,
        and the stretches are fixed to the clock (`history_store.read`): the
        curve steps to the left only when a new one starts."""
        from ..history_store import runs

        store, series, span = self._store(), self.series, self.span_s
        self._span_peak, self._span_back = None, []
        if store is None or series is None or span is None:
            return []
        now = time.time()
        read = store.read(series.key, series.unit, now - span, now, self._capacity)
        width = self._span_width = read.width
        slots = self._span_slots = min(span // width + 1, self._capacity)
        found = runs(read.buckets, self._interval_s)
        values: list[float] = []
        highest = -math.inf
        for bucket in found[-1] if found else ():
            # Read from a coarser tier (the minutes, before Silux last
            # opened), one covers several places: its mean is of all of them.
            first = int(now // width) - int(bucket.at // width)
            places = [back for back in range(first, first - int(bucket.span // width), -1)
                      if 0 <= back < slots]
            if places and bucket.high > highest:
                highest = bucket.high
                self._span_peak = (len(values) + len(places) // 2, highest)
            values += [bucket.mean] * len(places)
            self._span_back += places
        return values

    def follow(self, history: ChartHistory, chart: str) -> None:
        """Draw what `history` keeps for `chart` from now on: a chart built
        again finds there the curve the one before it drew."""
        self._history, self._chart = history, chart
        self.destroyed.connect(history.watch(chart, self._told))
        self._phase = 1.0
        self._told(new_point=False)

    def _told(self, new_point: bool) -> None:
        """What it shows changed: a new point, or another series or range."""
        shown = self._history.shown(self._chart)
        another = (shown is None or self._shown is None or (shown.series, shown.since)
                   != (self._shown.series, self._shown.since))
        self._shown = shown
        if another:
            self._escala = None
            self._fit_the_guides()
        if self._span:
            # Back in time with the wheel: still, each point a stretch.
            self._values = self._read_span()
            new_point = False
            self._phase = 1.0
        else:
            self._values = self._history.values(self._chart, self._capacity + 1)
        if shown is not None and shown.limits is not None:
            self._floor, self._ceiling = shown.limits
        if new_point:
            # Gliding, the new point starts beyond the right edge; without
            # smooth motion it is in its place at once.
            self._phase = 0.0 if Glide.on else 1.0
        self._version += 1
        self.update()

    def set_range(self, floor: Optional[float], ceiling: Optional[float]) -> None:
        self._floor, self._ceiling = floor, ceiling
        self._history.set_limits(self._chart, (floor, ceiling))
        self._version += 1

    def set_formatter(self, formatter, interval_s: float = 1.0,
                      peak_figure: bool = True) -> None:
        """How to write the value under the cursor, and how often a sample
        is taken, to say how long ago it was. Without `peak_figure`, the
        peak keeps its mark and no figure beside it."""
        self._formatter = formatter
        self._peak_figure = peak_figure
        self._interval_s = max(0.05, interval_s)
        self._version += 1

    # Home's charts, marked more: taller, a stronger veil and line, and a halo
    # on the peak and on the point of now. Drawn once per sample like the
    # others, so it costs about the same (measured on the mock-ups).
    MARKED_HEIGHT = 1.5
    # The halos' radii, which a marked chart keeps inside its edges.
    END_HALO = 6.5
    PEAK_HALO = 8.0

    def set_marked(self) -> None:
        self._marked = True
        self.setMinimumHeight(round(theme.METRICS.chart_height * self.MARKED_HEIGHT))
        self._version += 1
        self.update()

    # -- guides ----------------------------------------------------------------

    # How strong a guide is: under the axis (`_dibujar_eje`), so it reads as
    # the paper the curve is drawn on.
    GUIDE_ALPHA = 0.17
    # Between a guide's figure and where the curve starts.
    GUIDE_AIR = 6
    # The figures' column takes at most this share of the chart; where they
    # need more (a narrow card, a huge letter), there are no guides.
    GUIDE_MOST_ROOM = 0.25
    # The least from a guide to the next, in lines of its figures' letter.
    GUIDE_LEAST_GAP = 1.4
    # Over the upper guide, inside the chart: a tile's «de 340 W» and the
    # scale's «340 W» under it read as one text (`fit_the_tiles`).
    air_above = 0

    def set_guides(self, figure, widest,
                   shown: Optional[Callable[[], tuple[float, float]]] = None) -> None:
        """The axis from zero to a round figure, with that one, its half and
        the zero in a column on the left where the curve never goes, and two
        quiet lines. `figure(value, unit, top)` writes one of an axis that
        ends at `top`; `widest(unit)`, all it can write in a unit: the column
        keeps the widest, or a new axis would move the curve sideways.

        With `shown`, asked at each sample, the scale is that of a chart on
        its part's page (`charts.guided_ends`)."""
        self._guide_figure, self._guide_widest = figure, widest
        self._guide_shown = shown
        self._fit_the_guides()
        self._version += 1
        self.update()

    def _under_the_guides(self) -> int:
        """Under the zero's line, inside the chart: half of its figure, which
        is centred on it as the other two are on theirs. Only on a part's
        page (`shown` in `set_guides`): Home's keep the axis at their edge."""
        if self._guide_shown is None:
            return 0
        return math.ceil(QFontMetrics(self._guide_font()).capHeight() / 2 + 0.5)

    def around_the_guides(self) -> float:
        """How much of the chart's height isn't its scale's, with guides."""
        return self.PEAK_HALO + self.air_above + self._under_the_guides() + 1

    def big_guides(self) -> Optional[Guides]:
        """The scale of its big view, from zero too, with the room for more
        figures. It outlives this widget: it takes the history's limit of the
        moment, not the chart's. None for a temperature: from zero to 100 °C,
        whether it goes up or down couldn't be seen, which is what the big
        view is opened for."""
        series, figure = self.series, self._guide_figure
        if figure is None or series is None or series.unit == "°C":
            return None
        history, chart, own_page = self._history, self._chart, self._guide_shown is not None

        def limit() -> Optional[float]:
            now = history.shown(chart)
            limits = now.limits if now is not None and now.series == series else None
            return limits[1] if limits else None

        def ends(low: float, high: float, before: Optional[float]):
            if own_page:
                return guided_ends(series.unit, low, high, limit(), before)
            # Home's. A stretch of before can have gone past its end of now.
            return 0.0, max(home_end(series.unit, high, limit(), before), guide_top(high))

        def marks(top: float) -> tuple[float, ...]:
            return five_marks(top, series.unit == "%" or series.unit == "W" and top == limit())
        return Guides(ends, marks, lambda value, top: figure(value, series.unit, top))

    def _fit_the_guides(self) -> None:
        """The figures' column, for this unit and size. Worked out when one
        of them changes: every frame asks for it (`_geometria`)."""
        self._guides = self._guide_image = None
        self._guide_room, self._guide_under = 0.0, 0
        if self._guide_figure is None:
            return
        metrics = QFontMetrics(self._guide_font())
        tall = self.height() - self.around_the_guides()
        if tall / 2 < self.GUIDE_LEAST_GAP * metrics.height():
            # Too low for the three (a tile on a laptop's screen): none.
            return
        # Also with no figures of its own (nothing read, too narrow for
        # them): its axis goes level with the tiles' beside it.
        self._guide_under = self._under_the_guides()
        if self.series is None:
            return
        def room(unit: str) -> int:
            return self.GUIDE_AIR + max((metrics.horizontalAdvance(text) for text
                                         in self._guide_widest(unit)), default=0)
        # On a part's page the four go with guides or none does: the widest of
        # their figures is the one that has to fit, not each its own.
        units = GUIDED_TILE_UNITS if self._guide_shown is not None else (self.series.unit,)
        if max(map(room, units)) <= self.width() * self.GUIDE_MOST_ROOM:
            self._guide_room = float(room(self.series.unit))

    @staticmethod
    def _guide_font() -> QFont:
        return ui_font(max(7, theme.METRICS.small_pt - 2))

    def _guided_top(self, values: list[float]) -> float:
        """Where the axis of one of Home's charts ends (`charts.home_end`)."""
        return home_end(self.series.unit, max(values), self._ceiling,
                        self._escala[1] if self._escala is not None else None)

    def _guided_scale(self, values: list[float]) -> Optional[tuple[float, float]]:
        """The axis of a chart with guides, or None where its points can't
        have one from zero."""
        if self._guide_shown is None:
            return 0.0, self._guided_top(values)
        before = self._escala[1] if self._guided and self._escala is not None else None
        return guided_ends(self.series.unit, min(values), max(values), self._ceiling,
                           before, self._guide_shown())

    def _guides_of(self, base: Optional[dict]) -> list[tuple[float, str, QPointF]]:
        """Each guide's height, its figure and where that goes: the top, half
        and the zero, which is the axis' own line. Kept until the axis or the
        size changes: at rest a frame only draws them."""
        if not self._guide_room or not self._values:
            return []
        low, top = base["escala"] if base is not None else self._escala_visible(self._values)
        if not self._guided:
            return []
        key = (low, top, self.width(), self.height())
        if self._guides is not None and self._guides[0] == key:
            return self._guides[1]
        rect, found = self._recuadro(), []
        metrics = QFontMetrics(self._guide_font())
        for share in (1.0, 0.5, 0.0):
            y = rect.bottom() - share * rect.height()
            text = self._guide_figure(low + (top - low) * share, self.series.unit, top)
            # In the middle of its line by its digits, not by the letter's
            # box; the ends', inside the chart.
            above = y + metrics.capHeight() / 2 - metrics.ascent()
            lowest = self.height() - metrics.ascent() - 1
            found.append((y, text, QPointF(0.0, max(0.0, min(lowest, above)))))
        self._guides, self._guide_image = (key, found), None
        return found

    def _guide_figures(self, guides: list[tuple[float, str, QPointF]]) -> QPixmap:
        """The figures' column, already drawn: placing an image is a fraction
        of what laying out three texts costs, and it changes with the axis."""
        scale = self.devicePixelRatioF()
        image = self._guide_image
        if image is not None and image.devicePixelRatio() == scale:
            return image
        image = QPixmap(math.ceil(self._guide_room * scale), math.ceil(self.height() * scale))
        image.setDevicePixelRatio(scale)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        try:
            painter.setPen(self._p.q("muted"))
            painter.setFont(self._guide_font())
            ascent = painter.fontMetrics().ascent()
            for _y, text, place in guides:
                painter.drawText(place + QPointF(0, ascent), text)
        finally:
            painter.end()
        self._guide_image = image
        return image

    def _draw_guides(self, painter: QPainter, base: Optional[dict]) -> None:
        guides = self._guides_of(base)
        if not guides:
            return
        painter.drawPixmap(0, 0, self._guide_figures(guides))
        # One whole device pixel and no antialiasing: at 125 or 150 % the two
        # would come out one crisp and the other blurred. Filled, not stroked:
        # a line costs twenty times as much, and this is in every frame.
        to_screen = painter.deviceTransform()
        scale, shift = to_screen.m22(), to_screen.dy()
        left, colour = self._guide_room, self._p.q("muted", self.GUIDE_ALPHA)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        # The last one is the zero, on the axis.
        for y, _text, _place in guides[:-1]:
            # A hair past the pixel's edge: on it, rounding goes either way.
            top = (math.floor(y * scale + shift) + 0.01 - shift) / scale
            painter.fillRect(QRectF(left, top, self.width() - left, 1.0 / scale), colour)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit_the_guides()

    # -- lectura con el ratón ----------------------------------------------

    def read_across(self, host: QWidget, level_with: Optional[QWidget] = None) -> None:
        """Read the curve anywhere over `host`, the card it is in, by the
        pointer's horizontal position: the curve is a thin strip at the
        bottom of the card, and only over it was hard to find.

        While the pointer is inside the card, moves are heard from the
        application: a label under the pointer doesn't pass them on to the
        card. The ⤢ that says a click opens it big goes on the card, level
        with `level_with`."""
        self._host = host
        host.installEventFilter(self)
        self._mark = _OpenMark(self._p, host, level_with)

    _host: Optional[QWidget] = None
    # The ⤢ on its card while the pointer is over it (`_OpenMark`).
    _mark: Optional[_OpenMark] = None

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        kind = event.type()
        host = self._host
        if host is None:
            return False
        if watched is host and kind == QEvent.Type.Enter:
            QApplication.instance().installEventFilter(self)
            self._show_it_opens()
        elif kind == QEvent.Type.MouseButtonRelease and self._opens_from(watched, event):
            # The whole card opens it, not only the thin strip of the curve.
            # Taken here, so a label that lets the click through to the card
            # doesn't open it twice.
            opener = getattr(self.window(), "open_history", None)
            if opener is not None:
                opener(self)
            return True
        elif watched is host and kind == QEvent.Type.Leave:
            QApplication.instance().removeEventFilter(self)
            self._set_hover(None)
            if self._mark is not None:
                self._mark.hide()
        elif watched is host and kind == QEvent.Type.Resize and self._mark is not None:
            self._mark.place()
        elif (kind == QEvent.Type.MouseMove and watched is not self
              and isinstance(watched, QWidget)
              and (watched is host or host.isAncestorOf(watched))):
            x = self.mapFromGlobal(event.globalPosition()).x()
            self._set_hover(self._index_at(x) if 0 <= x <= self.width() else None)
        return False

    def _set_hover(self, index: Optional[int]) -> None:
        if index != self._hover:
            self._hover = index
            self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        self._set_hover(self._index_at(event.position().x()))

    def leaveEvent(self, event) -> None:  # noqa: N802
        # Into the rest of its card, the card goes on reading.
        if self._host is None or not self._host.underMouse():
            self._set_hover(None)
        # Gone from it, the wheel's stretch goes back to live.
        if self._span:
            self._span = 0
            self._escala = None
            self._told(new_point=False)
            self.span_changed.emit()

    # -- the big view ---------------------------------------------------------

    def opens_history(self) -> bool:
        """Whether a click opens it big: a chart of the window's history,
        with one on disk."""
        return self._store() is not None and self.series is not None

    def _show_it_opens(self) -> None:
        """The hand, the ⤢ and what a click and the wheel do, over the chart
        and its card while a click opens it; the crosshair otherwise."""
        opens = self.opens_history()
        self.setCursor(Qt.CursorShape.PointingHandCursor if opens
                       else Qt.CursorShape.CrossCursor)
        self.setToolTip(_("history.chart.tip") if opens else "")
        host = self._host
        if host is not None:
            if opens:
                host.setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                host.unsetCursor()
            # The card's own tip, if it has one, stays: unless it says what a
            # click does (Home's `click_tip`), which is no longer that.
            otherwise = getattr(host, "click_tip", "")
            if host.toolTip() in ("", _("history.chart.tip"), otherwise):
                host.setToolTip(_("history.chart.tip") if opens else otherwise)
        # Called as the pointer comes in: the card's Leave hides it.
        if self._mark is not None:
            if opens:
                self._mark.place()
                self._mark.show()
            else:
                self._mark.hide()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._show_it_opens()
        super().enterEvent(event)

    def _opens_from(self, watched, event) -> bool:
        """A left click let go anywhere on its card but on something that is
        clicked for itself (a button, a list, the lock)."""
        return (event.button() == Qt.MouseButton.LeftButton and watched is not self
                and isinstance(watched, QWidget)
                and (watched is self._host or self._host.isAncestorOf(watched))
                and not isinstance(watched, (QAbstractButton, QComboBox, LockMark))
                and self.opens_history())

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        """A click opens it big, back in time (`MainWindow.open_history`),
        where the window keeps a history."""
        if event.button() == Qt.MouseButton.LeftButton:
            opener = getattr(self.window(), "open_history", None)
            if opener is not None:
                opener(self)
        super().mouseReleaseEvent(event)

    @property
    def history(self) -> ChartHistory:
        return self._history

    @property
    def formatter(self):
        return self._formatter

    @property
    def interval_s(self) -> float:
        return self._interval_s

    def title(self) -> str:
        """Its card's name: a tile's caption, or a card's title."""
        host = self._host if self._host is not None else self.parentWidget()
        for name in ("caption", "_title_label"):
            label = getattr(host, name, None)
            if isinstance(label, QLabel) and label.text():
                return label.text()
        return ""

    def _geometria(self) -> tuple[float, float]:
        """Dónde empieza la serie y cuánto ocupa cada muestra.

        En un solo sitio a propósito: al pintar y al leer con el cursor hay
        que hacer la misma cuenta, y cuando cada uno la hacía por su lado, el
        cursor señalaba una muestra y la guía se dibujaba sobre otra.
        """
        # Filling from the right over an axis that goes edge to edge
        # (`_dibujar_eje`). A marked chart ends its halo's width before the
        # edge, so that the point of now shows whole.
        halo = self.END_HALO if self._marked else 0.0
        left = 0.5 + self._guide_room
        room = max(1.0, self.width() - 0.5 - left - halo)
        if self._span:
            return from_the_right(left, room, self._span_slots, self._span_slots)
        return from_the_right(left, room, max(1, self._capacity), len(self._values))

    def _place_of(self, index: int) -> int:
        """How many steps from the first place a point goes: in the wheel's
        stretch, by its time."""
        return self._span_slots - 1 - self._span_back[index] if self._span else index

    def _first_shown(self) -> int:
        """The index of the oldest point in sight at rest: the one before it
        is only there to go out by the left while the chart glides."""
        return max(0, len(self._values) - self._capacity)

    def _index_at(self, x: float) -> Optional[int]:
        if len(self._values) < 2 or self.width() <= 1:
            return None
        origin, step = self._geometria()
        index = round((x - origin) / step)
        if self._span:
            back = self._span_slots - 1 - index
            if not self._span_back[-1] <= back <= self._span_back[0]:
                return None
            return min(range(len(self._span_back)), key=lambda i: abs(self._span_back[i] - back))
        # While the chart fills, on the left there is only the axis: no
        # sample to read there.
        if not self._first_shown() <= index < len(self._values):
            return None
        return index

    def _hover_text(self, valor: float, indice: int) -> str:
        cifra = self._formatter(valor) if self._formatter else f"{valor:g}"
        if self._span:
            atras = self._span_back[indice] * self._span_width
        else:
            atras = (len(self._values) - 1 - indice) * self._interval_s
        if atras < 1:
            return _("chart.now").format(cifra=cifra)
        if atras < 60:
            return _("chart.ago.s").format(cifra=cifra, n=f"{atras:.0f}")
        return _("chart.ago.min").format(cifra=cifra, n=f"{atras / 60:.0f}")

    @property
    def series(self) -> Optional[Series]:
        return self._shown.series if self._shown is not None else None

    @property
    def capacity(self) -> int:
        """How many points it shows."""
        return self._capacity

    @property
    def points(self) -> int:
        return len(self._values)

    def add(self, series: Series, value: Optional[float],
            limits: Optional[tuple] = None, at: Optional[int] = None) -> None:
        """A point of `series` from the sample taken `at`, which starts the
        chart over if it is another one, drawn between `limits` when they
        are given (`charts.ChartHistory.add`)."""
        self._history.add(self._chart, series, value, limits, at)

    def advance(self, phase: float) -> bool:
        """Place the chart between the last sample and the next one, and say
        whether it still has to glide.

        The window calls it from one timer for every chart: forty-odd
        timers waking on their own cost more than what is drawn. It repaints
        only when the curve reaches another of its positions, each an image
        drawn once per sample (`_layer`); anything less would be the same
        frame again.
        """
        target = 1.0 if self._span else max(0.0, min(1.0, phase))
        step = self._geometria()[1]
        if target != self._phase and (
                target >= 1.0 or glide_offset(target, step) != glide_offset(self._phase, step)):
            self._phase = target
            self.update()
        return self._phase < 1.0

    def _escala_visible(self, values: list[float]) -> tuple[float, float]:
        """Hasta dónde llega el eje vertical, sin que baile.

        De aquí salía el tirón, y no del deslizamiento: con 90 muestras en 300
        píxeles la línea avanza 3,4 px por segundo, que no se ve. Lo que se
        veía era el eje reajustándose. Ajustarlo al milímetro de lo medido
        significa moverlo en cuanto una muestra sube medio grado, y cada
        movimiento reescala la curva entera de golpe.

        La regla es: si lo que hay que dibujar cabe en el eje que ya está
        puesto, no se toca. Solo se cambia cuando algo se sale —y entonces
        de inmediato, porque encoger un dato para que quepa sería dibujarlo
        donde no está— o cuando sobra tanto hueco que la curva se ha quedado
        aplastada abajo, y eso se corrige poco a poco.
        """
        # Also where its column doesn't fit: the scale can't depend on the width.
        if self._guide_figure is not None:
            ends = self._guided_scale(values)
            if self._guided != (ends is not None):
                # From one kind of axis to the other: nothing to keep.
                self._guided, self._escala = ends is not None, None
            if ends is not None:
                self._escala = ends
                return ends
        suelo = self._floor if self._floor is not None else min(values)
        techo = self._ceiling if self._ceiling is not None else max(values)
        if self._floor is not None and self._ceiling is not None:
            return (suelo, techo) if techo > suelo else (suelo, suelo + 1.0)

        if techo - suelo < 1e-9:
            techo = suelo + 1.0
        margen = (techo - suelo) * 0.12
        suelo, techo = suelo - margen, techo + margen

        previa = self._escala
        if previa is None:
            self._escala = _rango_redondo(suelo, techo)
            return self._escala

        antes_suelo, antes_techo = previa
        if suelo >= antes_suelo and techo <= antes_techo:
            # Cabe. Solo se estrecha si ha quedado ridículamente holgado, y
            # despacio: ahí no hay ninguna lectura en juego, solo el hueco que
            # dejó un pico que ya pasó.
            if (antes_techo - antes_suelo) > (techo - suelo) * 2.5:
                paso = 1 / 12
                self._escala = (antes_suelo + (suelo - antes_suelo) * paso,
                                antes_techo + (techo - antes_techo) * paso)
            return self._escala

        # Algo se sale: el eje crece ya, y redondeado para que aguante.
        self._escala = _rango_redondo(min(suelo, antes_suelo),
                                      max(techo, antes_techo))
        return self._escala

    def _base(self) -> Optional[dict]:
        """Lo que se dibuja, en su sitio de cuando llega la muestra.

        Se calcula una vez por muestra y por tamaño, no en cada fotograma: la
        curva, el área, el pico y dónde va su cifra. Mientras se desliza hacia
        la siguiente muestra, todo eso se dibuja corrido a la izquierda
        (`_desplazamiento`), que es moverlo, no rehacerlo. La escala también se
        decide aquí, una vez por muestra: así se estrecha al mismo ritmo con
        el movimiento fluido que sin él.
        """
        if len(self._values) < 2:
            return None
        clave = (self._version, self.width(), self.height())
        if self._cache is not None and self._cache[0] == clave:
            return self._cache[1]
        rect = self._recuadro()
        values = list(self._values)
        # Back in time with the wheel, the curve is of means and the figure at
        # its peak the highest sample. Where a scale is written beside it,
        # that one has its room in it and its mark at its height: «430 W» sat
        # on a curve of 170, in a scale that ended at 340.
        peak = (self._span_peak if self._span and self._span_peak is not None
                and self._guide_figure is not None else None)
        if self._cache is not None and self._cache[0][0] == self._version:
            low, high = self._cache[1]["escala"]       # el mismo dato, otro tamaño
        else:
            low, high = self._escala_visible([*values, peak[1]] if peak else values)
        origen, step = self._geometria()

        def point(i: int, v: float) -> QPointF:
            y = rect.bottom() - (v - low) / (high - low) * rect.height()
            return QPointF(origen + self._place_of(i) * step,
                           max(rect.top(), min(rect.bottom(), y)))

        points = [point(i, v) for i, v in enumerate(values)]
        marked = list(points)
        if peak:
            marked[peak[0]] = point(*peak)
        base = {"rect": rect, "points": points, "values": values, "escala": (low, high),
                "area": curva_suave(points, cerrar_en=rect.bottom()),
                "linea": curva_suave(points),
                "pico": self._pico(rect, marked, values, (low, high))}
        self._cache = (clave, base)
        return base

    def _desplazamiento(self) -> float:
        """How far right of its place the curve is drawn now: a step when a
        sample has just come, nothing at rest (`glide_offset`)."""
        whole, fraction = self._offset()
        return whole + fraction

    def _offset(self) -> tuple[int, float]:
        return glide_offset(self._phase, self._geometria()[1])

    def _trazado(self) -> Optional[tuple[QRectF, list, list]]:
        """El recuadro, los puntos de la curva tal como se ven y sus valores,
        o nada si no hay curva. Los mismos que se pintan, para quien coloca la
        cifra del pico y quien lo comprueba."""
        base = self._base()
        if base is None:
            return None
        dx = self._desplazamiento()
        return (base["rect"], [QPointF(p.x() + dx, p.y()) for p in base["points"]],
                base["values"])

    def _recuadro(self) -> QRectF:
        # A marked chart leaves room above for the peak's halo, and one with
        # guides for the upper figure and the zero, each level with its line.
        top = self.PEAK_HALO + 0.5 if self._marked or self._guide_room else 3.5
        if self._guide_room:
            top += self.air_above
        return QRectF(self.rect()).adjusted(0.5, top, -0.5, -0.5 - self._guide_under)

    def _dibujar_eje(self, painter: QPainter, rect: QRectF) -> None:
        """La línea de base, de lado a lado, haya las muestras que haya.

        Recién abierta, una ficha tiene la curva en su esquina derecha y el
        resto en blanco: con el eje entero se ve que eso es una gráfica que se
        está llenando y no un hueco.
        """
        painter.setPen(QPen(self._p.q("muted", 0.35), 1.0))
        y = rect.bottom() - 0.5
        painter.drawLine(QPointF(rect.left() + self._guide_room, y), QPointF(rect.right(), y))

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._dibujar_eje(painter, self._recuadro())
        base = self._base()
        # Under the curve, which slides over them: they stay where they are.
        self._draw_guides(painter, base)
        if self._span:
            # The wheel's stretch, small in the corner: it isn't live.
            painter.setFont(ui_font(max(7, theme.METRICS.small_pt - 2)))
            painter.setPen(self._p.q("muted"))
            painter.drawText(QRectF(0, 0, self.width() - 2, self.height()),
                             int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop),
                             _(self.SPAN_KEYS[self.span_s]))

        if base is None:
            painter.end()
            return
        rect, points, values = base["rect"], base["points"], base["values"]
        whole, fraction = self._offset()
        margin = self._layer_margin()
        # Whole pixels only: an image placed between two pixels is resampled,
        # and the line would blur and shimmer as it slides.
        layer = self._layer(base, fraction)
        if self._marked:
            self._draw_layer_to_the_end(painter, layer, base, whole, fraction)
        else:
            if self._guide_room:
                # The oldest point goes out by the left, under the figures.
                painter.setClipRect(QRectF(self._guide_room, 0, self.width(), self.height()))
            painter.drawPixmap(QPointF(whole - margin, 0), layer)
            painter.setClipping(False)
        self._draw_end(painter, points, whole + fraction)

        if self._hover is not None and 0 <= self._hover < len(points):
            painter.translate(whole + fraction, 0)
            self._draw_hover(painter, rect, points[self._hover], values[self._hover])
        painter.end()

    def _draw_layer_to_the_end(self, painter: QPainter, layer: QPixmap, base: dict,
                               whole: int, fraction: float) -> None:
        """A marked chart's curve, cut at the point of now: its series ends
        a halo before the edge, and while it glides the new piece would show
        past the point, ahead of it. The peak's halo, if it reaches past the
        point, is drawn whole."""
        edge = base["points"][-1].x()
        painter.save()
        # Nor over the guides' figures, where the oldest point goes out.
        left = self._guide_room
        painter.setClipRect(QRectF(left, 0, edge - left, self.height()))
        painter.drawPixmap(QPointF(whole - self._layer_margin(), 0), layer)
        painter.restore()
        pico = base["pico"]
        offset = whole + fraction
        if pico is not None and pico["punto"].x() + offset + self.PEAK_HALO > edge:
            painter.save()
            painter.setClipRect(QRectF(edge, 0, self.width() - edge, self.height()))
            painter.translate(offset, 0)
            self._dibujar_pico(painter, pico)
            painter.restore()

    def _draw_end(self, painter: QPainter, points: list, offset: float) -> None:
        """The dot where the line ends, on the right edge: on the newest point
        at rest, and while that one comes in, where the curve crosses the
        edge."""
        edge = points[-1].x()
        height = curve_height_at(points, edge - offset) if offset else points[-1].y()
        painter.setPen(Qt.PenStyle.NoPen)
        if self._marked:
            painter.setBrush(QBrush(self._p.q("accent", 0.22)))
            painter.drawEllipse(QPointF(edge, height), self.END_HALO, self.END_HALO)
        painter.setBrush(QBrush(self._p.q("accent")))
        radius = 3.0 if self._marked else 2.6
        painter.drawEllipse(QPointF(edge, height), radius, radius)

    def _layer_margin(self) -> int:
        """Room on each side of the chart in its image: a step, what slides
        in from the left while the chart glides."""
        return math.ceil(self._geometria()[1]) + 4

    def _layer(self, base: dict, fraction: float) -> QPixmap:
        """The curve, its area and its peak, already drawn `fraction` of a
        pixel to the right: once per sample, size and position, not in every
        frame."""
        scale = self.devicePixelRatioF()
        key = (self._version, self.width(), self.height(), scale)
        if key != self._layers_key:
            self._layers.renew()
            self._layers_key = key
        margin = self._layer_margin()
        size = (self.width() + 2 * margin, self.height(), scale)

        def draw(painter: QPainter) -> None:
            painter.translate(margin + fraction, 0)
            self._draw_curve(painter, base)

        return self._layers.image((fraction,), size, draw)

    def _draw_curve(self, painter: QPainter, base: dict) -> None:
        rect = base["rect"]
        gradient = QLinearGradient(0, rect.top(), 0, rect.bottom())
        gradient.setColorAt(0.0, self._p.q("accent", 0.36 if self._marked else 0.28))
        gradient.setColorAt(1.0, self._p.q("accent", 0.0 if self._marked else 0.02))
        painter.fillPath(base["area"], QBrush(gradient))

        pen = QPen(self._p.q("accent"), 2.0 if self._marked else 1.6)
        if self._marked:
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawPath(base["linea"])

        self._dibujar_pico(painter, base["pico"])

    def hideEvent(self, event) -> None:  # noqa: N802
        # Out of sight its images are only memory; the next paint draws them.
        self._layers.forget()
        self._layers_key = None
        super().hideEvent(event)

    # A peak is marked only if it rises this share of the chart's height
    # above the median of what is in sight: measured on screen, not against
    # its own value, where 0.5 to 1 % of use is a rise of half.
    PEAK_RISE = 0.25
    # The least span a rise is weighed against, by unit. An automatic axis
    # fits its points, so without it a flat line's noise fills the height.
    PEAK_LEAST_SPAN = {"%": 10.0, "°C": 5.0, "W": 5.0, "Hz": 200e6, "MHz": 200.0,
                       "B/s": 100e3}

    def _pico(self, rect: QRectF, points: list, values: list,
              scale: tuple[float, float]) -> Optional[dict]:
        """El punto más alto del tramo que se está viendo, y dónde va su cifra.

        Se ve que la temperatura subió, pero no a cuánto llegó ni cuándo: para
        eso había que estar mirando en ese momento o pasar el ratón buscando a
        ciegas. Es el mismo dato que la columna «Máx» del árbol de sensores,
        puesto donde ocurrió.

        No se marca si el máximo es el último punto —ese ya lleva el suyo, y
        dos círculos juntos se leen como un error—, ni si la curva es
        prácticamente plana. Se decide con cada muestra (`_base`), no en cada
        fotograma: buscar sitio a la cifra recorre la curva entera.
        """
        indice = self._indice_del_pico(scale)
        if indice is None:
            return None
        pico = {"indice": indice, "punto": points[indice], "texto": None, "caja": None}
        if self._formatter is None or not self._peak_figure:
            return pico
        # Back in time, each point is a stretch's mean: the figure is the
        # highest sample there was, not the mean of its stretch.
        texto = self._formatter(self._span_peak[1] if self._span and self._span_peak
                                else values[indice])
        letra = ui_font(max(7, theme.METRICS.small_pt - 2))
        # Enteras, como las del pintor: con las de coma flotante la caja
        # quedaba medio píxel corrida.
        metrica = QFontMetrics(letra)
        caja = self._sitio_de_la_cifra(rect, points, indice,
                                       metrica.horizontalAdvance(texto) + 6, metrica.height())
        # Sin sitio donde no tape la curva, no se pone: el punto hueco sigue
        # marcando dónde fue, y la cifra sale al pasar el ratón.
        if caja is not None:
            pico.update(texto=texto, caja=caja, letra=letra)
        return pico

    def _dibujar_pico(self, painter: QPainter, pico: Optional[dict]) -> None:
        if pico is None:
            return
        punto = pico["punto"]
        painter.setPen(Qt.PenStyle.NoPen)
        if self._marked:
            painter.setBrush(QBrush(self._p.q("accent", 0.22)))
            painter.drawEllipse(punto, self.PEAK_HALO, self.PEAK_HALO)
        # Hueco y no relleno: el punto lleno es «aquí estás ahora», y el pico
        # es otra cosa. Con los dos iguales habría que adivinar cuál es cuál.
        radius = 3.4 if self._marked else 3.0
        painter.setBrush(QBrush(self._p.q("surface")))
        painter.drawEllipse(punto, radius, radius)
        painter.setPen(QPen(self._p.q("accent", 1.0 if self._marked else 0.75),
                            1.8 if self._marked else 1.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(punto, radius, radius)

        caja = pico["caja"]
        if caja is None:
            return
        # La cifra cae a veces sobre el relleno del área, y ahí un texto
        # suelto se pierde: en tema claro el gris sobre el azul aguado no se
        # lee. Lleva detrás el color del panel, igual que la etiqueta del
        # cursor.
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(self._p.q("surface", 0.82)))
        painter.drawRoundedRect(caja, 3, 3)

        painter.setFont(pico["letra"])
        painter.setPen(self._p.q("ink_dim"))
        painter.drawText(caja, int(Qt.AlignmentFlag.AlignCenter), pico["texto"])

    # Lo que la cifra del pico se aparta de la línea, en píxeles.
    AIRE_DEL_PICO = 3.0
    # Y lo más lejos del punto que puede acabar: más allá ya no se lee como suya.
    ALCANCE_DEL_PICO = 48

    @staticmethod
    def _curva_entre(points: list, izquierda: float, derecha: float) -> tuple[float, float]:
        """Entre qué alturas pasa la curva en ese tramo horizontal.

        Por tramos rectos entre muestra y muestra: la curva suavizada se
        separa de ellos menos que el aire que se le deja a la cifra.
        """
        alturas = []
        for a, b in zip(points, points[1:]):
            if b.x() < izquierda or a.x() > derecha:
                continue
            for x in (max(a.x(), izquierda), min(b.x(), derecha)):
                t = (x - a.x()) / (b.x() - a.x()) if b.x() != a.x() else 0.0
                alturas.append(a.y() + (b.y() - a.y()) * t)
        if not alturas:
            return float("inf"), float("-inf")
        return min(alturas), max(alturas)

    def _sitio_de_la_cifra(self, rect: QRectF, points: list, indice: int,
                           ancho: float, alto: float) -> Optional[QRectF]:
        """Dónde cabe la cifra del pico sin montarse en la curva, o nada.

        Encima del punto es donde se lee mejor, pero un pico está por
        definición cerca del techo y ahí casi nunca cabe. Al lado, a su
        altura, solo vale si el pico es una aguja: en una meseta la línea
        sigue ahí y la cifra la tapaba. Así que se prueba cada sitio contra
        la curva de verdad, por este orden: encima, arriba a un lado, al lado,
        y debajo del pico, dentro del área. Si ninguno queda libre, no se pone.
        `dentro` no deja que se salga del cuadro: lo que hace es arrimarla.
        """
        punto = points[indice]
        aire = self.AIRE_DEL_PICO

        def dentro(x: float, y: float) -> Optional[QRectF]:
            x = min(max(x, rect.left() + self._guide_room), rect.right() - ancho)
            if y < rect.top() or y + alto > rect.bottom():
                return None
            return QRectF(x, y, ancho, alto)

        def libre(caja: Optional[QRectF]) -> bool:
            if caja is None:
                return False
            arriba, abajo = self._curva_entre(points, caja.left() - aire, caja.right() + aire)
            # Toda por encima de la línea, o toda por debajo (sobre el área).
            return caja.bottom() + aire <= arriba or caja.top() - aire >= abajo

        candidatos = [dentro(punto.x() - ancho / 2, punto.y() - 5 - alto)]
        # Arriba y a un lado, cada vez un poco más lejos: junto a una aguja
        # la línea todavía está bajando.
        for lejos in range(6, self.ALCANCE_DEL_PICO, 4):
            candidatos += [dentro(punto.x() + lejos, rect.top()),
                           dentro(punto.x() - lejos - ancho, rect.top())]
        candidatos += [dentro(punto.x() + 6, punto.y() - alto / 2),
                       dentro(punto.x() - 6 - ancho, punto.y() - alto / 2),
                       dentro(punto.x() - ancho / 2, punto.y() + 6)]
        return next((caja for caja in candidatos if libre(caja)), None)

    def _indice_del_pico(self, scale: Optional[tuple[float, float]] = None) -> Optional[int]:
        """Where the highest point in sight is, or nothing if there isn't a
        clear one.

        Nothing while there are few samples (at start any rise is "the top so
        far"), when the top is the last point, which has its own dot, and
        when it doesn't rise `PEAK_RISE` of the height over the median.
        `scale` is the axis it is drawn on; by default, the one of now.
        """
        if self._span:
            # The stretch with the highest sample, wherever its mean is;
            # the last point has its own dot.
            if self._span_peak is None or self._span_peak[0] >= len(self._values) - 1:
                return None
            return self._span_peak[0]
        if scale is None:
            base = self._base()
            if base is None:
                return None
            scale = base["escala"]
        values = list(self._values)
        shown = range(self._first_shown(), len(values))
        if len(shown) < 5:
            return None
        index = max(shown, key=values.__getitem__)
        if index >= len(values) - 1:
            return None
        unit = self._shown.series.unit if self._shown is not None else ""
        low, high = scale
        span = max(high - low, self.PEAK_LEAST_SPAN.get(unit, 0.0))
        rise = values[index] - statistics.median(values[n] for n in shown)
        if span <= 0 or rise / span < self.PEAK_RISE:
            return None
        return index

    def _draw_hover(self, painter: QPainter, rect: QRectF,
                    punto: QPointF, valor: float) -> None:
        """La guía vertical, el punto marcado y la cifra que hay debajo."""
        painter.setPen(QPen(self._p.q("muted", 0.55), 1.0, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(punto.x(), rect.top()), QPointF(punto.x(), rect.bottom()))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(self._p.q("surface")))
        painter.drawEllipse(punto, 3.6, 3.6)
        painter.setBrush(QBrush(self._p.q("accent")))
        painter.drawEllipse(punto, 2.4, 2.4)

        texto = self._hover_text(valor, self._hover or 0)
        painter.setFont(ui_font(max(7, theme.METRICS.small_pt - 1)))
        metrica = painter.fontMetrics()
        ancho = metrica.horizontalAdvance(texto) + 8
        alto = metrica.height() + 2

        # La etiqueta se pega al lado que tenga sitio, para no salirse.
        izquierda = punto.x() + 6
        if izquierda + ancho > rect.right():
            izquierda = punto.x() - 6 - ancho
        izquierda = max(rect.left(), izquierda)
        caja = QRectF(izquierda, rect.top(), ancho, alto)

        painter.setBrush(QBrush(self._p.q("surface", 0.92)))
        painter.setPen(QPen(self._p.q("line"), 1.0))
        painter.drawRoundedRect(caja, 3, 3)
        painter.setPen(QPen(self._p.q("ink")))
        painter.drawText(caja, Qt.AlignmentFlag.AlignCenter, texto)


class _Cifra(Label):
    """La cifra de una ficha grande, con su unidad pintada detrás.

    La cifra va a la izquierda, como la etiqueta de debajo, y la unidad
    pegada a ella, en pequeño y en gris. Va pintada y no en otra etiqueta
    para que nada cambie de sitio cuando cambia la cifra: con dos etiquetas,
    o la unidad se movía a cada decena o se quedaba lejos, al otro lado del
    hueco reservado. `text()` es solo la cifra.
    """

    HUECO = 4

    def __init__(self) -> None:
        super().__init__("—")
        self._unidad = ""
        self._fuente_unidad = QFont()
        self._color_unidad = QColor()

    def set_unidad(self, unidad: str, fuente: QFont, color: QColor) -> None:
        self._unidad = unidad
        self._fuente_unidad = fuente
        self._color_unidad = color
        self.updateGeometry()
        self.update()

    # A word in place of the figure («en reposo»): it has no unit.
    palabra = False

    def _con_unidad(self) -> bool:
        return bool(self._unidad) and self.text() != render.DASH and not self.palabra

    def word_font(self) -> QFont:
        """A word in place of the figure, at the figure's size if it fits its
        room and smaller if not, down to the small text's: «Calculando…» at
        figure size didn't fit a narrow tile and came out cut."""
        font = QFont(self.font())
        room = self.contentsRect().width()

        def width(of: QFont) -> float:
            # In fractions: the whole pixels of `horizontalAdvance` round
            # 197.4 down, and the text was then cut by its last letter.
            return QFontMetricsF(of).horizontalAdvance(self.text())

        advance = width(font)
        if room <= 0 or advance <= room:
            return font
        floor = float(theme.METRICS.small_pt)
        size = max(floor, font.pointSizeF() * room / advance)
        font.setPointSizeF(size)
        # Text doesn't shrink exactly in proportion (hinting): half a point
        # at a time until it fits.
        while size > floor and width(font) > room:
            size = max(floor, size - 0.5)
            font.setPointSizeF(size)
        return font

    def ancho_de_la_unidad(self) -> int:
        if not self._unidad:
            return 0
        return self.HUECO + QFontMetrics(self._fuente_unidad).horizontalAdvance(self._unidad)

    def sizeHint(self) -> QSize:  # noqa: N802
        base = super().sizeHint()
        if self._con_unidad():
            base.setWidth(base.width() + self.ancho_de_la_unidad())
        return base

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        base = super().minimumSizeHint()
        if self._con_unidad():
            base.setWidth(base.width() + self.ancho_de_la_unidad())
        elif self.palabra:
            # A word shrinks to fit (`word_font`): it doesn't widen its tile.
            small = QFont(self.font())
            small.setPointSizeF(float(theme.METRICS.small_pt))
            base.setWidth(min(base.width(), QFontMetrics(small).horizontalAdvance(self.text())))
        return base

    def paintEvent(self, event) -> None:  # noqa: N802
        if self.palabra:
            self._paint_word()
            return
        if not self._con_unidad():
            super().paintEvent(event)
            return
        pintor = QPainter(self)
        try:
            medida = QFontMetrics(self.font())
            caja = self.contentsRect()
            linea = caja.top() + (caja.height() - medida.height()) // 2 + medida.ascent()
            pintor.setFont(self.font())
            pintor.setPen(self.palette().color(self.foregroundRole()))
            pintor.drawText(caja.left(), linea, self.text())
            x = caja.left() + medida.horizontalAdvance(self.text()) + self.HUECO
            pintor.setFont(self._fuente_unidad)
            pintor.setPen(self._color_unidad)
            pintor.drawText(x, linea, self._unidad)
        finally:
            pintor.end()

    def _paint_word(self) -> None:
        pintor = QPainter(self)
        try:
            font = self.word_font()
            medida = QFontMetrics(font)
            caja = self.contentsRect()
            texto = medida.elidedText(self.text(), Qt.TextElideMode.ElideRight, caja.width())
            linea = caja.top() + (caja.height() - medida.height()) // 2 + medida.ascent()
            pintor.setFont(font)
            pintor.setPen(self.palette().color(self.foregroundRole()))
            pintor.drawText(caja.left(), linea, texto)
        finally:
            pintor.end()


# The points a tile's chart shows. A tile is narrow (249 px at 1440): with 90
# its curve glided 2.8 px a second, a one-pixel jump every third of a second
# with smooth motion, on CPU, Graphics, Storage and Network alike; with 45,
# 5.6, as Home's wider charts.
TILE_SAMPLES = 45
# How tall the charts of CPU's and Graphics' four tiles are. On a laptop's
# screen, a tile's chart as everywhere; from that page's height (in pixels) up
# they grow, and from the second one, a 1080p screen with its window
# maximised, their scale is so many times a tile's chart: 68 pixels with the
# usual letter and density, where the three figures stand well apart.
GUIDED_TILE_FROM, GUIDED_TILE_FULL, GUIDED_TILE_SCALE = 740, 950, 2.27
# Between the line under a tile's name and its scale's upper figure, in pixels.
GUIDED_TILE_AIR = 5
# What the four draw.
GUIDED_TILE_UNITS = ("%", "Hz", "°C", "W")


def guide_the_tiles(tiles: Iterable["StatTile"], fahrenheit: Callable[[], bool]) -> None:
    """The scale and its guides on the four charts of a part's page: usage,
    clock, temperature (in the unit it is read in) and power."""
    for tile in tiles:
        tile.chart.set_guides(
            lambda value, unit, top: render.axis_figure(value, unit, top, fahrenheit()),
            lambda unit: render.axis_figures(unit, fahrenheit()),
            lambda chart=tile.chart: render.shown_unit(
                chart.series.unit if chart.series else "", fahrenheit()))


def fit_the_tiles(tiles: Iterable["StatTile"], page_height: int) -> None:
    """Their four charts as tall as the page lets them, all alike."""
    one = theme.METRICS.chart_height
    share = (page_height - GUIDED_TILE_FROM) / (GUIDED_TILE_FULL - GUIDED_TILE_FROM)
    share = max(0.0, min(1.0, share))
    for tile in tiles:
        # None where they are as low as everywhere.
        tile.chart.air_above = GUIDED_TILE_AIR if share else 0
        full = GUIDED_TILE_SCALE * one + tile.chart.around_the_guides()
        tile.chart.setMinimumHeight(round(one + (full - one) * share))


class StatTile(Card):
    """Cifra grande con su unidad, una etiqueta y la serie reciente debajo."""

    # Alguien ha pulsado el candado de una cifra que falta por permisos.
    locked_clicked = Signal()
    # The figure isn't of now (`update_value`).
    _old = False

    def __init__(self, label: str, unit: str, palette: Palette, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self.body.setSpacing(3)

        row = QHBoxLayout()
        row.setSpacing(4)
        row.setContentsMargins(0, 0, 0, 0)

        self.value = _Cifra()
        self.value.setObjectName("TileValue")
        self.value.setFont(value_font(theme.METRICS.tile_value_pt, bold=True))
        self.value.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        # La unidad la pinta la cifra (`_Cifra`). Esta etiqueta no se enseña:
        # guarda el texto, y su letra y su color salen de la hoja de estilo.
        self.unit = Label(unit, self)
        self.unit.setObjectName("TileUnit")
        self.unit.hide()
        self._paleta = palette
        self._reservados: tuple[str, ...] = ()

        # El candado de cuando la cifra falta por permisos: a tamaño de
        # cifra, en el sitio de la cifra.
        self.lock = LockMark(palette.info, theme.METRICS.tile_value_pt)
        self.lock.hacer_pulsable()
        self.lock.clicked.connect(self.locked_clicked)
        self.lock.hide()

        row.addWidget(self.lock)
        row.addWidget(self.value)
        row.addStretch(1)
        self._pasar_unidad()

        self.caption = Label(label)
        self.caption.setObjectName("TileLabel")

        # Línea opcional de contexto: sin ella, un "7 W" no dice si está bien.
        self.detail = ElidingLabel("")
        self.detail.setObjectName("Muted")
        self.detail.setFont(ui_font(max(7, theme.METRICS.small_pt - 1)))
        # A sentence («ningún disco publica su temperatura») goes on two
        # lines in a narrow tile before it is cut.
        self.detail.permitir_lineas(2)
        self.detail.hide()

        self.chart = Sparkline(palette, TILE_SAMPLES)
        self.chart.read_across(self, level_with=self.value)

        self.body.addLayout(row)
        self.body.addWidget(self.caption)
        self.body.addWidget(self.detail)
        # At the foot of the tile: the row's charts are level, whether a
        # tile has its line under the name or not.
        self.body.addStretch(1)
        self.body.addWidget(self.chart)
        self.layout().setStretchFactor(self.body, 1)

    def set_unit(self, unit: str) -> None:
        if self.unit.text() != unit:
            self.unit.setText(unit)
            self._pasar_unidad()
            if self._reservados:
                self.reserve(self._reservados)

    def _pasar_unidad(self) -> None:
        """La unidad, con la letra y el color que le da la hoja de estilo
        (`QLabel#TileUnit`), a la cifra que la pinta."""
        self.unit.ensurePolished()
        # Con el peso de la letra normal a mano: la cifra va en negrita y el
        # pintor se lo pasaba a la unidad.
        fuente = QFont(self.unit.font())
        fuente.setWeight(QFont.Weight.Normal)
        self.value.set_unidad(self.unit.text(), fuente,
                              self.unit.palette().color(self.unit.foregroundRole()))

    def reserve(self, texts: Iterable[str]) -> None:
        """Reserva para la cifra el ancho de la más larga de `texts`, lo más
        largo que puede llegar a decir, y el de su unidad.

        Sin reserva, la cifra medía lo que su texto: de «9» a «10» se
        ensanchaba y lo de al lado saltaba diecisiete píxeles cada vez que el
        uso cruzaba una decena. Se mide con la letra de la cifra y no con la
        de la etiqueta, que con un guion es la pequeña.
        """
        self._reservados = tuple(texts)
        metricas = QFontMetrics(value_font(theme.METRICS.tile_value_pt, bold=True))
        ancho = max((metricas.size(0, t).width() for t in self._reservados), default=0)
        ancho += self.value.ancho_de_la_unidad()
        if self.value.minimumWidth() != ancho:
            self.value.setMinimumWidth(ancho)

    def set_label(self, label: str) -> None:
        """Cambia el nombre del recuadro.

        Casi ninguno lo necesita, pero hay uno que mide dos cosas distintas
        según el estado: en una batería, lo que queda de autonomía y lo que
        falta para llenarse no son la misma cifra ni se llaman igual.
        """
        texto = label
        if self.caption.text() != texto:
            self.caption.setText(texto)

    def set_detail(self, text: str, tooltip: str = "", shorter: str = "") -> None:
        """What goes under the figure's name; `shorter`, what it says in a
        tile too narrow for the whole."""
        self.detail.set_shorter(shorter)
        self.detail.set_full_text(text)
        self.detail.setVisible(bool(text))
        if tooltip:
            self._extra_tooltip = tooltip
            self._refresh_tooltip()

    def set_tooltip(self, text: str) -> None:
        """What the figure is, when its name alone doesn't say it; "" clears it."""
        if getattr(self, "_extra_tooltip", "") != text:
            self._extra_tooltip = text
            self._refresh_tooltip()

    def _refresh_tooltip(self) -> None:
        self.setToolTip(getattr(self, "_extra_tooltip", ""))

    def set_locked(self, detalle: str, tooltip: str = "") -> None:
        """La cifra falta por permisos: candado en su sitio, sin unidad.

        El detalle dice «con permisos» y no repite el porqué, que ya está en
        el aviso de la página y en el tooltip.
        """
        self.value.hide()
        self.lock.setToolTip(tooltip)
        self.lock.show()
        self.set_detail(detalle)

    def is_locked(self) -> bool:
        return not self.lock.isHidden()

    def figure_text(self) -> str:
        """The figure as it reads: with its unit only where it is painted."""
        cifra = self.value.text()
        return f"{cifra} {self.unit.text()}" if cifra and self.value._con_unidad() else cifra

    def update_value(self, text: str, word: bool = False, old: bool = False) -> None:
        """The figure; its chart's points come from the charts' history.
        `word` is a state instead of a figure («en reposo»): grey and without
        its unit. `old`, a figure that isn't of now: grey, with its unit."""
        if not self.lock.isHidden():
            self.lock.hide()
            self.value.show()
        if self.value.text() != text or self.value.palabra != word or self._old != old:
            self.value.palabra, self._old = word, old
            self.value.setText(text)
            # The "no datum" dash at the figure's size is a thick bar that
            # doesn't read as a dash, and a row of empty tiles looks crossed
            # out. It is painted at the small text's size and in the grey of
            # what is off, which is what says "nothing here" everywhere else.
            empty = text == render.DASH
            self.value.setFont(
                ui_font(theme.METRICS.small_pt) if empty
                else value_font(theme.METRICS.tile_value_pt, bold=True))
            # A state keeps the figure's size, in the grey of what is off.
            self.value.setObjectName("Muted" if empty or word or old else "TileValue")
            self.value.style().unpolish(self.value)
            self.value.style().polish(self.value)


# --------------------------------------------------------------------------
# matriz de núcleos
# --------------------------------------------------------------------------








# --------------------------------------------------------------------------
# chips y avisos
# --------------------------------------------------------------------------


class ChipRow(QWidget):
    """Lista de etiquetas que salta de línea sola. Qt no trae una disposición
    así, y para el juego de instrucciones (que cambia de largo según la CPU)
    es justo lo que hace falta.

    Pills by default. `as_text`, a page header's labels: secondary text
    separated by «·», all of them in its grey. A bar's legend
    (`swatches`) is always text: its colour square, its name and its figure.
    A pill says «state» or «something to press», and these are neither."""

    def __init__(self, parent: Optional[QWidget] = None, as_text: bool = False):
        super().__init__(parent)
        self._as_text = as_text
        self._column = QVBoxLayout(self)
        self._column.setContentsMargins(0, 0, 0, 0)
        self._column.setSpacing(max(4, theme.METRICS.card_gap - 2))
        self._chips: list[tuple[str, bool]] = []
        self._swatches: list = []
        self._tooltips: list[str] = []
        self._widgets: list[Badge] = []
        self._laid_width = 0
        # El ancho mínimo lo marca la insignia más ancha, no la fila entera:
        # si no, una lista larga impide encoger la ventana.
        self.setMinimumWidth(64)

    def set_chips(self, labels: Iterable[str], highlight_first: bool = False,
                  swatches: Optional[Sequence] = None,
                  tooltips: Optional[Sequence[str]] = None, loud: bool = False) -> None:
        """Pone las insignias. `swatches`: un (color, borde) por insignia, o
        nada; es lo que convierte la fila en la leyenda de una barra.
        `tooltips`: what each one is, on hover ("" for none). `loud`: every
        one in the accent, not only the first."""
        chips = [(str(text), loud or (highlight_first and i == 0))
                 for i, text in enumerate(labels)]
        self._swatches = list(swatches) if swatches is not None else []
        self._tooltips = list(tooltips) if tooltips is not None else []

        # Si solo ha cambiado el texto (el caso normal: una leyenda que sigue a
        # unos valores vivos) se reescriben las insignias que ya existen. Crear
        # widgets nuevos en cada muestreo iba dejando miles vivos: era la fuga
        # que hacía crecer la memoria medio megabyte por minuto.
        if len(chips) == len(self._widgets) and \
                [loud for _descarte, loud in chips] == [loud for _descarte, loud in self._chips]:
            self._chips = chips
            for widget, (text, _tono) in zip(self._widgets, chips):
                if widget.text() != text:
                    if self._swatches:
                        # A legend's figure one digit shorter keeps its width:
                        # the ones after it went back and forth with it.
                        widget.setMinimumWidth(max(widget.minimumWidth(),
                                                   widget.sizeHint().width()))
                    widget.setText(text)
            self._poner_muestras()
            return

        self._chips = chips
        self._laid_width = 0
        self._rebuild()

    def _rebuild(self) -> None:
        clear_layout(self._column)
        self._widgets.clear()
        width = max(self.width(), 64)
        self._laid_width = self.width()

        row: Optional[QHBoxLayout] = None
        used = 0
        for indice, (text, loud) in enumerate(self._chips):
            chip = Badge(text, quiet=not loud, kind=self._kind(indice, loud))
            # Measured with its style's font, not the default one.
            chip.ensurePolished()
            if indice < len(self._swatches):
                # Antes de medirla: la muestra ensancha la insignia.
                chip.set_swatch(*self._swatches[indice])
            self._widgets.append(chip)
            # El hueco entre insignias sigue a la densidad: pegadas unas a
            # otras, una leyenda de tres se lee como una sola etiqueta larga.
            # Header text has its «·» instead, in each label's indent; a
            # legend, without a pill around each item, twice the gap.
            hueco = (0 if self._as_text
                     else 2 * max(6, theme.METRICS.card_gap) if self._swatches
                     else max(6, theme.METRICS.card_gap))
            if self._as_text:
                # Measured with it, as if it went after another: the first
                # of a line loses it below.
                chip.set_separated(True)
            needed = chip.sizeHint().width() + hueco
            if row is None or (used and used + needed > width):
                if row is not None:
                    # Cada fila lleva su muelle, no solo la última: sin él,
                    # las insignias de las filas llenas se repartían por todo
                    # el ancho y solo la de abajo quedaba a la izquierda.
                    row.addStretch(1)
                row = QHBoxLayout()
                row.setSpacing(hueco)
                row.setContentsMargins(0, 0, 0, 0)
                self._column.addLayout(row)
                used = 0
                chip.set_separated(False)
            row.addWidget(chip)
            used += needed
        if row is not None:
            row.addStretch(1)
        self._poner_muestras()

        # Avisar al layout de arriba: al pasar de una fila a dos, esto mide
        # el doble, y si nadie se lo dice sigue repartiendo el sitio de antes.
        # Era lo que dejaba las insignias pintadas encima de la barra hasta
        # que se volvía a mover la ventana.
        self.updateGeometry()

    def _kind(self, index: int, loud: bool) -> Optional[str]:
        """Each label's look: a legend's item, header text, or a pill (None)."""
        if index < len(self._swatches):
            return "LegendItem"
        if self._as_text:
            # All of it in the secondary grey: the accent on its first label
            # singled out «2 × NVMe» or the machine's name for no reason.
            return "HeaderText"
        return None

    def _poner_muestras(self) -> None:
        for indice, widget in enumerate(self._widgets):
            color, borde = (self._swatches[indice] if indice < len(self._swatches)
                            else (None, None))
            widget.set_swatch(color, borde)
            ayuda = self._tooltips[indice] if indice < len(self._tooltips) else ""
            if widget.toolTip() != ayuda:
                widget.setToolTip(ayuda)

    def badges(self) -> tuple[Badge, ...]:
        """Its labels, in order."""
        return tuple(self._widgets)

    def filas(self) -> int:
        """Cuántas líneas de insignias hay montadas ahora mismo."""
        return max(1, self._column.count())

    def alto_de_fila(self) -> int:
        """Lo que mide una fila de insignias, haya o no alguna todavía.

        No vale preguntarle al `sizeHint`: en el primer trazado aún no se han
        creado, devuelve cero y quien reserve sitio a partir de ahí se queda
        corto. La altura sale de la fuente y del relleno, que se saben antes.
        """
        if self._widgets:
            return max(w.sizeHint().height() for w in self._widgets)
        muestra = Badge("Ag", quiet=True, kind="HeaderText" if self._as_text else None)
        alto = muestra.sizeHint().height()
        muestra.deleteLater()
        return alto

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if abs(self.width() - self._laid_width) > 16:
            self._rebuild()
            # Quien nos contenga puede tener que reservar más alto: al pasar
            # de una fila a dos, esto mide el doble.
            if (padre := self.parentWidget()) is not None:
                reservar = getattr(padre, "_reservar_alto", None)
                if reservar is not None:
                    reservar()


# Qué se puede arreglar y qué no. Lo primero va en ámbar y lleva botón cuando
# lo hay; lo segundo, en gris: un hecho del hardware no es una avería. Vive
# aquí, al lado de `Notice`, porque la tabla estaba escrita solo en Gráficos y
# las otras tres páginas que enseñan avisos pintaban de ámbar hasta lo que no
# se puede arreglar: «el hipervisor no expone la frecuencia» salía tan urgente
# como un permiso por dar.
NEED_TONES = {
    Need.ROOT: "action",
    Need.DRIVER: "action",
    Need.DATABASE: "action",
    Need.HARDWARE: "idle",
    # Fixable: installing a package.
    Need.PACKAGE: "action",
    Need.PLATFORM: "idle",
    Need.ERROR: "bad",
    # Tiene arreglo, pero no desde aquí: actualizar el kernel.
    Need.KERNEL: "idle",
}


def tone_for(need) -> str:
    """El color de la banda de un aviso, según se pueda hacer algo o no."""
    return NEED_TONES.get(need, "action")


def notice_label(text: str, name: str) -> QLabel:
    """A line of a notice, in the notice's size, hidden while it says nothing."""
    label = Label(text)
    label.setObjectName(name)
    label.setWordWrap(True)
    label.setFont(ui_font(theme.METRICS.small_pt))
    label.setVisible(bool(text))
    return label


def _says_something(widget: QWidget) -> bool:
    """Whether a folded piece has anything to show: a label with text, or a
    row with a button in it."""
    if widget.isHidden():
        return False
    if isinstance(widget, ElidingLabel):
        return bool(widget.full_text().strip())
    if isinstance(widget, QLabel):
        return bool(widget.text().strip())
    buttons = widget.findChildren(QPushButton)
    return not buttons or any(not b.isHidden() for b in buttons)


class WrappingLine(Label):
    """A label that breaks into lines only when it must: it asks for its
    whole text on one line. A wrapping QLabel asks for a width of its own
    guessing, and beside its buttons it broke with room to spare."""

    def __init__(self, text: str = "", parent: Optional[QWidget] = None):
        super().__init__(text, parent)
        self.setWordWrap(True)

    def sizeHint(self) -> QSize:  # noqa: N802
        # The text's width in fractions of a pixel, rounded up, and one more:
        # its whole pixels fell short by a hair («Faltan 3 datos…» is 366.09
        # px and broke at 367), and Home's line broke in two with room left.
        margins = self.contentsMargins()
        text = math.ceil(QFontMetricsF(self.font()).horizontalAdvance(self.text()))
        width = text + margins.left() + margins.right() + 2 * self.margin() + 1
        return QSize(width, super().sizeHint().height())


def _make_small(button: QPushButton) -> None:
    """A button the height of the line of text beside it: in the line that
    says the detail needs permissions, a full-size button outshone it."""
    button.setProperty("small", True)
    button.setFont(ui_font(theme.METRICS.small_pt))


class _NoticeButtons(FoldingRow):
    """A notice's buttons, beside its line while they fit in a row.

    It always asks for a row's width: folded into a column it asked for one
    button's, its row then gave it only that, and it never unfolded again
    (Home's notice, with «Give permissions» over «More information»)."""

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.row_width(), super().sizeHint().height())


class FoldingNotice(QFrame):
    """A notice in one line: what is happening and the button that deals
    with it, beside «More information», which unfolds the why, the command
    to copy and «Not now» / «Don't show again».

    Three paragraphs and four buttons in each notice took more of a page than
    its data; KDE's inline messages and GNOME's banners are a sentence and an
    action. Nothing folded is lost: it unfolds, and the report says it all
    (`told`).
    """

    def __init__(self, line, tone: str = "warn",
                 parent: Optional[QWidget] = None, line_name: str = "NoticeLine"):
        """`line`: its text, or a label of the page's to take as its line."""
        super().__init__(parent)
        self.setObjectName("Notice")
        # Before Qt applies the style sheet, not to have to repaint by hand.
        self.setProperty("tone", tone)
        m = theme.METRICS

        layout = QVBoxLayout(self)
        layout.setContentsMargins(m.card_pad_h - 2, m.card_pad_v - 4,
                                  m.card_pad_h - 2, m.card_pad_v - 4)
        layout.setSpacing(2)

        if isinstance(line, QLabel):
            self.line = line
        else:
            self.line = WrappingLine(line)
            self.line.setObjectName(line_name)
            self.line.setFont(ui_font(m.small_pt))
        self.line.show()
        self.more = Button(_("notice.more"))
        self.more.setObjectName("TextButton")
        self.more.setFlat(True)
        self.more.setCursor(Qt.CursorShape.PointingHandCursor)
        self.more.clicked.connect(self._toggle)
        self.more.hide()
        _make_small(self.more)
        # Whole, short as it is: the line beside it gives way first.
        # Squeezed, it broke into two lines at one line's height.
        self.more.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        # The line in a plain row and only the buttons in a folding one: a
        # text that wraps inside a `FoldingRow` gets less height than its
        # lines need (docs/pendientes.md). The buttons right after the text,
        # not at the far edge: on a wide screen they ended up a page away.
        self._top = _NoticeButtons()
        self._top.add_widget(self.more)
        self._row = QHBoxLayout()
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.addWidget(self.line)
        self._row.addWidget(self._top, 0, Qt.AlignmentFlag.AlignVCenter)
        self._row.addStretch(1)
        layout.addLayout(self._row)

        self.details = QWidget()
        self._details = QVBoxLayout(self.details)
        self._details.setContentsMargins(0, 4, 0, 0)
        self._details.setSpacing(2)
        self.details.hide()
        layout.addWidget(self.details)

        self._folded: list[QWidget] = []
        # A folded heading that alone is not worth unfolding: it goes to the
        # line's tooltip instead.
        self._heading: Optional[QLabel] = None
        self._open = False
        self._always_open = False

    # The least room its line keeps, in characters, for its buttons to stay
    # whole beside it.
    LINE_LEAST = 24

    def _keep_buttons_whole(self) -> None:
        """The line wraps before a button breaks its words: squeezed alike,
        «Leer con permisos» took two lines beside a text with room to wrap.
        Its buttons in a row while the line keeps enough, then one over the
        other; where not even so, all give way."""
        margins = self.layout().contentsMargins()
        room = self.width() - margins.left() - margins.right() - self._row.spacing()
        least = self.line.fontMetrics().averageCharWidth() * self.LINE_LEAST
        column = max((p.sizeHint().width() for p in self._top._pieces()), default=0)
        most = next((room - buttons for buttons in (self._top.row_width(), column)
                     if room - buttons >= least), 16777215)      # Qt's «no maximum»
        if self.line.maximumWidth() != most:
            self.line.setMaximumWidth(most)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._keep_buttons_whole()

    def event(self, event) -> bool:  # noqa: N802
        # Its buttons come, go and change their text after it is laid out.
        if event.type() == QEvent.Type.LayoutRequest:
            self._keep_buttons_whole()
        return super().event(event)

    def make_inline(self) -> None:
        """No frame and no padding, its buttons right after the text: a page's
        own line of text that can be acted on («the detail needs
        permissions [Read with permissions]»), not a notice of its own."""
        self.setObjectName("InlineNotice")
        self.layout().setContentsMargins(0, 0, 0, 0)

    def set_line(self, text: str) -> None:
        if self.line.text() != text:
            self.line.setText(text)

    def add_button(self, button: QWidget) -> None:
        """A button beside the line, before «More information», no taller
        than the line it sits on."""
        _make_small(button)
        self._top.insert_before(self.more, button)

    def add_detail(self, widget: QWidget) -> None:
        """A piece under «More information»."""
        self._details.addWidget(widget)
        self._folded.append(widget)
        self.update_fold()

    def add_below(self, widget: QWidget) -> None:
        """A piece always in sight under the line: what went wrong the last
        time its button was pressed, which is why it may not work now."""
        self.layout().insertWidget(self.layout().indexOf(self.details), widget)

    def keep_open(self) -> None:
        """Everything in sight and no «More information»: for a result told in
        full, whose line is its headline."""
        self._always_open = True
        self._details.setContentsMargins(0, 0, 0, 0)
        self._top.remove_widget(self.more)
        self.more.setParent(None)
        self.more.deleteLater()
        self.update_fold()

    def update_fold(self) -> None:
        """«More information» only while something is folded; call it after
        changing what the folded pieces say."""
        rest = [w for w in self._folded if w is not self._heading and _says_something(w)]
        if self._always_open:
            self.details.setVisible(bool(rest) or self._heading is not None)
            return
        self.more.setVisible(bool(rest))
        self.details.setVisible(self._open and bool(rest))
        tip = self._heading.text() if self._heading is not None and not rest else ""
        if self.line.toolTip() != tip:
            self.line.setToolTip(tip)

    def _toggle(self) -> None:
        self._open = not self._open
        self.more.setText(_("notice.less" if self._open else "notice.more"))
        self.update_fold()

    def told(self) -> list[QLabel]:
        """Its labels in reading order, folded or not, for the report. The
        first goes in bold."""
        return [self.line] + [w for w in self._folded if isinstance(w, QLabel)]


class Notice(FoldingNotice):
    """Explica un dato que falta. Sustituye a esconder la pestaña entera.

    In sight, `body` (what is happening) with its button; folded, `title`
    (what kind of thing it is), `hint` (why, and what can be done) and
    «Not now» / «Don't show again».

    `tone` decide el color de la banda: no es lo mismo algo que el usuario
    puede arreglar —dar permisos, cargar un módulo— que un hecho del hardware
    que no va a cambiar nunca. Pintar los dos del mismo ámbar convierte «esta
    gráfica no trae sensor de temperatura» en una alarma permanente.

    `action` añade un botón dentro del propio aviso, que es donde hace falta:
    quien lee por qué falta un dato es quien quiere arreglarlo.
    """

    action_clicked = Signal()
    snoozed = Signal()
    dismissed = Signal()

    def __init__(self, title: str, body: str, hint: str = "",
                 parent: Optional[QWidget] = None, tone: str = "warn",
                 action: Optional[str] = None, dismissible: bool = False,
                 fold: bool = True, more: str = ""):
        """`dismissible`: lleva además «Ahora no» y «No volver a mostrar».
        Para los avisos de permisos, que son los que se pueden apartar.
        `fold`: False for a result told in full (a test's), whose title is
        the news: title, body, hint and buttons, one under the other.
        `more`: what explains the line, folded before the hint."""
        if not fold or not body:
            super().__init__(title, tone, parent,
                             line_name="NoticeTitle" if not fold else "NoticeLine")
            self.title = self.line
            self.body = notice_label(body, "NoticeBody")
        else:
            super().__init__(body, tone, parent)
            self.body = self.line
            self.title = notice_label(title, "NoticeTitle")
            self._heading = self.title
            self.add_detail(self.title)
        if self.body is not self.line:
            self.add_detail(self.body)
        if more:
            self.add_detail(notice_label(more, "NoticeBody"))
        self.hint = notice_label(hint, "NoticeHint")
        self.hint.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.add_detail(self.hint)

        self.action_button: Optional[QPushButton] = None
        if action:
            self.action_button = Button(action)
            self.action_button.clicked.connect(self.action_clicked)
        buttons = FoldingRow()
        buttons.set_margins(0, 6 if not fold else 2, 0, 0)
        if self.action_button is not None:
            if fold:
                self.add_button(self.action_button)
            else:
                buttons.add_widget(self.action_button)
            buttons.add_stretch(1)
            if dismissible:
                self.snooze_button, self.dismiss_button = dismiss_buttons()
                self.snooze_button.clicked.connect(self.snoozed)
                self.dismiss_button.clicked.connect(self.dismissed)
                buttons.add_widget(self.snooze_button)
                buttons.add_widget(self.dismiss_button)
            if buttons.findChildren(QPushButton):
                self.add_detail(buttons)
        if not fold:
            self.keep_open()

    def told(self) -> list[QLabel]:
        return [self.title, self.body] + [w for w in self._folded if isinstance(w, QLabel)
                                          and w not in (self.title, self.body)]


class ModuleNotice(Notice):
    """A kernel module that would give missing data.

    «Load now» loads it through the helper until the next boot; the line to
    copy makes it load at every boot, which the helper never writes. A module
    the helper doesn't load (the Super I/O's) keeps only its command.
    """

    load_requested = Signal(str)

    def __init__(self, hint, title: str, body: str, loadable: bool,
                 parent: Optional[QWidget] = None, more: str = ""):
        super().__init__(title, body, hint.caution, parent=parent,
                         tone="idle" if hint.already_read else "warn",
                         action=_("module.load.now") if loadable else None, more=more)
        self.module = hint.module
        self.loadable = loadable
        if loadable:
            self.action_clicked.connect(lambda: self.load_requested.emit(self.module))
            self.add_detail(notice_label(_("module.load.until_boot"), "NoticeBody"))
            self.add_detail(notice_label(_("module.load.always"), "NoticeBody"))
            command = f"echo {hint.module} | sudo tee /etc/modules-load.d/{hint.module}.conf"
        else:
            command = hint.command
        self.command = ElidingLabel(command)
        self.command.setObjectName("NoticeHint")
        self.command.setFont(mono_font(theme.METRICS.small_pt))
        self.command.hacer_copiable()
        self.command.setToolTip(_("module.load.copy"))
        self.add_detail(self.command)
        # In sight: it is why the button is there again.
        self.error = notice_label("", "NoticeBody")
        self.add_below(self.error)

    def told(self) -> list[QLabel]:
        return super().told() + [self.error]

    def loading(self) -> None:
        if self.action_button is not None:
            self.action_button.setEnabled(False)
            self.action_button.setText(_("module.load.loading"))
        self.error.hide()

    def finished(self, error: Optional[str]) -> None:
        """`error`: "" when it loaded, None when the password was cancelled.
        Once loaded, the notice goes with the next reading of the static
        data; until then the button says so."""
        if self.action_button is None:
            return
        if error == "":
            self.action_button.setText(_("module.load.done"))
            return
        self.action_button.setEnabled(True)
        self.action_button.setText(_("module.load.now"))
        if error:
            self.error.setText(_("module.load.failed").format(error=error))
            self.error.show()


class NoticeBlock(QWidget):
    """A page's notices together, right under its header: at most `SHOWN` in
    sight, those that ask for something first (a module to load, a drive to
    watch), the rest under «y N avisos más». Each page put its notices where
    it built them, between cards or at the very bottom, and many of them
    pushed the data down.

    The page adds its hosts and widgets in order and calls `settle` after
    each change. A notice put away by the cap is marked `capped`: hidden on
    screen, still told in the report."""

    SHOWN = 3
    # What a notice's tone says it asks for (`NEED_TONES`): something to do.
    ASKING = frozenset({"action", "warn", "bad"})

    def __init__(self, parent: Optional[QWidget] = None, inset: bool = True):
        super().__init__(parent)
        self._column = QVBoxLayout(self)
        # As wide as the content of the sections under it: with no box around
        # those, notices the page's full width stood out at both sides (the
        # author's review of design A). Home keeps its cards, and its notices
        # their width: inset there, they no longer fit the narrowest window
        # with the largest font.
        side = theme.METRICS.card_pad_h if inset else 0
        self._column.setContentsMargins(side, 0, side, 0)
        self._column.setSpacing(6)
        self._open = False
        self.more = Button("")
        self.more.setObjectName("TextButton")
        self.more.setFlat(True)
        self.more.setCursor(Qt.CursorShape.PointingHandCursor)
        self.more.clicked.connect(self._toggle)
        _make_small(self.more)
        self.more.hide()
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.more)
        row.addStretch(1)
        self._column.addLayout(row)
        self.hide()

    def add_host(self) -> QVBoxLayout:
        """A layout of the page's own, in the block's order."""
        host = QVBoxLayout()
        host.setContentsMargins(0, 0, 0, 0)
        host.setSpacing(6)
        self._column.insertLayout(self._column.count() - 1, host)
        return host

    def add_widget(self, widget: QWidget) -> None:
        self._column.insertWidget(self._column.count() - 1, widget)

    def _walk(self, layout) -> list:
        found = []
        for index in range(layout.count()):
            item = layout.itemAt(index)
            widget = item.widget()
            if isinstance(widget, FoldingNotice):
                found.append(widget)
            elif widget is not None and widget is not self.more and widget.layout() is not None:
                found += self._walk(widget.layout())
            elif item.layout() is not None:
                found += self._walk(item.layout())
        return found

    def _wanted(self, notice: QWidget) -> bool:
        """Whether the page wants it in sight: neither it nor what holds it
        hidden on purpose, the cap aside. Not `isVisibleTo`: a notice just
        added to a page on screen is shown only at the next turn of the
        event loop, and until then it reads as hidden."""
        widget = notice
        while widget is not None and widget is not self:
            if (widget.isHidden() and not widget.property("capped")
                    and widget.testAttribute(Qt.WidgetAttribute.WA_WState_ExplicitShowHide)):
                return False
            widget = widget.parentWidget()
        return True

    def settle(self) -> None:
        wanted = [n for n in self._walk(self._column) if self._wanted(n)]
        # Those that ask for something first, each group in the page's order.
        ranked = sorted(wanted, key=lambda n: n.property("tone") not in self.ASKING)
        rest = ranked[self.SHOWN:]
        folded = set() if self._open else set(rest)
        # Only what changes: shown and hidden again on every sample, a
        # notice moved what was under it.
        for notice in wanted:
            capped = notice in folded
            if bool(notice.property("capped")) != capped:
                notice.setProperty("capped", capped)
                notice.setVisible(not capped)
        self.more.setText(_("notice.block.less") if self._open
                          else render.counted("notice.block.more", len(rest)))
        if self.more.isHidden() == bool(rest):
            self.more.setVisible(bool(rest))
        if self.isHidden() == bool(wanted):
            self.setVisible(bool(wanted))

    def _toggle(self) -> None:
        self._open = not self._open
        self.settle()


class ModuleNotices(QWidget):
    """A page's module notices, rebuilt only when the hints change.

    `modules` keeps the ones this page is about (Storage, drivetemp; Memory,
    the SPD's); None keeps them all but those in `exclude`.
    """

    load_requested = Signal(str)

    def __init__(self, modules: Optional[frozenset] = None,
                 parent: Optional[QWidget] = None, exclude: frozenset = frozenset()):
        super().__init__(parent)
        self._modules = modules
        self._exclude = exclude
        self._signature: tuple = ()
        # Remembered, not only shown: a page painted for the first time
        # while the module loads says so too.
        self._loading: set[str] = set()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.hide()

    def notices(self) -> list[ModuleNotice]:
        return self.findChildren(ModuleNotice)

    def apply(self, hints) -> None:
        from ..privileged.protocol import MODULES_ALLOWED
        from ..providers.hwmon import SUPERIO

        hints = [h for h in hints if h.module not in self._exclude
                 and (self._modules is None or h.module in self._modules)]
        # What a module gives can change with the sample (drivetemp's, once
        # the disks' diagnosis brings their temperature).
        signature = tuple((h.module, h.provides) for h in hints)
        if signature == self._signature:
            return
        self._signature = signature
        clear_layout(self.layout())
        for hint in hints:
            loadable = hint.module in MODULES_ALLOWED
            # The Super I/O is not a module's name: «Loading (Super I/O)
            # you'd have…» read like one.
            title, more = _("sensors.driver.title"), ""
            if hint.module == SUPERIO:
                # Nothing says there is such a chip: a laptop's processor in
                # a mini PC may have its fan on an embedded controller.
                title = _("sensors.driver.title.superio")
                body = _("sensors.driver.body.superio")
                more = _("sensors.driver.gives.superio").format(da=hint.provides)
            else:
                body = _("sensors.driver.body").format(modulo=hint.module, da=hint.provides)
            notice = ModuleNotice(hint, title, body, loadable, more=more)
            notice.load_requested.connect(self.load_requested)
            if hint.module in self._loading:
                notice.loading()
            self.layout().addWidget(notice)
        self.setVisible(bool(hints))

    def loading(self, module: str) -> None:
        self._loading.add(module)
        for notice in self.notices():
            if notice.module == module:
                notice.loading()

    def finished(self, module: str, error: Optional[str]) -> None:
        self._loading.discard(module)
        for notice in self.notices():
            if notice.module == module:
                notice.finished(error)


class LockMark(QWidget):
    """Un candado pequeño: «este dato está, y lo guarda un permiso».

    Dibujado y no un carácter: el emoji del candado sale en color, con otra
    altura y, según la tipografía instalada, no sale. Toma el color que se le
    diga, que es el ámbar de lo que tiene arreglo.
    """

    clicked = Signal()

    def __init__(self, color: str, lado: int = 12, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._color = QColor(color)
        self.setFixedSize(lado, lado)

    def hacer_pulsable(self) -> None:
        """Donde el candado es el dato que falta: pulsarlo pide los permisos."""
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pulsable = True

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if getattr(self, "_pulsable", False) and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        lado = min(self.width(), self.height())
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # El arco, de trazo; el cuerpo, relleno.
        pluma = QPen(self._color, max(1.2, lado * 0.13))
        painter.setPen(pluma)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(lado * 0.27, lado * 0.06, lado * 0.46, lado * 0.62),
                        0, 180 * 16)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color)
        painter.drawRoundedRect(QRectF(lado * 0.14, lado * 0.42, lado * 0.72, lado * 0.52),
                                lado * 0.1, lado * 0.1)
        painter.end()


def dismiss_buttons() -> tuple[QPushButton, QPushButton]:
    """«Ahora no» y «No volver a mostrar», los mismos en Inicio y en las páginas.

    Dos botones de texto y no un aspa: un aspa no dice si es por ahora o para
    siempre, y son dos cosas distintas. Quien los usa conecta cada uno.
    """
    luego = Button(_("perm.notice.later"))
    luego.setToolTip(_("perm.notice.later.tip"))
    nunca = Button(_("perm.notice.never"))
    nunca.setToolTip(_("perm.notice.never.tip"))
    for boton in (luego, nunca):
        boton.setObjectName("TextButton")
        boton.setFlat(True)
        boton.setCursor(Qt.CursorShape.PointingHandCursor)
    return luego, nunca


class PermissionNotice(FoldingNotice):
    """Lo que falta por permisos, junto, y el botón para darlos.

    Cada página explica sus huecos donde están. Esto los junta en un sitio:
    quien abre el programa por primera vez no ha entrado todavía en Memoria ni
    en Almacenamiento, y no sabe que ahí falta nada.

    In sight, how many data are missing and the button; folded, which they
    are, «What does this do», «Not now» and «Don't show again».

    La lista sale de las notas de la foto y no de un texto fijo: en un equipo
    sin SMART no promete la salud de los discos. Se reescribe solo cuando
    cambia lo que falta, que es casi nunca.
    """

    grant_requested = Signal()
    explain_requested = Signal()
    snoozed = Signal()
    dismissed = Signal()

    def __init__(self, palette: "Palette", compact: bool = False,
                 parent: Optional[QWidget] = None):
        super().__init__("", tone="action", parent=parent)
        self._p = palette
        self._compact = compact
        self._nombres: tuple[str, ...] = ()
        self._recaida = False
        self._outdated = False
        self._failure = None

        self.title = self.line
        # With a border, as on every page: filled in the accent it shouted
        # louder on Home than the same button anywhere else.
        self.grant_button = Button(_("perm.read.button"))
        self.grant_button.clicked.connect(self.grant_requested)
        self.add_button(self.grant_button)

        # What the helper said the last time it closed without answering:
        # in sight, as it is why the button may not work.
        self.failure = Label("")
        self.failure.setObjectName("WarnText")
        self.failure.setWordWrap(True)
        self.failure.setTextFormat(Qt.TextFormat.PlainText)
        self.failure.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.failure.hide()
        self.add_below(self.failure)

        lista = QWidget()
        self._lista = QVBoxLayout(lista)
        self._lista.setContentsMargins(0, 2, 0, 2)
        self._lista.setSpacing(2)
        self.add_detail(lista)
        self.lines: list[QLabel] = []

        self.explain_button = Button(_("perm.notice.explain"))
        self.explain_button.setObjectName("GhostButton")
        self.explain_button.clicked.connect(self.explain_requested)
        self.snooze_button, self.dismiss_button = dismiss_buttons()
        self.snooze_button.clicked.connect(self.snoozed)
        self.dismiss_button.clicked.connect(self.dismissed)

        self.buttons = FoldingRow()
        self.buttons.set_margins(0, 4, 0, 0)
        self.buttons.add_widget(self.explain_button)
        self.buttons.add_stretch(1)
        self.buttons.add_widget(self.snooze_button)
        self.buttons.add_widget(self.dismiss_button)
        self.add_detail(self.buttons)

    def told(self) -> list[QLabel]:
        return [self.title, self.failure, *self.lines]

    def set_missing(self, nombres: Sequence[str], recaida: bool = False,
                    outdated: bool = False, failure=None) -> None:
        """Pone lo que falta. `recaida`: se tenía y ha dejado de leerse.
        `outdated`: the installed helper is from another version, and what
        brings it back is updating it, not giving permissions. `failure`: the
        helper's last start, if it closed without answering."""
        nombres = tuple(nombres)
        state = (nombres, recaida, outdated, failure)
        if state == (self._nombres, self._recaida, self._outdated, self._failure):
            return
        self._nombres, self._recaida, self._outdated, self._failure = state
        self.failure.setVisible(failure is not None)
        if failure is not None:
            self.failure.setText(render.helper_failure(failure))
        self.grant_button.setText(_("perm.replace.button") if outdated else _("perm.read.button"))
        self.explain_button.setVisible(not outdated)
        self.dismiss_button.setVisible(not outdated)
        n = len(nombres)
        if outdated and failure is not None and failure.installed:
            clave = "perm.broken.home"
        elif outdated:
            clave = "perm.outdated.home"
        elif recaida:
            clave = "perm.notice.lost.one" if n == 1 else "perm.notice.lost.many"
        else:
            clave = "perm.notice.title.one" if n == 1 else "perm.notice.title.many"
        self.title.setText(_(clave).format(n=n))

        # En compacto, una sola línea: cinco renglones se comían media página.
        textos = [" · ".join(nombres)] if self._compact else list(nombres)
        while len(self.lines) > len(textos):
            fila = self._lista.takeAt(len(self.lines) - 1)
            self.lines.pop()
            clear_layout(fila.layout())
        for indice, texto in enumerate(textos):
            if indice < len(self.lines):
                if self.lines[indice].text() != texto:
                    self.lines[indice].setText(texto)
                continue
            fila = QHBoxLayout()
            fila.setSpacing(6)
            fila.addWidget(LockMark(self._p.info, theme.METRICS.small_pt + 2))
            etiqueta = Label(texto)
            etiqueta.setObjectName("NoticeBody")
            etiqueta.setWordWrap(self._compact)
            fila.addWidget(etiqueta, 1)
            self._lista.addLayout(fila)
            self.lines.append(etiqueta)
        self.update_fold()

    def set_waiting(self, esperando: bool) -> None:
        """Mientras polkit pregunta, el botón lo dice y no se puede repetir."""
        self.grant_button.setEnabled(not esperando)
        self.grant_button.setText(_("perm.waiting") if esperando
                                  else _("perm.replace.button") if self._outdated
                                  else _("perm.read.button"))


def boton_de_permiso_permanente() -> QPushButton:
    """El botón que sustituye un ayudante instalado que se quedó atrás.

    Sale al lado del de elevar y solo cuando hace falta: la ventana lo
    esconde si no hay nada que actualizar. Instalarlo por primera vez se
    ofrece en «Qué hace esto».
    """
    # With a border, as Home's notice's and every page's permissions button.
    boton = Button(_("perm.replace.button"))
    boton.setToolTip(
        _("perm.permanent.tip")
    )
    return boton


def let_go(widget: QWidget) -> None:
    """Take a widget out of its window for good. Hidden first: one added a
    moment ago to a window on screen has its showing queued, and without a
    parent it came up as a window of its own."""
    widget.hide()
    widget.setParent(None)
    widget.deleteLater()


def clear_layout(layout) -> None:
    """Vacía un layout, borrando también los sublayouts que contenga."""
    while layout.count():
        item = layout.takeAt(0)
        if (widget := item.widget()) is not None:
            let_go(widget)
        elif (child := item.layout()) is not None:
            clear_layout(child)
            child.deleteLater()


class _CuerpoDeTabla(QWidget):
    """El interior de una `Table`, con la raya que separa la cabecera.

    La raya es una sola, de lado a lado, y va en mitad del hueco entre los
    títulos y la primera fila. No es un borde de cada título: la rejilla deja
    aire entre columnas y saldría a trozos. Tampoco ocupa una fila de la
    rejilla, que alejaría la cabecera de sus datos; se coloca encima, cada vez
    que la rejilla se recoloca.
    """

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("TableBody")
        self.raya = QFrame(self)
        self.raya.setObjectName("TableRule")
        self.raya.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._cabecera: Optional[QLabel] = None

    def set_cabecera(self, etiqueta: QLabel) -> None:
        self._cabecera = etiqueta
        self._colocar()

    def _colocar(self) -> None:
        if self._cabecera is None or self.layout() is None:
            return
        hueco = self.layout().verticalSpacing()
        y = self._cabecera.geometry().bottom() + 1 + max(0, (hueco - 1) // 2)
        self.raya.setGeometry(0, y, self.width(), 1)
        self.raya.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._colocar()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        # Resized while hidden, Qt tells it on showing, and the scroll area
        # answers with a second size that Qt tells nobody: the grid stayed as
        # wide as the first one and its last columns were cut off.
        grid = self.layout()
        if grid is not None and grid.geometry() != self.rect():
            grid.setGeometry(self.rect())
            self._colocar()

    def event(self, event) -> bool:  # noqa: N802
        resultado = super().event(event)
        if event.type() == QEvent.Type.LayoutRequest:
            self._colocar()
        return resultado


class PageRoot(QWidget):
    """A page's root inside its scroll area: the page's margins and its
    content in `column`, across the whole width, as every other page."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("Root")
        m = theme.METRICS
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(m.page_margin, m.page_margin,
                                       m.page_margin, m.page_margin)
        self.column.setSpacing(m.section_gap)


class ProgressLine(QWidget):
    """What a long task is doing and how far it has got: the words on a line
    of their own, over a thin bar. Written on the bar, the text fell half on
    the fill and half off it, and the percentage read badly at the edge."""

    # How thick the bar is; its ends are round (the style sheet).
    BAR = 6

    def __init__(self, parent: Optional[QWidget] = None, divided: bool = False,
                 air: int = 0):
        """`divided`: a thin line over it, `air` away above and below, that
        goes with it when it is hidden."""
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, air if divided else 0, 0, 0)
        layout.setSpacing(4)
        if divided:
            layout.addWidget(Divider())
            layout.addSpacing(max(0, air - layout.spacing()))
        self.label = Label("")
        self.label.setObjectName("Muted")
        self.label.setWordWrap(True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(self.BAR)
        layout.addWidget(self.label)
        layout.addWidget(self.bar)

    def begin(self, text: str) -> None:
        """Back to the start, saying `text` until the first step arrives."""
        self.bar.setValue(0)
        self.label.setText(text)

    def set_state(self, text: str, fraction: Optional[float] = None,
                  percent: bool = True) -> None:
        """`text`, and how far along as a fraction. Without one (cancelling)
        the bar stays where it was. `percent`: whether the text says it too;
        a text that says its step («2 of 3») leaves it to the bar."""
        if fraction is not None:
            value = round(min(max(fraction, 0.0), 1.0) * 100)
            self.bar.setValue(value)
            if percent:
                text = f"{text}  ·  {value} %"
        self.label.setText(text)

    def value(self) -> int:
        return self.bar.value()


def unbroken(figure: str) -> str:
    """A figure with its unit, «42.7 GB/s» or «64.5 µs», that a wrapping
    label won't split at any of its spaces. After the unit's slash, the
    label sees to it (`labels.painted`)."""
    return figure.replace(" ", "\u00a0")


class TipsBeside(QObject):
    """The tip of each option of an open combo box, beside its list and not
    over it: by the mouse, it covered the options below. To the right if
    the screen has room, else to the left, at the height of its option."""

    GAP = 6

    def __init__(self, combo: QComboBox):
        super().__init__(combo)
        self._combo = combo
        combo.view().viewport().installEventFilter(self)

    def eventFilter(self, _watched, event) -> bool:  # noqa: N802
        if event.type() != QEvent.Type.ToolTip:
            return False
        view = self._combo.view()
        index = view.indexAt(event.pos())
        tip = index.data(Qt.ItemDataRole.ToolTipRole) if index.isValid() else None
        if not tip:
            QToolTip.hideText()
            return True
        QToolTip.showText(event.globalPos(), tip, view.viewport())
        label = self.tip_label()
        if label is not None:
            label.move(self.place(label.size(), view.visualRect(index)))
        return True

    @staticmethod
    def tip_label() -> Optional[QWidget]:
        """The tip Qt shows, if one is."""
        return next((w for w in QApplication.topLevelWidgets()
                     if w.metaObject().className() == "QTipLabel" and w.isVisible()), None)

    def place(self, size: QSize, row: QRect) -> QPoint:
        """Where a tip of `size` goes for the option at `row`, in the view."""
        view = self._combo.view()
        popup = view.window()
        top = view.viewport().mapToGlobal(row.topLeft()).y()
        left = popup.mapToGlobal(QPoint(0, 0)).x()
        right = left + popup.width()
        screen = screen_of(popup).availableGeometry()
        x = right + self.GAP
        if x + size.width() > screen.right() and left - self.GAP - size.width() >= screen.left():
            x = left - self.GAP - size.width()
        y = max(screen.top(), min(top, screen.bottom() - size.height()))
        return QPoint(x, y)


def match_widths(boxes) -> None:
    """Lists one under another down a column, all as wide as the widest of
    them: each at its own width, their edges made a saw. Never wider than
    that one's longest choice, and each still narrows with its row."""
    group = list(boxes)
    for box in group:
        box.width_group = group
        box.updateGeometry()


class LeavesTheWheel:
    """A control the wheel never changes: it moves the page under it, with
    the focus or without. Scrolling Settings over its lists changed them,
    and the page stopped there. Every list, number box or slider of the
    interface takes this before its Qt class (`test_wheel`); an open list
    is a window of its own, and scrolls."""

    def wheelEvent(self, event) -> None:  # noqa: N802
        event.ignore()


class ElidingComboBox(LeavesTheWheel, QComboBox):
    """The interface's list: as wide as its longest choice, from `shortest`
    characters up to `widest`, never stretched to its row's width, and
    narrower when the row is, its choice ending in «…» instead of being cut
    halfway through a word. Open, the list shows each whole.

    A folder stretched to nearly 1600 px on a wide screen, and Storage's
    drive list to the whole width of the page."""

    def __init__(self, parent: Optional[QWidget] = None, widest: Optional[int] = 60,
                 shortest: int = 8):
        super().__init__(parent)
        self._widest = widest
        # No list of Silux has icons: their room doesn't count in its least width.
        self.setIconSize(QSize(0, 0))
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(shortest)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        # The lists it is matched with (`match_widths`), itself among them.
        self.width_group: list["ElidingComboBox"] = []

    def sizeHint(self) -> QSize:  # noqa: N802
        own = self.own_size_hint()
        if not self.width_group:
            return own
        return QSize(max(box.own_size_hint().width() for box in self.width_group), own.height())

    def own_size_hint(self) -> QSize:
        """As wide as its own longest choice."""
        hint = super().sizeHint()
        if self._widest is None or not self.count():
            return hint
        metrics = self.fontMetrics()
        text = max(metrics.horizontalAdvance(self.itemText(i)) for i in range(self.count()))
        text = min(text, metrics.averageCharWidth() * self._widest)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        whole = self.style().sizeFromContents(QStyle.ContentsType.CT_ComboBox, option,
                                              QSize(text, hint.height()), self)
        return QSize(max(whole.width(), self.minimumSizeHint().width()), hint.height())

    def choose(self, data) -> bool:
        """Set the choice that means `data`, if the list has it: by what it
        means, never by its place, which moves when a choice is added."""
        for index in range(self.count()):
            if self.itemData(index) == data:
                self.setCurrentIndex(index)
                return True
        return False

    def shown_text(self) -> str:
        """The choice as it is drawn: whole, or cut to the room it has."""
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        room = self.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, option,
                                           QStyle.SubControl.SC_ComboBoxEditField, self)
        return self.fontMetrics().elidedText(self.currentText(), Qt.TextElideMode.ElideRight,
                                             max(0, room.width()))

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QStylePainter(self)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        option.currentText = self.shown_text()
        painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option)
        painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, option)


def log_fraction(bytes_per_second: Optional[float], start: float,
                 decades: int) -> Optional[float]:
    """How full a bar is on a logarithmic scale: 0 at `start` or below it,
    1 `decades` powers of ten above; None without a figure."""
    if not bytes_per_second:
        return None
    return math.log10(max(bytes_per_second, start) / start) / decades


class RateBar(QWidget):
    """A rate as a bar on a fixed logarithmic scale, shared by a whole table.

    Fixed, so that two screenshots of two machines compare by eye. A bar too
    narrow to read isn't drawn: in a narrow window the figures stay and the
    bars go first. A rate that was measured is never an empty bar: at the
    scale's start, or below it, it is a dot as long as the bar is tall.
    """

    NARROWEST = 40
    # How long a bar takes to glide to a new figure.
    GLIDE_MS = 350

    def __init__(self, palette: Palette, scale: Optional[tuple[float, int]] = None,
                 tone: float = 1.0, height: int = 10, parent: Optional[QWidget] = None,
                 colour: str = "accent"):
        """`scale`: what an empty bar stands for, in bytes per second, and how
        many powers of ten a full one is above it; without one, the bar is
        given its fraction (`set_fraction`). `colour` and `tone`: the
        palette's colour it is drawn with, and how much of it, to tell
        columns apart."""
        super().__init__(parent)
        self._p = palette
        self._from, self._decades = scale or (1.0, 1)
        self._colour = colour
        self._tone = tone
        self._fraction: Optional[float] = None
        # What is drawn: the fraction, or on its way to it while gliding.
        self._drawn: Optional[float] = None
        self._glide: Optional[QVariantAnimation] = None
        self._live = False
        self._measured = False
        self._round = 3 if height <= 12 else 5
        self.setFixedHeight(height)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    @property
    def fraction(self) -> Optional[float]:
        return self._fraction

    def set_rate(self, bytes_per_second: Optional[float], live: bool = False,
                 glide: bool = False) -> None:
        """`live`: a figure still under way, drawn muted. `glide`: the bar
        grows or shrinks to it smoothly instead of jumping."""
        self.set_fraction(log_fraction(bytes_per_second, self._from, self._decades), live,
                          measured=bool(bytes_per_second), glide=glide)

    def set_fraction(self, fraction: Optional[float], live: bool = False,
                     measured: bool = False, glide: bool = False) -> None:
        """How full, from 0 to 1, on a scale of the caller's. `measured`:
        there is a figure, however small, and it is drawn."""
        if fraction is not None:
            fraction = min(max(fraction, 0.0), 1.0)
        if (fraction, live, measured) == (self._fraction, self._live, self._measured):
            return
        self._fraction, self._live, self._measured = fraction, live, measured
        if glide and fraction is not None and self.isVisible():
            self._glide_to(fraction)
        else:
            if self._glide is not None:
                self._glide.stop()
            self._drawn = fraction
        self.update()

    def _glide_to(self, fraction: float) -> None:
        if self._glide is None:
            self._glide = QVariantAnimation(self)
            self._glide.setDuration(self.GLIDE_MS)
            self._glide.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._glide.valueChanged.connect(self._on_glide)
        self._glide.stop()
        self._glide.setStartValue(float(self._drawn or 0.0))
        self._glide.setEndValue(float(fraction))
        self._glide.start()

    def _on_glide(self, value: float) -> None:
        self._drawn = float(value)
        self.update()

    def filled_width(self) -> float:
        """How much of the bar is filled, in pixels: what is drawn, which
        while gliding is on its way to the fraction."""
        width = self.width() * (self._drawn or 0.0)
        return max(width, self.height() - 2.0) if self._measured else width

    def paintEvent(self, _event) -> None:  # noqa: N802
        if self.width() < self.NARROWEST:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        box = QRectF(0, 1, self.width(), self.height() - 2)
        painter.setBrush(self._p.q("track"))
        painter.drawRoundedRect(box, self._round, self._round)
        filled = self.filled_width()
        if filled:
            colour = self._p.q("muted") if self._live else self._p.q(self._colour, self._tone)
            painter.setBrush(colour)
            painter.drawRoundedRect(QRectF(0, 1, filled, self.height() - 2),
                                    self._round, self._round)
        painter.end()


class Fact(Card):
    """One thing a result says besides its table: its name, the figure,
    large, and a line under it."""

    def __init__(self, name: str, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self.name = Label(name)
        self.name.setObjectName("FieldName")
        self.name.setWordWrap(True)
        self.value = Label("")
        self.value.setObjectName("Headline")
        self.value.setFont(ui_font(theme.METRICS.headline_px))
        self.detail = Label("")
        self.detail.setObjectName("Muted")
        self.detail.setWordWrap(True)
        for widget in (self.name, self.value, self.detail):
            self.body.addWidget(widget)

    def show_fact(self, value: str, detail: str = "") -> None:
        """`value` large and `detail` under it; an empty one isn't shown."""
        self.value.setText(value)
        self.value.setVisible(bool(value))
        self.detail.setText(detail)
        self.detail.setVisible(bool(detail))


class ScrollPage(QScrollArea):
    """A page of the window: a scroll area that stays where the user left it.

    Its content stops at `page_width`, next to the sidebar.

    The scroll bar's room is always kept, drawn or not. A bar that comes and
    goes changes the page's width, that where its texts break, and those
    whether the bar is needed: at some heights the two took turns until the
    stack was full."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.verticalScrollBar().rangeChanged.connect(self._show_what_scrolls)
        self._show_what_scrolls(0, 0)

    def _show_what_scrolls(self, least: int, most: int) -> None:
        # Disabled, the theme draws nothing of it.
        self.verticalScrollBar().setEnabled(most > least)

    def setWidget(self, widget: QWidget) -> None:  # noqa: N802
        super().setWidget(widget)
        widget.setMaximumWidth(page_width(self.width()))
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

    def resizeEvent(self, event) -> None:  # noqa: N802
        # Of the page's own width, not the viewport's: the scroll bar coming
        # and going would change it.
        if self.widget() is not None:
            self.widget().setMaximumWidth(page_width(self.width()))
        super().resizeEvent(event)

    # Between two notches of one same scroll, at most, in seconds. Longer, and
    # the wheel starts again with what is under the pointer.
    SAME_SCROLL_S = 0.5
    _scrolled_at = -math.inf

    def wheelEvent(self, event) -> None:  # noqa: N802
        bar = self.verticalScrollBar()
        before = bar.value()
        super().wheelEvent(event)
        if bar.value() != before:
            self._scrolled_at = time.monotonic()

    def on_its_way(self) -> bool:
        """Whether the wheel is moving the page: what it brings under the
        pointer and would take the wheel (a chart) lets it go on."""
        return time.monotonic() - self._scrolled_at < self.SAME_SCROLL_S

    def focusNextPrevChild(self, next_: bool) -> bool:  # noqa: N802
        from PySide6.QtWidgets import QApplication

        focused = QApplication.focusWidget()
        if focused is not None and not focused.isEnabled():
            # A button that disables itself while it has the focus («Buscar
            # ahora», «Dar permisos»): Qt would hand the focus on, and the
            # scroll area would scroll to wherever it landed. Nobody gets it.
            return False
        return super().focusNextPrevChild(next_)


def _laid_out_width(font: QFont, text: str) -> float:
    """How wide `text` is on one line as a label lays it out: with letter
    spacing, up to a pixel more than its advance."""
    layout = QTextLayout(text, font)
    layout.beginLayout()
    line = layout.createLine()
    line.setLineWidth(1_000_000)
    layout.endLayout()
    return line.naturalTextWidth()


class IconCell(ElidingLabel):
    """A table's cell with the icon of its row's kind before the text
    (`Table.set_rows`). `lead` is the room kept for the icon, the same on
    every row, with one or without: the texts start at one place. With no
    room, no icon."""

    # What the base class asks for while it is being built.
    lead = 0

    def __init__(self, text: str, color: str):
        super().__init__(text)
        self.kind: Optional[str] = None
        self._color = color

    def set_kind(self, kind: Optional[str]) -> None:
        if kind != self.kind:
            self.kind = kind
            self.update()

    def set_lead(self, lead: int) -> None:
        if lead != self.lead:
            self.lead = lead
            self.setContentsMargins(lead, 0, 0, 0)
            self._refresh()

    def _text_room(self) -> int:
        return self.width() - self.lead

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if self.kind is None or not self.lead:
            return
        painter = QPainter(self)
        icons.paint_kind(painter, self.kind, self._color, 0, self.height() / 2,
                         icons.kind_side(self.fontMetrics().height()))
        painter.end()


class Table(QScrollArea):
    """Tabla ligera de cabecera y filas, sin el peso de un QTableWidget.

    Aquí no hace falta selección, ordenación ni edición: solo alinear cifras.
    Un QGridLayout con etiquetas hace el trabajo, se estiliza con la misma
    hoja que el resto y no arrastra un modelo detrás.

    Va dentro de su propia zona de desplazamiento horizontal a propósito. Una
    tabla de ocho columnas no puede encogerse indefinidamente, y sin esto su
    ancho mínimo arrastraba a toda la página: las demás tarjetas se estiraban
    con ella y el contenido se recortaba por el lado derecho.
    """

    # Alguien ha pulsado el candado de una celda: quiere los permisos.
    locked_clicked = Signal()
    # With `pick_rows`: the row pressed.
    row_picked = Signal(int)

    # What a column that may be cut keeps at least.
    LEAST_CHARACTERS = 10

    def __init__(self, headers: Sequence[str], numeric: Sequence[bool] = (),
                 parent: Optional[QWidget] = None, cede: Sequence[int] = (),
                 spare: Sequence[Union[int, Sequence[int]]] = (),
                 short: Optional[dict[int, str]] = None,
                 pick_rows: bool = False, roomy: Optional[int] = None, icon_color: str = "",
                 widest: Optional[dict[int, Sequence[str]]] = None,
                 cut_last: Sequence[int] = (), legible: int = LEAST_CHARACTERS):
        """`cut_last`: columns of a figure with a note after it, cut only once
        the `spare` ones are out and those of `cede` at their least.

        `legible`: how many characters of a column that may be cut are worth
        more than a spare column: it goes before cutting further.

        `icon_color`: the colour of the icons its rows may carry in their
        first cell (`set_rows`); without it, the table takes none.

        `widest`: the widest texts of the columns whose figures come and
        go, a rate's, to decide whether the icons fit (`_fit_icons`).

        `cede`: las columnas de texto que pueden salir recortadas, con
        puntos suspensivos, cuando la tabla no cabe (`_encajar`).

        `roomy`: the column that takes the width left over, so the last one
        ends on the table's right edge; without it, the room goes after the
        last column.

        `spare`: columns the table can do without, left out, the last first,
        where nothing else makes it fit; several in one go together. It is
        decided with room for their widest figures (`widest`).

        `short`: a shorter title for a column, shown where the full ones
        don't fit on two lines; the full one goes into its tooltip.

        `pick_rows`: a row pressed is picked (`row_picked`) instead of the
        cell copied, and the one picked is marked (`set_picked`)."""
        super().__init__(parent)
        self._headers = list(headers)
        self._pick_rows = pick_rows
        self._icon_color = icon_color
        figures = QFontMetricsF(value_font())
        self._widest = {column: math.ceil(max(map(figures.horizontalAdvance, texts))) + 1
                        for column, texts in (widest or {}).items()}
        # The room its icons ask for in the first column (`_place_icons`).
        self._icon_room = 0
        # Whether they fit, and the width and rows that was decided for.
        self._icons_fit = False
        self._fitted_for: Optional[tuple] = None
        self._picked: Optional[int] = None
        # (fila, columna) → su candado, para las celdas que lo han tenido.
        self._candados: dict[tuple[int, int], "LockMark"] = {}
        self._cede = tuple(cede)
        self._cut_last = tuple(cut_last)
        self._legible = legible
        self._spare = tuple(frozenset((columns,) if isinstance(columns, int) else columns)
                            for columns in spare)
        self.left_out: frozenset[int] = frozenset()
        # How tall the titles are, broken as the widths leave them.
        self._titles_height = 0
        self._short = dict(short or {})
        self._shortened = False
        self._tips: dict[int, str] = {}
        self._numeric = list(numeric) + [False] * (len(headers) - len(numeric))

        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        # Con nombre propio y sin fondo: con el de la página («Root»), que es
        # más oscuro que la tarjeta, cada tabla era un bloque negro dentro de
        # la suya.
        inner = _CuerpoDeTabla()
        self.setWidget(inner)

        self._grid = QGridLayout(inner)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(theme.METRICS.grid_hspace)
        # Más aire entre filas del que pide la rejilla general: aquí cada
        # renglón es un registro entero, no un campo suelto, y pegados unos a
        # otros la tabla se lee como un bloque de texto.
        self._grid.setVerticalSpacing(theme.METRICS.grid_vspace + 3)

        # Titles as they are written, with a capital only at the start: in
        # spaced capitals they were the template's look.
        for column, title in enumerate(self._headers):
            label = Label(title)
            label.setObjectName("ColumnTitle")
            # On one line while the table fits; in a narrow one it breaks
            # between words to its column's width (`_encajar`), which it
            # doesn't widen.
            label.setWordWrap(True)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            # Abajo de su celda, pegado a las filas que titula. La celda mide
            # lo que una fila y la letra es pequeña: con el texto arriba
            # quedaba un hueco de fila vacía entre los títulos y los datos.
            label.setAlignment(
                (Qt.AlignmentFlag.AlignRight if self._numeric[column]
                 else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignBottom
            )
            self._grid.addWidget(label, 0, column)
            if column == 0:
                inner.set_cabecera(label)

        # El hueco sobrante va detrás de la última columna, no dentro de la
        # primera. Estirando la primera, en pantalla completa las cifras
        # acababan a un palmo del nombre que hay que comparar con ellas.
        self._grid.setColumnStretch(len(self._headers), 1)
        self._roomy = roomy
        self._rows = 0
        self._cells: list[list[ElidingLabel]] = []
        # The first column's shorter texts (`set_rows`).
        self._names_cut: list[str] = []
        # The cells with a tooltip of their own (`set_rows`).
        self._cell_tipped: set[tuple[int, int]] = set()
        # Los anchos se calculan al montar la tabla, con las celdas vacías, y
        # los valores llegan después: la columna «Uso» se quedaba con el ancho
        # de su cabecera y enseñaba «12…» en vez de «12.4 %». Al llegar un
        # valor la columna se ensancha si hace falta; nunca se encoge, o la
        # tabla bailaría a cada muestreo.
        self._anchos = [0] * len(self._headers)

    def set_picked(self, row: Optional[int]) -> None:
        """Mark `row` as the one picked; None marks none."""
        if row != self._picked:
            self._picked = row
            self._mark_picked()

    @property
    def picked(self) -> Optional[int]:
        return self._picked

    def _mark_picked(self) -> None:
        # Only where rows can be picked: elsewhere each cell keeps the font
        # it was given (the figures a step heavier than their labels).
        if not self._pick_rows:
            return
        for index, row in enumerate(self._cells):
            mark = index == self._picked
            for column, cell in enumerate(row):
                if cell.property("picked") != mark:
                    cell.setProperty("picked", mark)
                    cell.style().unpolish(cell)
                    cell.style().polish(cell)
                    # In bold here: each cell's font is set by hand, and a
                    # style sheet's weight doesn't reach it. A cell with a
                    # tone keeps its symbol's font (`set_cell_tone`).
                    if cell.property("tone"):
                        continue
                    font = value_font() if column else ui_font(theme.METRICS.small_pt)
                    if mark:
                        font.setWeight(QFont.Weight.Bold)
                    cell.setFont(font)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if (self._pick_rows and event.type() == QEvent.Type.MouseButtonRelease
                and event.button() == Qt.MouseButton.LeftButton):
            for index, row in enumerate(self._cells):
                if watched in row:
                    self.row_picked.emit(index)
                    break
        return super().eventFilter(watched, event)

    def set_cell_tone(self, fila: int, columna: int, tono: str) -> None:
        """A cell's tone: «yes», «no» or none.

        A yes or a no is read at a glance: the style sheet gives its colour
        and the caller its symbol, as colour alone can't be all that tells
        them apart.
        """
        if fila < len(self._cells) and columna < len(self._cells[fila]):
            celda = self._cells[fila][columna]
            if (celda.property("tone") or "") != tono:
                celda.setProperty("tone", tono)
                # Un símbolo suelto en la letra de las cifras es un trazo fino
                # que se pierde: va en la de la interfaz, más grande y gruesa.
                celda.setFont(ui_font(theme.METRICS.base_pt + 2, QFont.Weight.Bold)
                              if tono else value_font())
                celda.setMinimumHeight(celda.fontMetrics().height())
                celda.style().unpolish(celda)
                celda.style().polish(celda)
                # Con otra letra la fila mide otra cosa.
                self._fit_height()

    def set_cell_locked(self, fila: int, columna: int, color: str, tooltip: str = "") -> None:
        """La celda falta por permisos: candado en su sitio, como en
        `InfoGrid.set_locked`. Dura hasta el siguiente `set_rows`, que es
        cuando quien la monta vuelve a decidir con la foto nueva."""
        if not (fila < len(self._cells) and columna < len(self._cells[fila])):
            return
        celda = self._cells[fila][columna]
        candado = self._candados.get((fila, columna))
        if candado is None:
            candado = LockMark(color, max(10, celda.fontMetrics().ascent()))
            candado.hacer_pulsable()
            candado.clicked.connect(self.locked_clicked)
            lado = (Qt.AlignmentFlag.AlignRight if self._numeric[columna]
                    else Qt.AlignmentFlag.AlignLeft)
            self._grid.addWidget(candado, fila + 1, columna, lado | Qt.AlignmentFlag.AlignVCenter)
            self._candados[(fila, columna)] = candado
        candado.setToolTip(tooltip)
        candado.show()
        celda.set_full_text("")
        celda.hide()

    def is_cell_locked(self, fila: int, columna: int) -> bool:
        candado = self._candados.get((fila, columna))
        return candado is not None and not candado.isHidden()

    def _quitar_candados(self, salvo=()) -> None:
        """Quita los candados de las celdas que ya no lo llevan.

        Los que siguen (`salvo`) no se tocan: quitarlo y volverlo a poner en
        la misma muestra recolocaba la tabla entera cada segundo.
        """
        for (fila, columna), candado in self._candados.items():
            if (fila, columna) in salvo or candado.isHidden():
                continue
            candado.hide()
            if fila < len(self._cells) and columna < len(self._cells[fila]):
                self._cells[fila][columna].show()

    def set_cell_level(self, row: int, column: int, level: str) -> None:
        """A temperature cell coloured by its `thermal.level`."""
        if row < len(self._cells) and column < len(self._cells[row]):
            paint_level(self._cells[row][column], level)

    def set_cell_tooltip(self, fila: int, columna: int, texto: str) -> None:
        """La explicación de una celda concreta: por qué lleva un guion."""
        if fila < len(self._cells) and columna < len(self._cells[fila]):
            celda = self._cells[fila][columna]
            if celda.toolTip() != texto and (texto or celda.toolTip() != celda.full_text()):
                celda.setToolTip(texto)

    def set_rows(self, rows: Sequence[Sequence[str]], tooltips: Sequence[str] = (),
                 locked: Optional[dict[tuple[int, int], tuple[str, str]]] = None,
                 cell_tips: Optional[dict[tuple[int, int], str]] = None,
                 kinds: Sequence[Optional[str]] = (), shorter: Sequence[str] = ()) -> None:
        """`locked`: las celdas que faltan por permisos, (fila, columna) →
        (color, globo). Llevan candado en vez de su texto, y las que lo
        llevaban y ya no están ahí lo pierden. `cell_tips`: (row, column) →
        a tooltip of that cell alone, over its row's. `kinds`: each row's
        icon (`icons.KINDS`), painted before its first cell's text; None
        for a row without one. `shorter`: what each row's first cell says
        where that column is too narrow for any of them whole."""
        self._names_cut = list(shorter)
        self._set_rows(rows, tooltips, locked, kinds)
        if shorter:
            self._encajar()
        cell_tips = cell_tips or {}
        # A cell that had its own tip and no longer does goes back to its row's.
        for index, column in self._cell_tipped - cell_tips.keys():
            if index < len(self._cells):
                row_tip = tooltips[index] if index < len(tooltips) else ""
                self._cells[index][column].set_row_tooltip(row_tip)
        for (index, column), tip in cell_tips.items():
            if index < len(self._cells) and (index, column) not in (locked or {}):
                self._cells[index][column].setToolTip(tip)
        self._cell_tipped = set(cell_tips)

    def _set_rows(self, rows: Sequence[Sequence[str]], tooltips: Sequence[str],
                  locked: Optional[dict[tuple[int, int], tuple[str, str]]],
                  kinds: Sequence[Optional[str]]) -> None:
        locked = locked or {}
        # Todas las filas, con tantas celdas como columnas. Una fila corta
        # («ningún monitor conectado» traía seis valores para siete columnas)
        # dejaba en la última celda el dato de la fila anterior, y al volver
        # la fila entera se salía de las celdas que había.
        columnas = len(self._headers)
        rows = [(list(fila) + [""] * columnas)[:columnas] for fila in rows]
        # Mientras la tabla tenga la misma forma se reescriben las celdas que
        # ya están. Rehacerlas en cada muestreo dejaba miles de etiquetas vivas.
        if len(rows) == self._rows and self._cells:
            self._quitar_candados(salvo=locked)
            for index, values in enumerate(rows):
                tip = tooltips[index] if index < len(tooltips) else ""
                for column, value in enumerate(values):
                    if (index, column) in locked:
                        continue
                    cell = self._cells[index][column]
                    self._write(cell, str(value))
                    if tip:
                        cell.set_row_tooltip(tip)
            self._poner_candados(locked)
            self._place_icons(kinds)
            self._ajustar_anchos(rows)
            return

        while self._grid.count() > len(self._headers):
            item = self._grid.takeAt(self._grid.count() - 1)
            if (widget := item.widget()) is not None:
                let_go(widget)
        self._cells.clear()
        # Los candados iban en la rejilla y se han ido con ella.
        self._candados.clear()

        for index, values in enumerate(rows):
            fila: list[ElidingLabel] = []
            tip = tooltips[index] if index < len(tooltips) else ""
            for column, value in enumerate(values):
                label = (IconCell("", self._icon_color)
                         if column == 0 and self._icon_color else ElidingLabel())
                self._write(label, str(value))
                label.setObjectName("FieldValue" if column == 0 else "FieldName")
                label.setFont(value_font() if column else ui_font(theme.METRICS.small_pt))
                label.setMinimumHeight(label.fontMetrics().height())
                # Aquí viven los modelos de disco, las direcciones y las
                # referencias de los módulos: lo que uno pega en un buscador.
                if self._pick_rows:
                    label.setCursor(Qt.CursorShape.PointingHandCursor)
                    label.installEventFilter(self)
                else:
                    label.hacer_copiable()
                if column < len(self._numeric) and self._numeric[column]:
                    label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if tip:
                    label.set_row_tooltip(tip)
                self._grid.addWidget(label, index + 1, column)
                fila.append(label)
            self._cells.append(fila)
        self._rows = len(rows)
        self._mark_picked()
        self._poner_candados(locked)
        self._place_icons(kinds)
        self._ajustar_anchos(rows)
        self._fit_height()

    @staticmethod
    def _write(cell: ElidingLabel, text: str) -> None:
        # The first reading's word doesn't widen its column (`_ajustar_anchos`):
        # where it doesn't fit, its dots alone and not «Calcul…».
        cell.set_shorter("…" if text == render.calculating() else "")
        cell.set_full_text(text)

    def _place_icons(self, kinds: Sequence[Optional[str]]) -> None:
        """Each row's icon, and the room they ask for while any row has one."""
        if not self._icon_color or not self._cells:
            return
        side = icons.kind_side(self._cells[0][0].fontMetrics().height())
        self._icon_room = side + round(side * self.ICON_GAP) if any(kinds) else 0
        for index, row in enumerate(self._cells):
            row[0].set_kind(kinds[index] if index < len(kinds) else None)

    def _fit_icons(self) -> int:
        """The room kept for the icons, on every row alike. None where the
        table would cut a text or scroll for them: the icon only helps, and
        goes before a datum does.

        Decided when the width or the rows change, with room for the widest
        rates (`widest`), and not on every sample: the names would jump with
        the traffic. If a total or a count outgrows what is left, the icons
        go once and stay away until the next decision."""
        room = self._icon_room
        width = self.viewport().width()
        if room and width > 0:
            contents = list(self._anchos)
            decided_for = (width, [(row[0].full_text(), row[0].kind) for row in self._cells])
            if decided_for != self._fitted_for:
                self._fitted_for = decided_for
                self._icons_fit = True
                contents = [max(ancho, self._widest.get(column, 0))
                            for column, ancho in enumerate(contents)]
            if self._icons_fit:
                contents[0] += room
                self._icons_fit = (self._width_in_two_lines(contents, self.MIN_ICON_COLUMN_GAP)
                                   <= width)
            if not self._icons_fit:
                room = 0
        if self._icon_color:
            for row in self._cells:
                row[0].set_lead(room)
        return room

    def _poner_candados(self, locked: dict[tuple[int, int], tuple[str, str]]) -> None:
        for (fila, columna), (color, globo) in locked.items():
            self.set_cell_locked(fila, columna, color, globo)

    def _ajustar_anchos(self, rows: Sequence[Sequence[str]]) -> None:
        """Que cada columna quepa, midiendo el texto que de verdad lleva.

        Se mide contra la fuente de cada columna, que no es la misma: la
        primera va en la tipografía de la interfaz y las demás en
        monoespaciada, y la cabecera en versalitas.
        """
        if not self._cells:
            return
        tope = theme.METRICS.small_pt * 26      # freno para un valor absurdo
        # A second's «Calculando…» is wider than the rate that takes its
        # place, and a column never narrows: it takes the room there is.
        passing = render.calculating()
        for columna in range(len(self._headers)):
            celda = self._cells[0][columna] if columna < len(self._cells[0]) else None
            if celda is None:
                continue
            # Con decimales y redondeando hacia arriba. `QFontMetrics` da el
            # avance en píxeles enteros, hacia abajo, y quien decide si el
            # texto cabe trabaja con el de verdad: «2560 × 1440» medía 79 y
            # ocupaba 79 y pico, la columna salía a 79 y la celda lo cortaba,
            # «2560 × 14…», con sitio de sobra en la tabla.
            metricas = QFontMetricsF(celda.font())
            ancho = max(
                (math.ceil(metricas.horizontalAdvance(str(fila[columna]))) + 1
                 for fila in rows if columna < len(fila) and fila[columna] != passing),
                default=0,
            )
            ancho = min(ancho, tope)
            if ancho > self._anchos[columna]:
                self._anchos[columna] = ancho
        self._encajar()

    def _encajar(self) -> None:
        """Reparte los anchos; si la tabla no cabe, cede el texto más largo.

        En compacto a 900 px la tabla de unidades pedía más de lo que hay y
        su última columna, «Escritura», quedaba cortada contra el borde, a
        un desplazamiento que nadie hace. Lo que sobra se le quita a las
        columnas que quien monta la tabla dijo que pueden ceder (un modelo de
        disco, un nombre de monitor), de la más ancha a la menos: salen con
        puntos suspensivos y enteras al pasar el ratón. Las demás no se
        tocan. Si ni así cabe, o ninguna cede, queda la barra de
        desplazamiento.
        """
        if not self._cells:
            return
        columnas = len(self._headers)
        if self._short and self.viewport().width() > 0:
            self._shorten(self._width_in_two_lines() > self.viewport().width())
        if self._spare:
            self._leave_out(self._spare_to_leave_out(self.viewport().width()))
        out = self.left_out
        anchos = [0 if c in out else ancho for c, ancho in enumerate(self._anchos)]
        icon_room = self._fit_icons()
        anchos[0] += icon_room
        # The gaps between columns narrow first, down to a floor, before a
        # column is cut: a few pixels of air cost less than a word.
        gap = theme.METRICS.grid_hspace
        hueco = gap * (columnas - len(out) - 1)
        heads = [0 if c in out else self._ancho_de_cabecera(c) for c in range(columnas)]
        # Lo que ocupa cada columna es su dato o su título, lo que más pida.
        ocupa = sum(max(ancho, heads[c]) for c, ancho in enumerate(anchos))
        sobra = ocupa + hueco - self.viewport().width()
        if sobra < 0 and self.viewport().width() > 0:
            # Con sitio de sobra, las columnas se separan: en una ventana
            # grande la tabla se quedaba en el tercio izquierdo de su tarjeta.
            # Con tope, porque separadas sin límite la cifra acaba a un palmo
            # del nombre con el que hay que compararla; lo que aún sobre
            # sigue yendo detrás de la última.
            tope = QFontMetrics(value_font()).averageCharWidth() * self.HOLGURA_MAXIMA
            holgura = min(-sobra // (columnas - len(out)), tope)
            anchos = [0 if c in out else max(ancho, heads[c]) + holgura
                      for c, ancho in enumerate(anchos)]
            if self._roomy is not None and self._roomy not in out:
                anchos[self._roomy] += max(0, self.viewport().width() - sum(anchos) - hueco)
        shown = columnas - len(out)
        if sobra > 0 and shown > 1 and self.viewport().width() > 0:
            least = self.MIN_ICON_COLUMN_GAP if icon_room else self.MIN_COLUMN_GAP
            narrower = max(0, min(gap - least, -(-sobra // (shown - 1))))
            gap -= narrower
            sobra -= narrower * (shown - 1)
        if sobra > 0 and self.viewport().width() > 0:
            # Then a title wider than its figures takes a second line, the
            # widest first; a third only once every title has two, and never
            # narrower than its longest word.
            for pieces in (self._two_lines, str.split):
                floors = [0 if c in out else max(anchos[c], self._title_width(c, pieces))
                          for c in range(columnas)]
                while sobra > 0:
                    longer = [c for c in range(columnas) if heads[c] > floors[c]]
                    if not longer:
                        break
                    widest = max(longer, key=lambda c: heads[c])
                    taken = min(sobra, heads[widest] - floors[widest], 8)
                    heads[widest] -= taken
                    sobra -= taken
        if sobra > 0 and self.viewport().width() > 0:
            suelo = QFontMetrics(value_font()).averageCharWidth() * self.LEAST_CHARACTERS
            # Its title may take two lines too, as the ones over figures did.
            suelos = {c: max(self._figure_width(c) if c in self._cut_last else suelo,
                             self._title_width(c, self._two_lines))
                      for c in self._cede + self._cut_last if c < columnas and c not in out}
            for turn in (self._cede, self._cut_last):
                while sobra > 0:
                    cedibles = [c for c in turn if c in suelos and anchos[c] > suelos[c]]
                    if not cedibles:
                        break
                    ancha = max(cedibles, key=lambda c: anchos[c])
                    quita = min(sobra, anchos[ancha] - suelos[ancha], 8)
                    anchos[ancha] -= quita
                    sobra -= quita
            for c in suelos:
                heads[c] = min(heads[c], max(anchos[c], suelos[c]))
        if self._grid.horizontalSpacing() != gap:
            self._grid.setHorizontalSpacing(gap)
        titles = 0
        for columna, ancho in enumerate(anchos):
            # The title doesn't ask for its width any more: its column does.
            width = max(ancho, heads[columna])
            if self._grid.columnMinimumWidth(columna) != width:
                self._grid.setColumnMinimumWidth(columna, width)
            if columna in out:
                continue
            titles = max(titles, self._title_height(columna, width))
            recortada = (ancho < max(self._anchos[columna], 1)
                         and columna in self._cede + self._cut_last)
            for fila in self._cells:
                if columna < len(fila):
                    # Cedida, la celda no puede pedir más que su columna.
                    fila[columna].setMaximumWidth(ancho if recortada else 16777215)
            if columna == 0 and self._names_cut:
                # All of them short, or none: mixed, they read as two things.
                # Measured whole: a very long name is over the widest a
                # column asks for (`_ajustar_anchos`).
                metrics = QFontMetricsF(self._cells[0][0].font())
                cut = any(metrics.horizontalAdvance(cells[0].full_text()) > width
                          for cells in self._cells)
                for cells, text in zip(self._cells, self._names_cut):
                    cells[0].set_shorter(text if cut else "", always=cut)
        # Every title as tall as the one with most lines, and the table as
        # tall as that: measured as one line, a broken title hid the rows.
        for columna in range(columnas):
            item = self._grid.itemAtPosition(0, columna)
            if item and item.widget() and item.widget().height() != titles:
                item.widget().setFixedHeight(titles)
        if titles != self._titles_height:
            self._titles_height = titles
            self._fit_height()

    def _figure_width(self, column: int) -> int:
        """A `cut_last` column's widest figure without its note: «3840 × 2160»
        of «3840 × 2160 (la preferida)», with room for the ellipsis."""
        metrics = QFontMetrics(value_font())
        texts = [row[column].full_text() for row in self._cells if column < len(row)]
        return max((metrics.horizontalAdvance(figure + (" …" if note else "")) + 1
                    for figure, note, _rest in (text.partition(" (") for text in texts)),
                   default=0)

    def _narrowest(self, out: frozenset[int]) -> int:
        """The least width the table fits in without the columns in `out`:
        each title on two lines at most, the gaps at their least and the
        columns that may cede cut to what is still `legible`. A spare column
        goes before a title takes a third line."""
        suelo = QFontMetrics(value_font()).averageCharWidth() * self._legible
        widths = []
        for column, ancho in enumerate(self._anchos):
            if column in out:
                continue
            word = self._title_width(column, self._two_lines)
            # A rate that grew took its column away, and the column didn't
            # come back.
            floor = max(ancho, word, self._widest.get(column, 0))
            if column in self._cede:
                floor = min(floor, max(suelo, word))
            widths.append(floor)
        return sum(widths) + self.MIN_COLUMN_GAP * max(0, len(widths) - 1)

    def _spare_to_leave_out(self, width: int) -> frozenset[int]:
        """The spare columns to leave out at `width`: none if it fits whole,
        and one more, the last first, while it doesn't."""
        out: frozenset[int] = frozenset()
        if width <= 0:
            return self.left_out
        for columns in reversed(self._spare):
            if self._narrowest(out) <= width:
                break
            out |= columns
        return out

    @contextlib.contextmanager
    def every_column(self):
        """With the columns left out for want of room shown, for whoever reads
        the table and not its picture: the report."""
        out = self.left_out
        self._leave_out(frozenset())
        try:
            yield
        finally:
            self._leave_out(out)

    def _leave_out(self, out: frozenset[int]) -> None:
        """Hide the columns in `out`, their titles and cells, and show the rest."""
        self.left_out = out
        for column in frozenset().union(*self._spare):
            hidden = column in out
            item = self._grid.itemAtPosition(0, column)
            if item and item.widget() and item.widget().isHidden() != hidden:
                item.widget().setHidden(hidden)
            for fila in self._cells:
                if column < len(fila) and fila[column].isHidden() != hidden:
                    fila[column].setHidden(hidden)

    # Cuánto puede separarse como mucho cada columna, en anchos de letra.
    HOLGURA_MAXIMA = 14
    # The least air between two columns of a table that doesn't fit.
    MIN_COLUMN_GAP = 8
    # The same with its icons, before they go: only at the widest figures.
    MIN_ICON_COLUMN_GAP = 4
    # The air between an icon and its text, of the icon's side: its drawing
    # leaves some more in its own box.
    ICON_GAP = 0.25

    def set_header(self, column: int, title: str, two_lines: bool = False) -> None:
        """Rename a column, for a datum whose name depends on what it holds.

        `two_lines`: the title breaks after its first word, so a longer name
        doesn't widen the table.
        """
        item = self._grid.itemAtPosition(0, column)
        label = item.widget() if item else None
        text = title.replace(" ", "\n", 1) if two_lines else title
        if label is None or label.text() == text:
            return
        label.setText(text)
        self._encajar()

    def set_header_tooltip(self, column: int, text: str) -> None:
        self._tips[column] = text
        item = self._grid.itemAtPosition(0, column)
        if item and item.widget():
            item.widget().setToolTip(self._header_tip(column))

    def _header_tip(self, column: int) -> str:
        full = self._headers[column] if self._shortened and column in self._short else ""
        return "\n".join(text for text in (full, self._tips.get(column, "")) if text)

    def _width_in_two_lines(self, contents: Optional[Sequence[int]] = None,
                            gap: int = MIN_COLUMN_GAP) -> int:
        """What the table takes with every column and its full title broken
        into two lines at most, `gap` between columns. `contents`: how wide
        each column's texts are; without it, those it has had."""
        widths = [max(ancho, self._title_width(column, self._two_lines,
                                               self._headers[column]
                                               if column in self._short else None))
                  for column, ancho in enumerate(self._anchos if contents is None else contents)]
        return sum(widths) + gap * max(0, len(widths) - 1)

    def _two_lines(self, text: str) -> list[str]:
        """`text` broken between two words where its longer line is shortest,
        or where it is already broken."""
        if "\n" in text:
            return text.split("\n")
        words = text.split()
        if len(words) < 2:
            return [text]
        # Every title is in the same letter.
        title = self._grid.itemAtPosition(0, 0).widget()
        title.ensurePolished()
        font = title.font()
        return min(([" ".join(words[:at]), " ".join(words[at:])] for at in range(1, len(words))),
                   key=lambda lines: max(_laid_out_width(font, line) for line in lines))

    def _shorten(self, shortened: bool) -> None:
        """The short titles, or the full ones back."""
        if shortened == self._shortened:
            return
        self._shortened = shortened
        for column, title in self._short.items():
            item = self._grid.itemAtPosition(0, column)
            if item and item.widget():
                item.widget().setText(title if shortened else self._headers[column])
                item.widget().setToolTip(self._header_tip(column))

    def _ancho_de_cabecera(self, columna: int) -> int:
        """What the column's title takes on one line (a line of its own
        for each break written in it)."""
        return self._title_width(columna, lambda text: text.split("\n"))

    def _title_height(self, column: int, width: int) -> int:
        """How tall the column's title is at `width`, broken as it must."""
        item = self._grid.itemAtPosition(0, column)
        label = item.widget() if item else None
        if label is None or not label.text():
            return 0
        label.ensurePolished()
        # From the letter, not from the label: its own fixed height would
        # count, and a title once broken never came back to one line.
        margins = label.contentsMargins()
        inner = max(1, width - margins.left() - margins.right() - 2 * label.margin())
        box = QFontMetricsF(label.font()).boundingRect(
            QRectF(0, 0, inner, 100000), int(Qt.TextFlag.TextWordWrap),
            painted(label.text(), label.font()))
        return math.ceil(box.height()) + margins.top() + margins.bottom() + 2 * label.margin()

    def _title_width(self, column: int, pieces, text: Optional[str] = None) -> int:
        """The widest of the `pieces` of the column's title, or of `text`.
        Each piece laid out as the label breaks its lines (`QTextLayout`):
        with the titles' letter spacing its advance fell up to a pixel short
        («SEQUENTIAL, HEAVY», 133.5 against 134.5), and the title broke into
        a third line. In whole pixels rounded up, as a fraction rounded to
        the nearest got a column it didn't fit in."""
        item = self._grid.itemAtPosition(0, column)
        label = item.widget() if item else None
        if label is None:
            return 0
        label.ensurePolished()
        font = label.font()
        margins = label.contentsMargins()
        widest = math.ceil(max((_laid_out_width(font, piece)
                                for piece in pieces(label.text() if text is None else text)),
                               default=0))
        return widest + margins.left() + margins.right() + 2 * label.margin()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._encajar()

    def _fit_height(self) -> None:
        """La tabla ocupa justo lo que necesita de alto; el ancho lo negocia
        su propia barra de desplazamiento.

        Se mide el layout y no el widget: el `sizeHint` del widget se calcula
        en la siguiente pasada de Qt, así que justo después de añadir filas
        aún devuelve el alto anterior y la tabla se quedaba recortada.
        """
        if self.widget() is None:
            return

        # Se calcula, no se pregunta. `sizeHint` (tanto del layout como del
        # widget) se refresca en la siguiente pasada de Qt, así que justo
        # después de añadir filas devuelve el alto anterior y la tabla se
        # quedaba recortada a una sola línea.
        line = max(
            QFontMetrics(value_font()).height(),
            QFontMetrics(ui_font(theme.METRICS.small_pt)).height(),
        ) + 2
        # Cada fila, con la letra que llevan de verdad sus celdas: un «✓» o un
        # «✗» (`set_cell_tone`) va en una mayor que las cifras, y medida con
        # la de las cifras la tabla de códecs se quedaba corta y lo que
        # sobraba se desplazaba dentro, con la cabecera fuera de la vista.
        filas = sum(max([line] + [max(c.minimumHeight(), c.fontMetrics().height()) + 2
                                  for c in fila])
                    for fila in self._cells[:self._rows])
        filas += line * max(0, self._rows - len(self._cells))
        rows = self._rows + 1                       # las filas más la cabecera
        spacing = self._grid.verticalSpacing()
        extra = self.horizontalScrollBar().sizeHint().height() + 4
        alto = max(line, self._titles_height) + filas + max(0, rows - 1) * spacing + extra
        if self.height() != alto or self.minimumHeight() != alto:
            self.setFixedHeight(alto)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._fit_height()














class Glide(QObject):
    """A mark that goes from where it is to where it was asked: the open
    section's pill, the open tab's line. With «Smooth motion» (`Glide.on`,
    set by the window, as `Deslizador.fluido`) it slides for `MS` and brakes
    at the end; off, it jumps. Nothing runs once it has arrived, and at rest
    its owner paints it where it belongs now, so a resize or a fold needs
    nothing kept up to date."""

    MS = 180
    on = False

    def __init__(self, target: QWidget):
        super().__init__(target)
        self._target = target
        self.animation = QVariantAnimation(self)
        self.animation.setDuration(self.MS)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.valueChanged.connect(self._repaint)

    def _running(self) -> bool:
        return self.animation.state() == QVariantAnimation.State.Running

    def go(self, start: Optional[QRectF], end: Optional[QRectF]) -> None:
        """From `start` (or from where it is now, if it is moving) to `end`."""
        if self._running():
            start = self.animation.currentValue()
        self.animation.stop()
        if (Glide.on and self._target.isVisible() and start is not None
                and end is not None and start != end):
            self.animation.setStartValue(start)
            self.animation.setEndValue(end)
            self.animation.start()
        self._target.update()

    def place(self, at_rest: Optional[QRectF]) -> Optional[QRectF]:
        """Where to paint it: on its way, or `at_rest`."""
        return self.animation.currentValue() if self._running() else at_rest

    def _repaint(self, _value) -> None:
        self._target.update()


class Deslizador:
    """El largo que se ve de una barra, que llega al dato nuevo en un momento.

    Con «Movimiento fluido» encendido (`Deslizador.fluido`, lo pone la
    ventana), una barra no salta al dato nuevo: sale del largo que se ve en
    ese instante y llega en `DURACION` segundos, frenando al final. Un dato
    que llega a media animación sale de donde esté la barra entonces. Apagado,
    el dato nuevo se pinta en el acto. Solo el largo: la cifra de al lado
    salta al dato real, que es lo que se lee.

    Va por el reloj y no por la fase del muestreo, que es lo que mueve las
    gráficas: con la fase tardaría el intervalo entero en llegar e iría
    siempre por detrás de su cifra. Y con el reloj, lo que se ve en cada
    momento no depende de que alguien la haya ido avanzando: una barra de
    una página cerrada, que nadie avanza, está en su sitio al abrirla.

    El primer dato y el que llega a una barra que no está a la vista se
    ponen en su sitio sin animar: no hay de dónde venir que se haya visto.
    """

    fluido = False
    # Lo justo para que el ojo siga el cambio sin quedarse esperándolo.
    DURACION = 0.18
    reloj = staticmethod(time.monotonic)

    def __init__(self, valor: Optional[float] = None) -> None:
        self._desde = self._hasta = 0.0 if valor is None else float(valor)
        self._puesto = valor is not None
        # Cuándo empezó la animación en curso; None si está quieta.
        self._inicio: Optional[float] = None

    def fijar(self, nuevo: float, animar: bool = True) -> bool:
        """Pone el dato nuevo; dice si cambió algo que haya que repintar.

        `animar` lo decide la barra: falso si no está a la vista."""
        nuevo = float(nuevo)
        if self._puesto and abs(nuevo - self._hasta) < 1e-6:
            return False
        if Deslizador.fluido and animar and self._puesto:
            ahora = self.reloj()
            self._desde = self.valor(ahora)
            self._inicio = ahora
        else:
            self._desde = nuevo
            self._inicio = None
        self._hasta = nuevo
        self._puesto = True
        return True

    def valor(self, ahora: Optional[float] = None) -> float:
        if self._inicio is None:
            return self._hasta
        ahora = self.reloj() if ahora is None else ahora
        recorrido = (ahora - self._inicio) / self.DURACION
        if recorrido >= 1.0:
            return self._hasta
        # Frenando al final (cúbica): casi todo el camino se hace en el
        # primer tercio, que es lo que lo hace parecer inmediato.
        hecho = 1.0 - (1.0 - max(0.0, recorrido)) ** 3
        return self._desde + (self._hasta - self._desde) * hecho

    def avanzar(self) -> bool:
        """Dice si la barra tiene que repintarse en este fotograma: mientras
        se mueve, y una vez más al llegar, para pintarla en su sitio."""
        if self._inicio is None:
            return False
        # Con su margen: una resta de segundos en coma flotante se queda a
        # una millonésima de la duración y la barra pediría un fotograma más.
        if self.reloj() - self._inicio >= self.DURACION - 1e-6:
            self.terminar()
        return True

    def terminar(self) -> None:
        """La lleva a su sitio sin esperar a que acabe la animación."""
        self._desde, self._inicio = self._hasta, None

    def moviendose(self) -> bool:
        return self._inicio is not None

    def destino(self) -> float:
        return self._hasta


class LevelBar(QWidget):
    """Una barra de un solo tramo: cuánto de un total, sin leyenda."""

    HEIGHT = 8

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._p = palette
        self._fraccion = Deslizador()
        self.setFixedHeight(self.HEIGHT)
        # It takes all the room left; this little only with the largest
        # letter in the narrowest window, where the figures come first.
        self.setMinimumWidth(28)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def fraction(self) -> float:
        """El dato, no lo que se ve a media animación."""
        return self._fraccion.destino()

    def shown_fraction(self) -> float:
        return self._fraccion.valor()

    def set_fraction(self, fraccion: float) -> None:
        fraccion = max(0.0, min(1.0, fraccion))
        if self._fraccion.fijar(fraccion, animar=self.isVisible()):
            self.update()

    def advance(self, phase: float) -> bool:
        """Un fotograma; dice si sigue moviéndose.

        La barra va por el reloj (`Deslizador`), no por la fase. La fase a 1
        es lo que pide la ventana al parar el movimiento: entonces se pone en
        su sitio, sin quedarse a medio camino hasta la muestra siguiente.
        """
        if phase >= 1.0 and self._fraccion.moviendose():
            self._fraccion.terminar()
            self.update()
        elif self._fraccion.avanzar():
            self.update()
        return self._fraccion.moviendose()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        rect = QRectF(self.rect())
        camino = QPainterPath()
        camino.addRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        painter.setClipPath(camino)
        painter.setBrush(QBrush(self._p.q("line")))
        painter.drawRect(rect)
        painter.setBrush(QBrush(self._p.q("accent")))
        painter.drawRect(QRectF(0, 0, rect.width() * self._fraccion.valor(), rect.height()))
        painter.end()


class ReservedLabel(Label):
    """A label that asks for its reserved width when there's room, and can
    shrink and wrap when there isn't: as a minimum, the reservation pushed
    a narrow window's page off the right edge.

    With `reserved_text`, the longest it can say, it also keeps the height
    that text needs at its width: where it would wrap, the figures take two
    lines from the start, instead of jumping to a second one when they grow
    and moving the row."""

    reserved_width = 0
    reserved_text = ""

    def sizeHint(self) -> QSize:  # noqa: N802
        hint = super().sizeHint()
        return QSize(max(hint.width(), self.reserved_width), hint.height())

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        height = super().heightForWidth(width)
        if not self.reserved_text or not self.wordWrap():
            return height
        margins = self.contentsMargins()
        inner = max(1, width - margins.left() - margins.right() - 2 * self.margin())
        needed = self.fontMetrics().boundingRect(
            QRect(0, 0, inner, 1 << 20), int(Qt.TextFlag.TextWordWrap),
            painted(self.reserved_text, self.font())).height()
        return max(height, needed + margins.top() + margins.bottom() + 2 * self.margin())


class LevelList(QWidget):
    """Several «so much of so much», one per row.

    Each with its name at the left, its bar, and at the right the figure and
    the percentage: what each bar is needs no legend. The rows are made once
    and rewritten, as in `InfoGrid`; one without a figure hides whole, also
    when a permission holds it: an empty bar says nothing.
    """

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._p = palette
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(theme.METRICS.grid_hspace)
        self._grid.setVerticalSpacing(theme.METRICS.grid_vspace + 1)
        self._grid.setColumnStretch(1, 1)
        self._rows: dict[str, tuple] = {}

    # The names go on one line while the longest takes no more than this
    # share of the row; past it, on two, so the bars keep their room.
    NAMES_SHARE = 0.3

    def _fit_the_names(self) -> None:
        """A label that may wrap asks for less than its text's width, and
        «Controlador de memoria» went in two lines beside an empty row. Of
        every row, hidden ones too: the bars don't move when one comes back."""
        longest = max((math.ceil(_laid_out_width(row[0].font(), name)) + 1
                       for name, row in self._rows.items()), default=0)
        self._grid.setColumnMinimumWidth(
            0, longest if longest <= self.width() * self.NAMES_SHARE else 0)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit_the_names()

    def add(self, name: str) -> None:
        fila = len(self._rows)
        nombre = Label(name)
        nombre.setObjectName("FieldName")
        nombre.setFont(ui_font(theme.METRICS.small_pt))
        # Two lines before the row runs off a narrow window.
        nombre.setWordWrap(True)
        barra = LevelBar(self._p)
        cifra = ReservedLabel("")
        cifra.setObjectName("FieldValue")
        cifra.setFont(value_font())
        porcentaje = Label("")
        porcentaje.setObjectName("FieldValue")
        porcentaje.setFont(value_font(bold=True))
        for etiqueta in (cifra, porcentaje):
            etiqueta.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        # «2.4 GiB de 15.9 GiB» in two lines rather than past a narrow window.
        cifra.setWordWrap(True)
        # El hueco del «100 %» reservado: sin él la columna bailaba al pasar
        # de una cifra a dos.
        porcentaje.setMinimumWidth(self._ancho_de(porcentaje, "100 %"))
        for columna, widget in enumerate((nombre, barra, cifra, porcentaje)):
            self._grid.addWidget(widget, fila, columna)
        self._rows[name] = (nombre, barra, cifra, porcentaje)
        self._fit_the_names()

    def set(self, name: str, fraction: Optional[float], text: str = "",
            tooltip: str = "", share: Optional[float] = None) -> None:
        """Pone un renglón, o lo esconde si `fraction` es None. `share`: the
        percentage to say when it isn't the bar's, as a figure over its
        limit, with the bar full. `tooltip` goes on the name, the bar and
        the figure."""
        fila = self._rows.get(name)
        if fila is None:
            return
        nombre, barra, cifra, porcentaje = fila
        if fraction is None:
            for widget in fila:
                widget.hide()
            return
        # Antes de enseñar el renglón: si estaba escondido, la barra se pone
        # en su sitio en vez de deslizarse desde un dato que ya no se veía.
        barra.set_fraction(fraction)
        for widget in fila:
            widget.show()
        if cifra.text() != text:
            cifra.setText(text)
        pct = f"{(fraction if share is None else share) * 100:.0f} %"
        if porcentaje.text() != pct:
            porcentaje.setText(pct)
        for widget in (nombre, barra, cifra, porcentaje):
            if widget.toolTip() != tooltip:
                widget.setToolTip(tooltip)

    def reserve(self, name: str, texts: Iterable[str]) -> None:
        """Reserva para la cifra de ese renglón el ancho del más largo de
        `texts`, lo más largo que puede llegar a decir.

        La columna de las cifras es una para todos los renglones y mide lo
        que mida su texto más ancho: sin reserva, «97 GB/s de 644 GB/s»
        frente a «116 GB/s de 644 GB/s» cambiaba su ancho, y con él el largo
        del fondo de todas las barras. Las cifras son tabulares
        (`value_font`), así que el texto más largo es el más ancho.
        """
        fila = self._rows.get(name)
        if fila is None:
            return
        cifra = fila[2]
        ancho = max((self._ancho_de(cifra, t) for t in texts), default=0)
        if cifra.reserved_width != ancho:
            cifra.reserved_width = ancho
            cifra.updateGeometry()

    @staticmethod
    def _ancho_de(etiqueta: QLabel, texto: str) -> int:
        """Lo que pide la etiqueta para ese texto, medido como lo mide ella:
        `horizontalAdvance` se queda a veces un píxel corto, y ese píxel
        movía la columna."""
        return etiqueta.fontMetrics().size(0, texto).width()

    def has(self, name: str) -> bool:
        return name in self._rows

    def visible_rows(self) -> list[str]:
        return [name for name, fila in self._rows.items() if not fila[0].isHidden()]

    def text_of(self, name: str) -> str:
        """Lo que se lee en un renglón: «2.6 GB de 15.9 GB · 16 %»."""
        _nombre, _barra, cifra, porcentaje = self._rows[name]
        return " · ".join(t for t in (cifra.text(), porcentaje.text()) if t)


def memory_segments(memory) -> list[render.Segment]:
    """Los tramos de la barra de memoria: lo mismo en Inicio, Memoria y Sistema.

    Los tres más el hueco del fondo suman el total, por eso van las
    aplicaciones y no «en uso»: lo segundo incluye caché que no se devuelve y
    haría que la barra se pasara. La caché va con su color y no con el del
    fondo: en Inicio iba con el de la línea, que es el de la barra vacía, y no
    se distinguía de lo libre.

    Los tres son tonos del acento, de más a menos lleno: lo que ocupan los
    programas, lo que se devuelve si hace falta y lo que casi no cuenta. Con
    el azul y el amarillo de los estados, una barra de memoria parecía llevar
    un aviso dentro.
    """
    return [
        render.Segment("apps", _("sys.mem.apps"), memory.apps_bytes, "accent"),
        render.Segment("cache", _("sys.mem.cache"), memory.cache_bytes, "accent/0.5"),
        render.Segment("buffers", _("sys.mem.buffers"), memory.buffers_bytes, "accent/0.25"),
        render.Segment("free", _("sys.mem.free"), memory.free_bytes, "line"),
    ]


class StackedBar(QWidget):
    """Barra de segmentos con leyenda: cuánto ocupa cada cosa de un total.

    Para la memoria dice de un vistazo algo que una lista de cifras no cuenta:
    que el hueco «libre» de Linux es pequeño a propósito, porque lo que sobra
    se usa como caché de disco y se devuelve en cuanto hace falta.
    """

    BAR_HEIGHT = 14

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._p = palette
        self._segments: list[render.Segment] = []
        self._total = 0.0
        # El largo que se ve de cada tramo, por su clave: se desliza
        # (`Deslizador`); la leyenda dice siempre el dato. Se crean una vez
        # por tramo y se reutilizan en cada muestra.
        self._largos: dict[str, Deslizador] = {}
        self._formatter = str

        self._legend = ChipRow()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        # Un hueco de verdad y no un `addSpacing`: ese es comprimible, y
        # cuando la ventana se estrecha y la leyenda pasa a dos filas, Qt lo
        # aplastaba y las insignias acababan pintadas encima de la barra.
        self._hueco_de_la_barra = QWidget()
        self._hueco_de_la_barra.setFixedHeight(self.BAR_HEIGHT)
        self._hueco_de_la_barra.setSizePolicy(QSizePolicy.Policy.Expanding,
                                              QSizePolicy.Policy.Fixed)
        layout.addWidget(self._hueco_de_la_barra)
        layout.addWidget(self._legend)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

    def set_segments(self, segments: list[render.Segment], total: float,
                     formatter=None, hover=None) -> None:
        """`hover`: the same value in other units, on each chip's tooltip
        (a disk's GiB under its GB)."""
        self._segments = list(segments)
        self._total = total or 1.0
        a_la_vista = self.isVisible()
        for tramo in self._segments:
            fraccion = max(0.0, tramo.value) / self._total
            if tramo.key not in self._largos:
                self._largos[tramo.key] = Deslizador(fraccion)
            else:
                self._largos[tramo.key].fijar(fraccion, animar=a_la_vista)
        if formatter is not None:
            self._formatter = formatter
        visibles = [s for s in self._segments if s.value > 0]
        borde = self._p.q("muted", 0.6)
        self._legend.set_chips(
            (f"{s.label}  {self._formatter(s.value)}" for s in visibles),
            swatches=[(self._color(s.token), borde) for s in visibles],
            tooltips=["\n\n".join(t for t in (hover(s.value) if hover else "", s.tooltip) if t)
                      for s in visibles],
        )
        self._reservar_alto()
        self._repintar_la_barra()

    def _repintar_la_barra(self) -> None:
        """Solo la franja de la barra. La leyenda va debajo, dentro de este
        mismo widget, y repintarlo entero repintaba también sus insignias en
        cada fotograma de la animación: casi cien por segundo en Inicio. Sus
        textos ya se repintan solos cuando cambian."""
        self.update(0, 0, self.width(), self.BAR_HEIGHT)

    def advance(self, phase: float) -> bool:
        """Un fotograma; dice si algún tramo sigue moviéndose (`LevelBar.advance`)."""
        if phase >= 1.0 and any(d.moviendose() for d in self._largos.values()):
            for largo in self._largos.values():
                largo.terminar()
            self._repintar_la_barra()
        elif any([d.avanzar() for d in self._largos.values()]):
            self._repintar_la_barra()
        return any(d.moviendose() for d in self._largos.values())

    def _color(self, token: str) -> QColor:
        """El color de un tramo: uno de la paleta, o un tono suyo.

        «accent/0.5» es el acento a medias con el fondo de la tarjeta. Mezclado
        y no translúcido, para que el cuadradito de la leyenda —que va sobre
        otro fondo— sea exactamente el de la barra.
        """
        nombre, _barra, cuanto = token.partition("/")
        color = self._p.q(nombre)
        if not cuanto:
            return color
        fondo, peso = self._p.q("surface"), float(cuanto)
        return QColor(*(round(f + (c - f) * peso) for c, f in (
            (color.red(), fondo.red()), (color.green(), fondo.green()),
            (color.blue(), fondo.blue()))))

    def _reservar_alto(self) -> None:
        """Exige el alto de la barra más el de su leyenda, sin negociar.

        Un layout apretado reparte a base de encoger a quien se deja, y aquí
        lo que se encogía era el hueco de la barra: la leyenda subía encima de
        ella y las insignias salían cortadas por la mitad. Con un mínimo de
        verdad, el que cede es el espacio de alrededor.
        """
        filas = max(1, self._legend.filas())
        alto = (self.BAR_HEIGHT + self.layout().spacing()
                + filas * self._legend.alto_de_fila()
                + max(0, filas - 1) * self._legend.layout().spacing())
        if self.minimumHeight() != alto:
            self.setMinimumHeight(alto)
            self.updateGeometry()

    def _tramo_en(self, x: float) -> Optional[render.Segment]:
        """The segment drawn at that x, as paintEvent lays them."""
        offset = 0.0
        for tramo in self._segments:
            largo = self._largos.get(tramo.key)
            fraccion = largo.valor() if largo is not None else tramo.value / self._total
            if fraccion <= 0:
                continue
            offset += self.width() * fraccion
            if x < offset:
                return tramo
        return None

    def event(self, evento) -> bool:  # noqa: N802
        if evento.type() == QEvent.Type.ToolTip and evento.pos().y() <= self.BAR_HEIGHT:
            tramo = self._tramo_en(evento.pos().x())
            ayuda = tramo.tooltip if tramo else ""
            if ayuda:
                QToolTip.showText(evento.globalPos(), ayuda, self)
            else:
                QToolTip.hideText()
                evento.ignore()
            return True
        return super().event(evento)

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self._segments:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        rect = QRectF(0, 0, self.width(), self.BAR_HEIGHT)
        path = QPainterPath()
        path.addRoundedRect(rect, 4, 4)
        painter.setClipPath(path)

        painter.setBrush(QBrush(self._p.q("line")))
        painter.drawRect(rect)

        offset = 0.0
        for tramo in self._segments:
            largo = self._largos.get(tramo.key)
            fraccion = largo.valor() if largo is not None else tramo.value / self._total
            if fraccion <= 0:
                continue
            width = rect.width() * fraccion
            painter.setBrush(QBrush(self._color(tramo.token)))
            painter.drawRect(QRectF(offset, 0, width, self.BAR_HEIGHT))
            offset += width
        painter.end()




class ShareButtons(QWidget):
    """«Copy as image» and «Save…» for a test's result, and a line that says
    what came of it, on the page itself (rule 9).

    The card is drawn when asked, not before: `set_card` takes how to draw
    it and the file name it suggests, or None to hide the buttons."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._draw = None
        self._file_name = ""
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(4)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        # Under the buttons, and in as many lines as it needs: beside them, a
        # saved file's folder made the page wider than a narrow window.
        self.note = Label("")
        self.note.setObjectName("Muted")
        self.note.setFont(ui_font(theme.METRICS.small_pt))
        self.note.setWordWrap(True)
        self.note.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        self.note.hide()
        self.copy_button = Button(_("share.test.copy"))
        self.save_button = Button(_("share.test.save"))
        for button in (self.copy_button, self.save_button):
            button.setObjectName("GhostButton")
            button.setToolTip(_("share.test.tip"))
        self.copy_button.clicked.connect(self._copy)
        self.save_button.clicked.connect(self._save)
        row.addStretch(1)
        row.addWidget(self.copy_button)
        row.addWidget(self.save_button)
        column.addLayout(row)
        column.addWidget(self.note)
        self.hide()

    def _say(self, text: str) -> None:
        self.note.setText(text)
        self.note.setVisible(bool(text))

    def set_card(self, draw, file_name: str = "") -> None:
        """`draw()` gives the card's pixmap; None hides the buttons. What
        came of the last copy was about the card before."""
        self._say("")
        self._draw, self._file_name = draw, file_name
        self.setVisible(draw is not None)

    def _copy(self) -> None:
        if self._draw is None:
            return
        QApplication.clipboard().setPixmap(self._draw())
        self._say(_("share.copied"))

    def _save(self) -> None:
        import pathlib

        from PySide6.QtWidgets import QFileDialog

        from . import tarjeta

        if self._draw is None:
            return
        suggested = str(pathlib.Path.home() / self._file_name)
        path, _filter = QFileDialog.getSaveFileName(
            self, _("share.test.dialog"), suggested, "PNG (*.png)")
        if not path:
            return
        saved = tarjeta.save_image(self._draw(), path)
        self._say(_("share.saved").format(ruta=render.home_path(path)) if saved
                  else _("share.failed"))
