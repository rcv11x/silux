"""La ventana: adaptación al ancho, ajustes en caliente y persistencia.

Se ejecuta con la plataforma «offscreen» de Qt, así que no hace falta
pantalla ni sesión gráfica: vale igual en un portátil que en integración
continua.
"""

import os
import tempfile
import unittest
from unittest import mock
from tests import muestras, qt

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    HAS_QT = True
except ImportError:                                   # pragma: no cover
    HAS_QT = False


@unittest.skipUnless(HAS_QT, "PySide6 no está instalado")
class TestVentana(unittest.TestCase):
    app = None

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def setUp(self):
        from silux.ui import theme

        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": self._tmp.name})
        patch.start()
        self.addCleanup(patch.stop)
        theme.set_density("normal")
        self.addCleanup(theme.set_density, "normal")

    def _window(self, **kwargs):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        window = MainWindow(Preferences(**kwargs).normalized())
        window.show()
        self.addCleanup(window.close)
        return window

    # -- adaptación al ancho ------------------------------------------------

    def test_barra_lateral_se_esconde_en_ventanas_estrechas(self):
        from silux.ui.app import NAV_HIDE_BELOW

        window = self._window(window_width=900, window_height=680)
        self.app.processEvents()
        self.assertTrue(window.nav_panel.isVisible())
        self.assertFalse(window._compact_nav.isVisible())

        window.resize(NAV_HIDE_BELOW - 60, 620)
        self.app.processEvents()
        self.assertFalse(window.nav_panel.isVisible())
        self.assertTrue(window._compact_nav.isVisible())


    def test_el_selector_compacto_cambia_de_seccion(self):
        window = self._window(window_width=470, window_height=620)
        self.app.processEvents()
        # Se busca por nombre, no por posición: añadir secciones no debe
        # romper el test.
        window._compact_nav.setCurrentIndex(window._compact_nav.findText("Ajustes"))
        self.app.processEvents()
        self.assertIs(window.stack.currentWidget(), window.settings_page)

    def test_the_section_selector_goes_on_top_as_wide_as_the_page(self):
        # In the status bar, at the bottom left, it looked out of place.
        from tests import geometry

        window = self._window(window_width=470, window_height=620)
        geometry.settle(self.app)
        combo, stack = window._compact_nav, window.stack
        self.assertFalse(window.statusBar().isAncestorOf(combo))
        top_left = combo.mapTo(window, combo.rect().topLeft())
        stack_top_left = stack.mapTo(window, stack.rect().topLeft())
        self.assertLessEqual(top_left.y() + combo.height(), stack_top_left.y())
        self.assertEqual((top_left.x(), combo.width()), (stack_top_left.x(), stack.width()))

    def test_and_it_stays_so_after_a_theme_change(self):
        # A theme change rebuilds the window's middle.
        import dataclasses

        from tests import geometry

        window = self._window(window_width=470, window_height=620)
        window._on_preferences(dataclasses.replace(window.prefs, theme="light"))
        geometry.settle(self.app)
        combo, stack = window._compact_nav, window.stack
        self.assertTrue(combo.isVisible())
        self.assertEqual(combo.width(), stack.width())
        window._compact_nav.setCurrentIndex(window._compact_nav.findText("Sensores"))
        self.app.processEvents()
        self.assertIs(window.stack.currentWidget(), window.monitor_page)


    # -- ajustes en caliente ------------------------------------------------

    def test_cambiar_el_intervalo_no_reconstruye_la_interfaz(self):
        from dataclasses import replace

        window = self._window(interval_s=1.0)
        pagina = window.cpu_page
        window._on_preferences(replace(window.prefs, interval_s=2.5))
        self.assertIs(window.cpu_page, pagina)
        self.assertEqual(window.sampler._interval_ms, 2500)

    def test_cambiar_la_densidad_reconstruye_y_aplica_metricas(self):
        from dataclasses import replace
        from silux.ui import theme

        window = self._window(density="normal", font_scale="normal")
        page = window.cpu_page

        window._on_preferences(replace(window.prefs, density="compact"))
        self.app.processEvents()
        # Each density's sizes, at the normal letter.
        self.assertEqual(theme.METRICS,
                         theme._escalar(theme.COMPACT, theme.FONT_SCALES["normal"]))
        self.assertIsNot(window.cpu_page, page)

    def test_cambiar_de_tema_cambia_la_paleta(self):
        from dataclasses import replace
        from silux.ui import theme

        window = self._window(theme="light")
        self.assertEqual(window._palette, theme.LIGHT)
        window._on_preferences(replace(window.prefs, theme="dark"))
        self.assertEqual(window._palette, theme.DARK)

    def test_las_preferencias_se_guardan_al_cambiarlas(self):
        from dataclasses import replace
        from silux import settings

        window = self._window()
        window._on_preferences(replace(window.prefs, temperature_unit="f", interval_s=3.0))
        recargado = settings.load()
        self.assertEqual(recargado.temperature_unit, "f")
        self.assertEqual(recargado.interval_s, 3.0)

    def test_el_tamano_de_ventana_se_recuerda_al_cerrar(self):
        from silux import settings

        window = self._window(window_width=900, window_height=680)
        window.resize(760, 540)
        self.app.processEvents()
        window.close()
        recargado = settings.load()
        self.assertEqual((recargado.window_width, recargado.window_height), (760, 540))

    # -- tema ---------------------------------------------------------------

    def test_los_iconos_de_flecha_se_generan_y_se_cachean(self):
        from silux.ui import theme

        primera = theme._arrow_icon(theme.DARK.muted, True)
        self.assertTrue(os.path.exists(primera))
        self.assertIs(theme._arrow_icon(theme.DARK.muted, True).__class__, str)
        self.assertEqual(theme._arrow_icon(theme.DARK.muted, True), primera)
        # Distinto color o sentido, distinto fichero.
        self.assertNotEqual(theme._arrow_icon(theme.DARK.accent, True), primera)
        self.assertNotEqual(theme._arrow_icon(theme.DARK.muted, False), primera)

    def test_apply_deja_estilo_paleta_y_hoja(self):
        from silux.ui import theme

        from PySide6.QtGui import QColor, QPalette

        palette = theme.apply(self.app, "dark", "compact")
        self.assertEqual(palette, theme.DARK)
        self.assertEqual(theme.METRICS, theme.COMPACT)
        self.assertIn("QFrame#Card", self.app.styleSheet())
        # La QPalette importa tanto como la hoja: es de donde Qt saca los
        # colores que dibuja por su cuenta (flechas, selección, cursor).
        self.assertEqual(
            self.app.palette().color(QPalette.ColorRole.Window),
            QColor(theme.DARK.bg),
        )
        theme.apply(self.app, "light", "normal")
        self.assertEqual(
            self.app.palette().color(QPalette.ColorRole.Window),
            QColor(theme.LIGHT.bg),
        )

    # -- datos --------------------------------------------------------------



    def test_la_ventana_no_baja_del_suelo_de_su_densidad(self):
        from silux.ui import theme

        for densidad, metrics in (("normal", theme.NORMAL), ("compact", theme.COMPACT)):
            with self.subTest(densidad=densidad):
                theme.set_density(densidad)
                window = self._window(density=densidad)
                window.resize(10, 10)
                self.app.processEvents()
                self.assertGreaterEqual(window.width(), metrics.min_window_w)
                self.assertGreaterEqual(window.height(), metrics.min_window_h)

    def test_el_contenido_cabe_en_el_suelo_sin_recortarse(self):
        """Ninguna página debe pedir más ancho del que hay en el tamaño mínimo.

        Con la barra de desplazamiento horizontal desactivada, un contenido
        más ancho que el viewport no se desplaza: se recorta en silencio. Es
        el fallo que se veía al encoger la ventana, y por eso se comprueba
        página a página y en las dos densidades.
        """
        from silux.ui import theme

        muestra = muestras.foto_real()
        for densidad, metrics in (("normal", theme.NORMAL), ("compact", theme.COMPACT)):
            theme.set_density(densidad, "normal")
            window = self._window(density=densidad, font_scale="normal")
            window.resize(metrics.min_window_w, metrics.min_window_h)
            window._on_sample(muestra)
            self.app.processEvents()

            for nombre in ("cpu_page", "monitor_page", "caches_page"):
                page = getattr(window, nombre)
                with self.subTest(densidad=densidad, pagina=nombre):
                    self.assertLessEqual(
                        page.widget().minimumSizeHint().width(),
                        page.viewport().width(),
                    )

    def test_fahrenheit_cambia_la_unidad_de_la_ficha(self):
        from dataclasses import replace

        window = self._window(temperature_unit="c")
        window.select_section("CPU")
        window._on_sample(muestras.foto_real())
        self.assertEqual(window.cpu_page.live.tile_temp.unit.text(), "°C")

        window._on_preferences(replace(window.prefs, temperature_unit="f"))
        window._on_sample(muestras.foto_real())
        self.assertEqual(window.cpu_page.live.tile_temp.unit.text(), "°F")


    def test_los_extremos_sobreviven_a_un_cambio_de_tema(self):
        """Perder mínimos y máximos por cambiar de tema sería inaceptable."""
        from dataclasses import replace

        window = self._window(theme="light")
        window._on_sample(muestras.foto_real())
        window._on_sample(muestras.foto_real())
        seguidos = len(window._tracker)
        self.assertGreater(seguidos, 0)

        window._on_preferences(replace(window.prefs, theme="dark"))
        self.app.processEvents()
        self.assertIs(window.monitor_page._tracker, window._tracker)
        self.assertEqual(len(window._tracker), seguidos)



@unittest.skipUnless(HAS_QT, "PySide6 no está instalado")
class TestVentanaQueSoloSeMira(unittest.TestCase):
    """Los tests que montan la ventana de siempre y no le cambian nada.

    Comparten una, con las preferencias de fábrica y una muestra de este
    equipo. Montar la ventana entera para leerle un título era lo que más
    pesaba de este archivo. Quien cambie una preferencia, el tamaño o el tema
    va en `TestVentana`, que monta la suya en cada test.
    """

    @classmethod
    def setUpClass(cls):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.app import MainWindow

        cls.app = qt.app()
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp.name})
        patch.start()
        cls.addClassCleanup(patch.stop)
        theme.set_density("normal")
        cls.window = MainWindow(Preferences().normalized())
        cls.window.show()
        # Se apila la última, para que corra la primera: la ventana guarda sus
        # preferencias al cerrarse, y tiene que ser en la carpeta temporal.
        cls.addClassCleanup(cls.window.close)
        cls.window._on_sample(muestras.foto_real())
        cls.app.processEvents()

    def test_el_selector_compacto_ofrece_solo_secciones_reales(self):
        from silux.ui.app import SECTIONS

        window = self.window
        self.app.processEvents()
        # Lo que enseña el selector es el nombre traducido; lo que hay en
        # SECTIONS son las claves.
        from silux.i18n import _

        disponibles = [_(name) for name, enabled in SECTIONS if enabled]
        self.assertEqual(
            [window._compact_nav.itemText(i) for i in range(window._compact_nav.count())],
            disponibles,
        )

    def test_todas_las_secciones_activas_tienen_pagina(self):
        from silux.ui.app import SECTIONS

        window = self.window
        activas = sum(1 for _nombre, enabled in SECTIONS if enabled)
        self.assertEqual(window.stack.count(), activas)
        for row in range(window.nav.count()):
            item = window.nav.item(row)
            if item.flags():                            # solo las habilitadas
                window.nav.setCurrentRow(row)
                self.app.processEvents()
                self.assertIsNotNone(window.stack.currentWidget())

    def test_una_muestra_real_llena_la_pagina(self):
        window = self.window
        window.select_section("CPU")            # painted when opened
        self.app.processEvents()
        self.assertNotEqual(window.cpu_page.title.text(), "Leyendo el procesador…")
        self.assertIn("núcleos", window.cpu_page.subtitle.text())

    def test_la_pagina_de_caches_se_llena(self):
        window = self.window
        window.select_section("Cachés")         # se pinta al abrirla
        self.app.processEvents()
        page = window.caches_page
        self.assertIn("caché en total", page.total.text())
        self.assertGreater(page.table._rows, 0)

    def test_lo_que_hace_el_procesador_esta_en_la_pagina_del_procesador(self):
        """Las cifras vivas y la rejilla de núcleos viven en CPU, no en Sensores.

        Estuvieron en Sensores una temporada, con la idea de separar «qué hay»
        de «qué está haciendo». En la práctica no funcionó: quien abre la ficha
        del procesador quiere ver a cuánto va, y en Sensores ocupaban media
        pantalla dejando el árbol —que es lo propio de esa página— en una
        rendija.

        Sensores se queda con lo suyo: todos los sensores del equipo, con sus
        mínimos y máximos, que es lo que no cabe en ninguna otra parte.
        """
        window = self.window
        for vivo in ("tile_temp", "tile_freq", "cores"):
            self.assertTrue(hasattr(window.cpu_page.live, vivo))
        for vivo in ("tile_temp", "cores"):
            self.assertFalse(hasattr(window.monitor_page, vivo),
                             f"{vivo} sigue en Sensores")
        self.assertTrue(hasattr(window.monitor_page, "tree"))


if __name__ == "__main__":
    unittest.main()


class TestLaSalidaParaLosDatosBloqueados(unittest.TestCase):
    """Decir que falta un dato por permisos y no ofrecer darlos.

    La barra de estado ya contaba «1 dato requiere permisos», y eso era todo:
    el único botón para darlos vivía dentro de Memoria, Gráficos y
    Almacenamiento. Un usuario con el consumo del procesador en blanco tenía el
    aviso delante y la salida en otra sección, que es la misma lección que ya
    estaba escrita para el aviso de Gráficos y que aquí faltaba por aplicar.

    Ahora el propio renglón es el botón, y la página de CPU lleva el suyo
    dentro del aviso.
    """

    app = None

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": self._tmp.name})
        patch.start()
        self.addCleanup(patch.stop)

    def _snapshot(self, con_nota):
        from silux.model import Need, Note, Snapshot

        notas = ()
        if con_nota:
            notas = (Note(path="cpu.power_w", need=Need.ROOT,
                          message="El consumo lo publica un registro del "
                                  "procesador que el kernel reserva al "
                                  "administrador.",
                          hint=""),)
        from silux.model import Board, Clocks, CpuInfo, CpuType, System

        # Con un tipo de núcleo: la página se planta antes de pintar los
        # avisos si no reconoce el procesador.
        cpu = CpuInfo(types=(CpuType(key="general", label="general",
                                     brand="AMD Ryzen 7 7445HS w/ Radeon 740M Graphics",
                                     cores=6, threads=12,
                                     clocks=Clocks(base_hz=3_200_000_000)),))
        return Snapshot(monotonic_ns=0, notes=notas, cpu=cpu,
                        board=Board(), system=System())

    def _window(self):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        window = MainWindow(Preferences().normalized())
        window.show()
        self.addCleanup(window.close)
        return window

    @staticmethod
    def _sin_permisos():
        """El 5800X3D volcado, que es sin permisos: le faltan tres datos."""
        from tests.test_equipos import EQUIPOS, foto

        return foto(EQUIPOS / "5800x3d")[0]

    def test_sin_nada_bloqueado_no_hay_boton(self):
        window = self._window()
        window._on_sample(self._snapshot(False))
        self.app.processEvents()
        self.assertFalse(window._blocked.isVisible())

    def test_con_algo_bloqueado_sale_y_dice_cuantos(self):
        window = self._window()
        f = self._sin_permisos()
        window._on_sample(f)
        self.app.processEvents()
        self.assertTrue(window._blocked.isVisible())
        self.assertIn(str(len(f.permission_notes)), window._blocked.text())
        self.assertEqual(len(f.permission_notes), 3)

    def test_cuenta_lo_mismo_que_el_aviso_de_inicio(self):
        # Dos números distintos para lo mismo, uno arriba y otro abajo, es lo
        # que había: la barra contaba todas las notas de permisos y prometía
        # también las que el ayudante no sabe leer.
        window = self._window()
        f = self._sin_permisos()
        window._on_sample(f)
        self.app.processEvents()
        aviso = window.home_page.permission_notice
        self.assertIn(str(len(aviso.lines)), window._blocked.text())
        self.assertIn(str(len(aviso.lines)), aviso.title.text())

    def test_una_nota_que_el_ayudante_no_resuelve_no_se_cuenta(self):
        # La de `_snapshot`: de permisos, pero sin nombre y sin ayudante.
        window = self._window()
        window._on_sample(self._snapshot(True))
        self.app.processEvents()
        self.assertFalse(window._blocked.isVisible())

    def test_la_barra_no_lleva_jerga(self):
        window = self._window()
        f = self._sin_permisos()
        window._on_sample(f)
        texto = window._status.full_text()
        for fuente in f.capabilities:
            self.assertNotIn(fuente, texto)
        self.assertNotIn("sensores", texto)
        self.assertIn("espacio", texto)

    def test_el_texto_no_empieza_pegado_al_borde(self):
        window = self._window()
        self.assertGreater(window._status.contentsMargins().left(), 0)

    def test_inicio_no_repite_el_aviso_en_una_insignia(self):
        window = self._window()
        window._on_sample(self._sin_permisos())
        self.assertFalse([c for c in window.home_page._chips if "dato" in c])

    def test_el_renglon_se_puede_pulsar_y_pide_los_permisos(self):
        """Lo que lo distingue del texto de antes."""
        window = self._window()
        window._on_sample(self._sin_permisos())
        self.app.processEvents()

        with mock.patch.object(window, "_on_elevation_requested") as pedir:
            window._blocked.clicked.disconnect()
            window._blocked.clicked.connect(pedir)
            window._blocked.click()
        pedir.assert_called_once()

    def test_la_pagina_de_cpu_puede_pedirlos_ella_sola(self):
        """Quien lee por qué falta el consumo es quien quiere arreglarlo."""
        window = self._window()
        self.assertTrue(hasattr(window.cpu_page, "elevation_requested"),
                        "la página de CPU no sabe pedir permisos")

    def test_el_aviso_de_cpu_trae_su_boton(self):
        from silux.model import Need

        window = self._window()
        window.cpu_page.apply(self._snapshot(True))
        self.app.processEvents()

        # A line of the header, with its button.
        avisos = window.cpu_page._permission_host
        botones = []
        for indice in range(avisos.count()):
            widget = avisos.itemAt(indice).widget()
            if widget is not None and getattr(widget, "action_button", None):
                botones.append(widget.action_button)
        self.assertTrue(botones, "el aviso de permisos sale sin botón al lado")

    def test_los_avisos_salen_aunque_no_se_reconozca_el_procesador(self):
        """Que es cuando más falta hace decir por qué falta algo.

        La página se plantaba antes de pintarlos si `cpu.types` venía vacío, o
        sea justo en un equipo raro o en un ARM sin entrada en la base de
        datos: el usuario se quedaba mirando una pantalla vacía sin nada que
        le explicara qué había pasado.
        """
        from silux.model import Board, CpuInfo, Need, Note, Snapshot, System

        window = self._window()
        sin_cpu = Snapshot(
            monotonic_ns=0, cpu=CpuInfo(), board=Board(), system=System(),
            notes=(Note(path="cpu", need=Need.DATABASE,
                        message="Este procesador no está en la base de datos.",
                        hint=""),))
        window.cpu_page.apply(sin_cpu)
        self.app.processEvents()

        avisos = window.cpu_page._notices_host
        self.assertGreater(avisos.count(), 0,
                           "sin tipos de núcleo no se pinta ningún aviso")


@unittest.skipUnless(HAS_QT, "PySide6 no está instalado")
class TestLaCabeceraDeSensoresNoEnsanchaLaPagina(unittest.TestCase):
    """La cabecera de Sensores cabe en la página también con letra ancha.

    `test_el_contenido_cabe_en_el_suelo_sin_recortarse` falló en el CI por
    tres píxeles: 643 de ancho mínimo en una página de 640. En esa cabecera
    van el título, «· 186 en 29 dispositivos», el buscador y dos botones, y
    con DejaVu, que es la tipografía del runner y es más ancha que la de
    aquí, no cabía. Lo que puede ceder en esa fila es el contador, que se
    corta, y el buscador, que encoge; los botones no.

    La tipografía se pone a mano donde la hay: es lo que reproduce el fallo.
    """

    ANCHA = "DejaVu Sans"

    def _pagina(self, contador):
        from silux.settings import Preferences
        from silux.tracking import Tracker
        from silux.ui import theme
        from silux.ui.pages.monitor import MonitorPage

        app = qt.app()
        theme.set_density("normal", "normal")
        pagina = MonitorPage(theme.palette_for(app, "dark"),
                             Preferences(font_scale="normal").normalized(), Tracker())
        pagina.apply(muestras.foto_real())
        pagina._cuenta_completa = contador
        pagina._actualizar_cuenta()
        pagina.show()
        self.addCleanup(pagina.close)
        for _vez in range(4):
            app.processEvents()
        return pagina

    def test_el_contador_y_el_buscador_ceden(self):
        pagina = self._pagina("· 1888 sensores en 288 dispositivos de este equipo, que son muchos")
        self.assertLessEqual(pagina.count.minimumSizeHint().width(), 48)
        self.assertIn("1888", pagina.count.full_text())
        self.assertLessEqual(pagina.search.minimumSizeHint().width(), 80)
        self.assertLessEqual(pagina.search.maximumWidth(), 190)

    def test_the_count_is_whole_or_not_there(self):
        """At 900 px it was «Sensores: …», which told nothing."""
        text = "Sensores: 99 en 11 dispositivos"
        page = self._pagina(text)
        seen = set()
        for width in range(660, 1401, 20):
            page.resize(width, 680)
            qt.app().processEvents()
            shown = page.count.text().replace("\u200b", "")
            with self.subTest(width=width):
                self.assertIn(shown, ("", text))
                if not shown:
                    self.assertIn(text, page.count.toolTip())
            seen.add(shown)
        self.assertEqual(seen, {"", text})

    def test_el_contador_se_ve(self):
        # After a stretch it got no room at all: «SENSORES» showed alone, and
        # without the title the row's left was empty.
        pagina = self._pagina("Sensores: 99 en 11 dispositivos")
        pagina.resize(1400, 800)
        qt.app().processEvents()
        self.assertTrue(pagina.count.isVisibleTo(pagina))
        self.assertGreaterEqual(pagina.count.width(),
                                pagina.count.fontMetrics().horizontalAdvance(
                                    "Sensores: 99 en 11 dispositivos"))

    def test_con_letra_ancha_cabe_en_el_suelo_de_la_ventana(self):
        from PySide6.QtGui import QFont, QFontDatabase

        app = qt.app()                  # antes de preguntar por las tipografías
        if self.ANCHA not in QFontDatabase.families():
            self.skipTest(f"no está instalada {self.ANCHA}")
        # El tema entero, no solo la densidad: la hoja de estilos lleva el
        # tamaño de letra, y la que haya dejado puesta otro test del mismo
        # proceso cambia lo que mide la página.
        from silux.ui import theme
        theme.apply(app, "dark", "normal", "normal")
        anterior = app.font()
        app.setFont(QFont(self.ANCHA))
        self.addCleanup(app.setFont, anterior)
        pagina = self._pagina("· 186 en 29 dispositivos")
        # 640 es lo que le queda a la página con la ventana en su mínimo.
        self.assertLessEqual(pagina.widget().minimumSizeHint().width(), 640)
