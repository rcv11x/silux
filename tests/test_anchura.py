"""Ninguna página se sale por la derecha en la ventana compacta.

A 900×680 con la densidad compacta —el tamaño de las capturas de la
documentación y el de una ventana a media pantalla en un portátil—,
Rendimiento y Ajustes pintaban sus botones y sus párrafos cortados contra el
borde: alguna fila pedía más ancho mínimo del que había, el área de
desplazamiento no tiene barra horizontal y lo que sobraba simplemente no se
veía. Nada fallaba ni avisaba; solo se notaba mirando la captura.

Aquí se monta la ventana de verdad, se le da una muestra, se recorren las
catorce secciones y se mide cada widget visible contra el borde de la ventana.
La muestra es la del equipo que ejecuta la suite, que es lo que da nombres y
listas de verdad, más una batería para que la sección de Batería exista
también en un sobremesa. Lo que se exige —que nada se salga— vale para
cualquier hardware: no depende de que haya algo concreto que encontrar.
"""

import dataclasses
import os
import pathlib
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QAbstractScrollArea, QApplication, QWidget

from silux.model import Battery
from silux.settings import Preferences
from silux.ui import theme
from tests import muestras, qt
from tests.per_dump import per_dump

ANCHO, ALTO = 900, 680

BATERIA = Battery(
    name="BAT0", status="bat.status.discharging", percent=76.0,
    design_wh=57.0, full_wh=50.2, now_wh=38.1,
    voltage_v=11.9, design_voltage_v=11.55, power_w=8.4, cycles=212,
    manufacturer="SMP", model="5B10W13930", technology="Li-poly",
    charge_start_percent=75, charge_end_percent=80)


def _app():
    return qt.app()


def _asentar(app, veces=4):
    # Los layouts anidados dentro del área de desplazamiento necesitan más de
    # una pasada de eventos para asentarse, lo mismo que en `--screenshot`.
    for _vuelta in range(veces):
        app.processEvents()


class TestNadaSeSalePorLaDerecha(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = _app()
        prefs = Preferences(density="compact", window_width=ANCHO,
                            window_height=ALTO).normalized()
        theme.apply(cls.app, prefs.theme, prefs.density, prefs.font_scale)

        from silux.ui.app import SECTIONS, MainWindow

        cls.secciones = SECTIONS
        cls.ventana = MainWindow(prefs)
        cls.ventana.resize(ANCHO, ALTO)
        cls.ventana.show()

        muestra = dataclasses.replace(muestras.foto_real(), batteries=(BATERIA,))
        for _vuelta in range(3):
            cls.ventana._on_sample(muestra)
            _asentar(cls.app)

    @classmethod
    def tearDownClass(cls):
        cls.ventana.close()

    @staticmethod
    def _se_alcanza_desplazando(widget: QWidget, pagina: QWidget) -> bool:
        """Si lo que sobra de este widget se ve moviendo una barra horizontal.

        `Table` va en su propia zona de desplazamiento para que una tabla
        ancha no arrastre a la página: lo que queda a la derecha no está
        cortado, está a un gesto. La página no tiene esa barra, y lo que se
        salga de ella sí se pierde. Se mira que la barra exista de verdad y
        no solo que pudiera: una zona que no se desplaza recorta igual.
        """
        padre = widget.parentWidget()
        while padre is not None and padre is not pagina:
            zona = padre.parentWidget()
            if (isinstance(zona, QAbstractScrollArea) and zona is not pagina
                    and padre is zona.viewport()
                    and zona.horizontalScrollBarPolicy()
                    != Qt.ScrollBarPolicy.ScrollBarAlwaysOff
                    and zona.horizontalScrollBar().maximum() > 0):
                return True
            padre = zona
        return False

    def _desbordados(self) -> list[str]:
        ventana = self.ventana
        pagina = ventana.stack.currentWidget()
        fuera = []
        for widget in [pagina, *pagina.findChildren(QWidget)]:
            if not widget.isVisibleTo(ventana) or widget.width() <= 0:
                continue
            if self._se_alcanza_desplazando(widget, pagina):
                continue
            izquierda = widget.mapTo(ventana, QPoint(0, 0)).x()
            derecha = izquierda + widget.width()
            if izquierda < 0 or derecha > ventana.width():
                nombre = widget.objectName() or type(widget).__name__
                texto = getattr(widget, "text", lambda: "")()
                fuera.append(f"{nombre} «{str(texto)[:40]}» "
                             f"x={izquierda}..{derecha}")
        return fuera

    def test_las_catorce_secciones_caben_a_lo_ancho(self):
        self.assertEqual(self.ventana.width(), ANCHO)
        self.assertEqual(len(self.secciones), 14)
        for fila, (clave, _activa) in enumerate(self.secciones):
            with self.subTest(seccion=clave):
                self.ventana.nav.setCurrentRow(fila)
                _asentar(self.app)
                self.assertIs(self.ventana.stack.currentWidget(),
                              self.ventana.stack.widget(fila),
                              f"la sección {clave} no se abrió")
                fuera = self._desbordados()
                self.assertEqual(fuera, [], f"{clave}: se sale por la derecha "
                                            f"de {ANCHO} px:\n  " + "\n  ".join(fuera[:12]))

    def test_la_comprobacion_ve_lo_que_se_sale(self):
        """Sin esto, un `_desbordados` que no mirara nada daría verde."""
        from PySide6.QtWidgets import QLabel

        self.ventana.nav.setCurrentRow(0)
        _asentar(self.app)
        intruso = QLabel("ancho de más", self.ventana.stack.currentWidget())
        intruso.setGeometry(0, 0, ANCHO * 2, 20)
        intruso.show()
        try:
            self.assertTrue(any("ancho de más" in f for f in self._desbordados()))
        finally:
            intruso.hide()
            intruso.setParent(None)
            intruso.deleteLater()
            _asentar(self.app)


    def test_una_tabla_ancha_se_desplaza_y_no_cuenta_como_cortada(self):
        """Una tabla con más columnas de las que caben tiene su propia barra.

        Se vio en un equipo con dos monitores: la tabla de pantallas de
        Gráficos no cabe a 900 px, se desplaza, y sus celdas contaban como
        salidas de la ventana. Sin barra, las mismas celdas sí cuentan.
        """
        from silux.ui.widgets import Table

        self.ventana.nav.setCurrentRow(0)
        _asentar(self.app)
        pagina = self.ventana.stack.currentWidget()
        tabla = Table([f"columna {n}" for n in range(12)], parent=pagina)
        tabla.setGeometry(0, 0, 300, 80)
        tabla.set_rows([[f"un valor bastante largo {n}" for n in range(12)]])
        tabla.show()
        _asentar(self.app)
        try:
            self.assertGreater(tabla.horizontalScrollBar().maximum(), 0)
            self.assertFalse(any("un valor bastante largo" in f for f in self._desbordados()))
            tabla.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            _asentar(self.app)
            self.assertTrue(any("un valor bastante largo" in f for f in self._desbordados()))
        finally:
            tabla.hide()
            tabla.setParent(None)
            tabla.deleteLater()
            _asentar(self.app)


class TestLaFilaReparteSegunLoQuePidenSusHijos(unittest.TestCase):
    """`ResponsiveRow` cuenta con el mínimo de cada hijo, no solo con el suyo.

    Los números son los de Ajustes medidos en la ventana: la tarjeta de
    Muestreo pide 340 px y la de Apariencia 540. A 1280×800 la fila mide 1055
    y caben las dos (340 + 540 + el hueco); a 900×680 en compacto mide 713, no
    caben, y repartirlas en dos columnas era lo que empujaba la página fuera
    de la ventana.
    """

    class _Pide(QWidget):
        def __init__(self, ancho):
            super().__init__()
            self._ancho = ancho

        def minimumSizeHint(self):  # noqa: N802
            from PySide6.QtCore import QSize
            return QSize(self._ancho, 20)

    def _fila(self, ancho):
        from silux.ui.widgets import ResponsiveRow

        _app()
        fila = ResponsiveRow(min_item_width=110)
        fila.add(self._Pide(340))
        fila.add(self._Pide(540))
        fila.resize(ancho, 200)
        fila.show()
        _asentar(QApplication.instance())
        self.addCleanup(fila.close)
        return fila

    def test_si_caben_van_en_dos_columnas_aunque_no_midan_lo_mismo(self):
        self.assertEqual(self._fila(1055)._columns, 2)

    def test_si_no_caben_bajan_a_una(self):
        self.assertEqual(self._fila(713)._columns, 1)

    def test_y_no_le_pide_a_quien_la_contiene_mas_que_el_hijo_mas_ancho(self):
        # Si pidiera el ancho de la rejilla en dos columnas, la ensancharían
        # hasta él y su propia anchura le diría que caben.
        self.assertEqual(self._fila(713).minimumSizeHint().width(), 540)




def _cut_values(page) -> list[str]:
    """The values of name-and-value tables shown cut with «…»: they go down a
    line instead. «Linux 7.…» and «#1 SMP …» said nothing."""
    from silux.ui.widgets import ZERO_WIDTH_SPACE, InfoGrid

    cut = []
    for grid in page.findChildren(InfoGrid):
        for name, label in grid._values.items():
            if label.isVisibleTo(page) and label.text().replace(ZERO_WIDTH_SPACE, "") != label.full_text():
                cut.append(f"{name}: {label.full_text()[:50]}")
    return cut


def _cut_paragraphs(page) -> list[str]:
    """Wrapped texts in a row that folds into a column, given less height
    than their lines need at their width: they spilled over the setting's
    name above them. Elsewhere two more are known (docs/pendientes.md)."""
    from PySide6.QtWidgets import QLabel

    from silux.ui.widgets import FoldingRow

    def in_a_folding_row(widget) -> bool:
        while widget is not None and widget is not page:
            if isinstance(widget, FoldingRow):
                return True
            widget = widget.parentWidget()
        return False

    cut = []
    for label in page.findChildren(QLabel):
        if not (label.wordWrap() and label.text() and label.isVisibleTo(page)
                and in_a_folding_row(label)):
            continue
        needed = label.heightForWidth(label.width())
        if label.height() < needed:
            cut.append(f"«{label.text()[:40]}» {label.height()} of {needed} px")
    return cut


def _cut_details(page) -> list[str]:
    """The line under a big figure's name, cut: «en reposo · memoria 1544 …»."""
    from silux.ui.widgets import StatTile

    return [f"{tile.caption.text()}: {tile.detail.text()}" for tile in page.findChildren(StatTile)
            if tile.detail.isVisibleTo(page) and tile.detail.text().endswith("…")
            and not tile.detail.full_text().endswith("…")]


def _broken_bar_names(page) -> list[str]:
    """The names of the bars in more than one line."""
    from silux.ui.widgets import LevelList

    broken = []
    for bars in page.findChildren(LevelList):
        for name, row in bars._rows.items():
            if (row[0].isVisibleTo(page)
                    and row[0].heightForWidth(row[0].width()) > row[0].fontMetrics().height() * 1.5):
                broken.append(name)
    return broken


def _broken_picture_lines(page) -> list[str]:
    """«Pulsa Empezar para hacer la prueba.», painted over the render, in
    more than one line."""
    from silux.ui.renderview import RenderView

    return [view._teaser_text for view in page.findChildren(RenderView)
            if view.isVisibleTo(page) and view._teaser is not None and view._teaser_text
            and not view.teaser_in_one_line()]


def _scrolled_tables(page) -> list[str]:
    """The tables and trees with a side bar: a column out of sight. Devices'
    tree had its speeds there at 900 px. Not Sensors' tree, whose columns
    each one sets as wide as they like: at 900 px it does scroll
    (docs/pendientes.md)."""
    from PySide6.QtWidgets import QTreeView

    from silux.ui.sensortree import SensorTree
    from silux.ui.widgets import Table

    return [f"{'/'.join(getattr(table, '_headers', ())) or type(table).__name__}: "
            f"{table.horizontalScrollBar().maximum()} px out"
            for table in page.findChildren(Table) + page.findChildren(QTreeView)
            if table.isVisibleTo(page) and table.horizontalScrollBar().maximum() > 0
            and not isinstance(table, SensorTree)]


def _broken_buttons(page) -> list[str]:
    """The buttons with their words in more than one line."""
    from silux.ui.widgets import Button

    return [button.text() for button in page.findChildren(Button)
            if button.isVisibleTo(page) and button._lines > 1]


def _mixed_rows(page) -> list[str]:
    """The rows of cards where one has its values under their names and
    another beside them."""
    from silux.ui.widgets import InfoGrid, ResponsiveRow

    mixed = []
    for row in page.findChildren(ResponsiveRow):
        tops = {}
        for card in row._a_la_vista():
            for grid in card.findChildren(InfoGrid):
                if grid.isVisibleTo(page) and any(
                        label.isVisibleTo(page) for label in grid._names.values()):
                    tops.setdefault(card.y(), []).append(grid)
        for grids in tops.values():
            if len({grid._stacked for grid in grids}) > 1:
                mixed.append(", ".join(f"{next(iter(g._names))}: "
                                       f"{'under' if g._stacked else 'beside'}" for g in grids))
    return mixed


def _short_controls(page) -> list[str]:
    """The buttons, lists and boxes shown lower than their own text: a fixed
    height that didn't grow with the font cuts them."""
    from PySide6.QtWidgets import QAbstractButton, QComboBox

    from silux.ui.widgets import Button

    short = []
    for control in page.findChildren(QAbstractButton) + page.findChildren(QComboBox):
        if not control.isVisibleTo(page):
            continue
        lines = control._lines if isinstance(control, Button) else 1
        if control.height() < control.fontMetrics().height() * lines:
            text = control.text() if isinstance(control, QAbstractButton) else control.currentText()
            short.append(f"{type(control).__name__} «{text[:30]}» {control.height()} px")
    return short


def list_content_width(box) -> int:
    """A list's longest choice with the list's own margin and arrow."""
    from PySide6.QtCore import QSize
    from PySide6.QtWidgets import QStyle, QStyleOptionComboBox

    metrics = box.fontMetrics()
    text = max(metrics.horizontalAdvance(box.itemText(i)) for i in range(box.count()))
    option = QStyleOptionComboBox()
    box.initStyleOption(option)
    return box.style().sizeFromContents(QStyle.ContentsType.CT_ComboBox, option,
                                        QSize(text, box.height()), box).width()


def _stretched_lists(page) -> list[str]:
    """The lists wider than their longest choice with the list's own margin
    and arrow, or than their least width when that is more: a list is never
    stretched to its row's width. Lists matched in one column
    (`widgets.match_widths`) go as wide as the widest of them."""
    from PySide6.QtWidgets import QComboBox

    wide = []
    for box in page.findChildren(QComboBox):
        if not box.isVisibleTo(page) or not box.count():
            continue
        whole = list_content_width(box)
        group = getattr(box, "width_group", None)
        if group:
            whole = max(list_content_width(other) for other in group if other.count())
        if box.width() > max(whole, box.minimumSizeHint().width()) + 1:
            wide.append(f"«{box.currentText()[:30]}» {box.width()} px of {whole}")
    return wide


class _EveryPageAt:
    """Every section of a dump's window at a font size and a width: nothing
    runs off the right edge, no value is cut and no control is cut."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _check(self, folder, density: str = "normal", scale: str = "máximo",
               width: int | None = None, snapshot=None, height: int = ALTO,
               whole_lines: bool = False, usual: bool = False):
        """`whole_lines`: that no short line is cut or broken either, which
        a window much narrower than a screen may do. `usual`: a width people
        use, where no table scrolls sideways, no button breaks its words and
        a row's cards are laid out alike."""
        from silux.ui.app import MainWindow
        from tests.test_equipos import shared_snapshot

        # Left exactly as found: the defaults aren't what other tests expect.
        from PySide6.QtGui import QPalette
        saved = (theme.METRICS, self.app.styleSheet(), QPalette(self.app.palette()),
                 self.app.style().name())

        def restore():
            theme.METRICS = saved[0]
            self.app.setStyle(saved[3])
            self.app.setPalette(saved[2])
            self.app.setStyleSheet(saved[1])

        # Put back once per test, to what it found before its first window:
        # each restore repolished the application again.
        if not getattr(self, "_restoring", False):
            self._restoring = True
            self.addCleanup(restore)
        metrics = theme.set_density(density, scale)
        width = width or metrics.min_window_w
        prefs = Preferences(density=density, font_scale=scale, window_width=width,
                            window_height=height).normalized()
        theme.apply(self.app, prefs.theme, prefs.density, prefs.font_scale)
        window = MainWindow(prefs)
        # Deleted once checked, before the next theme is applied
        # (`qt.close_and_delete`).
        try:
            window.resize(width, height)
            window.show()
            snapshot = snapshot or shared_snapshot(folder)
            for _vuelta in range(2):
                window._on_sample(snapshot)
                _asentar(self.app)
            probe = TestNadaSeSalePorLaDerecha.__new__(TestNadaSeSalePorLaDerecha)
            probe.ventana = window
            self.assertEqual(window.width(), width)
            for row in range(window.nav.count()):
                window.nav.setCurrentRow(row)
                # A button that breaks into three lines in a notice takes
                # five rounds to get their height, and some more beside a
                # logo that takes part of the width.
                _asentar(self.app, 6)
                for _round in range(6):
                    if not _short_controls(window.stack.currentWidget()):
                        break
                    _asentar(self.app, 1)
                with self.subTest(dump=folder.name, density=density, scale=scale,
                                  section=window.nav.item(row).text()):
                    self.assertEqual(probe._desbordados()[:12], [])
                    self.assertEqual(_cut_values(window.stack.currentWidget()), [])
                    self.assertEqual(_cut_paragraphs(window.stack.currentWidget()), [])
                    self.assertEqual(_short_controls(window.stack.currentWidget()), [])
                    self.assertEqual(_stretched_lists(window.stack.currentWidget()), [])
                    if usual or whole_lines:
                        self.assertEqual(_scrolled_tables(window.stack.currentWidget()), [])
                        self.assertEqual(_broken_buttons(window.stack.currentWidget()), [])
                        self.assertEqual(_mixed_rows(window.stack.currentWidget()), [])
                    if whole_lines:
                        self.assertEqual(_cut_details(window.stack.currentWidget()), [])
                        self.assertEqual(_broken_bar_names(window.stack.currentWidget()), [])
                        self.assertEqual(_broken_picture_lines(window.stack.currentWidget()), [])
        finally:
            qt.close_and_delete(window)


class TestTheLargestFontInANarrowWindow(_EveryPageAt, unittest.TestCase):
    """With the largest font, at the narrowest the window allows, no page of
    any dump runs off the right edge. Header lines that didn't wrap, rows of
    buttons, widths reserved as minimums and a row's column width scaled
    with the font pushed every page out at 760 px."""

    def _every_page(self, folder):
        self._check(folder)

    def test_compact_and_spacious_too(self):
        from tests.test_equipos import EQUIPOS

        for density in ("compact", "spacious"):
            self._check(EQUIPOS / "5800x3d", density)

    def _with_the_helper_out_of_date(self, folder):
        """Whoever installed the helper before an update sees «Update the
        helper» beside «Read with administrator permissions» in Memory and
        Storage: five buttons in the band."""
        from silux.privileged.client import PrivilegedClient
        from tests.test_equipos import foto

        with mock.patch.object(PrivilegedClient, "installed", return_value=True), \
             mock.patch.object(PrivilegedClient, "needs_reinstall", return_value=True):
            self._check(folder, snapshot=foto(folder)[0])


per_dump(TestTheLargestFontInANarrowWindow, "every_page", TestTheLargestFontInANarrowWindow._every_page)
per_dump(TestTheLargestFontInANarrowWindow, "with_the_helper_out_of_date",
         TestTheLargestFontInANarrowWindow._with_the_helper_out_of_date)


# The width every font size of Settings is checked at: a narrow window with
# the sidebar still there, which the largest one doesn't allow.
EVERY_FONT_WIDTH = 720


class TestEveryFontAt720(_EveryPageAt, unittest.TestCase):
    """Every page of every dump fits at 720 px with every font size Settings
    offers, its controls growing with the text and none cut. The largest is
    `TestTheLargestFontInANarrowWindow`'s: its narrowest window is wider."""

    def _every_page(self, folder):
        for scale in theme.FONT_SCALES:
            if theme._escalar(theme.NORMAL, theme.FONT_SCALES[scale]).min_window_w <= EVERY_FONT_WIDTH:
                self._check(folder, scale=scale, width=EVERY_FONT_WIDTH)


per_dump(TestEveryFontAt720, "every_page", TestEveryFontAt720._every_page)


class TestTheWindowItOpensWith(_EveryPageAt, unittest.TestCase):
    """At 900×680 with the letter it comes with: narrow and usual."""

    def _every_page(self, folder):
        self._check(folder, scale="normal", width=900, height=680, usual=True)


per_dump(TestTheWindowItOpensWith, "every_page", TestTheWindowItOpensWith._every_page)


# The screens Silux is checked on, as the desktop gives them to a program: a
# scaled one is that much smaller, with its pixels that much denser.
SCREENS = {
    "1366×768": (1366, 768, 1.0),
    "1920×1080": (1920, 1080, 1.0),
    "1920×1200": (1920, 1200, 1.0),
    "2560×1440": (2560, 1440, 1.0),
    "3840×2160": (3840, 2160, 1.0),
    "1920×1080 at 125 %": (1536, 864, 1.25),
    "1920×1080 at 150 %": (1280, 720, 1.5),
}
# What the desktop's panel and the window's title bar take of the height.
PANEL_AND_TITLE = 76


class TestEveryScreen(_EveryPageAt, unittest.TestCase):
    """Every page of every dump fits a window maximised on each screen of
    `SCREENS`, with the letter that comes by default."""

    def _every_page(self, folder):
        from silux.ui.theme import letter_size

        for name, (width, height, _scale) in SCREENS.items():
            height -= PANEL_AND_TITLE
            with self.subTest(screen=name):
                self._check(folder, scale=letter_size("auto", width, height),
                            width=width, height=height, whole_lines=True)

    def test_in_english_on_the_smallest(self):
        """Its words are others, and some longer."""
        from silux import i18n
        from tests.test_equipos import EQUIPOS

        width, height, _scale = SCREENS["1920×1080 at 150 %"]
        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language("en")
        for dump in ("5800x3d", "i5-12450h", "atom-n470", "ryzen7-5800x-nouveau", "qemu-kvm"):
            self._check(EQUIPOS / dump, scale="normal", width=width,
                        height=height - PANEL_AND_TITLE, whole_lines=True)

    def test_with_the_desktops_scaling(self):
        """In a process of its own, since Qt reads the scale as it starts:
        the pixels in between are where a text loses its last letter."""
        import subprocess
        import sys

        root = pathlib.Path(__file__).resolve().parent.parent
        scaled = {name: screen for name, screen in SCREENS.items() if screen[2] != 1.0}
        running = {}
        for name, (width, height, scale) in scaled.items():
            running[name] = subprocess.Popen(
                [sys.executable, "-W", "ignore", "-m", "tests.scaled_screen",
                 str(width), str(height - PANEL_AND_TITLE), "5800x3d", "i5-12450h"],
                cwd=root, env={**os.environ, "QT_SCALE_FACTOR": str(scale)},
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            # Never left running, whatever happens here.
            self.addCleanup(running[name].wait)
            self.addCleanup(running[name].kill)
        for name, process in running.items():
            try:
                said, _none = process.communicate(timeout=300)
            except subprocess.TimeoutExpired:
                process.kill()
                said, _none = process.communicate()
            with self.subTest(screen=name):
                self.assertEqual(process.returncode, 0, said[-4000:])
                self.assertIn(f"scale {scaled[name][2]:g}", said)


per_dump(TestEveryScreen, "every_page", TestEveryScreen._every_page)


def _first_snapshot(folder):
    """A dump's first snapshot: its rates still unknown."""
    from silux import volcado
    from silux.collector import Collector

    with volcado.mounted(folder):
        collector = Collector()
        try:
            return collector.snapshot()
        finally:
            collector.close()


class TestAWordInABigTile(unittest.TestCase):
    """«Calculando…» in place of a figure, on the first reading: at figure
    size it came out cut in narrow tiles («Calculandc» in CPU, «Calculando..»
    in Storage). It must fit whole with the normal font and the largest, from
    the narrowest window to a wide one: in between, the tiles go four to a
    row with room for their figures, not for a word."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _check(self, font_scale: str, cases):
        from PySide6.QtGui import QFontMetricsF, QPalette

        from silux.ui.app import MainWindow
        from silux.ui.widgets import _Cifra
        from tests.test_equipos import EQUIPOS

        saved = (theme.METRICS, self.app.styleSheet(), QPalette(self.app.palette()),
                 self.app.style().name())

        def restore():
            theme.METRICS = saved[0]
            self.app.setStyle(saved[3])
            self.app.setPalette(saved[2])
            self.app.setStyleSheet(saved[1])

        self.addCleanup(restore)
        metrics = theme.set_density("normal", font_scale)
        prefs = Preferences(font_scale=font_scale, window_width=metrics.min_window_w,
                            window_height=ALTO).normalized()
        theme.apply(self.app, prefs.theme, prefs.density, prefs.font_scale)
        for dump, sections in cases:
            window = MainWindow(prefs)
            self.addCleanup(window.close)
            window.show()
            first = _first_snapshot(EQUIPOS / dump)
            self.assertTrue(first.first_reading)
            window._on_sample(first)
            seen = 0
            for width in (metrics.min_window_w, 900, 1000, 1100, 1300, 1600):
                window.resize(max(width, metrics.min_window_w), ALTO)
                _asentar(self.app)
                for section in sections:
                    window.select_section(section)
                    _asentar(self.app)
                    page = window.stack.currentWidget()
                    for label in page.findChildren(_Cifra):
                        if not (label.palabra and label.isVisibleTo(page)):
                            continue
                        seen += 1
                        font = getattr(label, "word_font", label.font)()
                        with self.subTest(dump=dump, font=font_scale, width=width,
                                          section=section, word=label.text()):
                            # In fractions, as the painter elides.
                            self.assertLessEqual(
                                QFontMetricsF(font).horizontalAdvance(label.text()),
                                label.contentsRect().width())
            self.assertGreater(seen, 0, f"no word on {sections} of {dump}")

    def test_normal_font(self):
        self._check("normal", (("5800x3d", ("CPU", "Almacenamiento")), ("i5-8350u", ("Batería",))))

    def test_largest_font(self):
        self._check("máximo", (("5800x3d", ("CPU", "Almacenamiento")), ("i5-8350u", ("Batería",))))
