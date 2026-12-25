"""La frecuencia del procesador, igual en todas partes y dibujada donde está.

Con los dos volcados del i5-10400: uno con el turbo apagado y otro con el
turbo encendido, que es el vaivén real que hace `auto-cpufreq` en ese equipo
en cuanto hay carga. Y con el del 5800X3D, donde el techo del silicio no sale
de CPUID sino de CPPC (`providers/cppc.py`) y, con `amd-pstate` y el boost
encendido, coincide con el que aplica el kernel.
"""

import dataclasses
import re
import os
import tempfile
import unittest
from unittest import mock

from tests.test_equipos import EQUIPOS, foto
from tests import qt

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

APAGADO, ENCENDIDO = "i5-10400", "i5-10400-turbo"
# Dumped by day: every thread with a clock (the December one rested).
AMD = "5800x3d-noviembre"


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestLaGraficaDeFrecuencia(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.fotos = {n: foto(EQUIPOS / n)[0] for n in (APAGADO, ENCENDIDO, AMD)}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        parche = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp.name})
        parche.start()
        self.addCleanup(parche.stop)

    def _ficha(self, secuencia):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.cpulive import CpuLiveSection

        vivo = CpuLiveSection(theme.palette_for(self.app, "dark"), Preferences())
        self.addCleanup(vivo.deleteLater)
        escalas = []
        for i, nombre in enumerate(secuencia):
            f = self.fotos[nombre]
            vivo.apply(dataclasses.replace(f, monotonic_ns=f.monotonic_ns + i * 10**9))
            grafica = vivo.tile_freq.chart
            escalas.append(grafica._escala_visible(list(grafica._values))
                           if len(grafica._values) > 1 else None)
        return vivo.tile_freq, escalas

    def test_con_el_turbo_apagado_la_curva_no_va_pegada_al_techo(self):
        # Era la barra vertical: con el gobernador `performance` la frecuencia
        # está siempre en el techo que aplica el kernel, y si ese es el techo
        # del eje, el relleno ocupa todo el alto.
        ficha, escalas = self._ficha([APAGADO] * 4)
        suelo, techo = escalas[-1]
        actual = self.fotos[APAGADO].cpu.types[0].clocks.current_hz
        self.assertLess((actual - suelo) / (techo - suelo), 0.9)

    def test_el_eje_no_cambia_cuando_el_turbo_va_y_viene(self):
        ficha, escalas = self._ficha([APAGADO] * 3 + [ENCENDIDO] * 3 + [APAGADO] * 3)
        self.assertEqual(len(set(e for e in escalas if e)), 1, escalas)

    def test_las_muestras_con_turbo_no_se_recortan_al_techo_sin_turbo(self):
        # Con el eje siguiendo al techo del momento, al volver a apagarse el
        # turbo las muestras de 4,0 GHz se dibujaban a la altura de las de 2,9.
        ficha, escalas = self._ficha([ENCENDIDO] * 3 + [APAGADO] * 3)
        suelo, techo = escalas[-1]
        self.assertGreaterEqual(techo, max(ficha.chart._values))

    def test_the_range_is_read_and_the_axis_is_round(self):
        """The figure under the clock is what the part gives; the chart goes
        from zero to a round figure that isn't it."""
        from silux import render

        # Without leaf 0x16, an AMD's ceiling is the one amd-pstate works out
        # from CPPC: the 5800X3D's 4.55 GHz, not the 4.96 of its ranking.
        self.assertEqual(self.fotos[AMD].cpu.types[0].clocks.max_turbo_hz, 4_552_952_000)
        for nombre in (APAGADO, AMD):
            with self.subTest(equipo=nombre):
                cpu_type = self.fotos[nombre].cpu.types[0]
                clocks, highest_hz = cpu_type.clocks, render.highest_clock_hz(cpu_type)
                ficha, escalas = self._ficha([nombre] * 3)
                self.assertEqual(ficha.detail.full_text(),
                                 f"{render.hz(clocks.min_hz)} – {render.hz(highest_hz)}")
                floor, top = escalas[-1]
                self.assertEqual(floor, 0.0)
                self.assertEqual(top, 4e9 if nombre == APAGADO else 5e9)
                self.assertNotIn(top, (clocks.max_hz, highest_hz))
                self.assertGreater(top, max(ficha.chart._values))


if __name__ == "__main__":
    unittest.main()


def _hz(texto: str) -> float:
    """La frecuencia que dice un texto pintado, en hercios."""
    cifra = re.search(r"([\d.]+)\s*(GHz|MHz|kHz)", texto)
    if cifra is None:
        raise AssertionError(f"sin frecuencia en {texto!r}")
    return float(cifra.group(1)) * {"GHz": 1e9, "MHz": 1e6, "kHz": 1e3}[cifra.group(2)]


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestLasPaginasDicenLoMismo(unittest.TestCase):
    """Con la misma foto, Inicio, CPU y Sensores no se contradicen.

    Las tres leen hoy la misma fuente —la de `FREQUENCY_SOURCES`, por
    hilo—, y esto vigila que siga así: una página que un día lea otra cosa, o se quede con
    la foto anterior, sale aquí. Un desacuerdo entre pantallas vistas en
    momentos distintos no es un fallo: en el i5-10400 el turbo va y viene
    cada pocos segundos.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.fotos = {n: foto(EQUIPOS / n)[0] for n in (APAGADO, ENCENDIDO, AMD)}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        parche = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp.name})
        parche.start()
        self.addCleanup(parche.stop)

    def _ventana(self, *nombres):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        ventana = MainWindow(Preferences().normalized())
        self.addCleanup(ventana.close)
        for i, nombre in enumerate(nombres):
            f = self.fotos[nombre]
            ventana._on_sample(dataclasses.replace(f, monotonic_ns=f.monotonic_ns + i * 10**9))
        return ventana

    def test_la_frecuencia_de_la_cpu(self):
        from silux.i18n import _

        # La última foto es la que cuenta: la ventana viene de la otra, para
        # que una página que se quedara con la anterior se note.
        for previa, ultima in ((APAGADO, ENCENDIDO), (ENCENDIDO, APAGADO), (AMD, AMD)):
            ventana = self._ventana(previa, previa, ultima)
            f = self.fotos[ultima]
            tipo = f.cpu.types[0]
            actual = tipo.clocks.current_hz
            with self.subTest(foto=ultima):
                inicio = ventana.home_page.cpu.nombre.text()
                self.assertAlmostEqual(_hz(inicio), actual, delta=5e6, msg=inicio)
                ventana.select_section("CPU")           # painted when opened
                seccion = ventana.cpu_page._sections[tipo.key]
                tarjeta = seccion.clocks._values[_("cpu.clock.current")].full_text()
                self.assertAlmostEqual(_hz(tarjeta), actual, delta=5e6, msg=tarjeta)
                ficha = ventana.cpu_page.live.tile_freq.value.text()
                self.assertAlmostEqual(float(ficha) * 1e9, actual, delta=5e6, msg=ficha)

                celdas = ventana.cpu_page.live.cores._cores
                ventana.select_section("Sensores")     # se pinta al abrirla
                arbol = ventana.monitor_page.tree._rows
                for hilo, celda in zip(f.cpu.logical, celdas):
                    self.assertAlmostEqual(_hz(celda["detail_short"]), hilo.freq_hz,
                                           delta=5e6, msg=f"CPU {hilo.index}")
                    fila = arbol[f"clock/cpu{hilo.index}"].text(1)
                    self.assertAlmostEqual(_hz(fila), hilo.freq_hz, delta=1e6,
                                           msg=f"Sensores, CPU {hilo.index}: {fila}")
