"""El aviso de Inicio: lo que falta por permisos, junto, y cómo se aparta.

Con los volcados de los dos equipos, que son sin permisos: cinco datos en el
i5-10400 y tres en el 5800X3D. La foto «con permisos» es la misma sin sus
notas de permisos y con el ayudante conectado, que es lo que cambia cuando se
dan.
"""

import dataclasses
import os
import tempfile
import unittest
from unittest import mock

from silux.model import Need, PrivilegedState
from tests import qt
from tests.test_equipos import EQUIPOS, foto

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

INTEL, AMD = "i5-10400", "5800x3d"


def con_permisos(f):
    return dataclasses.replace(
        f, notes=tuple(n for n in f.notes if n.need is not Need.ROOT),
        privileged=PrivilegedState(supported=True, connected=True))


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestElAvisoDeInicio(unittest.TestCase):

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

    def _ventana(self, **preferencias):
        from silux import settings
        from silux.ui.app import MainWindow

        guardadas = settings.load()
        ventana = MainWindow(dataclasses.replace(guardadas, **preferencias).normalized())
        ventana.show()
        self.addCleanup(ventana.close)
        return ventana

    def _aviso(self, ventana):
        return ventana.home_page.permission_notice

    def test_sale_con_lo_que_falta_en_cada_equipo(self):
        for nombre, cuantos in ((INTEL, 5), (AMD, 3)):
            with self.subTest(equipo=nombre):
                ventana = self._ventana()
                f = self.fotos[nombre]
                ventana._on_sample(f)
                aviso = self._aviso(ventana)
                self.assertFalse(aviso.isHidden())
                self.assertIn(str(cuantos), aviso.title.text())
                self.assertEqual([l.text() for l in aviso.lines],
                                 [n.what for n in f.permission_notes])

    def test_under_the_header_and_before_the_cards(self):
        # At the very top it was 130 px of notice before the first datum, and
        # then it went under every card. In one line now, it goes where every
        # page has its notices: right under the header, the header first.
        ventana = self._ventana()
        ventana._on_sample(self.fotos[AMD])
        self.app.processEvents()
        inicio = ventana.home_page
        aviso = self._aviso(ventana)
        self.assertFalse(aviso.isHidden())
        raiz = inicio.widget()
        def alto(widget):
            return widget.mapTo(raiz, widget.rect().topLeft()).y()
        header = inicio.title
        while header.parentWidget() is not raiz:
            header = header.parentWidget()
        self.assertEqual(alto(header), raiz.layout().contentsMargins().top())
        self.assertGreaterEqual(alto(aviso), alto(header) + header.height())
        for tarjeta in (inicio.cpu, inicio.memoria, inicio.red):
            self.assertLess(alto(aviso), alto(tarjeta))

    def test_con_todo_leido_no_sale(self):
        ventana = self._ventana()
        ventana._on_sample(con_permisos(self.fotos[INTEL]))
        self.assertTrue(self._aviso(ventana).isHidden())

    def test_sin_ayudante_no_ofrece_lo_que_no_puede_dar(self):
        ventana = self._ventana()
        ventana._on_sample(dataclasses.replace(
            self.fotos[INTEL], privileged=PrivilegedState(supported=False)))
        self.assertTrue(self._aviso(ventana).isHidden())

    def test_desaparece_solo_al_dar_los_permisos(self):
        ventana = self._ventana()
        ventana._on_sample(self.fotos[INTEL])
        self.assertFalse(self._aviso(ventana).isHidden())
        ventana._on_sample(con_permisos(self.fotos[INTEL]))
        self.assertTrue(self._aviso(ventana).isHidden())

    def test_en_compacto_la_lista_es_un_renglon(self):
        ventana = self._ventana(density="compact")
        f = self.fotos[INTEL]
        ventana._on_sample(f)
        lineas = [l.text() for l in self._aviso(ventana).lines]
        self.assertEqual(len(lineas), 1)
        for nota in f.permission_notes:
            self.assertIn(nota.what, lineas[0])

    def test_dar_permisos_los_pide(self):
        # Con el ayudante y su regla al día; sin ellos, antes sale el aviso
        # de lo que dirá la ventana de la contraseña (test_dialogo_de_permisos).
        from silux.privileged.client import PrivilegedClient
        ventana = self._ventana()
        ventana._on_sample(self.fotos[AMD])
        with mock.patch.object(PrivilegedClient, "installed", return_value=True), \
             mock.patch.object(PrivilegedClient, "up_to_date", return_value=True), \
             mock.patch.object(ventana.sampler, "request_elevation") as pedir:
            self._aviso(ventana).grant_button.click()
        pedir.assert_called_once()
        # Mientras polkit pregunta no se puede pulsar otra vez…
        self.assertFalse(self._aviso(ventana).grant_button.isEnabled())
        # …y con la muestra siguiente vuelve, se hayan dado o no.
        ventana._on_sample(self.fotos[AMD])
        self.assertTrue(self._aviso(ventana).grant_button.isEnabled())

    def test_ahora_no_dura_lo_que_la_sesion(self):
        from dataclasses import replace

        ventana = self._ventana()
        ventana._on_sample(self.fotos[AMD])
        self._aviso(ventana).snooze_button.click()
        self.assertTrue(self._aviso(ventana).isHidden())
        ventana._on_sample(self.fotos[AMD])
        self.assertTrue(self._aviso(ventana).isHidden(), "volvió con la muestra siguiente")
        # Cambiar el tema rehace la página: el aviso no puede volver por eso.
        ventana._on_preferences(replace(ventana.prefs, theme="light"))
        ventana._on_sample(self.fotos[AMD])
        self.assertTrue(self._aviso(ventana).isHidden(), "volvió al rehacer la página")
        # En el arranque siguiente, sí.
        otra = self._ventana()
        otra._on_sample(self.fotos[AMD])
        self.assertFalse(self._aviso(otra).isHidden())

    def test_no_volver_a_mostrar_se_guarda(self):
        from silux import settings

        ventana = self._ventana()
        ventana._on_sample(self.fotos[AMD])
        self._aviso(ventana).dismiss_button.click()
        self.assertTrue(self._aviso(ventana).isHidden())
        self.assertTrue(settings.load().permission_notice_dismissed)
        otra = self._ventana()
        otra._on_sample(self.fotos[AMD])
        self.assertTrue(self._aviso(otra).isHidden())

    def test_si_deja_de_leerse_vuelve_aunque_se_hubiera_quitado(self):
        # Un ayudante que se cae a media sesión: lo que se estaba leyendo deja
        # de leerse. Eso es otro aviso, y «No volver a mostrar» no lo calla.
        ventana = self._ventana(permission_notice_dismissed=True)
        f = self.fotos[INTEL]
        ventana._on_sample(f)
        self.assertTrue(self._aviso(ventana).isHidden())
        ventana._on_sample(con_permisos(f))
        ventana._on_sample(f)
        aviso = self._aviso(ventana)
        self.assertFalse(aviso.isHidden())
        from silux.i18n import _
        self.assertEqual(aviso.title.text(), _("perm.notice.lost.many").format(n=5))
        # Y apartado, no insiste mientras dure.
        aviso.snooze_button.click()
        ventana._on_sample(f)
        self.assertTrue(aviso.isHidden())

    def test_repintar_no_crea_widgets(self):
        ventana = self._ventana()
        f = self.fotos[INTEL]
        ventana._on_sample(f)
        aviso = self._aviso(ventana)
        antes = len(aviso.findChildren(object))
        for _vez in range(10):
            ventana._on_sample(f)
        self.assertEqual(len(aviso.findChildren(object)), antes)


if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestLosAvisosDeLasPaginas(unittest.TestCase):
    """Each page's line of what permissions would bring, with its button,
    always: only Home's box is put away, and Settings brings it back. Put
    away, every page lost its way to ask (the author's machine). What is
    missing is still said where it is missing, with its lock, and in the
    status bar's link.
    """

    @classmethod
    def setUpClass(cls):
        from tests.test_equipos import snapshot_with_a_stuck_counter

        cls.app = qt.app()
        # With its RAPL counter read twice and stuck: a notice that isn't
        # about permissions («cpu.power»), on the CPU page.
        cls.foto = snapshot_with_a_stuck_counter(EQUIPOS / INTEL)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        parche = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp.name})
        parche.start()
        self.addCleanup(parche.stop)

    def _ventana(self, **preferencias):
        from silux import settings
        from silux.ui.app import MainWindow

        ventana = MainWindow(dataclasses.replace(settings.load(), **preferencias).normalized())
        ventana.resize(1440, 880)
        ventana.show()
        self.addCleanup(ventana.close)
        ventana._on_sample(self.foto)
        ventana._on_sample(self.foto)
        for _vez in range(3):
            self.app.processEvents()
        return ventana

    def test_a_page_s_line_reads_and_explains_and_is_not_put_away(self):
        # «No volver a pedirla» (instalar el ayudante para siempre) iba al
        # lado de «Ahora no» y «No volver a mostrar» y se leía como una
        # tercera forma de quitar el aviso. Ahora está en «Qué hace esto»;
        # and a page's line has no way to put it away: it stays.
        from PySide6.QtWidgets import QPushButton
        from silux.i18n import _
        from silux.privileged.client import PrivilegedClient

        # Sin un ayudante atrasado en el sistema, que añade su botón: si
        # quien ejecuta la suite tiene uno, este test no habla de eso.
        with mock.patch.object(PrivilegedClient, "needs_reinstall", return_value=False):
            ventana = self._ventana()
        # A page's line, nothing to put away: only Home's box is.
        for nombre, notice, read, away in (
                ("Memoria", ventana.memory_page.elevation, _("perm.read.button"), []),
                ("Almacenamiento", ventana.storage_page.elevation_card, _("perm.read.button"),
                 [])):
            ventana.select_section(nombre)
            self.app.processEvents()
            # In sight, the button that reads; folded, the rest.
            notice.more.click()
            self.app.processEvents()
            folded = notice.details.findChildren(QPushButton)
            in_line = [b.text() for b in notice.findChildren(QPushButton)
                       if b.isVisible() and b not in folded and b is not notice.more]
            visibles = [b.text() for b in folded if b.isVisible()]
            with self.subTest(pagina=nombre):
                self.assertEqual(in_line, [read])
                self.assertEqual(visibles, [_("perm.notice.explain"), *away])
                self.assertFalse([t for t in in_line + visibles if "pedirla" in t])

    def test_con_un_ayudante_atrasado_su_boton_va_primero_y_cabe(self):
        """With the helper installed from another version, «Update the
        helper» goes first, as in Home's notice, and in compact at 900 px
        the card still fits: the row folds into a column when it doesn't.
        In its row, before the fold, Memory and Storage came out cut."""
        from PySide6.QtCore import QPoint
        from silux.privileged.client import PrivilegedClient
        from silux.ui import theme

        from silux.settings import Preferences

        normales = Preferences().normalized()
        self.addCleanup(theme.apply, self.app, normales.theme, normales.density,
                        normales.font_scale)
        # La densidad se aplica antes de montar la ventana, como al arrancar.
        theme.apply(self.app, normales.theme, "compact", normales.font_scale)
        with mock.patch.object(PrivilegedClient, "needs_reinstall", return_value=True):
            ventana = self._ventana(density="compact", window_width=900, window_height=680)
            ventana.resize(900, 680)
            for nombre, pagina in (("Memoria", ventana.memory_page),
                                   ("Almacenamiento", ventana.storage_page)):
                ventana.select_section(nombre)
                for _vez in range(5):
                    self.app.processEvents()
                with self.subTest(pagina=nombre):
                    boton = pagina.permanent_button
                    self.assertTrue(boton.isVisible())
                    def place(w):
                        point = w.mapTo(ventana, QPoint(0, 0))
                        return point.y(), point.x()
                    # First: above when the row folds, to the left when not.
                    self.assertLess(place(boton), place(pagina.elevation_button))
                    derecha = boton.mapTo(ventana, QPoint(boton.width(), 0)).x()
                    self.assertLessEqual(derecha, ventana.width(), boton.text())
                    tarjeta = (pagina.elevation_card if nombre == "Almacenamiento"
                               else pagina.elevation)
                    self.assertLessEqual(
                        tarjeta.mapTo(ventana, QPoint(tarjeta.width(), 0)).x(), ventana.width())

    def test_que_hace_esto_abre_el_dialogo_desde_la_pagina(self):
        from silux.privileged.client import PrivilegedClient

        ventana = self._ventana()
        ventana.select_section("Memoria")
        # Sin ayudante instalado, que es cuando se ofrece: con uno al día en
        # el equipo de quien ejecuta la suite el botón no sale, y está bien.
        with mock.patch.object(PrivilegedClient, "installed", return_value=False):
            ventana.memory_page.explain_button.click()
        self.assertTrue(ventana._dialogo_permisos.isVisible())
        self.addCleanup(ventana._dialogo_permisos.close)
        # Y ahí sigue estando darlos para siempre.
        self.assertTrue(ventana._dialogo_permisos.permanent_button.isVisible())

    @staticmethod
    def _avisos_con_boton(host):
        avisos = []
        for indice in range(host.count()):
            widget = host.itemAt(indice).widget()
            if widget is not None and getattr(widget, "action_button", None):
                avisos.append(widget)
        return avisos

    def _de_permisos(self, ventana):
        """Lo que cada página enseña para pedir permisos al abrirla.

        Abriéndolas una a una, como quien las mira: la ventana solo pinta la
        página que se ve, y las demás se ponen al día al abrirlas."""
        # Each page's line with its button in sight, in its header.
        leer = {
            "CPU": lambda: any(not a.action_button.isHidden() for a in self._avisos_con_boton(
                ventana.cpu_page._permission_host)),
            "Gráficos": lambda: any(not a.action_button.isHidden() for a in self._avisos_con_boton(
                ventana.graphics_page._sections[0]._permission_host)),
            "Almacenamiento": lambda: (not ventana.storage_page.elevation_card.isHidden()
                                       and not ventana.storage_page.elevation_button.isHidden()),
            "Memoria": lambda: (not ventana.memory_page.elevation.isHidden()
                                and not ventana.memory_page.elevation_button.isHidden()),
        }
        visto = {}
        for seccion, lectura in leer.items():
            ventana.select_section(seccion)
            visto[seccion] = lectura()
        return visto

    def test_only_home_s_notice_can_be_put_away(self):
        # «Not now» and «Don't show again» put away Home's box; a page's
        # line has neither, as it stays.
        from silux.i18n import _

        ventana = self._ventana()
        self.assertEqual(self._de_permisos(ventana),
                         {"CPU": True, "Gráficos": True, "Almacenamiento": True,
                          "Memoria": True})
        home = ventana.home_page.permission_notice
        self.assertEqual(home.snooze_button.text(), _("perm.notice.later"))
        self.assertEqual(home.dismiss_button.text(), _("perm.notice.never"))
        ficha = ventana.graphics_page._sections[0]
        for aviso in (self._avisos_con_boton(ventana.cpu_page._permission_host)
                      + self._avisos_con_boton(ficha._permission_host)):
            with self.subTest(donde=type(aviso).__name__):
                self.assertIsNone(getattr(aviso, "snooze_button", None))
                self.assertIsNone(getattr(aviso, "dismiss_button", None))
        self.assertFalse(hasattr(ventana.storage_page, "dismiss_button"))

    def test_not_now_on_home_leaves_every_page_s_line(self):
        ventana = self._ventana()
        ventana.home_page.permission_notice.snooze_button.click()
        self.assertTrue(ventana.home_page.permission_notice.isHidden())
        ventana._on_sample(self.foto)
        self.assertEqual(set(self._de_permisos(ventana).values()), {True})

    def test_dont_show_again_on_home_leaves_every_page_s_line(self):
        # The author's machine: «Don't show again» pressed once, and with it
        # every page lost its way to ask for permissions.
        from silux import settings

        ventana = self._ventana()
        ventana.home_page.permission_notice.dismiss_button.click()
        self.assertTrue(settings.load().permission_notice_dismissed)
        otra = self._ventana()
        self.assertTrue(otra.home_page.permission_notice.isHidden())
        self.assertEqual(set(self._de_permisos(otra).values()), {True})

    def test_settings_shows_it_again(self):
        from silux import settings

        ventana = self._ventana(permission_notice_dismissed=True)
        page = ventana.settings_page
        ventana.select_section("Ajustes")
        self.app.processEvents()
        self.assertTrue(page.notice_hidden_row.isVisible())
        self.assertTrue(ventana.home_page.permission_notice.isHidden())
        page.notice_restore_button.click()
        self.app.processEvents()
        self.assertFalse(settings.load().permission_notice_dismissed)
        self.assertFalse(page.notice_hidden_row.isVisible())
        # At once, not with the next sample.
        self.assertFalse(ventana.home_page.permission_notice.isHidden())

    def test_settings_says_nothing_with_it_in_sight(self):
        ventana = self._ventana()
        ventana.select_section("Ajustes")
        self.app.processEvents()
        self.assertFalse(ventana.settings_page.notice_hidden_row.isVisible())
        # Its «Leer con permisos», with a border as on every page.
        self.assertEqual(ventana.settings_page.permission_button.objectName(),
                         ventana.home_page.permission_notice.grant_button.objectName())

    def test_put_away_on_home_settings_knows_and_keeps_it(self):
        # Settings kept its own copy of the preferences: put away on Home,
        # the next change there saved it back as not put away.
        from silux import settings

        ventana = self._ventana()
        ventana.home_page.permission_notice.dismiss_button.click()
        ventana.select_section("Ajustes")
        self.app.processEvents()
        page = ventana.settings_page
        self.assertTrue(page.notice_hidden_row.isVisible())
        # A real change there, through its control.
        page.interval.setValue(page.interval.value() + 1)
        self.app.processEvents()
        self.assertTrue(settings.load().permission_notice_dismissed)

    def test_put_away_on_home_a_choice_in_the_welcome_keeps_it(self):
        # The welcome isn't modal and keeps its own copy too: on the first
        # start, with Home's box in sight, a choice there after «Don't show
        # again» saved it back as not put away; and the other way round.
        from silux import settings

        ventana = self._ventana()
        welcome = ventana.show_welcome()
        self.addCleanup(welcome.close)
        ventana.home_page.permission_notice.dismiss_button.click()
        welcome.updates_switch.setChecked(not welcome.updates_switch.isChecked())
        self.app.processEvents()
        self.assertTrue(settings.load().permission_notice_dismissed)
        ventana.settings_page.notice_restore_button.click()
        welcome.updates_switch.setChecked(not welcome.updates_switch.isChecked())
        self.app.processEvents()
        self.assertFalse(settings.load().permission_notice_dismissed)

    def test_reset_brings_it_back(self):
        from silux import settings

        ventana = self._ventana(permission_notice_dismissed=True)
        page = ventana.settings_page
        with mock.patch("silux.ui.dialogs.confirm", return_value=True):
            page._reset()
        self.app.processEvents()
        self.assertFalse(settings.load().permission_notice_dismissed)
        self.assertFalse(page.notice_hidden_row.isVisible())
        ventana._on_sample(self.foto)
        self.assertFalse(ventana.home_page.permission_notice.isHidden())

    def test_apartados_lo_que_falta_sigue_dicho(self):
        from silux.i18n import _

        ventana = self._ventana(permission_notice_dismissed=True)
        self.assertEqual(set(self._de_permisos(ventana).values()), {True})
        # The bar's link, the voltage's padlock…
        self.assertFalse(ventana._blocked.isHidden())
        grid = next(iter(ventana.cpu_page._sections.values())).processor
        self.assertTrue(grid.is_locked(_("cpu.field.voltage")))
        # …and what isn't about permissions, which isn't put aside: what
        # can't be read goes in the page's folded line.
        self.assertIn("cpu.power", [n.path for n in self.foto.notes])
        host = ventana.cpu_page._notices_host
        self.assertGreater(host.count() + ventana.cpu_page._unread_host.count(), 0)

    def test_al_darlos_y_perderlos_vuelven_tambien_en_las_paginas(self):
        ventana = self._ventana(permission_notice_dismissed=True)
        ventana._on_sample(con_permisos(self.foto))
        ventana._on_sample(self.foto)
        ventana._on_sample(self.foto)
        self.assertTrue(self._de_permisos(ventana)["CPU"])
        self.assertTrue(self._de_permisos(ventana)["Almacenamiento"])
