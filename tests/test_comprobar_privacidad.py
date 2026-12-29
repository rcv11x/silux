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

    def test_an_encrypted_volume_as_the_dumper_leaves_it(self):
        """It keeps what kind of layer it is, so it isn't all zeros; with
        any of its ids, or a name somebody gave it, it is still caught."""
        zeros, covered = "0" * 32, "00000000-0000-0000-0000-00000000000"
        real = "-".join(("7d41c9e2", "5b3f", "4a86", "9c07", "e18f52ab6d34"))
        volume_group = "k3Jd" + "8sQz" * 7
        folder = "sys/devices/virtual/block/dm-0/dm"
        for value in (f"CRYPT-LUKS2-{zeros}-luks-{covered}0", f"CRYPT-LUKS2-{zeros}-luks-{covered}1",
                      f"CRYPT-LUKS1-{zeros}-cryptroot", f"LVM-{zeros}{zeros}", "", "0" * 60):
            with self.subTest(covered=value):
                self.assertEqual(self._en("uuid", value.encode() + b"\n", folder), [])
        for value in (f"CRYPT-LUKS2-{zeros}-luks-{real}",
                      f"CRYPT-LUKS2-{real.replace('-', '')}-luks-{covered}0",
                      f"CRYPT-LUKS2-{zeros}-disco-de-ana", f"LVM-{volume_group}{volume_group}",
                      real):
            with self.subTest(uncovered=value):
                self.assertTrue(self._en("uuid", value.encode() + b"\n", folder))
        # Any other file of that name, zeros and nothing else.
        self.assertTrue(self._en("uuid", f"CRYPT-LUKS2-{zeros}-cryptroot\n".encode()))
        self.assertTrue(self._en("uuid", f"{covered}1\n".encode()))

    def test_un_monitor_con_su_numero(self):
        edid = bytearray(128)
        edid[12:16] = (123456).to_bytes(4, "little")
        self.assertTrue(self._en("edid", bytes(edid)))
        self.assertEqual(self._en("edid", bytes(128)), [])

    def test_el_nombre_del_equipo(self):
        self.assertTrue(self._en("hostname", b"portatil-de-ana\n", "proc/sys/kernel"))
        self.assertEqual(self._en("hostname", b"equipo\n", "proc/sys/kernel"), [])


class TestOneUnitsNumbersOutsideTheDumps(unittest.TestCase):
    """In a test, the code or the docs, a number that is one machine's."""

    SERIAL = "".join(("71", "93", "0", "46", "85", "2", "617"))
    UUID = "-".join(("7d41c9e2", "5b3f", "4a86", "9c07", "e18f52ab6d34"))

    def _found(self, text: str, relative: str = "tests/test_x.py") -> list[str]:
        return [what for _line, what in _comprobador()._unit_numbers(text, relative)]

    def test_wherever_it_is_written(self):
        for relative in ("tests/test_x.py", "docs/x.md", "silux/x.py", "tools/x.py",
                         "CHANGELOG.md", "server/README.md", "native/x/src/lib.rs"):
            for text in (f'LENOVO = "SDK0J40697 WIN {self.SERIAL}"',
                         f"wrote «{self.SERIAL}»", f'serial="{self.SERIAL}"',
                         'serial_number: "Q7' + 'X2K9R4T1"', "S/N: Q7" + "X2K9R4T1",
                         "número de serie: Q7" + "X2K9R4T1", self.UUID, self.UUID.upper()):
                with self.subTest(relative=relative, text=text):
                    self.assertTrue(self._found(text, relative))

    def test_every_way_of_labelling_it(self):
        """As udev, the DMI, a tool's output, a table and people write it."""
        value = "Q7" + "X2K9R4T1"
        for text in (f"ID_SERIAL={value}", f"ID_SERIAL_SHORT={value}", f"board_serial = '{value}'",
                     f'"product_serial": "{value}"', f"chassis_serial={value}",
                     f"chassis_asset_tag = {value}", f"Asset Tag: {value}",
                     f"Serial No.: {value}", f"Serial #: {value}", f"Serial-Number: {value}",
                     f"SN: {value}", f"S/N {value}", f"nº de serie: {value}",
                     f"núm. de serie: {value}", f"| Serial Number | {value} |",
                     f"**Serial number:** {value}", "wwn-0x5" + "002538e4a1b7c93",
                     "naa.5" + "002538e4a1b7c93", f"it wrote {self.SERIAL}."):
            with self.subTest(text=text):
                self.assertTrue(self._found(text))

    def test_code_that_handles_one(self):
        for text in ('serial = path0.read_text()', "serial=self.disk0.serial()",
                     "serial: Optional[str]", "serial_number = None", "ID_SERIAL=",
                     "sn = 0", "| Serial Number | — |"):
            with self.subTest(text=text):
                self.assertEqual(self._found(text), [])

    def test_a_commit_s_message(self):
        """It is as public as a file, and can't be taken back from master."""
        check = _comprobador()
        messages = [("abc1234", f"fix(x): a serial in it\n\nIt wrote «{self.SERIAL}».\n"),
                    ("def5678", "fix(x): nothing in it\n"),
                    ("0123abc", "fix(x): the name\n\nSeen on portatil-de-ana.")]
        found = check.check_messages(messages, {"portatil-de-ana": "el nombre del equipo"})
        self.assertEqual(found, [
            "commit abc1234, línea 3 del mensaje: un número largo que puede ser de serie",
            "commit 0123abc, línea 3 del mensaje: el nombre del equipo"])
        self.assertNotIn(self.SERIAL, " ".join(found))

    def test_the_messages_not_in_master_yet(self):
        with tempfile.TemporaryDirectory() as folder:
            def git(*args):
                subprocess.run(["git", "-C", folder, "-c", "user.name=x", "-c",
                                "user.email=x@example.org", *args], check=True,
                               capture_output=True)

            def said():
                return [message for _hash, message in
                        _comprobador().new_messages(pathlib.Path(folder))]
            git("init", "-q", "-b", "master")
            git("commit", "-q", "--allow-empty", "-m", "one")
            git("commit", "-q", "--allow-empty", "-m", "two")
            # A clone without the published branch, as the CI's: the last one.
            self.assertEqual(said(), ["two"])
            git("update-ref", "refs/remotes/origin/master", "HEAD")
            self.assertEqual(said(), [])
            git("checkout", "-q", "-b", "branch")
            git("commit", "-q", "--allow-empty", "-m", "three\n\nwith a body")
            git("commit", "-q", "--allow-empty", "-m", "four")
            self.assertEqual(said(), ["four", "three\n\nwith a body"])
            # Pushed to its own branch, it can still be written again.
            git("update-ref", "refs/remotes/origin/branch", "HEAD")
            self.assertEqual(len(said()), 2)

    def test_what_is_no_unit_s_number(self):
        for text in ('serial="0000000000000"', "WIN 1234567890123", "WIN 1111111111111",
                     "serial=None", 'serial = read_text(f"{node}/serial")',
                     "the serial number, which", "serial: «a word»",
                     "00000000-0000-0000-0000-000000000000",
                     "8be4df61-93ca-11d2-aa0d-00e098032b8c", "1000204886016 bytes",
                     "#202603131642 SMP", "3.141592653589793", "20260313164", "0x1234567890abcdef"):
            with self.subTest(text=text):
                self.assertEqual(self._found(text), [])
        # A table of figures: its long numbers are sizes and rates.
        self.assertEqual(self._found(f'"bytes": {self.SERIAL}', "tests/fixtures/x.json"), [])

    def test_never_says_the_number(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "x.py"
            path.write_text(f'serial = "{self.SERIAL}"  # {self.UUID}\n')
            found = _comprobador().revisar([path], {}, where=lambda _path: "tests/x.py")
        self.assertTrue(found)
        for line in found:
            self.assertNotIn(self.SERIAL, line)
            self.assertNotIn(self.UUID, line)

    def test_a_dump_keeps_its_own_rules(self):
        """Its serial files are looked at one by one; its other long numbers
        are counters."""
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "energy_uj"
            path.write_text(self.SERIAL + "\n")
            where = "tests/fixtures/equipos/x/sys/energy_uj"
            self.assertEqual(_comprobador().revisar([path], {}, where=lambda _path: where), [])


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

    def test_who_contributed_signs_with_that_address_and_no_other(self):
        """A commit brought in from a pull request keeps its author's name."""
        checker = _comprobador()
        domain = "@users.noreply.github.com"
        accepted = "31968352+Zarrapo" + domain
        self.assertEqual(checker.CONTRIBUTORS, {accepted})
        self.assertEqual(checker.people_emails([self.AUTHOR, accepted]), {self.AUTHOR})
        for other in ("Zarrapo" + domain, "31968353+Zarrapo" + domain, "31968352+Zarrapo2" + domain,
                      "31968352+zarrapo" + domain, "31968352+Zarrapo" + "@example.org",
                      "x" + accepted, accepted + ".example.org"):
            with self.subTest(other=other):
                self.assertEqual(checker.people_emails([self.AUTHOR, accepted, other]),
                                 {self.AUTHOR, other})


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
