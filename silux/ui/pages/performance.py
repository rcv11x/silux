"""Página de rendimiento: una prueba que dice en qué condiciones se hizo.

Lo que se enseña no es un número sino un número con su contexto. La cifra de un
benchmark depende del gobernador de energía, de lo caliente que esté el equipo
y de lo que estuviera haciendo por detrás, y sin eso comparar con el resultado
de otra máquina no significa nada.

La prueba corre en su propio hilo. Si corriera en el de la interfaz, la ventana
se quedaría congelada los veinte segundos, y además la propia interfaz robaría
tiempo de procesador a lo que se está midiendo.
"""

from __future__ import annotations

import threading
from typing import Optional

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ... import benchmark, history, render, score
from ...i18n import _
from ...settings import Preferences
from .. import theme
from ..scorebar import ScoreBar
from ..theme import Palette, ui_font
from ..widgets import (
    Button,
    Card,
    ElidingComboBox,
    FoldingRow,
    InfoGrid,
    Notice,
    PageRoot,
    Paragraph,
    ProgressLine,
    ResponsiveRow,
    ScrollPage,
    SideScroll,
    Table,
    clear_layout,
    value_font,
)

RESULT_HEADERS = ("bench.col.load", "bench.col.one", "bench.col.all", "bench.col.scale")
HISTORY_HEADERS = ("bench.col.test", "bench.col.measure", "bench.col.score", "bench.col.avgfreq",
                   "bench.col.maxtemp")
CONDITION_FIELDS = ("bench.col.avgfreq", "bench.cond.maxfreq", "bench.cond.endfreq",
                    "bench.cond.starttemp", "bench.cond.maxtemp",
                    "bench.cond.governor", "bench.cond.epp", "bench.cond.load")


# Lo que se puede pedir, y para qué sirve cada uno.
DURACIONES = (
    ("bench.dur.quick", 3.0),
    ("bench.dur.normal", 5.0),
    ("bench.dur.sustained", 15.0),
    ("bench.dur.warm", 30.0),
    ("bench.dur.endurance", 120.0),
    ("bench.dur.stability", 300.0),
    ("bench.dur.other", None),
)


class RunMenu(QToolButton):
    """«⋯» at the end of a past run's row: rename it or delete it. Two buttons
    on every row made the table a column of buttons."""

    rename = Signal(object)
    delete = Signal(object)

    def __init__(self, entry, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.entry = entry
        self.setObjectName("RowMenu")
        self.setText("⋯")
        self.setAutoRaise(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(_("bench.history.actions"))
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self)
        self.rename_action = menu.addAction(_("bench.button.rename"))
        self.rename_action.setToolTip(_("bench.dialog.name.tip"))
        self.rename_action.triggered.connect(self._on_rename)
        self.delete_action = menu.addAction(_("bench.button.delete"))
        self.delete_action.triggered.connect(self._on_delete)
        self.setMenu(menu)

    def _on_rename(self) -> None:
        self.rename.emit(self.entry)

    def _on_delete(self) -> None:
        self.delete.emit(self.entry)


class ClassicCpuTestRun(QObject):
    """A processor test under way, apart from the page that shows it.

    The window rebuilds every page when the theme, the font, the language or
    the units change. The page goes; the test, in its thread, carries on, and
    the new page picks it up here: its progress and its result, saved in
    the history once whichever page is showing.
    """

    progressed = Signal(str, float)
    # The result, and the entry saved with the history after it when it
    # measured something (else None, None).
    finished = Signal(object, object, object)
    # From the test's thread to this object's, which is the window's.
    _step = Signal(str, float)
    _done = Signal(object)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        # The last step reported, for a page that arrives half way.
        self.last: tuple[str, float] = ("", 0.0)
        self._step.connect(self._on_step)
        self._done.connect(self._on_done)

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def cancelling(self) -> bool:
        return self.running and self._stop.is_set()

    def start(self, quick: bool, seconds: Optional[float], cpu: str) -> bool:
        """`cpu`: the processor it measures, saved with the entry."""
        if self.running:
            return False
        self._stop.clear()
        self.last = ("", 0.0)
        self._cpu = cpu

        def work() -> None:
            self._done.emit(benchmark.run(
                quick=quick, seconds=seconds,
                on_progress=lambda what, done: self._step.emit(what, done),
                stop=self._stop))

        self._thread = threading.Thread(target=work, daemon=True)
        self._thread.start()
        return True

    def cancel(self) -> None:
        self._stop.set()

    def _on_step(self, what: str, done: float) -> None:
        self.last = (what, done)
        self.progressed.emit(what, done)

    def _on_done(self, result: benchmark.Result) -> None:
        self._thread = None
        entry = entries = None
        if result.measures:
            seconds = max(m.seconds for m in result.measures)
            entry = history.from_result(result, self._cpu, seconds)
            entries = history.append(entry)
        self.finished.emit(result, entry, entries)


class PerformancePage(ScrollPage):
    # Whether a run is under way: the other tests wait for it.
    running_changed = Signal(bool)

    def __init__(self, palette: Palette, prefs: Preferences, parent=None,
                 run: Optional[ClassicCpuTestRun] = None):
        """`run`: the window's, which outlives this page; without one, its own."""
        super().__init__(parent)
        self._p = palette
        self._prefs = prefs
        self._run = run if run is not None else ClassicCpuTestRun(self)
        self._resultado: benchmark.Result | None = None

        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        root = PageRoot()
        self.setWidget(root)
        self._layout = root.column

        self._layout.addWidget(self._build_header())

        # Antes que la tabla de medidas: es la cifra que se mira primero, y
        # la única que significa algo fuera de este equipo.
        self.score_card = Card(_("bench.card.score"))
        self.score_value = QLabel("")
        self.score_value.setObjectName("Headline")
        self.score_value.setWordWrap(True)
        self.score_value.setFont(ui_font(theme.METRICS.headline_px))
        self.score_card.body.addWidget(self.score_value)
        self.score_detail = QLabel("")
        self.score_detail.setObjectName("Muted")
        self.score_detail.setWordWrap(True)
        self.score_card.body.addWidget(self.score_detail)
        self.score_bar = ScoreBar(palette)
        self.score_card.body.addWidget(self.score_bar)
        self.score_range = QLabel("")
        self.score_range.setObjectName("Muted")
        self.score_range.setWordWrap(True)
        self.score_range.setFont(ui_font(theme.METRICS.small_pt))
        self.score_card.body.addWidget(self.score_range)
        self.score_card.hide()
        self._layout.addWidget(self.score_card)

        self.results_card = Card(_("bench.card.results"))
        self.results = Table([_(h) for h in RESULT_HEADERS], numeric=(False, True, True, True))
        self.results_card.body.addWidget(self.results)
        # La leyenda del asterisco de las cargas que no puntúan. Va debajo de
        # la propia tabla y no en la tarjeta de al lado: separadas, la marca se
        # queda sin explicar y la frase sin a qué referirse.
        self.results_note = QLabel(_("bench.results.unscored"))
        self.results_note.setObjectName("Muted")
        self.results_note.setWordWrap(True)
        self.results_note.setFont(ui_font(theme.METRICS.small_pt))
        self.results_card.body.addWidget(self.results_note)
        self.results_card.hide()
        self._layout.addWidget(self.results_card)

        fila = ResponsiveRow(min_item_width=300)
        self.conditions_card = Card(_("bench.card.conditions"))
        self.conditions = InfoGrid()
        for campo in CONDITION_FIELDS:
            self.conditions.add(_(campo))
        self.conditions_card.body.addWidget(self.conditions)
        fila.add(self.conditions_card)
        self.explain_card = self._build_explanation()
        fila.add(self.explain_card)
        self.columns = fila
        self.columns.hide()
        self._layout.addWidget(fila)

        self.history_card = Card(_("bench.card.history"))
        self.history_note = Paragraph()
        self.history_note.setObjectName("Muted")
        # Rejilla propia y no una Table: cada fila lleva dos botones, y Table
        # solo sabe de texto. Se reconstruye al guardar o borrar, no en cada
        # muestreo, así que aquí no aplica la regla de reutilizar widgets.
        self.history_host = QVBoxLayout()
        self.history_host.setSpacing(0)
        self.history_card.body.addLayout(self.history_host)
        self.history_card.body.addWidget(self.history_note)

        # Va dentro de la tarjeta del historial y no en un aviso aparte: solo
        # significa algo al lado de las pruebas de las que sale.
        self.deriva_hint = Paragraph()
        self.deriva_hint.setObjectName("NoticeHint")
        self.deriva_hint.hide()
        self.history_card.body.addWidget(self.deriva_hint)

        nota = Paragraph(_("bench.history.note"))
        nota.setObjectName("Muted")
        self.history_note_text = nota
        self.history_card.body.addWidget(nota)

        acciones = QHBoxLayout()
        self.open_folder = Button(_("bench.button.folder"))
        self.open_folder.setToolTip(str(history.history_path()))
        self.open_folder.clicked.connect(self._abrir_carpeta)
        self.clear_history = Button(_("bench.button.clear"))
        self.clear_history.clicked.connect(self._borrar_historial)
        # Solo mientras haya alguna: tras cambiar de escala el historial se
        # queda con pruebas que no se comparan con nada, y quitarlas una a una
        # es un diálogo por cada una.
        self.clear_other_scales = Button(_("bench.button.clearold"))
        self.clear_other_scales.clicked.connect(self._borrar_las_de_otra_escala)
        self.clear_other_scales.hide()
        acciones.addWidget(self.open_folder)
        acciones.addWidget(self.clear_other_scales)
        acciones.addWidget(self.clear_history)
        acciones.addStretch(1)
        self.history_card.body.addLayout(acciones)
        self.history_card.hide()
        self._layout.addWidget(self.history_card)

        self._warnings_host = QVBoxLayout()
        self._warnings_host.setSpacing(6)
        self._layout.addLayout(self._warnings_host)
        self._layout.addStretch(1)

        self._cpu_actual = "?"
        self._pintar_historial(history.load())

        self._run.finished.connect(self._on_finished)
        self._run.progressed.connect(self._on_progress)
        if self._run.running:
            self._show_running()
            if self._run.cancelling:
                self._cancelar()
            elif self._run.last[0]:
                self._on_progress(*self._run.last)

    # -- construcción -------------------------------------------------------

    def _build_header(self) -> Card:
        card = Card()
        titulo = QLabel(_("bench.card.title"))
        titulo.setObjectName("Headline")
        titulo.setWordWrap(True)
        subtitulo = Paragraph(_("bench.intro"))
        subtitulo.setObjectName("Subhead")
        self.intro = subtitulo

        # The accent's button at the right, as in the memory and disk tabs.
        self.run_button = Button(_("bench.button.run"))
        self.run_button.setObjectName("Primary")
        self.run_button.clicked.connect(lambda: self._start(quick=False))
        self.quick_button = Button(_("bench.button.quick"))
        self.quick_button.setToolTip(
            _("bench.quick.tip")
        )
        self.quick_button.clicked.connect(lambda: self._start(quick=True))

        # Alargar la prueba no cambia la cifra: cambia en qué condiciones se
        # toma. A los cinco segundos el turbo ya subió y el disipador aún está
        # frío; a los treinta se mide con el equipo asentado, que es lo que de
        # verdad pasa mientras se juega o se compila.
        self.duracion = ElidingComboBox(shortest=12)
        for etiqueta, segundos in DURACIONES:
            # La que se puede comparar con otros equipos va marcada: sin esto,
            # elegirla era cuestión de suerte y la barra de comparación no
            # aparecía nunca sin que nada dijera por qué.
            nombre = _(etiqueta)
            if segundos == score.CANONICAL_SECONDS:
                nombre += _("bench.dur.comparable")
            self.duracion.addItem(nombre, segundos)
        self.duracion.setCurrentIndex(
            next((i for i, (_e, s) in enumerate(DURACIONES)
                  if s == score.CANONICAL_SECONDS), 1))
        self.duracion.activated.connect(self._quizas_preguntar_duracion)
        self._duracion_libre: float | None = None
        self.duracion.setToolTip(
            _("bench.duration.tip"))

        # Con diez medidas y la duración a elegir, la prueba puede irse a
        # horas. Poder pararla no es un extra: es lo que hace que probar una
        # duración larga no dé miedo.
        self.cancel_button = Button(_("bench.button.cancel"))
        self.cancel_button.setObjectName("Danger")
        self.cancel_button.clicked.connect(self._cancelar)
        self.cancel_button.hide()

        # Dos filas y no una: los botones, el desplegable y el total juntos
        # piden unos 760 px, y a 900×680 en compacto la página tiene menos.
        # El área de desplazamiento no tiene barra horizontal, así que lo que
        # no cabía se cortaba contra el borde.
        botones = FoldingRow()
        botones.add_stretch(1)
        botones.add_widget(self.quick_button)
        botones.add_widget(self.cancel_button)
        botones.add_widget(self.run_button)
        fila = FoldingRow()
        self.each_caption = QLabel(_("bench.label.each"))
        fila.add_widget(self.each_caption)
        fila.add_widget(self.duracion)
        # Cuánto tarda la prueba entera. Son diez medidas, así que «30 s» son
        # cinco minutos: la cuenta la hace nadie de cabeza mientras elige.
        self.duracion_total = QLabel("")
        self.duracion_total.setObjectName("Muted")
        for caption in (self.each_caption, self.duracion_total):
            caption.setFont(ui_font(theme.METRICS.base_pt))
        fila.add_widget(self.duracion_total)
        fila.add_stretch(1)
        self.duracion.currentIndexChanged.connect(self._pintar_total)
        self._pintar_total()

        self.progress = ProgressLine()
        self.progress.hide()

        card.body.addWidget(titulo)
        card.body.addWidget(subtitulo)
        card.body.addWidget(fila)
        card.body.addWidget(botones)
        card.body.addWidget(self.progress)
        return card

    def _build_explanation(self) -> Card:
        card = Card(_("bench.card.what"))
        for carga in benchmark.WORKLOADS:
            etiqueta = QLabel(f"<b>{carga.name}</b><br>{carga.explanation}")
            etiqueta.setObjectName("Muted")
            etiqueta.setWordWrap(True)
            card.body.addWidget(etiqueta)
        nota = QLabel(
            _("bench.explain.scaling")
        )
        nota.setObjectName("Muted")
        nota.setWordWrap(True)
        card.body.addWidget(nota)
        return card

    # -- ejecución ----------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._run.running

    def set_blocked(self, by: str | None) -> None:
        """Another test is under way, called `by`, or none is."""
        for button in (self.run_button, self.quick_button):
            button.setEnabled(by is None and not self.running)
            button.setToolTip("" if by is None else _("bench.tabs.busy").format(test=by))
        if by is None:
            self.quick_button.setToolTip(_("bench.quick.tip"))

    def _start(self, quick: bool) -> None:
        if self.running or not self.run_button.isEnabled():
            return
        if not self._run.start(quick, None if quick else self._segundos_elegidos(),
                               self._cpu_actual):
            return
        self._show_running()
        clear_layout(self._warnings_host)
        self.running_changed.emit(True)

    def _show_running(self) -> None:
        self.cancel_button.setEnabled(True)
        self.run_button.setEnabled(False)
        self.quick_button.setEnabled(False)
        self.cancel_button.show()
        self.progress.begin(_("bench.state.preparing"))
        self.progress.show()

    def _on_progress(self, que: str, cuanto: float) -> None:
        self.progress.set_state(que, cuanto)

    def _pintar_total(self) -> None:
        segundos = self._segundos_elegidos() if hasattr(self, "_duracion_libre") else \
            self.duracion.currentData()
        if not segundos:
            self.duracion_total.setText("")
            return
        total = segundos * len(benchmark.WORKLOADS) * 2
        if total < 90:
            texto = _("bench.total.s").format(n=f"{total:.0f}")
        elif total < 3600:
            texto = _("bench.total.min").format(n=f"{total / 60:.0f}")
        else:
            texto = _("bench.total.h").format(n=f"{total / 3600:.1f}")
        self.duracion_total.setText(texto)

    def _segundos_elegidos(self) -> float | None:
        elegido = self.duracion.currentData()
        return self._duracion_libre if elegido is None else elegido

    def _quizas_preguntar_duracion(self, indice: int) -> None:
        """Si han elegido «Otra duración», pregunta cuántos minutos.

        En minutos y no en segundos porque quien llega hasta aquí ya no está
        midiendo un pico: quiere dejar el equipo trabajando un rato largo para
        ver si aguanta, y eso se piensa en minutos.
        """
        from PySide6.QtWidgets import QInputDialog

        if self.duracion.itemData(indice) is not None:
            self._duracion_libre = None
            return
        minutos, aceptado = QInputDialog.getDouble(
            self, _("bench.dialog.duration"),
            _("bench.dialog.duration.body"),
            value=(self._duracion_libre or 600.0) / 60.0,
            minValue=benchmark.MIN_SECONDS / 60.0,
            maxValue=benchmark.MAX_SECONDS / 60.0, decimals=1)
        if not aceptado:
            self.duracion.setCurrentIndex(1)
            self._duracion_libre = None
            return
        self._duracion_libre = minutos * 60.0
        self.duracion.setItemText(
            indice, _("bench.dur.each").format(n=f"{minutos:g}"))
        self._pintar_total()

    def _pintar_filas(self, entradas) -> None:
        """Una fila por prueba, con su nombre, sus cifras y sus dos botones."""
        from PySide6.QtWidgets import QGridLayout

        clear_layout(self.history_host)
        rejilla = QGridLayout()
        rejilla.setContentsMargins(0, 0, 0, 0)
        rejilla.setHorizontalSpacing(theme.METRICS.grid_hspace)
        rejilla.setVerticalSpacing(theme.METRICS.grid_vspace + 3)

        for columna, titulo in enumerate(HISTORY_HEADERS):
            etiqueta = QLabel(_(titulo).upper())
            etiqueta.setObjectName("ColumnTitle")
            etiqueta.setAlignment(Qt.AlignmentFlag.AlignRight if columna in (2, 3, 4)
                                  else Qt.AlignmentFlag.AlignLeft)
            rejilla.addWidget(etiqueta, 0, columna)

        for fila, entrada in enumerate(entradas, start=1):
            # La misma cifra que arriba. Antes esta columna traía la suma en
            # crudo de operaciones por segundo, así que la misma prueba salía
            # con dos números distintos en la misma pantalla.
            # Una prueba medida con otra escala no se pone al lado de estas:
            # su cifra diría una diferencia que no existe.
            de_esta_escala = entrada.score_version == score.VERSION
            puntos = (score.compute(entrada.scores, entrada.threads)
                      if de_esta_escala else None)
            # Y lo dice en su celda: un guion ahí es «no lo sé», y sí se
            # sabe por qué no hay cifra.
            if puntos:
                puntuacion = render.thousands(puntos[1])
            elif not de_esta_escala:
                puntuacion = (_("bench.history.scale").format(n=entrada.score_version)
                              if entrada.score_version else _("bench.history.scale.unknown"))
            else:
                puntuacion = render.DASH
            celdas = (
                entrada.label or entrada.when,
                self._duracion_de(entrada),
                puntuacion,
                render.hz(entrada.frequency_avg_hz),
                render.temperature(entrada.temperature_peak_c, self._prefs.fahrenheit),
            )
            for columna, texto in enumerate(celdas):
                etiqueta = QLabel(texto)
                etiqueta.setObjectName("FieldValue" if columna == 0 else "FieldName")
                if columna:
                    etiqueta.setFont(value_font())
                etiqueta.setAlignment((Qt.AlignmentFlag.AlignRight if columna in (2, 3, 4)
                                       else Qt.AlignmentFlag.AlignLeft)
                                      | Qt.AlignmentFlag.AlignVCenter)
                if columna == 0 and entrada.label:
                    etiqueta.setToolTip(entrada.when)
                if columna == 2 and not de_esta_escala:
                    etiqueta.setToolTip(_("bench.history.scale.tip").format(
                        nueva=score.VERSION))
                rejilla.addWidget(etiqueta, fila, columna)

            menu = RunMenu(entrada)
            menu.rename.connect(self._renombrar)
            menu.delete.connect(self._borrar_una)
            rejilla.addWidget(menu, fila, len(HISTORY_HEADERS), Qt.AlignmentFlag.AlignVCenter)

        # The width goes to every column, the name's twice: all of it after
        # the buttons left the table narrow at the left of a wide card, and
        # all of it to the name put a span between a run and its figures.
        rejilla.setColumnStretch(0, 2)
        for columna in range(1, len(HISTORY_HEADERS)):
            rejilla.setColumnStretch(columna, 1)
        envoltorio = QWidget()
        envoltorio.setLayout(rejilla)
        self.history_host.addWidget(SideScroll(envoltorio))

    def _duracion_de(self, entrada) -> str:
        """Cómo se midió: es la mitad de lo que hace comparable una cifra.

        Se redondea porque lo guardado es lo que tardó de verdad —2,00182 s—
        y esa precisión no es un dato: nadie eligió medir durante dos segundos
        y mil ochocientas microsegundos. Lo que importa es contra qué se puede
        comparar, y para eso basta el número que se pidió.
        """
        segundos = entrada.seconds
        if segundos < 90:
            return f"{segundos:.0f} s" if segundos >= 10 else f"{segundos:.1f} s"
        return f"{segundos / 60:.0f} min"

    def _renombrar(self, entrada) -> None:
        from PySide6.QtWidgets import QInputDialog

        nombre, aceptado = QInputDialog.getText(
            self, _("bench.dialog.name"),
            _("bench.dialog.name.body"),
            text=entrada.label or "")
        if aceptado:
            self._pintar_historial(history.rename(entrada.timestamp, nombre))

    def _borrar_una(self, entrada) -> None:
        from PySide6.QtWidgets import QMessageBox

        cual = entrada.label or entrada.when
        if QMessageBox.question(
                self, _("bench.dialog.delete"),
                _("bench.dialog.delete.body").format(nombre=cual),
                QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes,
                QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Yes:
            return
        quedan = history.remove(entrada.timestamp)
        self._pintar_historial(quedan)
        if not quedan:
            self.history_card.hide()

    def _cancelar(self) -> None:
        """Para la prueba en cuanto termine la medida que esté en curso."""
        self._run.cancel()
        self.cancel_button.setEnabled(False)
        self.progress.set_state(_("bench.state.cancelling"))

    def _abrir_carpeta(self) -> None:
        """Abre el gestor de archivos donde se guardan las pruebas.

        Con el gestor del escritorio, no con una ruta escrita en un aviso:
        quien quiere ver el archivo lo quiere abrir, no leer dónde está.
        """
        from ...system_env import open_path
        history.data_dir().mkdir(parents=True, exist_ok=True)
        open_path(str(history.data_dir()))

    def _borrar_historial(self) -> None:
        """Borra las pruebas guardadas, preguntando antes."""
        from PySide6.QtWidgets import QMessageBox

        cuantas = len(history.load())
        if not cuantas:
            return
        respuesta = QMessageBox.question(
            self, _("bench.button.clear"),
            _("bench.dialog.clear.body").format(
                n=cuantas,
                plural=_("bench.saved.one" if cuantas == 1
                         else "bench.saved.many")),
            QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes,
            QMessageBox.StandardButton.Cancel)
        if respuesta == QMessageBox.StandardButton.Yes:
            history.clear()
            self._pintar_historial(history.load())

    def _borrar_las_de_otra_escala(self) -> None:
        """Quita de una vez las pruebas que no se midieron con esta escala."""
        from PySide6.QtWidgets import QMessageBox

        cuantas = sum(1 for e in history.load() if e.score_version != score.VERSION)
        if not cuantas:
            return
        respuesta = QMessageBox.question(
            self, _("bench.button.clearold"),
            _("bench.dialog.clearold.body.one" if cuantas == 1
              else "bench.dialog.clearold.body").format(n=cuantas, version=score.VERSION),
            QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes,
            QMessageBox.StandardButton.Cancel)
        if respuesta == QMessageBox.StandardButton.Yes:
            self._pintar_historial(history.remove_other_scales(score.VERSION))

    def _on_finished(self, resultado: benchmark.Result, entrada=None, entradas=None) -> None:
        self._resultado = resultado
        self.run_button.setEnabled(True)
        self.quick_button.setEnabled(True)
        self.cancel_button.hide()
        self.progress.hide()
        self.running_changed.emit(False)
        if not resultado.measures:
            # Cancelada antes de la primera medida: no hay nada que enseñar ni
            # que guardar, y apuntar media prueba en el historial la
            # ensuciaría con cifras que no se pueden comparar con nada.
            return
        self._show(resultado)
        if entrada is not None:
            # Saved by the run, once: here only shown, with what it compares to.
            self._pintar_historial(entradas, entrada)
            self._pintar_puntuacion(entrada)

    def _pintar_puntuacion(self, entrada) -> None:
        """La cifra comparable, y dónde cae entre las de su misma pieza.

        Las dos cosas pueden faltar por separado. Sin la duración canónica no
        hay cifra —una prueba de tres segundos y otra de treinta no se ponen
        juntas—, y aun teniéndola puede no haber con qué compararla, que es lo
        normal mientras la tabla esté vacía. Cada hueco se explica en vez de
        dejar la tarjeta a medias.
        """
        puntos = score.compute(entrada.scores, entrada.threads)
        if puntos is None:
            self.score_card.hide()
            return
        un_hilo, multi = puntos
        self.score_value.setText(_("bench.score.value").format(n=render.thousands(multi)))
        self.score_detail.setText(render.counted(
            "bench.score.single", entrada.threads, n=render.thousands(un_hilo),
            cpu=entrada.cpu, hilos=entrada.threads))

        # Compararse con otros equipos pide la duración canónica; compararse
        # consigo mismo, no. Son dos preguntas y se contestan por separado.
        if not score.comparable(entrada.seconds):
            self.score_bar.set_comparacion(None)
            self.score_range.setText(_("bench.score.onlyown").format(
                s=f"{score.CANONICAL_SECONDS:.0f}"))
            self.score_card.show()
            return

        comparacion = score.compare(entrada.cpu, multi)
        self.score_bar.set_comparacion(comparacion)
        if comparacion is None:
            self.score_range.setText(_("bench.score.alone"))
        else:
            clave = ("bench.score.normal" if comparacion.normal
                     else "bench.score.above" if comparacion.deviation > 0
                     else "bench.score.below")
            self.score_range.setText(
                _(clave).format(pct=f"{abs(comparacion.deviation) * 100:.0f}",
                                min=render.thousands(comparacion.minimum),
                                max=render.thousands(comparacion.maximum),
                                n=comparacion.samples))
        self.score_card.show()

    def _pintar_historial(self, entradas, actual=None) -> None:
        if not entradas:
            self.history_card.hide()
            return
        self._pintar_filas(entradas)
        # Trece filas repitiendo «otra escala» son ruido; el motivo es el
        # mismo para todas y se dice una vez.
        viejas = sum(1 for e in entradas if e.score_version != score.VERSION)
        self.history_note.setText(
            _("bench.history.oldscale").format(n=viejas) if viejas else "")
        self.history_note.setVisible(bool(viejas))
        self.clear_other_scales.setVisible(bool(viejas))
        self.history_card.show()

        if actual is not None:
            comparacion = history.compare(actual, entradas)
            if comparacion is not None:
                otra, cambio = comparacion
                signo = "+" if cambio >= 0 else ""
                self.history_card.set_title(
                    _("bench.compare.title").format(
                        signo=signo, pct=f"{cambio:.1f}", fecha=otra.when))
            self._avisar_de_la_deriva(actual, entradas)

    def _avisar_de_la_deriva(self, actual, entradas) -> None:
        """Lo que delata pasta seca o polvo: el mismo trabajo, más caliente.

        La puntuación aguanta mientras el ventilador compensa, así que subir
        de grados haciendo lo mismo se nota antes que bajar de cifra.
        """
        deriva = history.thermal_drift(actual, entradas)
        if deriva is None:
            self.deriva_hint.hide()
            return
        grados, cuantas = deriva
        pruebas = _("bench.runs.one" if cuantas == 1 else "bench.runs.many")
        clave = "bench.drift.hotter" if grados > 0 else "bench.drift.cooler"
        texto = _(clave).format(
            grados=render.temperature_difference(abs(grados), self._prefs.fahrenheit),
            n=cuantas, pruebas=pruebas)
        self.deriva_hint.setText(texto)
        self.deriva_hint.show()

    def _show(self, resultado: benchmark.Result) -> None:
        d = render.DASH
        hilos = max((m.threads for m in resultado.measures), default=1)

        filas = []
        fuera = False
        for carga in benchmark.WORKLOADS:
            uno = resultado.find(carga.key, 1)
            todos = resultado.find(carga.key, hilos)
            escala = resultado.scaling(carga.key, hilos)
            # El asterisco marca las que se miden y no puntúan. La cifra sale
            # igual: es de las buenas para diagnosticar, y esconderla dejaría
            # a quien mira sin saber que se midió.
            marca = "" if score.is_scored(carga.key) else " *"
            fuera = fuera or bool(marca)
            filas.append((
                carga.name + marca,
                f"{uno.per_second:.0f} op/s" if uno else d,
                f"{todos.per_second:.0f} op/s" if todos else d,
                f"×{escala}" if escala else d,
            ))
        self.results.set_rows(filas)
        # Si algún día puntúan todas, la leyenda sobra y se va: un pie que
        # explica una marca que no está es ruido permanente.
        self.results_note.setVisible(fuera)
        self.results_card.show()
        self.columns.show()

        c = resultado.conditions
        f = self.conditions.set
        f(_("bench.col.avgfreq"), render.hz(c.frequency_avg_hz))
        f(_("bench.cond.maxfreq"), render.hz(c.frequency_peak_hz))
        f(_("bench.cond.endfreq"), render.hz(c.frequency_end_hz),
          tooltip=_("bench.cond.endfreq.tip"))
        f(_("bench.cond.starttemp"), render.temperature(c.temperature_start_c,
                                                       self._prefs.fahrenheit))
        f(_("bench.cond.maxtemp"), render.temperature(c.temperature_peak_c,
                                                   self._prefs.fahrenheit))
        f(_("bench.cond.governor"), c.governor or d)
        f(_("bench.cond.epp"), c.energy_preference or d)
        # Las dos, y por separado. La de arriba se toma antes de empezar y la
        # otra vigila durante los dos minutos y medio que dura la prueba, así
        # que decían cosas distintas del mismo equipo: la ficha ponía «2.9 %»
        # al lado de un aviso que hablaba de un 60 %, y eso se lee como una
        # contradicción aunque las dos cifras sean ciertas. Van con la misma
        # forma que la temperatura, que ya tenía este problema resuelto.
        f(_("bench.cond.load"), render.percent(c.background_load),
          tooltip=_("bench.cond.load.tip"))
        f(_("bench.cond.maxload"), render.percent(c.background_peak),
          tooltip=_("bench.cond.maxload.tip"))

        clear_layout(self._warnings_host)
        for aviso in resultado.warnings:
            self._warnings_host.addWidget(
                Notice(_("bench.notice.compare"), aviso))

    def record(self, snapshot) -> None:
        """All it needs from a sample, also out of sight: `apply`."""
        self.apply(snapshot)

    def apply(self, snapshot) -> None:
        """La página no depende del muestreo, salvo para saber qué CPU es.

        El historial guarda contra qué procesador se midió: comparar la
        puntuación de este equipo con la de otro no significa nada, y en un
        portátil que cambia de dueño o en un banco de pruebas ese dato evita
        poner dos equipos en la misma tabla.
        """
        if snapshot.cpu.types:
            self._cpu_actual = render.cpu_short_name(snapshot.cpu.types[0].brand)

    def add_first(self, widget: QWidget) -> None:
        """Put `widget` at the top of the page, above this test."""
        self._layout.insertWidget(0, widget)

    def stop(self) -> None:
        self._run.cancel()
