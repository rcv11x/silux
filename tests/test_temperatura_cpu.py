"""La temperatura del procesador, la misma en Inicio y en la página CPU.

Con los volcados del i5-10400: Inicio decía 33 °C —el sensor del
encapsulado— y la ficha de la página CPU 30, la media de los núcleos, con la
misma foto. Comprobado también con el del 5800X3D, donde el sensor del
encapsulado es Tctl (`k10temp`) y no hay uno por núcleo.

Lo que no se ha visto en ninguna pieza es un `k10temp` con Tdie: lo publican
solo los Ryzen a los que AMD les suma un desplazamiento a Tctl (los 1700X y
1800X, los Threadripper de las dos primeras generaciones). Ese caso sale de
la documentación del kernel y se dice en su test.
"""

import os
import pathlib
import re
import tempfile
import unittest
from unittest import mock

from tests.test_equipos import EQUIPOS, foto, volcados
from tests import qt

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestLaTemperaturaDeLaCpu(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.fotos = {d.name: foto(d)[0] for d in volcados()}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        parche = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp.name})
        parche.start()
        self.addCleanup(parche.stop)

    def test_inicio_y_la_ficha_dicen_lo_mismo(self):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        for nombre, f in self.fotos.items():
            with self.subTest(equipo=nombre):
                ventana = MainWindow(Preferences().normalized())
                self.addCleanup(ventana.close)
                ventana._on_sample(f)
                ventana._on_sample(f)
                inicio = re.search(r"([\d.]+)\s*°C", ventana.home_page.cpu.cifras.text())
                ventana.select_section("CPU")           # painted when opened
                ficha = ventana.cpu_page.live.tile_temp.value.text()
                if f.cpu.temperature_c is None:
                    # A virtual machine has no sensor: neither says a figure.
                    self.assertIsNone(inicio)
                    continue
                self.assertIsNotNone(inicio)
                # The same reading, written the same: one decimal on both.
                self.assertEqual(inicio.group(1), ficha)

    def test_es_la_del_encapsulado_cuando_la_hay(self):
        # La media de los núcleos esconde el más caliente; el sensor del
        # encapsulado es el que mira el control de los ventiladores.
        for nombre, f in self.fotos.items():
            with self.subTest(equipo=nombre):
                if f.cpu.package_temp_c is not None:
                    self.assertEqual(f.cpu.temperature_c, f.cpu.package_temp_c)

    def test_la_ficha_solo_dice_nucleos_donde_hay_sensores_por_nucleo(self):
        # El i5-10400 tiene uno por núcleo y la ficha da su media debajo de
        # la del encapsulado. El 5800X3D solo tiene Tctl: «núcleos 59 °C»
        # debajo de «59 °C» era la misma cifra con un nombre que no es el suyo.
        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        for nombre, con_nucleos in (("i5-10400", True), ("5800x3d", False)):
            with self.subTest(equipo=nombre):
                f = self.fotos[nombre]
                self.assertEqual(any(l.temp_c is not None for l in f.cpu.logical),
                                 con_nucleos)
                ventana = MainWindow(Preferences().normalized())
                self.addCleanup(ventana.close)
                ventana._on_sample(f)
                ventana._on_sample(f)
                ventana.select_section("CPU")           # painted when opened
                detalle = ventana.cpu_page.live.tile_temp.detail.full_text()
                self.assertEqual("núcleos" in detalle, con_nucleos, detalle)

    def test_en_amd_es_tctl_y_no_la_del_troquel_de_los_nucleos(self):
        # El 5800X3D publica Tctl y Tccd1. Sin desplazamiento, Tctl es la
        # del procesador; Tccd1 es la de uno de sus troqueles, y va por debajo.
        f = self.fotos["5800x3d"]
        sondas = {s.label: s.value for s in f.sensors if s.chip == "k10temp"}
        self.assertEqual(set(sondas), {"Tctl", "Tccd1"})
        self.assertEqual(f.cpu.package_temp_c, round(sondas["Tctl"], 1))
        self.assertEqual(f.cpu.temperature_c, f.cpu.package_temp_c)


class TestTdieAntesQueTctl(unittest.TestCase):
    """Un `k10temp` con las dos: la del procesador es Tdie.

    No se ha visto en una pieza. Sale de Documentation/hwmon/k10temp.rst:
    «Tdie is the real measured temperature, and Tctl is used for fan
    control», y Tdie solo existe donde Tctl lleva un desplazamiento —20 °C
    en un Ryzen 7 1800X, 27 en un Threadripper 1950X—. Ahí Tctl no es una
    temperatura de nada, y era la que salía por ser la más alta.
    """

    def _con_k10temp(self, **sondas):
        from silux import sysroot
        from silux.providers.base import Draft
        from silux.providers.hwmon import HwmonSensors

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        chip = pathlib.Path(tmp.name) / "sys/class/hwmon/hwmon0"
        chip.mkdir(parents=True)
        (chip / "name").write_text("k10temp\n")
        for n, (etiqueta, grados) in enumerate(sondas.items(), 1):
            (chip / f"temp{n}_label").write_text(etiqueta + "\n")
            (chip / f"temp{n}_input").write_text(f"{int(grados * 1000)}\n")
        parche = mock.patch.dict(os.environ, {sysroot.VARIABLE: tmp.name})
        parche.start()
        sysroot.forget()
        self.addCleanup(sysroot.forget)
        self.addCleanup(parche.stop)
        borrador = Draft()
        HwmonSensors().collect(borrador)
        return borrador.cpu_extra.get("package_temp_c")

    def test_con_las_dos_sale_tdie(self):
        self.assertEqual(self._con_k10temp(Tctl=72.0, Tdie=45.0), 45.0)

    def test_con_tctl_sola_sale_tctl(self):
        self.assertEqual(self._con_k10temp(Tctl=57.8, Tccd1=55.5), 57.8)


if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestElConsumoQueFaltaSeExplica(unittest.TestCase):
    """A RAPL counter read twice that didn't move: the CPU page says so. One
    a dump read only once stands still by construction, and says nothing."""

    def _texts(self, snapshot):
        from PySide6.QtWidgets import QLabel

        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        app = qt.app()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}):
            ventana = MainWindow(Preferences().normalized())
            self.addCleanup(ventana.close)
            ventana._on_sample(snapshot)
            ventana.select_section("CPU")           # painted when opened
            app.processEvents()
            return ([l.text() for l in ventana.cpu_page.findChildren(QLabel)],
                    ventana.cpu_page.live.tile_power.value.text())

    def test_la_pagina_cpu_ensena_por_que(self):
        from silux.i18n import _
        from tests.test_equipos import snapshot_with_a_stuck_counter

        textos, power = self._texts(snapshot_with_a_stuck_counter(EQUIPOS / "i5-10400"))
        # In the folded line of what can't be read («Consumo: …»), not as a
        # notice of its own (interfaz 1.6).
        self.assertTrue(any(_("prov.rapl.frozen") in texto for texto in textos), textos)
        self.assertEqual(power, "—")

    def test_read_once_in_a_dump_says_nothing(self):
        # i5-10400 was dumped before its counters were read twice.
        from silux.i18n import _

        textos, power = self._texts(foto(EQUIPOS / "i5-10400")[0])
        self.assertNotIn(_("prov.rapl.frozen"), textos)
        self.assertEqual(power, "—")


class TestTheCoresOfAHybrid(unittest.TestCase):
    """A tester's i5-12450H: P cores at 90 °C on average, E cores at 67."""

    def test_every_kind_counts_by_how_many_cores_it_has(self):
        from silux.model import CpuInfo, CpuType

        cpu = CpuInfo(hybrid=True, package_temp_c=97.0, types=(
            CpuType(key="performance", label="P", cores=4, threads=8, temp_c=90.0),
            CpuType(key="efficiency", label="E", cores=4, threads=4, temp_c=67.0)))
        self.assertEqual(cpu.cores_temp_c, 78.5)

    def test_one_kind_is_its_own_mean(self):
        from silux.model import CpuInfo, CpuType

        cpu = CpuInfo(types=(CpuType(key="general", label="", cores=6, threads=12,
                                     temp_c=41.4),))
        self.assertEqual(cpu.cores_temp_c, 41.4)


class TestTheCoresOnThePage(unittest.TestCase):

    def test_the_tile_says_all_the_cores(self):
        import dataclasses

        from silux.model import CpuType
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.cpu import CpuPage

        app = qt.app()
        f = foto(EQUIPOS / "i5-10400")[0]
        base = f.cpu.types[0]
        tipos = (dataclasses.replace(base, key="performance", label="P", cores=4, temp_c=90.0),
                 dataclasses.replace(base, key="efficiency", label="E", cores=4, temp_c=67.0))
        hibrida = dataclasses.replace(f, cpu=dataclasses.replace(
            f.cpu, hybrid=True, types=tipos, package_temp_c=97.0))
        pagina = CpuPage(theme.palette_for(app, "dark"), Preferences().normalized())
        self.addCleanup(pagina.deleteLater)
        pagina.apply(hibrida)
        # Before: «núcleos 90 °C», the P cores alone.
        # (90 × 4 + 67 × 4) / 8, with its decimal.
        self.assertEqual(pagina.live.tile_temp.detail.full_text(), "núcleos 78.5 °C")
