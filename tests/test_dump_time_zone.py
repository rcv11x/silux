"""A dump and an annex keep UTC as their time zone, never the machine's.

The report covers its time zone, but each dump's `etc/localtime` was its
machine's zoneinfo file (December 2026): 24 published dumps said where their
tester lives, «America/Kentucky/Louisville» among them. The author's
decision: every dump and annex keeps UTC.
"""

import pathlib
import tempfile
import unittest

from silux import volcado

EQUIPOS = pathlib.Path(__file__).parent / "fixtures" / "equipos"


class TestUtc(unittest.TestCase):

    def test_a_machines_zone_becomes_utc(self):
        with tempfile.TemporaryDirectory(prefix=volcado.WORK_PREFIXES[0]) as tmp:
            root = pathlib.Path(tmp)
            (root / "etc/zoneinfo/Australia").mkdir(parents=True)
            (root / "etc/zoneinfo/Australia/Melbourne").write_bytes(b"TZif2 Melbourne")
            (root / ".host-etc").mkdir()
            (root / ".host-etc/localtime").symlink_to("../etc/zoneinfo/Australia/Melbourne")
            (root / "etc/localtime").symlink_to("../.host-etc/localtime")
            volcado.utc_time_zone(root)
            self.assertEqual((root / "etc/localtime").read_bytes(), volcado.UTC_ZONE)
            self.assertFalse((root / "etc/localtime").is_symlink())
            self.assertEqual((root / ".host-etc/localtime").read_bytes(), volcado.UTC_ZONE)
            self.assertFalse((root / "etc/zoneinfo").exists())

    def test_a_dump_without_one_gets_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            volcado.utc_time_zone(pathlib.Path(tmp))
            self.assertFalse((pathlib.Path(tmp) / "etc/localtime").exists())

    def test_every_dump_keeps_utc(self):
        for localtime in sorted(EQUIPOS.glob("*/etc/localtime")):
            with self.subTest(dump=localtime.parent.parent.name):
                self.assertEqual(localtime.read_bytes(), volcado.UTC_ZONE)
        self.assertEqual(list(EQUIPOS.glob("*/etc/zoneinfo")), [])

    def test_utc_is_utc(self):
        self.assertTrue(volcado.UTC_ZONE.startswith(b"TZif2"))
        self.assertTrue(volcado.UTC_ZONE.endswith(b"\nUTC0\n"))


if __name__ == "__main__":
    unittest.main()
