"""La temperatura de una gráfica que no la publica: escondida y nombrada.

Una Intel no da su temperatura por ningún camino. En la ficha de Gráficos
era una ficha grande con un guion para siempre, en Inicio un hueco, y en
Sensores nada que dijera si faltaba o no se había encontrado. La regla 5 es
la misma en los tres sitios: lo que no existe en este hardware se esconde y
se nombra al pie.

Con los volcados de los dos equipos: la UHD 630 del i5-10400, que no la
publica, y la Radeon del 5800X3D, que sí.
"""

import os
import tempfile
import unittest
from unittest import mock

from tests import qt
from tests.test_equipos import EQUIPOS, foto

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

INTEL, AMD = "i5-10400", "5800x3d"


class TestLoDiceElProveedor(unittest.TestCase):

    def test_la_intel_no_la_publica_y_la_radeon_si(self):
        intel = foto(EQUIPOS / INTEL)[0].gpus[0]
        self.assertTrue(intel.no_temperature_sensor)
        self.assertIsNone(intel.temp_c)
        radeon = foto(EQUIPOS / AMD)[0].gpus[0]
        self.assertFalse(radeon.no_temperature_sensor)
        self.assertIsNotNone(radeon.temp_c)


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestEnLasTresPaginas(unittest.TestCase):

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

    def _ventana(self, nombre):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        ventana = MainWindow(Preferences(window_width=1440, window_height=880).normalized())
        ventana.resize(1440, 880)
        ventana.show()
        self.addCleanup(ventana.close)
        ventana._on_sample(self.fotos[nombre])
        ventana._on_sample(self.fotos[nombre])
        for _vez in range(4):
            self.app.processEvents()
        return ventana

    def _ficha_de_graficos(self, ventana):
        ventana.select_section("Gráficos")
        for _vez in range(4):
            self.app.processEvents()
        return ventana.graphics_page._sections[0]

    def test_in_graphics_no_tile_holds_a_dash(self):
        from silux.i18n import _

        section = self._ficha_de_graficos(self._ventana(INTEL))
        # Its own it has none; the package's, named as that, is no dash.
        from silux import render
        self.assertTrue(section.tile_temp.isVisible())
        self.assertEqual(section.tile_temp.caption.text(), _("gpu.tile.temp.package"))
        self.assertNotEqual(section.tile_temp.value.text(), render.DASH)
        self.assertFalse(section.sensors._values[_("gpu.sensor.hotspot")].isVisible())
        # On this integrated card «Consumo y temperaturas» has nothing of its
        # own and goes: a short line under the row of cards, and what it
        # neither has nor publishes, on hover.
        self.assertTrue(section.sensors_outside.isVisible())
        self.assertEqual(section.sensors_outside.text(), _("gpu.na.sensors.short"))
        self.assertIn(_("gpu.na.piece.temp"), section.sensors_outside.toolTip())
        self.assertIn(_("gpu.na.notemp"), section.sensors_outside.toolTip())
        # An integrated card's other tiles stay: use, clock and power.
        self.assertTrue(section.tile_clock.isVisible())

    def test_en_graficos_la_radeon_la_ensena(self):
        from silux.i18n import _

        ficha = self._ficha_de_graficos(self._ventana(AMD))
        self.assertTrue(ficha.tile_temp.isVisible())
        self.assertNotIn(_("gpu.na.notemp"), ficha.sensors_pie.text())

    def test_the_temperatures_card_of_home_doesnt_name_it(self):
        # That card doesn't list the graphics card's figure, so a graphics
        # card without one has nothing to explain there: Graphics says why.
        from silux.i18n import _

        tarjeta = self._ventana(INTEL).home_page.temperaturas
        self.assertFalse(tarjeta.pie.isVisible())
        self.assertNotIn(_("home.temp.gpu"), f"{tarjeta.nombre.text()} {tarjeta.cifras.text()}")
        self.assertNotIn("—", f"{tarjeta.nombre.text()} {tarjeta.cifras.text()}")

    def test_en_inicio_la_radeon_sale_con_su_cifra_y_sin_pie(self):
        # Its figure in its own card; the Temperatures card names it only
        # when it is the part closest to its limit.
        from silux import render

        inicio = self._ventana(AMD).home_page
        self.assertFalse(inicio.temperaturas.pie.isVisible())
        grados = foto(EQUIPOS / AMD)[0].gpus[0].temp_c
        self.assertIn(render.temperature(grados, False), inicio.gpu.cifras.text())

    def test_en_sensores_se_dice_que_no_hay_rama(self):
        ventana = self._ventana(INTEL)
        ventana.select_section("Sensores")
        for _vez in range(4):
            self.app.processEvents()
        pie = ventana.monitor_page.absent
        # In the folded grey line: the line shows, folded.
        self.assertTrue(ventana.monitor_page.absent_fold.isVisible())
        self.assertIn(self.fotos[INTEL].gpus[0].display_name, pie.text())

    def test_en_sensores_la_radeon_no_deja_nada_al_pie(self):
        ventana = self._ventana(AMD)
        ventana.select_section("Sensores")
        # Al pie puede haber otra cosa —las tensiones que el driver no
        # nombra—, pero no la gráfica.
        self.assertNotIn(self.fotos[AMD].gpus[0].display_name,
                         ventana.monitor_page.absent.text())


if __name__ == "__main__":
    unittest.main()
