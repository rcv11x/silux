"""A Raspberry Pi's serial number doesn't leave the machine.

The Raspberry Pi kernel adds four lines at the end of /proc/cpuinfo:
«Hardware», «Revision», «Serial» and «Model». The serial names that one
board, and Silux reads the file to tell the ARM cores apart, so a dump or a
report's annex copied it. Its firmware also writes the Ethernet address on
the kernel's command line («smsc95xx.macaddr=B8:27:EB:…»), and on a Pi 3 or
older the address's last three bytes are the serial's.

`tests/fixtures/arm/raspberry-pi-4.txt` is a Pi 4's /proc/cpuinfo saved
without those four lines; they are added here as that kernel writes them,
with a made-up serial. «Revision» stays: it names the model, its memory and
its factory, the same for every such board.
"""

import contextlib
import importlib.util
import pathlib
import tempfile
import unittest

from silux import privacidad, volcado
from tests.test_equipos import EQUIPOS

FIXTURES = pathlib.Path(__file__).parent / "fixtures"
SERIAL = "10000000a1b2c3d4"
PI_LINES = ("\nHardware\t: BCM2835\nRevision\t: c03111\n"
            f"Serial\t\t: {SERIAL}\nModel\t\t: Raspberry Pi 4 Model B Rev 1.1\n")
# A Pi 3 B+'s command line as its firmware starts the kernel; the address is
# made up, from the serial's last three bytes.
CMDLINE = ("coherent_pool=1M 8250.nr_uarts=0 bcm2708_fb.fbwidth=656 "
           "smsc95xx.macaddr=B8:27:EB:B2:C3:D4 vc_mem.mem_base=0x3ec00000 "
           "console=tty1 root=PARTUUID=0b3b2a8c-02 rootfstype=ext4 rootwait")


def _cpuinfo() -> str:
    return (FIXTURES / "arm" / "raspberry-pi-4.txt").read_text() + PI_LINES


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
        self.assertEqual(privacidad.hide_cmdline_identifiers("lan78xx.mac=b8:27:eb:b2:c3:d4"),
                         ("lan78xx.mac=…",))

    def test_what_only_looks_like_one_stays(self):
        # An Arch ISO's date, the same for whoever boots it (`i5-4570`).
        parameter = "archisosearchuuid=2026-11-23-00-22-34-00"
        self.assertEqual(privacidad.hide_cmdline_identifiers(parameter), (parameter,))


class TestTheDump(unittest.TestCase):
    """A real dump with the address on its command line: smsc95xx is a USB
    Ethernet adapter's driver, and its address can be set there on any
    machine."""

    def test_the_command_lines_address_doesnt_reach_the_dump(self):
        with contextlib.ExitStack() as stack:
            root = stack.enter_context(volcado.mounted(EQUIPOS / "i5-10400"))
            out = pathlib.Path(stack.enter_context(tempfile.TemporaryDirectory()))
            (pathlib.Path(root) / "proc" / "cmdline").write_text(CMDLINE + "\n")
            folder = volcado.dump("otro", out, own={})
            written = (folder / "proc" / "cmdline").read_text()
        self.assertIn("smsc95xx.macaddr=…", written)
        self.assertNotIn("B2:C3:D4", written.upper())


class TestTheChecker(unittest.TestCase):

    def test_a_serial_in_a_dump_or_an_annex_is_found(self):
        checker = _checker()
        for text in (_cpuinfo(), f"| Serial\t\t: {SERIAL}\n"):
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


if __name__ == "__main__":
    unittest.main()
