"""Ventana principal.

La navegación es una lista lateral en vez de pestañas superiores: caben más
secciones, se leen mejor los nombres largos y deja sitio para marcar cuáles
están disponibles. Las que aún no existen se ven en gris, para que se sepa
qué falta en lugar de fingir que la aplicación está completa.

Cambiar de tema o de densidad reconstruye la interfaz en vez de repintarla
pieza a pieza. Es una operación de milisegundos, ocurre solo cuando el
usuario toca un ajuste, y evita tener que propagar la paleta a mano por doce
clases, que es justo donde se cuelan los widgets que se quedan del color
anterior. El hilo de muestreo no se toca, así que no se pierde ni una
lectura ni el histórico de las gráficas.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import gc
import linecache
import math
import os
import pathlib
import subprocess
import sys
import threading
import time
from typing import Optional

# Antes que Qt, y por eso está aquí en medio y no arriba con los demás: en un
# procesador sin x86-64-v2 la línea siguiente es la que se lleva el programa
# por delante, y desde dentro de ella ya no hay forma de explicar nada.
# The log's end is registered before Qt's own cleaning up, to run after it.
from .. import logfile
from .guarda import comprobar as _comprobar_procesador

_comprobar_procesador()

import PySide6
import shiboken6
from PySide6.QtCore import (
    QElapsedTimer,
    QEvent,
    QObject,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
    qVersion,
)
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QIcon, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QSizePolicy,
    QStackedWidget,
    QStatusBar,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import (
    __version__,
    desktop,
    failures,
    heap,
    i18n,
    render,
    report_upload,
    system_env,
    updates,
)
from .. import settings as prefs_module
from ..charts import ChartHistory
from ..i18n import _
from ..model import Snapshot, UpdateCheck
from ..settings import Preferences
from ..tracking import Tracker
from . import icons, qt_translations, theme
from .collecting import CollectingHere
from .labels import Label
from .pages.about import COFFEE_URL, COMMUNITY_URL, AboutPage
from .pages.battery import BatteryPage
from .pages.benchmarks import BenchmarksPage
from .pages.board import BoardPage
from .pages.caches import CachesPage
from .pages.cpu import CpuPage
from .pages.cputest import CpuTestRun
from .pages.devices import DevicesPage
from .pages.disktest import DiskTestRun
from .pages.graphics import GraphicsPage
from .pages.home import HomePage
from .pages.memory import MemoryPage
from .pages.memtest import MemoryTestRun
from .pages.monitor import MonitorPage
from .pages.network import NetworkPage
from .pages.settings import SettingsPage
from .pages.storage import StoragePage
from .pages.system import SystemPage
from .sampler import Sampler
from .theme import ui_font
from .widgets import Button, ElidingComboBox, ElidingLabel, Glide, Sparkline, screen_of

# (etiqueta, ¿implementada?)
# El orden va de arriba abajo por el equipo (procesador, cachés, placa, memoria,
# gráfica) y deja al final las dos secciones que no describen una pieza:
# Sensores, que es el estado de todo a la vez, y Ajustes.
# Dónde guarda cada entrada del menú su nombre en español, que es la clave.
ROL_SECCION = int(Qt.ItemDataRole.UserRole) + 1

SECTIONS = (
    ("nav.home", True),
    ("nav.cpu", True),
    ("nav.caches", True),
    ("nav.board", True),
    ("nav.memory", True),
    ("nav.graphics", True),
    ("nav.storage", True),
    ("nav.network", True),
    ("nav.devices", True),
    ("nav.battery", True),
    ("nav.system", True),
    ("nav.benchmark", True),
    ("nav.sensors", True),
    ("nav.settings", True),
    ("nav.about", True),
)

# Below this width, with the letter at the density's own size, the sidebar is
# more in the way than of help (`MainWindow.nav_hides_below`).
NAV_HIDE_BELOW = 620

# On automatic, the letter changes once the window has kept its size this long.
LETTER_AFTER_MS = 400
# After building the pages anew, the one in sight goes back to where it was.
# Tried each so many ms until it has had the same height this many times in a
# row, and given up after so many.
SCROLL_BACK_MS = 50
SCROLL_SETTLED = 4
SCROLL_BACK_TRIES = 60

# Cada cuánto se mueven las gráficas de líneas con «Movimiento fluido». Una
# curva avanza unos pocos píxeles por segundo, y a treinta fotogramas ya no
# se ve el paso.
LATIDO_GRAFICAS_MS = 33
# Lo más deprisa que se anima una barra, aunque la pantalla dé más. Una barra
# recorre en `Deslizador.DURACION` lo que una curva en todo el intervalo, y a
# treinta por segundo su primer fotograma haría casi la mitad del camino de
# golpe: se vería el salto. Por encima de esto el ojo no lo nota y el
# procesador sí.
FOTOGRAMA_MINIMO_MS = 7
# What glides through the whole interval, at the charts' pace; the bars move
# for a moment after each sample, at the screen's. Sensores' curves don't
# glide (`SensorTree.start_glide`).
GLIDING = (Sparkline,)

# El del icono del tema, si faltara el del paquete. El de la ventana depende
# de cómo se ejecute: ver `desktop.current_launcher`.
DESKTOP_ID = "silux"
BUNDLED_ICON = pathlib.Path(__file__).parent / "assets" / "silux.svg"


class NavDelegate(QStyledItemDelegate):
    """The sidebar's rows: with their names, or folded to their icons.

    Folded, the name is left out of what is painted and measured, not out of
    the item: the sections are still found by their names."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.folded = False
        # A row's height while the window is too low for them all
        # (`NavList.fit_rows`); None for the style's own.
        self.row_cap: Optional[int] = None

    def sizeHint(self, option, index):  # noqa: N802
        size = super().sizeHint(option, index)
        if self.row_cap is not None and size.height() > self.row_cap:
            size.setHeight(self.row_cap)
        return size

    def initStyleOption(self, option: QStyleOptionViewItem, index) -> None:  # noqa: N802
        super().initStyleOption(option, index)
        if self.folded:
            option.text = ""
            option.features &= ~QStyleOptionViewItem.ViewItemFeature.HasDisplay


class NavList(QListWidget):
    """The sidebar's list. It paints the open section's pill under its row,
    so that the pill can slide to the next one (`widgets.Glide`)."""

    resized = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pill = QColor()
        # By rows, Qt counts the hidden ones too (no battery, no «Battery»)
        # and `scrollToItem` stops one short.
        self.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self._shown_row = -1
        self.glide = Glide(self.viewport())
        self.currentRowChanged.connect(self._slide_to)

    def _row_rect(self, row: int) -> Optional[QRectF]:
        item = self.item(row)
        if item is None or item.isHidden():
            return None
        # As the style sheet lays the row out, without the gap below it.
        return QRectF(self.visualItemRect(item)).adjusted(0, 0, 0, -theme.NAV_ROW_GAP)

    def _slide_to(self, row: int) -> None:
        self.glide.go(self._row_rect(self._shown_row), self._row_rect(row))
        self._shown_row = row

    def fit_rows(self) -> None:
        """In a window too low for every section, the rows draw closer, down
        to their icon and text with a little room, instead of the list
        scrolling: with it, what was lower than the window went unseen."""
        delegate = self.itemDelegate()
        if not isinstance(delegate, NavDelegate):
            return
        shown = [self.item(r) for r in range(self.count()) if not self.item(r).isHidden()]
        if not shown:
            return
        cap, delegate.row_cap = delegate.row_cap, None
        natural = self.sizeHintForRow(self.row(shown[0]))
        delegate.row_cap = cap
        room = self.viewport().height() - 2 * theme.NAV_PADDING
        floor = max(self.iconSize().height(), self.fontMetrics().height()) + 2 * theme.NAV_PADDING
        per_row = room // len(shown) - theme.NAV_ROW_GAP
        wanted = None if per_row >= natural else max(floor, per_row)
        if wanted != delegate.row_cap:
            delegate.row_cap = wanted
            self.doItemsLayout()
            self.glide.go(None, self._row_rect(self.currentRow()))

    def closest_height(self) -> int:
        """The viewport's height every shown section needs drawn as close
        as `fit_rows` draws them: below it, the list scrolls."""
        shown = sum(1 for r in range(self.count()) if not self.item(r).isHidden())
        floor = max(self.iconSize().height(), self.fontMetrics().height()) + 2 * theme.NAV_PADDING
        return shown * (floor + theme.NAV_ROW_GAP) + 2 * theme.NAV_PADDING

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.fit_rows()
        self.show_current()
        self.resized.emit()

    def show_current(self) -> None:
        """Lower than its closest rows need, the list scrolls, and Qt keeps
        where it was: the open section could be cut or out of sight."""
        if (current := self.currentItem()) is not None:
            self.scrollToItem(current)

    def paintEvent(self, event) -> None:  # noqa: N802
        rect = self.glide.place(self._row_rect(self.currentRow()))
        if rect is not None and self.pill.isValid():
            painter = QPainter(self.viewport())
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self.pill)
            painter.drawRoundedRect(rect, theme.NAV_RADIUS, theme.NAV_RADIUS)
            painter.end()
        super().paintEvent(event)


def application_icon() -> QIcon:
    """El icono que viaja en el paquete; el del tema solo si ese falta.

    El del paquete es siempre el de esta versión. El del tema es el de la
    última vez que alguien instaló la entrada de menú, que puede ser de otro
    logo: con él delante, la barra de tareas enseñaba el icono viejo y la
    barra lateral el nuevo.
    """
    if BUNDLED_ICON.exists():
        return QIcon(str(BUNDLED_ICON))
    return QIcon.fromTheme(DESKTOP_ID)


class FootNotice(QFrame):
    """A notice at the sidebar's foot that is pressed as a whole: a line in
    the bar's small type, with `detail` under it smaller if given, and what
    dismisses it inside, at its end."""

    clicked = Signal()

    def __init__(self, text: str, parent: Optional[QWidget] = None,
                 detail: str = "") -> None:
        super().__init__(parent)
        self.setObjectName("NavNotice")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(6, 2 if detail else 0, 0, 2 if detail else 0)
        self._row.setSpacing(2)
        self._ends: list[QWidget] = []
        self._texts = texts = QVBoxLayout()
        texts.setSpacing(1)
        self.label = Label(text)
        self.label.setObjectName("NavNoticeTitle" if detail else "NavNoticeText")
        # Broken only where a large type leaves no room for one line, and
        # always between words.
        self.label.setWordWrap(True)
        # Not bold: «Ayuda a mejorar Silux» in bold didn't fit one line of the
        # bar; its colour and size set it apart from the detail.
        # With a detail under it, one size less: in the small type itself it
        # took two lines of the bar.
        self.label.setFont(ui_font(max(7, theme.METRICS.small_pt - bool(detail))))
        texts.addWidget(self.label)
        self.detail = Label(detail)
        self.detail.setObjectName("NavNoticeText")
        self.detail.setWordWrap(True)
        self.detail.setFont(ui_font(max(7, theme.METRICS.small_pt - 2)))
        self.detail.setVisible(bool(detail))
        texts.addWidget(self.detail)
        self._row.addLayout(texts, 1)

    def show_detail(self, shown: bool) -> None:
        """With or without its second line; without it, as tall as a
        notice of one line."""
        if not self.detail.text():
            return
        if shown == self.detail.isVisibleTo(self):
            return
        self.detail.setVisible(shown)
        self._row.setContentsMargins(6, 2 if shown else 0, 0, 2 if shown else 0)

    def height_for(self, width: int, with_detail: bool) -> int:
        """Its height at `width`, with or without its second line, worked
        out without showing or hiding anything."""
        frame = self.contentsMargins()
        spacing = self._row.spacing()
        ends = [w.sizeHint() for w in self._ends]
        text_width = max(1, width - frame.left() - frame.right() - 6
                         - sum(size.width() + spacing for size in ends))
        texts = self.label.heightForWidth(text_width)
        margins = 0
        if with_detail and self.detail.text():
            texts += self._texts.spacing() + self.detail.heightForWidth(text_width)
            margins = 4
        tallest_end = max((size.height() for size in ends), default=0)
        return max(texts, tallest_end) + margins + frame.top() + frame.bottom()

    def add_end(self, widget: QWidget) -> None:
        self._ends.append(widget)
        self._row.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)

    def text(self) -> str:
        return self.label.text()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
                event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class _TareaDeRed(QObject):
    """A call that goes on the network, out of the interface's thread (rule 4).

    Answers with `done(result, error)`: one of the two is None. A daemon
    thread, not a QThread: closing Silux while GitHub is slow to answer must
    not wait for it, and a QThread destroyed while it runs aborts the process.
    """

    done = Signal(object, object)

    def __init__(self, funcion, parent=None) -> None:
        super().__init__(parent)
        self._funcion = funcion
        self._thread = threading.Thread(target=self._run, name="silux-network", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def isRunning(self) -> bool:  # noqa: N802 - as QThread's
        return self._thread.is_alive()

    def wait(self, ms: int) -> bool:
        self._thread.join(ms / 1000)
        return not self._thread.is_alive()

    def _run(self) -> None:
        try:
            resultado, error = self._funcion(), None
        except Exception as exc:                       # noqa: BLE001
            resultado, error = None, exc
        try:
            self.done.emit(resultado, error)
        except RuntimeError:
            pass                                       # the window closed meanwhile


class MainWindow(QMainWindow):
    # The history's writer, from its thread, once a batch is written or the
    # file cleared: Qt hands it over to the window's thread.
    history_written = Signal()

    def __init__(self, prefs: Preferences,
                 forzadas: Optional[dict[str, tuple]] = None):
        super().__init__()
        self.prefs = prefs
        # What breaks in the window, for the report (`failures.install_hooks`).
        self.failures = failures.Failures()
        # Lo que se forzó por la línea de órdenes: campo -> (lo que había
        # guardado, lo que se forzó). Ver `_guardar`.
        self._forzadas = dict(forzadas or {})
        # Whether the last save of the preferences reached the disk.
        self._saved = True
        # La instalación del ayudante mientras espera a pkexec, o None.
        self._instalacion = None
        # What «Uninstall Silux…» is to remove once the window has closed
        # (`_run`), and what waits for the helper to be removed first.
        self.uninstall_choices = None
        self._pending_uninstall = None
        # What was removed with Silux open and what couldn't be, until the
        # shortcuts are gone too.
        self._removed_staying_open = None
        # El aviso de permisos de Inicio: apartado con «Ahora no», que dura lo
        # que la sesión, y si en esta sesión llegó a leerse todo.
        self._aviso_pospuesto = False
        self._permisos_completos = False
        self.setWindowTitle("Silux")
        self.resize(prefs.window_width, prefs.window_height)
        self.setMinimumSize(theme.METRICS.min_window_w, theme.METRICS.min_window_h)
        # The letter's size in use: the chosen one, or on automatic the one
        # that suits the window (`follow_its_size`).
        self._letter = theme.letter_size(prefs.font_scale, self.width(), self.height())
        self._follows_its_size = False

        self._last_snapshot: Optional[Snapshot] = None
        # The report preview, and how many permission notes its text had.
        self._report_preview = None
        self._report_missing: Optional[int] = None
        # The sample after the first one, or after the one where permissions
        # changed, rebuilds it too: what is read as a difference (usage,
        # rates, RAPL's watts through the helper) only comes with the second.
        self._report_once_more = False
        self._palette = theme.palette_for(QApplication.instance(), prefs.theme, prefs.accent)
        # El seguimiento de mínimos y máximos vive en la ventana, no en la
        # página: cambiar de tema reconstruye las páginas, y perder por eso el
        # histórico de una sesión de pruebas sería inaceptable.
        self._tracker = Tracker()
        # The charts' points too, for the same reason: rebuilt, a page's
        # charts find their curves there.
        self._charts = ChartHistory()
        # Their history on disk (`keep_history`): only the program as run
        # has one, not a screenshot nor a test's window. Its folder
        # (`history_in`), to open it again when Settings turns it on.
        self._history_store = None
        self._history_folder = None
        # The big views open, one a chart by its series; the last one
        # opened or brought to the front.
        self._history_views: dict[tuple[str, str], QWidget] = {}
        self._history_view = None

        self.setStatusBar(QStatusBar())
        self.statusBar().setSizeGripEnabled(True)

        # Etiquetas que se recortan: con QLabel normal, el texto de la barra de
        # estado exigía 533 px y era lo que impedía encoger la ventana.
        self._status = ElidingLabel(_("app.sampling"))
        self._status.setObjectName("Muted")
        # Con aire a la izquierda: el texto empezaba pegado al borde de la
        # ventana, sin el margen que lleva todo lo de encima.
        self._status.setContentsMargins(8, 0, 0, 0)
        self.statusBar().addWidget(self._status, 1)
        # Los datos bloqueados se contaban aquí como texto, y decirlo no
        # servía de nada: quien lee «1 dato requiere permisos» es justo quien
        # querría darlos, y el único botón para hacerlo estaba dentro de tres
        # páginas concretas. Un usuario con el consumo del procesador en blanco
        # tenía el aviso en la barra y el botón en otra sección.
        self._blocked = Button("")
        self._blocked.setObjectName("StatusAction")
        self._blocked.setCursor(Qt.CursorShape.PointingHandCursor)
        self._blocked.setFlat(True)
        self._blocked.clicked.connect(self._on_elevation_requested)
        self._blocked.hide()
        self.statusBar().addPermanentWidget(self._blocked)

        # The page in sight as text, to paste in a forum or a chat: what a
        # help thread asks for first. Always as the report is, anonymous.
        self._copy_page_button = Button("")
        self._copy_page_button.setObjectName("StatusAction")
        self._copy_page_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._name_status_buttons()
        self._copy_page_button.setFlat(True)
        self._copy_page_button.clicked.connect(self.copy_page_as_text)
        self.statusBar().addPermanentWidget(self._copy_page_button)
        copy_shortcut = QShortcut(QKeySequence("Ctrl+Shift+C"), self)
        copy_shortcut.activated.connect(self.copy_page_as_text)

        # A short message in place of the hint, which the next sample would
        # otherwise write over at once.
        self._status_message = QTimer(self)
        self._status_message.setSingleShot(True)
        self._status_message.timeout.connect(self._message_gone)

        self._sources = ElidingLabel("")
        self._sources.setObjectName("Muted")
        self._sources.setMaximumWidth(220)
        self.statusBar().addPermanentWidget(self._sources)

        # Lo de buscar versiones: las funciones se pueden cambiar (los tests
        # no salen a la red) y la versión nueva encontrada, si la hay.
        self._buscar_version = updates.check_in_child
        self._instalar_version = updates.install_in_child
        self._version_nueva: Optional[updates.Release] = None
        # The one being downloaded and put in place, until `_instalada`.
        self._installing: Optional[updates.Release] = None
        # The one asked whether it starts, and where it is, until `_restart`.
        self._restarting: Optional[tuple[updates.Release, pathlib.Path]] = None
        self._tarea_de_red: Optional[_TareaDeRed] = None
        # Sending the report, replaceable as the above, and the dialog it
        # was for: closed meanwhile, the answer goes nowhere.
        self._upload_report_text = report_upload.upload_in_child
        self._upload: Optional[tuple[_TareaDeRed, QWidget]] = None
        # The last check's outcome, for the report (`for_the_report`).
        self._last_check: dict = {}

        self._build_ui()
        # Started with the window (`start`): a capture asks GitHub nothing.
        self._check_at_start = QTimer(self)
        self._check_at_start.setSingleShot(True)
        self._check_at_start.timeout.connect(self.buscar_actualizacion)

        self.sampler = Sampler(interval_ms=prefs.interval_ms)
        self.sampler.failures = self.failures
        self.sampler.sampled.connect(self._on_sample)
        self.sampler.failed.connect(self._on_failure)
        self.sampler.module_loaded.connect(self._on_module_loaded)

        # Uno solo para todas las gráficas. Con cuarenta y tantas en pantalla,
        # cuarenta temporizadores despertando por su cuenta cuestan más que
        # todo lo que se dibuja.
        self._congelado = False
        # A theme, density or font waiting for the next turn (`_on_preferences`).
        self._appearance_pending = False
        # Once the window has stopped changing size: the letter's change
        # builds every page anew, too much for each step of a drag.
        self._resized = QTimer(self)
        self._resized.setSingleShot(True)
        self._resized.setInterval(LETTER_AFTER_MS)
        self._resized.timeout.connect(self._suit_the_letter)
        # (control, saved) to say beside a setting once its page is built
        # anew, if the change rebuilds it.
        self._saved_to_show: Optional[tuple[str, bool]] = None
        # After letting go of something big (the pages, the report) or
        # hiding: malloc gives back what it freed, once that is gone.
        self._give_back_soon = QTimer(self)
        self._give_back_soon.setSingleShot(True)
        self._give_back_soon.setInterval(1000)
        self._give_back_soon.timeout.connect(self._give_back)
        # Whether the next sample freezes what the collector tracks
        # (`freeze_after_the_first_sample`).
        self._freeze_pending = False
        self._desde_la_muestra = QElapsedTimer()
        # Lo que tarda de verdad entre muestra y muestra, que no es lo que se
        # pidió: el hilo recorre sysfs, hwmon y los discos, y eso lleva su
        # rato. Animar contra el intervalo configurado dejaba la línea parada
        # en el último tramo esperando un dato que aún no había llegado, y de
        # ahí el tirón al llegar.
        self._intervalo_real = float(prefs.interval_ms)
        self._animables: list = []
        # Un solo temporizador con dos ritmos: el de las gráficas, y el de la
        # pantalla mientras alguna barra va hacia su dato nuevo, que son los
        # `Deslizador.DURACION` segundos después de cada muestra.
        self._latido = QTimer(self)
        self._latido.setInterval(LATIDO_GRAFICAS_MS)
        self._latido.timeout.connect(self._avanzar_graficas)
        self._fotograma_ms = LATIDO_GRAFICAS_MS
        # Lo que se hace cuando la ventana vuelve a verse, después de que Qt
        # la marque expuesta. Un temporizador hijo, que muere con la ventana:
        # con `QTimer.singleShot(0, metodo)` saltaba aunque la ventana ya se
        # hubiera borrado, y en el CI (PySide6 6.11) tumbaba el proceso.
        self._al_exponer = QTimer(self)
        self._al_exponer.setSingleShot(True)
        self._al_exponer.setInterval(0)
        self._al_exponer.timeout.connect(self._al_volver_a_verse)
        self._aplicar_fluidez()

        atajo = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        atajo.setContext(Qt.ShortcutContext.ApplicationShortcut)
        atajo.activated.connect(self.alternar_congelado)

    # -- construcción -------------------------------------------------------

    def _build_ui(self, current_row: Optional[int] = None) -> None:
        """Every page, anew. `current_row` comes from a caller that has
        already taken the old pages away (`_apply_appearance`)."""
        if hasattr(self, "nav"):
            self._letting_go_of_the_pages()
        m = theme.METRICS
        # El suelo depende de la densidad, así que se reajusta al reconstruir.
        self.setMinimumSize(m.min_window_w, m.min_window_h)
        if current_row is None:
            if hasattr(self, "nav"):
                self._keep_the_place()
            current_row = self.nav.currentRow() if hasattr(self, "nav") else 0
            if hasattr(self, "settings_page"):
                # Lo mismo con la entrada de menú que se está instalando.
                self.settings_page.wait_for_tasks()

        central = QWidget()
        central.setObjectName("Root")

        layout = QHBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 4)
        layout.setSpacing(6)

        self.nav_panel = self._build_nav()
        layout.addWidget(self.nav_panel, 0)

        self.stack = QStackedWidget()
        self.home_page = HomePage(self._palette, self.prefs, self._charts)
        self.home_page.seccion_pedida.connect(self.select_section)
        aviso = self.home_page.permission_notice
        aviso.grant_requested.connect(self._on_elevation_requested)
        aviso.explain_requested.connect(self._explicar_permisos)
        aviso.snoozed.connect(self._posponer_aviso)
        aviso.dismissed.connect(self._quitar_aviso)
        self.cpu_page = CpuPage(self._palette, self.prefs, self._charts)
        self.cpu_page.elevation_requested.connect(self._on_elevation_requested)
        self.cpu_page.features_asked.connect(self._show_all_features)
        self.monitor_page = MonitorPage(self._palette, self.prefs, self._tracker)
        self.monitor_page.columns_resized.connect(self._on_columns_resized)
        self.monitor_page.branches_changed.connect(self._on_branches_changed)
        self.monitor_page.pinned_changed.connect(self._on_sensors_pinned)
        self.monitor_page.curves_changed.connect(self._on_sensor_curves)
        self.caches_page = CachesPage(self._palette, self.prefs)
        self.board_page = BoardPage(self._palette, self.prefs)
        self.board_page.elevation_requested.connect(self._on_elevation_requested)
        self.memory_page = MemoryPage(self._palette, self.prefs)
        self.memory_page.elevation_requested.connect(self._on_elevation_requested)
        self.graphics_page = GraphicsPage(self._palette, self.prefs, self._charts)
        self.graphics_page.elevation_requested.connect(self._on_elevation_requested)
        self.storage_page = StoragePage(self._palette, self.prefs, self._charts)
        self.storage_page.elevation_requested.connect(self._on_elevation_requested)
        for page in self._module_pages():
            page.module_notices.load_requested.connect(self._on_module_load)
        self.memory_page.permanent_requested.connect(self._on_permanent_requested)
        self.memory_page.explain_requested.connect(self._explicar_permisos)
        self.storage_page.explain_requested.connect(self._explicar_permisos)
        self.storage_page.permanent_requested.connect(self._on_permanent_requested)
        self._refrescar_botones_permanentes()
        self.network_page = NetworkPage(self._palette, self.prefs, self._charts)
        self.devices_page = DevicesPage(self._palette, self.prefs)
        self.battery_page = BatteryPage(self._palette, self.prefs)
        self.network_page.unit_changed.connect(self._on_network_unit)
        self.system_page = SystemPage(self._palette, self.prefs)
        if not hasattr(self, "_memory_run"):
            self._memory_run = MemoryTestRun(self)
            self._disk_run = DiskTestRun(self)
            self._cpu_run = CpuTestRun(self)
            # Once: the run outlives the pages a rebuild makes anew.
            self._disk_run.finished.connect(self._on_disk_measured)
        self.benchmarks_page = BenchmarksPage(self._palette, self.prefs,
                                              memory_run=self._memory_run,
                                              disk_run=self._disk_run,
                                              cpu_run=self._cpu_run)
        self.benchmarks_page.memory_tab.measured.connect(self._on_memory_measured)
        self.benchmarks_page.memory_tab.elevation_requested.connect(self._on_elevation_requested)
        self.benchmarks_page.render_test.send_report_requested.connect(
            self._on_send_report_requested)
        self.memory_page.benchmark_requested.connect(self._open_memory_test)
        self.memory_page.set_last_test(self.benchmarks_page.memory_tab.result)
        self.storage_page.disk_test_requested.connect(self._open_disk_test)
        self.storage_page.disk_chosen.connect(self._on_storage_disk)
        self.storage_page.set_disk_tests(self.benchmarks_page.disk_tab.history)
        self.settings_page = SettingsPage(self.prefs, self._palette)
        self.settings_page.changed.connect(self._on_settings_changed)
        self.settings_page.update_check_requested.connect(self.buscar_actualizacion)
        self.settings_page.update_install_requested.connect(self._actualizar)
        self._pintar_version_nueva()
        self.settings_page.relaunch_requested.connect(self._relaunch)
        self.settings_page.welcome_requested.connect(self.show_welcome)
        self.settings_page.uninstall_requested.connect(self._uninstall_silux)
        self.settings_page.repoint_shortcuts()
        self.settings_page.elevation_requested.connect(self._on_elevation_requested)
        self.settings_page.explain_requested.connect(self._explicar_permisos)
        self.settings_page.permanent_requested.connect(self._on_permanent_requested)
        self.settings_page.remove_helper_requested.connect(self._quitar_ayudante)
        self.settings_page.notice_restore_requested.connect(self._show_notice_again)
        self.settings_page.report_requested.connect(self._on_report_requested)
        self.settings_page.history_clear_requested.connect(self._clear_history)
        self.settings_page.send_report_requested.connect(self._on_send_report_requested)
        self.settings_page.share_copy_requested.connect(self._on_share_copy)
        self.home_page.share_copy_requested.connect(self._on_share_copy)
        self.settings_page.share_save_requested.connect(self._on_share_save)
        self.about_page = AboutPage(self._palette)
        self.about_page.whats_new_requested.connect(self._on_whats_new)
        for page in (self.home_page, self.cpu_page, self.caches_page, self.board_page,
                     self.memory_page, self.graphics_page, self.storage_page,
                     self.network_page, self.devices_page, self.battery_page,
                     self.system_page, self.benchmarks_page,
                     self.monitor_page, self.settings_page, self.about_page):
            self.stack.addWidget(page)
        self._atrasadas: set = set()
        self.stack.currentChanged.connect(self._poner_al_dia)
        self.stack.currentChanged.connect(self._glide_the_page_in_sight)
        self.stack.currentChanged.connect(self._sync_copy_page)
        self.stack.currentChanged.connect(self._refresh_history_size)
        self.history_written.connect(self._on_history_written)
        pages = QVBoxLayout()
        pages.setContentsMargins(0, 0, 0, 0)
        pages.setSpacing(m.card_gap)
        pages.addWidget(self._build_compact_nav())
        pages.addWidget(self.stack, 1)
        layout.addLayout(pages, 1)

        self.setCentralWidget(central)

        self._status.setFont(ui_font(m.small_pt))
        self._sources.setFont(ui_font(m.small_pt))
        self._sources.set_full_text(self._sources_text())

        self._compact_nav.blockSignals(True)
        self._compact_nav.clear()
        for row, (name, enabled) in enumerate(SECTIONS):
            if enabled:
                self._compact_nav.addItem(_(name), row)
        self._compact_nav.blockSignals(False)

        if 0 <= current_row < self.nav.count():
            self.nav.setCurrentRow(current_row)
        self._sync_nav_visibility()

        if self._last_snapshot is not None:
            self._distribute(self._last_snapshot)
        # After the last sample is shown again: it is in the file already.
        self._give_back_the_place()

    MARGEN_DE_LA_BARRA = 2

    def _build_compact_nav(self) -> ElidingComboBox:
        """The sections in a narrow window, where the side bar doesn't fit:
        on top of the page and as wide as it. Built with the rest of the
        window's middle, which a theme change rebuilds."""
        self._compact_nav = ElidingComboBox()
        self._compact_nav.setObjectName("CompactNav")
        self._compact_nav.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._compact_nav.hide()
        self._compact_nav.currentIndexChanged.connect(self._on_compact_nav)
        return self._compact_nav

    def _build_nav(self) -> QWidget:
        m = theme.METRICS
        panel = QWidget()
        panel.setFixedWidth(m.nav_width)

        column = QVBoxLayout(panel)
        column.setContentsMargins(self.MARGEN_DE_LA_BARRA, 6, self.MARGEN_DE_LA_BARRA, 6)
        column.setSpacing(4)

        # La marca y el nombre. La marca es la del logo, no un emoji: es el
        # mismo dibujo que el icono de la ventana y el del menú.
        oscuro = self._palette.bg == theme.DARK.bg
        lado_marca = round(m.headline_px * 1.15)
        self.brand_mark = Label()
        self.brand_mark.setPixmap(icons.mark(oscuro, lado_marca))
        self.brand_mark.setFixedSize(lado_marca, lado_marca)
        wordmark = Label("Silux")
        wordmark.setObjectName("Headline")
        wordmark.setWordWrap(True)
        self.wordmark = wordmark
        cabecera = QHBoxLayout()
        cabecera.setContentsMargins(10, 4, 0, 6)
        cabecera.setSpacing(8)
        cabecera.addWidget(self.brand_mark)
        cabecera.addWidget(wordmark)
        cabecera.addStretch(1)
        self._nav_header = cabecera

        self.nav = NavList()
        self.nav.resized.connect(self._fit_report_ask)
        self.nav.setObjectName("Nav")
        self.nav.pill = self._palette.q("accent_wash")
        self.nav.setFont(ui_font(m.base_pt))
        self.nav.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._nav_delegate = NavDelegate(self.nav)
        self.nav.setItemDelegate(self._nav_delegate)

        # Un icono por sección, gris, y en ámbar el de la que está abierta.
        lado_icono = max(14, m.base_pt + 7)
        self.nav.setIconSize(QSize(lado_icono, lado_icono))
        stack_index = 0
        for name, enabled in SECTIONS:
            item = QListWidgetItem(_(name))
            item.setIcon(icons.nav_icon(name, self._palette.muted,
                                        self._palette.accent, lado_icono))
            # El nombre en español va aparte del que se ve: es la clave con la
            # que `--page` pide una sección, y un script que dice «Sensores»
            # tiene que seguir funcionando con la interfaz en inglés.
            item.setData(ROL_SECCION, name)
            if enabled:
                item.setData(Qt.ItemDataRole.UserRole, stack_index)
                stack_index += 1
            else:
                item.setFlags(Qt.ItemFlag.NoItemFlags)
                item.setToolTip(_("nav.notyet"))
            self.nav.addItem(item)
        self.nav.setCurrentRow(0)
        self.nav.currentRowChanged.connect(self._on_section)
        self._open_nav_width = max(m.nav_width, self._ancho_de_la_barra())
        panel.setFixedWidth(self._open_nav_width)

        # Up by the mark, where a way to fold the bar is looked for.
        self.nav_toggle = QToolButton()
        self.nav_toggle.setObjectName("NavToggle")
        self.nav_toggle.setAutoRaise(True)
        self.nav_toggle.setIconSize(QSize(lado_icono, lado_icono))
        self.nav_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.nav_toggle.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.nav_toggle.clicked.connect(self._toggle_nav)
        cabecera.addWidget(self.nav_toggle, 0, Qt.AlignmentFlag.AlignVCenter)

        # At the foot, from the top: the new version's button and the ask for
        # this version's report, each when it applies, the coffee and the
        # version.
        column.addLayout(cabecera)
        column.addWidget(self.nav, 1)
        # The new version's notice leads to Settings, where it is installed.
        self.update_button = Button()
        self.update_button.setObjectName("Primary")
        self.update_button.clicked.connect(self.show_updates)
        column.addWidget(self.update_button)
        lado_pie = max(12, m.small_pt + 5)
        # Under the report's notice, a line that is always there: it opens
        # the author's Ko-fi in the browser, and nothing else.
        self.coffee_button = self._foot_button("coffee", lado_pie)
        self.coffee_button.setText(_("sidebar.coffee"))
        self.coffee_button.clicked.connect(self._open_coffee)
        self.report_notice = QWidget()
        notice_row = QHBoxLayout(self.report_notice)
        notice_row.setContentsMargins(0, 0, 0, 0)
        notice_row.setSpacing(2)
        # One line in the bar's small type, its × inside.
        self.report_ask = FootNotice(_("sidebar.report.ask"),
                                     detail=_("sidebar.report.ask.detail"))
        # The detail too: a low window leaves it out of the notice.
        self.report_ask.setToolTip(f'{_("sidebar.report.ask.detail")}\n\n'
                                   f'{_("sidebar.report.tip")}')
        self.report_ask.clicked.connect(self._on_send_report_requested)
        self.report_dismiss = self._foot_button("", lado_pie)
        self.report_dismiss.setText("×")
        self.report_dismiss.setToolTip(_("sidebar.report.dismiss"))
        self.report_dismiss.clicked.connect(self.report_answered)
        self.report_ask.add_end(self.report_dismiss)
        # Folded, or in a window too low for the sections and the ask, its
        # icon; what the ask says is its tooltip.
        self.report_icon = self._foot_button("report", lado_pie)
        self.report_icon.setToolTip(self.report_ask.toolTip())
        self.report_icon.clicked.connect(self._on_send_report_requested)
        # In a window too low even for the ask's icon and the coffee's line,
        # the coffee goes beside that icon, as an icon too: never hidden.
        self.coffee_icon = self._foot_button("coffee", lado_pie)
        self.coffee_icon.clicked.connect(self._open_coffee)
        self.coffee_icon.hide()
        notice_row.addWidget(self.report_ask, 1)
        notice_row.addWidget(self.report_icon, 1, Qt.AlignmentFlag.AlignHCenter)
        notice_row.addWidget(self.coffee_icon, 1, Qt.AlignmentFlag.AlignHCenter)
        column.addWidget(self.report_notice)
        column.addWidget(self.coffee_button, 0, Qt.AlignmentFlag.AlignLeft)
        # Which version this is, on every page: somebody else's capture says
        # it whatever it shows. The exact build is on «About Silux».
        self.version_button = self._foot_button("", lado_pie)
        self.version_button.setProperty("version", True)
        self.version_button.setText(_("app.version").format(version=render.version(__version__)))
        if self.version_button.sizeHint().width() > self._open_nav_width - 2 * self.MARGEN_DE_LA_BARRA:
            # A fourth number, on a day with two versions: the number alone
            # rather than cut in its middle.
            self.version_button.setText(render.version(__version__))
        self.version_button.setToolTip(_("sidebar.version.tip"))
        self.version_button.clicked.connect(self._on_whats_new)
        column.addWidget(self.version_button, 0, Qt.AlignmentFlag.AlignLeft)
        self._nav_column = column
        self.nav_panel = panel
        self.set_nav_folded(self.prefs.nav_folded)
        self._pintar_version_nueva()
        return panel

    def _foot_button(self, icon: str, side: int) -> QToolButton:
        button = QToolButton()
        button.setObjectName("NavFoot")
        button.setAutoRaise(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.setFont(ui_font(theme.METRICS.small_pt))
        if icon:
            button.setIconSize(QSize(side, side))
            button.setIcon(icons.foot_icon(icon, self._palette.muted, side))
        return button

    def _open_coffee(self) -> None:
        system_env.open_path(COFFEE_URL)

    def report_answered(self) -> None:
        """Sent or dismissed: not asked again until the next version."""
        from dataclasses import replace

        if self.prefs.report_pending:
            self._keep_prefs(replace(self.prefs, report_pending=""))
        self._paint_foot()

    def _note_this_version(self) -> None:
        """Updated since the last run, this version's report is asked for,
        once, and what every version since the last one brought is shown.
        Settings from before this was kept are not a first run."""
        from dataclasses import replace

        from .. import changelog

        previous = self.prefs.last_run_version
        if previous == __version__:
            return
        updated = bool(previous) or self.prefs.welcome_shown
        self._keep_prefs(replace(
            self.prefs, last_run_version=__version__,
            report_pending=__version__ if updated else self.prefs.report_pending))
        self._paint_foot()
        if previous:
            self._skipped = changelog.since(changelog.load(i18n.current()), previous,
                                            __version__)
            # Once the window is on screen, as the welcome.
            QTimer.singleShot(400, self, self._show_skipped)

    def _show_skipped(self) -> None:
        self.show_whats_new(self._skipped)

    def show_whats_new(self, entries=None):
        """What `entries` brought, over the window; by default this version
        and those before it. One at a time."""
        from .. import changelog
        from . import whatsnew

        if getattr(self, "_whats_new", None) is not None:
            return self._whats_new
        if entries is None:
            entries = changelog.recent(changelog.load(i18n.current()), __version__)
        self._whats_new = whatsnew.show(entries, self._palette, self)
        if self._whats_new is not None:
            self._whats_new.destroyed.connect(self._whats_new_gone)
        return self._whats_new

    def _on_whats_new(self) -> None:
        self.show_whats_new()

    def _whats_new_gone(self, *_args) -> None:
        self._whats_new = None

    def _paint_foot(self) -> None:
        """The new version's button and the report's ask, both when both
        apply; folded, icons. In a low window the ask gives way first
        (`_fit_report_ask`), down to its icon."""
        folded = self._nav_delegate.folded
        asking = self.prefs.report_pending == __version__
        self.report_notice.setVisible(asking)
        self.report_ask.setVisible(not folded)
        self.report_dismiss.setVisible(not folded)
        self.report_icon.setVisible(folded)
        self.coffee_button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonIconOnly if folded
            else Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.coffee_button.setToolTip(_("sidebar.coffee.tip"))
        self.coffee_icon.setToolTip(_("sidebar.coffee.tip"))
        self._nav_column.setAlignment(self.coffee_button, Qt.AlignmentFlag.AlignHCenter
                                      if folded else Qt.AlignmentFlag.AlignLeft)
        # Its own line, unless `_fit_report_ask` moves it beside the ask's icon.
        self.coffee_button.show()
        self.coffee_icon.hide()
        self._fit_report_ask()

    # The last, «tight»: the ask's icon with the coffee's beside it.
    ASK_STATES = ("full", "title", "icon", "tight")

    def _set_ask_state(self, state: str) -> None:
        self.report_ask.setVisible(state not in ("icon", "tight"))
        self.report_icon.setVisible(state in ("icon", "tight"))
        self.report_ask.show_detail(state == "full")
        self.coffee_button.setVisible(state != "tight")
        self.coffee_icon.setVisible(state == "tight")

    def _fit_report_ask(self) -> None:
        """The sections come first: in a window too low for all of them and
        the ask's two lines, the ask keeps its title, and lower still, only
        its icon, as when the bar is folded; lowest, the coffee's line goes
        beside that icon. Its tooltip says the rest. The list, the ask and
        the coffee's line share a height that doesn't depend on which is
        shown, so showing one can't take it away again."""
        if (not hasattr(self, "report_ask") or self._nav_delegate.folded
                or not self.report_notice.isVisibleTo(self.nav_panel)):
            return
        width = max(1, self.report_notice.width())
        coffee = self.coffee_button.sizeHint().height() + self._nav_column.spacing()
        icon = self.report_icon.sizeHint().height()
        heights = {"full": self.report_ask.height_for(width, True) + coffee,
                   "title": self.report_ask.height_for(width, False) + coffee,
                   "icon": icon + coffee,
                   "tight": icon}
        shared = (self.nav.viewport().height() + self.report_notice.height()
                  + (coffee if self.coffee_button.isVisibleTo(self.nav_panel) else 0))
        needed = self.nav.closest_height()
        self._set_ask_state(next((state for state in self.ASK_STATES
                                  if shared - heights[state] >= needed), "tight"))

    def _toggle_nav(self) -> None:
        # A bound method, not a lambda: a lambda holding the window, on a
        # signal of its own child, kept every closed window alive.
        self.set_nav_folded(not self._nav_delegate.folded)

    def set_nav_folded(self, folded: bool) -> None:
        """Fold the sidebar to its icons, or open it with their names. Each
        icon names its section when the pointer is over it; how it was left
        is kept in the preferences."""
        from dataclasses import replace

        self._nav_delegate.folded = folded
        for row in range(self.nav.count()):
            item = self.nav.item(row)
            if item.flags() & Qt.ItemFlag.ItemIsEnabled:
                item.setToolTip(item.text() if folded else "")
        self.wordmark.setVisible(not folded)
        self.version_button.setVisible(not folded)
        # Folded, the button goes under the mark: beside it, it wouldn't fit.
        self._nav_header.setDirection(QHBoxLayout.Direction.TopToBottom if folded
                                      else QHBoxLayout.Direction.LeftToRight)
        self.nav_toggle.setIcon(icons.sidebar_icon(folded, self._palette.muted,
                                                   self.nav_toggle.iconSize().width()))
        self.nav_toggle.setToolTip(_("sidebar.unfold") if folded else _("sidebar.fold"))
        self.nav.doItemsLayout()
        self.nav_panel.setFixedWidth(self._ancho_de_la_barra() if folded
                                     else self._open_nav_width)
        self._pintar_version_nueva()
        if folded != self.prefs.nav_folded:
            self._keep_prefs(replace(self.prefs, nav_folded=folded), save=False)

    def _ancho_de_la_barra(self) -> int:
        """Lo que pide el nombre de sección más largo, con su icono.

        `nav_width` es un suelo, no la medida: en compacto «Almacenamiento»
        salía «Almacenamien…», y lo que ocupa depende de la tipografía del
        sistema, del tamaño de letra y del idioma. Se le pregunta a la lista,
        que ya cuenta el icono y el relleno de la hoja de estilos, y se suma
        lo que engorda el nombre de la sección abierta, que va en seminegrita.
        """
        self.nav.ensurePolished()
        normal = QFontMetricsF(self.nav.font())
        gruesa = QFont(self.nav.font())
        gruesa.setWeight(QFont.Weight.DemiBold)
        gruesa = QFontMetricsF(gruesa)
        nombres = [self.nav.item(i).text() for i in range(self.nav.count())]
        # Folded there are no names to thicken.
        engorde = 0 if self._nav_delegate.folded else max(
            (gruesa.horizontalAdvance(n) - normal.horizontalAdvance(n) for n in nombres),
            default=0)
        return (math.ceil(self.nav.sizeHintForColumn(0) + engorde)
                + 2 * self.nav.frameWidth() + 2 * theme.NAV_PADDING
                + 2 * self.MARGEN_DE_LA_BARRA + 2)

    def _sources_text(self) -> str:
        from .. import db

        if not db.available():
            return _("app.db.none")
        counts = db.load().get("counts", {})
        total = counts.get("x86_intel", 0) + counts.get("x86_amd", 0)
        return _("app.db.count").format(n=total)

    # -- ciclo de vida ------------------------------------------------------

    def start(self) -> None:
        self.sampler.start()
        self._note_this_version()
        if self.prefs.check_updates:
            # A little after opening: the machine comes first.
            self._check_at_start.start(3000)
        if not self.prefs.welcome_shown:
            # Once the window is on screen: the welcome changes it as it goes.
            QTimer.singleShot(300, self, self._welcome_at_start)

    # -- the welcome ----------------------------------------------------------

    def _welcome_at_start(self) -> None:
        # Not over a window closed meanwhile: Qt gives up quitting when
        # another one shows, and Silux went on with the welcome alone.
        if self.isVisible():
            self.show_welcome()

    def show_welcome(self, page: int = 0):
        """The welcome of the first time, over this window. Each choice is a
        preference like those of Settings, applied as it is picked."""
        from .welcome import WelcomeDialog

        if getattr(self, "_welcome", None) is not None:
            self._welcome.raise_()
            self._welcome.activateWindow()
            return self._welcome
        dialog = WelcomeDialog(self.prefs, self._palette, self, page=page)
        dialog.changed.connect(self._on_settings_changed)
        dialog.report_requested.connect(self._on_welcome_report)
        dialog.finished.connect(self._welcome_done)
        self._welcome = dialog
        # `show` and not `open`, which makes it modal.
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
        return dialog

    def _on_welcome_report(self) -> None:
        self.open_report(send=True, over=self._welcome)

    def _rebuild_welcome(self) -> None:
        if getattr(self, "_welcome", None) is not None:
            self._welcome.rebuild(self.prefs, self._palette)

    def _welcome_done(self, _result: int) -> None:
        from dataclasses import replace

        dialog, self._welcome = self._welcome, None
        self._keep_prefs(replace(self.prefs, welcome_shown=True))
        if dialog is not None and dialog.menu_wanted:
            self.settings_page.add_to_menu()
        preview = self._report_preview
        if dialog is not None and preview is not None and preview.parentWidget() is dialog:
            # Opened over the welcome, it would go with it.
            visible = preview.isVisible()
            preview.setParent(self, preview.windowFlags())
            if visible:
                preview.show()
        if dialog is not None:
            dialog.deleteLater()

    def closeEvent(self, event) -> None:  # noqa: N802
        gc.unfreeze()
        self.sampler.stop()
        # Their children would go on measuring for nobody.
        self._memory_run.cancel()
        self._disk_run.cancel()
        self._cpu_run.cancel()
        # The big render is a window of its own: left open, with nothing
        # measuring behind it, Silux didn't end.
        self.benchmarks_page.render_test.stop()
        if self._instalacion is not None:
            # Whichever it was: installing, or removing the helper.
            self._instalacion.done.disconnect()
            self._instalacion.cancel()
            self._instalacion = None
        # How the download ended isn't said over a closed window: Qt gives up
        # quitting when another one shows (`_welcome_at_start`). Nor does the
        # new copy open: whoever closes Silux meanwhile wants it closed.
        self._installing = None
        self._restarting = None
        self.settings_page.wait_for_tasks()
        if self._report_preview is not None:
            self._report_preview.cancel_annex()
        # El registro se cierra a mano: lo escrito ya está en el disco, pero
        # dejar el descriptor abierto al salir deja la última fila a medias.
        self.monitor_page.cerrar_registro()
        # What the history's writer still holds goes to the disk.
        self._let_history_go()
        from dataclasses import replace

        self._guardar(replace(self.prefs,
                              window_width=self.width(),
                              window_height=self.height()))
        super().closeEvent(event)

    def history_in(self, folder) -> None:
        """The charts' history is kept in `folder`: opened now if Settings
        has it on, and opened or let go as Settings turns it on or off. Only
        the program as run calls it."""
        self._history_folder = folder
        if self.prefs.history_on:
            from ..history_store import HistoryStore

            self.keep_history(HistoryStore(folder))

    def _turn_history(self, on: bool) -> None:
        """Settings turned the history on or off. Off, nothing more is
        written: what was kept stays in its file, and the charts have only
        the points they hold in memory."""
        if not on:
            self._forget_history_view()
            for view in list(self._history_views.values()):
                view.close()
            self._let_history_go()
            self._refresh_history_size(self.stack.currentIndex())
        elif self._history_store is None and self._history_folder is not None:
            from ..history_store import HistoryStore

            self.keep_history(HistoryStore(self._history_folder))

    def _let_history_go(self) -> None:
        """No more points to the history, and what its writer holds to the
        disk."""
        if self._history_store is not None:
            self._charts.set_sink(None)
            # Its last batch, on closing, tells no window going away.
            self._history_store.on_written = None
            self._history_store.close()
            self._history_store = None

    def keep_history(self, store) -> None:
        """Keeps every point the charts take in `store`
        (`history_store.HistoryStore`), and lets a chart be looked at back
        in time from it (`open_history`). Closed with the window."""
        self._history_store = store
        store.set_keeps(self.prefs.history_keeps)
        self._charts.set_sink(store.record_monotonic)
        store.on_written = self.history_written.emit
        # Opened on Settings (`--page`), it says so at once.
        self._refresh_history_size(self.stack.currentIndex())

    def _on_history_written(self) -> None:
        """A batch written or the file cleared: what it takes, said again
        if Settings is in sight (`_refresh_history_size` says nothing
        otherwise). Once a batch, never every second."""
        self._refresh_history_size(self.stack.currentIndex())

    def _refresh_history_size(self, index: int) -> None:
        """What the history takes, said when Settings comes into sight. A
        second Silux, which only reads it, says it and can't clear it. With
        the history off, what its file still holds, and «Borrar» for it."""
        if self.stack.widget(index) is not self.settings_page:
            return
        from ..history_store import CAP_BYTES, copies_bytes, used_in

        store = self._history_store
        if store is None and self._history_folder is not None:
            used = used_in(self._history_folder)
            self.settings_page.set_history_size(used, CAP_BYTES, can_clear=used is not None,
                                                copies=copies_bytes(self._history_folder))
            return
        if store is None or store.mode == "off":
            self.settings_page.set_history_size(None, CAP_BYTES)
            return
        self.settings_page.set_history_size(store.used_bytes(), store.cap_bytes(),
                                            can_clear=store.mode == "write",
                                            cut=tuple(store.cut_by_cap),
                                            copies=copies_bytes(store.path.parent))

    def _clear_history(self) -> None:
        """«Borrar» in Settings, already confirmed there; with the history
        off, its file opened for that alone."""
        store = self._history_store
        if store is None and self._history_folder is not None:
            from ..history_store import clear_in

            cleared = clear_in(self._history_folder)
        else:
            cleared = store is not None and store.clear()
        if cleared:
            self.say(_("app.history.cleared"))
        self._refresh_history_size(self.stack.currentIndex())

    @property
    def history_store(self):
        return self._history_store

    def open_history(self, chart) -> None:
        """`chart` (a `widgets.Sparkline`) big, back in time, over the
        window. Only a chart of the window's history, and with one on disk."""
        store = self._history_store
        series = chart.series
        if store is None or store.mode == "off" or series is None \
                or chart.history is not self._charts:
            return
        from .history_view import HistoryView, device_name, view_title

        # One view a chart: a click on one already open brings it to the
        # front; another chart's opens beside it.
        self._forget_history_view()
        open_view = self._history_views.get((series.key, series.unit))
        if open_view is not None and open_view.isVisible():
            open_view.raise_()
            open_view.activateWindow()
            self._history_view = open_view
            return
        # «Procesador · Frecuencia»: the chart's own title says only what it
        # measures, and the view is seen apart from its page.
        title = view_title(chart.title(), device_name(series.key, self._last_snapshot))
        # As the chart's own figures are written: in °F, and the network's
        # rates in bits, by the preferences.
        view = HistoryView(store, self._charts, series, title, chart.formatter,
                           self._palette, chart.interval_s, parent=self,
                           shown=lambda: render.shown_unit(
                               series.unit, self.prefs.fahrenheit,
                               bits=series.key.startswith("net:")
                               and self.prefs.network_unit == "bits"),
                           guides=chart.big_guides())
        view.show()
        self._history_view = view
        self._history_views[(series.key, series.unit)] = view
        # It deletes itself on closing: forgotten then, or turning the
        # history off would close a view that is already gone.
        view.destroyed.connect(self._forget_history_view)

    def _forget_history_view(self, *_args) -> None:
        """A view deleted itself on closing: it isn't brought to the front
        nor closed again. By whether Qt still has it: what `destroyed`
        passes isn't the same Python object."""
        import shiboken6

        self._history_views = {key: view for key, view in self._history_views.items()
                               if shiboken6.isValid(view) and view.isVisible()}
        if self._history_view is not None and not (
                shiboken6.isValid(self._history_view) and self._history_view.isVisible()):
            self._history_view = None

    def say(self, text: str, ms: int = 2000) -> None:
        """A message in the status bar for a moment, then the hint again."""
        self._status.set_full_text(text)
        self._status_message.start(ms)

    def _message_gone(self) -> None:
        hint = getattr(self, "_hint", None)
        if hint is not None:
            self._status.set_full_text(hint)

    def _on_settings_changed(self, prefs: Preferences) -> None:
        """A choice made in Settings or the welcome: applied, and said.
        From Settings, beside the setting; from elsewhere, in the status bar."""
        changed, self.settings_page.last_changed = self.settings_page.last_changed, None
        self._on_preferences(prefs, from_settings=self.sender() is self.settings_page)
        if changed is None:
            self.say(_("settings.saved") if self._saved else _("settings.notsaved"))
            return
        self._saved_to_show = (changed, self._saved)
        if not self._appearance_pending:
            self._show_saved()

    def _show_saved(self) -> None:
        """On the Settings page there is now, which a theme change built anew."""
        pending, self._saved_to_show = self._saved_to_show, None
        if pending is not None and not self.settings_page.show_saved(*pending):
            self.say(_("settings.saved") if pending[1] else _("settings.notsaved"))

    def _guardar(self, prefs: Preferences) -> None:
        """Guarda las preferencias sin lo que se forzó para esta ejecución.

        `--dark`, `--compact` o `--size` son para esta vez, y guardando las
        preferencias en memoria tal cual se quedaban para siempre: una captura
        con `--compact` dejaba la densidad compacta. Un campo que sigue con el
        valor forzado vuelve al que había guardado; si alguien lo cambió
        durante la sesión, lo que eligió es una preferencia y se guarda.
        """
        from dataclasses import replace

        if self.uninstall_choices is not None and self.uninstall_choices.data:
            return                      # they are about to be removed
        devolver = {campo: guardado
                    for campo, (guardado, forzado) in self._forzadas.items()
                    if getattr(prefs, campo) == forzado}
        self._saved = prefs_module.save(replace(prefs, **devolver) if devolver else prefs)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._sync_nav_visibility()
        if self._follows_its_size:
            self._resized.start()

    def follow_its_size(self) -> None:
        """On automatic, the letter changes as the window is resized. Only
        the program's own window: the one a report is read from is never on
        screen, and its letter would restyle the whole application."""
        self._follows_its_size = True

    def _suit_the_letter(self) -> None:
        """The window has a new size: on automatic, the letter that suits
        it, if it is another one."""
        from dataclasses import replace

        if self._appearance_pending:
            return
        letter = theme.letter_size(self.prefs.font_scale, self.width(), self.height(),
                                   self._letter)
        if letter == self._letter:
            return
        if self.benchmarks_page.running() is not None or self._something_open():
            # Building the pages would spoil what the test measures, and
            # close the list or the dialog someone has open.
            self._resized.start()
            return
        # The columns someone widened keep what they show.
        growth = theme.FONT_SCALES[letter] / theme.FONT_SCALES[self._letter]
        self._keep_prefs(replace(self.prefs, sensor_columns=tuple(
            round(width * growth) for width in self.prefs.sensor_columns)), save=False)
        self._apply_appearance()

    def _something_open(self) -> bool:
        """Whether a list, a menu, a dialog (the system's own file dialog
        too), the welcome, «What's new» or the big render is open over this
        window: many belong to a page, and go when it does. One minimised
        isn't in anybody's way."""
        if (QApplication.activePopupWidget() is not None
                or QApplication.activeModalWidget() is not None
                or getattr(self, "_whats_new", None) is not None):
            return True
        pages = getattr(self, "benchmarks_page", None)
        big = pages.render_test.big if pages is not None else None
        if big is not None and big.isVisible() and not big.isMinimized():
            return True
        for window in QApplication.topLevelWidgets():
            if (window is self or not window.isVisible() or window.isMinimized()
                    or window.windowType() == Qt.WindowType.ToolTip):
                continue
            owner = window.parentWidget()
            while owner is not None and owner is not self:
                owner = owner.parentWidget()
            if owner is self:
                return True
        return False

    # -- what a rebuild keeps -------------------------------------------------

    def _keep_the_place(self) -> None:
        """Before the pages are thrown away: what someone was doing on them,
        for the new ones (`_give_back_the_place`). A recording to a file went
        with its page, and the file stopped growing without a word."""
        bar = self.stack.currentWidget().verticalScrollBar()
        scrolled = (bar.value() / bar.maximum() if bar.maximum() else 0.0,
                    self.nav.currentRow())
        if self._scroll_tries and self._scrolled[1] == scrolled[1]:
            # Rebuilt again before the page got back to its place: that one.
            scrolled = self._scrolled
        self._place = {
            "recording": self.monitor_page.hand_over_recording(),
            "search": self.monitor_page.search.text(),
            "tab": self.benchmarks_page.tab,
            "choices": self.benchmarks_page.choices(),
            "scrolled": scrolled,
        }

    def _give_back_the_place(self) -> None:
        place, self._place = getattr(self, "_place", None), None
        if place is None:
            return
        self.monitor_page.take_over_recording(place["recording"])
        self.monitor_page.search.setText(place["search"])
        self.benchmarks_page.select_tab(place["tab"])
        self.benchmarks_page.set_choices(place["choices"])
        self._scrolled = place["scrolled"]
        self._scroll_tries = SCROLL_BACK_TRIES if self._scrolled[0] else 0
        self._scroll_range = 0
        if self._scroll_tries:
            QTimer.singleShot(SCROLL_BACK_MS, self, self._scroll_back)

    # What is left to try, where to (share, section), and how much there was
    # to scroll last time.
    _scroll_tries = 0
    _scrolled = (0.0, 0)
    _scroll_range = 0

    def _scroll_back(self) -> None:
        """To where it was, until the page has its whole height: it takes it
        a few turns of the event loop, more on a slow machine, and Sensors
        fills its tree after that. Anyone who scrolls meanwhile stays."""
        share, row = self._scrolled
        if not self._scroll_tries or self.nav.currentRow() != row:
            self._scroll_tries = 0
            return
        bar = self.stack.currentWidget().verticalScrollBar()
        if self._scroll_range and bar.value() != min(round(self._scroll_range * share),
                                                     bar.maximum()):
            self._scroll_tries = 0
            return
        if bar.maximum() and bar.maximum() == self._scroll_range:
            self._scroll_settled += 1
        else:
            self._scroll_settled = 0
        self._scroll_range = bar.maximum()
        bar.setValue(round(bar.maximum() * share))
        self._scroll_tries -= 1
        if self._scroll_settled >= SCROLL_SETTLED:
            self._scroll_tries = 0
        elif self._scroll_tries:
            QTimer.singleShot(SCROLL_BACK_MS, self, self._scroll_back)

    _scroll_settled = 0

    def select_section(self, name: str) -> bool:
        """Abre una sección por su nombre, en español o en el idioma de ahora.

        Los dos valen: un script escrito contra `--page Sensores` no puede
        dejar de funcionar porque alguien se ponga la interfaz en inglés, y
        quien la tiene en inglés espera que `--page Sensors` le sirva.

        Devuelve si la encontró. Antes no devolvía nada y el nombre que no
        casaba se iba por el desagüe sin dejar rastro: `--screenshot --page
        Rendimiento` —que entonces no era el nombre de ninguna— guardaba una
        imagen de Inicio y decía «captura guardada». Qué hacer con el fallo lo
        decide quien llama, que es el único que sabe si hay alguien delante:
        desde el menú de Inicio la clave siempre existe, y desde la línea de
        órdenes hay que parar.
        """
        row = self.section_row(name)
        if row is None:
            return False
        self.nav.setCurrentRow(row)
        self._on_section(row)
        return True

    def section_row(self, name: str) -> Optional[int]:
        """La fila del menú de una sección, por cualquiera de sus nombres."""
        buscado = name.lower()
        for row in range(self.nav.count()):
            item = self.nav.item(row)
            clave = str(item.data(ROL_SECCION) or "")
            # Los tres: lo que se ve, la clave interna y el nombre en español.
            # El tercero es el que hace que `--page Sensores` siga valiendo con
            # la interfaz en inglés, que es como está escrito en cualquier
            # script o captura de antes.
            # And the key without «nav.», in English whatever the interface
            # speaks: what the help offers (`options.PAGES`).
            nombres = {item.text().lower(), clave.lower(),
                       i18n.in_spanish(clave).lower(), clave.removeprefix("nav.").lower()}
            if buscado in nombres:
                return row
        return None

    def section_names(self) -> list[str]:
        """Los nombres de sección tal y como se ven, para poder ofrecerlos.

        Sin filtrar las escondidas a propósito: la de Batería se oculta con la
        primera lectura y esto se pregunta antes de que haya ninguna, así que
        filtrarlas aquí sería escribir código que no llega a hacer nada.
        """
        return [self.nav.item(row).text() for row in range(self.nav.count())]

    def _name_status_buttons(self) -> None:
        """What the status bar's buttons say, but for the count: the bar is
        built once, and a new language doesn't build it again."""
        self._blocked.setToolTip(_("status.blocked.tip"))
        self._copy_page_button.setText(_("app.copy_page"))
        self._copy_page_button.setToolTip(_("app.copy_page.tip"))

    def _paint_blocked(self) -> None:
        """The link to the missing data's permissions. In a narrow window,
        how many are missing alone: whole, it pushed the text beside it
        out; its tooltip says what it does."""
        missing = getattr(self, "_blocked_count", 0)
        narrow = self.width() < self.nav_hides_below()
        if missing and getattr(self, "_blocked_outdated", False):
            self._blocked.setText(_("status.blocked.outdated"))
        elif missing:
            self._blocked.setText(render.counted(
                "status.blocked.short" if narrow else "status.blocked.action", missing))
        self._blocked.setVisible(bool(missing))

    def _refresh_hint(self) -> list[str]:
        """How often it reads, and the key that freezes it. In a narrow
        window, beside the section selector, only how often: whole, it was
        cut to «Se actualiza cad…»."""
        every = f"{self.prefs.interval_s:g}"
        # «Every second», as it's said, not «every 1 s».
        if self.prefs.interval_s == 1:
            short, whole = _("status.refresh.short.second"), _("status.refresh.second")
        else:
            short = _("status.refresh.short").format(n=every)
            whole = _("status.refresh").format(n=every)
        if self.width() < self.nav_hides_below():
            return [short]
        return [whole, _("status.freeze")]

    def nav_hides_below(self) -> int:
        """The width under which the sidebar gives its room to the page. It
        grows at half the letter's pace, as the margins do: a larger letter
        needs more of the page, and a window as narrow as it allows had both."""
        growth = theme.FONT_SCALES[self._letter] - 1
        return round(NAV_HIDE_BELOW * (1 + growth / 2))

    def _sync_nav_visibility(self) -> None:
        """In a narrow window the side bar would take a third of it, so the
        section selector on top of the page takes its place."""
        # Both go with the window's middle while a theme change rebuilds it,
        # and a resize can come in between.
        if not hasattr(self, "nav_panel") or not (
                shiboken6.isValid(self.nav_panel) and shiboken6.isValid(self._compact_nav)):
            return
        roomy = self.width() >= self.nav_hides_below()
        self.nav_panel.setVisible(roomy)
        self._compact_nav.setVisible(not roomy)
        # The hint in the form for this width, at once; a message shown in
        # its place stays.
        self._paint_blocked()
        hint = getattr(self, "_hint", None)
        if hint is not None and self._status.full_text() == hint:
            self._hint = " · ".join(self._refresh_hint())
            self._status.set_full_text(self._hint)
        if not roomy:
            self._sync_compact_selection()

    def _sync_compact_selection(self) -> None:
        row = self.nav.currentRow()
        index = self._compact_nav.findData(row)
        if index >= 0 and index != self._compact_nav.currentIndex():
            self._compact_nav.blockSignals(True)
            self._compact_nav.setCurrentIndex(index)
            self._compact_nav.blockSignals(False)

    def _on_compact_nav(self, index: int) -> None:
        row = self._compact_nav.itemData(index)
        if row is not None and row != self.nav.currentRow():
            self.nav.setCurrentRow(row)

    # -- señales ------------------------------------------------------------

    def _on_section(self, row: int) -> None:
        item = self.nav.item(row)
        if item is None:
            return
        index = item.data(Qt.ItemDataRole.UserRole)
        if index is not None:
            self.stack.setCurrentIndex(index)
        self._sync_compact_selection()

    def _on_report_requested(self) -> None:
        """The full report, shown before it is saved."""
        self.open_report(send=False)

    def _on_send_report_requested(self) -> None:
        self.open_report(send=True)

    def open_report(self, send: bool, over: Optional[QWidget] = None) -> None:
        """The full report, shown before it is saved or sent. `over` is the
        dialog it is asked from: over the welcome, a dialog of the window
        would wait for the welcome to close."""
        from PySide6.QtWidgets import QMessageBox

        from .report_preview import ReportPreviewDialog

        owner = over or self
        if self._last_snapshot is None:
            QMessageBox.information(owner, _("app.report.card"), _("app.noreading"))
            return
        if self._report_preview is None:
            self._report_preview = ReportPreviewDialog(owner)
            self._report_preview.save_requested.connect(self._save_report)
            self._report_preview.send_requested.connect(self._send_report)
            self._report_preview.upload_requested.connect(self._upload_report)
            self._report_preview.permissions_requested.connect(self._on_elevation_requested)
            self._report_preview.finished.connect(self._report_preview_closed)
        elif self._report_preview.parentWidget() is not owner:
            self._report_preview.setParent(owner, self._report_preview.windowFlags())
        self._report_preview.set_sending(send)
        self._report_missing = None
        self._refresh_report_preview(self._last_snapshot)
        self._report_preview.start_annex()
        self._report_preview.show()
        self._report_preview.raise_()

    def _report_preview_closed(self, _result: int) -> None:
        """Let go of the preview and the whole report it holds: opened
        again, it is built as the first time."""
        dialog, self._report_preview = self._report_preview, None
        self._report_missing = None
        if dialog is not None:
            dialog.cancel_annex()
            dialog.deleteLater()
        self._give_back_soon.start()

    def for_the_report(self, snapshot: Snapshot) -> Snapshot:
        """The snapshot with what only the window knows: what broke in it
        (the collector's failures come in the snapshot, the interface's are
        kept here), and its looking for a new version."""
        own = self.failures.recent()
        return dataclasses.replace(snapshot, failures=(*snapshot.failures, *own),
                                   update_check=self.update_check())

    def _refresh_report_preview(self, snapshot: Snapshot) -> None:
        """Rebuild the open preview when what needs permissions changed: the
        full report is too expensive to redo on every sample."""
        dialog = self._report_preview
        if dialog is None or not (dialog.isVisible() or self._report_missing is None):
            return
        missing = len(snapshot.permission_notes)
        if missing != self._report_missing or self._report_once_more:
            from . import full_report
            self._report_once_more = ((self._report_missing is not None
                                       and missing != self._report_missing)
                                      or snapshot.first_reading)
            self._report_missing = missing
            dialog.set_report(full_report.build(self.for_the_report(snapshot), anonymous=True,
                                                inside_app=True, tracker=self._tracker), missing)
        # After the report, so «Añadir y enviar» sends it with what arrived.
        dialog.set_privileged(snapshot.privileged.connected or snapshot.privileged.already_root)

    def _report_as_it_is_now(self, to_send: bool = False) -> str:
        """The report rebuilt with the latest snapshot, shown, and its text:
        what is saved or sent is what the window knows now. The preview is
        rebuilt only when what needs permissions changes, and the power the
        helper reads arrives a sample after it connects: a report saved then
        said «Power: —» while every page showed it."""
        dialog = self._report_preview
        snapshot = self._last_snapshot
        if snapshot is not None:
            from . import full_report

            self._report_missing = len(snapshot.permission_notes)
            if dialog.sent_without and not snapshot.privileged.connected:
                # Offered when sending and declined: what the report says
                # of the permissions it lacks (`report._asked`).
                snapshot = dataclasses.replace(snapshot, privileged=dataclasses.replace(
                    snapshot.privileged, asked="sent without"))
            dialog.set_report(full_report.build(self.for_the_report(snapshot), anonymous=True,
                                                inside_app=True, tracker=self._tracker),
                              self._report_missing)
        return dialog.report(to_send=to_send)

    def _save_report(self) -> None:
        from PySide6.QtWidgets import QFileDialog, QMessageBox

        # Over the preview: it can be open over the welcome.
        dialog = self._report_preview
        sugerido = str(pathlib.Path.home() / self._report_file_name())
        destino, _filtro = QFileDialog.getSaveFileName(
            dialog, _("app.report.title"), sugerido, _("app.report.filter"))
        if not destino:
            return
        try:
            pathlib.Path(destino).write_text(self._report_as_it_is_now(), encoding="utf-8")
        except OSError as error:
            QMessageBox.warning(dialog, _("app.report.card"),
                                _("app.report.failed").format(error=render.home_path(error)))
            return
        QMessageBox.information(
            dialog, _("app.report.card"),
            _("app.report.saved").format(ruta=render.home_path(destino)),
        )

    def _report_file_name(self) -> str:
        snapshot = getattr(self, "_last_snapshot", None)
        types = snapshot.cpu.types if snapshot is not None else ()
        return render.report_file_name(types[0].brand if types else None,
                                       datetime.date.today())

    def _upload_report(self) -> None:
        """«Enviar»: the report the dialog shows, to the author, out of the
        interface's thread (rule 4)."""
        dialog = self._report_preview
        if dialog is None:
            return
        text = self._report_as_it_is_now(to_send=True)
        task = _TareaDeRed(lambda: self._upload_report_text(text), self)
        task.done.connect(self._report_uploaded)
        self._upload = (task, dialog)
        task.start()

    def _report_uploaded(self, number, error) -> None:
        upload, self._upload = self._upload, None
        dialog = self._report_preview
        if upload is None or dialog is None or upload[1] is not dialog:
            return
        if error is not None:
            code = getattr(error, "code", "connection")
            reset_at = getattr(error, "reset_at", None)
            dialog.set_upload_failed(
                render.upload_reason(code, reset_at, getattr(error, "status", None)),
                report_upload.retry_from(code, reset_at))
            return
        dialog.set_uploaded(number)
        self.report_answered()

    def _send_report(self) -> None:
        """Saved in the data folder, copied, and Discord opened: the person
        pastes it there. Nothing is sent from here."""
        from PySide6.QtWidgets import QMessageBox

        from .. import history

        dialog = self._report_preview
        text = self._report_as_it_is_now()
        path = history.reports_dir() / self._report_file_name()
        # Sent twice the same day, the first one stays.
        copy = 1
        while path.exists():
            copy += 1
            path = path.with_name(f"{self._report_file_name()[:-3]}-{copy}.md")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        except OSError as error:
            QMessageBox.warning(dialog, _("app.report.card"),
                                _("app.report.failed").format(error=render.home_path(error)))
            return
        QApplication.clipboard().setText(text)
        system_env.open_path(COMMUNITY_URL)
        self.report_answered()
        QMessageBox.information(dialog, _("app.report.card"),
                                _("app.report.sent").format(ruta=render.home_path(path)))

    def _tarjeta(self):
        """La imagen del equipo, o None si todavía no hay lectura."""
        from PySide6.QtWidgets import QMessageBox

        from . import tarjeta

        if self._last_snapshot is None:
            QMessageBox.information(self, _("share.button.copy"),
                                    _("app.noreading"))
            return None
        # Anónima siempre desde la ventana: esto se hace para pegarlo en un
        # sitio público, y una casilla de «incluir mis datos» solo sirve para
        # que alguien la deje marcada sin querer. Quien los necesite tiene el
        # informe con `--with-identifiers`.
        return tarjeta.dibujar(self._last_snapshot, self._palette)

    def page_as_text(self) -> Optional[str]:
        """The page in sight as the report writes it, always anonymous: the
        machine's name, the user and the addresses go as in every report.
        None before the first reading, and on Settings, which holds
        preferences and no hardware."""
        from . import full_report

        snapshot = self._last_snapshot
        index = self.stack.currentIndex()
        if snapshot is None or not 0 <= index < len(SECTIONS):
            return None
        key = SECTIONS[index][0]
        if key in full_report.FUERA:
            return None
        return full_report.build(self.for_the_report(snapshot),
                                 sections=[key.split(".", 1)[1]], anonymous=True,
                                 inside_app=True, tracker=self._tracker)

    def copy_page_as_text(self) -> None:
        """To the clipboard, which is how it ends up in a chat."""
        text = self.page_as_text()
        if text is None:
            return
        QApplication.clipboard().setText(text)
        self.say(_("app.copy_page.done"))

    def _sync_copy_page(self, index: int) -> None:
        from .full_report import FUERA

        self._copy_page_button.setVisible(0 <= index < len(SECTIONS)
                                   and SECTIONS[index][0] not in FUERA)

    def _on_share_copy(self) -> None:
        """Al portapapeles, que es como acaba en un chat.

        Guardar un archivo para luego buscarlo y arrastrarlo son tres pasos
        para algo que se hace con un Ctrl+V.
        """
        imagen = self._tarjeta()
        if imagen is None:
            return
        QApplication.clipboard().setPixmap(imagen)
        self.say(_("share.copied"))

    def _on_share_save(self) -> None:
        from PySide6.QtWidgets import QFileDialog, QMessageBox

        imagen = self._tarjeta()
        if imagen is None:
            return
        sugerido = str(pathlib.Path.home() / "mi-equipo-silux.png")
        destino, _filtro = QFileDialog.getSaveFileName(
            self, _("share.dialog"), sugerido, "PNG (*.png)")
        if not destino:
            return
        if not imagen.save(destino, "PNG"):
            QMessageBox.warning(self, _("share.dialog"), _("share.failed"))
            return
        QMessageBox.information(self, _("share.dialog"),
                                _("share.saved").format(ruta=render.home_path(destino)))

    def _on_network_unit(self, unidad: str) -> None:
        """El conmutador de bytes/bits de la pestaña de Red."""
        from dataclasses import replace

        self._on_preferences(replace(self.prefs, network_unit=unidad))

    # -- actualizaciones -----------------------------------------------------

    def _relaunch(self, path: str) -> None:
        """Closes this window and opens Silux from where it was moved.

        Closed first, so its preferences are saved before the new one reads
        them. The new one in its own session, so it does not go with this
        process, and without what this AppImage's mount added to the
        environment.
        """
        if not self.close():
            return
        try:
            subprocess.Popen([path], env=desktop.relaunch_environment(
                system_env.system_environment()),
                             cwd=str(pathlib.Path.home()), start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError as error:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(None, _("settings.shortcut.create.title"),
                                _("settings.shortcut.reopen.failed").format(
                                    ruta=render.home_path(path), error=error))

    def buscar_actualizacion(self) -> None:
        """Pregunta a GitHub por la última versión, fuera de este hilo."""
        if self._tarea_de_red is not None and self._tarea_de_red.isRunning():
            return
        if updates.is_trial():
            self.settings_page.set_update_status(_("updates.trial"))
            return
        self.settings_page.set_update_status(_("updates.checking"), buscando=True)
        self._lanzar(self._buscar_version, self._buscada)

    def _lanzar(self, funcion, al_acabar) -> None:
        tarea = _TareaDeRed(funcion, self)
        tarea.done.connect(al_acabar)
        self._tarea_de_red = tarea
        tarea.start()

    @staticmethod
    def _motivo(error, installing: bool = False) -> str:
        """Why checking, or installing, failed."""
        # Anything that isn't an `UpdateError` is ours, not the network's.
        reason = render.update_reason(getattr(error, "code", "connection"),
                                      getattr(error, "reset_at", None),
                                      getattr(error, "status", None))
        if installing:
            return _("updates.error.install").format(motivo=reason)
        return _("updates.error").format(motivo=reason)

    def _buscada(self, release, error) -> None:
        self._last_check = {"at_s": time.time()}
        if error is not None:
            self._last_check.update(
                found="error", code=getattr(error, "code", "connection"),
                detail=str(error) or type(error).__name__,
                reset_at_s=getattr(error, "reset_at", None), status=getattr(error, "status", None))
            self.settings_page.set_update_status(self._motivo(error))
            return
        if release is not None:
            self._last_check["version"] = release.version_text
        if updates.is_newer(release) and not release.for_this_copy:
            # Published for others: nothing to offer, and nothing to download.
            self._last_check["found"] = "elsewhere"
            self._version_nueva = None
            self.settings_page.set_update_status(
                _("updates.elsewhere").format(version=render.version(release.version_text)))
        elif updates.is_newer(release):
            self._last_check["found"] = "newer"
            self._version_nueva = release
            self.settings_page.set_update_status(
                _("updates.available").format(version=render.version(release.version_text)))
        elif updates.is_current(release):
            self._last_check["found"] = "current"
            self.settings_page.set_update_status(
                _("updates.latest").format(version=render.version(__version__)))
        else:
            self._last_check["found"] = "none" if release is None else "ahead"
            self.settings_page.set_update_status(_("updates.none"))
        self._pintar_version_nueva()

    def update_check(self) -> UpdateCheck:
        """What the report says about looking for a new version."""
        if updates.is_trial():
            return UpdateCheck(at_start=False, runs="trial")
        if updates.replaceable_path() is not None:
            runs = "appimage"
        else:
            runs = "readonly" if updates.own_appimage() is not None else "source"
        return UpdateCheck(at_start=self.prefs.check_updates, runs=runs, **self._last_check)

    def _pintar_version_nueva(self) -> None:
        """The new version's button in the bar and in Settings. While one is
        being installed, both say so and can't be pressed, also once a theme,
        a language or folding the bar has written them anew."""
        nueva = getattr(self, "_version_nueva", None)
        installing = getattr(self, "_installing", None)
        folded = self._nav_delegate.folded
        text = None
        if installing is not None:
            text = _("updates.downloading").format(
                version=render.version(installing.version_text))
            self.update_button.setText("↑" if folded else text)
        elif nueva is not None:
            text = _("updates.button").format(version=render.version(nueva.version_text))
            # In the bar, two words that fit on one line («Actualizar a
            # 2026.12.24» took two); folded, an arrow. The version, on hover.
            self.update_button.setText("↑" if folded else _("updates.button.short"))
        if text is not None:
            self.update_button.setToolTip(text)
        self.update_button.setEnabled(installing is None)
        self.update_button.setVisible(text is not None)
        if hasattr(self, "report_notice"):
            self._paint_foot()
        # Called while the pages are rebuilt too, before the new Settings.
        page = getattr(self, "settings_page", None)
        if page is not None and shiboken6.isValid(page):
            page.set_new_version(text, enabled=installing is None)

    def show_updates(self) -> None:
        """Settings, scrolled down to its updates."""
        self.select_section("Ajustes")
        # Once the page is laid out at the window's size.
        QTimer.singleShot(0, self, self._scroll_to_updates)

    def _scroll_to_updates(self) -> None:
        if shiboken6.isValid(self.settings_page):
            self.settings_page.show_updates()

    def _actualizar(self) -> None:
        """«Actualizar»: si esta copia se puede sustituir, se baja y se cambia."""
        from PySide6.QtWidgets import QMessageBox
        nueva = self._version_nueva
        if nueva is None or self._installing is not None:
            return
        ruta = updates.replaceable_path()
        if ruta is None:
            motivo = (_("updates.reason.readonly") if updates.own_appimage() is not None
                      else _("updates.reason.source"))
            QMessageBox.information(self, _("settings.group.updates"),
                                    _("updates.manual").format(motivo=motivo, url=nueva.url))
            return
        self._installing = nueva
        self._pintar_version_nueva()
        self._lanzar(lambda: self._instalar_version(nueva, ruta), self._instalada)

    def _instalada(self, ruta, error) -> None:
        from PySide6.QtWidgets import QMessageBox

        from .dialogs import UpdatedDialog
        installed, self._installing = self._installing, None
        if installed is None:
            # The window closed meanwhile (`closeEvent`): nothing opens over it.
            return
        if error is not None:
            self._pintar_version_nueva()
            QMessageBox.warning(self, _("settings.group.updates"),
                                self._motivo(error, installing=True))
            return
        self._version_nueva = None
        self._pintar_version_nueva()
        dialog = UpdatedDialog(installed.version_text, application_icon(), self)
        dialog.exec()
        if dialog.wants_restart():
            self._restarting = (installed, ruta)
            self._lanzar(lambda: updates.why_not_starting(ruta), self._restart)

    def _restart(self, wrong: Optional[str], error) -> None:
        """The new copy in this one's place, if it starts; if not, this one
        goes on and says so."""
        from PySide6.QtWidgets import QMessageBox

        from ..system_env import system_environment
        restarting, self._restarting = self._restarting, None
        if restarting is None:
            # The window closed meanwhile (`closeEvent`).
            return
        installed, path = restarting
        if error is not None or wrong is not None:
            box = QMessageBox(QMessageBox.Icon.Warning, _("settings.group.updates"),
                              _("updates.error.restart").format(
                                  version=render.version(installed.version_text),
                                  current=render.version(__version__),
                                  url=f"{updates.RELEASES_URL}/tag/{__version__}",
                                  reason=wrong or str(error)),
                              QMessageBox.StandardButton.Ok, self)
            # The address, to be copied.
            box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            box.exec()
            return
        # The new copy takes this process's place, and nothing of this one
        # runs after it: closed first, it keeps what closing keeps (its size,
        # the folded bar, the history's last minutes).
        self.close()
        try:
            # The same path: the menu entry points to it and is still good.
            # Fresh, as if launched from the menu: the new copy mounts at
            # another path and its AppRun adds its own.
            logfile.flush()
            os.execve(str(path), [str(path), *sys.argv[1:]], system_environment())
        except OSError as failed:
            # It started a moment ago; this window is gone, but not in silence.
            QMessageBox.warning(None, _("settings.group.updates"),
                                _("updates.error.install").format(
                                    motivo=failed.strerror or str(failed)))

    def _on_preferences(self, prefs: Preferences, from_settings: bool = False) -> None:
        from dataclasses import replace

        previous = self.prefs
        self.prefs = prefs
        self._guardar(prefs)
        # From the welcome, Settings hears of it too. From Settings, its
        # controls already say it: handed back, the number box being typed
        # in was rewritten («2» to «2.0 s») and «2.5» couldn't be typed.
        if not from_settings and self._settings_alive():
            self.settings_page.kept_from_elsewhere(prefs)
        if getattr(self, "_welcome", None) is not None:
            # The welcome isn't modal, so a choice can come from Settings
            # while it is open, and its copy would undo it. After the
            # signal that brought it: the combo that sent it goes too.
            QTimer.singleShot(0, self, self._rebuild_welcome)

        if prefs.interval_ms != previous.interval_ms and hasattr(self, "sampler"):
            self.sampler.set_interval(prefs.interval_ms)
        if prefs.interval_ms != previous.interval_ms:
            self._forget_history_view()
            for view in self._history_views.values():
                view.set_interval(prefs.interval_s)

        if prefs.fluid_charts != previous.fluid_charts:
            self._aplicar_fluidez()

        if prefs.history_on != previous.history_on:
            self._turn_history(prefs.history_on)

        if prefs.history_keeps != previous.history_keeps and self._history_store is not None:
            self._history_store.set_keeps(prefs.history_keeps)

        if prefs.language != previous.language:
            # Reconstruir la interfaz entera es lo que ya se hace al cambiar de
            # tema o de densidad, y aquí resuelve lo mismo de una vez: los
            # títulos y las etiquetas se ponen al montar cada página, así que
            # no hay forma de retraducirlos sin volver a montarlas.
            i18n.set_language(prefs.language)
            self._name_status_buttons()
            # What is read once was written in the language of then, its
            # notices and why something is missing among it.
            self.sampler.refresh_static()

        appearance_changed = ((prefs.theme, prefs.accent, prefs.density, prefs.font_scale)
                              != (previous.theme, previous.accent, previous.density,
                                  previous.font_scale))
        content_changed = (prefs.temperature_unit, prefs.network_unit) != (
            previous.temperature_unit, previous.network_unit)
        # What the window keeps of how it was left: only «Restablecer» changes
        # it from here. The pages read it when built, so they are built anew.
        # Both sides normalized: Settings and the welcome send theirs so, and
        # the window keeps what its pages gave (a hidden column's 0 width,
        # normalized to 30), which looked like a change every time.
        def layout(p: Preferences) -> tuple:
            p = p.normalized()
            return (p.nav_folded, p.storage_disk, p.sensor_pinned, p.sensor_collapsed,
                    p.sensor_expanded, p.sensor_curves, p.sensor_columns)

        layout_changed = layout(prefs) != layout(previous)

        if (prefs.density, prefs.font_scale) != (previous.density, previous.font_scale):
            # Los anchos guardados se midieron con otra tipografía y otro
            # espaciado; conservarlos deja columnas que no encajan.
            self._keep_prefs(replace(self.prefs, sensor_columns=()))

        if appearance_changed:
            if self._sent_from_a_page():
                # The control that sent it is on a page this change deletes,
                # and nothing can be deleted inside its own signal.
                if not self._appearance_pending:
                    self._appearance_pending = True
                    QTimer.singleShot(0, self, self._apply_appearance)
            else:
                self._apply_appearance()
        elif content_changed or layout_changed or prefs.language != previous.language:
            self._build_ui()
        elif prefs.show_all_features != previous.show_all_features:
            # Only CPU's instruction list changes: rebuilding every page
            # also sent Settings back to its top.
            self.cpu_page.set_preferences(prefs)
            self._atrasadas.add(self.cpu_page)
            self._poner_al_dia()

    def _letting_go_of_the_pages(self) -> None:
        """Before the pages are thrown away: what was frozen can be collected
        again (frozen, a cycle is never freed), and malloc gives back what
        they held once they are gone. What moves on them goes with them: the
        next sample finds what moves on the new ones."""
        self._animables = []
        if gc.get_freeze_count():
            gc.unfreeze()
            self._freeze_pending = True
        self._give_back_soon.start()

    def _give_back(self) -> None:
        # Not while a test runs: the CPU test's threads allocate in this
        # process, and trimming takes every arena's lock.
        if self.benchmarks_page.running() is None:
            heap.give_back()

    def freeze_after_the_first_sample(self) -> None:
        """What the window holds once it has its first sample is there for
        the whole session: frozen, the collector stops looking through it at
        every full pass. Asked by `main`, not by the tests' windows."""
        self._freeze_pending = True

    def _sent_from_a_page(self) -> bool:
        sender = self.sender()
        central = self.centralWidget()
        return (isinstance(sender, QWidget) and central is not None
                and (sender is central or central.isAncestorOf(sender)))

    def _apply_appearance(self) -> None:
        """The theme, density or font, applied. Qt repolishes every widget
        alive when the style sheet changes, so the old pages go first:
        polishing them just before throwing them away took four fifths of
        the change."""
        self._appearance_pending = False
        self._keep_the_place()
        self._letting_go_of_the_pages()
        row = self.nav.currentRow()
        self.settings_page.wait_for_tasks()
        self._letter = theme.letter_size(self.prefs.font_scale, self.width(), self.height(),
                                         self._letter)
        self.setUpdatesEnabled(False)
        try:
            old = self.centralWidget()
            if old is not None:
                shiboken6.delete(old)
            self._palette = theme.apply(QApplication.instance(), self.prefs.theme,
                                        self.prefs.density, self._letter,
                                        self.prefs.accent)
            self._build_ui(current_row=row)
        finally:
            self.setUpdatesEnabled(True)
        self._show_saved()

    def _aplicar_fluidez(self) -> None:
        """Smooth motion on or off: the charts, the bars and the marks that
        slide (`widgets.Glide`)."""
        from .widgets import Deslizador
        Deslizador.fluido = bool(self.prefs.fluid_charts)
        Glide.on = bool(self.prefs.fluid_charts)
        if self.prefs.fluid_charts and not self._congelado:
            self._animables = self._graficas(solo_visibles=True)
            self._latir_si_hace_falta()
        else:
            self._latido.stop()
            # Sin animación, cada gráfica se queda en su sitio definitivo.
            for grafica in self._graficas():
                grafica.advance(1.0)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        # El `QWindow` existe desde que se enseña: ahí llega cuándo el
        # compositor vuelve a enseñarla (al restaurarla o al volver a su
        # escritorio), y es cuando se pone al día lo que se dejó de pintar.
        ventana = self.windowHandle()
        if ventana is not None and not getattr(self, "_escucha_exposicion", False):
            ventana.installEventFilter(self)
            self._escucha_exposicion = True

    def eventFilter(self, objeto, evento) -> bool:  # noqa: N802
        if evento.type() == QEvent.Type.Expose and objeto is self.windowHandle():
            # Después de que Qt la marque expuesta, no durante.
            self._al_exponer.start()
        return super().eventFilter(objeto, evento)

    def _al_volver_a_verse(self) -> None:
        if self._expuesta():
            self._se_ha_visto = True
            self._poner_al_dia()
            self._latir_si_hace_falta()
        else:
            self._give_back_soon.start()

    def _latir_si_hace_falta(self) -> None:
        """El temporizador late solo si hay algo que mover y se ve.

        En una página sin gráficas ni barras, o con la ventana minimizada o en
        otro escritorio, latía treinta veces por segundo para nada: 1,8 puntos
        de un núcleo en Placa base y uno escondida. Se vuelve a encender con
        la muestra siguiente si hace falta.
        """
        hace_falta = (self.prefs.fluid_charts and not self._congelado
                      and bool(self._animables) and self._expuesta())
        if hace_falta and not self._latido.isActive():
            self._latido.start()
        elif not hace_falta and self._latido.isActive():
            self._latido.stop()

    def _expuesta(self) -> bool:
        """Si algo de la ventana llega a la pantalla. Minimizada o en otro
        escritorio, el compositor la deja de enseñar y Qt no pinta nada."""
        ventana = self.windowHandle()
        return ventana is not None and ventana.isExposed()

    def _graficas(self, solo_visibles: bool = False):
        """Lo que se desliza: las gráficas y las barras de la ventana; lo de
        las páginas cerradas no cuenta.

        Qt no repinta un widget oculto, así que avisarlas es gasto tonto: de
        las dieciséis gráficas que hay montadas, en pantalla no llegan a cinco.
        Una barra oculta se queda donde iba, y se pone en su sitio con la
        muestra siguiente.

        Las visibles se buscan solo en la página abierta, y ninguna con la
        ventana escondida: recorrer los casi dos mil widgets de la ventana
        eran 3 ms por muestreo, dos tercios de lo que tarda en repartirse.
        """
        from .corematrix import CoreMatrix
        from .widgets import LevelBar, StackedBar
        donde = self
        if solo_visibles:
            if self._escondida() or self.stack.currentWidget() is None:
                return []
            donde = self.stack.currentWidget()
        graficas = [w for clase in (*GLIDING, LevelBar, StackedBar, CoreMatrix)
                    for w in donde.findChildren(clase)]
        return [g for g in graficas if g.isVisible()] if solo_visibles else graficas

    def _avanzar_graficas(self) -> None:
        if self._congelado or not self._desde_la_muestra.isValid():
            return
        if not self._expuesta():
            self._latido.stop()
            return
        phase = self._desde_la_muestra.elapsed() / max(1.0, self._intervalo_real)
        # The list is made once per sample (`_on_sample`), not at every beat:
        # searching all the window's widgets thirty times a second cost more
        # than painting.
        bars_moving = charts_moving = gone = False
        for animated in self._animables:
            # The list is from the last sample, and a widget can go before
            # the next one: a rebuild, a part that leaves, the full report
            # flushing what was pending deletion. Its chart is no more.
            if not shiboken6.isValid(animated):
                gone = True
                continue
            if not animated.advance(phase):
                continue
            if isinstance(animated, GLIDING):
                charts_moving = True
            else:
                bars_moving = True
        if gone:
            self._animables = [a for a in self._animables if shiboken6.isValid(a)]
        if not (bars_moving or charts_moving):
            # Everything is where it goes: until the next sample, which
            # starts it again, every frame would repeat the last one.
            self._latido.stop()
            return
        self._ritmo(bars_moving)

    def _ritmo(self, barras_en_marcha: bool) -> None:
        """El de la pantalla mientras una barra se mueve; si no, el de las
        gráficas, que piden mucho menos."""
        intervalo = self._fotograma_ms if barras_en_marcha else LATIDO_GRAFICAS_MS
        if self._latido.interval() != intervalo:
            self._latido.setInterval(intervalo)

    def _medir_fotograma(self) -> int:
        """Lo que dura un fotograma de la pantalla donde está la ventana:
        animar más deprisa de lo que la pantalla enseña es dibujar para nadie."""
        pantalla = screen_of(self)
        hercios = pantalla.refreshRate() if pantalla is not None else 0.0
        if not hercios or hercios <= 1.0:
            hercios = 60.0
        return max(FOTOGRAMA_MINIMO_MS, round(1000.0 / hercios))

    def alternar_congelado(self) -> None:
        """Para lo que se pinta, para poder leer un pico antes de que se vaya.

        La recolección sigue: los mínimos y máximos de Sensores y la grabación
        a CSV no se pierden por mirar; las curvas y su historial, sí. Al
        soltar, la ventana se pone al día con la muestra que haya.
        """
        self._congelado = not self._congelado
        self._aplicar_fluidez()
        if self._congelado:
            self._status.set_full_text(
                _("app.frozen"))
        elif self._last_snapshot is not None:
            self._on_sample(self._last_snapshot)

    def _on_sample(self, snapshot: Snapshot) -> None:

        self._last_snapshot = snapshot
        # Before the freeze below: a test under way keeps its conditions.
        self._cpu_run.take(snapshot)
        # On battery, the history is written every ten minutes.
        if self._history_store is not None:
            self._history_store.set_on_battery(any(
                battery.status == "bat.status.discharging" for battery in snapshot.batteries))
        transcurrido = (self._desde_la_muestra.restart()
                        if self._desde_la_muestra.isValid()
                        else self._desde_la_muestra.start() or 0)
        if transcurrido and 0 < transcurrido < 60_000:
            # Media corrida: un muestreo lento suelto no descoloca el ritmo,
            # pero si el equipo se pone en serio la animación lo sigue.
            self._intervalo_real = (self._intervalo_real * 3 + transcurrido) / 4
        if self._congelado:
            # Sensors' minimums, maximums and means, and the file being
            # recorded, take every sample: none of it moves what is looked
            # at. The charts' curves and their history do stop, since a
            # curve can't take a point without moving.
            try:
                self.monitor_page.record(snapshot)
            except Exception as exc:  # noqa: BLE001
                self.failures.caught(exc)
            return
        for boton in (self.memory_page.elevation_button,
                      self.board_page.elevation_button,
                      self.storage_page.elevation_button,
                      self.benchmarks_page.memory_tab.share_button,
                      self.settings_page.permission_button):
            if not boton.isEnabled():
                boton.setEnabled(True)
                boton.setText(_("perm.read.button"))
        # Graphics' live in its notices: after a cancelled window they stayed
        # disabled, «Esperando autorización…», until the notice was rebuilt.
        for boton in self.graphics_page.elevation_buttons:
            if not boton.isEnabled():
                boton.setEnabled(True)
                boton.setText(_("perm.read.button"))
        self.home_page.permission_notice.set_waiting(False)
        self._distribute(snapshot)
        if self._freeze_pending:
            self._freeze_pending = False
            gc.collect()
            gc.freeze()
        self._refresh_report_preview(snapshot)
        self._animables = (self._graficas(solo_visibles=True)
                           if self.prefs.fluid_charts else [])
        self._latir_si_hace_falta()
        if self._latido.isActive():
            # Las barras acaban de recibir su dato: los fotogramas siguientes,
            # al ritmo de la pantalla, que puede haber cambiado si la ventana
            # pasó a otra.
            self._fotograma_ms = self._medir_fotograma()
            self._ritmo(True)

        # La pista del atajo va aquí porque es donde se mira sin buscar. Un
        # atajo que no se ve en ningún sitio no existe para quien no lo sabe.
        partes = self._refresh_hint()
        # El plural va bien puesto: «1 dato(s)» delataba que nadie lo había
        # mirado, en un programa cuyo argumento es que los datos están
        # cuidados. Y ya no es texto suelto: el mismo renglón es el botón que
        # los pide, porque quien lee que falta algo es quien quiere arreglarlo.
        #
        # Se cuenta lo mismo que en el aviso de Inicio: lo que el ayudante
        # sabe leer en este equipo. El enlace sigue aquí aunque el aviso se
        # haya quitado para siempre; es lo que queda para darlos después.
        self._blocked_count = len(snapshot.permission_notes)
        self._blocked_outdated = snapshot.privileged.outdated
        self._paint_blocked()
        # Ni la cuenta de sensores ni la lista de fuentes (`cppc, cpuid,
        # dmi…`): es jerga del programa, se cortaba en compacto, y quien la
        # necesita la tiene en el informe.
        self._hint = " · ".join(partes)
        if not self._status_message.isActive():
            self._status.set_full_text(self._hint)

    def _module_pages(self) -> list:
        return [self.cpu_page, self.monitor_page, self.storage_page, self.memory_page]

    def _on_module_load(self, module: str) -> None:
        # The same module may be offered on two pages: both say it's loading.
        for page in self._module_pages():
            page.module_notices.loading(module)
        self.sampler.request_module_load(module)

    def _on_module_loaded(self, module: str, error) -> None:
        for page in self._module_pages():
            page.module_notices.finished(module, error)

    def _show_all_features(self, everything: bool) -> None:
        """«Ver todas» or «Solo las que importan» on the CPU page: kept with
        the preferences, and the list redone."""
        from dataclasses import replace

        # `_on_preferences` hands it to Settings.
        self._on_preferences(replace(self.prefs, show_all_features=everything))

    def _on_elevation_requested(self) -> None:
        """El usuario ha pedido los datos que exigen privilegios.

        Con el ayudante y su regla puestos y al día, la ventana de la
        contraseña dice con nuestras palabras qué se lee, y se piden sin más.
        Sin ellos, polkit enseña la orden de `python3` con código dentro, y
        eso no se le pone delante a nadie sin avisar: antes se abre «Qué pasa
        al dar permisos», que lo cuenta y ofrece «Para siempre».
        """
        from ..privileged.client import PrivilegedClient

        if self._last_snapshot is not None and self._last_snapshot.privileged.outdated:
            # Every padlock and button says «update the helper»: that is what
            # it does, with no notice first.
            self._on_permanent_requested()
        elif PrivilegedClient.installed() and PrivilegedClient.up_to_date():
            self._elevar()
        else:
            self._explicar_permisos()

    def _elevar(self) -> None:
        """Pide los permisos ya, sin más avisos.

        Solo se deja la petición apuntada: el diálogo de autenticación lo abre
        el hilo de muestreo, que puede bloquear sin congelar la ventana. Se le
        da un toque para que no haya que esperar al siguiente intervalo.
        """
        # Todos los botones piden lo mismo y se lanza un solo ayudante, así
        # que todos se quedan esperando a la vez. Los de Gráficos van dentro
        # del aviso y nacen y mueren con él, así que se preguntan cada vez.
        for boton in [self.memory_page.elevation_button,
                      self.board_page.elevation_button,
                      self.storage_page.elevation_button,
                      self.benchmarks_page.memory_tab.share_button,
                      self.settings_page.permission_button,
                      *self.graphics_page.elevation_buttons]:
            boton.setEnabled(False)
            boton.setText(_("perm.waiting"))
        self.home_page.permission_notice.set_waiting(True)
        self.sampler.request_elevation()

    # -- permiso permanente -------------------------------------------------

    def _botones_permanentes(self) -> list:
        return [self.memory_page.permanent_button,
                self.storage_page.permanent_button]

    def _refrescar_botones_permanentes(self) -> None:
        """Un botón que no hace nada es peor que ninguno: si ya está puesto,
        se va."""
        from ..privileged.client import PrivilegedClient

        # Y vuelve cuando el que está puesto no es el de este programa: ahí
        # el botón no sobra, es lo que sustituye un ayudante que se quedó
        # atrás. Mientras no se pulse, el archivo viejo sigue en el sistema
        # siendo de root y con su acción de polkit apuntándole.
        #
        # Solo entonces. Darlos para siempre por primera vez se ofrece en
        # «Qué hace esto», que es donde se explica: aquí el botón («No volver
        # a pedirla») se leía como una tercera forma de apartar el aviso, al
        # lado de «Ahora no» y «No volver a mostrar».
        for boton in self._botones_permanentes():
            boton.setVisible(PrivilegedClient.needs_reinstall())
            boton.setText(_("perm.replace.button"))

    def _on_permanent_requested(self) -> None:
        """Instala el ayudante en el sistema con su propia acción de polkit.

        Va por `pkexec` como todo lo demás. A partir de ahí, la ventana de la
        contraseña dice qué se lee; la contraseña se sigue pidiendo al dar
        permisos.
        No va en el hilo de muestreo porque esto no lee hardware: copia dos
        archivos y termina. Pero tampoco se espera aquí: mientras alguien
        escribe la contraseña, la ventana tiene que seguir pintando.
        """
        from ..privileged.client import PrivilegedClient
        from .background import BackgroundCommand

        if self._instalacion is not None:
            return                          # ya hay un diálogo abierto
        if PrivilegedClient.install_blocked() is not None:
            # Where /usr can't be written nothing installs, and an outdated
            # helper hid every other button: «What does this do» offers
            # this time and says why.
            self._explicar_permisos()
            return
        for boton in self._botones_permanentes():
            boton.setEnabled(False)
            boton.setText(_("perm.installing"))

        try:
            orden, ayudante = self._orden_de_instalacion()
        except (OSError, RuntimeError) as exc:
            self._aviso_permanente(
                _("perm.install.failed").format(error=exc))
            return
        # El ayudante va por la tubería y no por una ruta: el porqué está en
        # `instalar.instalar`, que es quien lo recibe.
        self._instalacion = BackgroundCommand(orden, stdin=ayudante, timeout=180)
        self._instalacion.done.connect(self._instalacion_terminada)
        self._instalacion.start()

    def _instalacion_terminada(self, resultado) -> None:
        orden, self._instalacion = self._instalacion, None
        if orden is not None:
            orden.wait()
        if resultado.error is not None:
            self._aviso_permanente(
                _("perm.install.failed").format(error=resultado.error))
            return

        if resultado.returncode != 0:
            # 126 y 127 son «el usuario canceló» y «no autorizado»: eso no es
            # un fallo del que haya que informar como si algo se hubiera roto.
            if resultado.returncode not in (126, 127):
                from ..privileged import instalar

                # By its exit code, in the user's language: what the installer
                # wrote is for whoever runs it by hand, in Spanish, and a
                # traceback's last line is no message («OSError: [Errno 30]…»).
                if resultado.returncode == instalar.EXIT_READ_ONLY:
                    said = _("perm.readonly")
                elif resultado.returncode == instalar.EXIT_NO_PYTHON:
                    said = _("perm.install.failed").format(error=_("perm.nopython.install"))
                else:
                    said = _("perm.install.notdone")
                self._aviso_permanente(said)
            self._restaurar_botones_permanentes()
            return

        self._refrescar_botones_permanentes()
        # What the helper's state changes is read once: read it again.
        self.sampler.refresh_static()
        if self._last_snapshot is not None:
            self.settings_page.set_privileges(self._last_snapshot)
        self._status.set_full_text(
            _("perm.installed"))

    def _quitar_ayudante(self) -> None:
        """Borra el ayudante instalado y su regla, como root, tras preguntar.

        Es `instalar.py --uninstall` por la misma vía que la instalación:
        el guion por `argv`, sin ninguna ruta que el usuario pueda reescribir.
        Lo que ya esté leyendo con permisos sigue hasta cerrar Silux.
        """
        from .background import BackgroundCommand
        from .dialogs import confirm

        if self._instalacion is not None:
            return
        if not confirm(self, _("settings.perm.remove.confirm"), _("settings.perm.remove.ask"),
                       _("settings.perm.remove.do")):
            return
        try:
            orden = self._orden_de_desinstalacion()
        except (OSError, RuntimeError) as exc:
            self._aviso_permanente(_("perm.install.failed").format(error=exc))
            return
        self.settings_page.remove_helper_button.setEnabled(False)
        self._instalacion = BackgroundCommand(orden, timeout=180)
        self._instalacion.done.connect(self._desinstalacion_terminada)
        self._instalacion.start()

    def _desinstalacion_terminada(self, resultado) -> None:
        orden, self._instalacion = self._instalacion, None
        if orden is not None:
            orden.wait()
        self.settings_page.remove_helper_button.setEnabled(True)
        if resultado.error is not None:
            self._aviso_permanente(_("perm.install.failed").format(error=resultado.error))
            return
        if resultado.returncode != 0:
            if resultado.returncode not in (126, 127):
                self._aviso_permanente(
                    (resultado.stderr or "").strip().splitlines()[-1:] or [_("perm.failed")])
            return
        self._helper_is_gone()
        self._status.set_full_text(_("settings.perm.removed"))

    def _helper_is_gone(self) -> None:
        self._refrescar_botones_permanentes()
        # What the helper's state changes is read once: read it again.
        self.sampler.refresh_static()
        if self._last_snapshot is not None:
            self.settings_page.set_privileges(self._last_snapshot)

    # -- removing Silux -----------------------------------------------------

    def _cant_uninstall_now(self, helper_gone: bool = False) -> bool:
        """Said, and nothing is removed: another Silux window is open, which
        would go on writing what was removed, or lose it without notice; or
        an update is, whose download would put the program back."""
        from PySide6.QtWidgets import QMessageBox

        from .. import presence

        store = self._history_store
        if self._installing is not None:
            said = _("uninstall.updating")
        elif presence.others(writes_history=store is not None and store.holds_lock):
            said = _("uninstall.open")
        else:
            return False
        if helper_gone:
            said = f"{_('uninstall.done').format(items=_uninstall_items(['helper']))}\n{said}"
        QMessageBox.information(self, _("uninstall.title"), said)
        return True

    def _uninstall_silux(self) -> None:
        """Asks what to remove. What Silux can't be open for waits until it
        has closed (`_run`); the rest goes at once and it stays open. The
        helper goes first, since its password can be refused, and then
        nothing is removed."""
        from .. import desktop, uninstall
        from ..privileged.client import PrivilegedClient
        from .background import BackgroundCommand
        from .dialogs import UninstallDialog

        if self._instalacion is not None or self._cant_uninstall_now():
            return
        left = PrivilegedClient.leftover()
        helper = PrivilegedClient.installed() or (
            left is not None and PrivilegedClient.leftover_removable(left))
        dialog = UninstallDialog(updates.own_appimage(), helper, self,
                                 shortcuts=desktop.shortcuts(), saved=uninstall.saved(),
                                 other_copy=desktop.other_copy())
        accepted = dialog.exec() == UninstallDialog.DialogCode.Accepted
        choices = dialog.choices()
        dialog.deleteLater()
        # Asked again: another may have opened with the question on screen.
        if not accepted or self._cant_uninstall_now():
            return
        if not choices.helper:
            self._leave_uninstalled(choices)
            return
        try:
            command = self._orden_de_desinstalacion()
        except (OSError, RuntimeError) as exc:
            self._aviso_permanente(_("perm.install.failed").format(error=exc))
            return
        self._pending_uninstall = choices
        self._instalacion = BackgroundCommand(command, timeout=180)
        self._instalacion.done.connect(self._helper_gone_for_uninstall)
        self._instalacion.start()

    def _helper_gone_for_uninstall(self, result) -> None:
        command, self._instalacion = self._instalacion, None
        if command is not None:
            command.wait()
        choices, self._pending_uninstall = self._pending_uninstall, None
        if result.error is not None or result.returncode != 0:
            # 126 and 127 are the user cancelling the password.
            if result.error is not None or result.returncode not in (126, 127):
                self._aviso_permanente(_("uninstall.helper.failed"))
            return
        self._helper_is_gone()
        # The password can take minutes.
        if self._cant_uninstall_now(helper_gone=True):
            return
        self._leave_uninstalled(choices)

    def _leave_uninstalled(self, choices) -> None:
        if choices.closes:
            self.uninstall_choices = choices
            self.close()
            return
        self._remove_staying_open(choices)

    def _remove_staying_open(self, choices) -> None:
        """The shortcuts, the recordings and the reports: Silux goes on."""
        from dataclasses import replace

        from .. import registro, uninstall

        if choices.saved:
            # One under way would go on writing in the trash.
            self.monitor_page.stop_recording_in(registro.folder())
        trash = uninstall.Trash()
        failed = uninstall.remove(replace(choices, shortcuts=False), trash)
        if choices.shortcuts and not failed:
            self._removed_staying_open = (choices, trash)
            self.settings_page.remove_shortcuts(trash, self._shortcuts_are_gone)
            return
        self._say_removed(choices, [*failed, "shortcuts"] if choices.shortcuts else failed, trash)

    def _shortcuts_are_gone(self, error: str) -> None:
        choices, trash = self._removed_staying_open
        self._say_removed(choices, ["shortcuts"] if error else [], trash)

    def _say_removed(self, choices, failed, trash) -> None:
        from PySide6.QtWidgets import QMessageBox

        from .. import uninstall

        said = _what_was_removed(choices, failed, trash)
        if failed:
            QMessageBox.warning(self, _("uninstall.title"), said)
        elif uninstall.stayed(choices):
            # The status bar is one line, and this is to be read.
            QMessageBox.information(self, _("uninstall.title"), said)
        else:
            self._status.set_full_text(said.replace("\n", " "))

    @staticmethod
    def _orden_de_desinstalacion() -> list[str]:
        """La orden de pkexec para quitar el ayudante: el instalador con
        `--uninstall`, por `argv`, como al instalarlo."""
        from pathlib import Path

        from ..privileged import client as _client

        instalador = (Path(__file__).resolve().parent.parent
                      / "privileged" / "instalar.py")
        try:
            return _client.pkexec_inline("silux-instalar.py",
                                         instalador.read_text(encoding="utf-8"), "--uninstall")
        except _client.HelperUnavailable:
            raise RuntimeError(_("perm.nopython.install")) from None

    @staticmethod
    def _orden_de_instalacion() -> tuple[list[str], str]:
        """La orden de pkexec para instalar, y lo que se le manda por la tubería.

        Desde un AppImage nada de dentro sirve: el montaje va con `nosuid` —así
        que pkexec no ejecuta nada de ahí— y es de FUSE y del usuario, así que
        root ni siquiera puede leerlo.

        Antes se copiaban fuera el instalador y el ayudante y se le pasaban las
        dos rutas. Eran de ~/.cache, que escribe el usuario, y la ventana no era
        una carrera de microsegundos: iba desde la copia hasta que root abría el
        archivo, con el diálogo de la contraseña en medio. Y lo que quedaba
        instalado —de root, con su acción de polkit apuntándole— era lo que
        hubiera ahí al final, o sea que no era ejecutar una vez: era dejar
        puesta una puerta.

        Ahora el instalador va por `argv` y el ayudante por `stdin`. Ninguno de
        los dos es un nombre que se pueda repuntar, y en la orden no queda
        ninguna ruta que no sea de root. Es el mismo camino que recorre el
        cliente para lanzar el ayudante suelto.
        """
        from pathlib import Path

        from ..privileged import client as _client

        instalador = (Path(__file__).resolve().parent.parent
                      / "privileged" / "instalar.py")
        try:
            orden = _client.pkexec_inline("silux-instalar.py",
                                          instalador.read_text(encoding="utf-8"), "--from-stdin")
        except _client.HelperUnavailable:
            raise RuntimeError(_("perm.nopython.install")) from None
        return orden, _client.HELPER.read_text(encoding="utf-8")

    def _restaurar_botones_permanentes(self) -> None:
        for boton in self._botones_permanentes():
            boton.setEnabled(True)
            boton.setText(_("perm.replace.button"))

    def _aviso_permanente(self, detalle) -> None:
        from PySide6.QtWidgets import QMessageBox

        texto = detalle if isinstance(detalle, str) else " ".join(detalle)
        QMessageBox.warning(self, _("perm.dialog.title"), texto)
        self._restaurar_botones_permanentes()

    def _on_branches_changed(self, plegadas: tuple, abiertas: tuple) -> None:
        from dataclasses import replace

        if (tuple(plegadas), tuple(abiertas)) != (tuple(self.prefs.sensor_collapsed),
                                                 tuple(self.prefs.sensor_expanded)):
            self._keep_prefs(replace(self.prefs, sensor_collapsed=tuple(plegadas),
                                     sensor_expanded=tuple(abiertas)), save=False)

    def _on_sensors_pinned(self, keys: tuple) -> None:
        from dataclasses import replace

        if tuple(keys) != tuple(self.prefs.sensor_pinned):
            self._keep_prefs(replace(self.prefs, sensor_pinned=tuple(keys)), save=False)

    def _on_sensor_curves(self, shown: bool) -> None:
        from dataclasses import replace

        if shown != self.prefs.sensor_curves:
            self._keep_prefs(replace(self.prefs, sensor_curves=shown), save=False)

    def _on_storage_disk(self, key: str) -> None:
        from dataclasses import replace

        if key != self.prefs.storage_disk:
            self._keep_prefs(replace(self.prefs, storage_disk=key), save=False)

    def _on_columns_resized(self, widths: tuple) -> None:
        from dataclasses import replace

        if tuple(widths) != tuple(self.prefs.sensor_columns):
            self._keep_prefs(replace(self.prefs, sensor_columns=tuple(widths)), save=False)

    def _distribute(self, snapshot: Snapshot) -> None:
        """Give the snapshot to each page: whole to the one in sight, and to
        the rest only what keeps history.

        Tables and trees nobody is looking at aren't rewritten. The pages that
        keep history get their `record`, so no point is lost; the rest catch
        up when opened or when the window shows again (`_poner_al_dia`), as
        rule 9 asks.
        """
        # Antes de pintar: decide también si las páginas enseñan sus avisos
        # de permisos, y eso lo aplican al pintarse.
        self._poner_aviso_de_permisos(snapshot)
        a_la_vista = self._pagina_a_la_vista()
        con_historia = self._paginas_con_historia()
        for page in (self.home_page, self.cpu_page, self.monitor_page, self.caches_page,
                     self.board_page, self.memory_page, self.system_page,
                     self.graphics_page, self.network_page, self.storage_page,
                     self.devices_page, self.battery_page, self.benchmarks_page,
                     self.settings_page):
            # One page that raises keeps the rest up to date: what it broke
            # goes to the report, as the hook would have sent it.
            try:
                if page is a_la_vista:
                    page.apply(snapshot)
                    self._atrasadas.discard(page)
                else:
                    if page in con_historia:
                        page.record(snapshot)
                    self._atrasadas.add(page)
            except Exception as exc:  # noqa: BLE001
                self.failures.caught(exc)

        self._ajustar_bateria(snapshot)

    def _on_memory_measured(self, result) -> None:
        """A memory test just finished: Caches shows each level's latency and
        Memory its small card, without leaving and coming back."""
        self.caches_page.set_latencies({l.level: l.nanoseconds for l in result.levels})
        self.memory_page.set_last_test(result)

    def _on_disk_measured(self, _result, history) -> None:
        """A disk test just finished: Storage says it under its disk."""
        if history is not None:
            self.storage_page.set_disk_tests(history)

    def _open_disk_test(self, disk: str) -> None:
        """Performance on its Disk tab, with that disk chosen. Starts nothing."""
        self.benchmarks_page.select_tab("disk")
        self.benchmarks_page.disk_tab.choose_disk(disk)
        self.stack.setCurrentWidget(self.benchmarks_page)
        row = next((i for i, (key, _on) in enumerate(SECTIONS) if key == "nav.benchmark"), None)
        if row is not None:
            self.nav.setCurrentRow(row)

    def _open_memory_test(self) -> None:
        """Performance on its Memory tab. Starts nothing."""
        self.benchmarks_page.select_tab("memory")
        self.stack.setCurrentWidget(self.benchmarks_page)
        row = next((i for i, (key, _on) in enumerate(SECTIONS) if key == "nav.benchmark"), None)
        if row is not None:
            self.nav.setCurrentRow(row)

    def _paginas_con_historia(self) -> tuple:
        """The pages that need every sample even out of sight, given to
        their `record`: those with charts and Sensors (its minimums, maximums
        and what it writes to CSV). Battery keeps no history: it catches up
        when opened, and a processor test under way takes every sample
        through its run.
        """
        return (self.home_page, self.cpu_page, self.monitor_page, self.graphics_page,
                self.network_page, self.storage_page)

    def _pagina_a_la_vista(self):
        """La página abierta, o ninguna si la ventana se llegó a ver y ya no
        se ve (minimizada o en otro escritorio). La que aún no ha llegado a la
        pantalla cuenta como a la vista: es la que se acaba de abrir, la que
        se monta para una captura o en un test."""
        if self._escondida():
            return None
        return self.stack.currentWidget()

    def _escondida(self) -> bool:
        ventana = self.windowHandle()
        return (getattr(self, "_se_ha_visto", False) and ventana is not None
                and not ventana.isExposed())

    def _poner_al_dia(self, *_args) -> None:
        """La página que se acaba de abrir, o la de la ventana que vuelve a
        verse, con la última foto si se quedó atrasada."""
        pagina = self._pagina_a_la_vista()
        if pagina in self._atrasadas and self._last_snapshot is not None:
            self._atrasadas.discard(pagina)
            pagina.apply(self._last_snapshot)

    def _glide_the_page_in_sight(self, *_args) -> None:
        """A page just opened takes up the glide where it is now: its charts
        were left a step to the right by their last point, out of sight."""
        if not self.prefs.fluid_charts or self._congelado:
            return
        self._animables = self._graficas(solo_visibles=True)
        self._avanzar_graficas()
        self._latir_si_hace_falta()

    # -- el aviso de permisos de Inicio ---------------------------------------

    def _poner_aviso_de_permisos(self, snapshot: Snapshot) -> None:
        """Decide en cada muestreo si el aviso sale y con qué.

        Sigue al estado, no a un botón: desaparece solo cuando ya no falta
        nada. Y vuelve aunque se hubiera apartado si lo que falta es algo que
        en esta sesión se estaba leyendo —un ayudante que se cae—: eso ya no
        es «hay datos que podrías ver», es «has dejado de ver datos».
        """
        faltan = tuple(nota.what for nota in snapshot.permission_notes)
        if not faltan:
            if snapshot.privileged.connected:
                self._permisos_completos = True
            self.home_page.set_permission_notice(())
            return
        recaida = self._permisos_completos
        outdated = snapshot.privileged.outdated
        # An outdated helper is not «data you could see»: it is a root file
        # left behind that no longer works. Only «Ahora no» puts it away.
        apartado = self._aviso_pospuesto or (self.prefs.permission_notice_dismissed
                                             and not outdated)
        visible = recaida or not apartado
        # Only Home's box is put away: each page's line of what permissions
        # would bring stays, with its button, as the page's way to ask.
        self.home_page.set_permission_notice(faltan if visible else (), recaida, outdated,
                                             snapshot.privileged.failure)

    def _explicar_permisos(self) -> None:
        """«Qué hace esto», antes de pedir la contraseña."""
        from ..privileged.client import PrivilegedClient
        from .dialogs import PermissionsDialog

        foto = self._last_snapshot
        # Installing is what's offered where the helper isn't in place and
        # up to date; there, a read-only /usr takes it away.
        permanente = (not PrivilegedClient.installed()
                      or PrivilegedClient.needs_reinstall())
        dialogo = PermissionsDialog(
            permanente=permanente,
            concedidos=self._permisos_concedidos(),
            failure=foto.privileged.failure if foto is not None else None,
            parent=self,
            read_only=permanente and PrivilegedClient.install_blocked() is not None)
        dialogo.grant_requested.connect(self._elevar)
        dialogo.permanent_requested.connect(self._on_permanent_requested)
        # `open` y no `exec`: es modal para la ventana pero no para el
        # muestreo, que sigue pintando detrás.
        self._dialogo_permisos = dialogo
        dialogo.open()

    def _permisos_concedidos(self) -> bool:
        """Si esta sesión ya lee con permisos: el ayudante conectado, o root."""
        foto = self._last_snapshot
        if foto is None:
            return False
        return bool(foto.privileged.connected or foto.privileged.already_root)

    def _apartar_aviso(self) -> None:
        # Apartarlo también vale para el de la recaída: sale otra vez si
        # vuelve a pasar, no mientras dure.
        self._permisos_completos = False
        self.home_page.set_permission_notice(())

    def _posponer_aviso(self) -> None:
        """«Ahora no»: hasta el próximo arranque."""
        self._aviso_pospuesto = True
        self._apartar_aviso()

    def _quitar_aviso(self) -> None:
        """«Don't show again»: Home's box, saved. Each page's line and the
        status bar's link stay; Settings can bring it back."""
        from dataclasses import replace

        self._keep_prefs(replace(self.prefs, permission_notice_dismissed=True))
        self._apartar_aviso()

    def _keep_prefs(self, prefs: Preferences, save: bool = True) -> None:
        """Preferences the window changed itself: kept, saved unless they wait
        for the window to close, and handed to the two that keep a copy."""
        self.prefs = prefs
        if save:
            self._guardar(prefs)
        self._share_prefs()

    def _share_prefs(self) -> None:
        """The window's preferences, to the two that keep a copy: Settings
        and the welcome, which isn't modal. The window owns them; without
        this, the next change in either saved the old values back (the
        sidebar unfolded, Sensors' columns, the drive chosen, the version
        last run, Home's notice put away)."""
        if self._settings_alive():
            self.settings_page.kept_from_elsewhere(self.prefs)
        # Its copy at once, not rebuilt: rebuilt here, inside a signal of its
        # own controls, it was rebuilt twice, and once a pixel while a column
        # was dragged; deferred, a choice made before it saved the old copy.
        if getattr(self, "_welcome", None) is not None:
            self._welcome.kept_from_elsewhere(self.prefs)

    def _settings_alive(self) -> bool:
        """Settings is there and not deleted: while the appearance rebuilds
        the window, the old one is gone and the new one not yet made."""
        page = getattr(self, "settings_page", None)
        return page is not None and shiboken6.isValid(page)

    def _show_notice_again(self) -> None:
        """From Settings: Home's notice back, saved, and at once."""
        from dataclasses import replace

        self._aviso_pospuesto = False
        self._keep_prefs(replace(self.prefs, permission_notice_dismissed=False))
        if self._last_snapshot is not None:
            self._poner_aviso_de_permisos(self._last_snapshot)

    def _ajustar_bateria(self, snapshot: Snapshot) -> None:
        """La sección de batería solo en los equipos que tienen una.

        No es lo mismo que un dato que falta, que se explica y se deja a la
        vista: un sobremesa no va a tener batería nunca, y dejar la entrada
        puesta para decir «este equipo no tiene batería» es ruido permanente en
        un menú que ya lleva doce. Se decide con la primera lectura y no se
        vuelve a tocar, salvo que aparezca una: eso pasa de verdad con las
        estaciones de acoplamiento y con un SAI enchufado a mitad de sesión.
        """
        fila = next((i for i, (clave, _hecha) in enumerate(SECTIONS)
                     if clave == "nav.battery"), None)
        if fila is None:
            return
        item = self.nav.item(fila)
        if item is None:
            return
        sobra = not snapshot.batteries
        if item.isHidden() != sobra:
            item.setHidden(sobra)
            self.nav.fit_rows()
            # Si estábamos mirándola justo cuando desaparece, hay que irse a
            # algún sitio: una página escondida y seleccionada deja la ventana
            # en blanco sin nada seleccionado en el menú.
            if sobra and self.nav.currentRow() == fila:
                self.nav.setCurrentRow(0)
            # One row more pushes down those below it.
            self.nav.show_current()

    def _on_failure(self, message: str) -> None:
        self._status.set_full_text(
            _("app.sample.failed").format(msg=message))


def seccion_que_falta(window: MainWindow, nombre: str) -> Optional[str]:
    """Por qué no se puede capturar esa sección ahora, o `None` si se puede.

    Existe por la de Batería: está en el menú desde el principio y se esconde
    con la primera lectura en un equipo sin batería. `--page` se valida antes
    de esa lectura, así que la daba por buena, y la captura salía después con
    la ventana ya en Inicio. Se pregunta otra vez cuando ya hay datos.
    """
    fila = window.section_row(nombre)
    if fila is None:
        return _("app.page.unknown").format(nombre=nombre)
    if window.nav.item(fila).isHidden():
        return _("app.page.hidden").format(nombre=nombre)
    return None


# What Qt says that tells nobody anything. As it starts, Qt gives the desktop
# portal the application's name, and the portal looks for its menu entry: an
# AppImage that isn't in the menu has none, and works just the same.
QT_NOISE = ("Could not register app ID",)
# How Qt gives up when no plugin can use the screen, right before aborting.
QT_NO_PLATFORM = "no Qt platform plugin could be initialized"
# What it says when the X11 server goes with the window open (the session is
# closed, an `ssh -X` cut), right before it calls `exit`.
QT_X11_GONE = "The X11 connection broke"


def _listen_to_qt() -> None:
    """What Qt says goes to the log (`logfile.qt_message`), but for its
    noise. When it can't use the screen, Silux says why and leaves: Qt would
    abort, with a core dump and a list of plugins."""
    from PySide6.QtCore import QtMsgType, qInstallMessageHandler

    levels = {QtMsgType.QtDebugMsg: logfile.DEBUG, QtMsgType.QtInfoMsg: logfile.INFO,
              QtMsgType.QtWarningMsg: logfile.WARNING, QtMsgType.QtCriticalMsg: logfile.ERROR,
              QtMsgType.QtFatalMsg: logfile.FATAL}
    of_the_screen: list[str] = []

    def heard(kind, context, message) -> None:
        if any(noise in message for noise in QT_NOISE):
            return
        level = levels.get(kind, logfile.WARNING)
        category = context.category or ""
        if category.startswith("qt.qpa") and len(of_the_screen) < 5:
            of_the_screen.append(message)
        if level == logfile.FATAL and QT_NO_PLATFORM in message:
            _leave_without_a_screen(of_the_screen)
        logfile.qt_message(level, message, category)
        if QT_X11_GONE in message:
            # What Qt does next, but without taking down the threads still at
            # work: that aborted, and the next start told it as a crash.
            logfile.stop()
            os._exit(1)

    qInstallMessageHandler(heard)


def _stop_listening_to_qt() -> None:
    from PySide6.QtCore import qInstallMessageHandler

    qInstallMessageHandler(None)


def _leave_without_a_screen(said: list[str]) -> None:
    from PySide6.QtCore import QLibraryInfo

    from .. import launch

    folders = [os.environ.get("QT_QPA_PLATFORM_PLUGIN_PATH", ""),
               os.path.join(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath), "platforms")]
    launch.tell_why_not(launch.screen_out_of_reach([f for f in folders if f], said))
    logfile.stop()
    # From inside Qt's constructor there is no returning: it aborts next.
    os._exit(1)


def read_options(argv: Optional[list[str]] = None) -> argparse.Namespace:
    """The window's options, checked. Leaves the interface in its language."""
    # The help and the options' errors are read in a terminal: in its
    # language. The window, in the one chosen.
    i18n.set_language(i18n.TERMINAL)
    from ..options import window_clash, window_parser
    parser = window_parser()
    args = parser.parse_args(argv)
    if clash := window_clash(args):
        parser.exit(2, clash + "\n")
    i18n.set_language(prefs_module.load().language)
    return args


def build_app(argv: Optional[list[str]] = None, args: Optional[argparse.Namespace] = None,
              ) -> tuple[QApplication, MainWindow, argparse.Namespace]:
    """The application and its window, not shown yet. `args`: the options
    already read."""
    if args is None:
        args = read_options(argv)

    from dataclasses import replace

    from ..options import FONT_SCALES

    guardadas = prefs = prefs_module.load()
    if args.interval is not None:
        prefs = replace(prefs, interval_s=args.interval)
    if args.dark:
        prefs = replace(prefs, theme="dark")
    if args.light:
        prefs = replace(prefs, theme="light")
    if args.compact:
        prefs = replace(prefs, density="compact")
    if args.accent:
        prefs = replace(prefs, accent=args.accent)
    if args.font_scale:
        prefs = replace(prefs, font_scale=FONT_SCALES[args.font_scale])
    if args.size and "x" in args.size:
        width, _sep, height = args.size.partition("x")
        if width.isdigit() and height.isdigit():
            prefs = replace(prefs, window_width=int(width), window_height=int(height))
    prefs = prefs.normalized()
    # Lo que la línea de órdenes cambió respecto a lo guardado, para que la
    # ventana no lo guarde como si fuera una preferencia.
    forzadas = {campo: (getattr(guardadas, campo), getattr(prefs, campo))
                for campo in ("interval_s", "theme", "accent", "density", "font_scale",
                              "window_width", "window_height")
                if getattr(guardadas, campo) != getattr(prefs, campo)}

    _listen_to_qt()
    # El identificador de la entrada de menú que abre esta copia: `silux`, o
    # `silux-dev` desde el repositorio. En Wayland el compositor no adivina
    # qué ventana pertenece a qué entrada: lo saca de `setDesktopFileName`, y
    # sin él la barra de tareas de Plasma enseña un icono genérico aunque el
    # .desktop esté bien instalado. En X11 se compara `StartupWMClass` con la
    # clase de la ventana, que Qt forma con el nombre del programa (el primer
    # argumento) y el de la aplicación: los dos, el identificador.
    identificador = desktop.current_launcher().app_id
    app = QApplication([identificador])
    app.setApplicationName(identificador)
    app.setApplicationDisplayName("Silux")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName(identificador)
    app.setWindowIcon(application_icon())

    # Antes de montar nada: las páginas traducen sus títulos al construirse, y
    # si el idioma llega después se quedan con el que hubiera. Guardarlo y
    # volver a abrir el programa devolvía la interfaz al español.
    i18n.set_language(prefs.language)
    qt_translations.follow_the_interface()
    letter = theme.letter_size(prefs.font_scale, prefs.window_width, prefs.window_height)
    theme.apply(app, prefs.theme, prefs.density, letter, prefs.accent)
    window = MainWindow(prefs, forzadas=forzadas)
    window.follow_its_size()
    # PySide6 reads the source of every module imported after it, to see
    # whether it uses `__feature__`, and linecache would keep all of it (8 MB)
    # for good. Only a traceback needs it, and that reads the file again.
    linecache.clearcache()
    return app, window, args


# Cuántas muestras se toman antes de una captura si no se dice otra cosa.
MUESTRAS_DE_CAPTURA = 10


def _anonimizador(activo: bool):
    """Lo que se le hace a cada foto antes de pintarla, si se pidió.

    Una captura de pantalla lleva el nombre del equipo y el número de serie
    de la gráfica, igual que el informe de fallos, y acaba en los mismos
    sitios públicos. Aquí se cambian por otros de la misma pinta.
    """
    if not activo:
        return lambda foto: foto
    from ..privacidad import anonymize
    return anonymize


def _with_the_welcome(window: MainWindow, image, page: int):
    """The window's capture with the welcome over it, centred and the window
    dimmed, as it is seen: a dialog is a window of its own and `grab` of the
    main one leaves it out."""
    from PySide6.QtGui import QPainter

    dialog = window.show_welcome(page)
    for _turn in range(4):
        QApplication.processEvents()
    over = dialog.grab().toImage()
    ratio = image.devicePixelRatio() or 1.0
    painter = QPainter(image)
    painter.fillRect(image.rect(), theme.VEIL)
    x = (image.width() / ratio - over.width() / (over.devicePixelRatio() or 1.0)) / 2
    y = (image.height() / ratio - over.height() / (over.devicePixelRatio() or 1.0)) / 2
    painter.drawImage(int(x), int(y), over)
    painter.end()
    # A capture changes nothing: the welcome isn't marked as seen.
    dialog.finished.disconnect()
    window._welcome = None
    dialog.reject()
    dialog.deleteLater()
    return image


def _exit_before_the_window(_number, _frame) -> None:
    raise SystemExit(0)


def close_on_signals(app, window) -> None:
    """Ctrl+C and SIGTERM close Silux as its close button does: the tests under
    way stop with their children and the preferences are saved.

    Python runs a signal's handler only between its own instructions, and an
    idle Qt loop runs none: Ctrl+C waited for the next timer and came out
    there as a KeyboardInterrupt, with the window still open. The signal now
    writes to a socket that wakes the loop. A second one doesn't wait for the
    first: closing may be what hangs.
    """
    import signal
    import socket

    from PySide6.QtCore import QSocketNotifier

    reader, writer = socket.socketpair()
    for end in (reader, writer):
        end.setblocking(False)
    signal.set_wakeup_fd(writer.fileno())
    notifier = QSocketNotifier(reader.fileno(), QSocketNotifier.Type.Read, app)

    def drain() -> None:
        try:
            while reader.recv(64):
                pass
        except OSError:
            pass

    def close(_number, _frame) -> None:
        for number in (signal.SIGINT, signal.SIGTERM):
            signal.signal(number, signal.SIG_DFL)
        QTimer.singleShot(0, window.close)
        QTimer.singleShot(0, app.quit)

    notifier.activated.connect(drain)
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, close)
    # Kept alive with the window: the socket and its notifier go with it.
    window._signal_wakeup = (reader, writer, notifier)


def main(argv: Optional[list[str]] = None) -> int:
    import signal

    from .. import as_root
    from ..options import mixed, sides

    # As root, the terminal only (`silux.launch`), also when the window is
    # started by its module.
    if as_root.is_root():
        i18n.set_language(i18n.TERMINAL)
        print(_("launch.root.window"), file=sys.stderr)
        return 2
    i18n.set_language(prefs_module.load().language)
    refused = mixed(*sides(sys.argv[1:] if argv is None else argv))
    if refused:
        print(refused, file=sys.stderr)
        return 2
    # Until the window exists, a signal just ends it.
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, _exit_before_the_window)
    args = read_options(argv)
    # A capture says and keeps only what fails, as the terminal's options.
    opens = not args.screenshot
    if opens:
        from .. import presence

        # Before the first file is written: another one may be uninstalling.
        presence.announce()
        logfile.say_line(f"Silux {render.version(__version__)}")
    logfile.start(window=opens, verbose=args.verbose,
                  versions=f"PySide6 {PySide6.__version__} / Qt {qVersion()}")
    try:
        return _run(args)
    except Exception as exc:
        # Python prints the traceback, as it is Silux that ends.
        sys.excepthook = sys.__excepthook__
        failures.Failures().record("start", exc)
        raise
    finally:
        # With the window gone: Qt calling into a Python that is ending
        # would crash.
        _stop_listening_to_qt()
        logfile.flush()


def _run(args: argparse.Namespace) -> int:
    """The window, or its capture, until it closes."""
    app, window, args = build_app(args=args)
    failures.install_hooks(window.failures)

    # Antes de las dos ramas y una sola vez. Un nombre que no existe se tragaba
    # sin decir nada, y en la de la captura eso es peor que un fallo: el archivo
    # se escribe, el programa dice «captura guardada» y dentro está la página
    # que no era. Para una bandera cuyo único uso es automatizar capturas —para
    # documentación, para un informe— entregar la equivocada en silencio es
    # justo lo que no puede hacer.
    if args.tab:
        window.benchmarks_page.select_tab(args.tab)
    if args.page and not window.select_section(args.page):
        print(_("app.page.unknown").format(nombre=args.page), file=sys.stderr)
        from ..options import PAGES
        print(_("app.page.available").format(lista=", ".join(PAGES)), file=sys.stderr)
        return 2

    if args.screenshot:
        from ..collector import Collector

        window.show()
        collector = Collector()
        preparar = _anonimizador(args.anonymous)
        # Las justas para que haya cifras derivadas, o las que se pidan: con
        # diez seguidas las gráficas de las fichas salen en una esquina, que
        # está bien para ver una página y mal para enseñar cómo queda.
        pausa = args.interval if args.interval and args.samples is not None else 0.08
        # The rates check their window against the collector's interval: at
        # its default second, every pause of 0.08 s was too short, and disk
        # and network rates never came out.
        collector.interval_s = pausa
        # The first one is shown too: `--samples 1` is the first reading.
        for paso in range(max(1, args.samples or MUESTRAS_DE_CAPTURA)):
            if paso:
                time.sleep(pausa)
            window._on_sample(preparar(collector.snapshot()))
            app.processEvents()
        if args.page and (motivo := seccion_que_falta(window, args.page)):
            print(motivo, file=sys.stderr)
            return 2
        # Una sola pasada de eventos no basta: los layouts anidados dentro del
        # área de desplazamiento necesitan asentarse antes de grabar.
        QTimer.singleShot(400, app.quit)
        app.exec()
        # La imagen se lleva dentro si se hizo anónima o no. Es lo único que
        # deja comprobarlo después: `tools/comprobar_privacidad.py` busca texto
        # y una captura es un mapa de píxeles, así que sin esta marca dio por
        # buena una con la MAC y la IPv6 pública de esta máquina a la vista.
        # El valor va sin tildes a propósito, y no por descuido del idioma: es
        # un metadato que lee un script, no texto de ventana. Con «sí», Qt lo
        # escribe en Latin-1 dentro del PNG —`s\xed`— y quien lo busque en
        # UTF-8 no lo encuentra; en ASCII no hay dos formas de escribirlo.
        imagen = window.grab().toImage()
        if args.welcome:
            imagen = _with_the_welcome(window, imagen, args.welcome - 1)
        imagen.setText("silux-anonimo",
                       "anonima" if args.anonymous else "identificable")
        imagen.save(args.screenshot)
        print(f"captura guardada en {args.screenshot}")
        return 0

    from ..history import data_dir

    window.history_in(data_dir())
    close_on_signals(app, window)
    window.show()
    window.freeze_after_the_first_sample()
    collecting = CollectingHere(app)
    window.start()
    try:
        code = app.exec()
    finally:
        collecting.stop()
    if window.uninstall_choices is not None:
        _remove_silux(window.uninstall_choices)
    return code


def _uninstall_items(names) -> str:
    return ", ".join(_(f"uninstall.item.{name}") for name in names)


# How many of the files that stayed are named; the rest are counted.
STAYED_NAMED = 6


def _what_was_removed(choices, failed, trash) -> str:
    """What went, what couldn't, and what was left alone for being perhaps
    the user's, a line each."""
    from .. import uninstall

    lines = []
    in_part = [name for name in uninstall.in_part(choices) if name not in failed]
    if gone := [name for name in choices.items() if name not in (*failed, *in_part)]:
        lines.append(_("uninstall.done").format(items=_uninstall_items(gone)))
    if in_part:
        lines.append(_("uninstall.done.part").format(items=_uninstall_items(in_part)))
    if failed:
        lines.append(_("uninstall.failed").format(items=_uninstall_items(failed)))
    if trash.failed:
        lines.append(_("uninstall.notrash.some" if trash.sent else "uninstall.notrash"))
    if trash.sent:
        lines.append(_("uninstall.done.trash"))
    if left := uninstall.stayed(choices):
        paths = ", ".join(render.home_path(path) for path in left[:STAYED_NAMED])
        if len(left) > STAYED_NAMED:
            paths = _("uninstall.stayed.more").format(paths=paths, count=len(left) - STAYED_NAMED)
        lines.append(_("uninstall.stayed").format(paths=paths))
    return "\n".join(lines)


def _remove_silux(choices) -> None:
    """What «Uninstall Silux…» ticked, with the window closed, and what came
    of it: without a word, a window that goes away looks like a crash. The
    log goes first: it would write its folder again."""
    from PySide6.QtWidgets import QMessageBox

    from .. import presence, uninstall

    # Opened again while this one was closing: it is using all of it.
    if presence.others():
        said = _("uninstall.open")
        if choices.helper:
            said = f"{_('uninstall.done').format(items=_uninstall_items(['helper']))}\n{said}"
        QMessageBox.information(None, _("uninstall.title"), said)
        return
    logfile.stop()
    trash = uninstall.Trash()
    failed = uninstall.remove(choices, trash)
    said = _what_was_removed(choices, failed, trash)
    if "data" in failed and presence.others():
        said = f"{said}\n{_('uninstall.open')}"
    say = QMessageBox.warning if failed else QMessageBox.information
    say(None, _("uninstall.title"), said)


if __name__ == "__main__":
    raise SystemExit(main())
