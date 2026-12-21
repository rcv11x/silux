"""An Intel GPU inside the processor, and the temperature it does not have.

i915 and xe register hwmon only on dedicated cards (`xe_hwmon_register` and
`i915_hwmon_register` return early unless IS_DGFX). It shares the package
with the CPU: Gráficos shows the package's, said to be that, and it is never
taken for the GPU's own, neither in Sensores, nor as its `temp_c`, nor in the
report. Without a package sensor (coretemp not loaded) it is as before. A
ThinkPad T14's dump (Iris Xe, i915), mounted; its coretemp says 34 °C.

And what the screen says is said in plain words: no paths, no hwmon, no
sysfs. Those go to the report, in a note's `detail`.
"""

import pathlib
import re
import shutil
import unittest
from unittest import mock

from silux import render, volcado
from tests.per_dump import per_dump
from silux.collector import Collector
from silux.i18n import _
from silux.model import SensorKind
from tests import pantalla, qt
from tests.interval import second_snapshot

EQUIPOS = pathlib.Path(__file__).resolve().parent / "fixtures" / "equipos"
CORETEMP = "sys/devices/platform/coretemp.0"


def photo(dump="i5-1135g7", without_coretemp=False):
    with volcado.mounted(EQUIPOS / dump) as raiz:
        if without_coretemp:
            shutil.rmtree(raiz / CORETEMP)
            for enlace in (raiz / "sys/class/hwmon").iterdir():
                if "coretemp" in str(enlace.readlink()):
                    enlace.unlink()
        collector = Collector()
        try:
            return second_snapshot(collector)
        finally:
            collector.close()


def iris(snapshot):
    return next(g for g in snapshot.gpus if g.driver == "i915")


def textos(snapshot, seccion):
    qt.app()
    with pantalla.Ventana(snapshot) as ventana:
        ventana.select_section(seccion)
        return pantalla.textos_de(ventana.stack.currentWidget())


class TestThePackagesTemperature(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.foto = photo()

    def test_it_is_the_package_and_not_its_own(self):
        gpu = iris(self.foto)
        self.assertEqual(gpu.package_temp_c, 34.0)
        self.assertIsNone(gpu.temp_c)
        self.assertTrue(gpu.no_temperature_sensor)

    def test_graphics_shows_it_labelled(self):
        en_pantalla = textos(self.foto, "Gráficos")
        self.assertIn(_("gpu.tile.temp.package"), en_pantalla)
        self.assertIn(_("gpu.tile.package"), en_pantalla)
        # Whose it is, on hover of the integrated's short sensors line.
        qt.app()
        with pantalla.Ventana(self.foto) as ventana:
            ventana.select_section("Gráficos")
            from silux.ui.pages.graphics import GpuSection
            seccion = next(s for s in ventana.stack.currentWidget().findChildren(GpuSection)
                           if not s.isHidden())
            self.assertIn(_("gpu.temp.package.note"), seccion.sensors_outside.toolTip())
        # Nothing on screen calls it the card's own: its own temperature's
        # row («Consumo y temperaturas») is there, hidden.
        from PySide6.QtWidgets import QLabel
        qt.app()
        with pantalla.Ventana(self.foto) as ventana:
            ventana.select_section("Gráficos")
            pagina = ventana.stack.currentWidget()
            visibles = [label.text() for label in pagina.findChildren(QLabel)
                        if label.isVisibleTo(pagina)]
        self.assertNotIn(_("gpu.tile.temp"), visibles)

    def test_sensores_does_not_give_it_to_the_gpu(self):
        temperaturas = [s for s in self.foto.sensors if s.kind is SensorKind.TEMPERATURE]
        self.assertFalse([s for s in temperaturas if "Iris" in (s.device or "")])

    def test_the_report_says_whose_it_is(self):
        from silux.ui import full_report
        qt.app()
        informe = full_report.build(self.foto)
        lineas = [l for l in informe.splitlines()
                  if l.startswith(f"- {_('gpu.tile.temp.package')}: 34") and _("gpu.tile.package") in l]
        self.assertTrue(lineas, "the report gives the package's temperature with its label")
        # The technical why, for whoever reads the report.
        self.assertIn(_("gpu.temp.detail.package"), informe)


class TestWithoutAPackageSensor(unittest.TestCase):

    def test_as_before_it_has_none(self):
        foto = photo(without_coretemp=True)
        gpu = iris(foto)
        self.assertIsNone(gpu.package_temp_c)
        en_pantalla = textos(foto, "Gráficos")
        self.assertIn(_("gpu.temp.none.note"), en_pantalla)
        self.assertNotIn(_("gpu.tile.package"), en_pantalla)


# What the screen never says: where something is read from. A device's name
# (/dev/sda2) and the card's DRM node (card1) are data, as its PCI slot.
TECNICO = re.compile(r"/sys/|/proc/|\bhwmon\b|\bsysfs\b|\bdebugfs\b", re.IGNORECASE)
# The folder the suite runs from, which Settings shows as the development
# version's: its name is whatever the runner chose («silux-sysfs»), not
# Silux's text.
CHECKOUT = pathlib.Path(__file__).resolve().parent.parent


def without_checkout(texto: str) -> str:
    for ruta in (str(CHECKOUT), render.home_path(CHECKOUT)):
        texto = texto.replace(ruta, "…")
    return texto


class TestNoPathsOnScreen(unittest.TestCase):
    """Every page of every dump, open: a path or a kernel interface on screen
    is the report's, not the user's. The Intel notice said «el nodo DRM no
    trae hwmon y su contador de rendimiento no tiene evento térmico».

    The kernel's own error messages are data, shown as it wrote them."""

    def _every_page(self, carpeta):
        qt.app()
        foto = photo(carpeta.name)
        kernels = {message for message, _times in foto.system.kernel_errors or ()}
        with pantalla.Ventana(foto) as ventana:
            for clave, pagina in pantalla.recorrer(ventana):
                for texto in pantalla.textos_de(pagina):
                    if texto in kernels:
                        continue
                    with self.subTest(equipo=carpeta.name, pagina=clave):
                        self.assertIsNone(TECNICO.search(without_checkout(texto)), texto)


per_dump(TestNoPathsOnScreen, "every_page_of_every_dump", TestNoPathsOnScreen._every_page)


class TestTheCheckoutIsLeftOut(unittest.TestCase):
    """A suite run from a folder named «silux-sysfs» failed on every dump's
    Settings, which shows that folder as the development version's."""

    def test_its_folder_is_left_out_and_nothing_else(self):
        carpeta = pathlib.Path("/home/ana/silux-sysfs")
        texto = _("settings.shortcut.dev").format(ruta=carpeta)
        self.assertIsNotNone(TECNICO.search(texto))
        with mock.patch(f"{__name__}.CHECKOUT", carpeta):
            self.assertIsNone(TECNICO.search(without_checkout(texto)))
            self.assertIsNotNone(TECNICO.search(without_checkout(f"{texto} sysfs")))


class TestTheSharedTemperatureFits(unittest.TestCase):
    """The tile that says an APU's temperature is the processor's says it
    whole: «compartida con la C…» was cut. With the suite's font it shows
    with the largest size at 900 px, where the tile is narrowest."""

    def test_its_detail_is_not_elided(self):
        from PySide6.QtGui import QPalette

        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.app import MainWindow
        from silux.ui.pages.graphics import GpuSection
        from tests import geometry
        from tests.test_equipos import shared_snapshot

        app = qt.app()
        saved = (theme.METRICS, app.styleSheet(), QPalette(app.palette()))

        def restore():
            theme.METRICS = saved[0]
            app.setPalette(saved[2])
            app.setStyleSheet(saved[1])

        self.addCleanup(restore)
        theme.set_density("normal", "máximo")
        prefs = Preferences(font_scale="máximo", window_width=900,
                            window_height=680).normalized()
        theme.apply(app, prefs.theme, prefs.density, prefs.font_scale)
        window = MainWindow(prefs)
        self.addCleanup(window.close)
        window.resize(900, 680)
        window.show()
        window._on_sample(shared_snapshot(EQUIPOS / "athlon-3000g"))
        window.select_section("Gráficos")
        geometry.settle(app, 6)
        detail = window.graphics_page.findChildren(GpuSection)[0].tile_temp.detail
        self.assertEqual(detail.text(), _("gpu.tile.package"))


if __name__ == "__main__":
    unittest.main()
