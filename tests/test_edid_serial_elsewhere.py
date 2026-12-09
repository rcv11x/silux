"""A monitor's serial is looked for where it can be, and filler is no serial.

An all-in-one's annex lost its two SPD and /etc/localtime (December 2026):
its EDID's serial, 01 00 00 00, was looked for as four raw bytes in every
file, and four bytes like those are in 32 of 67 SPD and 360 of 617 zoneinfo
files by chance. The raw bytes are only a serial inside an EDID, wherever
one is (a DDC EEPROM's copy, an EDID within another blob); elsewhere the
serial is looked for as the number it is, in decimal and in hex. Zero,
01 00 00 00 and 01 01 01 01 are what displays write for «no number».
"""

import pathlib
import tempfile
import unittest

from silux import volcado

FIXTURES = pathlib.Path(__file__).parent / "fixtures" / "edid"
EDID_PATH = "sys/devices/pci0000:00/0000:00:02.0/drm/card1/card1-HDMI-A-1/edid"
# A real-looking serial: 80778, 0x00013b8a.
REAL = b"\x8a\x3b\x01\x00"
FILLERS = (bytes(4), b"\x01\x00\x00\x00", b"\x01\x01\x01\x01")


def _edid(serial: bytes) -> bytes:
    block = bytearray((FIXTURES / "lg-27gl850-144hz.bin").read_bytes()[:128])
    block[12:16] = serial
    block[127] = (-sum(block[:127])) % 256
    return bytes(block)


class TestWhereItIsLookedFor(unittest.TestCase):

    def _found(self, serial: bytes, others: dict[str, bytes]) -> tuple[set, object]:
        """The paths a dump with this EDID and these other files gives away."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        for relative, content in {EDID_PATH: _edid(serial), **others}.items():
            (root / relative).parent.mkdir(parents=True, exist_ok=True)
            (root / relative).write_bytes(content)
        cleaner = volcado._Anonymizer(root, {})
        cleaner.clean_contents()
        found = volcado.found_in(root, cleaner.secrets, cleaner.raw_secrets, own={})
        return {path for path, _kind, _what in found}, cleaner

    def test_a_copy_of_the_edid_gives_it_away(self):
        """The monitor's EEPROM read over DDC is the same EDID."""
        found, _ = self._found(REAL, {"sys/bus/i2c/devices/3-0050/eeprom": _edid(REAL)})
        self.assertEqual(found, {"sys/bus/i2c/devices/3-0050/eeprom"})

    def test_an_edid_inside_another_file_gives_it_away(self):
        blob = b"\x10\x20" * 40 + _edid(REAL) + b"\xff" * 16
        found, _ = self._found(REAL, {"sys/kernel/debug/dri/0/blob": blob})
        self.assertEqual(found, {"sys/kernel/debug/dri/0/blob"})

    def test_its_number_in_text_gives_it_away(self):
        for text in (b"Monitor serial: 80778\n", b"serial 0x00013b8a\n", b"SN 00013B8A\n"):
            with self.subTest(text=text):
                found, _ = self._found(REAL, {"var/log/display.log": text})
                self.assertEqual(found, {"var/log/display.log"})

    def test_its_bytes_by_chance_in_another_file_are_not_it(self):
        zoneinfo = b"TZif2" + b"\x00" * 20 + REAL + b"\x00" * 30
        found, _ = self._found(REAL, {"etc/localtime": zoneinfo})
        self.assertEqual(found, set())

    def test_nor_its_digits_within_another_number(self):
        found, _ = self._found(REAL, {"proc/stat": b"intr 1807781 0 0\n"})
        self.assertEqual(found, set())

    def test_filler_is_no_secret(self):
        for serial in FILLERS:
            with self.subTest(serial=serial.hex()):
                found, cleaner = self._found(serial, {
                    "etc/localtime": b"TZif2" + serial * 3 + b"\x00" * 20,
                    "sys/bus/i2c/devices/0-0050/eeprom": bytes(64) + serial + bytes(60)})
                self.assertEqual(found, set())
                self.assertEqual(cleaner.raw_secrets, {})
                self.assertNotIn("monitor_serial", set(cleaner.secrets.values()))
                self.assertNotIn("monitor_serial_number", set(cleaner.secrets.values()))


if __name__ == "__main__":
    unittest.main()
