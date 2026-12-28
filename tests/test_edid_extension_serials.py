"""A display's serial number in its EDID's extensions is covered too.

Only the base block's two places were. A laptop panel's had it in the DisplayID
that follows, and a monitor's in the CTA-861: both went into a dump as they
were, and the checker said nothing. The numbers here are made up.
"""

import pathlib
import tempfile
import unittest

from silux import privacidad, volcado
from tools import comprobar_privacidad

FIXTURES = pathlib.Path(__file__).parent / "fixtures"
BASE = (FIXTURES / "edid" / "lg-27gl850-144hz.bin").read_bytes()[:128]
NUMBER = b"\x4e\x3b\x9a\x05"
TEXT = b"MADEUP12345\n "


def _closed(block: bytes) -> bytes:
    block = block.ljust(127, b"\0")
    return block + bytes([-sum(block) % 256])


def display_id(*blocks: tuple[int, bytes], version: int = 0x20) -> bytes:
    """An extension with a DisplayID and these blocks, by tag."""
    inside = b"".join(bytes([tag, 0, len(what)]) + what for tag, what in blocks)
    section = bytes([version, len(inside), 2, 0]) + inside
    return _closed(b"\x70" + section + bytes([-sum(section) % 256]))


def cta(*descriptors: bytes) -> bytes:
    return _closed(bytes([2, 3, 4, 0]) + b"".join(descriptors))


PRODUCT = b"\x3c\xe6\x24" + b"\x7b\x07" + NUMBER + b"\0\x17\x03LCD"
EXTENSIONS = {
    "a product's identification, version 2": (display_id((0x21, bytes(29)), (0x20, PRODUCT)), NUMBER),
    "a product's identification, version 1": (display_id((0x00, PRODUCT), version=0x13), NUMBER),
    "the number as text": (display_id((0x0A, TEXT.strip()), version=0x13), TEXT.strip()),
    "half of a tiled display": (display_id((0x28, bytes(13) + PRODUCT[:9])), NUMBER),
    "its container": (display_id((0x29, bytes(range(1, 17)))), bytes(range(1, 17))),
    "a descriptor of the CTA-861": (cta(b"\1\x1d" + bytes(16), b"\0\0\0\xff\0" + TEXT), TEXT.strip()),
}


class TestTheExtensions(unittest.TestCase):

    def test_covered_with_their_checksums(self):
        for what, (extension, number) in EXTENSIONS.items():
            with self.subTest(what):
                edid = BASE + extension
                self.assertEqual(sum(extension) % 256, 0)
                self.assertTrue(privacidad.edid_extension_serials(edid))
                covered = volcado._edid_without_serial(edid)
                self.assertNotIn(number, covered)
                self.assertEqual(privacidad.edid_extension_serials(covered), [])
                self.assertEqual([sum(covered[at:at + 128]) % 256 for at in (0, 128)], [0, 0])
                if extension[0] == 0x70:
                    self.assertEqual(sum(covered[129:129 + 5 + extension[2]]) % 256, 0)
                # The maker, the product and the rest stay.
                changed = sum(a != b for a, b in zip(edid[128:], covered[128:]))
                self.assertLessEqual(changed, len(number) + 3)

    def test_what_has_none_stays_as_it_was(self):
        for what, extension in (
                ("nothing to cover", display_id((0x20, PRODUCT[:5] + bytes(4) + PRODUCT[9:]))),
                ("another block", display_id((0x21, bytes(range(29))))),
                ("a mode and its name", cta(b"\0\0\0\xfc\0" + TEXT)),
                ("cut short", b"\x70\x20\x79\x02\0\x20\0\x19\x3c"),
                ("lengths past its end", _closed(b"\x70\x20\xff\x02\0\x20\0\xff" + b"\1" * 3))):
            with self.subTest(what):
                covered = volcado._edid_without_serial(BASE + extension)
                if what != "lengths past its end":
                    self.assertEqual(covered[128:], extension)
                self.assertEqual(len(covered), 128 + len(extension))

    def test_the_dump_looks_for_it_elsewhere(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            path = root / "sys/devices/platform/gpu/drm/card0/card0-eDP-1/edid"
            path.parent.mkdir(parents=True)
            path.write_bytes(BASE + EXTENSIONS["a descriptor of the CTA-861"][0])
            cleaner = volcado._Anonymizer(root, {})
            cleaner.clean_contents()
            self.assertIn("MADEUP12345", cleaner.secrets)
            self.assertNotIn(b"MADEUP12345", path.read_bytes())

    def test_the_checker_stops_one(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "edid"
            for extension, _number in EXTENSIONS.values():
                path.write_bytes(volcado._edid_without_serial(BASE) + extension)
                self.assertTrue(comprobar_privacidad._en_un_volcado(path, "tests/fixtures/equipos/x/edid"))
                path.write_bytes(volcado._edid_without_serial(BASE + extension))
                self.assertEqual(comprobar_privacidad._en_un_volcado(
                    path, "tests/fixtures/equipos/x/edid"), [])

    def test_and_a_row_of_codes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "product_version"
            where = "tests/fixtures/equipos/x/sys/devices/virtual/dmi/id/product_version"
            path.write_text("987X:00654Y:321W:0ABCDEF9:87\n")
            self.assertTrue(comprobar_privacidad._en_un_volcado(path, where))
            path.write_text("0000:000000:0000:00000000:00\n")
            self.assertEqual(comprobar_privacidad._en_un_volcado(path, where), [])

    def test_no_dump_there_is_has_one(self):
        looked = 0
        for path in FIXTURES.rglob("edid"):
            if path.is_file() and not path.is_symlink() and (data := path.read_bytes()):
                looked += 1
                with self.subTest(str(path.relative_to(FIXTURES))):
                    self.assertEqual(privacidad.edid_extension_serials(data), [])
        self.assertGreater(looked, 50)


if __name__ == "__main__":
    unittest.main()
