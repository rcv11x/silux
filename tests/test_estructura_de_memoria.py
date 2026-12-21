"""El orden de la página de Memoria: la cabecera, sus avisos, y los datos.

Sin permisos, la página era: cabecera, una tarjeta que pide permisos, una
que ofrece medir, y dos avisos. No había un dato hasta el tercer bloque, y
con módulos leídos por SPD la tarjeta de permisos iba delante de ellos. Now
what permissions would bring is the header's line, and the notices, in one
line each and three at most, go right under it, as on every page.
"""

import unittest

from silux import render
from silux.i18n import _

from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, foto, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication, QLabel
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestElOrdenDeMemoria(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.fotos = {n: shared_snapshot(EQUIPOS / n) for n in ("5800x3d", "i5-10400")}

    def _alturas(self, ventana):
        ventana.select_section("Memoria")
        for _vez in range(3):
            self.app.processEvents()
        pagina = ventana.memory_page
        raiz = pagina.widget()

        def alto(widget):
            return widget.mapTo(raiz, widget.rect().topLeft()).y()
        return pagina, alto

    def test_lo_que_pide_permisos_va_en_la_linea_que_lo_dice(self):
        # Not a card of its own before the data, nor one after them: the
        # header's line that says the detail needs permissions has the button.
        for equipo, f in self.fotos.items():
            with self.subTest(equipo=equipo), pantalla.Ventana(f) as ventana:
                pagina, alto = self._alturas(ventana)
                self.assertTrue(pagina.elevation_button.isVisible())
                self.assertIs(pagina.elevation.parentWidget(), pagina.title.parentWidget())
                self.assertIs(pagina.elevation.line, pagina.subtitle)
                # La cabecera sigue siendo lo primero.
                self.assertEqual(alto(pagina.title.parentWidget()),
                                 pagina.widget().layout().contentsMargins().top())

    def test_en_el_intel_los_modulos_van_justo_debajo_de_la_cabecera(self):
        # Sus módulos se leen por SPD sin permisos: son el primer dato.
        with pantalla.Ventana(self.fotos["i5-10400"]) as ventana:
            pagina, alto = self._alturas(ventana)
            self.assertTrue(self.fotos["i5-10400"].modules or pagina._slot_grids)
            self.assertTrue(pagina._slots_host.isVisible())
            visibles = sorted(
                (alto(w), w) for w in (pagina._slots_host, pagina.timings_card)
                if w.isVisible())
            self.assertIs(visibles[0][1], pagina._slots_host)

    def test_not_measured_yet_at_the_values_size(self):
        # «Sin medir todavía.» read as a footnote, smaller than the page.
        from PySide6.QtGui import QFontInfo
        from silux.ui.widgets import InfoGrid

        with pantalla.Ventana(self.fotos["i5-10400"]) as ventana:
            pagina, _alto = self._alturas(ventana)
            self.assertEqual(pagina.test_summary.text(), _("memory.lasttest.none"))
            valor = next(iter(pagina.findChildren(InfoGrid)[0]._values.values()))
            self.assertEqual(QFontInfo(pagina.test_summary.font()).pointSizeF(),
                             QFontInfo(valor.font()).pointSizeF())

    def test_the_notices_go_under_the_header(self):
        # They closed the page, under the timings: now every page has them
        # together right under its header (the author's review of the 1.5).
        from silux.ui.widgets import Notice

        with pantalla.Ventana(self.fotos["5800x3d"]) as ventana:
            pagina, alto = self._alturas(ventana)
            avisos = [a for a in pagina.findChildren(Notice) if a.isVisible()]
            self.assertTrue(avisos)
            self.assertGreater(min(alto(a) for a in avisos), alto(pagina.title))
            self.assertLess(max(alto(a) for a in avisos), alto(pagina._slots_host))




@unittest.skipIf(QApplication is None, "sin PySide6")
class TestSinSpd(unittest.TestCase):
    """En el 5800X3D la placa no deja leer el SPD: con permisos, cada módulo
    salía con «Chips —», «Perfiles rápidos —» y «Fabricado —», tres guiones
    de datos que solo están en ese chip. Se esconden y se dice al pie."""

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def _pagina(self, f, ventana):
        ventana.select_section("Memoria")
        for _vez in range(4):
            self.app.processEvents()
        return ventana.memory_page

    def test_con_la_tabla_del_firmware_y_sin_spd(self):
        from tests.test_nombres_de_zocalos import PLACAS, _con_la_tabla

        base = shared_snapshot(EQUIPOS / "5800x3d")
        f = _con_la_tabla(base, PLACAS["Gigabyte X570 (AM4)"][0], {1, 3})
        self.assertTrue(all(m.spd is None for m in f.modules))
        with pantalla.Ventana(f) as ventana:
            pagina = self._pagina(f, ventana)
            self.assertEqual(len(pagina._slot_grids), 2)
            for rejilla in pagina._slot_grids:
                for clave in ("memory.field.chips", "memory.field.profiles", "memory.field.made"):
                    with self.subTest(campo=clave):
                        self.assertFalse(rejilla._values[_(clave)].isVisible())
                        self.assertFalse(rejilla._names[_(clave)].isVisible())
                # El fabricante sí está en la tabla, y se queda.
                self.assertTrue(rejilla._values[_("memory.field.vendor")].isVisible())
                visibles = [v.full_text() for v in rejilla._values.values() if v.isVisible()]
                self.assertNotIn(render.DASH, visibles)
            # A notice of its own under the modules, not a paragraph of their
            # foot. One sentence, not a list of field names, with the reason
            # the provider found: here the bus's driver didn't take its controller.
            self.assertTrue(pagina.spd_reason.isVisible())
            self.assertFalse(pagina.spd_missing.isVisible())
            # In sight, one short line; which fields and why, folded.
            from silux.ui.widgets import Notice
            [aviso] = pagina.spd_reason.findChildren(Notice)
            self.assertEqual(aviso.line.text(), _("memory.na.nospd.short"))
            textos = [w.text() for w in pagina.spd_reason.findChildren(QLabel)]
            self.assertIn(
                "Los chips, los perfiles rápidos y la fecha de fabricación salen del "
                "chip SPD de cada módulo, y no se puede leer: el driver i2c_piix4 está "
                "cargado, pero no se ha quedado con el bus de los chips SPD.", textos)
            self.assertIn(_("spd.nobus.hint"), textos)
            self.assertFalse(aviso.hint.isVisible())

    def test_si_la_tabla_tampoco_dice_el_fabricante_tambien_se_esconde(self):
        import dataclasses
        from tests.test_nombres_de_zocalos import PLACAS, _con_la_tabla

        base = shared_snapshot(EQUIPOS / "5800x3d")
        f = _con_la_tabla(base, PLACAS["Gigabyte X570 (AM4)"][0], {1, 3})
        f = dataclasses.replace(f, modules=tuple(
            dataclasses.replace(m, manufacturer=None) for m in f.modules))
        with pantalla.Ventana(f) as ventana:
            pagina = self._pagina(f, ventana)
            self.assertFalse(pagina._slot_grids[0]._values[_("memory.field.vendor")].isVisible())
            self.assertTrue(any(
                w.text().startswith("El fabricante, los chips, los perfiles rápidos y la "
                                    "fecha de fabricación salen")
                for w in pagina.spd_reason.findChildren(QLabel)))

    def test_con_spd_solo_se_esconde_lo_que_esos_modulos_no_traen(self):
        # En el i5-10400 el SPD se lee sin permisos: sus fichas salen de él.
        # Sus Crucial no traen XMP: eso, y solo eso, va al pie.
        f = shared_snapshot(EQUIPOS / "i5-10400")
        with pantalla.Ventana(f) as ventana:
            pagina = self._pagina(f, ventana)
            self.assertTrue(pagina._slot_grids)
            # Que no traen perfiles se dice una vez, en el título de su tabla
            # (al pasar el ratón, no un párrafo debajo).
            self.assertFalse(pagina.spd_missing.isVisible())
            self.assertTrue(pagina.timings_card._title_label.toolTip().endswith(
                _("memory.spd.note.noxmp")))
            for rejilla in pagina._slot_grids:
                self.assertTrue(rejilla._values[_("memory.field.chips")].isVisible())
                self.assertTrue(rejilla._values[_("memory.field.made")].isVisible())


if __name__ == "__main__":
    unittest.main()
