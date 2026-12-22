"""La tabla de monitores no corta la resolución.

En el 5800X3D, con dos monitores, la tabla de salidas de Gráficos a 900 px
decía «2560 × 14…» y «semana 16 de 20…», con sitio de sobra para desplazarse.
Eran dos cosas:

- La tabla medía cada texto en píxeles enteros, redondeando hacia abajo, y
  quien decide si cabe usa el ancho de verdad: «2560 × 1440» medía 79 y
  ocupaba 79 y pico. La columna salía a 79 y la celda lo cortaba.
- El nombre del monitor llevaba la razón social entera del fabricante,
  «GIGA-BYTE TECHNOLOGY CO., LTD. AORUS FO27Q2», y se comía el ancho.

Con el volcado del 5800X3D, que tiene los dos monitores.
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


class TestElNombreDelMonitor(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monitores = [s.monitor for s in foto(EQUIPOS / "5800x3d")[0].gpus[0].displays
                         if s.monitor]

    def test_el_volcado_tiene_los_dos(self):
        self.assertEqual({m.model for m in self.monitores}, {"AORUS FO27Q2", "27GL850"})
        self.assertIn("GIGA-BYTE TECHNOLOGY CO., LTD.", {m.manufacturer for m in self.monitores})

    def test_sale_como_en_la_pegatina_y_no_con_la_razon_social(self):
        nombres = {render.monitor_name(m) for m in self.monitores}
        self.assertEqual(nombres, {"Gigabyte AORUS FO27Q2", "LG 27GL850"})

    def test_un_fabricante_que_no_se_conoce_se_deja_como_viene(self):
        import dataclasses

        raro = dataclasses.replace(self.monitores[0], manufacturer="Acme Displays", model="X1")
        self.assertEqual(render.monitor_name(raro), "Acme Displays X1")

    def test_an_unknown_one_without_its_legal_form(self):
        # QEMU's virtual monitor: «RHT» in pnp.ids is «Red Hat, Inc.».
        import dataclasses

        qemu = dataclasses.replace(self.monitores[0], manufacturer="Red Hat, Inc.",
                                   model="QEMU Monitor")
        self.assertEqual(render.monitor_name(qemu), "Red Hat QEMU Monitor")

    def test_the_brand_once(self):
        # From reports: the model each monitor writes in its EDID, and its
        # maker as pnp.ids names it. They read «ASUS ASUS VA24E».
        import dataclasses

        for manufacturer, model in (("ASUSTek COMPUTER INC", "ASUS VA24E"),
                                    ("LG Electronics", "LG HDR 4K"),
                                    ("Hewlett Packard", "HP 27wm")):
            with self.subTest(model):
                monitor = dataclasses.replace(self.monitores[0], manufacturer=manufacturer,
                                              model=model)
                self.assertEqual(render.monitor_name(monitor), model)


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestLaTabla(unittest.TestCase):

    def test_a_900_px_ninguna_cifra_sale_cortada(self):
        """The name and the colour give way, whole on hover, and when it was
        made is left out: not a resolution nor a refresh."""
        for density in ("compact", "normal"):
            with self.subTest(density=density):
                self._no_figure_cut("5800x3d", density, notes=True)
        # «3840 × 2160 (la preferida)» and three or four monitors: the note
        # after a figure goes, whole on hover, and not the figure.
        for dump in ("7800x3d", "ryzen9-9950x3d"):
            with self.subTest(dump=dump):
                self._no_figure_cut(dump, "normal", notes=False)

    def _no_figure_cut(self, dump: str, density: str, notes: bool):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.app import MainWindow

        app = qt.app()
        f = foto(EQUIPOS / dump)[0]
        prefs = Preferences(density=density, window_width=900, window_height=680).normalized()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}):
            theme.apply(app, "dark", density, prefs.font_scale)
            self.addCleanup(theme.set_density, "normal", "normal")
            ventana = MainWindow(prefs)
            self.addCleanup(ventana.close)
            ventana.resize(900, 680)
            ventana.show()
            # Dos muestras y a mirar, como al abrir el programa: la tabla no
            # puede necesitar un tercer muestreo para medirse bien.
            ventana._on_sample(f)
            ventana._on_sample(f)
            ventana.select_section("Gráficos")
            for _vez in range(6):
                app.processEvents()
            tabla = next(s.displays for s in ventana.graphics_page._sections
                         if len(s.displays._cells) >= 2)
            cortadas = [celda.full_text() for fila in tabla._cells for celda in fila[2:5]
                        if not celda.isHidden() and celda.text() != celda.full_text()
                        and (notes or not celda.text().startswith(
                            celda.full_text().partition(" (")[0]))]
            self.assertEqual(cortadas, [])
            # Without a side bar, which hid the last columns instead.
            self.assertEqual(tabla.horizontalScrollBar().maximum(), 0)


class TestTheMakersNamesAreTheSuites(unittest.TestCase):
    """A monitor's maker comes from pnp.ids, the system's hwdata: «LGD» was
    LG Display on a Fedora and stayed «LGD» on the CI's Ubuntu
    22.04, and a laptop's reference held in one and not in the other. The
    suite reads one copy (tests/__init__.py)."""

    def test_one_pnp_ids_for_every_machine(self):
        import pathlib

        from silux import edid
        fixture = pathlib.Path(__file__).parent / "fixtures" / "pnp.ids"
        self.assertEqual(edid.PNP_CANDIDATES, (str(fixture),))
        self.assertTrue(fixture.is_file())

    def test_it_names_lg_display(self):
        from silux import edid
        found = edid.resolve_vendors([edid.Edid(manufacturer_id="LGD")])
        self.assertEqual(found, {"LGD": "LG Display"})


if __name__ == "__main__":
    unittest.main()
