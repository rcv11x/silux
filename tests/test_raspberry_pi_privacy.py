"""A board's serial number doesn't leave the machine.

The Raspberry Pi kernel adds four lines at the end of /proc/cpuinfo
(«Hardware», «Revision», «Serial» and «Model»; arch/arm64/kernel/cpuinfo.c
in raspberrypi/linux), and a 32-bit ARM kernel writes the device tree's
`serial-number` there on any board, as free text (arch/arm/kernel/setup.c).
The serial names that one board, and Silux reads the file to tell the ARM
cores apart, so a dump or a report's annex copied it. The Pi's firmware also
writes the Ethernet address on the kernel's command line
(«smsc95xx.macaddr=B8:27:EB:…»), and on a Pi 3 or older the address's last
three bytes are the serial's.

`tests/fixtures/arm/raspberry-pi-4.txt` is a Pi 4's /proc/cpuinfo saved
without those four lines; they are added here as that kernel writes them,
with a made-up serial. The Pi 3 B+'s dump will check them on a real one.
«Revision» stays: it names the model, its memory and its factory, the same
for every such board. The addresses are put together when the tests run, so
that `tools/comprobar_privacidad.py` finds none written in this file.
"""

import contextlib
import importlib.util
import json
import pathlib
import tempfile
import unittest

from silux import privacidad, volcado
from silux.collector import Collector
from silux.model import to_jsonable
from tests import made_up_arm
from tests.test_equipos import EQUIPOS

FIXTURES = pathlib.Path(__file__).parent / "fixtures"
SERIAL = "10000000a1b2c3d4"
# The Pi's OUI and the serial's last three bytes.
PI_MAC = ":".join(("B8", "27", "EB", "B2", "C3", "D4"))


def _pi_lines(serial: str = SERIAL) -> str:
    return ("\nHardware\t: BCM2835\nRevision\t: c03111\n"
            f"Serial\t\t: {serial}\nModel\t\t: Raspberry Pi 4 Model B Rev 1.1\n")


# A Pi 3 B+'s command line as its firmware starts the kernel.
CMDLINE = ("coherent_pool=1M 8250.nr_uarts=0 bcm2708_fb.fbwidth=656 "
           f"smsc95xx.macaddr={PI_MAC} vc_mem.mem_base=0x3ec00000 "
           "console=tty1 root=PARTUUID=0b3b2a8c-02 rootfstype=ext4 rootwait")
# What Raspberry Pi Imager adds to it, with the moment it wrote the card.
MOMENT = "1234567890123"
IMAGER_CMDLINE = (f"rootwait quiet ds=nocloud;i=rpi-imager-{MOMENT} "
                  "cfg80211.ieee80211_regdom=ES")


def _cpuinfo(serial: str = SERIAL) -> str:
    return (FIXTURES / "arm" / "raspberry-pi-4.txt").read_text() + _pi_lines(serial)


def _checker():
    spec = importlib.util.spec_from_file_location(
        "comprobar_privacidad", pathlib.Path(__file__).parent.parent / "tools"
        / "comprobar_privacidad.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestCpuinfo(unittest.TestCase):

    def test_the_serial_is_found(self):
        self.assertEqual(privacidad.cpuinfo_serials(_cpuinfo()), [SERIAL])

    def test_zeroed_with_its_length_and_the_rest_kept(self):
        clean = privacidad.cpuinfo_without_serial(_cpuinfo())
        self.assertNotIn(SERIAL, clean)
        self.assertIn(f"Serial\t\t: {'0' * len(SERIAL)}\n", clean)
        self.assertEqual(clean.replace("0" * len(SERIAL), SERIAL), _cpuinfo())

    def test_a_serial_with_letters(self):
        # A 32-bit ARM board's, from U-Boot's `serial#`: free text.
        clean = privacidad.cpuinfo_without_serial(_cpuinfo("HKC12345XYZ"))
        self.assertNotIn("HKC12345XYZ", clean)
        self.assertIn(f"Serial\t\t: {'0' * 11}\n", clean)

    def test_a_zeroed_one_is_no_serial(self):
        # What a 32-bit ARM kernel writes without the device tree's property.
        self.assertEqual(privacidad.cpuinfo_serials(_cpuinfo("0" * 16)), [])

    def test_an_x86_cpuinfo_is_left_as_it_is(self):
        text = (EQUIPOS / "i5-10400" / "proc" / "cpuinfo").read_text()
        self.assertEqual(privacidad.cpuinfo_without_serial(text), text)


class TestCommandLine(unittest.TestCase):

    def test_the_firmwares_address_is_hidden(self):
        hidden = privacidad.hide_cmdline_identifiers(CMDLINE)
        self.assertIn("smsc95xx.macaddr=…", hidden)
        self.assertNotIn("B8:27:EB", " ".join(hidden))
        # Everything else stays as it was.
        self.assertIn("8250.nr_uarts=0", hidden)
        self.assertIn("vc_mem.mem_base=0x3ec00000", hidden)

    def test_a_serial_under_any_modules_name(self):
        for parameter in ("bcm2708.serial=0xa1b2c3d4", "androidboot.serialno=R58M12ABCDE"):
            with self.subTest(parameter):
                key = parameter.partition("=")[0]
                self.assertEqual(privacidad.hide_cmdline_identifiers(parameter), (f"{key}=…",))

    def test_an_address_under_a_name_not_listed(self):
        self.assertEqual(privacidad.hide_cmdline_identifiers(f"lan78xx.mac={PI_MAC.lower()}"),
                         ("lan78xx.mac=…",))

    def test_an_initramfs_and_pxe_address(self):
        # dracut's interface by its address, and the one PXE booted from.
        for parameter in (f"ifname=eth0:{PI_MAC.lower()}",
                          "BOOTIF=01-" + PI_MAC.lower().replace(":", "-")):
            with self.subTest(parameter):
                key = parameter.partition("=")[0]
                self.assertEqual(privacidad.hide_cmdline_identifiers(parameter), (f"{key}=…",))

    def test_the_moment_its_card_was_written(self):
        # Raspberry Pi Imager names the installation by the millisecond it
        # wrote the card, and hands it to cloud-init on the command line
        # (rpi-imager, src/cmdline_params.h, `newInstanceId`).
        self.assertEqual(privacidad.hide_cmdline_identifiers(IMAGER_CMDLINE),
                         ("rootwait", "quiet", "ds=nocloud;…", "cfg80211.ieee80211_regdom=ES"))
        # And from a board: what it shows, and its dump.
        files = {**made_up_arm.raspberry_pi(), "proc/cmdline": IMAGER_CMDLINE + "\n"}
        self.assertNotIn(MOMENT, json.dumps(to_jsonable(made_up_arm.snapshot(files))))
        with made_up_arm.mounted(files):
            with tempfile.TemporaryDirectory() as tmp:
                folder = volcado.dump("made-up", pathlib.Path(tmp), own={})
                self.assertIn("ds=nocloud;…", (folder / "proc/cmdline").read_text())
                for path in folder.rglob("*"):
                    if path.is_file() and not path.is_symlink():
                        self.assertNotIn(MOMENT.encode(), path.read_bytes(), path.name)

    def test_what_only_looks_like_one_stays(self):
        # An Arch ISO's date, the same for whoever boots it (`i5-4570`).
        parameter = "archisosearchuuid=2026-11-23-00-22-34-00"
        self.assertEqual(privacidad.hide_cmdline_identifiers(parameter), (parameter,))


@contextlib.contextmanager
def _dumped(cpuinfo: str = "", cmdline: str = ""):
    """i5-10400 dumped again with what is given written over its files: the
    dumper reads them as text, whatever the machine. No ARM dump exists yet,
    so a Pi's cpuinfo lines go on a real dump's; the Pi 3 B+'s will replace
    this."""
    with contextlib.ExitStack() as stack:
        root = pathlib.Path(stack.enter_context(volcado.mounted(EQUIPOS / "i5-10400")))
        out = pathlib.Path(stack.enter_context(tempfile.TemporaryDirectory()))
        if cpuinfo:
            path = root / "proc" / "cpuinfo"
            path.write_text(path.read_text() + cpuinfo)
        if cmdline:
            (root / "proc" / "cmdline").write_text(cmdline + "\n")
        folder = volcado.dump("otro", out, own={})
        everything = b"".join(p.read_bytes() for p in folder.rglob("*")
                              if p.is_file() and not p.is_symlink())
        yield folder, everything


class TestTheDump(unittest.TestCase):

    def test_the_serial_doesnt_reach_the_dump(self):
        for serial in (SERIAL, "HKC12345XYZ"):
            with self.subTest(serial), _dumped(cpuinfo=_pi_lines(serial)) as (folder, everything):
                written = (folder / "proc" / "cpuinfo").read_text()
                self.assertIn(f"Serial\t\t: {'0' * len(serial)}\n", written)
                self.assertNotIn(serial.encode(), everything)

    def test_a_zeroed_serial_is_no_refusal(self):
        with _dumped(cpuinfo=_pi_lines("0" * 16)) as (folder, _everything):
            self.assertIn(f"Serial\t\t: {'0' * 16}\n", (folder / "proc" / "cpuinfo").read_text())

    def test_the_command_lines_address_doesnt_reach_the_dump(self):
        # smsc95xx is a USB Ethernet adapter's driver: its address can be set
        # there on any machine.
        with _dumped(cmdline=CMDLINE) as (folder, everything):
            self.assertIn("smsc95xx.macaddr=…", (folder / "proc" / "cmdline").read_text())
            self.assertNotIn(PI_MAC.encode(), everything.upper())

    def test_the_moment_a_card_was_written_doesnt_reach_the_dump(self):
        # cloud-init reads the same parameter on any machine, a virtual one
        # or a server above all.
        with _dumped(cmdline=IMAGER_CMDLINE) as (folder, everything):
            self.assertIn("ds=nocloud;…", (folder / "proc" / "cmdline").read_text())
            self.assertNotIn(MOMENT.encode(), everything)

    def test_nor_the_window_or_the_json(self):
        with volcado.mounted(EQUIPOS / "i5-10400") as root:
            (root / "proc" / "cmdline").write_text(IMAGER_CMDLINE + "\n")
            with contextlib.closing(Collector()) as collector:
                photo = collector.snapshot()
        self.assertIn("ds=nocloud;…", photo.system.boot.cmdline)
        self.assertNotIn(MOMENT, json.dumps(to_jsonable(photo)))


class TestTheChecker(unittest.TestCase):

    def test_a_serial_in_a_dump_or_an_annex_is_found(self):
        checker = _checker()
        for text in (_cpuinfo(), f"| Serial\t\t: {SERIAL}\n", _cpuinfo("HKC12345XYZ")):
            with self.subTest(text[-40:]):
                found = [what for _line, what in checker._en_el_texto(text)]
                self.assertIn("el número de serie de la placa", found)

    def test_a_zeroed_one_is_not(self):
        found = [what for _line, what in
                 _checker()._en_el_texto(privacidad.cpuinfo_without_serial(_cpuinfo()))]
        self.assertNotIn("el número de serie de la placa", found)

    def test_the_pis_address_is_found(self):
        found = [what for _line, what in _checker()._en_el_texto(CMDLINE)]
        self.assertIn("una dirección física", found)

    def test_pxes_address_is_found(self):
        pxe = "BOOTIF=01-" + PI_MAC.lower().replace(":", "-")
        found = [what for _line, what in _checker()._en_el_texto(pxe)]
        self.assertIn("una dirección física", found)
        # An Arch ISO's date isn't one.
        found = [what for _line, what in
                 _checker()._en_el_texto("archisosearchuuid=2026-11-23-00-22-34-00")]
        self.assertNotIn("una dirección física", found)


if __name__ == "__main__":
    unittest.main()
