"""`tools/comprobar_privacidad.py`: lo que caza y lo que deja pasar.

Los valores son inventados. Los de documentación (192.0.2.x, 2001:db8::,
00:00:5e:00:53:xx) tienen que pasar; los demás están escogidos para que no
sean de ninguna máquina, que es justo lo que el comprobador vigila.

La auditoría del 19 de noviembre de 2026 encontró lo que el de antes no veía:
media IPv6 de enlace de un equipo real dentro de un test, porque solo buscaba IPv4
privadas y las direcciones físicas completas; y que lanzado desde otra carpeta
daba su visto bueno sin haber mirado nada (F-M30).
"""

import importlib.util
import ipaddress
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from silux import privacidad

RAIZ = pathlib.Path(__file__).resolve().parent.parent
RUTA = RAIZ / "tools" / "comprobar_privacidad.py"


def _comprobador():
    spec = importlib.util.spec_from_file_location("comprobar_privacidad", RUTA)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


# Los contraejemplos van por trozos: escritos enteros, el propio comprobador
# los encontraría en este archivo, y abrirle una excepción sería abrirle un
# hueco.
ENLACE = "fe80::" + "1a2b:3c4d:5e6f:7081"
ENLACE_HEXA = "fe80" + "000000000000" + "1a2b3c4d00000001"
GLOBAL = "2a01:4f8:" + "1c1c:abcd:1234:5678:9abc:def0"
MEDIA = "fe80::" + "1a2b:3c4d:0:1"
MAC = ":".join(("1c", "2b", "3a", "49", "58", "67"))
PRIVADA = "192.168." + "7.1"
PEM = "-----BEGIN OPENSSH " + "PRIVATE KEY-----"
CORREO = "alguien" + "@" + "correo-de-verdad.es"
FIRST_NAME = "Al" + "ex"


def _que(texto: str) -> list[str]:
    return [q for _n, q in _comprobador()._en_el_texto(texto)]


class TestLoQueNoEsDeDocumentacion(unittest.TestCase):

    def test_ipv6_de_enlace_con_identificador(self):
        self.assertTrue(_que(f"inet6 {ENLACE}/64"))
        self.assertTrue(_que(f"{ENLACE_HEXA} 02 40 20 80 enp1s0"))

    def test_ipv6_global_que_no_es_de_documentacion(self):
        self.assertTrue(_que(GLOBAL))

    def test_a_usb_device_s_name_is_no_address(self):
        """A hub inside a hub inside a hub: sysfs names the device by bus 3
        and ports 10, 2, 1 and 4, which reads like an address (a dump of
        18 December 2026 had it)."""
        ports = "10.2." + "1.4"
        usb = "3-" + ports
        self.assertEqual(_que(f'"/sys/devices/pci0000:80/0000:80:14.0/usb3/{usb}/power",'), [])
        self.assertEqual(_que(f"link {usb}:1.0 -> ../../{usb}/{usb}:1.0"), [])
        self.assertEqual(_que(f"1-1.{ports}/ep_00"), [])
        # An address after a dash that isn't a device's name still is one.
        self.assertTrue(_que(f"vlan5-{ports}"))
        self.assertTrue(_que(f"ip {ports}"))

    def test_what_no_usb_port_can_be_is_still_an_address(self):
        """A USB port goes from 1 to 31 (USB_MAXCHILDREN): a 0, a 192 or a
        172 is no port, and «N-» before it doesn't make it one; nor does a
        line that ends in «N-» hide the next one's address."""
        self.assertTrue(_que("peer 2-" + "10.0." + "0.5"))
        self.assertTrue(_que('"7-' + "192.168." + '1.20"'))
        self.assertTrue(_que("/srv/1-" + "172.16." + "4.9/x"))
        self.assertTrue(_que("foo 3-\n" + "10.2." + "1.4"))
        self.assertTrue(_que("3-" + "10.2." + "1.40/power"))

    def test_la_mitad_de_un_identificador_tambien(self):
        """El caso real: dos grupos del identificador y el resto a ceros."""
        self.assertTrue(_que(MEDIA))

    def test_pasan_las_de_ejemplo(self):
        self.assertEqual(_que("2001:db8::11 2001:db8:1::7 fe80::1 ::1 "
                              "fe800000000000000000000000000001 "
                              "20010db8000000000000000000000011"), [])

    def test_a_kernel_build_host_is_no_address(self):
        # Fedora's builder container, in /proc/version: 3ddd… falls in
        # 2000::/3 and read as a global IPv6 with an identifier.
        version = ("Linux version 7.3.5-300.fc45.x86_64 "
                   "(mockbuild@3ddd4a9e31a9496ca8c0dbd9bc4d67ce) (gcc (GCC) 16.2.1)")
        self.assertEqual(_que(version), [])
        # The same characters anywhere else still count (split here so this
        # file itself doesn't hold them whole).
        self.assertTrue(_que("3ddd4a9e31a9496c" + "a8c0dbd9bc4d67ce 02 40 20 80 enp1s0"))

    def test_las_horas_no_son_ipv6(self):
        self.assertEqual(_que("encendido a las 20:34:09, host 2:0:0:0"), [])

    def test_direccion_fisica(self):
        self.assertTrue(_que(f"link/ether {MAC}"))
        self.assertEqual(_que("00:00:5e:00:53:af ff:ff:ff:ff:ff:ff 00:00:00:00:00:00"), [])

    def test_ipv4_privada(self):
        self.assertTrue(_que(f"puerta {PRIVADA}"))
        self.assertEqual(_que("puerta 192.0.2.1 y 198.51.100.23"), [])

    def test_claves_y_correos(self):
        clave = "PrivateKey = " + "A" * 42 + "E="
        self.assertIn("una clave de WireGuard", _que(clave))
        self.assertIn("una clave privada", _que(PEM))
        self.assertIn("un correo", _que(f"escribe a {CORREO}"))
        self.assertEqual(_que("Co-Authored-By: Claude <noreply@anthropic.com>"), [])

    def test_no_imprime_el_dato(self):
        """Va al registro del CI, que es público."""
        hallazgos = _comprobador()._en_el_texto(f"uno\ndos {MAC}\n")
        self.assertEqual(hallazgos, [(2, "una dirección física")])
        self.assertNotIn(MAC, repr(hallazgos))


class TestLoDeEstaMaquina(unittest.TestCase):

    def test_se_busca_tambien_media_ipv6(self):
        trozos = privacidad._ipv6_parts(ipaddress.IPv6Address(ENLACE))
        self.assertIn("1a2b:3c4d", trozos)
        self.assertIn("1a2b3c4d", trozos)

    def test_el_concentrador_raiz_no_tiene_serie(self):
        """Da su dirección PCI como serie, que está en cualquier ruta de sysfs."""
        self.assertTrue(privacidad._PCI_ADDRESS.match("0000:00:14.0"))
        self.assertFalse(privacidad._PCI_ADDRESS.match("S5GXNX0R123456"))

    def test_los_rellenos_del_firmware_no_se_buscan(self):
        relleno = privacidad._FILLER
        for texto in ("To Be Filled By O.E.M.", "Default string", "Not Specified"):
            self.assertTrue(relleno.search(texto), texto)
        self.assertFalse(relleno.search("MON7Q2X91"))

    def test_a_whole_filler_gives_no_part(self):
        """Its last word, «O.E.M.», read as a serial number: as root, the
        annex left out three files of an H81 board that say the same filler."""
        for filler in ("To be filled by O.E.M.", "Default string", "Not Specified"):
            with self.subTest(filler=filler):
                self.assertEqual(privacidad.serial_parts(filler), [])
        self.assertEqual(sorted(privacidad.serial_parts("SN 1234567")),
                         ["1234567", "SN 1234567"])


class TestTheNamesOfOtherProjects(unittest.TestCase):
    """A third party's author named in its notice is public, even when the
    person using this machine shares a name with them."""

    def _findings(self, text: str, own: str) -> list[str]:
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "NOTICES.md"
            path.write_text(text, encoding="utf-8")
            return _comprobador().revisar([path], {own: "the name of whoever uses this machine"})

    def test_a_public_author_is_not_a_finding(self):
        self.assertEqual(self._findings("Copyright (c) 2014 Alex Crichton\n", FIRST_NAME), [])

    def test_the_same_name_elsewhere_still_is(self):
        findings = self._findings(f"Alex Crichton\nsigned: {FIRST_NAME}\n", FIRST_NAME)
        self.assertEqual(len(findings), 1)


class TestLosSustitutosYLoPrivado(unittest.TestCase):

    def test_lo_que_pone_el_anonimizado_pasa(self):
        from silux import privacidad
        self.assertEqual(_que(f"{privacidad.IPV4} por {privacidad.GATEWAY}"), [])
        # Y otra de la misma red no: sería de alguien.
        self.assertTrue(_que("192.168.1." + "77"))

    def test_a_github_runner_is_nobody_s_machine(self):
        """A hosted runner's disk once gave a filler serial («000001») that
        matched 36 versioned files in one job out of eight. What identifies
        a GitHub-hosted runner identifies no one; a self-hosted one is
        someone's machine, and `.privado` is always looked for."""
        from unittest import mock
        runner_serial = "000" + "001"
        own = "otro" + "-equipo-" + "de-prueba"
        checker = _comprobador()
        cases = {
            "github-hosted": False,
            "self-hosted": True,
            None: True,
        }
        for environment, looked_for in cases.items():
            with self.subTest(environment=environment), \
                    mock.patch.dict("os.environ", {"SILUX_PRIVADO": own, "GITHUB_ACTIONS": "true"}), \
                    mock.patch.object(checker.privacidad, "of_this_machine",
                                      return_value={runner_serial: "el número de serie de un disco"}):
                # The CI's own variable, set or taken away for this case.
                os.environ.pop("RUNNER_ENVIRONMENT", None)
                if environment:
                    os.environ["RUNNER_ENVIRONMENT"] = environment
                found = checker._de_esta_maquina()
                self.assertEqual(runner_serial in found, looked_for)
                self.assertIn(own, found)

    def test_lo_de_privado_se_busca_sin_escribirlo(self):
        from unittest import mock
        dato = "otro" + "-equipo-" + "de-prueba"
        with mock.patch.dict("os.environ", {"SILUX_PRIVADO": dato}):
            propios = _comprobador()._de_esta_maquina()
        self.assertIn(dato, propios)
        self.assertNotIn(dato, propios[dato])


class TestLosVolcados(unittest.TestCase):

    def _en(self, nombre: str, contenido: bytes, carpeta: str = "sys/x") -> list[str]:
        modulo = _comprobador()
        with tempfile.TemporaryDirectory() as tmp:
            ruta = pathlib.Path(tmp) / nombre
            ruta.write_bytes(contenido)
            return modulo._en_un_volcado(ruta, f"tests/fixtures/equipos/a/{carpeta}/{nombre}")

    def test_un_serie_sin_poner_a_cero(self):
        self.assertTrue(self._en("serial", b"S5GXNX0R123456\n"))
        self.assertEqual(self._en("serial", b"00000000000000\n"), [])

    def test_a_serial_padded_with_nul(self):
        """A USB card reader's SCSI serial, zeroed, as a CachyOS machine
        sent it: twelve zeros, four NULs and a newline. NUL is padding, not
        a number; a real serial before the NULs is still caught."""
        self.assertEqual(self._en("serial", b"000000000000\x00\x00\x00\x00\n"), [])
        self.assertTrue(self._en("serial", b"S5GXNX0R\x00\x00\x00\x00\n"))

    def test_un_monitor_con_su_numero(self):
        edid = bytearray(128)
        edid[12:16] = (123456).to_bytes(4, "little")
        self.assertTrue(self._en("edid", bytes(edid)))
        self.assertEqual(self._en("edid", bytes(128)), [])

    def test_el_nombre_del_equipo(self):
        self.assertTrue(self._en("hostname", b"portatil-de-ana\n", "proc/sys/kernel"))
        self.assertEqual(self._en("hostname", b"equipo\n", "proc/sys/kernel"), [])


class TestTheHistoryEmails(unittest.TestCase):
    """The monthly CPU table job commits as GitHub's own bot: that address
    is no one's. A person's noreply address still is."""

    AUTHOR = "author@example.org"

    def test_a_github_bot_is_no_one(self):
        bot = "41898282+github-actions" + "[bot]@users.noreply.github.com"
        self.assertEqual(_comprobador().people_emails([self.AUTHOR, bot]), {self.AUTHOR})

    def test_github_itself_is_no_one(self):
        self.assertEqual(_comprobador().people_emails([self.AUTHOR, "noreply@github.com"]),
                         {self.AUTHOR})

    def test_a_person_behind_noreply_still_counts(self):
        person = "12345+someone" + "@users.noreply.github.com"
        self.assertEqual(_comprobador().people_emails([self.AUTHOR, person]),
                         {self.AUTHOR, person})


class TestMiraSiempreElRepositorio(unittest.TestCase):

    def test_lanzado_desde_otra_carpeta_mira_igual(self):
        """F-M30: con rutas relativas, desde otra carpeta no veía ningún archivo
        y daba su visto bueno."""
        with tempfile.TemporaryDirectory() as tmp:
            salida = subprocess.run([sys.executable, str(RUTA)], cwd=tmp,
                                    capture_output=True, text=True)
        self.assertNotIn("(0 archivos", salida.stdout)
        self.assertRegex(salida.stdout + salida.stderr, r"\d{3,} archivos|Esto se publicaría")


class TestElRepositorioEstaLimpio(unittest.TestCase):

    def test_an_address_in_a_copyright_line_is_let_through_only_in_the_notices(self):
        checker = _comprobador()
        line = "Copyright (c) 2019 quininer@" + "live.com\n"
        self.assertEqual([q for _n, q in checker._en_el_texto(line)], ["un correo"])
        allowed = checker._CORREOS_DE_AVISOS["silux/db/THIRD_PARTY_NOTICES.md"]
        self.assertEqual(checker._en_el_texto(line, allowed), [])
        # Another address in the same file is still found.
        other = "someone@" + "somewhere.org\n"
        self.assertEqual([q for _n, q in checker._en_el_texto(line + other, allowed)],
                         ["un correo"])

    def test_nada_que_no_sea_de_documentacion(self):
        """La parte que no depende de quien ejecuta: la vigila el CI."""
        modulo = _comprobador()
        rutas = [r for r in modulo._versionados() if r.suffix.lower() != ".png"]
        self.assertGreater(len(rutas), 100)
        self.assertEqual(modulo.revisar(rutas, {}), [])


if __name__ == "__main__":
    unittest.main()
