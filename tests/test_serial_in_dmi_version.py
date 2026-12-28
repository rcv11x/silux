"""A DMI version can carry the unit's serial number: a ThinkCentre M80q
wrote «SDK0J40697 WIN 1234567890123» as its board's version, where other
Lenovo boards write «SDK0J40697 WIN». The anonymous report and the dump
cover the number and keep the rest."""

import pathlib
import tempfile
import unittest

from silux import privacidad, volcado
from tests.test_equipos import EQUIPOS, shared_snapshot

# As such a machine writes it, with a made-up number.
LENOVO = "SDK0J40697 WIN 1234567890123"
COVERED = "SDK0J40697 WIN 0000000000000"
# As a Surface writes it, and every code of it made up.
CODES = "987X:00654Y:321W:0ABCDEF9:87:06X:54Q"
CODES_COVERED = "0000:000000:0000:00000000:00:000:000"


class TestTheRule(unittest.TestCase):

    def test_a_long_run_of_digits_is_covered(self):
        self.assertEqual(privacidad.version_without_serial(LENOVO), COVERED)

    def test_what_versions_usually_say_stays(self):
        for version in ("SDK0J40697 WIN", "1.0", "Rev 1.xx", "ThinkCentre M80q", "x.x",
                        "Default string", "01 2023-06-20", "V1.0 20230620", None, ""):
            with self.subTest(version=version):
                self.assertEqual(privacidad.version_without_serial(version), version)


class TestARowOfCodes(unittest.TestCase):
    """Microsoft writes one as the version of a Surface. Nothing published says
    whether it is one unit's or its model's: covered, whole."""

    def test_covered_whole(self):
        self.assertEqual(privacidad.version_without_serial(CODES), CODES_COVERED)
        # Covered already, it is as it was.
        self.assertEqual(privacidad.version_without_serial(CODES_COVERED), CODES_COVERED)
        for version in ("10:20", "Rev 1:2:3:4", "ThinkPad X1: Gen 6"):
            with self.subTest(version):
                self.assertEqual(privacidad.version_without_serial(version), version)

    def test_in_a_sound_cards_name_too(self):
        """The kernel makes it with the DMI's, and cuts it at 80 letters."""
        alone = CODES.replace(":", "")
        for there in (alone, alone[:23], alone[:8]):
            with self.subTest(there):
                said, covered = privacidad.without_version(f"Maker-Model11th-{there}", CODES)
                self.assertEqual((said, covered), (f"Maker-Model11th-{'0' * len(there)}", there))
        # Less than that is any word's beginning, and a plain version stays.
        self.assertEqual(privacidad.without_version("Maker-987X", CODES), ("Maker-987X", None))
        self.assertEqual(privacidad.without_version("LENOVO-X-ThinkPadX1", "ThinkPad X1"),
                         ("LENOVO-X-ThinkPadX1", None))

    def test_the_dump_covers_both_and_looks_for_them_elsewhere(self):
        card = " 0 [Card           ]: driver - Card\n                      Maker-Model-{}\n"
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            for name in ("sys/devices/virtual/dmi/id", "proc/asound"):
                (root / name).mkdir(parents=True)
            version = root / "sys/devices/virtual/dmi/id/product_version"
            version.write_text(CODES + "\n")
            cards = root / "proc/asound/cards"
            cut = CODES.replace(":", "")[:23]
            for cover in (volcado._Anonymizer(root, {}).clean_contents,
                          lambda: volcado.bring_up_to_date(root)):
                version.write_text(CODES + "\n")
                cards.write_text(card.format(cut))
                cover()
                self.assertEqual(version.read_text(), CODES_COVERED + "\n")
                self.assertEqual(cards.read_text(), card.format("0" * 23))

    def test_it_names_no_machine(self):
        from silux.model import Board

        for version in (CODES, CODES_COVERED):
            board = Board(vendor="Microsoft Corporation", name="Surface Example 9",
                          system_vendor="Microsoft Corporation", system_name="Surface Example 9",
                          system_version=version, system_family="Surface")
            self.assertEqual(board.display_name, "Microsoft Corporation Surface Example 9")
        # Its own maker in front, only once.
        board = Board(vendor="Microsoft Corporation", name="Microsoft Surface Example, 9th Edition")
        self.assertEqual(board.display_name, "Microsoft Surface Example, 9th Edition")


class TestTheReport(unittest.TestCase):

    def test_the_anonymous_snapshot_covers_it(self):
        import dataclasses

        snapshot = shared_snapshot(EQUIPOS / "i5-8350u")
        board = dataclasses.replace(snapshot.board, version=LENOVO, system_version=LENOVO)
        covered = privacidad.anonymize(dataclasses.replace(snapshot, board=board)).board
        self.assertEqual((covered.version, covered.system_version), (COVERED, COVERED))


class TestTheDump(unittest.TestCase):

    def test_the_dump_covers_it_and_looks_for_it_elsewhere(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            dmi = root / "sys/devices/virtual/dmi/id"
            dmi.mkdir(parents=True)
            (dmi / "board_version").write_text(LENOVO + "\n")
            (dmi / "product_version").write_text("ThinkCentre M80q\n")
            cleaner = volcado._Anonymizer(root, {})
            cleaner.clean_contents()
            self.assertEqual((dmi / "board_version").read_text(), COVERED + "\n")
            self.assertEqual((dmi / "product_version").read_text(), "ThinkCentre M80q\n")
            self.assertIn("1234567890123", cleaner.secrets)

    def test_an_older_annex_is_brought_up_to_date(self):
        # An annex made before the rule, as the tester's 2026.12.6.1 made it.
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            dmi = root / "sys/devices/virtual/dmi/id"
            dmi.mkdir(parents=True)
            (dmi / "board_version").write_text(LENOVO + "\n")
            volcado.bring_up_to_date(root)
            self.assertEqual((dmi / "board_version").read_text(), COVERED + "\n")

    def test_the_privacy_check_finds_it_in_a_dump(self):
        from tests.test_comprobar_privacidad import _comprobador

        relative = "tests/fixtures/equipos/x/sys/devices/virtual/dmi/id/board_version"
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "board_version"
            for text, found in ((LENOVO, True), (COVERED, False), ("SDK0J40697 WIN", False),
                                (CODES, True), (CODES_COVERED, False)):
                with self.subTest(text=text):
                    path.write_text(text + "\n")
                    self.assertEqual(bool(_comprobador()._en_un_volcado(path, relative)), found)


if __name__ == "__main__":
    unittest.main()
