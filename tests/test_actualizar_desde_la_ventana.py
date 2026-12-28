"""La interfaz del actualizador, sin salir a la red.

Las funciones de buscar e instalar se sustituyen por falsas: lo que se
comprueba es lo que hace la ventana con lo que contestan.
"""

import dataclasses
import os
import unittest
from unittest import mock

from silux import __version__, i18n, updates
from silux.i18n import _
from tests import geometry, qt
from tests.architecture import as_x86
from tests.test_equipos import EQUIPOS, shared_snapshot

# Ahead of any version by date as well as of the pruebas.
NUEVA = updates.Release(version=(9999, 12, 31), tag="9999.12.31",
                        url="https://github.com/rcv11x/silux/releases/tag/9999.12.31",
                        assets={updates.NORMAL: "https://example.invalid/a"})


class TestLaVentana(unittest.TestCase):
    def ventana(self, **prefs):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow
        qt.app()
        v = MainWindow(dataclasses.replace(Preferences(), **prefs).normalized())
        self.addCleanup(v.deleteLater)
        return v

    def esperar(self, v):
        v._tarea_de_red.wait(5000)
        qt.app().processEvents()

    def start(self, v):
        # The window started as `main` starts it, without reading anything.
        with mock.patch.object(v.sampler, "start"):
            v.start()

    def test_on_by_default_it_checks_a_little_after_opening(self):
        v = self.ventana(welcome_shown=True)
        self.assertTrue(v.settings_page.check_updates.isChecked())
        # Built alone, as a capture builds it, it asks nothing.
        self.assertFalse(v._check_at_start.isActive())
        self.start(v)
        self.assertTrue(v._check_at_start.isActive())
        self.assertTrue(v.update_button.isHidden())

    def test_switched_off_it_does_not_check_on_opening(self):
        v = self.ventana(check_updates=False, welcome_shown=True)
        self.start(v)
        self.assertFalse(v._check_at_start.isActive())
        self.assertIsNone(v._tarea_de_red)

    def test_without_network_it_says_so_and_offers_nothing(self):
        # The real check, with the suite offline (tests/__init__.py).
        v = self.ventana()
        self.assertIs(v._buscar_version, updates.check_in_child)
        v.buscar_actualizacion()
        self.esperar(v)
        self.assertIn(_("updates.err.offline"), v.settings_page.update_status.text())
        self.assertTrue(v.update_button.isHidden())
        self.assertTrue(v.settings_page.update_install_row.isHidden())

    def test_closing_while_github_is_slow_neither_waits_nor_aborts(self):
        # On by default, a check is under way in the first seconds of every
        # session. A QThread destroyed with the window aborted the process.
        import threading

        import shiboken6
        from silux.settings import Preferences
        from silux.ui.app import MainWindow
        answer = threading.Event()
        self.addCleanup(answer.set)
        qt.app()
        v = MainWindow(Preferences().normalized())
        v._buscar_version = lambda channel="stable": answer.wait(10) and None
        v.buscar_actualizacion()
        task = v._tarea_de_red
        v.close()
        shiboken6.delete(v)
        answer.set()
        self.assertTrue(task.wait(5000))
        qt.app().processEvents()

    def test_the_sidebar_notice_shows_with_the_bar_folded(self):
        v = self.ventana()
        v._version_nueva = NUEVA
        v.set_nav_folded(True)
        v._pintar_version_nueva()
        self.assertFalse(v.update_button.isHidden())
        self.assertEqual(v.update_button.text(), "↑")
        self.assertIn("9999.12.31", v.update_button.toolTip())
        v.set_nav_folded(False)
        v._pintar_version_nueva()
        self.assertEqual(v.update_button.text(), _("updates.button.short"))
        self.assertIn("9999.12.31", v.update_button.toolTip())

    def test_the_sidebar_notice_leads_to_the_updates_in_settings(self):
        v = self.ventana()
        v.resize(900, 680)
        v.show()
        qt.app().processEvents()
        v._version_nueva = NUEVA
        v._pintar_version_nueva()
        v._instalar_version = mock.Mock(side_effect=AssertionError("it only leads there"))
        v.update_button.click()
        for _turn in range(4):
            qt.app().processEvents()
        page = v.settings_page
        self.assertIs(v.stack.currentWidget(), page)
        self.assertTrue(page.update_install_row.isVisibleTo(page))
        self.assertIn("9999.12.31", page.update_install.text())
        # Scrolled down to the group, its top at the page's or as far as the
        # page goes, and all of it in view with its button.
        bar, card = page.verticalScrollBar(), page.updates_card
        top = card.mapTo(page.viewport(), card.rect().topLeft()).y()
        self.assertGreater(bar.value(), 0)
        self.assertTrue(0 <= top < page.viewport().height() // 3
                        or bar.value() == bar.maximum(), top)
        self.assertLessEqual(top + card.height(), page.viewport().height())
        self.assertFalse(page.update_install.visibleRegion().isEmpty())
        v._instalar_version.assert_not_called()

    def test_the_button_in_settings_installs(self):
        v = self.ventana()
        v._version_nueva = NUEVA
        v._pintar_version_nueva()
        with mock.patch.object(updates, "replaceable_path", return_value=None), \
                mock.patch("PySide6.QtWidgets.QMessageBox.information") as aviso:
            v.settings_page.update_install.click()
        self.assertIn(NUEVA.url, aviso.call_args[0][2])

    def test_buscar_ahora_con_version_nueva_pone_el_aviso(self):
        v = self.ventana()
        v._buscar_version = lambda channel="stable": NUEVA
        v.settings_page.update_now.click()
        self.esperar(v)
        self.assertFalse(v.update_button.isHidden())
        # As the window writes every version: «9999.12.31», «0.4-prueba3».
        self.assertIn("9999.12.31", v.update_button.toolTip())
        self.assertIn("9999.12.31", v.settings_page.update_status.text())

    def test_sin_version_nueva_lo_dice_y_no_hay_aviso(self):
        v = self.ventana()
        # Una más antigua que cualquiera: la que corre puede ser de prueba
        # (0.4.0rc1), y una de prueba no es una release que se ofrezca.
        antigua = updates.Release(version=(0, 0, 0), tag="v0.0.0", url="u")
        v._buscar_version = lambda channel="stable": antigua
        v.buscar_actualizacion()
        self.esperar(v)
        self.assertTrue(v.update_button.isHidden())
        # Ahead of the latest published (a test version is): nothing newer,
        # and not «you have the latest», which would be another one.
        self.assertEqual(v.settings_page.update_status.text(), _("updates.none"))

    def test_the_latest_one_is_named_as_the_app_names_it(self):
        from silux import render
        v = self.ventana()
        v._buscar_version = lambda channel="stable": updates.Release(version=(0, 0, 0), tag="v0.0.0", url="u")
        with mock.patch.object(updates, "is_current", return_value=True):
            v.buscar_actualizacion()
            self.esperar(v)
        self.assertEqual(v.settings_page.update_status.text(),
                         _("updates.latest").format(version=render.version(__version__)))
        self.assertNotIn("rc", v.settings_page.update_status.text())

    def test_un_error_de_red_se_dice(self):
        v = self.ventana()
        def falla(channel="stable"):
            raise updates.UpdateError("offline", "sin red")
        v._buscar_version = falla
        v.buscar_actualizacion()
        self.esperar(v)
        self.assertIn(_("updates.err.offline"), v.settings_page.update_status.text())

    def test_github_limiting_says_until_when_and_the_report_says_why(self):
        """A tester behind a carrier's NAT read «no connection» for an hour:
        GitHub was limiting the questions from her address."""
        from silux import render, report

        opens = 1796504319
        v = self.ventana()

        def limited(channel="stable"):
            raise updates.UpdateError("ratelimit", "HTTPError: HTTP Error 403 "
                                      "(x-ratelimit-remaining=0)", reset_at=opens, status=403)

        v._buscar_version = limited
        v.buscar_actualizacion()
        self.esperar(v)
        said = v.settings_page.update_status.text()
        self.assertIn(render.update_reason("ratelimit", opens), said)
        self.assertIn(render.time_of_day(opens), said)
        self.assertNotIn(_("updates.err.offline"), said)
        check = v.update_check()
        self.assertEqual((check.found, check.code, check.reset_at_s, check.status),
                         ("error", "ratelimit", opens, 403))
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        text = "\n".join(report._update_check(v.for_the_report(snapshot), _))
        self.assertIn(render.update_reason("ratelimit", opens), text)
        self.assertIn("x-ratelimit-remaining=0", text)

    def test_desde_el_codigo_solo_avisa_y_no_baja_nada(self):
        v = self.ventana()
        v._version_nueva = NUEVA
        v._instalar_version = mock.Mock(side_effect=AssertionError("no debía bajar nada"))
        with mock.patch.dict(os.environ, {}, clear=False), \
                mock.patch.object(updates, "replaceable_path", return_value=None), \
                mock.patch("PySide6.QtWidgets.QMessageBox.information") as aviso:
            os.environ.pop("APPIMAGE", None)
            v._actualizar()
        v._instalar_version.assert_not_called()
        self.assertIn(NUEVA.url, aviso.call_args[0][2])

    def test_desde_el_appimage_baja_y_ofrece_reiniciar(self):
        v = self.ventana()
        v._version_nueva = NUEVA
        destino = "/tmp/silux-x86_64.AppImage"
        v._instalar_version = mock.Mock(return_value=destino)
        # Shown without a click: nothing pressed, so no restart.
        with mock.patch.object(updates, "replaceable_path", return_value=destino), \
                mock.patch("silux.ui.dialogs.UpdatedDialog.exec") as shown:
            v._actualizar()
            self.esperar(v)
        v._instalar_version.assert_called_once_with(NUEVA, destino)
        shown.assert_called_once()
        self.assertTrue(v.update_button.isHidden())


class TestWhileItDownloads(unittest.TestCase):
    """One download at a time. Folding the bar or changing the theme wrote
    the buttons anew, ready to press: a second download started, and its end
    broke on a version already installed.

    The cases: the bar folded and unfolded; the theme, the language and the
    letter changed; the download done, failed, and the window closed before
    it ends."""

    TARGET = "/tmp/silux-x86_64.AppImage"

    def setUp(self):
        import threading

        self.app = qt.app()
        self.addCleanup(i18n.set_language, i18n.current())
        self.addCleanup(qt.reset_theme)
        self.ended = threading.Event()
        self.addCleanup(self.ended.set)
        self.failure = None
        self.asked = []
        # Patched for the whole test: a dialog left open would block the run.
        for name, target in (("done", "silux.ui.dialogs.UpdatedDialog.exec"),
                             ("warned", "PySide6.QtWidgets.QMessageBox.warning")):
            patch = mock.patch(target)
            setattr(self, name, patch.start())
            self.addCleanup(patch.stop)
        patch = mock.patch.object(updates, "replaceable_path", return_value=self.TARGET)
        patch.start()
        self.addCleanup(patch.stop)

    def _download(self, release, target):
        self.asked.append(release)
        # Only the test ends it (`_end`, or its cleanup). With ten seconds it
        # ended by itself on a busy machine, and its buttons went, as they
        # should, while the window was still being changed.
        self.ended.wait(240)
        if self.failure is not None:
            raise self.failure
        return target

    def _downloading(self):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        window = MainWindow(Preferences(theme="dark", welcome_shown=True).normalized())
        self.addCleanup(qt.close_and_delete, window)
        window.resize(900, 680)
        window.show()
        window._instalar_version = self._download
        window._buscada(NUEVA, None)
        geometry.settle(self.app)
        window.settings_page.update_install.click()
        return window

    def _end(self, window):
        self.ended.set()
        self.assertTrue(window._tarea_de_red.wait(5000))
        geometry.settle(self.app)

    def _says_so_and_cannot_be_asked_again(self, window):
        geometry.settle(self.app)
        saying = _("updates.downloading").format(version="9999.12.31")
        folded = window._nav_delegate.folded
        self.assertEqual(window.update_button.text(), "↑" if folded else saying)
        self.assertEqual(window.update_button.toolTip(), saying)
        self.assertEqual(window.settings_page.update_install.text(), saying)
        for button in (window.update_button, window.settings_page.update_install):
            self.assertFalse(button.isHidden())
            self.assertFalse(button.isEnabled())
            button.click()
        window._actualizar()
        self.assertEqual(self.asked, [NUEVA])

    def test_whatever_writes_the_buttons_anew(self):
        window = self._downloading()
        self._says_so_and_cannot_be_asked_again(window)
        for folded in (True, False):
            with self.subTest(folded=folded):
                window._toggle_nav()
                self.assertEqual(window._nav_delegate.folded, folded)
                self._says_so_and_cannot_be_asked_again(window)
        for change in ({"theme": "light"}, {"language": "en"}, {"font_scale": "máximo"}):
            with self.subTest(**change):
                before = window.settings_page
                window._on_preferences(dataclasses.replace(window.prefs, **change))
                geometry.settle(self.app)
                self.assertIsNot(window.settings_page, before)
                self._says_so_and_cannot_be_asked_again(window)
        self._end(window)
        self.done.assert_called_once()
        self.assertTrue(window.update_button.isHidden())
        self.assertTrue(window.settings_page.update_install_row.isHidden())

    def test_failed_it_can_be_asked_again(self):
        window = self._downloading()
        window._toggle_nav()
        window._toggle_nav()
        self.failure = updates.UpdateError("offline", "no network")
        self._end(window)
        self.assertIn(_("updates.err.offline"), self.warned.call_args[0][2])
        install = window.settings_page.update_install
        self.assertTrue(install.isEnabled())
        self.assertTrue(window.update_button.isEnabled())
        self.assertEqual(install.text(), _("updates.button").format(version="9999.12.31"))
        self.assertEqual(window.update_button.text(), _("updates.button.short"))
        self.failure = None
        install.click()
        self._end(window)
        self.done.assert_called_once()
        self.assertEqual(self.asked, [NUEVA, NUEVA])

    def test_closed_meanwhile_nothing_opens_over_it(self):
        """Its end can reach a window already closed: with a dialog open, Qt
        doesn't quit."""
        for failure in (None, updates.UpdateError("offline", "no network")):
            with self.subTest(failure=failure):
                self.ended.clear()
                window = self._downloading()
                window.close()
                self.failure = failure
                self._end(window)
                self.done.assert_not_called()
                self.warned.assert_not_called()


@as_x86
class TestTheCompatibleOneOnAModernProcessor(unittest.TestCase):
    """A tester downloaded the compatible AppImage for a processor that runs
    the normal one: About says so, in one line, and only there."""

    def _about_note(self, build: str, cpuinfo: str):
        import pathlib
        import tempfile

        from silux.settings import Preferences
        from silux.ui import guarda
        from silux.ui.app import MainWindow

        qt.app()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = pathlib.Path(folder.name) / "cpuinfo"
        path.write_text(cpuinfo, encoding="utf-8")
        with mock.patch.object(updates, "build_id", return_value=build), \
                mock.patch.object(guarda, "CPUINFO", str(path)), \
                mock.patch.object(guarda.os, "uname", return_value=mock.Mock(machine="x86_64")):
            window = MainWindow(Preferences().normalized())
        self.addCleanup(window.close)
        note = window.about_page.compat_note
        return note.text() if note is not None else None

    def test_it_says_the_normal_one_would_run(self):
        from tests.test_arranque import MODERNO
        text = self._about_note("20261123.a5b145b-compat", MODERNO)
        self.assertEqual(text, _("about.compat.normal").format(archivo=updates.NORMAL))

    def test_not_on_a_processor_without_v2_nor_on_the_normal_one(self):
        from tests.test_arranque import MODERNO, PHENOM_II
        self.assertIsNone(self._about_note("20261123.a5b145b-compat", PHENOM_II))
        self.assertIsNone(self._about_note("20261123.a5b145b", MODERNO))


if __name__ == "__main__":
    unittest.main()
