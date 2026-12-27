"""Quitarle a una foto del equipo lo que señala a quien la sacó.

Existe porque las capturas del repositorio llevaban dentro el nombre del
equipo y el número de serie de su gráfica. Los datos de entrada de
aquí abajo son inventados, de los rangos de documentación: escribir un caso
de prueba copiando lo que uno tiene delante es justo como llegaron los otros
al repositorio. Una captura acaba en un
foro o en un README igual que el informe de fallos, y el informe ya se
cuidaba de esto desde el principio.
"""

import dataclasses
import pathlib
import re
import unittest

from silux import privacidad
from silux.model import (Battery, CpuInfo, Disk, Display, Edid, Gpu,
                         GpuMemory, NetworkInterface, Partition, Sensor,
                         SensorKind, Snapshot, System)

# Lo que no puede quedar en ninguna parte de la foto anonimizada. Ninguno
# coincide con lo que `privacidad` pone en su lugar: si coincidieran, el
# barrido no distinguiría tapado de sin tapar.
SECRETOS = ("portatil-de-ana", "fedcba9876543210", "203.0.113",
            "00:00:5e:00:53:0b", "2001:db8:1::7", "MON7Q2X91",
            "S5GXNX0R123456", "BAT998877", "/run/media/ana", "ana_wg0")


def _foto() -> Snapshot:
    """Una foto con todo lo que puede llevar algo de quien la saca.

    La anterior traía el sistema, una gráfica y una interfaz, y el test que
    dice barrer «la foto entera» no podía ver el número de serie de un
    monitor, el de un disco, el de una batería, un punto de montaje ni una
    interfaz con nombre propio, porque no venían.
    """
    monitor = Display(connector="DP-1", connected=True,
                      monitor=Edid(manufacturer_id="GBT", model="FO27Q2",
                                   serial="MON7Q2X91"))
    return Snapshot(
        monotonic_ns=0, cpu=CpuInfo(),
        system=System(distribution="CachyOS", kernel="Linux 7.2.0",
                      hostname="portatil-de-ana", desktop="KDE"),
        gpus=(Gpu(index=0, name="Radeon RX 9070 XT", vendor="AMD",
                  unique_id="fedcba9876543210",
                  memory=GpuMemory(total_bytes=16 * 1024**3),
                  displays=(monitor,)),),
        network=(NetworkInterface(name="enp6s0", up=True, ipv4="203.0.113.7",
                                  ipv6=("2001:db8:1::7",),
                                  gateway="203.0.113.1",
                                  mac="00:00:5e:00:53:0b", speed_mbps=2500),
                 NetworkInterface(name="ana_wg0", kind="virtual", up=True)),
        disks=(Disk(name="nvme0n1", model="Samsung SSD 990 PRO",
                    serial="S5GXNX0R123456",
                    partitions=(Partition(name="nvme0n1p2", mountpoint="/"),
                                Partition(name="sda1",
                                          mountpoint="/run/media/ana/USB"))),),
        batteries=(Battery(name="BAT0", serial="BAT998877",
                           manufacturer="SMP", model="5B10W13930"),),
        sensors=(Sensor(key="net/ana_wg0/rx", chip="net",
                        device="Red (ana_wg0)", label="Bajada",
                        kind=SensorKind.NETWORK, value=0.0),
                 Sensor(key="acpitz/1", chip="acpitz",
                        device="portatil-de-ana-acpi", label="temp1",
                        kind=SensorKind.TEMPERATURE, value=40.0)),
    )


class TestLoQueSeTapa(unittest.TestCase):
    def setUp(self):
        self.limpia = privacidad.anonymize(_foto())

    def test_el_nombre_del_equipo(self):
        self.assertEqual(self.limpia.system.hostname, "silux-pc")

    def test_el_numero_de_serie_de_la_grafica(self):
        self.assertNotEqual(self.limpia.gpus[0].unique_id, "fedcba9876543210")

    def test_la_direccion_ip_y_la_puerta_de_enlace(self):
        interfaz = self.limpia.network[0]
        self.assertEqual(interfaz.ipv4, "192.168.1.120")
        self.assertEqual(interfaz.gateway, "192.168.1.1")

    def test_la_direccion_fisica(self):
        self.assertEqual(self.limpia.network[0].mac, "00:00:5e:00:53:af")

    def test_dos_tarjetas_distintas_no_acaban_con_la_misma_direccion(self):
        # Con la misma falsa en todas, la captura enseñaba dos tarjetas con
        # una sola dirección física, que es justo lo que no puede pasar.
        f = _foto()
        red = (dataclasses.replace(f.network[0], name="enp5s0", mac="00:00:5e:00:53:0b"),
               dataclasses.replace(f.network[0], name="enp6s0", mac="00:00:5e:00:53:0c"),
               # Un puente lleva la de la tarjeta que tiene debajo: la misma
               # de verdad sigue siendo la misma al taparla.
               dataclasses.replace(f.network[0], name="br0", mac="00:00:5e:00:53:0b"),
               dataclasses.replace(f.network[0], name="lo", mac="00:00:00:00:00:00"))
        limpia = privacidad.anonymize(dataclasses.replace(f, network=red))
        macs = [i.mac for i in limpia.network]
        self.assertEqual(macs[0], privacidad.MAC)
        self.assertNotEqual(macs[0], macs[1])
        self.assertEqual(macs[0], macs[2])
        self.assertEqual(macs[3], "00:00:00:00:00:00")
        for mac in macs[:3]:
            self.assertRegex(mac, r"^00:00:5e:00:53:[0-9a-f]{2}$")
            self.assertNotIn(mac, ("00:00:5e:00:53:0b", "00:00:5e:00:53:0c"))

    def test_la_pagina_de_red_las_ensena_distintas(self):
        from PySide6.QtWidgets import QLabel
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.network import NetworkPage
        from tests import qt

        app = qt.app()
        f = _foto()
        red = (dataclasses.replace(f.network[0], name="enp5s0", mac="00:00:5e:00:53:0b"),
               dataclasses.replace(f.network[0], name="enp6s0", mac="00:00:5e:00:53:0c"))
        pagina = NetworkPage(theme.palette_for(app, "dark"), Preferences().normalized())
        self.addCleanup(pagina.deleteLater)
        pagina.apply(privacidad.anonymize(dataclasses.replace(f, network=red)))
        app.processEvents()
        texto = "\n".join(e.text() for e in pagina.findChildren(QLabel))
        self.assertEqual(len(set(re.findall(r"00:00:5e:00:53:[0-9a-f]{2}", texto))), 2, texto)

    def test_y_la_ipv6(self):
        self.assertEqual(self.limpia.network[0].ipv6, ("2001:db8::11",))

    def test_no_queda_ni_un_rastro_en_la_foto_entera(self):
        """El barrido que se hizo a mano antes de publicar, automatizado."""
        texto = repr(self.limpia)
        for real in SECRETOS:
            self.assertNotIn(real, texto, f"se ha colado {real}")

    def test_y_el_barrido_ve_lo_que_busca(self):
        """Sin tapar, cada secreto está en la foto: si no, no se buscaba nada."""
        texto = repr(_foto())
        for real in SECRETOS:
            self.assertIn(real, texto)


class TestTheMountsInNotesAndFailures(unittest.TestCase):
    """A mount someone chose, in a note or a failure: the disks covered it,
    and a note saying where it looked, or the traceback of a test run in a
    pen drive's folder, still named it (left by a reviewer, 12 December)."""

    def test_they_are_covered_too(self):
        from silux.model import Failure, Need, Note

        foto = dataclasses.replace(
            _foto(),
            notes=(Note(path="storage.free", need=Need.ERROR,
                        message="No se pudo leer /run/media/ana/USB",
                        detail="statvfs('/run/media/ana/USB')"),),
            failures=(Failure(where="disktest", error="OSError: [Errno 5] '/run/media/ana/USB'",
                              trace='File "/run/media/ana/USB/silux-prueba", line 1'),))
        limpia = privacidad.anonymize(foto)
        texto = repr(limpia.notes) + repr(limpia.failures)
        self.assertNotIn("/run/media/ana", texto)
        self.assertIn(privacidad.MOUNT.format(1), texto)


class TestTheKeyOfASensorsDevice(unittest.TestCase):
    """The JSON gives the device twice, as `device_key` and as `group`, and
    both kept the interface's real name with --anonymous."""

    HOST = "torre-de-ana"

    def _covered(self, *names, host=HOST, hwmon=()):
        """The sensors the network provider makes of `names`, and `hwmon`'s,
        covered with the snapshot they come in."""
        from silux.model import NetworkTraffic
        from silux.providers.base import Draft
        from silux.providers.derived import DerivedSensors

        cards = tuple(NetworkInterface(name=name, up=True, traffic=NetworkTraffic(
            rx_rate_bps=1.0, tx_rate_bps=1.0)) for name in names)
        draft = Draft()
        draft.network = cards
        made = DerivedSensors._network(draft)
        self.assertEqual({s.device_key for s in made}, {f"net:{name}" for name in names})
        photo = Snapshot(monotonic_ns=0, cpu=CpuInfo(), system=System(hostname=host),
                         network=cards, sensors=(*made, *hwmon))
        return photo, privacidad.anonymize(photo)

    def test_no_interface_keeps_its_name_in_the_json(self):
        import json

        from silux.model import to_jsonable

        named = ("ana_wg0", "enx00005e00530b", "ztabcdefgh", f"{self.HOST}-vpn")
        photo, covered = self._covered("enp6s0", *named)
        whole, out = (json.dumps(to_jsonable(p), ensure_ascii=False) for p in (photo, covered))
        for name in named:
            with self.subTest(name=name):
                self.assertIn(f"net:{name}", whole)
                self.assertNotIn(name, out)
        # The one the system names stays, and each key is its interface's.
        self.assertEqual({s.device_key for s in covered.sensors},
                         {f"net:{i.name}" for i in covered.network})
        self.assertIn("net:enp6s0", out)

    def test_what_isnt_a_network_card_keeps_its_key(self):
        """Even on a machine called like one: the page finds a card's
        temperature by its key."""
        keys = ("cpu", "memory", "board", "gpu:0000:03:00.0", "disk:Samsung SSD 990 PRO",
                "chip:acpitz", "net-chip:wifi", "power:sensor.dev.battery:0")
        hwmon = tuple(Sensor(key=f"x/{n}", chip="x", device="x", label="x",
                             kind=SensorKind.TEMPERATURE, value=40.0, device_key=key)
                      for n, key in enumerate(keys))
        for host in (self.HOST, "samsung", "memory", "acpitz"):
            with self.subTest(host=host):
                _photo, covered = self._covered("ana_wg0", host=host, hwmon=hwmon)
                self.assertEqual(tuple(s.device_key for s in covered.sensors[-len(keys):]), keys)


class TestLoQueNoSeToca(unittest.TestCase):
    def setUp(self):
        self.limpia = privacidad.anonymize(_foto())

    def test_el_hardware_sigue_entero(self):
        """La gracia de una captura es que enseñe el programa de verdad."""
        self.assertEqual(self.limpia.gpus[0].name, "Radeon RX 9070 XT")
        self.assertEqual(self.limpia.system.distribution, "CachyOS")
        self.assertEqual(self.limpia.network[0].speed_mbps, 2500)

    def test_lo_tapado_mide_lo_mismo(self):
        """Si cambiara el largo, la ventana se recolocaría al ocultarlo."""
        self.assertEqual(len(self.limpia.gpus[0].unique_id),
                         len("fedcba9876543210"))

    def test_una_foto_sin_nada_que_tapar_se_devuelve_igual(self):
        vacia = Snapshot(monotonic_ns=0, cpu=CpuInfo())
        self.assertIs(privacidad.anonymize(vacia), vacia)

    def test_no_inventa_una_ip_donde_no_habia(self):
        foto = Snapshot(monotonic_ns=0, cpu=CpuInfo(), network=(
            NetworkInterface(name="lo", up=True),))
        self.assertIsNone(privacidad.anonymize(foto).network[0].ipv4)


class TestLaMarcaDeLasCapturas(unittest.TestCase):
    """Una captura se publica igual que un informe, y no se puede leer igual.

    El comprobador de privacidad busca texto en lo versionado, y eso no sirve
    para un PNG: la dirección física que se ve en pantalla no está escrita en
    ninguna parte del archivo. Estuvo dando por buena una captura con la MAC de
    la máquina y su IPv6 pública a la vista.

    Como no se puede leer lo que enseña la imagen, se comprueba cómo se hizo:
    el programa escribe dentro del PNG si tapó los identificadores o no, y el
    comprobador exige esa marca.
    """

    def _comprobador(self):
        import importlib.util
        import pathlib

        ruta = pathlib.Path(__file__).resolve().parent.parent / "tools" / "comprobar_privacidad.py"
        spec = importlib.util.spec_from_file_location("comprobar_privacidad", ruta)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return modulo

    def test_el_valor_de_la_marca_no_lleva_tildes(self):
        """Con «sí», Qt lo escribe en Latin-1 y quien busque UTF-8 no lo ve.

        Es un metadato que lee un script, no texto de ventana, así que en
        ASCII no hay dos formas de escribirlo. La primera versión de esto
        buscaba «sí» en UTF-8 y no encontraba nunca la marca que sí estaba.
        """
        self.assertTrue(self._comprobador().ANONIMA.isascii())

    def test_quien_escribe_la_marca_y_quien_la_busca_dicen_lo_mismo(self):
        """Si divergen, el comprobador avisa de todas o de ninguna."""
        import pathlib

        fuente = (pathlib.Path(__file__).resolve().parent.parent
                  / "silux" / "ui" / "app.py").read_text(encoding="utf-8")
        marca = self._comprobador().ANONIMA.decode("ascii")
        clave, valor = marca.split("\x00")
        self.assertIn(f'"{clave}"', fuente,
                      "la captura no escribe la clave que el comprobador busca")
        self.assertIn(f'"{valor}"', fuente,
                      "la captura no escribe el valor que el comprobador busca")

    def test_las_capturas_publicadas_estan_marcadas(self):
        """Las del repositorio van al README, o sea a un sitio público."""
        avisos = self._comprobador()._capturas_delatoras()
        self.assertEqual(avisos, [], "hay capturas sin hacer con --anonymous")

    def test_a_webp_screenshot_is_checked_too(self):
        """Some sites take WebP only; the marker goes in its XMP chunk."""
        import pathlib
        import tempfile

        comprobador = self._comprobador()

        def webp(extra: bytes) -> bytes:
            body = b"WEBP" + b"VP8X" + (10).to_bytes(4, "little") + bytes(10) + extra
            return b"RIFF" + len(body).to_bytes(4, "little") + body

        xmp = comprobador.ANONIMA
        marked = b"XMP " + len(xmp).to_bytes(4, "little") + xmp + b"\x00"
        with tempfile.TemporaryDirectory() as folder:
            bare = pathlib.Path(folder, "bare.webp")
            bare.write_bytes(webp(b""))
            anonymous = pathlib.Path(folder, "anonymous.webp")
            anonymous.write_bytes(webp(marked))
            self.assertTrue(comprobador._capturas_delatoras([bare]))
            self.assertEqual(comprobador._capturas_delatoras([anonymous]), [])
            self.assertIn(bare, comprobador.screenshots([bare, anonymous.with_suffix(".md")]))


class TestElNombreDelEquipoSeColabaPorLaRed(unittest.TestCase):
    """El nombre no vive solo en su campo.

    Una interfaz de Tailscale, de ZeroTier o un puente hecho a mano se llaman
    como la máquina. Tapando `system.hostname` el informe seguía enseñando
    «alex_portatil (virtual)» en la lista de red, y eso es un archivo pensado
    para pegar en público. Se vio en el primer informe de un portátil.
    """

    def _foto(self, equipo="alex_portatil", interfaz="alex_portatil"):
        from silux.model import (Board, CpuInfo, NetworkInterface, Snapshot,
                                 System)

        return Snapshot(monotonic_ns=0, cpu=CpuInfo(), board=Board(),
                        system=System(hostname=equipo),
                        network=(NetworkInterface(name=interfaz, up=False),
                                 NetworkInterface(name="wlan0", up=True)))

    def test_la_interfaz_que_se_llama_como_el_equipo_se_tapa(self):
        tapada = privacidad.anonymize(self._foto())
        self.assertNotIn("alex_portatil", [i.name for i in tapada.network])

    def test_las_demas_conservan_su_nombre(self):
        tapada = privacidad.anonymize(self._foto())
        self.assertIn("wlan0", [i.name for i in tapada.network])

    def test_también_cuando_el_nombre_va_dentro(self):
        """`docker-alex_portatil` o `br-alex_portatil-0`."""
        tapada = privacidad.anonymize(
            self._foto(interfaz="br-alex_portatil-0"))
        self.assertNotIn("alex_portatil", tapada.network[0].name)

    def test_proxmox_names_are_the_systems(self):
        # The bridge, a VM's tap, a container's veth and the firewall's
        # bridge and veth pair, as pve-common names them: covered, nobody
        # could tell which is which.
        for name in ("vmbr0", "vmbr1v20", "tap100i0", "veth101i1", "fwbr100i0",
                     "fwln100i0", "fwln100o0", "fwpr100p0"):
            with self.subTest(name=name):
                self.assertTrue(privacidad.is_system_name(name))
                tapada = privacidad.anonymize(self._foto(interfaz=name))
                self.assertEqual(tapada.network[0].name, name)

    def test_with_a_name_inside_they_are_still_covered(self):
        for name in ("vmbrana", "vmbr0ana", "tap100iana", "fwbr100i0x", "fwpr100i0",
                     "vethana1i0", "fwln100p0", "vmbr0v", "vmbr0v20x", "tap100i",
                     "vmbr٣", "tap１i0"):
            with self.subTest(name=name):
                self.assertFalse(privacidad.is_system_name(name))

    def test_a_boards_ethernet_is_the_systems(self):
        """`end0`: systemd's, by the number its device tree gives the port."""
        for name in ("end0", "end1", "end12"):
            with self.subTest(name=name):
                self.assertTrue(privacidad.is_system_name(name))
                covered = privacidad.anonymize(self._foto(interfaz=name))
                self.assertEqual(covered.network[0].name, name)

    def test_only_end_and_a_number(self):
        for name in ("end", "endana", "end0ana", "ana-end0", "weekend0", "end0-ana", "end0.20",
                     "end0f1", "end0p1", "END0", "end٣", "wld0", "end0\n"):
            with self.subTest(name=name):
                self.assertFalse(privacidad.is_system_name(name))
                covered = privacidad.anonymize(self._foto(interfaz=name))
                self.assertEqual(covered.network[0].name, "interfaz1")

    def test_un_nombre_de_equipo_muy_corto_no_arrasa_con_todo(self):
        """Con un equipo llamado «pc», tapar esas dos letras destrozaría
        «enp5s0» y media lista sin motivo."""
        tapada = privacidad.anonymize(self._foto(equipo="pc", interfaz="enp5s0"))
        self.assertEqual(tapada.network[0].name, "enp5s0")


class TestElNombreDelEquipoSeBuscaComoNombre(unittest.TestCase):
    """Sin distinguir mayúsculas, y como palabra entera.

    Se buscaba como subcadena exacta: «PORTATIL-ANA» se escapaba si el
    hostname era «portatil-ana», que es lo mismo para cualquier persona y
    para el propio sistema; y con un hostname de pocas letras se destrozaban
    nombres que no tenían nada que ver: «lan» convertía `wlan0` en
    `wequipo0`. Por debajo de tres letras ni se intentaba, así que un equipo
    llamado «pc» no se tapaba en ninguna parte.
    """

    def _foto(self, equipo, *, red=(), aparato=None, aviso=None):
        from silux.model import (CpuInfo, Need, NetworkInterface, Note, Sensor,
                                 SensorKind, Snapshot, System)

        return Snapshot(
            monotonic_ns=0, cpu=CpuInfo(), system=System(hostname=equipo),
            network=tuple(NetworkInterface(name=n, up=True) for n in red),
            sensors=((Sensor(key="x/1", chip="acpitz", device=aparato,
                             label="temp1", kind=SensorKind.TEMPERATURE,
                             value=40.0),) if aparato else ()),
            notes=((Note(path="x", need=Need.HARDWARE, message=aviso),)
                   if aviso else ()))

    def test_da_igual_como_vaya_escrito(self):
        tapada = privacidad.anonymize(self._foto(
            "portatil-ana", aparato="PORTATIL-ANA-acpi",
            aviso="El equipo Portatil-Ana no publica su ventilador."))
        self.assertEqual(tapada.sensors[0].device, f"{privacidad.HOST_NAME}-acpi")
        self.assertNotIn("ana", tapada.notes[0].message.lower())

    def test_un_nombre_corto_no_se_come_trozos_de_otros(self):
        tapada = privacidad.anonymize(self._foto(
            "lan", red=("wlan0",), aparato="Red (wlan0)",
            aviso="La placa lanza un aviso."))
        self.assertEqual(tapada.network[0].name, "wlan0")
        self.assertEqual(tapada.sensors[0].device, "Red (wlan0)")
        self.assertEqual(tapada.notes[0].message, "La placa lanza un aviso.")

    def test_ni_el_de_una_interfaz_del_sistema(self):
        tapada = privacidad.anonymize(self._foto("dock", red=("docker0",)))
        self.assertEqual(tapada.network[0].name, "docker0")

    def test_un_nombre_ya_tapado_no_se_vuelve_a_buscar(self):
        # Los volcados de antes del 19 de noviembre se llaman «equipo», que es
        # además una palabra: se tapaba «Este equipo no publica…».
        aviso = "Este equipo no publica su ventilador."
        tapada = privacidad.anonymize(self._foto("equipo", aviso=aviso))
        self.assertEqual(tapada.notes[0].message, aviso)

    def test_a_machine_named_after_its_brand_keeps_the_brand(self):
        # A tester's Lenovo LOQ is called «lenovo»: its sensors read
        # «silux-pc LOQ 15IRH8». The brand is already in the report in a
        # dozen places; replacing it hid nothing and broke the name.
        import dataclasses

        from silux.model import Board
        foto = dataclasses.replace(
            self._foto("lenovo", aparato="Lenovo LOQ 15IRH8",
                       aviso="El equipo Lenovo no publica su ventilador."),
            board=Board(system_vendor="LENOVO", system_version="LOQ 15IRH8"))
        tapada = privacidad.anonymize(foto)
        self.assertEqual(tapada.sensors[0].device, "Lenovo LOQ 15IRH8")
        self.assertEqual(tapada.system.hostname, privacidad.HOST_NAME)

    def test_a_name_that_is_everyones_goes_from_its_field_and_nowhere_else(self):
        # A ThinkPad called «thinkpad» had no annex: the name is
        # thinkpad_acpi's chip. Short names, the distribution, the brand or
        # a driver: they point at nobody, and looked for in the texts they
        # broke other names. The hostname field still goes.
        import dataclasses

        from silux.model import Board
        for equipo, aparato in (("thinkpad", "thinkpad"), ("lenovo", "Lenovo LOQ 15IRH8"),
                                ("arch", "arch fan"), ("debian", "debian (ACPI)"),
                                ("pc", "pc (ACPI)"), ("linux", "linux sensor"),
                                # Arch's usual name: «Arch Linux» run together.
                                ("archlinux", "archlinux (ACPI)")):
            with self.subTest(equipo=equipo):
                foto = dataclasses.replace(
                    self._foto(equipo, aparato=aparato),
                    board=Board(system_vendor="LENOVO", system_family="ThinkPad T14"),
                    system=dataclasses.replace(self._foto(equipo).system,
                                               distribution="Arch Linux",
                                               distribution_id="debian"))
                tapada = privacidad.anonymize(foto)
                self.assertEqual(tapada.system.hostname, privacidad.HOST_NAME)
                self.assertEqual(tapada.sensors[0].device, aparato)

    def test_the_distribution_s_name_run_together_is_everyones(self):
        """Five Arch machines were called «archlinux», and the annex and the
        dumps came with Arch's own os-release rewritten: «silux-pc.org» for
        archlinux.org, «linux@silux-pc» as the kernel's builder. The name
        in os-release, run together, is the distribution's."""
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            etc = pathlib.Path(tmp) / "etc"
            etc.mkdir()
            (etc / "os-release").write_text('NAME="Arch Linux"\nID=arch\n')
            words = privacidad.machine_words(tmp)
        for name in ("archlinux", "ArchLinux", "arch-linux"):
            with self.subTest(name=name):
                self.assertTrue(privacidad.is_common_host_name(name, words))
        # A person's name is still a person's.
        self.assertFalse(privacidad.is_common_host_name("portatil-de-ana", words))


class TestThePersonBehindRoot(unittest.TestCase):
    """With `sudo silux --report` everything pointed at root: /root was the
    home it covered and «root» the name, and the person's own folder,
    login and real name went in the report as they were."""

    ANA = ("ana", "x", 1000, 1000, "Ana García,,,", "/home/ana", "/bin/bash")
    ROOT = ("root", "x", 0, 0, "root", "/root", "/bin/bash")

    def _as_root(self, loginuid="1000", environ=None):
        import os
        import pwd
        from unittest import mock

        users = {0: pwd.struct_passwd(self.ROOT), 1000: pwd.struct_passwd(self.ANA)}

        def by_uid(uid):
            if uid not in users:
                raise KeyError(uid)
            return users[uid]

        def read_text(path, *args, **kwargs):
            if str(path) == "/proc/self/loginuid":
                return f"{loginuid}\n"
            return original(path, *args, **kwargs)

        original = pathlib.Path.read_text
        for patch in (mock.patch.object(os, "geteuid", return_value=0),
                      mock.patch.object(os, "getuid", return_value=0),
                      mock.patch.dict(os.environ, {"HOME": "/root", **(environ or {})}),
                      mock.patch.object(pwd, "getpwuid", side_effect=by_uid),
                      mock.patch.object(pwd, "getpwnam",
                                        side_effect=lambda n: by_uid(1000 if n == "ana" else -1)),
                      mock.patch.object(pathlib.Path, "read_text", read_text)):
            patch.start()
            self.addCleanup(patch.stop)

    def test_its_folder_media_and_name_are_covered_not_root(self):
        self._as_root()
        text = ("Traceback: /home/ana/silux/cli.py, OSError: '/media/ana/FOTOS 2025/x' "
                "and /root/.cache with a root hub")
        shown = privacidad.program_text(text, None, {})
        self.assertNotIn("/home/ana", shown)
        self.assertNotIn("FOTOS", shown)
        self.assertIn("/root/.cache", shown)
        self.assertIn("root hub", shown)
        self.assertEqual(privacidad.person_login(), "ana")
        self.assertEqual(privacidad.without_home("/home/ana/x"), "~/x")

    def test_without_a_login_uid_from_sudo_or_doas(self):
        for environ in ({"SUDO_UID": "1000"}, {"PKEXEC_UID": "1000"}, {"DOAS_USER": "ana"}):
            with self.subTest(environ=environ):
                self._as_root(loginuid=str(privacidad.NO_LOGINUID), environ=environ)
                self.assertEqual(privacidad.person_home(), "/home/ana")

    def test_a_login_as_root_has_no_one_to_cover(self):
        # The console or `ssh root@` of a server: root is nobody's name.
        self._as_root(loginuid="0")
        self.assertIsNone(privacidad.person())
        self.assertEqual(privacidad.without_home("/root/x"), "/root/x")


if __name__ == "__main__":
    unittest.main()
