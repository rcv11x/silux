"""A display's serial number in its EDID's extensions is covered too.

Only the base block's two places were. A DisplayID that follows it has the
number too, and a CTA-861 can have the base block's descriptor: a monitor's
went into a dump as it was, and the checker said nothing. The numbers here are
made up.
"""

import dataclasses
import pathlib
import random
import tempfile
import unittest

from silux import edid, privacidad, volcado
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


HEADSET = b"\x75\x5c\x12\xca\x03\x40" + bytes(range(1, 17))
PRODUCT = b"\x3c\xe6\x24" + b"\x7b\x07" + NUMBER + b"\0\x17\x03LCD"
EXTENSIONS = {
    "a product's identification, version 2": (display_id((0x21, bytes(29)), (0x20, PRODUCT)), NUMBER),
    "a product's identification, version 1": (display_id((0x00, PRODUCT), version=0x13), NUMBER),
    "the number as text": (display_id((0x0A, TEXT.strip()), version=0x13), TEXT.strip()),
    "half of a tiled display": (display_id((0x28, bytes(13) + PRODUCT[:9])), NUMBER),
    "the same, version 1": (display_id((0x12, bytes(13) + PRODUCT[:9]), version=0x13), NUMBER),
    "a CTA-861's last descriptor there is room for": (
        _closed(bytes([2, 3, 109, 0]) + bytes(105) + b"\0\0\0\xff\0" + TEXT), TEXT.strip()),
    "its container": (display_id((0x29, bytes(range(1, 17)))), bytes(range(1, 17))),
    "a headset's container, in the CTA-861": (
        _closed(bytes([2, 3, 4 + 3 + 22, 0]) + b"\x42\x10\x04" + HEADSET), HEADSET[6:]),
    "the same, in a DisplayID": (display_id((0x81, b"\x42\x10\x04" + HEADSET)), HEADSET[6:]),
    "a descriptor of the CTA-861": (cta(b"\1\x1d" + bytes(16), b"\0\0\0\xff\0" + TEXT), TEXT.strip()),
}


def padding(what: str, at: int, number: bytes) -> set[int]:
    """What follows a descriptor's text, up to its 13 bytes: a line feed and
    spaces, covered with it."""
    return set(range(at + len(number), at + 13)) if "descriptor" in what else set()


class TestTheExtensions(unittest.TestCase):

    def test_covered_with_their_checksums(self):
        for what, (extension, number) in EXTENSIONS.items():
            with self.subTest(what):
                data = BASE + extension
                self.assertEqual(sum(extension) % 256, 0)
                self.assertTrue(privacidad.edid_extension_serials(data))
                covered = volcado._edid_without_serial(data)
                # Every byte of the number, and no other but the checksums.
                at = data.index(number, 128)
                self.assertEqual(covered[at:at + len(number)], bytes(len(number)))
                sums = {255, 129 + 4 + extension[2]} if extension[0] == 0x70 else {255}
                self.assertLessEqual({where for where in range(128, 256) if data[where] != covered[where]}
                                     - set(range(at, at + len(number))) - sums, padding(what, at, number))
                self.assertEqual(privacidad.edid_extension_serials(covered), [])
                self.assertEqual([sum(covered[at:at + 128]) % 256 for at in (0, 128)], [0, 0])
                if extension[0] == 0x70:
                    self.assertEqual(sum(covered[129:129 + 5 + extension[2]]) % 256, 0)

    def test_what_has_none_stays_as_it_was(self):
        for what, extension in (
                ("nothing to cover", display_id((0x20, PRODUCT[:5] + bytes(4) + PRODUCT[9:]))),
                ("another block", display_id((0x21, bytes(range(29))))),
                ("a mode and its name", cta(b"\0\0\0\xfc\0" + TEXT)),
                ("cut short", b"\x70\x20\x79\x02\0\x20\0\x19\x3c")):
            with self.subTest(what):
                covered = volcado._edid_without_serial(BASE + extension)
                self.assertEqual(covered[128:], extension)

    def test_a_false_length_stays_within_its_extension(self):
        """A block that says it is longer than its section took the next
        extension's modes with it, or made the file longer."""
        good = (FIXTURES / "edid" / "lg-27gl850-144hz.bin").read_bytes()[128:256]
        for tag in privacidad.DISPLAYID_SERIALS:
            for length in (0x40, 0x7F, 0xFF):
                inside = bytes([tag, 0, length]) + bytes(range(1, 60))
                section = bytes([0x20, len(inside), 2, 0]) + inside
                broken = _closed(b"\x70" + section + bytes([-sum(section) % 256]))
                with self.subTest(tag=tag, length=length):
                    data = BASE + broken + good
                    covered = volcado._edid_without_serial(data)
                    self.assertEqual(len(covered), len(data))
                    self.assertEqual(covered[256:], good)
                    self.assertEqual(privacidad.edid_extension_serials(covered), [])
                    self.assertEqual(dataclasses.replace(edid.parse(data), serial=None),
                                     dataclasses.replace(edid.parse(covered), serial=None))

    def test_whatever_it_brings(self):
        """Any bytes, the same each time: covered at once, and as long."""
        chance = random.Random(2026)
        for _case in range(3000):
            size = chance.choice((40, 128, 172, 256))
            extension = bytearray(chance.randbytes(size))
            extension[0] = chance.choice((0x02, 0x70))
            covered = volcado._edid_without_serial(BASE + bytes(extension))
            self.assertEqual(len(covered), 128 + size)
            self.assertEqual(privacidad.edid_extension_serials(covered), [], extension.hex())

    def test_four_bytes_are_a_number_whatever_they_read_as(self):
        """One that begins with a line feed was looked for nowhere, and one of
        four letters only as text."""
        for number in (b"\x0a\x3b\x9a\x05", b"AB\n\x05", b"ABCD"):
            extension = display_id((0x20, PRODUCT[:5] + number + PRODUCT[9:]))
            with self.subTest(number), tempfile.TemporaryDirectory() as folder:
                root = pathlib.Path(folder)
                path = root / "sys/devices/platform/gpu/drm/card0/card0-eDP-1/edid"
                path.parent.mkdir(parents=True)
                path.write_bytes(BASE + extension)
                (root / "copy").write_bytes(b"before" + BASE + extension)
                cleaner = volcado._Anonymizer(root, {})
                cleaner.clean_contents()
                self.assertIn(str(int.from_bytes(number, "little")), cleaner.secrets)
                found = volcado.found_in(root, cleaner.secrets, cleaner.raw_secrets, own={})
                self.assertEqual({where for where, _kind, _what in found}, {"copy"})

    def _searched_for(self, *blocks: tuple[int, bytes]) -> volcado._Anonymizer:
        """A dumper that has cleaned a display with these blocks, and a copy of
        its EDID as it was in another file, `copy`."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = pathlib.Path(folder.name)
        path = root / "sys/devices/platform/gpu/drm/card0/card0-eDP-1/edid"
        path.parent.mkdir(parents=True)
        base = volcado._edid_without_serial(BASE)
        path.write_bytes(base + display_id(*blocks))
        (root / "copy").write_bytes(b"before" + base + display_id(*blocks))
        cleaner = volcado._Anonymizer(root, {})
        cleaner.clean_contents()
        self.copies = {where for where, _kind, _what in volcado.found_in(
            root, cleaner.secrets, cleaner.raw_secrets, own={})}
        return cleaner

    def test_a_container_too(self):
        self._searched_for((0x29, bytes(range(1, 17))))
        self.assertEqual(self.copies, {"copy"})

    def test_a_text_padded_with_zeros(self):
        self.assertIn("MADEUP12345", self._searched_for((0x0A, b"MADEUP12345\0\0\0")).secrets)

    def test_what_tells_no_display_from_another_isnt_looked_for(self):
        """«0001» took `/proc/net/route` out of the dump, and 1000 a network
        card's speed. Covered where they are, all the same."""
        thousand = PRODUCT[:5] + (1000).to_bytes(4, "little") + PRODUCT[9:]
        ones = PRODUCT[:5] + b"\xff" * 4 + PRODUCT[9:]
        for block in ((0x0A, b"0001"), (0x20, thousand), (0x20, ones)):
            with self.subTest(block[1].hex()):
                secrets = self._searched_for(block).secrets
                self.assertEqual([text for text in secrets if len(text) < 8 or text.lower() == "ffffffff"], [])
                covered = volcado._edid_without_serial(BASE + display_id(block))
                self.assertEqual(privacidad.edid_extension_serials(covered), [])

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
