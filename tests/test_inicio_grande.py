"""Inicio con la ventana grande: su cabecera y sus tarjetas.

Con los volcados de los dos equipos, que son la otra cara el uno del otro:
el i5-10400 con su gráfica integrada, que no publica temperatura, y el
5800X3D con una dedicada que sí.
"""

import os
import tempfile
import unittest
from unittest import mock

from silux import render
from tests import qt
from tests.test_equipos import EQUIPOS, foto

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

INTEL, AMD = "i5-10400", "5800x3d-noviembre"


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestInicioConLaVentanaGrande(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.fotos = {n: foto(EQUIPOS / n)[0] for n in (INTEL, AMD)}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        parche = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp.name})
        parche.start()
        self.addCleanup(parche.stop)

    def _inicio(self, nombre, **preferencias):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        prefs = Preferences(window_width=1440, window_height=880,
                            **preferencias).normalized()
        ventana = MainWindow(prefs)
        ventana.resize(prefs.window_width, prefs.window_height)
        ventana.show()
        self.addCleanup(ventana.close)
        ventana._on_sample(self.fotos[nombre])
        ventana._on_sample(self.fotos[nombre])
        for _vez in range(4):
            self.app.processEvents()
        return ventana, ventana.home_page

    # -- temperatures -----------------------------------------------------------

    def test_the_disks_temperature_says_whose_it_is(self):
        # The processor's and the graphics card's are in their own cards.
        for nombre, said in ((INTEL, "Disco 25.0 °C"), (AMD, "Discos hasta 44.9 °C")):
            with self.subTest(equipo=nombre):
                warm = [d.temp_c for d in self.fotos[nombre].disks if d.temp_c is not None]
                self.assertEqual(len(warm) > 1, nombre == AMD)
                self.assertIn(render.temperature(max(warm), False), said)
                _ventana, inicio = self._inicio(nombre)
                self.assertEqual(inicio.discos.cifras.text(), said)

    def test_the_processors_is_on_its_card(self):
        f = self.fotos[INTEL]
        _ventana, inicio = self._inicio(INTEL)
        self.assertIn(render.temperature(f.cpu.temperature_c, False), inicio.cpu.nombre.text())

    # -- red ---------------------------------------------------------------------

    def test_la_red_es_la_misma_interfaz_que_en_su_pagina(self):
        for nombre in (INTEL, AMD):
            with self.subTest(equipo=nombre):
                ventana, inicio = self._inicio(nombre)
                name_on_home = inicio.red.detalle.text()
                ventana.select_section("Red")           # painted when opened
                self.assertEqual(name_on_home, ventana.network_page.title.text())

    def test_the_network_says_both_directions(self):
        _ventana, inicio = self._inicio(AMD)
        self.assertRegex(inicio.red.nombre.text(), r"^↓ [\d.]+ \wB/s   ↑ [\d.]+ \wB/s$")

    # -- the machine --------------------------------------------------------------

    def test_the_machine_is_the_title(self):
        for nombre in (INTEL, AMD):
            with self.subTest(equipo=nombre):
                _ventana, inicio = self._inicio(nombre)
                self.assertEqual(inicio.title.text(), self.fotos[nombre].board.display_name)

    def test_a_brands_machine_goes_by_its_commercial_name(self):
        # An OEM's system version carries the name people know it by, and its
        # board's is a code.
        self.fotos["i5-10500t"] = foto(EQUIPOS / "i5-10500t")[0]
        _ventana, inicio = self._inicio("i5-10500t")
        self.assertEqual(inicio.title.text(), "Lenovo ThinkCentre M80q")

    def test_la_memoria_dice_usado_y_total_en_un_renglon(self):
        for nombre in (INTEL, AMD):
            with self.subTest(equipo=nombre):
                memoria = self.fotos[nombre].system.memory
                _ventana, inicio = self._inicio(nombre)
                self.assertEqual(
                    inicio.memoria.nombre.text(),
                    f"{render.size(memoria.used_bytes)} de {render.size(memoria.total_bytes)}")
                self.assertIn("% ocupada", inicio.memoria.detalle.text())
                self.assertFalse(inicio.memoria.cifras.isVisible())

    def test_la_cabecera_no_repite_lo_que_esta_en_otra_pagina(self):
        from tests import pantalla

        ventana, inicio = self._inicio(AMD)
        cabecera = pantalla.textos_de(inicio.title.parentWidget())
        self.assertNotIn("x86_64", cabecera)
        self.assertFalse([t for t in cabecera if "ningún dato sale" in t])

    def test_las_tres_llevan_a_su_seccion(self):
        ventana, inicio = self._inicio(AMD)
        for tarjeta, pagina in ((inicio.memoria, ventana.memory_page),
                                (inicio.discos, ventana.storage_page),
                                (inicio.red, ventana.network_page)):
            tarjeta.pulsada.emit(tarjeta._section)
            self.assertIs(ventana.stack.currentWidget(), pagina)

    # -- lo que cambió arriba ------------------------------------------------------

    def test_the_copy_button_goes_on_the_titles_row(self):
        # On a row of its own it took a whole line of the header.
        from PySide6.QtCore import QPoint

        _ventana, inicio = self._inicio(AMD)
        header = inicio.title.parentWidget()
        button = inicio.share.mapTo(header, QPoint(0, 0))
        title = inicio.title.mapTo(header, QPoint(0, 0))
        self.assertLess(abs(button.y() - title.y()), inicio.share.height())
        self.assertGreaterEqual(button.x(), title.x() + inicio.title.width())

    def test_the_graphics_row_says_what_it_is_and_not_how_much_ram_it_takes(self):
        from tests import pantalla

        for nombre, said in ((INTEL, "UHD Graphics 630 (integrada)"),
                             (AMD, "Radeon RX 9070 XT 16GB")):
            with self.subTest(equipo=nombre):
                _ventana, inicio = self._inicio(nombre)
                self.assertEqual(inicio.facts["home.card.gpu"][1].text(), said)
                self.assertNotIn("RAM", " ".join(pantalla.textos_de(inicio.gpu)))

    def test_el_reloj_de_la_integrada_lleva_su_techo(self):
        # Sin permisos, de la UHD 630 solo se sabe a cuánto va: con el tope
        # al lado se sabe además si es mucho.
        f = self.fotos[INTEL]
        _ventana, inicio = self._inicio(INTEL)
        gpu = f.gpus[0]
        self.assertIsNone(gpu.busy_percent)
        self.assertIn(render.hz(gpu.clocks.core_hz), inicio.gpu.nombre.text())
        self.assertIn(render.hz(gpu.clocks.core_max_hz), inicio.gpu.nombre.text())

    def test_con_uso_y_vatios_la_grafica_los_ensena(self):
        _ventana, inicio = self._inicio(AMD)
        gpu = self.fotos[AMD].gpus[0]
        self.assertEqual(inicio.gpu.nombre.text(), "   ".join((
            render.whole_percent(gpu.busy_percent), render.temperature(gpu.temp_c, False),
            render.watts(gpu.power_w))))

    def test_repintar_no_crea_widgets(self):
        ventana, inicio = self._inicio(AMD)
        antes = len(inicio.findChildren(object))
        for _vez in range(10):
            ventana._on_sample(self.fotos[AMD])
        self.assertEqual(len(inicio.findChildren(object)), antes)

    def test_en_compacto_nada_se_sale(self):
        ventana, inicio = self._inicio(AMD, density="compact")
        ventana.resize(900, 680)
        for _vez in range(4):
            self.app.processEvents()
        from PySide6.QtCore import QPoint
        from PySide6.QtWidgets import QWidget

        fuera = [type(w).__name__ for w in inicio.findChildren(QWidget)
                 if w.isVisibleTo(ventana)
                 and w.mapTo(ventana, QPoint(0, 0)).x() + w.width() > ventana.width()]
        self.assertEqual(fuera, [])


if __name__ == "__main__":
    unittest.main()
