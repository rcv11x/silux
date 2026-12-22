"""Sistema: reparto de memoria, tiempo encendido y lectura de /proc."""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux.model import Memory, System
from silux.providers import system as provider
from silux.providers.base import Draft
from tests import muestras, qt

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Valores reales de un equipo con 16 GB, en kibibytes.
MEMINFO = """MemTotal:       16180744 kB
MemFree:         1138988 kB
MemAvailable:    6745896 kB
Buffers:             312 kB
Cached:          9488712 kB
SwapCached:        12345 kB
SReclaimable:     187284 kB
Shmem:           3728208 kB
SwapTotal:       8388604 kB
SwapFree:        6356580 kB
"""


class TestRepartoDeMemoria(unittest.TestCase):
    def _memory(self) -> Memory:
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = pathlib.Path(carpeta) / "meminfo"
            ruta.write_text(MEMINFO, encoding="utf-8")
            with mock.patch.object(provider, "MEMINFO", str(ruta)):
                return provider.SystemState._memory()

    def test_lee_los_campos(self):
        memory = self._memory()
        self.assertEqual(memory.total_bytes, 16180744 * 1024)
        self.assertEqual(memory.available_bytes, 6745896 * 1024)
        self.assertEqual(memory.reclaimable_bytes, 187284 * 1024)

    def test_usada_es_la_definicion_de_free(self):
        # `free` calcula la usada como total menos disponible.
        memory = self._memory()
        self.assertEqual(memory.used_bytes, (16180744 - 6745896) * 1024)

    def test_la_cache_recuperable_descuenta_la_compartida(self):
        memory = self._memory()
        self.assertEqual(memory.cache_bytes,
                         (9488712 + 187284 - 3728208) * 1024)

    def test_los_segmentos_de_la_barra_suman_el_total(self):
        """Si no suman, la barra miente: o se pasa o deja hueco falso."""
        memory = self._memory()
        suma = (memory.apps_bytes + memory.cache_bytes
                + memory.buffers_bytes + memory.free_bytes)
        self.assertEqual(suma, memory.total_bytes)

    def test_aplicaciones_es_menor_que_usada(self):
        # La diferencia es la caché que el kernel no puede devolver.
        memory = self._memory()
        self.assertLess(memory.apps_bytes, memory.used_bytes)

    def test_porcentajes(self):
        memory = self._memory()
        self.assertAlmostEqual(memory.used_percent, 58.3, places=1)
        self.assertAlmostEqual(memory.swap_used_percent, 24.2, places=1)

    def test_sin_swap_no_hay_division_por_cero(self):
        self.assertEqual(Memory(total_bytes=1024).swap_used_percent, 0.0)

    def test_memoria_vacia_no_revienta(self):
        vacia = Memory()
        self.assertEqual(vacia.used_percent, 0.0)
        self.assertEqual(vacia.apps_bytes, 0)


class TestTiempoEncendido(unittest.TestCase):
    def setUp(self):
        try:
            from silux.ui.pages.system import format_uptime
        except ImportError:                             # pragma: no cover
            self.skipTest("PySide6 no está instalado")
        self.formato = format_uptime

    def test_formatos(self):
        self.assertEqual(self.formato(90), "1 min")
        self.assertEqual(self.formato(3 * 3600 + 7 * 60), "3 h 07 min")
        self.assertEqual(self.formato(2 * 86400 + 14 * 3600 + 7 * 60), "2 d 14 h 07 min")

    def test_cero(self):
        self.assertEqual(self.formato(0), "0 min")


class TestLecturaDeProc(unittest.TestCase):
    def test_los_hilos_salen_del_cuarto_campo_de_loadavg(self):
        with mock.patch.object(provider, "read_text", return_value="1.02 1.47 1.34 2/1688 235202"):
            self.assertEqual(provider.SystemState._threads(), 1688)

    def test_loadavg_ilegible_da_cero(self):
        with mock.patch.object(provider, "read_text", return_value="basura"):
            self.assertEqual(provider.SystemState._threads(), 0)
        with mock.patch.object(provider, "read_text", return_value=None):
            self.assertEqual(provider.SystemState._threads(), 0)

    def test_ficheros_abiertos(self):
        with mock.patch.object(provider, "read_text", return_value="23125\t0\t9223372036854775807"):
            self.assertEqual(provider.SystemState._open_files(), 23125)


class TestRecoleccionReal(unittest.TestCase):
    def test_identidad(self):
        draft = Draft()
        provider.SystemIdentity().collect(draft)
        self.assertIn("system", draft.capabilities)
        self.assertTrue(draft.system.kernel)
        self.assertTrue(draft.system.architecture)
        self.assertTrue(draft.system.hostname)

    @unittest.skipUnless(os.path.exists("/proc/meminfo"), "sin /proc/meminfo")
    def test_estado_y_sensores_de_memoria(self):
        draft = Draft()
        provider.SystemIdentity().collect(draft)
        provider.SystemState().collect(draft)

        self.assertGreater(draft.system.memory.total_bytes, 0)
        self.assertGreater(draft.system.processes, 0)
        self.assertGreater(draft.system.uptime_seconds, 0)

        claves = {s.key for s in draft.sensors}
        self.assertIn("memory/ram", claves)


@unittest.skipUnless(__import__("importlib").util.find_spec("PySide6"), "sin PySide6")
class TestColumnasDelArbol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = qt.app()

    def _tree(self):
        """Con sensores de muestra: estos tests miden cómo se reparte el
        sobrante, y eso arranca de lo que mide la columna de nombres. Con el
        árbol vacío de un equipo sin `hwmon` no sobra lo mismo y la curva se
        queda con lo que aquí no le toca."""
        from silux.ui import theme
        from silux.ui.sensortree import SensorTree

        from . import muestras

        tree = SensorTree(theme.DARK)
        tree.rebuild(muestras.arbol_de_sensores())
        return tree

    def test_las_cifras_se_quedan_pegadas_al_nombre(self):
        """En pantalla completa, estirar las columnas de datos mandaría las
        cifras a un palmo del sensor que nombran. El sobrante va al final."""
        tree = self._tree()
        tree.resize(1800, 800)
        tree.show()
        self.app.processEvents()

        nombres = tree.columnWidth(0)
        cifras = sum(tree.columnWidth(c) for c in range(1, 1 + tree.VALUE_COLUMNS))
        self.assertLess(nombres + cifras, 700, "los datos deben quedarse a la izquierda")

    def test_la_curva_se_lleva_parte_del_sobrante(self):
        """En una pantalla de 2560 quedaban mil píxeles vacíos a la derecha
        mientras la curva se apretaba en ciento veinte. Se queda con todo lo
        que sobra, y crece con la ventana; las columnas de cifras no se
        mueven de al lado del nombre."""
        tree = self._tree()
        tree.resize(1800, 800)
        tree.show()
        self.app.processEvents()
        cifras = [tree.columnWidth(c) for c in range(1, tree.TREND_COLUMN)]
        a_1800 = tree.columnWidth(tree.TREND_COLUMN)
        self.assertEqual(a_1800, tree.viewport().width() - tree.TREND_MARGIN
                         - sum(tree.columnWidth(c) for c in range(tree.TREND_COLUMN)))

        tree.resize(2400, 800)
        self.app.processEvents()
        self.assertEqual(tree.columnWidth(tree.TREND_COLUMN), a_1800 + 600)
        self.assertEqual([tree.columnWidth(c) for c in range(1, tree.TREND_COLUMN)], cifras)

    def test_en_una_ventana_estrecha_la_curva_no_se_come_nada(self):
        """Solo se reparte lo que sobra: si no sobra, se queda como estaba.

        La ventana se estrecha por debajo de lo que piden las columnas, medido
        sobre la marcha, en vez de a un ancho fijo. Con 700 px puestos a mano
        esto dependía de cuántos sensores tuviera quien ejecutara el test: en
        un equipo con noventa y nueve no sobra nada y pasa, y en uno con pocos
        sobra sitio, la curva se lo queda y el test falla sin que nada esté
        roto.
        """
        tree = self._tree()
        piden = sum(tree.columnWidth(c) for c in range(len(tree.COLUMNS)))
        tree.resize(max(200, piden - 150), 800)
        tree.show()
        self.app.processEvents()
        self.assertLess(tree.columnWidth(tree.TREND_COLUMN), tree.TREND_WIDTH + 20)

    def test_todas_las_columnas_visibles_se_pueden_arrastrar(self):
        from PySide6.QtWidgets import QHeaderView

        tree = self._tree()
        tree.show()
        self.app.processEvents()
        header = tree.header()
        # The curve takes what's left up to the edge: those before it are dragged.
        for column in range(tree.TREND_COLUMN):
            with self.subTest(columna=tree.COLUMNS[column]):
                self.assertEqual(header.sectionResizeMode(column),
                                 QHeaderView.ResizeMode.Interactive)
        # La última se queda con el sobrante y no se arrastra.
        self.assertEqual(header.sectionResizeMode(len(tree.COLUMNS) - 1),
                         QHeaderView.ResizeMode.Stretch)

    def test_los_anchos_guardados_se_aplican(self):
        """Lo que el usuario arrastró manda, siempre que quepa lo que hay."""
        tree = self._tree()
        tree.resize(1400, 600)
        tree.show()
        self.app.processEvents()
        anchos = (300, 200, 190, 180, 170, 130)
        tree.set_column_widths(anchos)
        # The curve isn't dragged: it takes what the others leave.
        self.assertEqual(tree.column_widths()[:tree.TREND_COLUMN], anchos[:tree.TREND_COLUMN])

    def test_unos_anchos_de_antes_de_la_curva_se_completan(self):
        """Los guardados por una versión con una columna menos vienen cortos.

        Sin completarlos, la columna nueva se queda con lo que Qt tuviera
        puesto —cero hasta que alguien la mida— y la curva no se ve. Es el caso
        de cualquiera que actualice sin borrar sus preferencias.
        """
        tree = self._tree()
        tree.resize(1400, 600)
        tree.show()
        self.app.processEvents()
        tree.set_column_widths((268, 111, 64, 72, 73))
        self.assertGreaterEqual(tree.columnWidth(tree.TREND_COLUMN), tree.TREND_WIDTH)

    def test_las_cifras_no_bajan_de_su_respiro(self):
        """Cuatro columnas de números alineados a la derecha y en
        monoespaciada, sin hueco entre ellas, se leen como un número largo, y
        la marca de arrastre de la cabecera acaba encima del último dígito.
        Los anchos guardados se respetan hacia arriba, nunca por debajo del
        contenido más su respiro."""
        tree = self._tree()
        tree.resize(1400, 600)
        tree.show()
        self.app.processEvents()
        tree.set_column_widths((300, 41, 41, 41, 41))
        for columna in range(1, 1 + tree.VALUE_COLUMNS):
            with self.subTest(columna=tree.COLUMNS[columna]):
                self.assertGreater(tree.columnWidth(columna), 41 + 10)

    def test_el_respiro_de_las_cifras_sigue_a_la_densidad(self):
        """Quien pide densidad compacta la pide también entre las cifras."""
        from silux.ui import theme

        tree = self._tree()
        previo = theme.METRICS
        try:
            theme.set_density("compact")
            estrecho = tree.RESPIRO_CIFRAS
            theme.set_density("spacious")
            ancho = tree.RESPIRO_CIFRAS
        finally:
            theme.METRICS = previo
        self.assertLess(estrecho, ancho)

    def test_restablecer_vuelve_a_los_automaticos(self):
        tree = self._tree()
        tree.show()
        self.app.processEvents()
        tree.set_column_widths((400, 200, 200, 200, 200))
        tree.reset_column_widths()
        self.assertLess(tree.columnWidth(1), 200)

    def test_el_ancho_automatico_tiene_topes(self):
        tree = self._tree()
        tree.resize(1400, 600)
        tree.show()
        self.app.processEvents()
        self.assertGreaterEqual(tree.columnWidth(0), 150)
        self.assertLessEqual(tree.columnWidth(0), 460)

    def test_un_ancho_absurdo_no_borra_los_nombres(self):
        """Los anchos guardados con otra densidad dejaban la columna tan
        estrecha que el sangrado y el icono se comían la etiqueta entera."""
        for width, least in ((1400, lambda tree: tree.NAME_FLOOR),
                             (500, lambda tree: tree._name_least())):
            with self.subTest(width=width):
                tree = self._tree()
                tree.resize(width, 600)
                tree.show()
                self.app.processEvents()
                tree.set_column_widths((20, 5, 5, 5, 5))
                self.assertGreaterEqual(tree.columnWidth(0), least(tree))

    def test_si_no_caben_las_columnas_el_arbol_se_desplaza(self):
        """Antes se recortaba la última columna en silencio. Con el nombre y
        las cifras en lo menos que pueden, y ni así."""
        from silux.ui import theme

        theme.set_density("spacious")
        tree = self._tree()
        tree.reset_column_widths()
        tree.resize(300, 600)
        tree.show()
        self.app.processEvents()
        self.assertGreater(sum(tree.column_widths()), 300)
        self.assertTrue(tree.horizontalScrollBar().isVisible())
        theme.set_density("normal")

    def test_la_cabecera_avisa_de_que_se_puede_arrastrar(self):
        """Qt cambia el cursor sobre el separador, pero eso solo se descubre
        por accidente: hace falta una marca visible."""
        from silux.ui.sensortree import ResizableHeader

        tree = self._tree()
        tree.show()
        self.app.processEvents()
        header = tree.header()
        self.assertIsInstance(header, ResizableHeader)

        borde = tree.columnWidth(0)
        self.assertEqual(header._divider_at(borde), 0)
        self.assertEqual(header._divider_at(borde // 2), -1)

    def test_la_densidad_amplia_deja_mas_aire_que_la_compacta(self):
        from silux.ui import theme

        anchos = {}
        for densidad in ("spacious", "compact"):
            theme.set_density(densidad)
            tree = self._tree()
            tree.resize(1400, 600)
            tree.show()
            self.app.processEvents()
            anchos[densidad] = sum(tree.column_widths()[:tree.TREND_COLUMN])
        theme.set_density("normal")
        self.assertGreater(anchos["spacious"], anchos["compact"])


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(__import__("importlib").util.find_spec("PySide6"), "sin PySide6")
class TestReutilizacionDeWidgets(unittest.TestCase):
    """Actualizar textos, no rehacer widgets.

    Recrear las etiquetas en cada muestreo dejaba miles vivas y hacía crecer
    la memoria medio megabyte por minuto. Estas pruebas fijan que las piezas
    que se refrescan a menudo reutilicen lo que ya existe.
    """

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = qt.app()

    def test_la_fila_de_insignias_reescribe_en_vez_de_recrear(self):
        from silux.ui.widgets import ChipRow

        fila = ChipRow()
        fila.set_chips(["Usada 6.5 GB", "Caché 8.1 GB", "Libre 1.2 GB"])
        originales = list(fila._widgets)

        fila.set_chips(["Usada 6.6 GB", "Caché 8.0 GB", "Libre 1.1 GB"])
        self.assertEqual(fila._widgets, originales, "no debe crear insignias nuevas")
        self.assertEqual(originales[0].text(), "Usada 6.6 GB")

    def test_cambiar_el_numero_de_insignias_sí_rehace(self):
        from silux.ui.widgets import ChipRow

        fila = ChipRow()
        fila.set_chips(["A", "B"])
        fila.set_chips(["A", "B", "C"])
        self.assertEqual(len(fila._widgets), 3)

    def test_la_tabla_reescribe_las_celdas(self):
        from silux.ui.widgets import Table

        tabla = Table(("Perfil", "Velocidad"), numeric=(False, True))
        tabla.set_rows([["JEDEC", "3200 MT/s"], ["XMP 1", "3600 MT/s"]])
        celdas = [list(fila) for fila in tabla._cells]

        tabla.set_rows([["JEDEC", "3201 MT/s"], ["XMP 1", "3600 MT/s"]])
        self.assertEqual([list(f) for f in tabla._cells], celdas)
        self.assertEqual(celdas[0][1].full_text(), "3201 MT/s")

    def test_cambiar_el_numero_de_filas_sí_rehace(self):
        from silux.ui.widgets import Table

        tabla = Table(("A", "B"))
        tabla.set_rows([["1", "2"]])
        tabla.set_rows([["1", "2"], ["3", "4"]])
        self.assertEqual(len(tabla._cells), 2)

    def test_muchos_refrescos_no_dejan_widgets_vivos(self):
        from PySide6.QtWidgets import QWidget
        from silux.collector import Collector
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.app import MainWindow

        theme.set_density("normal")
        ventana = MainWindow(Preferences(theme="dark"))
        ventana.show()
        self.addCleanup(ventana.close)
        # «Monitor» es el nombre de la clase de la página, no el de la
        # sección, que se llama «Sensores». Como `select_section` se tragaba
        # el que no existía, esta prueba de memoria llevaba visitando dos
        # páginas y no tres, y justo se dejaba fuera la del árbol de sensores,
        # que es la que más widgets monta. Ahora se comprueba que entra.
        for seccion in ("Sensores", "Memoria", "Sistema"):
            self.assertTrue(ventana.select_section(seccion), seccion)
        colector = Collector()
        colector.snapshot()

        for _ in range(5):
            ventana._on_sample(colector.snapshot())
        self.app.processEvents()
        antes = len(ventana.findChildren(QWidget))

        for _ in range(40):
            ventana._on_sample(colector.snapshot())
        self.app.processEvents()
        despues = len(ventana.findChildren(QWidget))

        self.assertLessEqual(despues - antes, 2,
                             f"cuarenta refrescos crearon {despues - antes} widgets")


class TestBuscadorDeSensores(unittest.TestCase):
    """El filtro del árbol. Con noventa y nueve sensores en ocho aparatos,
    encontrar «el de la VRAM» era plegar y desplegar ramas hasta dar con él."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = qt.app()

    def _tree(self):
        from silux.ui import theme
        from silux.ui.sensortree import SensorTree

        arbol = SensorTree(theme.DARK)
        arbol.rebuild(muestras.foto_real().sensor_tree())
        arbol.show()
        self.app.processEvents()
        return arbol

    def test_sin_texto_no_esconde_nada(self):
        arbol = self._tree()
        completos = arbol.coincidencias()
        arbol.set_filter("")
        self.assertEqual(arbol.coincidencias(), completos)

    def _arbol_inventado(self):
        """Un árbol que no depende de lo que tenga puesto quien ejecuta esto.

        Los tests que solo se comparan consigo mismos pueden leer los sensores
        de la máquina, pero los dos que exigen que un filtro encuentre algo,
        no: en una máquina sin `hwmon` no hay ninguna temperatura que buscar y
        el filtro acierta al no devolver nada. Fallaban en el CI, y aquí solo
        de vez en cuando, según lo que publicara el equipo en ese momento.
        """
        from silux.model import Sensor, SensorKind
        from silux.ui import theme
        from silux.ui.sensortree import SensorTree

        sensores = {
            "Procesador": {
                "cat.temperature": (
                    Sensor(key="k/1", chip="k10temp", device="Procesador",
                           label="Tctl", kind=SensorKind.TEMPERATURE, value=45.0),),
                "cat.clock": (
                    Sensor(key="k/2", chip="k10temp", device="Procesador",
                           label="Núcleo 0", kind=SensorKind.CLOCK, value=4000.0),),
            },
            "Placa base": {
                "cat.fan": (
                    Sensor(key="n/1", chip="nct6798", device="Placa base",
                           label="Ventilador de caja", kind=SensorKind.FAN,
                           value=900.0),),
            },
        }
        arbol = SensorTree(theme.DARK)
        arbol.rebuild(sensores)
        arbol.show()
        self.app.processEvents()
        return arbol

    def test_filtrar_deja_menos_de_lo_que_habia(self):
        arbol = self._arbol_inventado()
        completos = arbol.coincidencias()
        arbol.set_filter("tctl")
        self.assertLess(arbol.coincidencias(), completos)
        self.assertGreater(arbol.coincidencias(), 0)

    def test_el_nombre_del_aparato_tambien_busca(self):
        """La gente pide «los del 9070» tanto como «temperatura»."""

        arbol = self._tree()
        aparatos = list(muestras.foto_real().sensor_tree())
        if not aparatos:
            self.skipTest("esta máquina no publica sensores")
        arbol.set_filter(aparatos[0].split()[0].lower())
        self.assertGreater(arbol.coincidencias(), 0)

    def test_lo_que_no_casa_no_deja_nada_a_la_vista(self):
        """Cero es un resultado, no un fallo: hay que poder decirlo."""
        arbol = self._tree()
        arbol.set_filter("zzzz-no-existe")
        self.assertEqual(arbol.coincidencias(), 0)

    def test_quitar_el_filtro_lo_devuelve_todo(self):
        arbol = self._tree()
        completos = arbol.coincidencias()
        arbol.set_filter("temperatura")
        arbol.set_filter("")
        self.assertEqual(arbol.coincidencias(), completos)

    def test_buscar_abre_las_ramas(self):
        """Filtrar y dejar el resultado escondido dentro de una rama plegada
        no encuentra nada."""
        arbol = self._arbol_inventado()
        for indice in range(arbol.topLevelItemCount()):
            arbol.topLevelItem(indice).setExpanded(False)
        arbol.set_filter("tctl")
        visibles = [arbol.topLevelItem(i) for i in range(arbol.topLevelItemCount())]
        conresultados = [a for a in visibles if not a.isHidden()]
        self.assertTrue(conresultados)
        self.assertTrue(all(a.isExpanded() for a in conresultados))


class TestRamasRecordadas(unittest.TestCase):
    """Lo que el usuario dejó plegado sobrevive a cerrar el programa."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = qt.app()

    def _tree(self, plegadas=None):
        from silux.ui import theme
        from silux.ui.sensortree import SensorTree

        arbol = SensorTree(theme.DARK)
        arbol.set_collapsed(plegadas)
        arbol.rebuild(muestras.foto_real().sensor_tree())
        return arbol

    def test_sin_nada_guardado_se_abren_todas(self):
        """El primer arranque enseña de qué va la página sin tener que
        tocarla."""
        arbol = self._tree(None)
        for indice in range(arbol.topLevelItemCount()):
            self.assertTrue(arbol.topLevelItem(indice).isExpanded())

    def test_una_rama_guardada_como_plegada_nace_plegada(self):
        arbol = self._tree(None)
        if not arbol.topLevelItemCount():
            self.skipTest("esta máquina no publica sensores")
        clave = next(c for c, fila in arbol._rows.items() if fila is arbol.topLevelItem(0))

        otro = self._tree([clave])
        self.assertFalse(otro.topLevelItem(0).isExpanded())
        # Y las demás siguen abiertas: se guarda lo plegado, no lo abierto.
        if otro.topLevelItemCount() > 1:
            self.assertTrue(otro.topLevelItem(1).isExpanded())

    def test_lo_plegado_se_puede_recuperar_para_guardarlo(self):
        arbol = self._tree(None)
        if not arbol.topLevelItemCount():
            self.skipTest("esta máquina no publica sensores")
        arbol.topLevelItem(0).setExpanded(False)
        clave = next(c for c, fila in arbol._rows.items() if fila is arbol.topLevelItem(0))
        self.assertIn(clave, arbol.collapsed())


class TestRepartoDeLaRejillaDeNucleos(unittest.TestCase):
    """Cuántas celdas por fila. Con lo que cabe a secas, dieciséis hilos
    salían doce arriba y cuatro abajo, y ocho salían seis y dos."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = qt.app()

    def _matriz(self, hilos: int, ancho: int):
        from silux.ui import theme
        from silux.ui.corematrix import CoreMatrix

        matriz = CoreMatrix(theme.DARK)
        matriz.set_cores([{"name": f"CPU {i}", "detail": "", "usage": 0.0}
                          for i in range(hilos)])
        matriz.resize(ancho, 400)
        return matriz

    def _reparto(self, hilos: int, ancho: int) -> list[int]:
        columnas = self._matriz(hilos, ancho)._columns()
        return [min(columnas, hilos - i * columnas)
                for i in range((hilos + columnas - 1) // columnas)]

    def test_dieciseis_hilos_no_dejan_una_fila_de_cuatro(self):
        """Donde caben doce salían doce arriba y cuatro abajo. Dos filas de
        ocho se leen de un vistazo como los dos hilos por núcleo que casi
        siempre son."""
        self.assertEqual(self._reparto(16, 2000), [8, 8])

    def test_ocho_hilos_no_salen_seis_y_dos(self):
        """Cuánto se baja depende de lo ancha que sea la ventana; lo que no
        vale es dejar dos celdas sueltas debajo de seis."""
        reparto = self._reparto(8, 1200)
        self.assertGreaterEqual(reparto[-1] * 2, reparto[0], reparto)

    def test_la_ultima_fila_nunca_queda_casi_vacia(self):
        for hilos in (4, 6, 8, 12, 16, 20, 24, 32):
            for ancho in (700, 1100, 1500, 2000):
                with self.subTest(hilos=hilos, ancho=ancho):
                    reparto = self._reparto(hilos, ancho)
                    if len(reparto) > 1:
                        self.assertGreaterEqual(reparto[-1] * 2, reparto[0],
                                                f"{hilos} en {ancho}: {reparto}")

    def test_no_se_estrecha_mas_de_la_cuenta(self):
        """Quitar columnas ensancha las celdas: el reparto perfecto no vale a
        cualquier precio."""
        import math

        matriz = self._matriz(16, 1500)
        caben = max(1, int((matriz.width() + matriz.GAP)
                           // (matriz._cell_w + matriz.GAP)))
        self.assertGreaterEqual(matriz._columns(), math.ceil(caben * 0.6))

    def test_si_caben_todos_van_en_una_fila(self):
        self.assertEqual(self._reparto(4, 2400), [4])

    def test_una_ventana_estrechisima_sigue_dando_una_columna(self):
        self.assertGreaterEqual(self._matriz(16, 60)._columns(), 1)


class TestOrdenDelArbolDeSensores(unittest.TestCase):
    """Los aparatos salen como se buscan, no como los numeró el kernel.

    Sin ordenarlos van en el orden de los directorios de hwmon, que es un
    número arbitrario y cambia entre arranques: el procesador podía salir
    debajo de la tarjeta de red.
    """

    def _snapshot(self, dispositivos):
        """Cada aparato con la clase que le pone su proveedor.

        Los nombres van a propósito como salen de verdad y no como cuadraban:
        el del procesador es el corto que compone `short_brand` y no la cadena
        de CPUID, y el del disco lleva delante el «ATA» que pone sysfs. La
        versión anterior de estos tests los escribía casando, que es un estado
        que la ejecución real no produce nunca, y por eso el árbol llevaba
        abriéndose por el disco sin que ningún test se enterara.
        """
        from silux.model import (CpuInfo, CpuType, Disk, Gpu, Sensor,
                                 SensorKind, Snapshot)

        sensores = tuple(
            Sensor(key=f"k{i}", chip="c", device=nombre, label="l",
                   kind=SensorKind.TEMPERATURE, value=40.0, device_kind=clase)
            for i, (nombre, clase) in enumerate(dispositivos)
        )
        return Snapshot(
            monotonic_ns=0,
            cpu=CpuInfo(types=(CpuType(key="general", label="g",
                                       brand="AMD Ryzen 7 5800X3D"),)),
            gpus=(Gpu(index=0, name="Radeon RX 9070 XT"),),
            disks=(Disk(name="nvme0n1", model="Samsung SSD 970"),),
            sensors=sensores,
        )

    def test_el_procesador_va_primero_y_la_placa_detras(self):
        from silux.model import DeviceKind
        crudo = [("Red (enp6s0)", DeviceKind.NETWORK),
                 ("ATA Samsung SSD 970", DeviceKind.DISK),
                 ("Gigabyte X570", DeviceKind.BOARD),
                 ("AMD Ryzen 7 5800X3D", DeviceKind.CPU),
                 ("Radeon RX 9070 XT", DeviceKind.GPU),
                 ("Memoria", DeviceKind.MEMORY)]
        orden = list(self._snapshot(crudo).sensor_tree())
        self.assertEqual(orden[0], "AMD Ryzen 7 5800X3D")
        self.assertEqual(orden[1], "Gigabyte X570")

    def test_la_red_va_al_final_y_los_discos_antes(self):
        from silux.model import DeviceKind
        crudo = [("Red (enp6s0)", DeviceKind.NETWORK),
                 ("ATA Samsung SSD 970", DeviceKind.DISK),
                 ("AMD Ryzen 7 5800X3D", DeviceKind.CPU)]
        orden = list(self._snapshot(crudo).sensor_tree())
        self.assertLess(orden.index("ATA Samsung SSD 970"),
                        orden.index("Red (enp6s0)"))

    def test_el_orden_no_depende_de_como_lleguen(self):
        from silux.model import DeviceKind
        uno = [("AMD Ryzen 7 5800X3D", DeviceKind.CPU),
               ("Memoria", DeviceKind.MEMORY),
               ("Red (enp6s0)", DeviceKind.NETWORK)]
        otro = list(reversed(uno))
        self.assertEqual(list(self._snapshot(uno).sensor_tree()),
                         list(self._snapshot(otro).sensor_tree()))

    def test_la_bateria_y_el_puerto_usbc_van_al_final(self):
        from silux.model import DeviceKind
        crudo = [("Batería", DeviceKind.POWER),
                 ("Puerto USB-C", DeviceKind.POWER),
                 ("AMD Ryzen 7 5800X3D", DeviceKind.CPU),
                 ("Memoria", DeviceKind.MEMORY)]
        orden = list(self._snapshot(crudo).sensor_tree())
        self.assertEqual(orden[-2:], ["Batería", "Puerto USB-C"])

    def test_el_alfabeto_no_manda_cuando_los_nombres_no_casan(self):
        """El fallo tal y como se veía: un KIOXIA por delante del procesador.

        Los tres nombres son los que salen de verdad en la máquina donde se
        vio —ninguno coincide con lo que había al otro lado de la
        comparación— y antes de llevar la clase escrita los tres caían en el
        mismo cajón, donde ordena el alfabeto: «ATA…», «Intel…», «MSI…».
        """
        from silux.model import DeviceKind
        crudo = [("ATA KIOXIA-EXCERIA S", DeviceKind.DISK),
                 ("Intel Core i5-10400", DeviceKind.CPU),
                 ("MSI H510M PRO-E (MS-7D23)", DeviceKind.BOARD)]
        self.assertEqual(list(self._snapshot(crudo).sensor_tree()),
                         ["Intel Core i5-10400", "MSI H510M PRO-E (MS-7D23)",
                          "ATA KIOXIA-EXCERIA S"])

    def test_un_chip_que_no_se_reconoce_cuelga_de_la_placa(self):
        """Un Super I/O que no esté en ninguna lista sigue siendo de la placa."""
        from silux.model import CpuInfo, CpuType, Sensor, SensorKind, Snapshot
        foto = Snapshot(
            monotonic_ns=0,
            cpu=CpuInfo(types=(CpuType(key="g", label="g"),)),
            sensors=(Sensor(key="k", chip="nct6699", device="nct6699",
                            label="l", kind=SensorKind.FAN, value=900.0),),
        )
        clase = foto.sensors[0].device_kind
        self.assertEqual(foto._device_order("nct6699", clase)[0], 1)


class TestQueLasCifrasQuepan(unittest.TestCase):
    """La columna se ensancha para lo que de verdad lleva escrito.

    Los relojes de núcleo salían como «4374.4 …»: la medida contaba el respiro
    entre columnas pero no el relleno de la celda, que va a los dos lados.
    """

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = qt.app()

    def _tree(self):
        from silux.ui import theme
        from silux.ui.sensortree import SensorTree

        arbol = SensorTree(theme.DARK)
        arbol.rebuild(muestras.foto_real().sensor_tree())
        arbol.resize(1800, 900)
        arbol.show()
        self.app.processEvents()
        return arbol

    def test_una_cifra_larga_ensancha_su_columna(self):
        from PySide6.QtGui import QFontMetrics

        from silux.ui import theme

        arbol = self._tree()
        clave = next(k for k in arbol._rows if not k.startswith("::"))
        texto = "4374.4 MHz"
        arbol.update_row(clave, [texto, "", "", ""])

        # The room it is painted in: over the cell's left padding too
        # (`RowDelegate.paint`), and the right one kept.
        sitio = arbol.columnWidth(1) - theme.RELLENO_DE_CELDA
        self.assertGreaterEqual(sitio, QFontMetrics(arbol._value_font).horizontalAdvance(texto))

    def test_el_relleno_de_la_hoja_de_estilos_es_el_que_se_mide(self):
        """Escrito en dos sitios, subirlo en uno dejó las cifras cortadas."""
        from silux.ui import theme

        hoja = theme.stylesheet(theme.DARK)
        self.assertIn(f"{theme.RELLENO_DE_CELDA}px", hoja)


class TestEtiquetasRepetidas(unittest.TestCase):
    """Una placa Gigabyte publica sus temperaturas por el Super I/O y otra vez
    por su interfaz WMI, y las dos se llaman «Temperatura 1»."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = qt.app()

    def _arbol_con(self, sensores):
        from silux.ui import theme
        from silux.ui.sensortree import SensorTree

        arbol = SensorTree(theme.DARK)
        arbol.rebuild({"Placa": {"Temperaturas": tuple(sensores)}})
        return arbol

    def _sensor(self, chip, label, valor=40.0):
        from silux.model import Sensor, SensorKind

        return Sensor(key=f"{chip}/{label}", chip=chip, device="Placa",
                      label=label, kind=SensorKind.TEMPERATURE, value=valor)

    def _nombres(self, arbol):
        categoria = arbol.topLevelItem(0).child(0)
        return [categoria.child(i).text(0) for i in range(categoria.childCount())]

    def test_las_repetidas_dicen_de_qué_chip_son(self):
        arbol = self._arbol_con([self._sensor("it8688", "Temperatura 1"),
                                 self._sensor("gigabyte_wmi", "Temperatura 1")])
        self.assertEqual(self._nombres(arbol),
                         ["Temperatura 1 (it8688)",
                          "Temperatura 1 (Gigabyte)"])

    def test_las_que_no_se_repiten_se_quedan_como_estaban(self):
        """El chip entre paréntesis en todas sería ruido."""
        arbol = self._arbol_con([self._sensor("it8688", "Temperatura 1"),
                                 self._sensor("it8688", "Temperatura 2")])
        self.assertEqual(self._nombres(arbol), ["Temperatura 1", "Temperatura 2"])


class TestElColorDeLasCeldas(unittest.TestCase):
    """Que una celda pida un color no significa que se pinte.

    Una hoja de estilos que declara `color` para `QTreeWidget::item` pisa el
    que cada celda pide por su cuenta, en silencio y sin error. Con él puesto
    no llegaba a la pantalla ni el rojo de un sensor pasado de vueltas ni el
    ámbar del que se está acercando: el árbol salía entero del mismo gris, y
    el fallo llevaba ahí desde que existen los avisos.

    Se comprueba en la hoja de estilos y no mirando píxeles: el árbol
    renderizado por su cuenta, fuera de la ventana, no se pinta como dentro de
    ella, así que una prueba de píxeles diría cosas que no pasan de verdad.
    """

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = qt.app()

    def test_la_hoja_de_estilos_no_declara_el_color_de_las_celdas(self):
        import re as _re

        from silux.ui import theme

        for paleta in (theme.DARK, theme.LIGHT):
            with self.subTest(tema=paleta.name if hasattr(paleta, "name") else "?"):
                bloque = _re.search(r"QTreeWidget::item \{(.*?)\}",
                                    theme.stylesheet(paleta), _re.S)
                self.assertIsNotNone(bloque)
                self.assertNotIn("color:", bloque.group(1))

    def _arbol(self):
        from silux.model import Sensor, SensorKind
        from silux.ui import theme
        from silux.ui.sensortree import SensorTree

        arbol = SensorTree(theme.DARK)
        sensor = Sensor(key="t", chip="k", device="CPU", label="Tctl",
                        kind=SensorKind.TEMPERATURE, value=50.0)
        arbol.rebuild({"CPU": {"Temperaturas": [sensor]}})
        return arbol

    def _color(self, arbol, columna):
        return arbol._rows["t"].foreground(columna).color().name()

    def test_from_its_max_the_cell_turns_amber(self):
        from silux.ui import theme

        arbol = self._arbol()
        arbol.update_row("t", ["50.0 °C", "", "", ""])
        normal = self._color(arbol, 1)
        arbol.update_row("t", ["84.0 °C", "", "", ""], alarm="alto")
        self.assertNotEqual(self._color(arbol, 1), normal)
        self.assertEqual(self._color(arbol, 1), theme.DARK.q("warn").name())

    def test_the_peak_has_its_own_level_not_the_current_one(self):
        """After a two-minute stress test, «Actual» has already cooled down
        by the time you look: what outlives the peak is the peak."""
        from silux.ui import theme

        arbol = self._arbol()
        arbol.update_row("t", ["50.0 °C", "", "99.0", ""], alarm_max="crítico")
        self.assertEqual(self._color(arbol, 3), theme.DARK.q("crit").name())
        self.assertNotEqual(self._color(arbol, 3), self._color(arbol, 1))

    def test_un_sensor_critico_pide_su_propio_color(self):
        from silux.ui import theme

        arbol = self._arbol()
        arbol.update_row("t", ["99.0 °C", "", "", ""], alarm="crítico")
        self.assertEqual(self._color(arbol, 1), theme.DARK.q("crit").name())


class TestArrastrarLasColumnas(unittest.TestCase):
    """Lo que mueve una persona se queda donde lo deje.

    La curva se estiraba sola otra vez en el muestreo siguiente: cambiar los
    valores recalcula la altura del árbol, eso es un `resizeEvent`, y allí se
    repartía el sobrante como si nadie hubiera dicho nada.
    """

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = qt.app()

    def setUp(self):

        self.foto = muestras.foto_real()

    def _tree(self, ancho=1390):
        from silux.ui import theme
        from silux.ui.sensortree import SensorTree

        arbol = SensorTree(theme.DARK)
        arbol.rebuild(self.foto.sensor_tree())
        arbol.resize(ancho, 800)
        arbol.show()
        self.app.processEvents()
        return arbol

    def _muestreo(self, arbol):
        for sensor in self.foto.sensors[:40]:
            arbol.update_row(sensor.key, ["1.0", "1.0", "1.0", "1.0"])
        arbol.refresh_height()
        self.app.processEvents()

    def _hasta_el_borde(self, arbol):
        return (arbol.viewport().width() - arbol.TREND_MARGIN
                - sum(arbol.columnWidth(c) for c in range(arbol.TREND_COLUMN)))

    def test_la_curva_no_se_arrastra(self):
        from PySide6.QtWidgets import QHeaderView
        arbol = self._tree()
        self.assertEqual(arbol.header().sectionResizeMode(arbol.TREND_COLUMN),
                         QHeaderView.ResizeMode.Fixed)

    def test_con_anchos_arrastrados_la_curva_llega_al_borde(self):
        # With widths dragged once and saved, the curve stopped short and
        # left the card's right side empty.
        arbol = self._tree()
        arbol.header().resizeSection(1, 200)
        self.app.processEvents()
        self.assertTrue(arbol._preferred_widths)
        self._muestreo(arbol)
        self.assertEqual(arbol.columnWidth(arbol.TREND_COLUMN), self._hasta_el_borde(arbol))
        arbol.resize(1900, 800)
        self.app.processEvents()
        self.assertEqual(arbol.columnWidth(arbol.TREND_COLUMN), self._hasta_el_borde(arbol))
        self.assertEqual(arbol.columnWidth(1), 200)

    def test_sin_tocar_nada_sigue_aprovechando_el_hueco(self):
        arbol = self._tree()
        self.assertGreater(arbol.columnWidth(arbol.TREND_COLUMN), arbol.TREND_WIDTH)

    def test_mover_la_ventana_no_cuenta_como_arrastrar(self):
        """La última columna absorbe el sobrante, así que Qt la estira sola
        cada vez que cambia el tamaño. Eso llegaba igual que un arrastre y
        dejaba los anchos clavados con solo maximizar una vez."""
        arbol = self._tree(1200)
        arbol.resize(1900, 800)
        self.app.processEvents()
        self.assertFalse(arbol._preferred_widths)
        self.assertGreater(arbol.columnWidth(arbol.TREND_COLUMN), 900)

    def test_arrastrar_una_de_cifras_tambien_se_respeta(self):
        arbol = self._tree()
        arbol.header().resizeSection(1, 200)
        self.app.processEvents()
        self._muestreo(arbol)
        self.assertGreaterEqual(arbol.columnWidth(1), 200)


class TestOrdenarElArbol(unittest.TestCase):
    """Pulsar una columna para ver qué está más caliente ahora mismo.

    Con noventa y nueve sensores es la diferencia entre buscar y encontrar.
    """

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = qt.app()

    def _tree(self):
        from silux.ui import theme
        from silux.ui.sensortree import SensorTree

        arbol = SensorTree(theme.DARK)
        foto = muestras.foto_real()
        arbol.rebuild(foto.sensor_tree())
        for sensor in foto.sensors:
            arbol.update_row(
                sensor.key,
                [f"{sensor.value}" if sensor.value is not None else "—",
                 "", "", ""])
        return arbol

    def _categoria_larga(self, arbol):
        for i in range(arbol.topLevelItemCount()):
            aparato = arbol.topLevelItem(i)
            for j in range(aparato.childCount()):
                categoria = aparato.child(j)
                if categoria.childCount() >= 4:
                    return categoria
        self.skipTest("esta máquina no tiene ninguna categoría con varios sensores")

    def _valores(self, categoria):
        from silux.ui.sensortree import _cifra

        return [_cifra(categoria.child(k).text(1))
                for k in range(categoria.childCount())]

    def test_el_primer_toque_pone_lo_mas_alto_arriba(self):
        """Es lo que se quiere casi siempre: cuál está más caliente."""
        arbol = self._tree()
        arbol._ordenar_por(1)
        valores = self._valores(self._categoria_larga(arbol))
        self.assertEqual(valores, sorted(valores, reverse=True))

    def test_el_segundo_lo_invierte(self):
        arbol = self._tree()
        arbol._ordenar_por(1)
        arbol._ordenar_por(1)
        valores = self._valores(self._categoria_larga(arbol))
        self.assertEqual(valores, sorted(valores))

    def test_el_tercero_devuelve_el_orden_por_aparato(self):
        """Reinsertar lo que ya está ordenado lo deja igual: hay que recordar
        cómo estaba al montarse."""
        arbol = self._tree()
        antes = self._valores(self._categoria_larga(arbol))
        for _ in range(3):
            arbol._ordenar_por(1)
        self.assertEqual(self._valores(self._categoria_larga(arbol)), antes)

    def test_cada_aparato_se_ordena_por_dentro(self):
        """Sacar la temperatura de un disco de debajo de su disco para
        ponerla entre las de la placa deja de decir de quién es cada cosa."""
        arbol = self._tree()
        aparatos_antes = [arbol.topLevelItem(i).text(0)
                          for i in range(arbol.topLevelItemCount())]
        arbol._ordenar_por(1)
        aparatos_despues = [arbol.topLevelItem(i).text(0)
                            for i in range(arbol.topLevelItemCount())]
        self.assertEqual(aparatos_antes, aparatos_despues)

    def test_la_columna_del_nombre_no_ordena(self):
        arbol = self._tree()
        arbol._ordenar_por(0)
        self.assertIsNone(arbol._orden)

    def test_un_sensor_sin_lectura_se_va_al_final(self):
        """No es ni el más alto ni el más bajo: es que no hay dato."""
        from silux.ui.sensortree import _cifra

        self.assertLess(_cifra("—"), _cifra("0.0 °C"))
        self.assertEqual(_cifra("82.5 °C"), 82.5)
        self.assertEqual(_cifra("1470 RPM"), 1470.0)
