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


class TestTheRule(unittest.TestCase):

    def test_a_long_run_of_digits_is_covered(self):
        self.assertEqual(privacidad.version_without_serial(LENOVO), COVERED)

    def test_what_versions_usually_say_stays(self):
        for version in ("SDK0J40697 WIN", "1.0", "Rev 1.xx", "ThinkCentre M80q", "x.x",
                        "Default string", "01 2023-06-20", "V1.0 20230620", None, ""):
            with self.subTest(version=version):
                self.assertEqual(privacidad.version_without_serial(version), version)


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
            for text, found in ((LENOVO, True), (COVERED, False), ("SDK0J40697 WIN", False)):
                with self.subTest(text=text):
                    path.write_text(text + "\n")
                    self.assertEqual(bool(_comprobador()._en_un_volcado(path, relative)), found)


if __name__ == "__main__":
    unittest.main()
