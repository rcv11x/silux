"""El informe completo: lo que enseña cada página, tal y como lo enseña.

`report.py` escribía el informe a mano, sección a sección, desde la foto, y
se quedaba atrás de la ventana: cada dato nuevo había que acordarse de
llevarlo también allí, y la mitad no estaba. Este no tiene una lista propia
de qué contar. Monta la ventana de verdad sin pantalla, le da la foto ya
anonimizada, abre cada página y la recorre en el orden de sus layouts: las
tarjetas salen como títulos, las rejillas como «campo: valor» o como tablas,
las fichas grandes con su cifra y su unidad, y lo que falta por permisos con
su candado dicho en palabras. Lo que se formatea es lo que formatea
`render.py` para la ventana, porque es la ventana.

`tests/test_informe_completo.py` lo comprueba con cada volcado: todo texto
que se ve en una página está en su apartado del informe.
"""

from __future__ import annotations

import dataclasses
import re
import unicodedata
from typing import Iterable, Optional

from .. import render
from ..i18n import _
from ..model import without_last_clocks

# Un título de Markdown: almohadillas y un espacio. «#1 SMP PREEMPT…», la
# compilación del kernel, no lo es.
_TITULO = re.compile(r"#{1,6} ")

# What the report leaves out: Settings are preferences and About is Silux's
# own, and neither says anything of the machine.
FUERA = ("nav.settings", "nav.about")


def section_ids() -> list[str]:
    """Los nombres con que se eligen secciones en `--sections`: los de la
    clave (`cpu`, `board`, `memory`…)."""
    from .app import SECTIONS

    return [clave.split(".", 1)[1] for clave, _activa in SECTIONS if clave not in FUERA]


def _normal(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sin_tildes if not unicodedata.combining(c)).lower().strip()


def wanted(clave: str, sections: Optional[Iterable[str]]) -> bool:
    """Si la sección `clave` (`nav.cpu`) está entre las pedidas, por su
    identificador (`cpu`) o por su nombre en la barra lateral («Placa base»,
    «placa base»)."""
    if not sections:
        return True
    pedidas = {_normal(s) for s in sections}
    nombre = _normal(_(clave))
    return (_normal(clave.split(".", 1)[1]) in pedidas or nombre in pedidas
            or nombre.split()[0] in pedidas)


def build(snapshot, sections: Optional[Iterable[str]] = None,
          anonymous: bool = True, inside_app: bool = False, tracker=None) -> str:
    """El informe en Markdown, anonimizado salvo que se pida lo contrario.
    `sections` limita las páginas.

    `tracker`: the open window's minimums, maximums and means
    (`tracking.Tracker`), which Sensores writes. Without it (the report made
    from the terminal saw one snapshot) Sensores has only its current values:
    with one reading they would be that reading three more times.

    Hace falta una `QApplication`; si no la hay, se crea una sin pantalla.
    """
    import os

    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication

    if QApplication.instance() is None:
        # Sin pantalla aunque la haya: no se enseña ninguna ventana.
        os.environ["QT_QPA_PLATFORM"] = "offscreen"

    from .. import privacidad, report
    from ..settings import Preferences
    from . import theme
    from .app import SECTIONS, MainWindow, seccion_que_falta

    aplicacion = QApplication.instance() or QApplication(["silux"])
    preferencias = Preferences(window_width=1400, window_height=1000,
                               font_scale="normal").normalized()
    # From the open window (`inside_app`), the user's theme stays: applying
    # one would restyle the whole application.
    if not inside_app:
        theme.apply(aplicacion, "dark", preferencias.density, "normal")
    # «Calculando…» is the screen waiting a second for a figure: a report
    # made then says it is missing.
    snapshot = without_last_clocks(dataclasses.replace(snapshot, first_reading=False))
    foto = privacidad.anonymize(snapshot) if anonymous else snapshot
    mounts = privacidad.mount_substitutes(snapshot) if anonymous else None
    host = privacidad.real_host(snapshot) if anonymous else None
    ventana = MainWindow(preferencias)
    if inside_app:
        # Laid out and painted, but never on screen.
        from PySide6.QtCore import Qt
        ventana.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    sensors_tree = ventana.monitor_page.tree
    if tracker is not None:
        # The session's, as they were: this window's two snapshots don't
        # count again.
        ventana._tracker = ventana.monitor_page._tracker = tracker.frozen_copy()
    else:
        for column in range(2, sensors_tree.VALUE_COLUMNS + 1):
            sensors_tree.setColumnHidden(column, True)
    try:
        ventana.resize(1400, 1000)
        ventana.show()
        # Dos veces: lo que se deriva de dos muestras (los ritmos, las
        # medias) solo sale con la segunda.
        ventana._on_sample(foto)
        ventana._on_sample(foto)
        partes = [report.header(foto, anonymous=anonymous, translate=_,
                                examples=True)]
        for clave, activa in SECTIONS:
            if not activa or clave in FUERA or not wanted(clave, sections):
                continue
            if not ventana.select_section(clave) or seccion_que_falta(ventana, clave):
                continue
            aplicacion.processEvents()
            pagina = ventana.stack.currentWidget()
            abrir_plegables(pagina)
            aplicacion.processEvents()
            cuerpo = page_text(pagina)
            if clave == "nav.sensors" and cuerpo.strip():
                said = (render.counted("report.sensors.session", tracker.samples())
                        if tracker is not None else _("report.sensors.now"))
                cuerpo = f"{said}\n\n{cuerpo}"
            if cuerpo.strip():
                partes.append(f"\n## {_(clave)}\n\n{cuerpo}")
        # The latest processor, memory and disk tests, whole: the pages show
        # only their summary, and the whole run is what lets a foreign figure
        # be checked.
        if not sections:
            partes += [section for section in (
                report.cpu_test(translate=_),
                report.memory_test(translate=_),
                report.disk_test(translate=_, mounts=mounts, host=host)) if section]
        partes.append(report.diagnosis(foto, translate=_))
    finally:
        ventana.hide()
        ventana.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    return "\n".join(partes).strip() + "\n"


def abrir_plegables(pagina) -> None:
    """Abre lo plegado: en el informe va todo, también lo que en la ventana
    hay que desplegar (los identificadores de una gráfica, el desglose de la
    memoria)."""
    from .widgets import Plegable

    for plegable in pagina.findChildren(Plegable):
        if not plegable.abierto():
            plegable.set_abierto(True)
    # What a page folds its own way (Red, its virtual interfaces).
    if hasattr(pagina, "open_for_report"):
        pagina.open_for_report()


def _de_lista(linea: str) -> bool:
    """A list item or a table row, at any depth."""
    return linea.lstrip().startswith(("- ", "|"))


def page_text(pagina) -> str:
    """Lo que enseña una página, en Markdown."""
    lineas = _lineas(pagina, pagina)
    # Sin líneas en blanco repetidas.
    salida: list[str] = []
    for linea in lineas:
        if linea == "" and (not salida or salida[-1] == ""):
            continue
        # A paragraph right after a list is part of its last item in
        # Markdown: «Iris Xe Graphics: no publica su temperatura.» read as
        # one more sensor. A blank line between them.
        if (salida and linea and _de_lista(salida[-1]) and not _de_lista(linea)
                and not linea.startswith(("#", ">"))):
            salida.append("")
        salida.append(linea)
    return "\n".join(salida).strip()


def _visible(widget, raiz) -> bool:
    if widget is raiz or widget.isVisibleTo(raiz):
        return True
    # Put away under «y N avisos más» (`NoticeBlock`): on screen at a click,
    # and the report tells it all.
    parent = widget.parentWidget()
    return bool(widget.property("capped")) and parent is not None and _visible(parent, raiz)


def _texto_de_etiqueta(etiqueta) -> str:
    """El texto de una etiqueta, entero y sin marcas: el de una
    `ElidingLabel` sin recortar, y el de una con texto enriquecido sin el
    HTML."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import Qt as QtGui
    from PySide6.QtGui import QTextDocument

    from .widgets import ZERO_WIDTH_SPACE, ElidingLabel

    if own := etiqueta.property("report_text"):
        return own
    texto = etiqueta.full_text() if isinstance(etiqueta, ElidingLabel) else etiqueta.text()
    # Where a long word may break on screen (a BIOS version) is not text.
    texto = texto.replace(ZERO_WIDTH_SPACE, "")
    # A «—» with its why on hover: the report has no hover,
    # so the why goes beside it.
    # The same for a dash with its word, «— en reposo».
    if (isinstance(etiqueta, ElidingLabel) and (texto == "—" or texto.startswith("— "))
            and etiqueta.explained()):
        why = etiqueta.explanation().removeprefix(texto).strip()
        return f"{texto} ({' '.join(why.split())})" if why else texto
    if etiqueta.textFormat() == Qt.TextFormat.RichText or (
            etiqueta.textFormat() == Qt.TextFormat.AutoText and QtGui.mightBeRichText(texto)):
        documento = QTextDocument()
        documento.setHtml(texto)
        texto = documento.toPlainText()
    return "\n".join(" ".join(line.split()) for line in texto.splitlines() if line.strip())


def _es_hoja(widget) -> bool:
    """Una pieza que dice una sola cosa: una etiqueta, un candado, una barra
    pintada. Lo que lleva dentro tarjetas, rejillas de datos o tablas no lo
    es."""
    from PySide6.QtWidgets import QAbstractButton, QLabel, QScrollArea, QTreeWidget

    from .corematrix import CoreMatrix
    from .widgets import Card, ChipRow, InfoGrid, LockMark, Sparkline, Table

    if isinstance(widget, (QLabel, LockMark, QAbstractButton, ChipRow, Sparkline)):
        return True
    if isinstance(widget, (Card, InfoGrid, Table, QTreeWidget, QScrollArea, CoreMatrix)):
        return False
    return widget.layout() is None or _todo_hojas(widget.layout())


def _items(disposicion) -> list:
    """Los widgets y sublayouts de un layout, en su orden; en una rejilla, por
    filas."""
    from PySide6.QtWidgets import QGridLayout

    if isinstance(disposicion, QGridLayout):
        posiciones = []
        for i in range(disposicion.count()):
            fila, columna, _alto, _ancho = disposicion.getItemPosition(i)
            posiciones.append((fila, columna, disposicion.itemAt(i)))
        return [item for _f, _c, item in sorted(posiciones, key=lambda x: (x[0], x[1]))]
    return [disposicion.itemAt(i) for i in range(disposicion.count())]


def _todo_hojas(disposicion) -> bool:
    for item in _items(disposicion):
        if item.widget() is not None and not _es_hoja(item.widget()):
            return False
        if item.layout() is not None and not _todo_hojas(item.layout()):
            return False
    return True


def _celda(item, raiz) -> str:
    """Lo que dice una celda o un renglón, en una línea."""
    if item.widget() is not None:
        lineas = _lineas(item.widget(), raiz)
    elif item.layout() is not None:
        lineas = _de_layout(item.layout(), raiz)
    else:
        return ""
    return " ".join(l.strip() for l in lineas if l.strip() and not _TITULO.match(l))


def _filas(rejilla, raiz, columnas: bool = False, stacked: bool = False) -> list[list[str]]:
    """Las celdas con algo que decir de una rejilla, fila a fila.

    Con `columnas`, cada celda en su columna aunque esté vacía: en una tabla,
    quitar un hueco corre las de la derecha bajo otra cabecera. With
    `stacked`, each name sits above its value (a narrow name-and-value
    table) and the two grid rows are one row of the report: what it says
    doesn't depend on how wide the window was."""
    filas: dict[int, dict[int, str]] = {}
    for i in range(rejilla.count()):
        fila, columna, _alto, _ancho = rejilla.getItemPosition(i)
        if stacked:
            fila, columna = divmod(fila, 2)
        texto = _celda(rejilla.itemAt(i), raiz)
        if texto:
            filas.setdefault(fila, {})[columna] = texto
    if columnas:
        ancho = max((c for celdas in filas.values() for c in celdas), default=-1) + 1
        return [[celdas.get(c, "") for c in range(ancho)]
                for _f, celdas in sorted(filas.items()) if celdas]
    return [[celdas[c] for c in sorted(celdas)] for _f, celdas in sorted(filas.items())
            if celdas]


def _tabla(filas: list[list[str]]) -> list[str]:
    if not filas:
        return []
    ancho = max(len(f) for f in filas)
    salida = [""]
    for n, fila in enumerate(filas):
        fila = fila + [""] * (ancho - len(fila))
        # A Markdown cell is one line: a title in two is one title.
        salida.append("| " + " | ".join(c.replace("|", "\\|").replace("\n", " ")
                                        for c in fila) + " |")
        if n == 0:
            salida.append("|" + "---|" * ancho)
    return salida + [""]


def _lineas(widget, raiz, level: int = 3) -> list[str]:
    """`level`: the heading level of a card here; a part of a page with its
    own title (each core type, each graphics card) pushes what it holds one
    level down."""
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QLabel, QScrollArea, QTreeWidget

    from .corematrix import CoreMatrix
    from .widgets import Card, ChipRow, InfoGrid, LockMark, Plegable, Sparkline, StatTile, Table

    if not _visible(widget, raiz):
        return []
    if widget.property("report_title"):
        return []                    # its section writes it as a heading
    if widget.property("about_its_chart"):
        # What a curve draws and how far back: the report has no curve, and
        # under the card's figures it read as if they were of that stretch.
        return []
    if isinstance(widget, LockMark):
        return [f"({_('report.locked')})"]
    if isinstance(widget, (QAbstractButton, Sparkline)):
        return []
    if isinstance(widget, CoreMatrix):
        return widget.report_lines()
    # Painted by hand: what it shows, in the words it would say.
    if callable(getattr(widget, "report_lines", None)):
        lines = widget.report_lines()
        # A card that says something keeps its heading.
        title = getattr(widget, "_title_label", None) if isinstance(widget, Card) else None
        if lines and title is not None and title.isVisibleTo(raiz) and title.text().strip():
            return ["", f"{'#' * level} {_texto_de_etiqueta(title)}", ""] + lines
        return lines
    if isinstance(widget, StatTile):
        if widget.is_locked():
            # Its detail on screen says the same: «with permissions».
            return [f"- {widget.caption.text()}: ({_('report.locked')})"]
        figure = widget.figure_text()
        detail = (_texto_de_etiqueta(widget.detail)
                  if widget.detail.isVisibleTo(raiz) else "")
        # A tile's «—» with a why on hover (`dash_why`, set by its page): the
        # report has no hover, so it goes in brackets, as a row's does.
        if figure == render.DASH and (why := widget.property("dash_why") or ""):
            detail = ". ".join(p for p in (detail, why) if p)
        return [f"- {widget.caption.text()}: {figure}" + (f" ({detail})" if detail else "")]
    if isinstance(widget, ChipRow):
        # The labels it has, not those in sight: it makes them anew when its
        # width changes, and until Qt shows the new ones none was read.
        chips = [_texto_de_etiqueta(c) for c in widget.badges() if c.text().strip()]
        return [" · ".join(chips)] if chips else []
    if isinstance(widget, InfoGrid):
        return [("- " + ": ".join(f)) if len(f) == 2 else "- " + " · ".join(f)
                for f in _filas(widget._grid, raiz, stacked=widget._stacked)]
    if isinstance(widget, Table):
        # On paper there is room for the columns the window has none for.
        with widget.every_column():
            return _tabla(_filas(widget._grid, raiz, columnas=True))
    if isinstance(widget, QTreeWidget):
        return _arbol(widget)
    if isinstance(widget, QLabel):
        text = _texto_de_etiqueta(widget)
        lines = text.splitlines() if text else []
        # A short line whose whole is on hover (`report_tooltip`, set by its
        # page): the report has no hover, so the whole goes under it.
        tip = " ".join(widget.toolTip().split()) if widget.property("report_tooltip") else ""
        short = " ".join(text.split())
        if lines and tip and tip != short:
            # The whole that only adds to the line («…: rendimiento FP32. Ese
            # reloj es de 1.10 GHz.») takes its place; another goes under it.
            if tip.startswith(short.rstrip(".")):
                return [tip]
            lines.append(tip)
        return lines
    if isinstance(widget, QComboBox):
        return [widget.currentText()] if widget.currentText() else []
    if widget.objectName() == "Notice":
        return _notice(widget, raiz)
    if widget.objectName() == "InlineNotice":
        # A page's line with its button: its text, and what it folds.
        return [line for label in widget.told() if not label.isHidden()
                for line in _texto_de_etiqueta(label).splitlines()]

    out: list[str] = []
    section_title = getattr(widget, "report_title_label", None)
    if (section_title is not None and section_title.isVisibleTo(raiz)
            and section_title.text().strip()):
        out += ["", f"{'#' * level} {_texto_de_etiqueta(section_title)}", ""]
        level += 1
    if isinstance(widget, Card):
        title = getattr(widget, "_title_label", None)
        if title is not None and title.isVisibleTo(raiz) and title.text().strip():
            out += ["", f"{'#' * level} {_texto_de_etiqueta(title)}", ""]
            # What the card leaves out, on its title's tooltip: the report
            # has no hover, so it goes under the title.
            if title.toolTip().strip():
                out += [" ".join(title.toolTip().split()), ""]
    if isinstance(widget, Plegable) and widget.objectName() == "UnreadLine":
        # What can't be read, one why each, as a list. As bare lines Markdown
        # ran them, and the figures after, into one paragraph under the
        # heading. Marked with «*»: a blank line doesn't end a list in
        # CommonMark, and the card's «- Temperatura: …» after it joined it;
        # another marker starts another list.
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QLabel

        # A label holding one why per line (Sensors') gives one row each.
        rows = [" ".join(line.split()) for w in widget._caja.findChildren(
            QLabel, options=Qt.FindChildOption.FindDirectChildrenOnly)
            for line in w.text().split("\n")]
        # At its sibling cards' level: it sits beside them, not inside one.
        return out + ["", f"{'#' * level} {widget._titulo}", ""] + [
            f"* {row}" for row in rows if row] + [""]
    if isinstance(widget, Plegable):
        out += ["", f"{'#' * (level + 1)} {widget._titulo}", ""]
    if isinstance(widget, QScrollArea) and widget.widget() is not None:
        return out + _lineas(widget.widget(), raiz, level)
    # Placed by hand, without a layout to walk: it says what it holds.
    if callable(getattr(widget, "report_children", None)):
        for child in widget.report_children():
            out += _lineas(child, raiz, level)
        return out

    layout = widget.layout()
    if layout is not None:
        out += _de_layout(layout, raiz, saltar=getattr(widget, "_title_label", None),
                          level=level)
    if widget.property("report_why_once"):
        out = _why_once(out)
    return out


# A row's «—» with its why in brackets, as `_texto_de_etiqueta` writes it.
_DASH_WHY = re.compile(r": — \((.+)\)$")


def _why_once(lines: list[str]) -> list[str]:
    """A card's rows with the same why after their «—» (a battery that gives
    nothing), in a widget that asks for it (`report_why_once`): the why
    written once, after the first. A why that holds one already written
    keeps only what it adds («Enchufada, sin cargar.»)."""
    seen: list[str] = []
    out = []
    for line in lines:
        found = _DASH_WHY.search(line)
        if found is not None:
            why = rest = found.group(1)
            for said in seen:
                rest = rest.replace(said, "")
            rest = " ".join(rest.split())
            line = line[:found.start()] + (f": — ({rest})" if rest else ": —")
            seen.append(why)
        out.append(line)
    return out


def _notice(notice, root) -> list[str]:
    """A notice as a quote with its title in bold, so it doesn't read as part
    of the text above it. What it folds under «More information» goes in
    too: the report is read without clicking anything."""
    from PySide6.QtWidgets import QLabel

    if callable(getattr(notice, "told", None)):
        labels = [label for label in notice.told() if not label.isHidden()]
    else:
        labels = [label for label in notice.findChildren(QLabel) if label.isVisibleTo(root)]
    texts = [text for text in map(_texto_de_etiqueta, labels) if text]
    if not texts:
        return []
    title, *rest = texts
    return ["", f"> **{title}**", *(f"> {line}" for text in rest
                                     for line in text.splitlines()), ""]


def _arbol(arbol) -> list[str]:
    from PySide6.QtWidgets import QTreeWidgetItemIterator

    from .sensortree import ROLE_PLACEHOLDER, ROLE_RESTING

    # What the window hides doesn't go in, and columns with nothing in them
    # (the trend line, the stretch) don't either.
    columns = [c for c in range(arbol.columnCount()) if not arbol.isColumnHidden(c)]
    rows = []
    iterador = QTreeWidgetItemIterator(arbol)
    while iterador.value() is not None:
        fila = iterador.value()
        nivel, padre = 0, fila.parent()
        while padre is not None:
            nivel, padre = nivel + 1, padre.parent()
        cells = {c: fila.text(c).strip() for c in columns}
        if fila.data(1, ROLE_PLACEHOLDER) and cells.get(1):
            # Greyed in the window; the report has no colour, so it says it.
            cells[1] += f" ({_('report.placeholder')})"
        if fila.data(1, ROLE_RESTING):
            cells[1] = render.cpu_clock(None, at_rest=True)
        rows.append((nivel, cells))
        iterador += 1
    used = [c for c in columns if any(cells[c] for _level, cells in rows)]
    lines = []
    if not arbol.isHeaderHidden():
        names = [arbol.headerItem().text(c).strip() for c in used]
        if any(names):
            lines.append("*" + " · ".join(n for n in names if n) + "*")
    for level, cells in rows:
        texts = [cells[c] for c in used if cells[c]]
        if texts:
            lines.append("  " * level + "- " + " · ".join(texts))
    return lines


def _column(item) -> bool:
    """A widget whose own layout stacks more than one piece, top to bottom."""
    from PySide6.QtWidgets import QBoxLayout

    layout = item.widget().layout() if item.widget() is not None else None
    return (isinstance(layout, QBoxLayout) and layout.count() > 1
            and layout.direction() in (QBoxLayout.Direction.TopToBottom,
                                       QBoxLayout.Direction.BottomToTop))


def _de_layout(disposicion, raiz, saltar=None, level: int = 3) -> list[str]:
    """Un layout: si todo lo que lleva son hojas, en una línea (una fila de
    una rejilla, una por fila); si lleva tarjetas o rejillas, recorrido."""
    from PySide6.QtWidgets import QBoxLayout, QGridLayout

    items = [i for i in _items(disposicion) if i.widget() is None or i.widget() is not saltar]
    if isinstance(disposicion, QGridLayout) and _todo_hojas(disposicion):
        return [("- " + f[0] + ": " + " · ".join(f[1:])) if len(f) > 1 else f[0]
                for f in _filas(disposicion, raiz)]
    horizontal = (isinstance(disposicion, QBoxLayout) and disposicion.direction() in (
        QBoxLayout.Direction.LeftToRight, QBoxLayout.Direction.RightToLeft))
    # A row joins its pieces in one line, unless one is a column of lines of
    # its own (a name and its line, beside the maker's logo): read down.
    if horizontal and _todo_hojas(disposicion) and not any(_column(i) for i in items):
        texto = " ".join(c for c in (_celda(i, raiz) for i in items) if c)
        return [texto] if texto else []
    lineas: list[str] = []
    for item in items:
        if item.widget() is not None:
            lineas += _lineas(item.widget(), raiz, level)
        elif item.layout() is not None:
            # A card's title can sit in a row of its own, beside its icon.
            lineas += _de_layout(item.layout(), raiz, saltar=saltar, level=level)
    return lineas
