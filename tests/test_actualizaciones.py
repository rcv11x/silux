"""Buscar una versión nueva y sustituir el AppImage, sin salir a la red.

Todo pasa por un transporte falso: un diccionario de URL a respuestas. Si un
test pidiera algo que no está en él, falla en vez de ir a GitHub.
"""

import email.message
import errno
import hashlib
import http.client
import io
import json
import os
import pathlib
import socket
import ssl
import stat
import tempfile
import time
import unittest
import urllib.error
from unittest import mock

from silux import __version__, desktop, updates
from tests.architecture import appimage, as_x86
from tests.test_desktop import HAS_SVG, _EnCasaFalsa

V = f"{updates.DOWNLOAD_URL}/v0.5.0/"
ROOT = pathlib.Path(__file__).resolve().parent.parent


class Respuesta(io.BytesIO):
    """Lo que contesta el transporte: su contenido, y la dirección en que
    acabó después de las redirecciones."""

    def __init__(self, data: bytes = b"", landed: str = ""):
        super().__init__(data)
        self.landed = landed

    def geturl(self) -> str:
        return self.landed


def llega_a(url: str) -> Respuesta:
    """`/releases/latest`, redirigida a `url`."""
    return Respuesta(landed=url)


class Red:
    """El transporte falso: lo que hay, y lo que se pidió."""

    def __init__(self, respuestas: dict):
        self.respuestas = respuestas
        self.pedidas: list[str] = []

    def __call__(self, url, espera):
        self.pedidas.append(url)
        if url not in self.respuestas:
            raise AssertionError(f"el test no esperaba que se pidiera {url}")
        respuesta = self.respuestas[url]
        if isinstance(respuesta, BaseException):
            raise respuesta
        if callable(respuesta):
            return respuesta()
        if isinstance(respuesta, Respuesta):
            return respuesta
        return Respuesta(respuesta, url)


def http_error(url: str, status: int, headers: dict) -> urllib.error.HTTPError:
    message = email.message.Message()
    for name, value in headers.items():
        message[name] = value
    return urllib.error.HTTPError(url, status, "error", message, None)


# The headers of GitHub's answer once the 60 questions an hour are gone, as
# its API sends them (x-ratelimit-reset is the moment it opens, in seconds).
RATE_LIMITED = {"X-RateLimit-Limit": "60", "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": "1796504319", "X-RateLimit-Used": "60",
                "X-RateLimit-Resource": "core"}


class TestLasVersiones(unittest.TestCase):
    def test_tres_numeros_con_o_sin_v(self):
        self.assertEqual(updates.parse_version("v0.5.0"), (0, 5, 0))
        self.assertEqual(updates.parse_version("0.5.0"), (0, 5, 0))

    def test_lo_que_no_es_x_y_z_no_cuenta(self):
        for texto in ("v0.5.0-rc1", "0.5", "", "latest", "2026.12.6.1.1", "2026.12.6."):
            with self.subTest(texto=texto):
                self.assertIsNone(updates.parse_version(texto))

    def test_se_compara_como_numeros_y_no_como_texto(self):
        self.assertGreater(updates.release_for_tag("v0.10.0").order,
                           updates.release_for_tag("v0.9.1").order)

    def test_contra_la_version_completa(self):
        # Que la pantalla diga «0.4» no cambia nada: se compara 0.4.0.
        misma = updates.release_for_tag("v" + __version__)
        self.assertFalse(updates.is_newer(misma))
        self.assertTrue(updates.is_newer(updates.release_for_tag("v0.4.1"), "0.4.0"))
        self.assertFalse(updates.is_newer(updates.release_for_tag("v0.4.0"), "0.4.0"))
        self.assertFalse(updates.is_newer(None, "0.4.0"))

    def test_which_one_is_this_copy(self):
        release = updates.release_for_tag("v0.4.0")
        self.assertTrue(updates.is_current(release, "0.4.0"))
        self.assertFalse(updates.is_current(release, "0.4.0rc1"))
        self.assertFalse(updates.is_current(release, "0.4.1"))
        self.assertFalse(updates.is_current(None, "0.4.0"))

    def test_a_tag_says_where_its_files_are(self):
        release = updates.release_for_tag("2026.12.7")
        self.assertEqual(release.url, "https://github.com/rcv11x/silux/releases/tag/2026.12.7")
        base = "https://github.com/rcv11x/silux/releases/download/2026.12.7/"
        self.assertEqual(release.assets, {name: base + name for name in
                                          (updates.NORMAL, updates.COMPAT, updates.ARM,
                                           updates.SUMS)})


class TestLaVersionDePrueba(unittest.TestCase):
    """La 0.4-prueba1 es 0.4.0rc1 por debajo, y quien la instale tiene que
    recibir la 0.4.0 final con un clic."""

    def test_la_final_va_por_delante_de_su_prueba(self):
        final = updates.release_for_tag("v0.4.0")
        self.assertTrue(updates.is_newer(final, "0.4.0rc1"))
        self.assertTrue(updates.is_newer(final, "0.4.0rc2"))
        self.assertFalse(updates.is_newer(final, "0.4.0"))
        self.assertTrue(updates.is_newer(updates.release_for_tag("v0.4.1"), "0.4.0rc1"))
        self.assertFalse(updates.is_newer(updates.release_for_tag("v0.3.0"), "0.4.0rc1"))

    def test_la_version_que_corre_se_entiende(self):
        # Contra la versión de verdad del paquete: si un día cambia de forma,
        # esto falla en vez de dejar de avisar callado.
        mas_nueva = updates.Release(version=(9999, 12, 31), tag="9999.12.31", url="u")
        self.assertTrue(updates.is_newer(mas_nueva))

    def test_una_prueba_no_se_ofrece(self):
        self.assertIsNone(updates.release_for_tag("0.4.0rc1"))


@as_x86
class TestQueCopiaEs(unittest.TestCase):
    def test_el_compatible_baja_el_compatible(self):
        self.assertEqual(updates.asset_name("20261118.c01944d-compat"), updates.COMPAT)

    def test_el_normal_y_el_codigo_bajan_el_normal(self):
        self.assertEqual(updates.asset_name("20261118.c01944d"), updates.NORMAL)
        self.assertEqual(updates.asset_name(""), updates.NORMAL)

    def test_the_compatible_one_says_when_the_normal_would_run(self):
        from silux.ui import guarda

        compat, normal = "20261123.a5b145b-compat", "20261123.a5b145b"
        for has_v2, build, said in ((True, compat, True), (False, compat, False),
                                    (None, compat, False), (True, normal, False)):
            with self.subTest(has_v2=has_v2, build=build), \
                    mock.patch.object(guarda, "has_x86_64_v2", return_value=has_v2):
                self.assertIs(updates.normal_would_run(build), said)

    def test_desde_el_codigo_no_se_sustituye_nada(self):
        self.assertIsNone(updates.replaceable_path({}))

    def appimage(self, name="silux.AppImage", head=b"\x7fELF\x02\x01\x01\x00AI\x02") -> pathlib.Path:
        """A file with an AppImage's header, in a folder of its own."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = pathlib.Path(os.path.realpath(folder.name)) / name
        path.write_bytes(head + b"\x00" * 64)
        return path

    @staticmethod
    def env(appimage, mounted=ROOT) -> dict:
        """As the runtime and the AppRun leave it, with the code that runs
        (this repository's) in the folder `mounted`."""
        return {"APPIMAGE": str(appimage), "APPDIR": str(mounted), "SILUX_APPDIR": str(mounted)}

    def test_un_appimage_en_una_carpeta_propia_si(self):
        archivo = self.appimage()
        self.assertEqual(updates.replaceable_path(self.env(archivo)), archivo)

    @unittest.skipIf(os.geteuid() == 0, "root escribe en cualquier carpeta")
    def test_una_carpeta_que_no_se_puede_escribir_solo_avisa(self):
        archivo = self.appimage()
        os.chmod(archivo.parent, 0o555)
        self.addCleanup(os.chmod, archivo.parent, 0o755)
        self.assertIsNone(updates.replaceable_path(self.env(archivo)))
        # It is Silux's own all the same: what's said is the folder's reason.
        self.assertEqual(updates.own_appimage(self.env(archivo)), archivo)

    def test_through_a_link_it_is_the_file_itself(self):
        archivo = self.appimage()
        link = self.appimage("elsewhere").parent / "silux"
        link.symlink_to(archivo)
        self.assertEqual(updates.replaceable_path(self.env(link)), archivo)

    def test_another_program_s_appimage_is_never_replaced(self):
        """`$APPIMAGE` is inherited: from the terminal of an editor that is
        an AppImage, it is the editor's, and updating would have put Silux
        in its place."""
        editor = self.appimage("editor.AppImage")
        mounted = editor.parent / ".mount_editor"
        mounted.mkdir()
        inherited = {"APPIMAGE": str(editor), "APPDIR": str(mounted)}
        # From source, and from Silux's AppImage extracted: its AppRun says
        # its own folder.
        self.assertIsNone(updates.replaceable_path(inherited))
        self.assertIsNone(updates.replaceable_path({**inherited, "SILUX_APPDIR": str(ROOT)}))
        # From source, under a Silux AppImage.
        self.assertIsNone(updates.replaceable_path(self.env(editor, mounted)))

    def test_what_isnt_an_appimage_isnt_replaced(self):
        for head in (b"", b"x", b"#!/bin/sh\nexit 0\n", b"\x7fELF\x02\x01\x01\x00\x00\x00\x00"):
            with self.subTest(head=head):
                self.assertIsNone(updates.replaceable_path(self.env(self.appimage(head=head))))
        self.assertIsNone(updates.replaceable_path(self.env("/nowhere/silux.AppImage")))


class TestNotTheApi(unittest.TestCase):
    """Without an account, GitHub's API allows 60 questions an hour per
    address, and behind a carrier's NAT many people share one: the check
    failed for a tester for an hour at a time. The version comes from where
    github.com sends `/releases/latest`, which that limit doesn't cover."""

    def test_it_asks_where_the_latest_release_leads(self):
        red = Red({updates.LATEST_URL: llega_a(f"{updates.RELEASES_URL}/tag/2026.12.7")})
        found = updates.check(red)
        self.assertEqual(found, updates.release_for_tag("2026.12.7"))
        self.assertEqual(red.pedidas, ["https://github.com/rcv11x/silux/releases/latest"])

    def test_nothing_published_lands_on_the_list(self):
        red = Red({updates.LATEST_URL: llega_a(updates.RELEASES_URL)})
        self.assertIsNone(updates.check(red))

    def test_a_page_that_isnt_a_release_is_a_bad_reply(self):
        for landed in ("https://github.com/login", f"{updates.RELEASES_URL}/tag/latest",
                       f"{updates.RELEASES_URL}/tag/0.4.0rc1", ""):
            with self.subTest(landed=landed), self.assertRaises(updates.UpdateError) as raised:
                updates.check(Red({updates.LATEST_URL: llega_a(landed)}))
            self.assertEqual(raised.exception.code, "badreply")

    def test_no_api_url_anywhere_in_silux(self):
        for path in sorted((ROOT / "silux").rglob("*.py")):
            with self.subTest(path=path.name):
                self.assertNotIn("api.github.com", path.read_text(encoding="utf-8"))


class TestEachReasonOnItsOwn(unittest.TestCase):
    """Every failure said «no connection to GitHub, or it dropped», a limit
    reached as much as a missing network. Each now has its reason, from the
    exception and never from its text, and the limit says when it opens."""

    def _code(self, raised, url=updates.LATEST_URL):
        with self.assertRaises(updates.UpdateError) as error:
            updates.check(Red({url: raised}))
        return error.exception

    def test_the_network_and_the_names(self):
        cases = (
            (urllib.error.URLError(socket.gaierror(-2, "Name or service not known")), "dns"),
            (urllib.error.URLError(ConnectionRefusedError(errno.ECONNREFUSED, "refused")),
             "offline"),
            (urllib.error.URLError(OSError(errno.ENETUNREACH, "Network is unreachable")),
             "offline"),
            (urllib.error.URLError(TimeoutError("timed out")), "timeout"),
            (TimeoutError("timed out"), "timeout"),
            (ConnectionResetError(errno.ECONNRESET, "reset"), "cut"),
            (http.client.RemoteDisconnected("closed"), "cut"),
            (http.client.IncompleteRead(b"half"), "cut"),
            (urllib.error.URLError(ssl.SSLError(1, "wrong version number")), "tls"),
            (urllib.error.URLError("something else"), "connection"),
        )
        for raised, code in cases:
            with self.subTest(raised=type(raised).__name__, code=code):
                self.assertEqual(self._code(raised).code, code)

    def test_no_certificates_is_a_package(self):
        raised = urllib.error.URLError(ssl.SSLCertVerificationError(1, "unable to get issuer"))
        with mock.patch("os.path.isfile", return_value=False):
            self.assertEqual(self._code(raised).code, "nocerts")

    def test_the_limit_and_when_it_opens(self):
        error = self._code(http_error(updates.LATEST_URL, 403, RATE_LIMITED))
        self.assertEqual((error.code, error.status, error.reset_at), ("ratelimit", 403, 1796504319))
        self.assertIn("x-ratelimit-remaining=0", str(error))

    def test_a_limit_with_retry_after(self):
        before = time.time()
        error = self._code(http_error(updates.LATEST_URL, 429, {"Retry-After": "120"}))
        self.assertEqual(error.code, "ratelimit")
        self.assertGreaterEqual(error.reset_at, before + 120)

    def test_another_http_error_says_its_status(self):
        error = self._code(http_error(updates.LATEST_URL, 503, {}))
        self.assertEqual((error.code, error.status), ("http", 503))
        # A 403 that isn't the limit is an error, not the limit.
        self.assertEqual(self._code(http_error(updates.LATEST_URL, 403, {})).code, "http")

    def test_it_crosses_to_the_child_and_back(self):
        from silux import childrun

        def run(module, argument, timeout_s):
            failing = Red({updates.LATEST_URL: http_error(updates.LATEST_URL, 403, RATE_LIMITED)})
            opener = mock.Mock(open=lambda request, timeout: failing(request.full_url, timeout))
            with mock.patch.object(updates, "_opener", return_value=opener):
                answer = updates._answer(json.loads(argument))
            return childrun.Outcome(answer=json.loads(json.dumps(answer)))

        with mock.patch.object(childrun, "run", side_effect=run), \
                self.assertRaises(updates.UpdateError) as raised:
            updates.check_in_child()
        self.assertEqual((raised.exception.code, raised.exception.reset_at, raised.exception.status),
                         ("ratelimit", 1796504319, 403))

    def test_a_child_that_does_not_answer_is_not_the_network(self):
        from silux import childrun

        with mock.patch.object(childrun, "run", return_value=childrun.Outcome(answer=None)), \
                self.assertRaises(updates.UpdateError) as raised:
            updates.check_in_child()
        self.assertEqual(raised.exception.code, "nochild")


@as_x86
class TestLaRed(unittest.TestCase):
    def test_el_user_agent_no_lleva_nada_del_equipo(self):
        self.assertEqual(updates.user_agent(), f"silux/{__version__}")

    def test_la_cabecera_que_sale_es_esa(self):
        abiertas = []

        def abrir_falso(peticion, timeout):
            abiertas.append((peticion, timeout))
            return llega_a(updates.RELEASES_URL)

        falso = mock.Mock(open=abrir_falso)
        with mock.patch.object(updates, "_opener", return_value=falso):
            updates.check()
        peticion, espera = abiertas[0]
        self.assertEqual(peticion.full_url, updates.LATEST_URL)
        self.assertEqual(peticion.get_header("User-agent"), f"silux/{__version__}")
        self.assertEqual(set(peticion.headers), {"User-agent", "Accept"})
        self.assertEqual(espera, updates.TIMEOUT_S)

    def test_nada_que_no_sea_https(self):
        # Con el abridor de verdad tapado: si la guarda faltara, el test no
        # puede acabar saliendo a la red.
        with mock.patch.object(updates, "_opener", side_effect=AssertionError("salió")), \
                self.assertRaises(updates.UpdateError) as caso:
            updates.open_url("http://github.com/rcv11x/silux/releases/latest", 1)
        self.assertEqual(caso.exception.code, "insecure")

    def test_una_redireccion_a_http_se_corta(self):
        with self.assertRaises(updates.UpdateError) as caso:
            updates._https_only()().redirect_request(None, None, 302, "", {}, "http://ejemplo.org/x")
        self.assertEqual(caso.exception.code, "insecure")

    def test_y_se_dice_por_que_y_no_que_falta_red(self):
        """Con el GitHub falso de la prueba de punta a punta, una descarga
        redirigida a http:// salía «no hay conexión con GitHub»."""
        release = updates.Release((9, 0, 0), "v9.0.0", "u", {
            updates.NORMAL: "https://github.com/a", updates.SUMS: "https://github.com/s"})

        def abrir(url, espera):
            if url.endswith("/s"):
                return io.BytesIO(f"{'0' * 64}  {updates.NORMAL}\n".encode())
            return updates._https_only()().redirect_request(None, None, 302, "", {}, "http://x/a")

        with tempfile.TemporaryDirectory() as carpeta:
            destino = pathlib.Path(carpeta, updates.NORMAL)
            destino.write_bytes(b"viejo")
            with self.assertRaises(updates.UpdateError) as caso:
                updates.install(release, destino, updates.NORMAL, opener=abrir)
            self.assertEqual(caso.exception.code, "insecure")
            self.assertEqual(destino.read_bytes(), b"viejo")


@as_x86
class TestSustituir(unittest.TestCase):
    NUEVO = appimage("x86_64", b"el silux nuevo" * 1000)

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.carpeta = pathlib.Path(self._tmp.name)
        self.destino = self.carpeta / "Silux.AppImage"
        self.destino.write_bytes(b"el viejo")
        self.destino.chmod(0o755)
        self.release = updates.release_for_tag("v0.5.0")

    def _red(self, suma=None, contenido=None):
        suma = suma or hashlib.sha256(self.NUEVO).hexdigest()
        sumas = f"{suma}  {updates.NORMAL}\n{'0' * 64}  {updates.COMPAT}\n".encode()
        return Red({V + updates.SUMS: sumas, V + updates.NORMAL: contenido or self.NUEVO})

    def _sin_restos(self):
        self.assertEqual(sorted(p.name for p in self.carpeta.iterdir()), ["Silux.AppImage"])

    def test_queda_el_nuevo_ejecutable_y_en_la_misma_ruta(self):
        updates.install(self.release, self.destino, updates.NORMAL, self._red())
        self.assertEqual(self.destino.read_bytes(), self.NUEVO)
        self.assertTrue(self.destino.stat().st_mode & stat.S_IXUSR)
        self._sin_restos()

    def test_baja_el_de_su_tipo(self):
        red = self._red()
        updates.install(self.release, self.destino, updates.NORMAL, red)
        self.assertNotIn(V + updates.COMPAT, red.pedidas)

    def test_si_la_suma_no_coincide_no_se_toca(self):
        with self.assertRaises(updates.UpdateError) as caso:
            updates.install(self.release, self.destino, updates.NORMAL, self._red(suma="1" * 64))
        self.assertEqual(caso.exception.code, "badhash")
        self.assertEqual(self.destino.read_bytes(), b"el viejo")
        self._sin_restos()

    def test_sin_sumas_publicadas_no_se_baja_nada(self):
        red = Red({V + updates.SUMS: http_error(V + updates.SUMS, 404, {})})
        with self.assertRaises(updates.UpdateError) as caso:
            updates.install(self.release, self.destino, updates.NORMAL, red)
        self.assertEqual(caso.exception.code, "nosums")
        self.assertEqual(red.pedidas, [V + updates.SUMS])
        self.assertEqual(self.destino.read_bytes(), b"el viejo")

    def test_sin_el_appimage_publicado(self):
        red = self._red()
        red.respuestas[V + updates.NORMAL] = http_error(V + updates.NORMAL, 404, {})
        with self.assertRaises(updates.UpdateError) as caso:
            updates.install(self.release, self.destino, updates.NORMAL, red)
        self.assertEqual(caso.exception.code, "noasset")
        self.assertEqual(self.destino.read_bytes(), b"el viejo")
        self._sin_restos()

    def test_las_sumas_no_listan_ese_appimage(self):
        red = Red({V + updates.SUMS: f"{'0' * 64}  otro.AppImage\n".encode()})
        with self.assertRaises(updates.UpdateError) as caso:
            updates.install(self.release, self.destino, updates.NORMAL, red)
        self.assertEqual(caso.exception.code, "nosums")
        self.assertNotIn(V + updates.NORMAL, red.pedidas)

    def test_mas_grande_que_el_tope_se_corta(self):
        with mock.patch.object(updates, "MAX_APPIMAGE_BYTES", 1000):
            with self.assertRaises(updates.UpdateError) as caso:
                updates.install(self.release, self.destino, updates.NORMAL, self._red())
        self.assertEqual(caso.exception.code, "toolarge")
        self.assertEqual(self.destino.read_bytes(), b"el viejo")
        self._sin_restos()

    def test_un_corte_a_mitad_deja_el_viejo(self):
        class Cortada(io.BytesIO):
            def read(self, n=-1):
                if self.tell() > 100:
                    raise ConnectionResetError("cortada")
                return super().read(n if n < 200 else 200)

        red = self._red()
        red.respuestas[V + updates.NORMAL] = lambda: Cortada(self.NUEVO)
        with self.assertRaises(updates.UpdateError) as caso:
            updates.install(self.release, self.destino, updates.NORMAL, red)
        self.assertEqual(caso.exception.code, "cut")
        self.assertEqual(self.destino.read_bytes(), b"el viejo")
        self._sin_restos()

    def test_las_sumas_de_sha256sum(self):
        texto = f"{'a' * 64}  {updates.NORMAL}\n{'B' * 64} *{updates.COMPAT}\nbasura\n"
        self.assertEqual(updates.parse_sums(texto),
                         {updates.NORMAL: "a" * 64, updates.COMPAT: "b" * 64})


@as_x86
class TestInAChild(unittest.TestCase):
    """The window asks a child, and gets the same release, path or reason."""

    NEW = TestSustituir.NUEVO

    def _through_json(self, network):
        """The child's answer, given in this process but through the same
        JSON as the real one, and with `network` as its network."""
        from silux import childrun

        def run(module, argument, timeout_s):
            self.assertEqual(module, "silux.updates")
            opener = mock.Mock(open=lambda request, timeout: network(request.full_url, timeout))
            with mock.patch.object(updates, "_opener", return_value=opener):
                answer = updates._answer(json.loads(argument))
            return childrun.Outcome(answer=json.loads(json.dumps(answer)))

        return mock.patch.object(childrun, "run", side_effect=run)

    def test_the_release_it_finds(self):
        network = Red({updates.LATEST_URL: llega_a(f"{updates.RELEASES_URL}/tag/v0.5.0")})
        with self._through_json(network):
            self.assertEqual(updates.check_in_child(), updates.release_for_tag("v0.5.0"))

    def test_none_when_there_is_none(self):
        with self._through_json(Red({updates.LATEST_URL: llega_a(updates.RELEASES_URL)})):
            self.assertIsNone(updates.check_in_child())

    def test_it_installs_and_says_where(self):
        with tempfile.TemporaryDirectory() as folder:
            target = pathlib.Path(folder) / "Silux.AppImage"
            target.write_bytes(b"the old one")
            digest = hashlib.sha256(self.NEW).hexdigest()
            network = Red({V + updates.SUMS: f"{digest}  {updates.NORMAL}\n".encode(),
                           V + updates.NORMAL: self.NEW})
            with self._through_json(network):
                installed = updates.install_in_child(updates.release_for_tag("v0.5.0"),
                                                     target, updates.NORMAL)
            self.assertEqual(installed, target)
            self.assertEqual(target.read_bytes(), self.NEW)

    def test_the_reason_comes_back(self):
        with tempfile.TemporaryDirectory() as folder:
            network = Red({V + updates.SUMS: f"{'0' * 64}  {updates.NORMAL}\n".encode(),
                           V + updates.NORMAL: self.NEW})
            with self._through_json(network), self.assertRaises(updates.UpdateError) as raised:
                updates.install_in_child(updates.release_for_tag("v0.5.0"),
                                         pathlib.Path(folder) / "Silux.AppImage",
                                         updates.NORMAL)
        self.assertEqual(raised.exception.code, "badhash")

    def test_a_real_child_offline_says_offline(self):
        # The suite's children go through a proxy where nothing listens.
        with self.assertRaises(updates.UpdateError) as raised:
            updates.check_in_child()
        self.assertEqual(raised.exception.code, "offline")


class TestElCiPublicaLasSumas(unittest.TestCase):
    """Sin `SHA256SUMS` en la release, el programa no se actualiza. La
    release se hace a mano con el artefacto del CI, así que el artefacto
    tiene que llevarlo, con los dos AppImage y con los nombres que se
    buscan."""

    def setUp(self):
        self.flujo = (ROOT / ".github" / "workflows" / "appimage.yml").read_text()

    def test_las_sumas_cubren_los_dos_appimage(self):
        # The line that writes the sums: the CI uses `sha256sum` elsewhere
        # too, to compare the native module inside the two packages and to
        # check the sums where the artifact is handed out.
        orden = [linea for linea in self.flujo.splitlines()
                 if "sha256sum" in linea and f"> {updates.SUMS}" in linea
                 and not linea.lstrip().startswith("#")]
        self.assertEqual(len(orden), 1, orden)
        self.assertIn(updates.NORMAL, orden[0])
        self.assertIn(updates.COMPAT, orden[0])
        self.assertTrue(orden[0].rstrip().endswith("> " + updates.SUMS), orden[0])

    def test_van_en_el_artefacto(self):
        # The last upload: the one a release is made from, once the tests
        # and the build passed. The build's own is only for it.
        artefacto = self.flujo[self.flujo.rindex("actions/upload-artifact"):]
        artefacto = artefacto.split("\n      - ", 1)[0]
        self.assertIn("name: appimages", artefacto)
        self.assertIn(f"dist/{updates.SUMS}", artefacto)
        for nombre in (updates.NORMAL, updates.COMPAT):
            self.assertIn(f"dist/{nombre}", artefacto)


@unittest.skipUnless(HAS_SVG, "hace falta el complemento qsvg de Qt")
@as_x86
class TestElAccesoDirecto(_EnCasaFalsa):
    """La entrada de menú apunta a `$APPIMAGE`; el nuevo ocupa esa ruta."""

    def test_sigue_al_dia_despues_de_sustituir(self):
        destino = self.casa / "Aplicaciones" / "Silux x86_64.AppImage"
        destino.parent.mkdir()
        destino.write_bytes(b"el viejo")
        destino.chmod(0o755)
        lanzador = desktop.current_launcher({"APPIMAGE": str(destino)})
        desktop.set_shortcuts(True, True, lanzador)
        entrada = desktop.desktop_path().read_text()
        acceso = desktop.shortcut_path().read_text()
        self.assertEqual(desktop.status(lanzador).state, "current")

        nuevo = appimage("x86_64", b"el nuevo" * 100)
        red = Red({V + updates.SUMS: f"{hashlib.sha256(nuevo).hexdigest()}  "
                                     f"{updates.NORMAL}\n".encode(),
                   V + updates.NORMAL: nuevo})
        updates.install(updates.release_for_tag("v0.5.0"), destino, updates.NORMAL, red)

        self.assertEqual(destino.read_bytes(), nuevo)
        self.assertTrue(os.access(destino, os.X_OK))
        self.assertEqual(desktop.desktop_path().read_text(), entrada)
        # The one on the desktop too: the new AppImage took the same path.
        self.assertEqual(desktop.shortcut_path().read_text(), acceso)
        self.assertEqual(desktop.status(lanzador).state, "current")


class TestLaConexionSegura(unittest.TestCase):
    """Lo que hace falta para hablar con GitHub por HTTPS, de verdad.

    Probado de punta a punta con el AppImage del CI y un GitHub falso
    (mitmproxy): el Python de dentro no traía `_ssl`, ninguna URL `https://`
    se podía abrir y la ventana decía «no hay conexión con GitHub». Y el
    OpenSSL de dentro busca los certificados en un solo sitio, que no todas
    las familias usan.
    """

    def setUp(self):
        # Back as it was: the suite's offline opener (tests/__init__.py).
        self.addCleanup(setattr, updates, "_opener_built", updates._opener_built)
        updates._opener_built = None

    def test_sin_ssl_se_dice_que_falta_tls_y_no_que_falta_red(self):
        import sys
        with mock.patch.dict(sys.modules, {"ssl": None}):
            with self.assertRaises(updates.UpdateError) as error:
                updates.open_url(updates.LATEST_URL, 1.0)
        self.assertEqual(error.exception.code, "notls")

    def test_se_fia_de_los_certificados_del_sistema(self):
        sistema = next((r for r in updates.CA_BUNDLES if os.path.isfile(r)), None)
        if sistema is None:
            self.skipTest("este equipo no tiene almacén de certificados en un sitio conocido")
        vacio = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        with mock.patch.object(ssl, "create_default_context", return_value=vacio):
            abridor = updates._opener()
        manejador = next(h for h in abridor.handlers
                         if isinstance(h, __import__("urllib.request").request.HTTPSHandler))
        self.assertIs(manejador._context, vacio)
        self.assertGreater(vacio.cert_store_stats()["x509_ca"], 0)


if __name__ == "__main__":
    unittest.main()
