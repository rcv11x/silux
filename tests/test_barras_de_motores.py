"""Cada gráfica tiene en «Ahora mismo» una barra por motor que deja medir.

Lo que da cada driver está en docs/motores-de-graficas.md:

- Intel (el volcado del i5-10400, UHD 630, i915, sin permisos): los motores
  salen de `engine/` en el nodo DRM, que no pide nada, y su uso del PMU del
  kernel, que sí. Sin permisos no hay barra (lo dice la línea de la cabecera,
  y la tabla de motores lleva sus candados); con permisos, su cifra.
- AMD (el del 5800X3D, RX 9070 XT): «Render / 3D» y una sola de video,
  porque codificar y decodificar van por el mismo motor y con una cifra.
- NVIDIA: render, decodificar y codificar, que NVML mide aparte.

Lo que el driver no publica no tiene barra y se nombra al pie.
"""

import ctypes
import dataclasses
import unittest
from unittest import mock

from silux import nvml, render
from silux.i18n import _
from tests import qt
from tests.test_equipos import EQUIPOS, foto, shared_snapshot
from tests.test_nvidia import UNA_4070, recolectar


def nombre(clave):
    from silux.ui.pages.graphics import BARRAS_DE_MOTOR
    return _(BARRAS_DE_MOTOR[clave])


class _Pagina:
    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.fotos = {n: foto(EQUIPOS / n)[0] for n in ("5800x3d", "i5-10400")}

    def seccion(self, snapshot):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.graphics import GraphicsPage
        pagina = GraphicsPage(theme.palette_for(self.app, "dark"), Preferences().normalized())
        self.addCleanup(pagina.deleteLater)
        pagina.resize(1200, 900)
        pagina.show()
        pagina.apply(snapshot)
        self.app.processEvents()
        return pagina._sections[0]


class TestIntel(_Pagina, unittest.TestCase):
    def test_without_permissions_no_empty_bars(self):
        """Four or five empty bars, each with its padlock, said nothing: the
        header's line says it once, with its button, and the engines' table
        keeps each one's padlock."""
        for dump in ("i5-10400", "core-ultra5-225h"):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                section = self.seccion(snapshot)
                self.assertEqual(section.now.visible_rows(), [])
                self.assertFalse(section.now_card.isVisible())
                self.assertTrue(section.elevation_buttons)
                self.assertTrue(section.engine_card.isVisible())
                for row in range(len(snapshot.gpus[0].engines)):
                    self.assertTrue(section.engines.is_cell_locked(row, 2))
                self.assertEqual(section._now_gap, "", "held by a permission isn't unpublished")

    def test_what_the_card_doesnt_publish_is_still_said(self):
        """A GMA 3150 has one engine, held by a permission, and no video
        engine to measure: with its bar gone, that goes to the grey line."""
        section = self.seccion(shared_snapshot(EQUIPOS / "atom-n470"))
        self.assertFalse(section.now_card.isVisible())
        self.assertIn(_("gpu.now.gap.video"), section._now_gap)
        self.assertIsNotNone(section._unread_line)

    def test_the_card_beside_the_intel_keeps_its_bars(self):
        """A laptop with a GeForce and two desktops with a card of their own
        and the processor's graphics: that card's bars, all with a figure, and
        none for the Intel."""
        from silux.ui.pages.graphics import GpuSection
        from silux.ui.widgets import LockMark

        for dump in ("i5-12450h", "core-ultra5-245k", "core-ultra9-285k"):
            snapshot = shared_snapshot(EQUIPOS / dump)
            sections = self.seccion(snapshot).window().findChildren(GpuSection)
            self.assertEqual(len(sections), 2)
            for gpu, section in zip(snapshot.gpus, sections):
                with self.subTest(dump=dump, driver=gpu.driver):
                    rows = section.now.visible_rows()
                    self.assertEqual(bool(rows), gpu.driver != "i915")
                    self.assertTrue(all(section.now.text_of(row) for row in rows))
                    self.assertFalse([lock for lock in section.now.findChildren(LockMark)
                                      if not lock.isHidden()])

    def test_con_permisos_su_cifra(self):
        # Lo que el ayudante devuelve con permisos: el uso de cada motor del PMU.
        sin = self.fotos["i5-10400"]
        gpu = sin.gpus[0]
        motores = tuple(dataclasses.replace(m, busy_percent=12.0 if m.name == "rcs0" else 0.0)
                        for m in gpu.engines)
        con = dataclasses.replace(sin, gpus=(dataclasses.replace(gpu, engines=motores),),
                                  notes=tuple(n for n in sin.notes if not n.path.startswith("gpus.0")))
        seccion = self.seccion(con)
        self.assertTrue(seccion.now_card.isVisible())
        self.assertEqual(seccion.now.text_of(nombre("engine.render")), "12 %")
        self.assertEqual(seccion.now.text_of(nombre("engine.copy")), "0 %")


    def test_con_xe_no_se_dice_que_no_lo_publique(self):
        """xe publica el uso con un PMU que silux todavía no lee: no hay
        barras, y el pie no puede decir que la gráfica no lo da."""
        gpu = dataclasses.replace(self.fotos["i5-10400"].gpus[0], driver="xe", engines=())
        self.assertEqual(render.engine_levels(gpu), [])
        self.assertEqual(render.engine_gaps(gpu), [])


class TestAmd(_Pagina, unittest.TestCase):
    def test_la_rx_9070_xt_tiene_render_y_una_de_video(self):
        foto_amd = self.fotos["5800x3d"]
        gpu = foto_amd.gpus[0]
        seccion = self.seccion(foto_amd)
        self.assertEqual(seccion.now.text_of(nombre("engine.render")),
                         f"{gpu.busy_percent:.0f} %")
        self.assertEqual(seccion.now.text_of(nombre("engine.video")),
                         f"{gpu.video_busy_percent:.0f} %")
        for clave in ("engine.decode", "engine.encode"):
            self.assertFalse(seccion.now.has(nombre(clave)), "un dato no se reparte en dos")
        for fila in (_("gpu.now.vram"), _("gpu.now.power"), _("gpu.now.bus")):
            self.assertIn(fila, seccion.now.visible_rows(), "las de antes se quedan")
        self.assertFalse(seccion.now_pie.isVisible())

    def test_el_video_no_sale_dos_veces(self):
        seccion = self.seccion(self.fotos["5800x3d"])
        self.assertTrue(seccion.sensors._names[_("gpu.sensor.videouse")].isHidden())

    def test_sin_uso_del_video_se_dice_al_pie(self):
        """Una AMD sin `vcn_busy_percent` (antes de Linux 6.10) y con la
        telemetría en el formato 1.0, que no se interpreta: no hay de dónde
        sacar el uso del video."""
        foto_amd = self.fotos["5800x3d"]
        gpu = dataclasses.replace(foto_amd.gpus[0], video_busy_percent=None)
        seccion = self.seccion(dataclasses.replace(foto_amd, gpus=(gpu,)))
        self.assertFalse(seccion.now.has(nombre("engine.video"))
                         and nombre("engine.video") in seccion.now.visible_rows())
        self.assertTrue(seccion.now_pie.isVisible())
        self.assertEqual(seccion.now_pie.text(),
                         _("gpu.now.gap").format(motores=_("gpu.now.gap.video")))
        # Said once, at the foot of «Right now»: its row goes, no dash.
        self.assertTrue(seccion.sensors._names[_("gpu.sensor.videouse")].isHidden())

    def test_dormida_no_tiene_barras_ni_pie(self):
        gpu = dataclasses.replace(self.fotos["5800x3d"].gpus[0], suspended=True,
                                  busy_percent=None, video_busy_percent=None)
        self.assertEqual(render.engine_levels(gpu), [])
        self.assertEqual(render.engine_gaps(gpu), [])


class TestNvidia(_Pagina, unittest.TestCase):
    """Sin una NVIDIA delante: la foto sale del proveedor con lo que NVML
    devolvería (tests/test_nvidia.py)."""

    def foto(self, tarjetas):
        draft = recolectar([{"vendor": "NVIDIA", "pci_slot": "0000:01:00.0",
                             "driver": "nvidia", "integrated": False}], tarjetas)
        return dataclasses.replace(self.fotos["5800x3d"], gpus=draft.freeze().gpus)

    def test_render_decodificar_y_codificar_aparte(self):
        tarjeta = dataclasses.replace(UNA_4070, decode_busy_percent=37.0, encode_busy_percent=5.0)
        seccion = self.seccion(self.foto((tarjeta,)))
        self.assertEqual(seccion.now.text_of(nombre("engine.render")), "31 %")
        self.assertEqual(seccion.now.text_of(nombre("engine.decode")), "37 %")
        self.assertEqual(seccion.now.text_of(nombre("engine.encode")), "5 %")
        self.assertFalse(seccion.now.has(nombre("engine.video")))
        self.assertFalse(seccion.now_pie.isVisible())

    def test_sin_codificador_ni_decodificador_se_dice_al_pie(self):
        seccion = self.seccion(self.foto((UNA_4070,)))
        self.assertEqual(seccion.now.text_of(nombre("engine.render")), "31 %")
        self.assertEqual(seccion.now_pie.text(), _("gpu.now.gap").format(
            motores=render.enumeration([_("gpu.now.gap.decode"), _("gpu.now.gap.encode")],
                                       "list.nor")))

    @staticmethod
    def nouveau():
        """A card that never has a bar: the RTX 3070 on nouveau of a real
        dump. NVIDIA's own driver keeps «Ahora mismo» when NVML gives nothing
        one sample."""
        from tests.test_equipos import shared_snapshot

        return shared_snapshot(EQUIPOS / "ryzen7-5800x-nouveau")

    def test_without_nvml_the_card_goes_and_the_grey_line_says_why(self):
        """nouveau: no bar at all. «Ahora mismo» goes (the author's
        decision), and what it would have said is in the folded line."""
        from PySide6.QtWidgets import QLabel
        from silux.ui.widgets import Plegable

        section = self.seccion(self.nouveau())
        self.assertFalse(section.now_card.isVisible())
        line = next(p for p in section.findChildren(Plegable) if p.objectName() == "UnreadLine")
        said = " ".join(label.text() for label in line.findChildren(QLabel))
        self.assertIn(_("gpu.now.gap.render"), said)

    def test_nvidias_driver_without_its_library_has_no_empty_card(self):
        """NVIDIA's driver installed without NVML: the RTX 3060 Ti of a real
        dump, with the library missing and so no NVML provider. No bar ever:
        «Ahora mismo» goes, and nothing says the card doesn't publish its
        engines, since it does through NVML; the library's notice says why."""
        from unittest import mock

        from PySide6.QtWidgets import QLabel

        from silux import system_deps, volcado
        from silux.collector import Collector
        from silux.providers.nvidia import NvidiaGpus
        from silux.ui.widgets import Plegable
        from tests.interval import second_snapshot

        present = system_deps.present
        with volcado.mounted(EQUIPOS / "ryzen5-5500-nvml"), mock.patch.object(
                system_deps, "present", lambda key: False if key == "nvml" else present(key)):
            collector = Collector()
            collector.providers = [p for p in collector.providers
                                   if not isinstance(p, NvidiaGpus)]
            try:
                snapshot = second_snapshot(collector)
            finally:
                collector.close()
        self.assertEqual((snapshot.gpus[0].driver, snapshot.gpus[0].resting), ("nvidia", False))
        self.assertIn("gpus.packages.nvml", [n.path for n in snapshot.notes])
        section = self.seccion(snapshot)
        self.assertFalse(section.now_card.isVisible())
        self.assertEqual(render.engine_gaps(snapshot.gpus[0]), [])
        lines = [p for p in section.findChildren(Plegable) if p.objectName() == "UnreadLine"]
        said = " ".join(label.text() for line in lines for label in line.findChildren(QLabel))
        self.assertNotIn(_("gpu.now.gap.render"), said)

    def test_nvml_answering_without_engines_says_so(self):
        # NVML answers for the card (memory, power) and gives NOT_SUPPORTED
        # for its engines, as on an old GeForce: nvml.py leaves the three at
        # None. That the card doesn't publish them is true, and said.
        card = dataclasses.replace(UNA_4070, busy_percent=None,
                                   decode_busy_percent=None, encode_busy_percent=None)
        snapshot = self.foto((card,))
        snapshot = dataclasses.replace(snapshot, capabilities=snapshot.capabilities | {"nvml"})
        section = self.seccion(snapshot)
        self.assertEqual(section.now_pie.text(), _("gpu.now.gap").format(
            motores=render.enumeration([_("gpu.now.gap.render"), _("gpu.now.gap.decode"),
                                        _("gpu.now.gap.encode")], "list.nor")))

    def test_one_sample_without_nvml_keeps_the_card(self):
        # A card that had its bars and loses them for a sample (NVML failing
        # once) keeps «Ahora mismo», as before: no swap to the grey line.
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.graphics import GraphicsPage

        page = GraphicsPage(theme.palette_for(self.app, "dark"), Preferences().normalized())
        self.addCleanup(page.deleteLater)
        page.resize(1200, 900)
        page.show()
        page.apply(self.foto((UNA_4070,)))
        page.apply(self.foto(()))
        self.app.processEvents()
        section = page._sections[0]
        self.assertTrue(section.now_card.isVisible())
        self.assertEqual(section._now_gap, "")

    def test_the_grey_line_stays_open_when_it_changes(self):
        from silux.model import Need, Note

        section = self.seccion(self.nouveau())
        line = section._unread_line
        line.set_abierto(True)
        section._folded_notes = (Note("gpus.0", Need.DRIVER, "Otra razón."),)
        section._apply_unread()
        self.assertIsNot(section._unread_line, line)
        self.assertTrue(section._unread_line.abierto())

    def test_the_grey_line_says_a_whole_reason(self):
        # Under «Por qué faltan algunos datos», «El uso de su motor gráfico…»
        # alone gave no why.
        section = self.seccion(self.nouveau())
        self.assertTrue(section._now_gap.startswith(_("gpu.now.gap").split("{")[0]))
        self.assertIn(_("gpu.now.gap.render"), section._now_gap)

    def test_nvml_escribe_dos_enteros(self):
        """El uso de NVENC y NVDEC viene con su periodo de medida: la llamada
        lleva dos punteros, o la biblioteca escribiría en memoria de nadie."""
        recibido = []

        def funcion(asa, uso, periodo):
            recibido.append((uso, periodo))
            ctypes.cast(uso, ctypes.POINTER(ctypes.c_uint)).contents.value = 25
            ctypes.cast(periodo, ctypes.POINTER(ctypes.c_uint)).contents.value = 167000
            return nvml.NVML_SUCCESS

        sesion = nvml.Nvml()
        with mock.patch.object(sesion, "_symbol", lambda *nombres: funcion):
            self.assertEqual(sesion._utilization("nvmlDeviceGetEncoderUtilization", None), 25.0)
        self.assertEqual(len(recibido[0]), 2)


if __name__ == "__main__":
    unittest.main()
