"""Cómo está repartida la página de Gráficos: lo importante arriba y una vez.

Tenía seis fichas de cifra, y dos de ellas —«VRAM ocupada» y «Bus de
memoria»— eran de la memoria, que tiene su tarjeta justo debajo con lo
mismo. La temperatura salía en su ficha y otra vez en «Sensores». Y la
tarjeta «Tarjeta» mezclaba qué gráfica es con los números con que la
identifica el sistema, que se buscan una vez.
"""

import unittest

from silux import render
from silux.i18n import _
from tests import qt
from tests.test_equipos import EQUIPOS, foto, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication, QLabel
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestLaPaginaDeGraficos(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.fotos = {n: shared_snapshot(EQUIPOS / n)
                     for n in ("5800x3d", "5800x3d-noviembre", "i5-10400", "7800x3d",
                               "ryzen-ai9-hx370")}
        # An Intel with no temperature at all: coretemp not loaded.
        from tests.test_igpu_temperature import photo
        cls.fotos["i5-10400 sin coretemp"] = photo("i5-10400", without_coretemp=True)

    def _ficha(self, equipo):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.graphics import GraphicsPage

        pagina = GraphicsPage(theme.palette_for(self.app, "dark"), Preferences().normalized())
        self.addCleanup(pagina.deleteLater)
        pagina.resize(1200, 900)
        pagina.show()
        pagina.apply(self.fotos[equipo])
        self.app.processEvents()
        return pagina._sections[0]

    def test_cuatro_fichas_y_en_este_orden(self):
        from silux.ui.widgets import StatTile

        ficha = self._ficha("5800x3d")
        fichas = sorted((f for f in ficha.findChildren(StatTile) if f.isVisible()),
                        key=lambda f: f.mapTo(ficha, f.rect().topLeft()).x())
        self.assertEqual([f.caption.text() for f in fichas],
                         [_(c) for c in ("gpu.tile.usage", "gpu.tile.clock",
                                         "gpu.tile.temp", "gpu.tile.power")])

    def test_la_cifra_empieza_donde_su_etiqueta_y_lleva_la_unidad_pegada(self):
        """La cifra iba arrimada a su unidad por la derecha, con el hueco
        reservado delante: «0 MHz» de la gráfica parada empezaba tres cifras
        más allá que su etiqueta. Ahora empieza en el borde de la etiqueta, y
        el hueco queda detrás de la unidad."""
        from PySide6.QtGui import QFontMetrics
        from silux.ui import theme
        from silux.ui.widgets import StatTile

        ficha = self._ficha("5800x3d")
        for tile in (f for f in ficha.findChildren(StatTile) if f.isVisible()):
            with self.subTest(ficha=tile.caption.text()):
                cifra = tile.value.mapTo(tile, tile.value.contentsRect().topLeft()).x()
                etiqueta = tile.caption.mapTo(tile, tile.caption.contentsRect().topLeft()).x()
                self.assertEqual(cifra, etiqueta)
                from PySide6.QtCore import Qt
                self.assertTrue(tile.value.alignment() & Qt.AlignmentFlag.AlignLeft)
                # El ancho reservado lleva la unidad: lo que cabe detrás.
                numero = QFontMetrics(tile.value.font()).horizontalAdvance(tile.value.text())
                self.assertGreaterEqual(tile.value.width(),
                                        numero + tile.value.ancho_de_la_unidad())
                self.assertTrue(tile.unit.text())
                self.assertTrue(tile.unit.isHidden(), "la unidad la pinta la cifra")

    def test_sin_ficha_de_temperatura_las_otras_tres_no_dejan_hueco(self):
        """La integrada de Intel no publica temperatura y su ficha se esconde;
        su celda se quedaba reservada, vacía, entre Frecuencia y Consumo."""
        from silux.ui.widgets import StatTile

        ficha = self._ficha("i5-10400 sin coretemp")
        self.assertFalse(ficha.tile_temp.isVisible())
        fichas = sorted((f for f in ficha.findChildren(StatTile) if f.isVisible()),
                        key=lambda f: f.mapTo(ficha, f.rect().topLeft()).x())
        self.assertEqual([f.caption.text() for f in fichas],
                         [_(c) for c in ("gpu.tile.usage", "gpu.tile.clock",
                                         "gpu.tile.power")])
        # En una fila, con el mismo hueco entre cada dos y hasta los bordes.
        self.assertEqual(len({f.mapTo(ficha, f.rect().topLeft()).y() for f in fichas}), 1)
        izquierdas = [f.mapTo(ficha, f.rect().topLeft()).x() for f in fichas]
        derechas = [x + f.width() for x, f in zip(izquierdas, fichas)]
        huecos = [b - a for a, b in zip(derechas, izquierdas[1:])]
        self.assertEqual(len(set(huecos)), 1, huecos)
        self.assertEqual(izquierdas[0], 0)
        self.assertEqual(derechas[-1], ficha.width())
        self.assertLessEqual(max(f.width() for f in fichas) - min(f.width() for f in fichas), 1)

    def test_la_ficha_que_vuelve_recupera_su_sitio(self):
        """La sección se reutiliza: tras una tarjeta sin temperatura puede
        venir una que la tiene."""
        from silux.ui.widgets import StatTile

        ficha = self._ficha("i5-10400")
        ficha.apply(self.fotos["5800x3d"].gpus[0])
        self.app.processEvents()
        fichas = sorted((f for f in ficha.findChildren(StatTile) if f.isVisible()),
                        key=lambda f: f.mapTo(ficha, f.rect().topLeft()).x())
        self.assertEqual([f.caption.text() for f in fichas],
                         [_(c) for c in ("gpu.tile.usage", "gpu.tile.clock",
                                         "gpu.tile.temp", "gpu.tile.power")])
        self.assertEqual(len({f.mapTo(ficha, f.rect().topLeft()).y() for f in fichas}), 1)

    def test_a_stopped_engine_reads_zero_megahertz_and_at_rest(self):
        """An integrated Intel in deep idle reads 0 MHz, and «Núcleo 0 MHz»
        alone looked like a broken reading. The driver gives a 0, which is a
        datum: «0 MHz · en reposo» (the author's review)."""
        import dataclasses

        section = self._ficha("i5-10400")
        gpu = self.fotos["i5-10400"].gpus[0]
        self.assertEqual(section.clocks._values[_("gpu.clock.core")].full_text(),
                         render.hz(gpu.clocks.core_hz))
        stopped = dataclasses.replace(
            gpu, clocks=dataclasses.replace(gpu.clocks, core_hz=0))
        section.apply(stopped)
        self.app.processEvents()
        self.assertEqual(section.clocks._values[_("gpu.clock.core")].full_text(),
                         f"0 MHz · {_('gpu.clock.idle')}")
        on_the_tile = [label.text() for label in section.tile_clock.findChildren(QLabel)]
        self.assertIn("0", on_the_tile)
        self.assertIn(_("gpu.clock.idle"), on_the_tile)

    def test_el_uso_del_motor_de_video_se_llama_igual_que_en_sensores(self):
        self.assertEqual(_("gpu.sensor.videouse"), "Uso del motor de vídeo")
        self.assertEqual(_("gpu.sensor.videouse"), _("sensor.gpu.video"))

    def test_el_uso_del_video_sale_una_vez_y_es_una_barra(self):
        """En «Ahora mismo», con lo que cuenta en el nombre; la fila de
        «Consumo y temperaturas» que decía lo mismo se va."""
        from silux.ui.pages.graphics import BARRAS_DE_MOTOR
        ficha = self._ficha("5800x3d")
        visibles = [e.text() for e in ficha.findChildren(QLabel) if e.isVisible()]
        self.assertNotIn(_("gpu.sensor.videouse"), visibles)
        self.assertEqual(visibles.count(_(BARRAS_DE_MOTOR["engine.video"])), 1)

    def test_an_integrated_intel_has_no_dashes_for_what_only_amd_counts(self):
        """«Unidades de rasterizado —», «Motores de sombreado —», «SoC —»,
        «Perfil de rendimiento —», «Voltaje —» and «Voltaje del SoC —»: six
        dashes with no why. What a UHD doesn't have (SoC, profile, the PCIe
        link) goes, its why on its card's title. It has ROPs and i915 doesn't
        count them: «—» with its why (rule 2 of docs/convenciones.md). Shader
        engines are AMD's: no row."""
        from silux.ui.widgets import Card

        def card_of(widget):
            while not isinstance(widget, Card):
                widget = widget.parentWidget()
            return widget

        section = self._ficha("i5-10400")
        gpu = self.fotos["i5-10400"].gpus[0]
        self.assertEqual((gpu.driver, gpu.integrated), ("i915", True))
        rops = section.card._values[_("gpu.field.rops")]
        self.assertTrue(rops.isVisible())
        self.assertEqual(rops.full_text(), render.DASH)
        self.assertIn(_("gpu.na.intel.card").format(driver="i915"), rops.toolTip())
        self.assertFalse(section.card._values[_("gpu.field.shaders")].isVisible())
        for key in ("SoC", "gpu.clock.profile", "gpu.clock.link", "gpu.clock.linkmax"):
            with self.subTest(field=key):
                self.assertFalse(section.clocks._values[_(key)].isVisible())
                self.assertFalse(section.clocks._names[_(key)].isVisible())
        self.assertIn(_("gpu.na.intel.clocks"), card_of(section.clocks)._title_label.toolTip())
        # Under «Tarjeta» only what is worked out; no why under a card.
        self.assertNotIn(_("gpu.na.intel.card").format(driver="i915"), section.card_pie.text())
        self.assertFalse(section.clocks_pie.isVisible())
        # «Consumo y temperaturas» goes whole on this part (it has nothing of
        # its own left: a «—» alone doesn't count) and its line goes under the
        # row, the why in its tooltip.
        self.assertFalse(section.sensor_card.isVisible())
        self.assertTrue(section.sensors_outside.isVisible())
        self.assertIn(_("gpu.na.intel.sensors"), section.sensors_outside.toolTip())
        # What it does have still shows: its execution units.
        self.assertEqual(section.card._values[_("gpu.field.compute")].full_text(),
                         render.compute_units(gpu))
        self.assertIn("23", render.compute_units(gpu))
        # And no dash is left without its why on the card or the clocks.
        for grid in (section.card, section.clocks):
            bare = [v for v in grid._values.values()
                    if v.isVisible() and v.full_text() == render.DASH and not v.explained()]
            self.assertEqual(bare, [])

    def test_at_zero_the_tile_keeps_the_memorys_clock(self):
        """The 5800X3D's 9070 XT, its core at 0 and its memory at 192 MHz:
        both are readings, and the tile says both."""
        section = self._ficha("5800x3d")
        gpu = self.fotos["5800x3d"].gpus[0]
        self.assertEqual(gpu.clocks.core_hz, 0)
        self.assertTrue(gpu.clocks.memory_hz)
        detail = section.tile_clock.detail._full
        self.assertTrue(detail.startswith(_("gpu.clock.idle") + " · "), detail)
        self.assertIn(render.gpu_memory_clock(gpu, gpu.clocks.memory_hz), detail)

    def test_the_same_integrated_card_on_xe_names_xe(self):
        """Lunar Lake and Panther Lake run on xe, and a Meteor Lake can be
        forced to it: its ROPs' why names the driver that has it, not i915.
        A Lunar Lake's (8086:64A0, on xe since Linux 6.11; no dump has xe)."""
        from silux.model import Gpu
        from silux.ui.pages.graphics import unpublished

        gpu = Gpu(vendor="Intel", vendor_id=0x8086, device_id=0x64A0, driver="xe",
                  integrated=True)
        why = unpublished(gpu)["card"]["gpu.field.rops"]
        self.assertEqual(why, _("gpu.na.intel.card").format(driver="xe"))
        self.assertNotIn("i915", why)

    def test_en_la_amd_esas_filas_siguen_con_su_dato(self):
        ficha = self._ficha("5800x3d")
        for rejilla, clave in ((ficha.card, "gpu.field.rops"), (ficha.card, "gpu.field.shaders"),
                               (ficha.clocks, "SoC"), (ficha.clocks, "gpu.clock.profile"),
                               (ficha.sensors, "gpu.sensor.voltage"),
                               (ficha.sensors, "gpu.sensor.vsoc")):
            with self.subTest(campo=clave):
                valor = rejilla._values[_(clave)]
                self.assertTrue(valor.isVisible())
                self.assertNotEqual(valor.full_text(), render.DASH)
        # No why under the card (only what is worked out): why a dedicated
        # RDNA card has no TFLOPS is on its «—».
        self.assertNotIn(_("gpu.na.amd.noboost"), ficha.card_pie.text())
        self.assertIn(_("gpu.na.amd.noboost"),
                      ficha.card._values[_("gpu.field.fp32")].toolTip())

    def test_a_dedicated_rdna_card_says_why_it_has_no_tflops(self):
        ficha = self._ficha("7800x3d")
        fp32 = ficha.card._values[_("gpu.field.fp32")]
        self.assertTrue(fp32.isVisible())
        self.assertEqual(fp32.full_text(), render.DASH)
        self.assertIn(_("gpu.na.amd.noboost"), fp32.toolTip())
        self.assertNotIn(_("gpu.na.amd.noboost"), ficha.card_pie.text())

    def test_the_reason_holds_where_the_top_step_is_above_the_boost(self):
        """An RX 6900 XT tops at 2660 MHz and AMD rates it at 2250; an RX
        6600 at 2750 against 2491. The foot said the top step «falls short»
        of AMD's boost: on RDNA 2 it is above (December 2026)."""
        from silux import i18n
        for dump, top_mhz in (("ryzen9-3900x", 2660), ("i5-8600k", 2750)):
            self.fotos[dump] = shared_snapshot(EQUIPOS / dump)
            card = self._ficha(dump)
            gpu = next(g for g in self.fotos[dump].gpus if not g.integrated)
            with self.subTest(dump=dump):
                self.assertEqual(round(gpu.clocks.core_max_hz / 1e6), top_mhz)
                self.assertIn(_("gpu.na.amd.noboost"),
                              card.card._values[_("gpu.field.fp32")].toolTip())
        for language, wrong in (("es", "por debajo"), ("en", "falls short")):
            try:
                i18n.set_language(language)
                with self.subTest(language=language):
                    self.assertNotIn(wrong, _("gpu.na.amd.noboost"))
            finally:
                i18n.set_language("es")

    def test_an_integrated_one_with_its_tflops_does_not(self):
        ficha = self._ficha("ryzen-ai9-hx370")
        self.assertTrue(ficha.card._values[_("gpu.field.fp32")].isVisible())
        self.assertNotIn(_("gpu.na.amd.noboost"), ficha.card_pie.text())

    def test_el_uso_del_motor_de_video_lleva_candado_si_falta_por_permisos(self):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.graphics import GraphicsPage

        foto = self.fotos["i5-10400"]
        self.assertIsNotNone(foto.permission_note("gpus.0.usage"))
        pagina = GraphicsPage(theme.palette_for(self.app, "dark"), Preferences().normalized())
        self.addCleanup(pagina.deleteLater)
        pagina.resize(1200, 900)
        pagina.show()
        pagina.apply(foto)
        self.app.processEvents()
        ficha = pagina._sections[0]
        self.assertTrue(ficha.sensors.is_locked(_("gpu.sensor.videouse")))
        pedidos = []
        ficha.elevation_requested.connect(lambda: pedidos.append(1))
        ficha.sensors._candados[_("gpu.sensor.videouse")].clicked.emit()
        self.assertEqual(pedidos, [1])

    def test_el_tamano_de_cada_monitor_sale_de_sus_milimetros(self):
        """El AORUS de 27 salía «26.6"» y el LG «27.2"», de centímetros
        enteros. El EDID de los dos trae la medida al milímetro."""
        for equipo, esperado in (("5800x3d", ['26.7"', '27.0"']), ("i5-10400", ['21.5"'])):
            with self.subTest(equipo=equipo):
                ficha = self._ficha(equipo)
                self.assertEqual([fila[4].full_text() for fila in ficha.displays._cells],
                                 esperado)

    def test_ahora_mismo_junta_las_barras_cada_una_con_su_nombre(self):
        """Las tres de la memoria y el consumo, y debajo las de los motores
        que esta tarjeta deja medir (test_barras_de_motores)."""
        ficha = self._ficha("5800x3d-noviembre")
        gpu = self.fotos["5800x3d-noviembre"].gpus[0]
        self.assertTrue(ficha.now_card.isVisible())
        self.assertEqual(ficha.now.visible_rows(),
                         [_("gpu.now.vram"), _("gpu.now.power"), _("gpu.now.bus"),
                          _("gpu.now.engine.render"), _("gpu.now.engine.video")])
        vram = ficha.now.text_of(_("gpu.now.vram"))
        self.assertIn(f"{gpu.memory.used_percent:.0f} %", vram)
        self.assertIn(render.size(gpu.memory.total_bytes), vram)
        self.assertIn(render.watts(gpu.power_cap_w), ficha.now.text_of(_("gpu.now.power")))
        # The controller's activity, with no bandwidth made from it.
        self.assertNotIn("GB/s", ficha.now.text_of(_("gpu.now.bus")))
        # La barra mide lo que dice su cifra.
        barra = ficha.now._rows[_("gpu.now.power")][1]
        self.assertAlmostEqual(barra.fraction(), gpu.power_w / gpu.power_cap_w, places=3)

    def test_it_goes_right_under_the_tiles_and_takes_little(self):
        section = self._ficha("5800x3d")

        def top(widget):
            return widget.mapTo(section, widget.rect().topLeft()).y()

        self.assertGreater(top(section.now_card), top(section.tile_usage))
        self.assertLess(top(section.now_card), top(section.card))
        # A title and its bars, whose names grow with the letter: about a
        # tile and a half at every size.
        self.assertLess(section.now_card.height(), section.tile_usage.height() * 1.6)

    def test_las_tarjetas_de_abajo_no_repiten_lo_que_dicen_las_barras(self):
        ficha = self._ficha("5800x3d")
        textos = [e.text() for e in ficha.findChildren(QLabel) if e.isVisible()]
        for repetido in ("En uso", "Límite de consumo"):
            self.assertNotIn(repetido, textos)
        # El consumo está en su ficha y en su barra, no otra vez en la tabla
        # de debajo; y la memoria ocupada, solo en su barra.
        self.assertNotIn(_("gpu.now.power"), ficha.sensors._values)
        self.assertNotIn(_("gpu.now.vram"), ficha.memory._values)
        from silux.ui.widgets import StackedBar
        self.assertEqual([b for b in ficha.findChildren(StackedBar) if b.isVisible()], [])
        # Lo que no está en las barras sigue en su tarjeta.
        self.assertIn(_("gpu.vram.type"), ficha.memory._values)
        self.assertIn(_("gpu.sensor.state"), ficha.sensors._values)

    def test_la_temperatura_del_nucleo_en_la_ficha_y_en_su_tarjeta(self):
        # In its tile, and first in «Consumo y temperaturas» with the other
        # sensors, named by where it measures (the author's decision of 20
        # December 2026: it was the one sensor missing from the list).
        ficha = self._ficha("5800x3d")
        self.assertTrue(ficha.tile_temp.isVisible())
        fila = ficha.sensors._names[_("gpu.sensor.temp")]
        self.assertEqual(fila.full_text(), _("gpu.sensor.temp.edge"))
        self.assertTrue(fila.isVisibleTo(ficha))
        # Las de dentro de la tarjeta siguen en la suya.
        self.assertIn("°C", ficha.sensors._values[_("gpu.sensor.hotspot")].full_text())
        self.assertIn("°C", ficha.sensors._values[_("gpu.sensor.memtemp")].full_text())

    def test_los_identificadores_van_plegados_y_se_abren(self):
        ficha = self._ficha("5800x3d")
        gpu = self.fotos["5800x3d"].gpus[0]
        ranura = ficha.inventory._values[_("gpu.field.slot")]
        self.assertFalse(ranura.isVisible())
        self.assertNotIn(_("gpu.field.slot"), ficha.card._values)
        self.assertIn(_("gpu.field.driver"), ficha.card._values)
        ficha.inventory_fold.boton.click()
        self.app.processEvents()
        self.assertTrue(ranura.isVisible())
        self.assertEqual(ranura.full_text(), gpu.pci_slot)
        ficha.inventory_fold.boton.click()
        self.assertFalse(ranura.isVisible())

    def test_en_la_integrada_no_queda_nada_de_una_memoria_que_no_tiene(self):
        ficha = self._ficha("i5-10400")
        # Sin VRAM propia no hay nada de la memoria «ahora mismo»: ni VRAM,
        # ni consumo de la tarjeta, ni bus. Lo que queda son los motores, una
        # barra cada uno, con candado sin permisos (test_barras_de_motores).
        for clave in ("gpu.now.vram", "gpu.now.power", "gpu.now.bus"):
            self.assertNotIn(_(clave), ficha.now.visible_rows())
        self.assertEqual(ficha.now.visible_rows(),
                         ["Render / 3D", "Vídeo (codificar y decodificar)",
                          "Mejora de vídeo", "Copia"])
        # Its temperature is the package's, named as that.
        self.assertEqual(ficha.tile_temp.caption.text(), _("gpu.tile.temp.package"))
        self.assertTrue(ficha.tile_usage.isVisible())


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestLaTablaDeCodecs(unittest.TestCase):
    """Era un bloque más oscuro que su tarjeta, con un punto gris donde la
    tarjeta no acelera un códec: había que mirar dos veces para verlo."""

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.foto = shared_snapshot(EQUIPOS / "5800x3d")

    def _ficha(self):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.graphics import GraphicsPage

        self.paleta = theme.palette_for(self.app, "dark")
        pagina = GraphicsPage(self.paleta, Preferences().normalized())
        self.addCleanup(pagina.deleteLater)
        pagina.resize(1200, 900)
        pagina.show()
        pagina.apply(self.foto)
        self.app.processEvents()
        return pagina._sections[0]

    def test_el_volcado_tiene_de_los_dos(self):
        codecs = self.foto.gpus[0].codecs
        self.assertTrue([c for c in codecs if c.encode])
        self.assertTrue([c for c in codecs if not c.encode])

    def test_si_y_no_son_dos_simbolos_distintos_con_su_tono_y_su_texto(self):
        ficha = self._ficha()
        for fila, codec in enumerate(self.foto.gpus[0].codecs):
            for columna, puede in ((1, codec.decode), (2, codec.encode)):
                celda = ficha.codecs._cells[fila][columna]
                with self.subTest(codec=codec.name, columna=columna):
                    self.assertEqual(celda.full_text(), "✓" if puede else "✗")
                    self.assertEqual(celda.property("tone"), "yes" if puede else "no")
                    # Y dicho con palabras, para quien no distinga el color.
                    self.assertEqual(celda.toolTip(),
                                     _("gpu.codec.yes" if puede else "gpu.codec.no"))

    def test_el_no_no_lleva_el_color_de_un_fallo_ni_el_de_un_aviso(self):
        from silux.ui import theme

        hoja = theme.stylesheet(self.paleta if hasattr(self, "paleta")
                                else theme.palette_for(self.app, "dark"))
        regla = hoja.split('QLabel#FieldName[tone="no"]')[1].split("}")[0]
        paleta = theme.palette_for(self.app, "dark")
        self.assertNotIn(paleta.warn, regla)
        self.assertNotIn(f"color: {paleta.crit};", regla)
        self.assertIn("rgba(", regla)
        si = hoja.split('QLabel#FieldName[tone="yes"]')[1].split("}")[0]
        self.assertIn(paleta.ok, si)

    def test_la_tabla_no_es_un_bloque_del_color_de_la_pagina(self):
        ficha = self._ficha()
        self.assertEqual(ficha.codecs.widget().objectName(), "TableBody")
        from silux.ui import theme
        self.assertIn("QWidget#TableBody { background: transparent; }",
                      theme.stylesheet(theme.palette_for(self.app, "dark")))


if __name__ == "__main__":
    unittest.main()
