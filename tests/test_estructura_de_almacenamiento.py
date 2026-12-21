"""La ficha de cada disco: qué es y cómo está, y lo del kernel plegado.

Eran catorce filas seguidas, con la temperatura y la salud al final, detrás
del sector lógico y del planificador; y un disco SATA enseñaba «Enlace —»,
que no es un dato que falte: no tiene enlace PCIe propio.
"""

import unittest

from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, foto, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestLaFichaDeUnDisco(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.foto = shared_snapshot(EQUIPOS / "5800x3d-noviembre")

    def _pagina(self, ventana):
        ventana.select_section("Almacenamiento")
        for _vez in range(3):
            self.app.processEvents()
        return ventana.storage_page

    def test_la_salud_va_arriba_y_el_firmware_plegado(self):
        with pantalla.Ventana(self.foto) as ventana:
            pagina = self._pagina(ventana)
            rejilla, detalle = pagina._cards["nvme0n1"].grid, pagina._cards["nvme0n1"].detail
            # Ten, the temperature limits the drive declares under its
            # temperature, and the rotation and the USB adapter, which only
            # show behind a USB bridge.
            self.assertEqual(len(rejilla._filas), 13)
            for hidden in ("storage.field.rpm", "storage.field.bridge"):
                self.assertFalse(rejilla._values[_(hidden)].isVisibleTo(pagina), hidden)
            self.assertIn(_("gpu.sensor.temp"), rejilla._filas)
            self.assertIn(_("storage.field.templimits"), rejilla._filas)
            self.assertNotIn(_("storage.field.scheduler"), rejilla._filas)
            planificador = detalle._values[_("storage.field.scheduler")]
            self.assertFalse(planificador.isVisible())
            pagina._cards["nvme0n1"].fold.boton.click()
            self.app.processEvents()
            self.assertTrue(planificador.isVisible())
            disco = next(d for d in self.foto.disks if d.name == "nvme0n1")
            self.assertEqual(planificador.full_text(), disco.scheduler)
            self.assertEqual(detalle._values[_("storage.field.firmware")].full_text(),
                             disco.firmware)

    def test_un_sata_no_ensena_un_enlace_que_no_tiene(self):
        with pantalla.Ventana(self.foto) as ventana:
            pagina = self._pagina(ventana)
            enlace = _("gpu.clock.link")
            self.assertFalse(pagina._cards["sda"].grid._values[enlace].isVisible())
            self.assertTrue(pagina._cards["nvme0n1"].grid._values[enlace].isVisible())
            self.assertIn("PCIe", pagina._cards["nvme0n1"].grid._values[enlace].full_text())

    def test_un_disco_de_platos_no_tiene_vida_restante(self):
        """«Vida restante» con candado en un HDD prometía un dato que, con
        permisos, era un guion: el desgaste es de las celdas de un SSD. Sin
        candado: «—», con el porqué al pasar el ratón (el ejemplo del autor,
        interfaz 1.6)."""
        vida = _("storage.field.life")
        platos = [d.name for d in self.foto.disks if d.rotational]
        solidos = [d.name for d in self.foto.disks if d.rotational is False]
        self.assertTrue(platos and solidos, (platos, solidos))
        with pantalla.Ventana(self.foto) as ventana:
            pagina = self._pagina(ventana)
            for nombre in platos:
                with self.subTest(disco=nombre):
                    rejilla = pagina._cards[nombre].grid
                    self.assertTrue(rejilla._values[vida].isVisible())
                    self.assertEqual(rejilla._values[vida].full_text(), "—")
                    self.assertFalse(rejilla.is_locked(vida))
                    self.assertIn(_("storage.na.hdd.life"), rejilla._values[vida].toolTip())
                    self.assertFalse(pagina._cards[nombre].pie.isVisible())
                    # Lo demás del diagnóstico sigue con su candado.
                    self.assertTrue(rejilla.is_locked(_("storage.field.hours")))
            for nombre in solidos:
                with self.subTest(disco=nombre):
                    self.assertTrue(pagina._cards[nombre].grid._names[vida].isVisible())
                    self.assertTrue(pagina._cards[nombre].grid.is_locked(vida))
                    self.assertFalse(pagina._cards[nombre].pie.isVisible())

    def test_en_la_ficha_no_queda_un_guion_que_no_sea_no_lo_se(self):
        # Sin permisos, lo del diagnóstico lleva candado; lo demás tiene dato,
        # o un «—» con su porqué (interfaz 1.6).
        with pantalla.Ventana(self.foto) as ventana:
            pagina = self._pagina(ventana)
            for nombre, rejilla in ((n, c.grid) for n, c in pagina._cards.items()):
                guiones = [n for n, e in rejilla._values.items()
                           if e.isVisible() and e.full_text() == "—" and not e.explained()]
                self.assertEqual(guiones, [], nombre)


if __name__ == "__main__":
    unittest.main()
