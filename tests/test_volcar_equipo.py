"""Lo que tapa el volcador (`silux/volcado.py`) y cómo se da cuenta de lo que no."""

import contextlib
import json
import pathlib
import tempfile
import unittest

from silux import privacidad, sysroot
from silux.model import CpuInfo, Disk, NetworkInterface, Partition, Snapshot
from tests.arbol import arbol

EQUIPOS = pathlib.Path(__file__).resolve().parent / "fixtures" / "equipos"


def _herramienta():
    from silux import volcado
    return volcado


volcar = _herramienta()


def _spd(tipo: int, largo: int) -> bytes:
    datos = bytearray(range(256)) * (largo // 256)
    datos[2] = tipo
    return bytes(datos)


class TestPiezasSinNumeroDeSerie(unittest.TestCase):

    def test_spd_ddr2_ddr3_ddr4_y_ddr5(self):
        for tipo, largo, (inicio, fin) in ((0x08, 256, (95, 99)), (0x0B, 256, (122, 126)),
                                           (0x0C, 512, (325, 329)), (0x12, 1024, (517, 521))):
            with self.subTest(tipo=hex(tipo)):
                datos = _spd(tipo, largo)
                limpio, serie = volcar._spd_without_serial(datos)
                self.assertEqual(serie, datos[inicio:fin])
                self.assertEqual(limpio[inicio:fin], bytes(fin - inicio))
                # Nada más cambia: el resto es lo que decodifica spd.py.
                self.assertEqual(limpio[:inicio] + limpio[fin:], datos[:inicio] + datos[fin:])

    def test_un_spd_que_no_se_conoce_se_deja(self):
        datos = _spd(0x01, 256)
        self.assertEqual(volcar._spd_without_serial(datos), (datos, b""))

    def test_no_dump_carries_a_module_serial(self):
        """The suite's dumps, each SPD chip: its serial is zeros."""
        from tests.test_equipos import EQUIPOS
        for eeprom in sorted(EQUIPOS.glob("*/sys/**/eeprom")):
            datos = eeprom.read_bytes()
            limpio, serie = volcar._spd_without_serial(datos)
            with self.subTest(chip=str(eeprom.relative_to(EQUIPOS))):
                self.assertEqual(serie, bytes(len(serie)))

    def _ddr5(self, names=b"", users=b"", expo=True) -> bytes:
        """A kit of the dumps' SPD (XMP 3.0 and EXPO), with these profiles'
        names and this in the user's last profile, and its checksum right."""
        from tests.test_equipos import EQUIPOS
        [first, *_rest] = sorted((EQUIPOS / "ryzen9-9950x3d-rtx5090").glob(
            "sys/devices/pci*/*/i2c-*/*/eeprom"))
        data = bytearray(first.read_bytes())
        data[654:702] = names.ljust(48, b"\0")
        data[702:704] = volcar.spd.crc16(data[640:702]).to_bytes(2, "little")
        data[960:960 + len(users)] = users
        if not expo:
            data[832:836] = b"\0\0\0\0"
        return bytes(data)

    def test_the_names_of_a_modules_profiles(self):
        """XMP 3.0 lets whoever has the module write them."""
        data = self._ddr5(b"El de Ana".ljust(16, b"\0") + b"Para jugar", b"ana@casa")
        self.assertEqual(volcar.spd.crc16(data[640:702]), int.from_bytes(data[702:704], "little"))
        clean = volcar._spd_without_names(data)
        self.assertEqual(len(clean), len(data))
        for text in (b"Ana", b"jugar", b"ana@casa"):
            self.assertNotIn(text, clean)
        # The block's checksum is right again, and the rest is as it was: the
        # JEDEC part, the maker's profiles and EXPO.
        self.assertEqual(volcar.spd.crc16(clean[640:702]), int.from_bytes(clean[702:704], "little"))
        self.assertEqual(clean[:654] + clean[704:960], data[:654] + data[704:960])
        self.assertEqual(clean[960:], bytes(64))
        self.assertEqual(volcar._spd_without_names(clean), clean)

    def test_a_checksum_that_was_wrong_isnt_made_right(self):
        data = bytearray(self._ddr5(b"Profile 1"))
        data[702] ^= 0xFF
        clean = volcar._spd_without_names(bytes(data))
        self.assertEqual(clean[702:704], data[702:704])
        self.assertNotEqual(volcar.spd.crc16(clean[640:702]), int.from_bytes(clean[702:704], "little"))

    def test_the_rest_of_the_part_anyone_can_write_goes(self):
        # Without EXPO over it, the user's first profile; and with neither,
        # all of it: nothing says what is there.
        clean = volcar._spd_without_names(self._ddr5(expo=False))
        self.assertEqual(clean[896:], bytes(128))
        self.assertTrue(any(clean[704:768]))
        neither = bytearray(self._ddr5(expo=False))
        neither[640:642] = b"\0\0"
        self.assertEqual(volcar._spd_without_names(bytes(neither))[640:], bytes(384))

    def test_other_memories_and_half_an_spd_are_left(self):
        for data in (_spd(0x0C, 512), _spd(0x0B, 256), self._ddr5(b"Ana")[:512], b""):
            with self.subTest(length=len(data)):
                self.assertEqual(volcar._spd_without_names(data), data)
        # Read up to the middle of the header: no name, and no checksum.
        half = volcar._spd_without_names(self._ddr5(b"Ana", users=b"x")[:690])
        self.assertEqual((len(half), half[654:]), (690, bytes(36)))

    def test_no_dump_carries_a_profiles_name(self):
        from tests.test_equipos import EQUIPOS
        for eeprom in sorted(EQUIPOS.glob("*/sys/devices/pci*/*/i2c-*/*/eeprom")):
            with self.subTest(chip=str(eeprom.relative_to(EQUIPOS))):
                data = eeprom.read_bytes()
                self.assertEqual(volcar._spd_without_names(data), data)

    def test_the_ata_identify_keeps_its_model(self):
        from tests.test_storage import _identify

        palabras = _identify("KINGSTON SA400S37480G").split()
        serie = "50026B7784".ljust(20).encode()
        for i in range(10):
            palabras[10 + i] = f"{int.from_bytes(serie[2 * i:2 * i + 2], 'big'):04x}"
        limpio, quitado = volcar._identify_without_serial(" ".join(palabras))
        self.assertEqual(quitado, "50026B7784")
        self.assertNotIn("3530", limpio.split()[10:20])
        self.assertEqual(limpio.split()[27:47], palabras[27:47])

    def test_an_identify_dumped_again_has_no_serial_to_look_for(self):
        """Its serial words already at zero read as NULs, and were looked
        for, and «found», in every EDID and EEPROM."""
        dumped = (EQUIPOS / "i5-10400" / "sys/devices/pci0000:00/0000:00:17.0/ata3/link3"
                  / "dev3.0/ata_device/dev3.0/id").read_text()
        _clean, serial = volcar._identify_without_serial(dumped)
        self.assertEqual(serial, "")

    def test_edid_con_la_suma_de_control_al_dia(self):
        bloque = bytearray(128)
        bloque[:8] = b"\x00\xff\xff\xff\xff\xff\xff\x00"
        bloque[12:16] = b"\x12\x34\x56\x78"
        bloque[54:59] = b"\x00\x00\x00\xff\x00"
        bloque[59:72] = b"ABC123456789\n"
        bloque[127] = (-sum(bloque[:127])) % 256
        limpio = volcar._edid_without_serial(bytes(bloque))
        self.assertEqual(limpio[12:16], bytes(4))
        self.assertNotIn(b"ABC123", limpio)
        self.assertEqual(sum(limpio) % 256, 0)


class TestAnEdidStays(unittest.TestCase):
    """An EDID goes into the dump with only its serial covered, not taken
    out: a TV's was, as its «no number» (01 01 01 01) was taken for a
    serial and found in the EDID's unused standard timings."""

    def _dumped(self, raw: bytes):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        edid = root / "sys/devices/pci0000:00/0000:00:02.0/drm/card1/card1-HDMI-A-1/edid"
        edid.parent.mkdir(parents=True)
        edid.write_bytes(raw)
        cleaner = volcar._Anonymizer(root, {})
        cleaner.clean_contents()
        return edid.read_bytes(), volcar.found_in(root, cleaner.secrets, cleaner.raw_secrets,
                                                 own={})

    def _with_serial(self, raw: bytes, number: bytes, unused_timings: bool) -> bytes:
        block = bytearray(raw[:128])
        block[12:16] = number
        if unused_timings:
            # The last two standard timings unused, as most TVs leave them.
            block[50:54] = b"\x01\x01\x01\x01"
        block[127] = (-sum(block[:127])) % 256
        return bytes(block) + raw[128:]

    def test_every_real_edid_with_any_number(self):
        from silux import edid
        fixtures = pathlib.Path(__file__).parent / "fixtures" / "edid"
        for source in sorted(fixtures.glob("*.bin")):
            for number, unused in ((b"\x01\x01\x01\x01", True), (b"\x01\x01\x01\x01", False),
                                   (bytes(4), True), (b"\x8a\x3b\x01\x00", True)):
                with self.subTest(source.name, number=number.hex(), unused=unused):
                    raw = self._with_serial(source.read_bytes(), number, unused)
                    clean, findings = self._dumped(raw)
                    self.assertEqual(findings, [])
                    self.assertEqual(clean[12:16], bytes(4))
                    self.assertEqual(sum(clean[:128]) % 256, 0)
                    # Only the serial changed: the rest reads the same.
                    before, after = edid.parse(raw), edid.parse(clean)
                    self.assertEqual((after.model, after.native_width, after.width_mm),
                                     (before.model, before.native_width, before.width_mm))
                    self.assertEqual(clean[128:], raw[128:])

    def test_a_text_serial_is_looked_for_elsewhere(self):
        fixtures = pathlib.Path(__file__).parent / "fixtures" / "edid"
        block = bytearray((fixtures / "lg-27gl850-144hz.bin").read_bytes()[:128])
        block[90:108] = b"\x00\x00\x00\xff\x00" + b"SN12AB34567\n "
        block[127] = (-sum(block[:127])) % 256
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        (root / "edid").write_bytes(bytes(block))
        (root / "nota").write_text("SN12AB34567\n")
        cleaner = volcar._Anonymizer(root, {})
        cleaner.clean_contents()
        self.assertNotIn(b"SN12AB34567", (root / "edid").read_bytes())
        found = volcar.found_in(root, cleaner.secrets, cleaner.raw_secrets, own={})
        self.assertEqual([path for path, _kind, _what in found], ["nota"])


class TestWhatIsPluggedIntoUsb(unittest.TestCase):
    """Of a USB device its vendor:product ids and the names it writes stay,
    which name the model (the author's decision); its serial is zeroed. The
    privacy checker finds nothing left."""

    def test_its_ids_and_names_stay_and_its_serial_goes(self):
        import sys
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
        from tools import comprobar_privacidad
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        device = root / "sys/devices/pci0000:00/0000:00:14.0/usb1/1-3"
        device.mkdir(parents=True)
        files = {"idVendor": "0bda\n", "idProduct": "818b\n", "product": "802.11n NIC\n",
                 "manufacturer": "Realtek\n", "serial": "00E04C0001\n"}
        for name, text in files.items():
            (device / name).write_text(text)
        where = lambda path: f"tests/fixtures/equipos/x/{path.relative_to(root)}"
        before = [f for path in sorted(device.iterdir())
                  for f in comprobar_privacidad._en_un_volcado(path, where(path))]
        self.assertEqual(len(before), 1)          # the serial
        cleaner = volcar._Anonymizer(root, {})
        cleaner.clean_contents()
        self.assertEqual(sorted(p.name for p in device.iterdir()),
                         ["idProduct", "idVendor", "manufacturer", "product", "serial"])
        self.assertEqual((device / "product").read_text(), "802.11n NIC\n")
        self.assertFalse((device / "serial").read_text().strip("0\n"))
        after = [f for path in sorted(device.iterdir())
                 for f in comprobar_privacidad._en_un_volcado(path, where(path))]
        self.assertEqual(after, [])
        self.assertEqual(volcar.found_in(root, cleaner.secrets, cleaner.raw_secrets, own={}), [])

    def test_a_serial_padded_with_nul_is_looked_for_without_them(self):
        # A USB bridge pads its SCSI serial with NUL bytes. Kept with them,
        # the number written elsewhere without them wasn't looked for, and a
        # serial already zeroed (a dump dumped again, or a bridge that writes
        # zeros) was taken for one and its file went from the dump.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        disks = root / "sys/devices/pci0000:00/0000:00:14.0/usb1/1-3/1-3:1.0/host9/target9:0:0"
        for name, serial in (("9:0:0:0", "A1B2C3D4E5F6"), ("9:0:0:1", "000000000000")):
            (disks / name).mkdir(parents=True)
            (disks / name / "serial").write_bytes(serial.encode() + b"\0\0\0\0\n")
        cleaner = volcar._Anonymizer(root, {})
        cleaner.clean_contents()
        self.assertEqual(cleaner.secrets, {"A1B2C3D4E5F6": "serial"})
        for name in ("9:0:0:0", "9:0:0:1"):
            self.assertEqual((disks / name / "serial").read_bytes(), b"0" * 12 + b"\0\0\0\0\n")

    def test_the_usb_ids_answer_is_recorded(self):
        from unittest import mock
        from silux import sysroot, usbids
        sysroot.start_recording()
        try:
            with mock.patch.object(usbids, "_lookup", return_value=("Realtek", "RTL8192EU")):
                self.assertEqual(usbids.lookup(0x0BDA, 0x818B), ("Realtek", "RTL8192EU"))
        finally:
            recorded = sysroot.recorded_data()
        self.assertEqual(recorded, {"usbids": {"0bda:818b": ["Realtek", "RTL8192EU"]}})


class TestLaComprobacionFinal(unittest.TestCase):

    def test_encuentra_un_dato_sustituido_y_unos_bytes_crudos(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = pathlib.Path(tmp)
            (raiz / "texto").write_text("gateway 203.0.113.7\n")
            (raiz / "binario").write_bytes(b"\x00\x01\xe9\x02\xe4\xc8\x00")
            self.assertEqual(volcar.check(raiz, set()), [])
            hallazgos = volcar.check(raiz, {"203.0.113.7"}, frozenset({b"\xe9\x02\xe4\xc8"}))
            self.assertEqual(len(hallazgos), 2, hallazgos)

    def test_una_direccion_de_verdad_no_pasa_y_el_bucle_local_si(self):
        def foto(*interfaces):
            return Snapshot(monotonic_ns=0, cpu=CpuInfo(), network=tuple(interfaces))

        local = NetworkInterface(name="lo", kind="loopback", ipv4="127.0.0.1",
                                 mac="00:00:00:00:00:00", ipv6=("::1",))
        self.assertEqual(volcar._what_anonymize_would_cover(foto(local)), [])
        casa = NetworkInterface(name="enp1s0", ipv4="198.51.100.20", mac=privacidad.MAC)
        self.assertEqual(volcar._what_anonymize_would_cover(foto(local, casa)),
                         ["network[1].ipv4"])


class TestLasDireccionesDeProc(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.limpio = volcar._Anonymizer(pathlib.Path(tmp.name), {})

    def test_la_puerta_de_enlace_de_proc_net_route(self):
        texto = ("Iface\tDestination\tGateway \tFlags\n"
                 "enp1s0\t00000000\t0100A8C0\t0003\n"
                 "enp1s0\t0000A8C0\t00000000\t0001\n")
        salida = self.limpio._network_path(texto)
        self.assertNotIn("0100A8C0", salida)
        self.assertNotIn("0000A8C0", salida)
        self.assertIn(volcar._ipv4_hex(privacidad.GATEWAY), salida)
        self.assertIn("0100A8C0", self.limpio.secrets)

    def test_whoever_built_the_kernel(self):
        # /proc/version names the builder: a list address in Debian, and
        # in a kernel someone compiled at home, theirs.
        # Split so that the privacy checker does not find it here.
        builder = "debian-kernel" + "@" + "lists.debian.org"
        texto = (f"Linux version 6.12.117+deb13-amd64 ({builder}) "
                 "(x86_64-linux-gnu-gcc-14 (Debian 14.2.0-19) 14.2.0) #1 SMP\n")
        salida = self.limpio._replace_text(texto)
        self.assertNotIn(builder, salida)
        self.assertIn("(usuario@example.org) (x86_64-linux-gnu-gcc-14", salida)
        self.assertIn(builder, self.limpio.secrets)

    def test_ipv6_menos_el_bucle_local(self):
        bucle = "0" * 31 + "1"
        texto = (f"fe800000000000000000000000000001 02 40 20 80 enp1s0\n"
                 f"{bucle} 01 80 10 80 lo\n")
        salida = self.limpio._ipv6(texto)
        self.assertNotIn("fe80", salida)
        self.assertIn(bucle, salida)

    def test_los_montajes_de_alguien(self):
        texto = ("/dev/sda2 / btrfs rw 0 0\n"
                 "/dev/sdb1 /run/media/ana/Fotos\\040viejas ext4 rw 0 0\n")
        salida = self.limpio._mounts(texto)
        self.assertIn(" / btrfs", salida)
        self.assertIn("/media/unidad1", salida)
        self.assertNotIn("ana", salida)

    def test_de_los_montajes_solo_queda_lo_que_es_de_un_disco(self):
        # Lo demás no lo lee nadie y lleva lo que hay abierto en la sesión:
        # el AppImage que se está usando, los contenedores, el usuario.
        texto = ("/dev/sda2 / btrfs rw 0 0\n"
                 "tmpfs /run/user/1000 tmpfs rw,uid=1000 0 0\n"
                 "Juego.AppImage /tmp/.mount_JuegoAbC fuse.Juego.AppImage ro,user_id=1000 0 0\n"
                 "overlay /var/lib/docker/rootfs/overlayfs/0123abcd overlay rw 0 0\n")
        self.assertEqual(self.limpio._mounts(texto), "/dev/sda2 / btrfs rw 0 0\n")

    def test_los_montajes_se_tapan_donde_estan_de_verdad(self):
        # /proc/mounts es un enlace a self/mounts: el archivo que se copia
        # está en otro sitio, y hay que reconocerlo ahí.
        proc = self.limpio.target / "proc"
        (proc / "self").mkdir(parents=True)
        (proc / "self" / "mounts").write_text(
            "/dev/sda2 / btrfs rw 0 0\n/dev/sdb1 /mnt/datos ext4 rw 0 0\n")
        (proc / "mounts").symlink_to("self/mounts")
        self.limpio.clean_contents()
        salida = (proc / "mounts").read_text()
        self.assertNotIn("datos", salida)
        self.assertIn("/dev/sdb1 /media/unidad1 ext4", salida)

    def test_a_mount_has_the_same_substitute_in_mounts_and_statvfs(self):
        # A desktop's second disk was /media/unidad1 in mounts and unidad2 in
        # statvfs: its path held something the text cover changes, and
        # statvfs was numbered after it. Replayed, the disk had no numbers.
        punto = f"{self.limpio.home}/discos/datos"
        self.limpio.recording = {"statfs": {"/": [1, 2, 3, 4], punto: [5, 6, 7, 8]}}
        salida = self.limpio._mounts(f"/dev/sda2 / btrfs rw 0 0\n/dev/sdb1 {punto} ext4 rw 0 0\n")
        self.assertIn("/dev/sdb1 /media/unidad1 ext4", salida)
        self.assertEqual(self.limpio.clean_recording()["statfs"],
                         {"/": [1, 2, 3, 4], "/media/unidad1": [5, 6, 7, 8]})

    def test_a_disk_mounted_by_any_link_to_it(self):
        # Only a UUID of 36 characters was one: a FAT volume's, an NTFS' and
        # an MBR partition's went out as they are.
        whole = "0f1e2d3c" + "-aaaa-4bbb-8ccc-0123456789ab"
        links = ("by-label/Fotos", "by-uuid/7A3C-9E1B", "by-uuid/5E3C1A7B3C1A4F2D",
                 "by-partuuid/9c7e41d2-03", "by-id/ata-X_123", "by-loop-ref/Fotos",
                 "by-path/pci-0000:00:17.0-ata-1-part2", f"by-uuid/{whole}")
        given = [self.limpio._disk_link(f"/dev/disk/{link}") for link in links]
        self.assertEqual(given, [
            "/dev/disk/by-label/disco1", "/dev/disk/by-uuid/disco2", "/dev/disk/by-uuid/disco3",
            "/dev/disk/by-partuuid/disco4", "/dev/disk/by-id/disco5",
            "/dev/disk/by-loop-ref/disco6",
            # Where it is plugged; and the one the rule for UUIDs numbers.
            "/dev/disk/by-path/pci-0000:00:17.0-ata-1-part2", f"/dev/disk/by-uuid/{whole}"])
        self.assertEqual([self.limpio._disk_link(link) for link in given], given)

    def test_a_volume_mounted_by_its_name(self):
        text = ("/dev/mapper/cryptroot / btrfs rw,subvol=/@ 0 0\n"
                "/dev/mapper/mi--grupo-fotos /srv btrfs rw,subvol=/@fotos/@home 0 0\n"
                "/dev/mi-grupo/fotos /opt ext4 rw 0 0\n"
                "/dev/md_fotos1 /var ext4 rw 0 0\n/dev/ubuntu-vg/ubuntu-lv /home ext4 rw 0 0\n")
        self.assertEqual(self.limpio._mounts(text), (
            "/dev/mapper/cryptroot / btrfs rw,subvol=/@ 0 0\n"
            "/dev/mapper/volumen1-volumen2 /srv btrfs rw,subvol=/volumen3/@home 0 0\n"
            "/dev/volumen1/volumen2 /opt ext4 rw 0 0\n"
            "/dev/md_volumen4 /var ext4 rw 0 0\n/dev/ubuntu-vg/ubuntu-lv /home ext4 rw 0 0\n"))

    def test_a_subvolume_with_any_sign_in_its_name(self):
        # btrfs writes it last, to the end of the field, with only the spaces
        # escaped: cut at a sign, the rest of the name stayed.
        for name in ("L'Zorro", "Fotos\\040(Zorro)\\040Dos", "a,Zorro", "a;Zorro", '"Zorro"',
                     "@home,Zorro", "a/L'Zorro"):
            with self.subTest(name=name):
                line = f"/dev/sda2 /srv btrfs rw,subvolid=257,subvol=/{name} 0 0\n"
                clean = self.limpio._mounts(line)
                self.assertRegex(clean, r"^/dev/sda2 /srv btrfs rw,subvolid=257,"
                                        r"subvol=/volumen\d+(?:/volumen\d+)? 0 0\n$")
                self.assertEqual(self.limpio._mounts(clean), clean)

    def test_a_swap_file_goes_by_its_disks_number(self):
        proc = self.limpio.target / "proc"
        (proc / "self").mkdir(parents=True)
        (proc / "self/mounts").write_text(
            "/dev/sda2 / btrfs rw 0 0\n/dev/sdb1 /mnt/Mis\\040fotos ext4 rw 0 0\n")
        head = "Filename\t\t\t\tType\t\tSize\t\tUsed\t\tPriority\n"
        (proc / "swaps").write_text(
            head + "/mnt/Mis\\040fotos/swapfile                file\t\t4\t0\t-2\n"
            "/run/media/ana/Fotos/swapfile\\040(deleted) file\t\t4\t0\t-3\n"
            "/swapfile                               file\t\t4\t0\t-4\n"
            "/dev/zram0                              partition\t4\t0\t100\n")
        self.limpio.clean_contents()
        self.assertEqual((proc / "swaps").read_text(), (
            head + "/media/unidad1/swapfile                file\t\t4\t0\t-2\n"
            "/run/media/…/swapfile\\040(deleted) file\t\t4\t0\t-3\n"
            "/swapfile                               file\t\t4\t0\t-4\n"
            "/dev/zram0                              partition\t4\t0\t100\n"))


class TestLasFuentesAlternativas(unittest.TestCase):
    """El proveedor se queda con la primera fuente de frecuencia que contesta,
    y las demás no las abre: sin ellas en el volcado no se puede probar qué
    pasa en un kernel que no tiene la primera."""

    def test_con_una_fuente_van_las_demas_del_mismo_hilo(self):
        from silux.providers.sysfs_cpu import FREQUENCY_SOURCES

        carpeta = "/sys/devices/system/cpu/cpu3/cpufreq"
        leidos = {f"{carpeta}/{FREQUENCY_SOURCES[0]}", "/proc/stat"}
        self.assertEqual(volcar._alternatives(leidos),
                         {f"{carpeta}/{fuente}" for fuente in FREQUENCY_SOURCES})


class TestLasInterfacesEnSerie(unittest.TestCase):
    """Docker crea un puente por red y un `veth` por contenedor: con una de
    cada basta para ver cómo las trata la página de Red."""

    def test_queda_una_de_cada_familia_y_las_demas_enteras(self):
        nombres = ["lo", "enp5s0", "enp6s0", "docker0", "virbr0", "tailscale0",
                   "br-0123456789ab", "br-ba9876543210", "veth0a1b2c3", "veth4d5e6f7",
                   "veth8091a2b"]
        self.assertEqual(volcar._extra_in_series(nombres),
                         {"br-ba9876543210", "veth4d5e6f7", "veth8091a2b"})

    def test_proxmox_one_of_each_family_too(self):
        # On a Linux bridge, two VMs with the firewall on (a tap, a bridge and
        # a veth pair per card) and a container with two cards; on an Open
        # vSwitch bridge, two VMs with the firewall on (a tap, a bridge and an
        # internal port). And a Docker container beside them.
        nombres = ["lo", "enp2s0", "vmbr0", "vmbr0v20", "vmbr1", "docker0", "veth1a2b3c4",
                   "tap100i0", "fwbr100i0", "fwln100i0", "fwpr100p0",
                   "tap101i0", "fwbr101i0", "fwln101i0", "fwpr101p0",
                   "veth102i0", "veth102i1",
                   "tap103i0", "fwbr103i0", "fwln103o0",
                   "tap104i0", "fwbr104i0", "fwln104o0"]
        self.assertEqual(volcar._extra_in_series(nombres),
                         {"tap101i0", "tap103i0", "tap104i0", "fwbr101i0", "fwbr103i0",
                          "fwbr104i0", "fwln101i0", "fwln104o0", "fwpr101p0", "veth102i1"})

    def test_lo_que_sobra_desaparece_de_todas_partes(self):
        with tempfile.TemporaryDirectory(prefix=volcar.WORK_PREFIXES[0]) as tmp:
            raiz = pathlib.Path(tmp)
            nombres = ("docker0", "br-0123456789ab", "br-ba9876543210",
                       "veth0a1b2c3", "veth4d5e6f7")
            (raiz / "sys/class/net").mkdir(parents=True)
            for nombre in nombres:
                carpeta = raiz / "sys/devices/virtual/net" / nombre
                (carpeta / "statistics").mkdir(parents=True)
                (carpeta / "mtu").write_text("1500\n")
                (raiz / "sys/class/net" / nombre).symlink_to(
                    f"../../devices/virtual/net/{nombre}")
            red = raiz / "proc/self/net"
            red.mkdir(parents=True)
            (red / "route").write_text(
                "Iface\tDestination\tGateway\n"
                + "".join(f"{n}\t000011AC\t00000000\n" for n in nombres))
            (red / "if_inet6").write_text(
                "".join(f"fe80000000000000000000000000000{i} 0{i} 40 20 80 {n}\n"
                        for i, n in enumerate(nombres)))
            grabado = {"ioctl_red": {f"{n}:0x8915": "198.51.100.1" for n in nombres}}
            limpio = volcar._Anonymizer(raiz, grabado)

            self.assertEqual(limpio.drop_serial_interfaces(), 2)

            quedan = {"docker0", "br-0123456789ab", "veth0a1b2c3"}
            self.assertEqual({e.name for e in (raiz / "sys/class/net").iterdir()}, quedan)
            self.assertEqual({e.name for e in (raiz / "sys/devices/virtual/net").iterdir()},
                             quedan)
            for archivo in ("route", "if_inet6"):
                texto = (red / archivo).read_text()
                self.assertNotIn("br-ba9876543210", texto)
                self.assertNotIn("veth4d5e6f7", texto)
                self.assertIn("veth0a1b2c3", texto)
            self.assertIn("Iface", (red / "route").read_text())
            self.assertEqual({c.partition(":")[0] for c in limpio.recording["ioctl_red"]}, quedan)


class TestUnaInterfazConNombrePropio(unittest.TestCase):
    """Una interfaz de WireGuard llamada como su dueño sale en más sitios que
    su carpeta: también en las tablas de `/proc/net`."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = pathlib.Path(tmp.name)
        (self.raiz / "sys/class/net").mkdir(parents=True)
        for nombre in ("enp1s0", "AnaPC_wg0"):
            carpeta = self.raiz / "sys/devices/virtual/net" / nombre
            carpeta.mkdir(parents=True)
            (carpeta / "mtu").write_text("1420\n")
            (self.raiz / "sys/class/net" / nombre).symlink_to(
                f"../../devices/virtual/net/{nombre}")
        self.red = self.raiz / "proc/self/net"
        self.red.mkdir(parents=True)
        (self.red / "route").write_text(
            "Iface\tDestination\tGateway\n"
            "enp1s0\t00000000\t0100A8C0\n"
            "AnaPC_wg0\t0000080A\t00000000\n")
        (self.red / "if_inet6").write_text(
            "fe800000000000000000000000000001 03 40 20 80 AnaPC_wg0\n")
        self.limpio = volcar._Anonymizer(self.raiz, {})
        self.limpio.clean_contents()
        self.limpio.rename_interfaces()

    def test_no_queda_en_las_tablas_de_proc_net(self):
        for tabla in ("route", "if_inet6"):
            texto = (self.red / tabla).read_text()
            self.assertNotIn("AnaPC_wg0", texto, tabla)
            self.assertIn(privacidad.INTERFACE.format(1), texto, tabla)
        self.assertIn("enp1s0", (self.red / "route").read_text())

    def test_y_la_comprobacion_final_lo_busca_en_cada_byte(self):
        # Que un archivo nuevo lleve el nombre y nadie lo sustituya tiene que
        # parar el volcado, no depender de que alguien se acuerde de taparlo.
        self.assertEqual(volcar.check(self.raiz, self.limpio.secrets), [])
        (self.raiz / "proc/self/net/dev").write_text("AnaPC_wg0: 0 0\n")
        hallazgos = volcar.check(self.raiz, self.limpio.secrets)
        self.assertEqual(len(hallazgos), 1, hallazgos)
        self.assertIn("proc/self/net/dev", hallazgos[0])

    def test_the_second_reading_too(self):
        # Recorded as text after a line break: in the JSON the name follows
        # «\n», and covering it there as a whole word missed it.
        recording = {
            "segunda_lectura": {"/proc/self/net/dev": "Inter-| Receive\n"
                                "enp1s0: 1 2\nAnaPC_wg0: 3 4\n"},
            "ioctl_red": {"AnaPC_wg0:0x8933": "7"},
            "ethtool": {"AnaPC_wg0": 1000},
        }
        # The same cleaner, as the dumper runs it: after the folders' renaming.
        self.limpio.recording = recording
        clean = self.limpio.clean_recording()
        self.assertNotIn("AnaPC_wg0", json.dumps(clean))
        self.assertIn("\ninterfaz1: 3 4\n", clean["segunda_lectura"]["/proc/self/net/dev"])
        self.assertEqual(clean["ioctl_red"], {"interfaz1:0x8933": "7"})
        self.assertEqual(clean["ethtool"], {"interfaz1": 1000})

    def test_and_the_check_looks_inside_a_json(self):
        (self.raiz / sysroot.RECORDING_FILE).write_text(
            json.dumps({"segunda_lectura": {"/proc/self/net/dev": "x\nAnaPC_wg0: 0 0\n"}}))
        hallazgos = volcar.check(self.raiz, self.limpio.secrets)
        self.assertEqual(len(hallazgos), 1, hallazgos)
        self.assertIn(sysroot.RECORDING_FILE, hallazgos[0])


class TestEachCardItsOwnAddress(unittest.TestCase):
    """Two network cards came out of the annex with one substitute address
    between them, while the report gave each its own."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        (self.root / "sys/class/net").mkdir(parents=True)
        for name, mac in (("wlp0s20f3", "00:00:5e:00:53:01"), ("enp7s0", "00:00:5e:00:53:02"),
                          ("lo", "00:00:00:00:00:00")):
            folder = self.root / "sys/devices/pci0000:00/net" / name
            folder.mkdir(parents=True)
            (folder / "address").write_text(mac + "\n")
            (self.root / "sys/class/net" / name).symlink_to(f"../../devices/pci0000:00/net/{name}")
        uevent = self.root / "sys/devices/pci0000:00/net/wlp0s20f3/uevent"
        uevent.write_text("INTERFACE=wlp0s20f3\nADDRESS=00:00:5e:00:53:01\n")
        self.clean = volcar._Anonymizer(self.root, {})
        self.clean.clean_contents()

    def _address(self, name):
        return (self.root / "sys/class/net" / name / "address").read_text().strip()

    def test_numbered_as_the_report_numbers_them(self):
        # By interface name, as `privacidad` numbers the snapshot's.
        self.assertEqual(self._address("enp7s0"), privacidad.fake_mac(0))
        self.assertEqual(self._address("wlp0s20f3"), privacidad.fake_mac(1))
        self.assertEqual(self._address("lo"), "00:00:00:00:00:00")

    def test_the_same_address_elsewhere_gets_the_same_substitute(self):
        uevent = (self.root / "sys/class/net/wlp0s20f3/uevent").read_text()
        self.assertIn(f"ADDRESS={privacidad.fake_mac(1)}", uevent)
        self.assertEqual(volcar.check(self.root, self.clean.secrets), [])


class TestAnNvidiaCard(unittest.TestCase):
    """The first annex of the prueba2, from a laptop with an RTX 4050, did not
    come out: «anonimizar todavía encuentra qué tapar: gpus». NVML's UUID
    («GPU-» and a UUID) had its UUID zeroed by the dumper, and anonimizar
    still covered the rest. Any machine with an awake NVIDIA had no annex."""

    UUID = "GPU-5c2b6d0e-8f41-4a7d-b3e9-1f0c2a7d9e64"

    def _dump_with_the_card(self, tmp):
        import dataclasses
        import json
        import shutil
        from silux import nvml
        work = pathlib.Path(tmp) / "equipo"
        shutil.copytree(EQUIPOS / "qemu-kvm", work, symlinks=True)
        grabado = json.loads((work / "grabado.json").read_text())
        # As the NVIDIA provider records it: a dict per card, without serial.
        card = nvml.NvidiaGpu(
            pci_slot="0000:01:00.0", name="NVIDIA GeForce RTX 4050 Laptop GPU",
            vbios="95.07.2E.00.44", driver_version="550.163.01", uuid=self.UUID,
            cuda_cores=2560, memory_total_bytes=6 << 30, memory_bus_bits=96,
            power_cap_w=60.0, link_generation=1, link_width=8)
        nvml_recorded = {"abierta": True,
                         "tarjetas": [dict(dataclasses.asdict(card), serial=None,
                                           throttle_reasons=[])]}
        # Only NVML's goes through the dumper's cleaning: the rest of this
        # dump was cleaned when it was made.
        limpio = volcar._Anonymizer(work, {"nvml": nvml_recorded})
        grabado["nvml"] = limpio.clean_recording()["nvml"]
        (work / "grabado.json").write_text(json.dumps(grabado, indent=1))
        return work, limpio

    def test_its_uuid_is_covered_and_the_check_finds_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            work, limpio = self._dump_with_the_card(tmp)
            photo = volcar.snapshot_of(work)
            self.assertIn("NVIDIA GeForce RTX 4050 Laptop GPU", [g.name for g in photo.gpus])
            self.assertEqual(volcar._what_anonymize_would_cover(photo), [])
            self.assertNotIn(self.UUID[4:], (work / "grabado.json").read_text())
            self.assertEqual(volcar.check(work, limpio.secrets), [])
            # And found anywhere else it went, byte by byte.
            (work / "proc" / "uuid-de-mas").write_text(self.UUID)
            self.assertTrue(volcar.check(work, limpio.secrets))

    def test_what_is_left_is_said_by_its_field_and_not_its_value(self):
        from silux.model import Gpu
        photo = Snapshot(monotonic_ns=0, cpu=CpuInfo(), gpus=(Gpu(name="x"), Gpu(unique_id=self.UUID)))
        quedan = volcar._what_anonymize_would_cover(photo)
        self.assertEqual(quedan, ["gpus[1].unique_id"])
        self.assertNotIn(self.UUID, " ".join(quedan))


class TestWhatPathlibLists(unittest.TestCase):
    """The providers list and look with pathlib. In Python 3.10 pathlib keeps
    its own `os.listdir` and `os.stat` (`_NormalAccessor`), taken when it is
    imported: the compat AppImage's annex lacked `/sys/bus/i2c/devices`,
    where the memory provider looks for the SPD chips."""

    def test_a_listed_folder_and_a_looked_at_file_are_noted(self):
        from silux import sysroot
        with arbol({"/sys/bus/i2c/devices/0-0050/name": "ee1004\n"}):
            with volcar._noting() as (_leidos, listados, mirados):
                carpeta = pathlib.Path(sysroot.path("/sys/bus/i2c/devices"))
                [entrada.name for entrada in carpeta.iterdir()]
                (carpeta / "0-0050" / "eeprom").exists()
        self.assertIn("/sys/bus/i2c/devices", listados)
        self.assertIn("/sys/bus/i2c/devices/0-0050/eeprom", mirados)

    def test_and_what_wakes_a_sleeping_card_is_not_read_with_it_either(self):
        # Path.read_text opened with that kept io.open: past the guard, the
        # compat's annex would wake a laptop's sleeping card.
        from silux import sysroot
        with _montado():
            dormidas = volcar._SleepingCards()
            with volcar._noting() as (leidos, _listados, _mirados), \
                    volcar._without_waking(dormidas):
                enlace = pathlib.Path(sysroot.path(f"{GRAFICA}/current_link_speed"))
                with self.assertRaises(FileNotFoundError):
                    enlace.read_text()
                self.assertEqual(pathlib.Path(sysroot.path(f"{GRAFICA}/vendor")).read_text(),
                                 "0x1002\n")
        self.assertIn(f"{GRAFICA}/vendor", leidos)

    def test_a_program_still_answers_beside_a_sleeping_card(self):
        """`subprocess` opens its pipes by number, with `io.open`: the guard
        took the number for a path and raised TypeError, and with a sleeping
        card the annex lost systemd, the kernel's log and modinfo (an
        all-in-one's report, December 2026)."""
        import subprocess
        import sys
        with _montado():
            with volcar._without_waking(volcar._SleepingCards()):
                run = subprocess.run([sys.executable, "-c", "print('ok')"],
                                     capture_output=True, text=True, timeout=30)
        self.assertEqual(run.stdout, "ok\n")


class TestAUsbMaker(unittest.TestCase):
    """A USB device's maker and model stay in the dump and aren't looked for
    as secrets: they name the model, and a card reader's «Generic» or a
    network adapter's «Realtek» are also the sound card's and the codec's."""

    def test_it_stays_and_is_not_looked_for_elsewhere(self):
        for fabricante, modelo, sonido in (
                ("Generic", "USB3.0-CRW", "Codec: Generic HDMI\n"),
                ("Realtek", "USB 10/100/1000 LAN", "Codec: Realtek ALC1220\n")):
            with self.subTest(fabricante=fabricante), tempfile.TemporaryDirectory() as tmp:
                raiz = pathlib.Path(tmp)
                aparato = raiz / "sys/devices/pci0000:00/0000:00:08.1/usb1/1-3"
                aparato.mkdir(parents=True)
                (aparato / "manufacturer").write_text(fabricante + "\n")
                (aparato / "product").write_text(modelo + "\n")
                (raiz / "proc/asound/card0").mkdir(parents=True)
                (raiz / "proc/asound/card0/codec#0").write_text(sonido)
                limpio = volcar._Anonymizer(raiz, {})
                limpio.clean_contents()
                self.assertEqual((aparato / "manufacturer").read_text(), fabricante + "\n")
                self.assertEqual((aparato / "product").read_text(), modelo + "\n")
                self.assertEqual(volcar.check(raiz, limpio.secrets), [])
                self.assertNotIn(modelo, limpio.secrets)


class TestLosMontajesEnLaComprobacionFinal(unittest.TestCase):

    @staticmethod
    def _foto(*puntos):
        particiones = tuple(Partition(name=f"sda{n}", mountpoint=punto)
                            for n, punto in enumerate(puntos, 1))
        return Snapshot(monotonic_ns=0, cpu=CpuInfo(),
                        disks=(Disk(name="sda", partitions=particiones),))

    def test_un_montaje_de_alguien_no_pasa(self):
        self.assertEqual(volcar._what_anonymize_would_cover(self._foto("/", "/mnt/datos")),
                         ["disks[0].partitions[1].mountpoint"])

    def test_uno_ya_sustituido_pasa_lleve_el_numero_que_lleve(self):
        # anonimizar numera por el orden de los discos y el volcado por el de
        # /proc/mounts: que no coincidan no es que quede algo por tapar.
        self.assertEqual(
            volcar._what_anonymize_would_cover(self._foto("/", "/media/unidad3", "/media/unidad2")),
            [])

    def test_un_numero_de_serie_sigue_sin_pasar(self):
        foto = Snapshot(monotonic_ns=0, cpu=CpuInfo(),
                        disks=(Disk(name="sda", serial="S4EWNX0M123456"),))
        self.assertEqual(volcar._what_anonymize_would_cover(foto), ["disks[0].serial"])




# Una RX 9070 XT tal como la publica el 5800X3D volcado: el puerto raíz, el
# conmutador que lleva la tarjeta dentro (subida y bajada), la gráfica y su
# audio HDMI en la misma ranura. Los valores son los de ese volcado. Lo que
# cambia es el estado de energía, que vale lo que el kernel escribe cuando la
# tarjeta duerme: `suspended` (Documentation/ABI/testing/sysfs-devices-power)
# y `D3cold` (Documentation/ABI/testing/sysfs-bus-pci, `power_state`, 5.11).
PUERTO = "/sys/devices/pci0000:00/0000:00:03.1"
SUBIDA = f"{PUERTO}/0000:0a:00.0"
BAJADA = f"{SUBIDA}/0000:0b:00.0"
GRAFICA = f"{BAJADA}/0000:0c:00.0"
AUDIO = f"{BAJADA}/0000:0c:00.1"


def _equipo_con_dedicada(estado: str, power_state: str):
    archivos = {}
    for puente in (PUERTO, SUBIDA, BAJADA):
        archivos.update({f"{puente}/class": "0x060400\n",
                         f"{puente}/current_link_speed": "16.0 GT/s PCIe\n",
                         f"{puente}/current_link_width": "16\n"})
    archivos.update({
        f"{GRAFICA}/vendor": "0x1002\n", f"{GRAFICA}/device": "0x7550\n",
        f"{GRAFICA}/class": "0x030000\n",
        f"{GRAFICA}/power/runtime_status": f"{estado}\n",
        f"{GRAFICA}/power_state": f"{power_state}\n",
        f"{GRAFICA}/power/control": "auto\n",
        f"{GRAFICA}/current_link_speed": "32.0 GT/s PCIe\n",
        f"{GRAFICA}/current_link_width": "16\n",
        f"{GRAFICA}/max_link_speed": "32.0 GT/s PCIe\n",
        f"{GRAFICA}/gpu_busy_percent": "0\n",
        f"{GRAFICA}/hwmon/hwmon3/name": "amdgpu\n",
        f"{GRAFICA}/hwmon/hwmon3/temp1_input": "38000\n",
        f"{AUDIO}/vendor": "0x1002\n", f"{AUDIO}/class": "0x040300\n",
        f"{AUDIO}/current_link_speed": "32.0 GT/s PCIe\n",
    })
    return archivos


@contextlib.contextmanager
def _montado(estado="suspended", power_state="D3cold"):
    with arbol(_equipo_con_dedicada(estado, power_state),
               carpetas=[f"{GRAFICA}/drm/card1", f"{GRAFICA}/drm/renderD128"]) as raiz:
        # Los enlaces que pone el núcleo de dispositivos: el del bus
        # (drivers/base/bus.c, `bus_add_device`), el de cada clase y el
        # `device` de vuelta (drivers/base/core.c, `device_add_class_symlinks`).
        enlaces = {
            "/sys/class/drm/card1": f"../..{GRAFICA[4:]}/drm/card1",
            f"{GRAFICA}/drm/card1/device": "../../../0000:0c:00.0",
            "/sys/class/hwmon/hwmon3": f"../..{GRAFICA[4:]}/hwmon/hwmon3",
            f"{GRAFICA}/hwmon/hwmon3/device": "../../../0000:0c:00.0",
        }
        for ranura, carpeta in (("0000:00:03.1", PUERTO), ("0000:0a:00.0", SUBIDA),
                                ("0000:0b:00.0", BAJADA), ("0000:0c:00.0", GRAFICA),
                                ("0000:0c:00.1", AUDIO)):
            enlaces[f"/sys/bus/pci/devices/{ranura}"] = f"../../..{carpeta[4:]}"
        for enlace, destino in enlaces.items():
            camino = raiz / enlace.lstrip("/")
            camino.parent.mkdir(parents=True, exist_ok=True)
            camino.symlink_to(destino)
        yield raiz


class TestUnaGraficaDormidaSeQuedaDormida(unittest.TestCase):
    """B-1: volcar un portátil no puede despertar la dedicada que duerme.

    Desde 6.18 leer `current_link_speed` la saca de D3cold
    (`pci_config_pm_runtime_get()`), y el volcado grabaría una tarjeta
    encendida por la herramienta.
    """

    def test_se_ve_dormida_por_cualquiera_de_los_dos_archivos(self):
        for estado, power_state in (("suspended", "D3cold"), ("suspended", "D0"),
                                    ("active", "D3hot")):
            with self.subTest(estado=estado, power_state=power_state), \
                    _montado(estado, power_state):
                self.assertEqual(volcar._SleepingCards().asleep, ["0000:0c:00.0"])
        with _montado("active", "D0"):
            self.assertFalse(volcar._SleepingCards())

    def test_its_hdmi_codec_s_name_is_read_and_nothing_else_of_it(self):
        # The name is held in the codec's structure (CODEC_ATTR_STR,
        # sound/hda/core/sysfs.c) and read without waking it; the window
        # reads it, and the dump has to give the same. A codec is one by its
        # bus link, not by its folder's name.
        with _montado() as raiz:
            codec = raiz / f"{AUDIO}/hdaudioC1D0".lstrip("/")
            (codec / "widgets/02").mkdir(parents=True)
            for name, text in (("vendor_name", "ATI\n"), ("chip_name", "R6xx HDMI\n"),
                               ("widgets/02/pin_cfg", "0x185600f0\n")):
                (codec / name).write_text(text)
            (raiz / "sys/bus/hdaudio").mkdir(parents=True)
            (codec / "subsystem").symlink_to("../../../../../../../bus/hdaudio")
            # The same names on something that isn't on that bus.
            other = raiz / f"{AUDIO}/not-a-codec".lstrip("/")
            other.mkdir()
            (other / "vendor_name").write_text("ATI\n")
            dormidas = volcar._SleepingCards()
            self.assertFalse(dormidas.forbidden(f"{AUDIO}/hdaudioC1D0/vendor_name"))
            self.assertFalse(dormidas.forbidden(f"{AUDIO}/hdaudioC1D0/chip_name"))
            self.assertTrue(dormidas.forbidden(f"{AUDIO}/hdaudioC1D0/widgets/02/pin_cfg"))
            self.assertTrue(dormidas.forbidden(f"{AUDIO}/not-a-codec/vendor_name"))

    def test_de_ella_su_ranura_y_sus_puentes_solo_quien_es_y_como_esta(self):
        with _montado():
            dormidas = volcar._SleepingCards()
            for permitido in (f"{GRAFICA}/vendor", f"{GRAFICA}/class",
                              "/sys/bus/pci/devices/0000:0c:00.0/power/runtime_status",
                              f"{GRAFICA}/power_state", f"{AUDIO}/class"):
                self.assertFalse(dormidas.forbidden(permitido), permitido)
            for prohibido in (f"{GRAFICA}/current_link_speed",
                              "/sys/bus/pci/devices/0000:0c:00.0/gpu_busy_percent",
                              "/sys/class/hwmon/hwmon3/temp1_input",
                              f"{AUDIO}/current_link_speed",
                              f"{PUERTO}/current_link_speed",
                              "/dev/dri/renderD128", "/dev/dri/card1"):
                self.assertTrue(dormidas.forbidden(prohibido), prohibido)
            # Lo que no es de ella se lee como siempre.
            self.assertFalse(dormidas.forbidden("/proc/cpuinfo"))

    @staticmethod
    def _leidos_de_verdad(estado="suspended", power_state="D3cold"):
        """Lo que abre el Collector, con los enlaces resueltos."""
        import os

        from silux import sysroot

        with _montado(estado, power_state):
            dormidas = volcar._SleepingCards()
            leidos = volcar._collect(dormidas)[0]
            return dormidas, {sysroot.unrooted(os.path.realpath(sysroot.path(c))) for c in leidos}

    def test_el_collector_de_verdad_no_la_toca(self):
        _dormidas, leidos = self._leidos_de_verdad()
        suyos = {c for c in leidos if c.startswith(PUERTO)}
        # La encontró: sin esto, no tocarla no diría nada.
        self.assertIn(f"{GRAFICA}/vendor", suyos)
        seguros = {"vendor", "device", "class", "runtime_status", "power_state",
                   "subsystem_vendor", "subsystem_device", "revision", "control"}
        self.assertEqual(sorted(c for c in suyos if c.rsplit("/", 1)[-1] not in seguros), [])

    def test_despierta_se_lee_entera(self):
        dormidas, leidos = self._leidos_de_verdad("active", "D0")
        self.assertIn(f"{GRAFICA}/current_link_speed", leidos)
        self.assertEqual(dormidas.power_files(), {
            f"/sys/bus/pci/devices/0000:0c:00.0/{nombre}"
            for nombre in ("power/runtime_status", "power_state", "power/control")})


class TestMontarDesdeLaTerminal(unittest.TestCase):
    """`tools/montar_equipo.py` monta el volcado como lo montan los tests.

    Con `SILUX_SYSROOT` apuntando a la carpeta del repositorio faltan las
    carpetas vacías, que git no guarda: la integrada del i5-10400 salía sin
    sus unidades de ejecución en las capturas, y con ellas en los tests.
    """

    def _unidades(self, orden, entorno=None):
        import json
        import os
        import subprocess
        import sys

        raiz = pathlib.Path(__file__).resolve().parent.parent
        salida = subprocess.run(
            [sys.executable, *orden, sys.executable, "-m", "silux.cli", "--json"],
            cwd=raiz, capture_output=True, text=True, timeout=120,
            env={**os.environ, **(entorno or {})})
        self.assertEqual(salida.returncode, 0, salida.stderr[-400:])
        return json.loads(salida.stdout)["gpus"][0]["compute_units"]

    def test_la_orden_ve_lo_mismo_que_los_tests(self):
        self.assertEqual(self._unidades(["tools/montar_equipo.py", "i5-10400"]), 23)

    def test_que_es_justo_lo_que_la_variable_a_pelo_no_ve(self):
        raiz = pathlib.Path(__file__).resolve().parent
        carpeta = raiz / "fixtures" / "equipos" / "i5-10400"
        if (carpeta / "sys/devices/pci0000:00/0000:00:02.0/drm/renderD128").exists():
            self.skipTest("esta copia del repositorio conserva las carpetas vacías")
        self.assertIsNone(self._unidades(["-c", "import subprocess, sys; "
                                          "sys.exit(subprocess.run(sys.argv[1:]).returncode)"],
                                         {"SILUX_SYSROOT": str(carpeta)}))

    def test_sin_volcado_o_sin_orden_lo_dice(self):
        import subprocess
        import sys

        raiz = pathlib.Path(__file__).resolve().parent.parent
        for orden in (["no-existe", "true"], ["i5-10400"]):
            salida = subprocess.run([sys.executable, "tools/montar_equipo.py", *orden],
                                    cwd=raiz, capture_output=True, text=True, timeout=60)
            self.assertEqual(salida.returncode, 2, orden)

    def test_the_order_runs_without_this_machines_history(self):
        """A report of a laptop's dump carried the processor tests of the
        machine that mounted it (December 2026): the order read this user's
        history and settings. It gets folders of its own, as the tests'
        windows do."""
        import os
        import subprocess
        import sys

        root = pathlib.Path(__file__).resolve().parent.parent
        mine = {name: os.environ.get(name, "") for name in
                ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME")}
        result = subprocess.run(
            [sys.executable, "tools/montar_equipo.py", "i5-10400", sys.executable, "-c",
             "import os; print('|'.join(os.environ.get(n, '') for n in "
             "('XDG_DATA_HOME', 'XDG_CONFIG_HOME', 'XDG_STATE_HOME', 'XDG_CACHE_HOME')))"],
            cwd=root, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr[-400:])
        theirs = result.stdout.strip().split("|")
        for (name, value), other in zip(mine.items(), theirs):
            with self.subTest(variable=name):
                self.assertTrue(other)
                self.assertNotEqual(other, value)
                self.assertFalse(os.path.exists(other))


if __name__ == "__main__":
    unittest.main()
