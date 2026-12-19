"""La línea de órdenes: su ayuda y sus opciones."""

import io
import pathlib
import tempfile
import unittest
from unittest import mock

from silux.i18n import _


class TestLaAyuda(unittest.TestCase):
    """`--help` en el idioma de la interfaz, y las opciones solo en inglés.

    Salía mitad en inglés («usage:», «options:», «show this help message and
    exit») y mitad en español, y las opciones de la ventana eran una mezcla
    (`--anonimo` al lado de `--screenshot`).
    """

    def _ayuda(self, idioma: str, construir) -> str:
        import contextlib
        import io
        from silux import i18n
        anterior = i18n.current()
        self.addCleanup(i18n.set_language, anterior)
        i18n.set_language(idioma)
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida), self.assertRaises(SystemExit):
            construir().parse_args(["--help"])
        return salida.getvalue()

    def test_en_espanol_no_queda_nada_de_argparse_en_ingles(self):
        from silux import cli
        texto = self._ayuda("es", cli.build_parser)
        for ingles in ("usage:", "options:", "show this help", "show program"):
            self.assertNotIn(ingles, texto)
        self.assertIn("uso:", texto)
        self.assertIn("--report", texto)

    def test_en_ingles_tampoco_queda_espanol(self):
        from silux import cli
        texto = self._ayuda("en", cli.build_parser)
        self.assertIn("usage:", texto)
        for espanol in ("informe", "sensores", "opciones", "enseña"):
            self.assertNotIn(espanol, texto)

    def test_the_spanish_aliases_are_gone(self):
        # One way to say each thing: the options are in English only.
        from silux import cli
        parser = cli.build_parser()
        for spanish in (["--informe", "x.md"], ["--sensores"], ["--vigilar"], ["--sin-color"],
                        ["--con-identificadores"], ["--base-de-datos"], ["--corto"],
                        ["--secciones", "cpu"], ["--sin-permisos"], ["--ayuda"]):
            with self.subTest(alias=spanish), mock.patch("sys.stdout", io.StringIO()), \
                    mock.patch("sys.stderr", io.StringIO()), \
                    self.assertRaises(SystemExit) as refused:
                parser.parse_args(spanish)
            self.assertEqual(refused.exception.code, 2)


class TestLaAyudaDeLaVentana(unittest.TestCase):
    """La de la ventana, que es la que sale con `--help` en el AppImage:
    cuenta cómo usar la terminal y el informe, con el nombre del archivo."""

    def test_desde_el_appimage_explica_la_terminal_y_el_informe(self):
        import os
        from unittest import mock
        from silux import i18n, options
        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language("es")
        with mock.patch.dict(os.environ, {"APPIMAGE": "/home/x/silux-x86_64.AppImage"}):
            texto = options.help_text()
        self.assertIn("./silux-x86_64.AppImage -r informe.md", texto)
        self.assertIn("./silux-x86_64.AppImage --cli ", texto)
        self.assertIn("issues", texto)

    def test_options_in_english_only(self):
        from silux import options
        parser = options.window_parser()
        english = parser.parse_args(["--anonymous", "--font-scale", "large", "--page", "CPU"])
        self.assertTrue(english.anonymous)
        self.assertEqual(options.FONT_SCALES[english.font_scale], "grande")
        for spanish in (["--anonimo"], ["--letra", "large"], ["--pagina", "CPU"],
                        ["--captura", "a.png"], ["--font-scale", "grande"], ["--ayuda"]):
            with self.subTest(argv=spanish), mock.patch("sys.stdout", io.StringIO()), \
                    mock.patch("sys.stderr", io.StringIO()), \
                    self.assertRaises(SystemExit) as refused:
                parser.parse_args(spanish)
            self.assertEqual(refused.exception.code, 2)


class TestElInformePidePermisosAlEmpezar(unittest.TestCase):
    """`--report` pide los permisos antes de leer: lo que solo ve el
    administrador (la memoria, la salud de los discos) es a menudo lo que
    hace falta para entender un fallo."""

    def _lanzar(self, *argumentos):
        import contextlib
        import io
        import tempfile
        from unittest import mock
        from silux import cli
        recolector = mock.MagicMock()
        with tempfile.TemporaryDirectory() as carpeta, \
             mock.patch.object(cli, "Collector", return_value=recolector), \
             mock.patch.object(cli.report, "build", return_value="informe\n"), \
             mock.patch.object(cli, "qt_can_start", return_value=False), \
             mock.patch("silux.privileged.client.already_root", return_value=False), \
             contextlib.redirect_stdout(io.StringIO()), \
             contextlib.redirect_stderr(io.StringIO()):
            cli.main(["--report", f"{carpeta}/informe.md", *argumentos])
        return recolector

    def test_los_pide(self):
        self._lanzar().request_elevation.assert_called_once()

    def test_no_los_pide_si_se_dice(self):
        self._lanzar("--without-permissions").request_elevation.assert_not_called()
        self._lanzar("--short").request_elevation.assert_not_called()


class TestVigilarLosSensores(unittest.TestCase):
    """`--sensors --watch` repite el árbol de sensores, no el volcado entero:
    es el ejemplo que da la ayuda («los sensores, cada segundo»)."""

    class _Basta(Exception):
        """Corta el bucle tras una vuelta. No `KeyboardInterrupt`: pytest
        lo toma como que se ha interrumpido la suite entera."""

    def _una_vuelta(self, *argumentos):
        import contextlib
        import io
        import types
        from unittest import mock
        from silux import cli
        salida = io.StringIO()
        # Only the `time` cli sees. `cli.time` is the time module itself, and
        # patching its `sleep` stopped whoever else slept first: the
        # `Popen.wait` of the `git log` behind `build_id()`, which waits with
        # sleeps when git has closed its pipes but cannot be reaped yet. The
        # output came back empty (1 run in 100, CI run 44753317786).
        reloj = types.SimpleNamespace(sleep=mock.Mock(side_effect=self._Basta),
                                      monotonic=lambda: 0.0)
        with mock.patch.object(cli, "time", reloj), \
             contextlib.redirect_stdout(salida), self.assertRaises(self._Basta):
            cli.main([*argumentos, "--watch", "1", "--no-color"])
        # The whole second, or the first quarter where this machine has
        # something read between samples (a Radeon's power).
        reloj.sleep.assert_called_once()
        self.assertIn(reloj.sleep.call_args.args, ((1.0,), (cli.BETWEEN_S,)))
        return salida.getvalue()

    def test_con_sensors_solo_los_sensores(self):
        from silux import cli
        from silux.collector import Collector
        texto = self._una_vuelta("--sensors")
        foto = Collector().snapshot()
        volcado = cli.dump(foto, cli.Style(enabled=False))
        primera_del_volcado = volcado.strip().splitlines()[0]
        self.assertNotIn(primera_del_volcado, texto)
        # And what it does print: with nothing printed, the line above held.
        arbol = cli.sensors_text(foto, cli.Style(enabled=False))
        self.assertIn(arbol.strip().splitlines()[0], texto)

    def test_sin_sensors_el_volcado(self):
        from silux import cli
        from silux.collector import Collector
        texto = self._una_vuelta()
        foto = Collector().snapshot()
        primera = cli.dump(foto, cli.Style(enabled=False)).strip().splitlines()[0]
        self.assertIn(primera, texto)


class TestElArbolDeSensoresEnLaTerminal(unittest.TestCase):
    """`--sensors` decía «cat.temperature» y «Núcleo {n}» en la gráfica."""

    def test_sin_claves_ni_huecos_sin_rellenar(self):
        from silux import cli
        from silux.collector import Collector
        from tests.test_equipos import EQUIPOS, foto
        for f in (foto(EQUIPOS / "5800x3d")[0], Collector().snapshot()):
            texto = cli.sensors_text(f, cli.Style(enabled=False))
            self.assertNotIn("cat.", texto)
            self.assertNotIn("{", texto)

    def test_the_plain_dump_neither(self):
        """The plain dump's Sensors said «cat.temperature» too (a Ryzen 7
        5800X's report), and «Micro-Star International Co., Ltd. [MSI]» for
        who built the card."""
        from silux import cli
        from tests.test_equipos import EQUIPOS, shared_snapshot
        texto = cli.dump(shared_snapshot(EQUIPOS / "ryzen7-5800x"), cli.Style(enabled=False))
        self.assertNotIn("cat.", texto)
        self.assertNotIn("Co., Ltd.", texto)
        self.assertIn("MSI", texto)


if __name__ == "__main__":
    unittest.main()


class TestReportArguments(unittest.TestCase):
    """Mistakes in the report options are said, not silently ignored: an
    unknown section was dropped and `--report ''` printed the plain dump."""

    def run_cli(self, *args):
        import contextlib
        import io
        from silux import cli
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = cli.main(list(args))
            except SystemExit as exit_:
                code = exit_.code
        return code, out.getvalue(), err.getvalue()

    def test_an_empty_report_name_is_an_error(self):
        code, out, err = self.run_cli("--report", "", "--without-permissions")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("«-»", err)

    def test_an_unknown_section_is_an_error_that_lists_the_real_ones(self):
        code, out, err = self.run_cli("--report", "-", "--without-permissions",
                                      "--only", "cpu,made-up")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("made-up", err)
        self.assertIn("memory", err)

    def test_known_sections_still_work(self):
        # By their English names, one list for everything: «Placa base» is
        # the page's name in one language, not the section's.
        code, out, _err = self.run_cli("--report", "-", "--without-permissions",
                                       "--only", "cpu,board")
        self.assertEqual(code, 0)
        self.assertIn("## CPU", out)
        code, _out, _err = self.run_cli("--report", "-", "--without-permissions",
                                        "--only", "Placa base")
        self.assertEqual(code, 2)
        # A chosen part of the report is not for reproducing the machine.
        self.assertNotIn("silux-annex", out)

    def test_the_full_report_ends_with_this_machines_raw_data(self):
        from silux import annex
        from silux.collector import Collector
        code, out, _err = self.run_cli("--report", "-", "--without-permissions")
        self.assertEqual(code, 0)
        last = out.rsplit("\n## ", 1)[-1]
        # In the report's language, the one chosen in Settings.
        from silux import i18n, settings
        with i18n.speaking(settings.load().language):
            title = _("report.annex.title")
        self.assertTrue(last.startswith(title), last[:80])
        with tempfile.TemporaryDirectory() as tmp:
            annex.to_folder(annex.find(out), pathlib.Path(tmp) / "back")
            from silux import volcado
            photo = volcado.snapshot_of(pathlib.Path(tmp) / "back")
        self.assertEqual([t.brand for t in photo.cpu.types],
                         [t.brand for t in Collector().snapshot().cpu.types])

    def test_the_short_one_does_not(self):
        code, out, _err = self.run_cli("--report", "-", "--short", "--without-permissions")
        self.assertEqual(code, 0)
        self.assertNotIn("silux-annex", out)


class TestTheReportWithNothingInstalled(unittest.TestCase):
    """`--report` with only the standard library, as on a machine with no
    PySide6 nor the native module (someone trying a new architecture): it
    writes the short report, imports neither, and exits with 0. Run for
    real, in another Python with no site-packages, on a mounted dump."""

    def test_it_writes_the_short_one(self):
        import os
        import pathlib
        import subprocess
        import sys
        import tempfile

        from silux import volcado
        from tests.test_equipos import EQUIPOS

        root = pathlib.Path(__file__).resolve().parent.parent
        probe = ("import runpy, sys\n"
                 "sys.argv = ['silux.cli', '--report', sys.argv[1], '--without-permissions']\n"
                 "try:\n    runpy.run_module('silux.cli', run_name='__main__')\n"
                 "except SystemExit as end:\n    code = end.code\n"
                 "print('loaded:', [m for m in ('PySide6', 'silux_bench') if m in sys.modules])\n"
                 "print('exit:', code)\n")
        with volcado.mounted(EQUIPOS / "atom-n470"), tempfile.TemporaryDirectory() as home:
            out = pathlib.Path(home) / "informe.md"
            env = {**os.environ, **{name: home for name in (
                "XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME")}}
            done = subprocess.run([sys.executable, "-S", "-c", probe, str(out)], cwd=root,
                                  env=env, capture_output=True, text=True, timeout=300)
            self.assertIn("loaded: []", done.stdout, done.stderr)
            self.assertIn("exit: 0", done.stdout, done.stderr)
            self.assertIn("Atom", out.read_text(encoding="utf-8"))


class TestTheReportWithoutGraphicsLibraries(unittest.TestCase):
    """On a system without libGL (a server, a minimal container) the full
    report, built from the window's pages, died with a traceback. It writes
    the short one and says why."""

    def test_the_short_one_and_why(self):
        import contextlib
        import io
        import sys
        import tempfile
        from unittest import mock

        from silux import cli
        from silux.i18n import _

        errors = io.StringIO()
        with tempfile.TemporaryDirectory() as folder, \
             mock.patch.object(cli, "Collector", return_value=mock.MagicMock()), \
             mock.patch.object(cli.report, "build", return_value="informe corto\n"), \
             mock.patch.object(cli, "qt_can_start", return_value=True), \
             mock.patch.dict(sys.modules, {"PySide6.QtWidgets": None}), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
            cli.main(["--report", f"{folder}/informe.md", "--without-permissions"])
            written = open(f"{folder}/informe.md", encoding="utf-8").read()
        self.assertEqual(written, "informe corto\n")
        self.assertIn(_("cli.report.nolibs").split("(")[0], errors.getvalue())
