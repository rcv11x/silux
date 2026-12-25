"""A chip at a module's address with nothing written on it isn't a module.

A laptop with a Ryzen 7 5700U (December 2026) has its module's SPD on one bus
and two chips on another, at 0x50 and 0x51, that read 512 zeros. Memory said
«the SPD of these modules can't be decoded yet» above the timings it had just
read from the real one.
"""

import unittest

from silux import spd, sysroot, volcado
from silux.i18n import _
from silux.model import Need
from tests.test_equipos import EQUIPOS

DUMP = "i5-10400"


def _snapshot(blanks=(), module: bytes | None = None):
    """The dump with a chip on another bus for each of `blanks`, and its
    modules' own chips holding `module` where given."""
    from silux.collector import Collector
    from tests.interval import second_snapshot

    with volcado.mounted(EQUIPOS / DUMP):
        devices = sysroot.path(spd.I2C_DEVICES)
        if module is not None:
            for chip in devices.glob("*-005?/eeprom"):
                chip.write_bytes(module)
        for address, data in enumerate(blanks, 0x50):
            chip = devices / f"9-{address:04x}"
            chip.mkdir()
            (chip / "eeprom").write_bytes(data)
        sysroot.forget()
        collector = Collector()
        try:
            return second_snapshot(collector)
        finally:
            collector.close()


def _notes(snapshot):
    return [n.key for n in snapshot.notes if n.path == "spd"]


class TestWhatIsBlank(unittest.TestCase):

    def test_only_a_chip_with_nothing_on_it(self):
        self.assertTrue(spd.is_blank(bytes(512)))
        self.assertTrue(spd.is_blank(b"\xff" * 512))
        self.assertFalse(spd.is_blank(b""))
        self.assertFalse(spd.is_blank(bytes(511) + b"\x01"))
        # A type Silux doesn't know is still a module.
        self.assertFalse(spd.is_blank(b"\x23\x11\x07" + bytes(509)))


class TestOnAMachine(unittest.TestCase):

    def test_beside_real_modules_it_changes_nothing(self):
        without, beside = _snapshot(), _snapshot((bytes(512), b"\xff" * 512))
        self.assertTrue(without.spd)
        self.assertEqual(beside.spd, without.spd)
        self.assertEqual(_notes(beside), _notes(without))

    def test_with_nothing_else_it_says_so(self):
        alone = _snapshot(module=bytes(512))
        self.assertFalse(alone.spd)
        self.assertEqual([(n.message, n.need) for n in alone.notes if n.path == "spd"],
                         [(_("prov.spd.blank"), Need.HARDWARE)])

    def test_an_unknown_format_is_still_said(self):
        unknown = _snapshot((b"\x23\x11\x07" + bytes(509),))
        self.assertIn(_("prov.spd.unsupported.hint"),
                      [n.hint for n in unknown.notes if n.path == "spd"])


if __name__ == "__main__":
    unittest.main()
