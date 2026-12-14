"""The annex numbers the chosen mounts as the report's body does (M7).

A B560M desktop on a live USB: the body numbers the disks' partitions
(`privacidad.mount_substitutes`), so its Ventoy partition was «unidad1»;
the annex numbered every mount by its order in /proc/self/mounts, and there
the live system's squashfs came first and took «unidad1». Nothing leaked,
but the two halves of one report called the same folder by two names. Now
the annex starts from the body's numbers and goes on with the rest.
"""

import contextlib
import pathlib
import tempfile
import unittest

from silux import volcado

EQUIPOS = pathlib.Path(__file__).resolve().parent / "fixtures" / "equipos"

MOUNTS = ("/dev/loop0 /media/live squashfs ro,relatime 0 0\n"
          "/dev/sdb1 /media/ana/FOTOS exfat rw,relatime 0 0\n")


class TestTheAnonymizer(unittest.TestCase):

    def test_the_bodys_number_first_and_the_rest_after(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        mounts = root / "proc" / "self" / "mounts"
        mounts.parent.mkdir(parents=True)
        mounts.write_text(MOUNTS)
        volcado._Anonymizer(root, {}, {"/media/ana/FOTOS": "/media/unidad1"}).clean_contents()
        self.assertEqual([line.split()[1] for line in mounts.read_text().splitlines()],
                         ["/media/unidad2", "/media/unidad1"])


@contextlib.contextmanager
def _dumped(dump: str):
    with volcado.mounted(EQUIPOS / dump), tempfile.TemporaryDirectory() as out:
        yield volcado.dump("otro", pathlib.Path(out), own={})


class TestTheDump(unittest.TestCase):

    def test_the_b560ms_ventoy_is_unidad1_in_both(self):
        # Its sdb1, the Ventoy partition, is the body's «unidad1».
        with _dumped("i5-10400-b560m") as folder:
            lines = (folder / "proc" / "self" / "mounts").read_text().splitlines()
            where = {line.split()[0]: line.split()[1] for line in lines
                     if line.split()[1].startswith("/media/")}
        self.assertEqual(where, {"/dev/mapper/VentoyPart": "/media/unidad1",
                                 "/dev/loop0": "/media/unidad2"})


if __name__ == "__main__":
    unittest.main()
