"""Lo que se le pasa a pkexec, que es lo que corre como root.

`pkexec` no valida los argumentos del programa que ejecuta, y lo dice su
propio manual: «if an action is used for which the user can retain
authorization… this could be a security hole». Aquí eso se traduce en una
regla que no admite excepciones: **en una orden de pkexec no puede aparecer
ninguna ruta que el usuario pueda reescribir.**

Si aparece, cualquier proceso del propio usuario —un navegador comprometido,
un paquete de pip con sorpresa— puede sustituir ese archivo entre que el
programa lo escribe y que root lo abre, y conseguir ejecución como root. En
el instalador la ventana era el diálogo de la contraseña entero, segundos, y
lo que se ganaba no era ejecutar una vez: era dejar instalado un binario de
root con su acción de polkit apuntándole.

El test que importa es `test_ninguna_orden_lleva_una_ruta_escribible`. Está
escrito para fallar si alguien vuelve a meter una copia en una carpeta del
usuario, que es como se llegó aquí tres veces seguidas.
"""

import os
import pathlib
import subprocess
import sys
import unittest
from unittest import mock

from silux.privileged import client
from silux.privileged.client import PrivilegedClient
from tests import qt

RAIZ = pathlib.Path(__file__).resolve().parent.parent


def _ancestros(camino: pathlib.Path):
    """El propio camino, si existe, y todas las carpetas de encima que existan."""
    if camino.exists():
        yield camino
    for padre in camino.parents:
        if padre.exists():
            yield padre


def por_que_es_sustituible(ruta: str) -> str:
    """Por qué un usuario que no sea root podría cambiar lo que hay ahí, o "".

    A propósito no usa `client.writable_by_user`: comprobar el código
    con su propia función deja pasar el día que la función se equivoque. Y va
    por propietario y modo en vez de por `os.access`, para que siga midiendo
    algo cuando la suite la ejecuta root, que es como corre el CI.
    """
    camino = pathlib.Path(ruta).resolve()
    for parte in _ancestros(camino):
        info = parte.stat()
        que = "el archivo" if parte == camino else f"la carpeta {parte}"
        if info.st_uid != 0:
            return f"{que} es de uid {info.st_uid} y no de root"
        if info.st_mode & 0o022:
            return f"{que} la puede escribir su grupo o cualquiera ({info.st_mode & 0o777:o})"
    return ""


def rutas_de(orden: list[str]) -> list[str]:
    """Los elementos de una orden que son rutas de verdad.

    El resto son banderas y, desde que el guion viaja por `argv`, también su
    fuente entera. Nada de eso es una ruta y nada de eso lo puede cambiar
    nadie después del `exec()`.
    """
    rutas = []
    for pieza in orden:
        # pkexec where it is not installed (a CI runner): nothing to check.
        if pieza in client.PKEXEC_PATHS and not os.path.exists(pieza):
            continue
        if not pieza.startswith("/") or "\n" in pieza:
            continue
        rutas.append(pieza)
    return rutas


class ComprobadorDeOrdenes(unittest.TestCase):
    """Base para los tests que examinan una orden de pkexec."""

    def comprobar(self, orden: list[str], contexto: str = "") -> None:
        # By its absolute path: by name it is looked up in the user's PATH.
        self.assertIn(orden[0], client.PKEXEC_PATHS, f"{contexto}: no empieza por pkexec")
        rutas = rutas_de(orden)
        self.assertTrue(rutas, f"{contexto}: no se ha reconocido ninguna ruta, "
                               "así que este test no está comprobando nada")
        for ruta in rutas:
            with self.subTest(contexto=contexto, ruta=ruta):
                motivo = por_que_es_sustituible(ruta)
                self.assertEqual(
                    motivo, "",
                    f"{contexto}: pkexec ejecutaría «{ruta}» y {motivo}. "
                    "Lo que corre como root no puede salir de una ruta que el "
                    "usuario pueda cambiar; si hace falta un guion suelto, va "
                    "por argv con `client.inline_command`.")


# Where a pkexec command is built (client.py, the only place) and who asks
# for one with code. A test compares this with what it finds reading the
# code, so a new caller cannot go unchecked.
CONSTRUCTORES = (
    ("silux/privileged/client.py", "PrivilegedClient._command"),
    ("silux/privileged/client.py", "pkexec_inline"),
    ("silux/ui/app.py", "MainWindow._orden_de_instalacion"),
    ("silux/ui/app.py", "MainWindow._orden_de_desinstalacion"),
)


def ordenes_de_pkexec() -> dict[str, list[str]]:
    """Las tres, construidas de verdad, para poder examinarlas."""
    from silux.ui.app import MainWindow

    with mock.patch.object(PrivilegedClient, "installed", return_value=False):
        del_ayudante = PrivilegedClient()._command()
    return {
        "el ayudante": del_ayudante,
        "el instalador": MainWindow._orden_de_instalacion()[0],
        "el desinstalador": MainWindow._orden_de_desinstalacion(),
    }


class TestNingunaRutaEscribible(ComprobadorDeOrdenes):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls.app = qt.app()

    def test_ninguna_orden_lleva_una_ruta_escribible(self):
        """El test que sostiene los tres arreglos.

        Falla si alguien vuelve a dejar un guion en una carpeta del usuario y
        se la pasa a pkexec, que es como se llegó aquí tres veces. Comprobado
        contra las órdenes de antes: las caza.
        """
        for quien, orden in ordenes_de_pkexec().items():
            self.comprobar(orden, quien)

    def test_no_hay_mas_sitios_que_construyan_una_orden(self):
        """Uno nuevo sin cubrir sería el cuarto agujero igual que los tres.

        Se descubren leyendo el código y no de una lista escrita a mano: con la
        lista, el sitio que nadie apunta se queda sin comprobar y el test sigue
        en verde, que es exactamente lo que pasó con las traducciones.
        """
        import ast

        encontrados = set()
        for archivo in sorted((RAIZ / "silux").rglob("*.py")):
            arbol = ast.parse(archivo.read_text(encoding="utf-8"))
            for padre in ast.walk(arbol):
                if not isinstance(padre, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for nodo in ast.walk(padre):
                    primero = nodo.elts[0] if isinstance(nodo, ast.List) and nodo.elts else None
                    llamada = getattr(primero, "func", None)
                    pide = (isinstance(nodo, ast.Call) and getattr(
                        nodo.func, "attr", getattr(nodo.func, "id", None)) == "pkexec_inline")
                    if (pide or isinstance(primero, ast.Constant) and primero.value == "pkexec"
                            or getattr(llamada, "id", getattr(llamada, "attr", None))
                            == "pkexec_path"):
                        encontrados.add(
                            (str(archivo.relative_to(RAIZ)), padre.name))

        esperados = {(ruta, nombre.split(".")[-1]) for ruta, nombre in CONSTRUCTORES}
        self.assertEqual(
            encontrados, esperados,
            "hay un sitio que construye una orden de pkexec y no está en "
            "CONSTRUCTORES, así que nadie comprueba que no lleve una ruta "
            "escribible. Añádelo ahí y a `ordenes_de_pkexec`.")

    def test_tampoco_con_el_ayudante_instalado(self):
        # `up_to_date` también, porque ahora el instalado solo se usa si es
        # exactamente el de este programa; en la máquina donde se ejecutan los
        # tests puede haber uno de otra fecha.
        # The system's path, not the box's the suite looks in.
        from tests import SYSTEM_HELPER

        with mock.patch.object(client, "INSTALLED_HELPER", SYSTEM_HELPER), \
             mock.patch.object(PrivilegedClient, "installed", return_value=True), \
             mock.patch.object(PrivilegedClient, "up_to_date", return_value=True):
            orden = PrivilegedClient()._command()
        self.assertEqual(orden, [client.pkexec_path(), str(SYSTEM_HELPER)])
        self.comprobar(orden, "cliente instalado")

    def test_no_se_escribe_nada_en_la_cache(self):
        """La copia era el agujero; que no vuelva por descuido."""
        import tempfile

        with tempfile.TemporaryDirectory() as carpeta:
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": carpeta}), \
                 mock.patch.object(PrivilegedClient, "installed", return_value=False), \
                 mock.patch.object(PrivilegedClient, "empaquetado", return_value=True):
                PrivilegedClient()._command()
            dejado = list(pathlib.Path(carpeta).rglob("*"))
        self.assertEqual(dejado, [], f"dejó archivos en la caché: {dejado}")


class TestElAyudanteViajaPorArgv(unittest.TestCase):
    def test_la_fuente_es_la_del_ayudante_sin_tocar(self):
        with mock.patch.object(PrivilegedClient, "installed", return_value=False):
            orden = PrivilegedClient()._command()
        self.assertIn(client.HELPER.read_text(encoding="utf-8"), orden)

    def test_cabe_en_un_argumento(self):
        """El kernel corta en MAX_ARG_STRLEN, 32 páginas. Hoy va al 16 %, pero
        el ayudante crece y quedarse sin sitio sería un fallo raro de leer:
        `pkexec` devolvería E2BIG sin decir de qué argumento habla."""
        import mmap

        fuente = client.HELPER.read_text(encoding="utf-8")
        self.assertLess(len(fuente.encode()), 32 * mmap.PAGESIZE)

    def test_arranca_de_verdad_y_contesta(self):
        """Sin pkexec delante: lo que se prueba es que el ayudante funciona
        ejecutado así, no que polkit autorice."""
        import json

        with mock.patch.object(PrivilegedClient, "installed", return_value=False):
            orden = PrivilegedClient()._command()[1:]
        hecho = subprocess.run(orden, input='{"action": "ping"}\n',
                               capture_output=True, text=True, timeout=60)
        respuesta = json.loads(hecho.stdout.splitlines()[0])
        # Lo que se comprueba es que despachó: compiló, arrancó y contestó al
        # protocolo. Qué contesta depende del euid de quien ejecute la suite
        # —el contenedor del CI va como root— y eso no es lo que se mide aquí.
        self.assertIn("ok", respuesta)
        if os.geteuid() == 0:
            self.assertTrue(respuesta["ok"])
        else:
            self.assertEqual(respuesta.get("error"), "not_root")


class TestElTracebackSigueDiciendoDeDondeEs(unittest.TestCase):
    """Sin esto el arreglo se pagaría en el flujo de reportar fallos.

    `python3 -c` compila con el nombre «<string>», así que un fallo del
    ayudante llegaría sin archivo y —según la versión de Python del sistema—
    sin el texto de la línea. Es lo primero que se mira en un informe.
    """

    FUENTE = ('def leer(cual):\n'
              '    tabla = {"a": 1}\n'
              '    return tabla[cual]\n'
              '\n'
              '\n'
              'if __name__ == "__main__":\n'
              '    leer("no_existe")\n')

    def _traceback(self) -> str:
        hecho = subprocess.run(
            [sys.executable, "-c", client.BOOTSTRAP, "silux-helper.py", self.FUENTE],
            capture_output=True, text=True, timeout=60)
        return hecho.stderr

    def test_dice_el_nombre_del_archivo(self):
        self.assertIn('File "silux-helper.py"', self._traceback())

    def test_dice_la_linea_y_su_texto(self):
        salida = self._traceback()
        self.assertIn("line 3", salida)
        self.assertIn("return tabla[cual]", salida,
                      "sin cebar linecache el traceback se queda sin el código")

    def test_no_dice_string(self):
        # El marco del propio arranque sí sale como «<string>» y está bien que
        # salga: dice que el guion se lanzó en línea. Lo que no puede pasar es
        # que los marcos del guion salgan así.
        for linea in self._traceback().splitlines():
            if "line" in linea and "leer" in linea:
                self.assertNotIn("<string>", linea)


class TestElAyudanteInstaladoNecesitaSuPolitica(unittest.TestCase):
    """Las dos mitades o ninguna.

    El binario sin la política se ejecuta igual, pero por la acción genérica
    de pkexec, que enseña la orden y no qué se lee: el motivo de instalarlo. Mirando solo el binario, el botón de permisos
    permanentes se escondía diciendo que ya estaba hecho.
    """

    def test_sin_la_politica_no_cuenta_como_instalado(self):
        import tempfile

        with tempfile.TemporaryDirectory() as carpeta:
            binario = pathlib.Path(carpeta) / "silux-helper"
            binario.write_text("#!/bin/true\n", encoding="utf-8")
            binario.chmod(0o755)
            politica = pathlib.Path(carpeta) / "org.silux.helper.policy"

            with mock.patch.object(client, "INSTALLED_HELPER", binario), \
                 mock.patch.object(client, "INSTALLED_POLICY", politica):
                self.assertFalse(PrivilegedClient.installed(),
                                 "sin política no está instalado del todo")
                politica.write_text("<policyconfig/>\n", encoding="utf-8")
                self.assertTrue(PrivilegedClient.installed())

    def test_las_dos_rutas_son_las_que_escribe_el_instalador(self):
        """Una en el cliente y otra en el instalador: si se separan, el cliente
        buscaría en un sitio donde nadie pone nada."""
        from silux.privileged import instalar
        from tests import SYSTEM_HELPER, SYSTEM_POLICY

        self.assertEqual(SYSTEM_HELPER, instalar.TARGET)
        self.assertEqual(SYSTEM_POLICY, instalar.POLICY)


class TestLaOrdenDeInstalar(ComprobadorDeOrdenes):
    """El botón de permisos permanentes, que era el peor de los tres.

    Copiaba el instalador y el ayudante a ~/.cache y le pasaba las dos rutas a
    pkexec. La ventana no era una carrera de microsegundos: iba desde la copia
    hasta que root abría los archivos, con el diálogo de la contraseña en
    medio. Y no se ganaba ejecutar una vez, se ganaba dejar instalado un
    binario de root con su acción de polkit apuntándole.
    """

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls.app = qt.app()

    def _orden(self):
        from silux.ui.app import MainWindow

        return MainWindow._orden_de_instalacion()

    def test_ninguna_ruta_escribible(self):
        orden, _entrada = self._orden()
        self.comprobar(orden, "instalador")

    def test_el_instalador_va_por_argv_y_el_ayudante_por_la_tuberia(self):
        from silux.privileged import instalar

        fuente = pathlib.Path(instalar.__file__).read_text(encoding="utf-8")
        orden, entrada = self._orden()
        self.assertIn(fuente, orden,
                      "el instalador tiene que viajar por argv")
        self.assertEqual(entrada, client.HELPER.read_text(encoding="utf-8"),
                         "el ayudante tiene que ir por stdin, no por una ruta")
        self.assertIn("--from-stdin", orden)

    def test_no_se_escribe_nada_en_la_cache(self):
        import tempfile

        with tempfile.TemporaryDirectory() as carpeta:
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": carpeta}):
                self._orden()
            self.assertEqual(list(pathlib.Path(carpeta).rglob("*")), [])


class TestElInstaladorNoAceptaUnaRuta(unittest.TestCase):
    """Que no vuelva la bandera que hacía falta quitar.

    `--from RUTA` solo tenía un usuario —la interfaz desde el AppImage— y era
    justo el vulnerable. Aceptar una ruta es aceptar que otro proceso decida
    qué se instala como root, así que la bandera no existe.
    """

    def test_ya_no_hay_bandera_que_reciba_una_ruta(self):
        from silux.privileged import instalar

        fuente = pathlib.Path(instalar.__file__).read_text(encoding="utf-8")
        self.assertNotIn('"--from"', fuente)
        self.assertNotIn("dest=\"origen\"", fuente)
        self.assertIn('"--from-stdin"', fuente)

    def test_instala_lo_que_llega_por_stdin(self):
        import io
        import tempfile

        from silux.privileged import instalar

        cuerpo = "#!/usr/bin/env python3\nprint('el ayudante')\n"
        with tempfile.TemporaryDirectory() as tmp:
            raiz = pathlib.Path(tmp)
            destino = raiz / "libexec" / "silux" / "silux-helper"
            politica = raiz / "acciones" / "org.silux.helper.policy"
            politica.parent.mkdir(parents=True)
            with mock.patch.object(instalar, "TARGET", destino), \
                 mock.patch.object(instalar, "POLICY", politica), \
                 mock.patch.object(instalar.os, "geteuid", lambda: 0), \
                 mock.patch.object(instalar.os, "chown", lambda *a, **k: None), \
                 mock.patch.object(instalar.os, "fchown", lambda *a, **k: None), \
                 mock.patch.object(instalar, "OWNER", os.getuid()), \
                 mock.patch.object(sys, "stdin", io.StringIO(cuerpo)), \
                 mock.patch.object(sys, "stdout", io.StringIO()):
                self.assertEqual(instalar.main(["--from-stdin"]), 0)

            self.assertIn("print('el ayudante')",
                          destino.read_text(encoding="utf-8"))
            self.assertEqual(destino.stat().st_mode & 0o777, 0o755)
            # La acción clava la ruta del binario: es lo que impide que la
            # autorización recordada valga para ejecutar otra cosa.
            self.assertIn(str(destino), politica.read_text(encoding="utf-8"))

    def test_sin_nada_por_stdin_no_instala_un_ayudante_vacio(self):
        import io

        from silux.privileged import instalar

        with mock.patch.object(instalar.os, "geteuid", lambda: 0), \
             mock.patch.object(sys, "stdin", io.StringIO("   \n")):
            with self.assertRaises(SystemExit):
                instalar.main(["--from-stdin"])


class TestSeRecogeLoQueDejaronLasVersionesViejas(unittest.TestCase):
    """Los guiones que se copiaban a ~/.cache/silux ya no los ejecuta nadie,
    pero eran la superficie del agujero y no hay motivo para dejarlos ahí."""

    def test_se_borran_los_tres_y_la_carpeta_si_queda_vacia(self):
        import tempfile

        with tempfile.TemporaryDirectory() as base:
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": base}):
                carpeta = client._cache_dir()
                carpeta.mkdir(parents=True)
                for nombre in client.OLD_COPIES:
                    (carpeta / nombre).write_text("# de antes\n", encoding="utf-8")
                client.clean_old_copies()
                self.assertFalse(carpeta.exists())

    def test_no_se_lleva_por_delante_lo_que_no_es_suyo(self):
        import tempfile

        with tempfile.TemporaryDirectory() as base:
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": base}):
                carpeta = client._cache_dir()
                carpeta.mkdir(parents=True)
                ajeno = carpeta / "algo-de-otro.json"
                ajeno.write_text("{}", encoding="utf-8")
                (carpeta / "helper.py").write_text("# de antes\n", encoding="utf-8")
                client.clean_old_copies()
                self.assertTrue(ajeno.is_file())
                self.assertFalse((carpeta / "helper.py").exists())

    def test_sin_carpeta_no_se_queja(self):
        import tempfile

        with tempfile.TemporaryDirectory() as base:
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": base}):
                client.clean_old_copies()      # no debe lanzar nada



class TestThePythonRootRuns(unittest.TestCase):
    """Every command that runs a script as root runs it with `-I -S`: with
    `-I` alone, the .pth files of the system's site-packages still run at
    start. And with a Python only root can change, as the installed helper's
    shebang (`instalar._only_root_changes`)."""

    def test_every_inline_command_without_site(self):
        command = client.inline_command("/usr/bin/python3", "x.py", "pass")
        flags = command[1:command.index("-c")]
        self.assertEqual(flags, ["-I", "-S"])

    def test_the_commands_built_for_real(self):
        qt.app()
        for who, command in ordenes_de_pkexec().items():
            if "-c" in command:
                with self.subTest(who=who):
                    self.assertIn("-S", command[:command.index("-c")])

    def test_a_python_others_can_change_is_skipped(self):
        import tempfile

        from silux.privileged import instalar
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            pythons = []
            for folder, mode in (("open", 0o777), ("closed", 0o755)):
                place = root / folder
                place.mkdir()
                program = place / "python3"
                program.write_text("#!/bin/sh\n")
                program.chmod(0o755)
                place.chmod(mode)
                pythons.append(str(program))
            with mock.patch.object(client, "SYSTEM_PYTHON", tuple(pythons)), \
                    mock.patch.object(instalar, "OWNER", os.getuid()):
                self.assertEqual(client.interpreter(), pythons[1])

if __name__ == "__main__":
    unittest.main()
