"""Paleta, métricas y hoja de estilos.

Se define un juego de tokens propio en vez de heredar los colores del sistema
tal cual: una aplicación de datos densos necesita jerarquía (superficie,
línea, tinta, tinta apagada) y las paletas de escritorio solo garantizan un
puñado de roles. Del sistema sí se hereda, si el usuario no dice otra cosa,
la decisión de claro u oscuro y la tipografía.

Los neutros tiran a frío y el acento es cobre: el color de las pistas de una
placa y de los disipadores, que contrasta con los grises azulados sin
pelearse con ellos.

`METRICS` es una variable de módulo a propósito. Los widgets la leen al
construirse, y cambiar de densidad reconstruye las páginas, así que nunca hay
dos densidades vivas a la vez. La alternativa (pasar las métricas por el
constructor de cada widget) añadía un parámetro a doce clases sin ganar nada.
"""

from __future__ import annotations

import contextlib
import dataclasses
import gc
import os
import pathlib
from dataclasses import dataclass

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import QApplication, QStyle

from .. import thermal

# --------------------------------------------------------------------------
# color
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Palette:
    bg: str
    surface: str
    surface_alt: str
    line: str
    line_soft: str
    ink: str
    ink_dim: str
    muted: str
    accent: str
    accent_soft: str
    accent_wash: str
    ok: str
    warn: str
    crit: str
    info: str
    disabled: str
    # The second and third series of a chart beside the accent, apart from
    # the status colours: a bar in amber or red reads as a warning.
    series_b: str = "#6A47C8"
    series_c: str = "#0E8077"
    # The empty part of a bar, up to its 100 %: seen on its card, and far
    # below the bar's own colour.
    track: str = "#ECEEF2"

    def q(self, name: str, alpha: float = 1.0) -> QColor:
        color = QColor(getattr(self, name))
        if alpha < 1.0:
            color.setAlphaF(alpha)
        return color

    def for_level(self, level: str) -> "str | None":
        """The colour of a `thermal.level`, or None for its own."""
        key = LEVEL_COLOURS.get(level)
        return getattr(self, key) if key else None


# A temperature's level and its colour, here and nowhere else: the style
# sheet below and what paints by hand (the sensors' tree, Home's line) read
# it, so a reading is the same colour wherever it's shown.
LEVEL_COLOURS = {thermal.HIGH: "warn", thermal.CRITICAL: "crit"}
# The value of a label's «level» property for each one, which the style sheet
# matches (`widgets.paint_level`).
LEVEL_PROPERTY = {thermal.HIGH: "high", thermal.CRITICAL: "critical"}

# What a maker's logo of a single colour is painted in on the theme where its
# own wouldn't read (`brand.LOGOS`).
WHITE, BLACK = "#FFFFFF", "#000000"


# Las superficies casi no llevan borde: lo que separa una tarjeta del fondo es
# su tono, y `line_soft` es apenas un filo. Con un borde del mismo peso en
# cada caja —cabecera, fichas, tarjetas, tablas— la página era una rejilla de
# recuadros y no se veía qué mandaba. El acento es el ámbar del logo.
LIGHT = Palette(
    bg="#F4F5F7", surface="#FFFFFF", surface_alt="#F0F2F5",
    line="#E2E5EA", line_soft="#ECEEF2",
    ink="#1B2028", ink_dim="#3A4250", muted="#667080",
    accent="#B04E0C", accent_soft="#96420A", accent_wash="#FBEBDD",
    ok="#2A6E52", warn="#8A6408", crit="#93362E", info="#245F9E",
    disabled="#A7AEBA", series_b="#6A47C8", series_c="#0E8077",
)

DARK = Palette(
    bg="#0F1318", surface="#171C24", surface_alt="#1E242E",
    line="#252C37", line_soft="#1D232C",
    ink="#E8EBF0", ink_dim="#C2C8D2", muted="#8792A2",
    accent="#F2994A", accent_soft="#F7B77D", accent_wash="#2B2017",
    ok="#6FBF9A", warn="#D6AF4E", crit="#E0857D", info="#7FB2E5",
    disabled="#525C6A", series_b="#B49CFF", series_c="#47C1B6",
    # Its `line_soft` was nearly the card's: where the 100 % was didn't show.
    track="#2F3744",
)



def icon_cache() -> pathlib.Path:
    """Where the drawn icons are kept: the user's own runtime folder, which
    nobody else can write. Not a fixed name in /tmp, where another user could
    have left the files that Qt then loads."""
    base = os.environ.get("XDG_RUNTIME_DIR")
    if base and os.path.isdir(base) and os.stat(base).st_uid == os.getuid():
        return pathlib.Path(base) / "silux-icons"
    cache = os.environ.get("XDG_CACHE_HOME") or str(pathlib.Path.home() / ".cache")
    return pathlib.Path(cache) / "silux" / "icons"

def con_alfa(color: str, alfa: float) -> str:
    """El mismo color, translúcido, en la forma que entiende Qt.

    Los lavados de la paleta están escritos a mano, y añadir uno por cada color que alguna vez necesite fondo suave sería una tabla que
    mantener. Para un tinte sobre el fondo que ya hay, esto basta y no puede
    desincronizarse de su color.
    """
    crudo = color.lstrip("#")
    if len(crudo) != 6:
        return color
    r, g, b = (int(crudo[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {alfa:.2f})"


# --------------------------------------------------------------------------
# densidad
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Metrics:
    page_margin: int
    section_gap: int
    card_pad_h: int
    card_pad_v: int
    card_gap: int
    grid_vspace: int
    grid_hspace: int
    base_pt: int
    small_pt: int
    mono_pt: int
    headline_px: int
    tile_value_pt: int
    # The one figure a finished test is about (the processor test's rate).
    hero_pt: int
    chart_height: int
    cell_w: int
    cell_h: int
    nav_width: int
    # A check box's box and a list's arrow: they grow with the text beside them.
    indicator_px: int
    arrow_px: int
    # A table row's height in lines of its text (Sensores): it grows with the
    # font chosen.
    row_lines: float
    # Suelo de la ventana. No es el mínimo técnico (el contenido cabe en unos
    # 230 px) sino el punto por debajo del cual la aplicación deja de leerse
    # bien: los nombres de campo se recortan tanto que dejan de identificar
    # nada. Mejor que el usuario tope aquí a que la encoja hasta lo inútil.
    min_window_w: int
    min_window_h: int


SPACIOUS = Metrics(
    page_margin=18, section_gap=14, card_pad_h=18, card_pad_v=15, card_gap=11,
    grid_vspace=8, grid_hspace=22, base_pt=10, small_pt=10, mono_pt=10,
    headline_px=22, tile_value_pt=20, hero_pt=30, chart_height=38, cell_w=176, cell_h=50,
    indicator_px=15, arrow_px=14, row_lines=1.8,
    nav_width=164, min_window_w=520, min_window_h=430,
)

NORMAL = Metrics(
    page_margin=14, section_gap=10, card_pad_h=15, card_pad_v=12, card_gap=8,
    grid_vspace=5, grid_hspace=16, base_pt=11, small_pt=10, mono_pt=10,
    headline_px=23, tile_value_pt=20, hero_pt=30, chart_height=30, cell_w=166, cell_h=42,
    indicator_px=15, arrow_px=14, row_lines=1.65,
    nav_width=166, min_window_w=505, min_window_h=380,
)

# La barra lateral es más ancha que antes en las tres densidades: cada
# sección lleva su icono delante del nombre.
COMPACT = Metrics(
    page_margin=8, section_gap=6, card_pad_h=10, card_pad_v=8, card_gap=4,
    grid_vspace=2, grid_hspace=11, base_pt=9, small_pt=8, mono_pt=8,
    headline_px=18, tile_value_pt=15, hero_pt=23, chart_height=22, cell_w=132, cell_h=34,
    indicator_px=15, arrow_px=14, row_lines=1.5,
    nav_width=140, min_window_w=410, min_window_h=330,
)

METRICS: Metrics = NORMAL

# El relleno de la lista de secciones. Lo usan la hoja de estilos y quien
# mide el ancho de la barra lateral: escrito en los dos sitios, se separan.
NAV_PADDING = 4
# The sidebar's rows: their corners, and the gap that keeps them apart.
NAV_RADIUS = 8
NAV_ROW_GAP = 1
# A page tab's room at each side of its name (`QPushButton#Tab`).
TAB_PAD_X = 12


# A list's and a number box's room at each side of their text. Not every Qt
# carries the style sheet's padding into a number box's text field
# (`settings.NumberBox` makes up what's missing).
CONTROL_PAD_X = 8
# Lo que el árbol de sensores deja a cada lado del texto de una celda. Vive
# aquí y no dentro de la hoja de estilos porque hay que contarlo al medir si
# una cifra cabe: escrito en los dos sitios, subirlo en uno dejó los relojes
# de núcleo como «4374.4 …» hasta que alguien arrastraba la columna.
RELLENO_DE_CELDA = 10
# What Fusion adds inside a cell, on each side of its text, beyond the style
# sheet's padding (`PM_FocusFrameHMargin` + 1). A header has none: without it
# the figures ended 3 px short of their titles.
ITEM_TEXT_MARGIN = 3

DENSITIES: dict[str, Metrics] = {
    "spacious": SPACIOUS,
    "normal": NORMAL,
    "compact": COMPACT,
}


# How much bigger the letter is than each density's own sizes. Each step is
# one point of the text at least.
FONT_SCALES: dict[str, float] = {
    "normal": 1.0, "grande": 1.15, "mayor": 1.3, "máximo": 1.5,
}

# «Automático»: the size that suits the window's. How many times a Full HD
# window it is, across and down, whichever is less, so that neither a very
# wide window nor a very tall one counts as big; and from how many each size
# is used. A maximised window on a 1440p monitor, its panel and title bar
# taken off, is 1.25 times; one on a 4K monitor without scaling, 1.9.
AUTOMATIC = "auto"
FULL_HD = (1920, 1080)
AUTOMATIC_FROM = ((1.6, "máximo"), (1.2, "mayor"), (0.0, "normal"))
# The size already used is kept until the window is this much smaller than
# where it starts: resized around that point, it would change back and forth.
AUTOMATIC_SLACK = 0.04


def letter_size(choice: str, width: int, height: int, current: str = "") -> str:
    """The key of `FONT_SCALES` for a window of `width` × `height`: the one
    chosen, or with `AUTOMATIC` the one that suits it. `current` is the one
    it has now."""
    if choice in FONT_SCALES:
        return choice
    times = min(width / FULL_HD[0], height / FULL_HD[1])
    for start, name in AUTOMATIC_FROM:
        if times >= start - (AUTOMATIC_SLACK if name == current else 0.0):
            return name
    return "normal"


def _escalar(base: Metrics, factor: float) -> Metrics:
    """Agranda la letra, y con ella lo que tiene que seguirla.

    Los tamaños de texto van al factor entero. Las celdas y los anchos fijos
    también, o el texto grande se saldría de ellos. Los márgenes y separaciones
    crecen a la mitad de ritmo: si se agrandan igual, la pantalla se llena de
    aire justo cuando el usuario está pidiendo que quepa mejor lo que lee.
    """
    if factor == 1.0:
        return base
    entero = lambda valor: max(1, round(valor * factor))
    suave = lambda valor: max(1, round(valor * (1 + (factor - 1) / 2)))
    return dataclasses.replace(
        base,
        base_pt=entero(base.base_pt), small_pt=entero(base.small_pt),
        mono_pt=entero(base.mono_pt), headline_px=entero(base.headline_px),
        tile_value_pt=entero(base.tile_value_pt), hero_pt=entero(base.hero_pt),
        cell_w=entero(base.cell_w), cell_h=entero(base.cell_h),
        nav_width=entero(base.nav_width), chart_height=entero(base.chart_height),
        indicator_px=entero(base.indicator_px), arrow_px=entero(base.arrow_px),
        min_window_w=entero(base.min_window_w), min_window_h=entero(base.min_window_h),
        page_margin=suave(base.page_margin), section_gap=suave(base.section_gap),
        card_pad_h=suave(base.card_pad_h), card_pad_v=suave(base.card_pad_v),
        card_gap=suave(base.card_gap),
        grid_vspace=suave(base.grid_vspace), grid_hspace=suave(base.grid_hspace),
    )


def set_density(name: str, font_scale: str = "") -> Metrics:
    """`font_scale`: a key of `FONT_SCALES`, or `AUTOMATIC` with no window to
    suit, which is the normal one. Without it, the density's own sizes as
    they are written above: the window always says one."""
    global METRICS
    factor = FONT_SCALES.get(font_scale, FONT_SCALES["normal"]) if font_scale else 1.0
    METRICS = _escalar(DENSITIES.get(name, NORMAL), factor)
    return METRICS


# The sizes unless Settings says otherwise, what a larger letter is compared to.
NORMAL_LETTER = _escalar(NORMAL, FONT_SCALES["normal"])


# --------------------------------------------------------------------------
# tipografía
# --------------------------------------------------------------------------


def mono_font(size: int | None = None, bold: bool = False) -> QFont:
    """La monoespaciada de verdad: para una orden que se copia a un terminal.

    Los valores de las fichas y las tablas no van aquí sino en `value_font`.
    """
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    font.setPointSize(size if size is not None else METRICS.mono_pt)
    font.setBold(bold)
    font.setStyleHint(QFont.StyleHint.Monospace)
    return font


def value_font(size: int | None = None, bold: bool = False) -> QFont:
    """La letra de las cifras y los valores: la de la interfaz, con los
    números de ancho fijo.

    Con todos los valores en monoespaciada —también «activado», «PowerColor»
    o «sin límites»— la ventana tenía aire de terminal. Lo que hace falta de
    una monoespaciada es que las columnas de números no bailen al refrescar,
    y eso lo dan las cifras tabulares (`tnum`) de la letra normal.
    """
    font = QFont()
    font.setPointSize(size if size is not None else METRICS.mono_pt)
    # Values a step heavier than their grey labels: the figure is what's read.
    font.setWeight(QFont.Weight.Bold if bold else QFont.Weight.DemiBold)
    return tabular(font)


def tabular(font: QFont) -> QFont:
    """The same letter with every digit as wide as the others (`tnum`)."""
    font = QFont(font)
    # `setFeature` is there since Qt 6.7, and PySide6 names a feature since
    # later: 6.8.0.2, the ARM AppImage's, takes no name. Without either, the
    # digits are the typeface's proportional ones, which in the systems' own
    # are usually of one width already.
    if hasattr(font, "setFeature"):
        try:
            tag = QFont.Tag("tnum")
        except TypeError:
            return font
        font.setFeature(tag, 1)
    return font


def ui_font(size: int | None = None, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont()
    font.setPointSize(size if size is not None else METRICS.base_pt)
    font.setWeight(weight)
    return font


# --------------------------------------------------------------------------
# resolución del tema
# --------------------------------------------------------------------------


def system_prefers_dark(app: QApplication) -> bool:
    return app.palette().color(QPalette.ColorRole.Window).lightness() < 128


def resolve(app: QApplication, choice: str) -> Palette:
    if choice == "dark":
        return DARK
    if choice == "light":
        return LIGHT
    return DARK if system_prefers_dark(app) else LIGHT


# --------------------------------------------------------------------------
# hoja de estilos
# --------------------------------------------------------------------------


def _arrow_icon(color: str, direction: str) -> str:
    """Dibuja una flechita y devuelve su ruta, cacheada por color y sentido.

    Qt deja de pintar la flecha nativa de un desplegable en cuanto se le
    aplica una hoja de estilos, y no sabe construirla con bordes CSS: hay que
    darle una imagen. Se genera aquí para que siga el color del tema en vez
    de arrastrar un PNG por el repositorio.
    """
    # El triángulo ocupa diez de los dieciséis píxeles: con ocho, el selector
    # de «Refrescar cada» enseñaba dos flechas de tres píxeles. Su forma va
    # en el nombre del archivo, o la caché seguiría sirviendo la anterior.
    size, scale = 16, 2                    # x2 para que no se vea dentado
    half, height = 5.0, 3.2
    cache = icon_cache()
    target = cache / f"arrow-{color.lstrip('#')}-{direction}-{half:g}x{height:g}.png"
    if target.exists():
        return target.as_posix()

    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))

    half, mid, height = half * scale, size * scale / 2, height * scale
    if direction == "right":
        points = [QPointF(mid - height, mid - half), QPointF(mid - height, mid + half),
                  QPointF(mid + height, mid)]
    else:
        tip_y = mid + height if direction == "down" else mid - height
        base_y = mid - height if direction == "down" else mid + height
        points = [QPointF(mid - half, base_y), QPointF(mid + half, base_y),
                  QPointF(mid, tip_y)]
    painter.drawPolygon(QPolygonF(points))
    painter.end()

    cache.mkdir(parents=True, exist_ok=True)
    pixmap.save(target.as_posix(), "PNG")
    return target.as_posix()


def _check_icon(color: str) -> str:
    """Draw a tick for a checked box and return its path, cached by colour.

    With the sheet, a checked box was only filled with the accent: nothing
    in it said it was ticked. As the arrows, made here to follow the theme.
    """
    size, scale = 15, 4
    cache = icon_cache()
    target = cache / f"check-{color.lstrip('#')}-{size}.png"
    if target.exists():
        return target.as_posix()

    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 2.0 * scale)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    tick = QPainterPath(QPointF(3.6 * scale, 7.8 * scale))
    tick.lineTo(QPointF(6.4 * scale, 10.6 * scale))
    tick.lineTo(QPointF(11.6 * scale, 4.6 * scale))
    painter.drawPath(tick)
    painter.end()

    cache.mkdir(parents=True, exist_ok=True)
    pixmap.save(target.as_posix(), "PNG")
    return target.as_posix()


def stylesheet(p: Palette, m: Metrics | None = None) -> str:
    m = m or METRICS
    try:
        arrow_down = _arrow_icon(p.muted, "down")
        arrow_up = _arrow_icon(p.muted, "up")
        arrow_right = _arrow_icon(p.muted, "right")
        arrow_down_hot = _arrow_icon(p.accent, "down")
        # In the colour a primary button writes on the accent.
        check = _check_icon(p.bg)
        arrows = f"""
    QCheckBox::indicator:checked {{{{ image: url({check}); }}}}
    QComboBox::down-arrow {{{{
        image: url({arrow_down}); width: {m.arrow_px}px; height: {m.arrow_px}px; margin-right: 4px;
    }}}}
    QComboBox::down-arrow:on, QComboBox::down-arrow:hover {{{{
        image: url({arrow_down_hot});
    }}}}
    QDoubleSpinBox::up-arrow, QSpinBox::up-arrow {{{{
        image: url({arrow_up}); width: {m.arrow_px}px; height: {m.arrow_px}px;
    }}}}
    QDoubleSpinBox::down-arrow, QSpinBox::down-arrow {{{{
        image: url({arrow_down}); width: {m.arrow_px}px; height: {m.arrow_px}px;
    }}}}
    QTreeView::branch:has-children:closed {{{{
        image: url({arrow_right}); width: 9px; height: 9px;
    }}}}
    QTreeView::branch:has-children:open {{{{
        image: url({arrow_down}); width: 9px; height: 9px;
    }}}}
""".format()
    except Exception:                       # sin QGuiApplication todavía
        arrows = ""
    # El rojo de peligro, apenas insinuado en el fondo al pasar el ratón y un
    # poco más al pulsar. Sale del propio color y no de la paleta para que no
    # haya que declarar un lavado por cada tema.
    crit_wash = con_alfa(p.crit, 0.13)
    crit_press = con_alfa(p.crit, 0.22)

    card_radius = max(8, m.card_pad_v)

    return f"""
    QMainWindow, QWidget#Root {{ background: {p.bg}; }}
    QWidget {{ color: {p.ink}; }}

    /* Prototype A: a page is sections, a title and a rule, not boxes; the
       live figures without a box. Only Home's summary keeps its cards. */
    QFrame#Card {{
        background: transparent;
        border: none;
        border-radius: 0;
    }}
    QFrame#Card[keepcard="true"] {{
        background: {p.surface};
        border: 1px solid {p.line_soft};
        border-radius: {card_radius}px;
    }}
    QFrame#SectionRule {{ background: {con_alfa(p.ink, 0.16)}; border: none; }}
    QFrame#Card[keepcard="true"] QFrame#SectionRule {{ background: transparent; }}
    QFrame#WelcomePanel {{ background: {p.surface}; border: none; }}
    QFrame#CardFlat {{
        background: {p.surface_alt};
        border: none;
        border-radius: {max(6, m.card_pad_v - 3)}px;
    }}

    /* El título de una tarjeta nombra, no manda: pequeño, tenue y en
       minúscula. En mayúsculas espaciadas y a peso 700 competía con el
       titular de la página y con las cifras. */
    QLabel#CardTitle {{
        color: {p.ink};
        font-size: {m.small_pt + 5}px;
        font-weight: 650;
        padding-bottom: 2px;
    }}
    QFrame#Card[keepcard="true"] QLabel#CardTitle {{
        color: {p.ink};
        font-size: {m.small_pt + 4}px;
        font-weight: 600;
        padding-bottom: 3px;
    }}
    /* La cabecera de una columna no es el título de una tarjeta: nombra un
       dato de la fila de abajo y tiene que quedarse por detrás de él. */
    QLabel#ColumnTitle {{
        color: {p.muted};
        font-size: {m.small_pt}pt;
        font-weight: 600;
    }}
    QWidget#TableBody {{ background: transparent; }}
    /* La raya bajo la cabecera de una tabla: una, de lado a lado. */
    QFrame#TableRule {{ background: {p.line}; border: none; }}
    /* Un sí y un no en una tabla. Verde y un rojo suave: que una tarjeta no
       codifique AV1 no es una avería, así que no lleva el rojo de un fallo
       ni el amarillo de un estado del equipo. El símbolo es distinto en cada
       caso; el color solo acompaña. */
    QLabel#FieldName[tone="yes"], QLabel#FieldValue[tone="yes"] {{
        color: {p.ok}; font-weight: 700;
    }}
    QLabel#FieldName[tone="no"], QLabel#FieldValue[tone="no"] {{
        color: {con_alfa(p.crit, 0.78)};
    }}
    QLabel#FieldName  {{ color: {p.muted}; }}
    QLabel#FieldValue {{ color: {p.ink}; }}
    QLabel#FieldValue[resting="true"] {{ color: {p.muted}; }}
    QLabel#Muted      {{ color: {p.muted}; }}
    QLabel#WarnText   {{ color: {p.warn}; }}
    QLabel#Accent     {{ color: {p.accent}; }}
    /* Beside a setting just changed: saved, or not. */
    QLabel#SavedMark  {{ color: {p.ok}; background: transparent; }}
    QLabel#SavedMark[tone="bad"] {{ color: {p.crit}; }}

    /* El «copiado» que aparece un momento junto al valor. Va con el color de
       acento porque confirma una acción del usuario, no un estado del
       equipo, y esos dos no deben confundirse. */
    QLabel#Toast {{
        color: {p.accent};
        background: {p.surface};
        border: 1px solid {p.accent};
        border-radius: 4px;
        padding: 1px 6px;
    }}

    QLabel#Headline {{ color: {p.ink}; font-size: {m.headline_px}px; font-weight: 650; }}
    QLabel#Subhead  {{ color: {p.ink_dim}; font-size: {m.small_pt + 3}px; }}
    /* The heading of a group of cards, such as each core type of a hybrid:
       below the page's headline and above a card's title. */
    QLabel#SectionTitle {{ color: {p.ink}; font-size: {m.headline_px - 5}px; font-weight: 650; }}

    /* Pastillas sin borde: el borde las hacía parecer botones. */
    QLabel#Badge {{
        background: {p.accent_wash};
        color: {p.accent};
        border: none;
        border-radius: 9px;
        padding: 3px 10px;
        font-size: {m.small_pt + 1}px;
        font-weight: 600;
    }}
    QLabel#BadgeQuiet {{
        background: {p.surface_alt};
        color: {p.ink_dim};
        border: none;
        border-radius: 9px;
        padding: 3px 10px;
        font-size: {m.small_pt + 1}px;
    }}
    /* A page header's labels, as text: like the Subhead line above them. */
    QLabel#HeaderText {{
        background: transparent;
        color: {p.ink_dim};
        border: none;
        padding: 0;
        font-size: {m.small_pt + 3}px;
    }}
    /* A bar's legend: its colour square, its name and its figure. */
    QLabel#LegendItem {{
        background: transparent;
        color: {p.ink_dim};
        border: none;
        padding: 0;
        font-size: {m.small_pt + 1}px;
    }}

    QLabel#TileValue {{ color: {p.ink}; font-weight: 650; }}
    /* A temperature by the limits its part declares (`thermal`): amber from
       its max, red from its crit. Last, so it wins over each one's colour. */
    QLabel#TileValue[level="high"], QLabel#FieldValue[level="high"],
    QLabel#FieldName[level="high"], QLabel#Headline[level="high"] {{ color: {p.warn}; }}
    QLabel#TileValue[level="critical"], QLabel#FieldValue[level="critical"],
    QLabel#FieldName[level="critical"], QLabel#Headline[level="critical"] {{ color: {p.crit}; }}
    QLabel#TileUnit  {{ color: {p.muted}; font-size: {m.small_pt + 3}px; }}
    QLabel#TileLabel {{
        color: {p.muted}; font-size: {m.small_pt + 3}px;
        font-weight: 500;
    }}

    QFrame#Notice {{
        background: {p.surface};
        border: 1px solid {p.line_soft};
        border-left: 3px solid {p.warn};
        border-radius: 8px;
        /* Square on the strip's side: a 3 px border turning a rounded corner
           into a 1 px one drew a stepped hook. */
        border-top-left-radius: 0;
        border-bottom-left-radius: 0;
    }}
    /* Lo que el usuario puede arreglar va en azul; lo que es un hecho del
       hardware, en gris; un fallo, en rojo. Con el mismo color, «esta gráfica
       no trae sensor de temperatura» se lee como una avería permanente. Y no
       en ámbar: el ámbar es la marca y el acento, y un aviso del color de un
       botón no avisa. El amarillo queda para un estado del equipo: un disco
       que avisa de algo, una lectura cerca de su límite. */
    QFrame#Notice[tone="action"] {{ border-left-color: {p.info}; }}
    QFrame#Notice[tone="idle"] {{ border-left-color: {p.muted}; }}
    QFrame#Notice[tone="bad"]  {{ border-left-color: {p.crit}; }}
    QLabel#NoticeTitle {{ color: {p.ink}; font-weight: 600; }}
    /* A notice's one line, what is happening: in the text's colour, not
       bold, as it sits beside its button and is the only thing in sight. */
    QLabel#NoticeLine  {{ color: {p.ink}; }}
    QLabel#NoticeBody  {{ color: {p.ink_dim}; }}
    QLabel#NoticeHint  {{ color: {p.muted}; font-size: {m.small_pt + 2}px; }}

    /* El aviso de la barra de estado. Va en azul por lo mismo que la banda
       de un Notice: es de lo que el usuario puede arreglar. Y con el subrayado
       puesto, que en una barra llena de texto apagado nada dice que se pueda
       pulsar salvo que se note. The same for a permissions link inside a
       page's text (LinkAction). */
    QPushButton#StatusAction, QPushButton#LinkAction {{
        background: transparent;
        border: none;
        padding: 0 6px;
        color: {p.info};
        text-decoration: underline;
        /* Al tamaño del texto normal y no al de la letra pequeña del resto de
           la barra: es lo único de ahí que se puede pulsar, y con `small_pt`
           se quedaba en diez píxeles, que en un 27 pulgadas a 1440p se lee
           con esfuerzo. Sube y baja con la escala que el usuario elija, como
           todo lo demás. */
        font-size: {m.base_pt}px;
        font-weight: 600;
    }}
    QPushButton#StatusAction:hover, QPushButton#LinkAction:hover {{ color: {p.ink}; }}

    QFrame#Divider {{ background: {p.line_soft}; max-height: 1px; border: none; }}

    QListWidget#Nav {{
        background: transparent; border: none; outline: none;
        padding: {NAV_PADDING}px {NAV_PADDING}px;
    }}
    QListWidget#Nav::item {{
        color: {p.ink_dim};
        padding: {max(5, m.card_pad_v - 6)}px 9px;
        border-radius: {NAV_RADIUS}px;
        margin-bottom: {NAV_ROW_GAP}px;
    }}
    /* The open section, on a pill in the accent's wash with its icon in
       amber: in a list of thirteen it's found without reading. The list
       paints the pill itself (`app.NavList`), so that it can slide. */
    QListWidget#Nav::item:selected {{
        background: transparent;
        color: {p.ink};
        border: none;
        font-weight: 600;
    }}
    QListWidget#Nav::item:hover:!selected {{ background: {p.surface_alt}; color: {p.ink_dim}; }}
    /* The button that folds the bar: its icon alone, on the rows' soft
       background when the pointer is on it. */
    QToolButton#NavToggle {{
        background: transparent; border: none; border-radius: {NAV_RADIUS}px; padding: 4px;
    }}
    QToolButton#NavToggle:hover {{ background: {p.surface_alt}; }}
    /* The sidebar's foot: «Comunidad», and the report's notice folded. */
    QToolButton#NavFoot {{
        background: transparent; border: none; border-radius: {NAV_RADIUS}px;
        padding: 3px 6px; color: {p.muted};
    }}
    QToolButton#NavFoot:hover {{ background: {p.surface_alt}; color: {p.ink_dim}; }}
    /* Small, and said here: Qt gives a tool button the application's letter
       over the one set on it. Its text starts where the coffee's icon does. */
    QToolButton#NavFoot[version="true"] {{
        font-size: {max(7, m.small_pt - 2)}pt; padding: 2px 6px 2px 4px;
    }}
    QFrame#NavNotice {{ border: 1px solid {p.line}; border-radius: {NAV_RADIUS}px; }}
    QFrame#NavNotice:hover {{ border-color: {p.accent}; }}
    QLabel#NavNoticeText {{ color: {p.ink_dim}; }}
    QLabel#NavNoticeTitle {{ color: {p.ink}; }}
    /* A row's «⋯»: its actions, without the menu's arrow. */
    QToolButton#RowMenu {{
        background: transparent; border: none; border-radius: {NAV_RADIUS}px;
        padding: 0px 8px; color: {p.muted};
    }}
    QToolButton#RowMenu:hover {{ background: {p.surface_alt}; color: {p.ink}; }}
    QToolButton#RowMenu::menu-indicator {{ image: none; width: 0px; }}
    QListWidget#Nav::item:disabled {{ color: {p.disabled}; }}

    /* A table's row picked (a drive in Storage): in the page's ink, and in
       bold (`Table._mark_picked`). In the accent it read as a link, or as a
       warning. */
    QLabel#FieldValue[picked="true"], QLabel#FieldName[picked="true"] {{ color: {p.ink}; }}

    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 9px; margin: 2px; }}
    QProgressBar {{ background: {p.track}; border: none; border-radius: 3px; }}
    QProgressBar::chunk {{ background: {p.accent}; border-radius: 3px; }}
    QScrollBar::handle:vertical {{ background: {p.line}; border-radius: 4px; min-height: 28px; }}
    QScrollBar::handle:vertical:hover {{ background: {p.muted}; }}
    /* Nothing to scroll: its room is kept, and nothing is drawn in it
       (`ScrollPage`). */
    QScrollBar::handle:vertical:disabled {{ background: transparent; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

    /* --- controles de la página de ajustes --- */

    /* El borde de un control en reposo es `muted` y no `line`: es lo único
       que dice dónde acaba, porque su relleno apenas se separa de la tarjeta
       (1.1:1). Con `line` el contorno quedaba en 1.2:1 en oscuro y no se
       veía; `muted` da 5.4:1 en oscuro y 5.0:1 en claro, por encima del 3:1
       que pide un control (WCAG 1.4.11). Al pasar el ratón sube a `ink_dim`. */
    /* Every control at the program's size. Without one they took the
       desktop's, a point or two under the text around them. */
    QComboBox, QComboBox QAbstractItemView, QAbstractButton, QLineEdit,
    QDoubleSpinBox, QSpinBox {{ font-size: {m.base_pt}pt; }}
    QComboBox, QDoubleSpinBox, QSpinBox {{
        background: {p.surface_alt};
        color: {p.ink};
        border: 1px solid {p.muted};
        border-radius: 5px;
        padding: 4px {CONTROL_PAD_X}px;
        min-height: 20px;
    }}
    QComboBox:hover, QDoubleSpinBox:hover, QSpinBox:hover {{ border-color: {p.ink_dim}; }}
    QComboBox:focus, QDoubleSpinBox:focus, QSpinBox:focus {{ border-color: {p.accent}; }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox QAbstractItemView {{
        background: {p.surface};
        color: {p.ink};
        border: 1px solid {p.line};
        selection-background-color: {p.accent_wash};
        selection-color: {p.accent};
        outline: none;
        padding: 3px;
    }}
    QDoubleSpinBox::up-button, QSpinBox::up-button,
    QDoubleSpinBox::down-button, QSpinBox::down-button {{
        background: transparent; border: none; width: 20px;
    }}

    QCheckBox {{ color: {p.ink}; spacing: 8px; }}
    QCheckBox::indicator {{
        width: {m.indicator_px}px; height: {m.indicator_px}px;
        border: 1px solid {p.muted};
        border-radius: 4px;
        background: {p.surface_alt};
    }}
    QCheckBox::indicator:hover {{ border-color: {p.ink_dim}; }}
    QCheckBox::indicator:checked {{ background: {p.accent}; border-color: {p.accent}; }}

    QRadioButton {{ color: {p.ink}; spacing: 8px; }}
    QRadioButton::indicator {{
        width: {m.indicator_px}px; height: {m.indicator_px}px;
        border: 1px solid {p.muted};
        border-radius: {m.indicator_px // 2 + 1}px;
        background: {p.surface_alt};
    }}
    QRadioButton::indicator:hover {{ border-color: {p.ink_dim}; }}
    QRadioButton::indicator:checked {{
        border-color: {p.accent};
        background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
            stop:0 {p.accent}, stop:0.55 {p.accent},
            stop:0.65 {p.surface_alt}, stop:1 {p.surface_alt});
    }}

    QPushButton {{
        background: {p.surface_alt};
        color: {p.ink_dim};
        border: 1px solid {p.muted};
        border-radius: 8px;
        padding: 5px 13px;
    }}
    /* Para lo que interrumpe o descarta: se tiene que distinguir del botón
       que empieza algo, sin gritar más que el contenido. */
    QPushButton#Danger {{
        color: {p.crit};
        border-color: {p.crit};
    }}
    /* Estos dos hover van escritos aparte y no les vale el de abajo. Un
       selector con id gana a uno con pseudo-clase, así que `QPushButton#Danger`
       le ganaba el color y el borde a `QPushButton:hover` y estos botones se
       quedaban sin reaccionar al ratón. El único hover que tenían ponía el
       fondo que ya tenían puesto, o sea, nada. */
    QPushButton#Danger:hover {{
        background: {crit_wash};
        color: {p.crit};
        border-color: {p.crit};
    }}
    QPushButton#Danger:pressed {{ background: {crit_press}; }}
    /* La acción a la que lleva un aviso: la única rellena con el acento,
       para que sea lo primero que se vea al lado de los botones que solo lo
       apartan. Es el único sitio, con la sección abierta y las curvas, donde
       el ámbar ocupa superficie. */
    QPushButton#Primary {{
        background: {p.accent};
        color: {p.bg};
        border: 1px solid {p.accent};
        font-weight: 600;
    }}
    QPushButton#Primary:hover {{
        background: {p.accent_soft};
        color: {p.bg};
        border-color: {p.accent_soft};
    }}
    QPushButton#Primary:disabled {{
        background: {p.surface_alt}; color: {p.disabled}; border-color: {p.line};
    }}
    /* Un botón que es solo su texto: para apartar un aviso sin que el gesto
       pese lo mismo que atenderlo. */
    QPushButton#TextButton {{
        background: transparent;
        border: none;
        padding: 5px 8px;
        color: {p.muted};
    }}
    QPushButton#TextButton:hover {{ color: {p.ink}; text-decoration: underline; }}
    /* A button beside a line of text (a notice's): no taller than the line,
       not to outshine what it acts on. */
    QPushButton[small="true"], QPushButton#Primary[small="true"],
    QPushButton#GhostButton[small="true"] {{
        padding: 1px 9px;
        border-radius: 6px;
    }}
    QPushButton#TextButton[small="true"] {{ padding: 1px 6px; }}
    /* A fold's title starts where the text above and below it does, and so
       does a link on a line of its own. */
    QPushButton#TextButton[fold="true"], QPushButton#TextButton[flush="true"] {{
        padding: 5px 8px 5px 0; text-align: left;
    }}
    /* A tab of a page (Performance's tests): its name. The accent's line
       under the open one is painted by its row (`benchmarks.TabStrip`), so
       that it can slide. Not Qt's tab bar, whose frame doesn't match the
       cards. */
    QPushButton#Tab {{
        background: transparent;
        border: none;
        border-bottom: 2px solid transparent;
        border-radius: 0;
        padding: 6px {TAB_PAD_X}px;
        color: {p.muted};
    }}
    QPushButton#Tab:hover {{ color: {p.ink}; }}
    QPushButton#Tab:checked {{
        background: transparent;
        color: {p.ink};
        border-bottom: 2px solid transparent;
        font-weight: 600;
    }}
    /* A choice among a few, as pills (the stretches of the big history
       view): the one chosen with the accent's wash, so it reads at a glance
       which is on. The look of the Rendimiento and Estabilidad mock-ups,
       compact: the letter of the title beside them, and little height. */
    QPushButton#Pill {{
        background: {p.surface};
        border: 1px solid {p.line};
        border-radius: 9px;
        padding: 0 9px;
        font-size: {m.small_pt + 4}px;
        color: {p.ink_dim};
    }}
    QPushButton#Pill:hover {{ border-color: {p.accent}; color: {p.accent}; }}
    QPushButton#Pill:checked {{
        background: {p.accent_wash};
        border-color: {p.accent};
        color: {p.accent};
        font-weight: 600;
    }}
    /* Para lo que acompaña a la acción principal sin competir con ella: el
       de al lado es el que la gente ha venido a pulsar. */
    QPushButton#GhostButton {{
        color: {p.muted};
        border-color: {p.muted};
    }}
    QPushButton#GhostButton:hover {{
        border-color: {p.accent};
        color: {p.accent};
    }}
    QPushButton#GhostButton:pressed {{ background: {p.accent_wash}; }}
    QPushButton:hover {{ border-color: {p.accent}; color: {p.accent}; }}
    QPushButton:pressed {{ background: {p.accent_wash}; }}
    /* A sheet colour overrides the palette's disabled one, so without this a
       button that can't be pressed looks like one that can. After the hover:
       of two rules that weigh the same, the later wins. */
    QPushButton:disabled, QPushButton#Danger:disabled, QPushButton#GhostButton:disabled {{
        background: {p.surface_alt}; color: {p.disabled}; border-color: {p.line};
    }}
    /* Los de una fila de una tabla (Renombrar y Borrar en Rendimiento): del
       alto del texto de la fila, no del de un botón suelto. */
    QPushButton[compacto="true"] {{
        padding: 1px 8px;
        border-radius: 6px;
    }}
    /* El que se queda pulsado (MB/s o Mb/s en Red): el elegido, con el
       acento, para que se vea cuál está puesto sin tener que pulsar. */
    QPushButton:checked {{
        background: {p.accent_wash};
        border-color: {p.accent};
        color: {p.accent};
        font-weight: 600;
    }}
    /* «Curvas» in a window with no room for them: chosen, and not to press. */
    QPushButton:checked:disabled {{
        background: {p.surface_alt}; color: {p.disabled}; border-color: {p.line};
    }}

    /* --- árbol de sensores --- */

    QTreeWidget {{
        background: {p.surface};
        alternate-background-color: {p.surface_alt};
        border: 1px solid {p.line_soft};
        border-radius: 8px;
        outline: none;
        padding: 2px;
    }}
    /* Sin `color` a propósito. Una hoja de estilos que lo declara aquí pisa
       el que cada celda pide por su cuenta, y con él puesto no se veían ni el
       rojo de un sensor pasado de vueltas ni el ámbar del que se está
       acercando: el árbol salía entero del mismo gris. El color base lo pone
       el propio árbol al montar cada fila. */
    /* El árbol de dispositivos USB va siempre abierto: sin flechas. */
    QTreeWidget#DeviceTree::branch {{ image: none; border-image: none; }}
    QTreeWidget::item {{
        padding: {max(3, m.grid_vspace)}px {RELLENO_DE_CELDA}px;
        border: none;
        border-radius: 5px;
    }}
    QTreeWidget::item:selected {{ background: {p.accent_wash}; color: {p.accent}; }}
    QTreeWidget::item:hover {{ background: {p.surface_alt}; }}
    QHeaderView::section {{
        background: {p.surface_alt};
        color: {p.muted};
        border: none;
        border-bottom: 1px solid {p.line};
        /* El horizontal es generoso a propósito: las columnas de cifras van
           alineadas a la derecha, así que el texto termina siempre pegado al
           borde donde el propio widget dibuja la marca de arrastre. Ensanchar
           la columna no lo arregla —ese hueco cae por la izquierda—, y solo el
           relleno mete aire donde hace falta. */
        padding: 7px {RELLENO_DE_CELDA}px;
        font-size: {m.small_pt + 1}px;
        font-weight: 600;
    }}
    QHeaderView::section:first {{ padding-left: 8px; }}
    /* Sensores: its header in the text's size, and the rows paint their own
       hover across the whole row (`SensorTree.drawRow`). */
    QTreeWidget#SensorTree::item:hover {{ background: transparent; }}
    QTreeWidget#SensorTree QHeaderView {{ background: {p.surface}; border: none; }}
    QTreeWidget#SensorTree QHeaderView::section {{
        background: {p.surface};
        color: {p.ink_dim};
        border: none;
        border-bottom: 1px solid {p.line};
        padding: {m.grid_vspace * 2}px {RELLENO_DE_CELDA}px;
        /* A figure's title ends where its figures do; on the left, «Último
           minuto» stays where its curve starts. */
        padding-right: {RELLENO_DE_CELDA + ITEM_TEXT_MARGIN}px;
        font-size: {m.base_pt}pt;
        font-weight: 500;
    }}
    /* El árbol de Dispositivos va entre tablas, y su cabecera tiene que ser
       como la de ellas (`QLabel#ColumnTitle`): sin fondo, pequeña y con la
       raya debajo. La del árbol de sensores sí lleva fondo: es una lista
       que se ordena y se redimensiona. */
    QTreeWidget#DeviceTree {{
        background: transparent;
        border: none;
        padding: 0;
    }}
    QTreeWidget#DeviceTree QHeaderView {{ background: transparent; border: none; }}
    QTreeWidget#DeviceTree QHeaderView::section {{
        background: transparent;
        color: {p.muted};
        border: none;
        border-bottom: 1px solid {p.line};
        padding: 0 {RELLENO_DE_CELDA}px 3px {RELLENO_DE_CELDA}px;
        font-size: {m.small_pt}pt;
        font-weight: 600;
    }}
    QTreeWidget#DeviceTree::item:hover {{ background: transparent; }}

    QToolTip {{
        background: {p.surface}; color: {p.ink};
        border: 1px solid {p.line}; padding: 4px 6px;
    }}
    """ + arrows


# --------------------------------------------------------------------------
# aplicación del tema
# --------------------------------------------------------------------------


def qt_palette(p: Palette) -> QPalette:
    """Traduce los tokens a la QPalette que usa Qt para dibujar por su cuenta.

    Hace falta porque hay cosas que Qt no dibuja desde la hoja de estilos: las
    flechas de los desplegables, el cursor de texto, el color de selección.
    Intentar hacerlas con bordes CSS produce cuadrados, no triángulos.
    """
    role = QPalette.ColorRole
    group = QPalette.ColorGroup
    palette = QPalette()

    pairs = {
        role.Window: p.bg,
        role.WindowText: p.ink,
        role.Base: p.surface,
        role.AlternateBase: p.surface_alt,
        role.Text: p.ink,
        role.Button: p.surface_alt,
        role.ButtonText: p.ink,
        role.BrightText: p.accent,
        role.Highlight: p.accent,
        role.HighlightedText: p.surface,
        role.ToolTipBase: p.surface,
        role.ToolTipText: p.ink,
        role.PlaceholderText: p.muted,
        # A document's links («What's new», the notices): Qt's own dark blue
        # was hardly readable on the dark theme.
        role.Link: p.info,
        role.LinkVisited: p.info,
        role.Light: p.line_soft,
        role.Mid: p.line,
        role.Dark: p.muted,
        role.Shadow: p.line,
    }
    for key, value in pairs.items():
        palette.setColor(key, QColor(value))

    for key in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(group.Disabled, key, QColor(p.disabled))

    return palette


# --------------------------------------------------------------------------
# iconos de los sensores
# --------------------------------------------------------------------------

# Cada magnitud con su color y su silueta. A 12 píxeles el color hace la mitad
# del trabajo y la forma la otra mitad; es lo que permite recorrer una lista
# de cuarenta sensores sin leer una sola etiqueta.
SENSOR_COLORS: dict[str, str] = {
    "temperature": "crit",
    "voltage": "warn",
    "fan": "info",
    "power": "accent",
    "current": "warn",
    "energy": "accent",
    "clock": "info",
    "usage": "ok",
    "other": "muted",
    # Not a reading: the mark of the sensors pinned on top.
    "pin": "accent",
}


def sensor_icon(kind: str, palette: Palette):
    """Devuelve la ruta de un icono de 16 px para una magnitud."""
    color = getattr(palette, SENSOR_COLORS.get(kind, "muted"))
    cache = icon_cache()
    target = cache / f"sensor-{kind}-{color.lstrip('#')}.png"
    if target.exists():
        return target.as_posix()

    size, scale = 16, 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    _draw_sensor_glyph(painter, kind, QColor(color), size * scale)
    painter.end()

    cache.mkdir(parents=True, exist_ok=True)
    pixmap.save(target.as_posix(), "PNG")
    return target.as_posix()


def _draw_sensor_glyph(painter: QPainter, kind: str, color: QColor, box: float) -> None:
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QPen

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    unit = box / 16.0                       # trabajar en una rejilla de 16

    if kind == "temperature":
        painter.drawRoundedRect(QRectF(6.5 * unit, 2 * unit, 3 * unit, 8 * unit),
                                1.5 * unit, 1.5 * unit)
        painter.drawEllipse(QRectF(4.5 * unit, 8.5 * unit, 7 * unit, 7 * unit))
    elif kind in ("voltage", "current"):
        painter.drawPolygon(QPolygonF([
            QPointF(9.5 * unit, 1.5 * unit), QPointF(4 * unit, 9 * unit),
            QPointF(7.5 * unit, 9 * unit), QPointF(6.5 * unit, 14.5 * unit),
            QPointF(12 * unit, 7 * unit), QPointF(8.5 * unit, 7 * unit),
        ]))
    elif kind == "fan":
        painter.drawEllipse(QRectF(6.5 * unit, 6.5 * unit, 3 * unit, 3 * unit))
        for angle in (0, 90, 180, 270):
            painter.save()
            painter.translate(box / 2, box / 2)
            painter.rotate(angle)
            painter.drawPolygon(QPolygonF([
                QPointF(0, -1.6 * unit), QPointF(6.5 * unit, -5 * unit),
                QPointF(6.5 * unit, -0.4 * unit),
            ]))
            painter.restore()
    elif kind in ("power", "energy"):
        # El símbolo IEC de encendido: arco abierto arriba y un trazo vertical.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(color, 2 * unit, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(QRectF(3 * unit, 3 * unit, 10 * unit, 10 * unit), 70 * 16, 340 * 16)
        painter.drawLine(QPointF(8 * unit, 1.5 * unit), QPointF(8 * unit, 7 * unit))
    elif kind == "clock":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(color, 1.6 * unit))
        painter.drawEllipse(QRectF(2.5 * unit, 2.5 * unit, 11 * unit, 11 * unit))
        painter.setPen(QPen(color, 1.6 * unit, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(8 * unit, 8 * unit), QPointF(8 * unit, 4.5 * unit))
        painter.drawLine(QPointF(8 * unit, 8 * unit), QPointF(11 * unit, 9.5 * unit))
    elif kind == "usage":
        for index, height in enumerate((5, 9, 13)):
            painter.drawRoundedRect(
                QRectF((3 + index * 4) * unit, (15 - height) * unit, 2.6 * unit, height * unit),
                1.0 * unit, 1.0 * unit,
            )
    elif kind == "pin":
        painter.drawEllipse(QRectF(4.5 * unit, 1.5 * unit, 7 * unit, 7 * unit))
        painter.setPen(QPen(color, 1.8 * unit, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(8 * unit, 8 * unit), QPointF(8 * unit, 14.5 * unit))
    else:
        painter.drawEllipse(QRectF(5 * unit, 5 * unit, 6 * unit, 6 * unit))


# Each accent: the colour; its hover, lighter on dark and darker on light,
# where a lighter one would lose the text on it; and a wash for the badges
# and the open section. By hand, not derived: the same hue needs other
# values on each background. Each reads at 4.5:1 (tests/test_accent.py).
ACCENTS: dict[str, dict[str, tuple[str, str, str]]] = {
    "amber":  {"dark": ("#F2994A", "#F7B77D", "#2B2017"),
               "light": ("#B04E0C", "#96420A", "#FBEBDD")},
    "blue":   {"dark": ("#5AA9E6", "#85C3F0", "#12212E"),
               "light": ("#1D6EB6", "#185C98", "#E3EEF8")},
    "green":  {"dark": ("#5FBF8B", "#8AD4AC", "#10241A"),
               "light": ("#1F7A4D", "#1A6640", "#E2F2E9")},
    # Not red: red is what a fault is painted in (`crit`), and beside it the
    # accent read as one.
    "raspberry": {"dark": ("#EE6FA8", "#F393BE", "#2E1622"),
                  "light": ("#A8235F", "#8E1D50", "#FBE4EE")},
    "purple": {"dark": ("#A98BE0", "#C0A9EC", "#201A2E"),
               "light": ("#6A45B0", "#5A3A96", "#EDE7F8")},
}
ACCENT_DEFAULT = "amber"
# What would read as the accent beside it: what is actionable and the
# padlocks go in blue, and a chart's second series in purple.
ACCENT_CLASHES: dict[str, dict[str, dict[str, str]]] = {
    "blue": {"dark": {"info": "#B49CFF"}, "light": {"info": "#6A47C8"}},
    "purple": {"dark": {"series_b": "#5AA9E6"}, "light": {"series_b": "#1D6EB6"}},
}
# The dark veil behind a dialog in a capture.
VEIL = QColor(0, 0, 0, 90)
# Over the processor test's picture, whatever the theme: the scene is dark,
# and a light veil washed it out. The words over it are light on a dark
# plate for the same reason.
PICTURE_SCRIM = QColor(0, 0, 0, 150)
PICTURE_PLATE = QColor(0, 0, 0, 165)
PICTURE_WORDS = QColor(242, 242, 242)
# Around the picture in its large view, in either theme: what frames a
# picture to be watched is black.
PICTURE_BACKDROP = QColor(0, 0, 0)


def tinted(base: Palette, accent: str) -> Palette:
    """`base` with the accent picked, and what clashes with it moved."""
    side = "dark" if base.bg == DARK.bg else "light"
    tones = ACCENTS.get(accent) or ACCENTS[ACCENT_DEFAULT]
    strong, hover, wash = tones[side]
    clashes = ACCENT_CLASHES.get(accent, {}).get(side, {})
    return dataclasses.replace(base, accent=strong, accent_soft=hover, accent_wash=wash,
                               **clashes)


def palette_for(app: QApplication, choice: str, accent: str = ACCENT_DEFAULT) -> Palette:
    """The theme resolved and in its accent: the only place a palette comes
    from. The window, the style sheet and what is painted by hand all take
    it from here, so a saved accent can't reach some and not others."""
    return tinted(resolve(app, choice), accent)


def _base_style_name(app: QApplication) -> str:
    """The name of the style under the application's: with a style sheet in
    place, `style()` is Qt's QStyleSheetStyle, nameless, and the real one is
    its child (qapplication.cpp sets it so)."""
    style = app.style()
    if not style.name():
        base = next((child for child in style.children() if isinstance(child, QStyle)), None)
        if base is not None:
            return base.name().lower()
    return style.name().lower()


@contextlib.contextmanager
def no_collection(app: QApplication):
    """Around what has Qt go through every widget alive (a style, a palette,
    a style sheet, a font): Python's collector doesn't pass meanwhile.

    A widget nobody holds but a cycle is still alive in Qt. Measuring it
    calls our own size hints, and the collector passing inside one deleted
    the widget under Qt's feet, which took the process down. What was let go
    of is collected before, so that it isn't there to be measured now nor in
    the layouts this leaves for the next turn of the event loop.
    """
    on = gc.isenabled()
    if app.topLevelWidgets():
        gc.collect()
    gc.disable()
    try:
        yield
    finally:
        if on:
            gc.enable()


def apply(app: QApplication, choice: str, density: str,
          font_scale: str = "", accent: str = ACCENT_DEFAULT) -> Palette:
    """Deja la aplicación entera con el tema pedido y devuelve la paleta.

    El estilo Fusion se fija a propósito: es el único que se comporta igual en
    todos los escritorios, y como aquí se pinta casi todo con la hoja de
    estilos, la integración nativa aporta menos que la previsibilidad.
    """
    set_density(density, font_scale)
    palette = palette_for(app, choice, accent)
    with no_collection(app):
        # Only when it isn't already: setting a style, even the same, creates
        # a new one and repolishes every widget alive, which a change of theme
        # doesn't need (the palette and the style sheet carry it).
        if _base_style_name(app) != "fusion":
            app.setStyle("Fusion")
        app.setPalette(qt_palette(palette))
        app.setStyleSheet(stylesheet(palette))
    return palette
