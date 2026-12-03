"""`providers.base.read_text`, which nearly every reading goes through.

It reads with `os.open` and `os.read`, without the text file objects of
`open()`: hundreds of small files a sample. What it gives must not change:
the text stripped, undecodable bytes replaced, a file of any length whole,
and None for what is not there.
"""

import os
import pathlib
import tempfile
import unittest

from silux.providers.base import read_int, read_text


class TestReadText(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)

    def file(self, content: bytes) -> str:
        path = self.folder / f"f{len(list(self.folder.iterdir()))}"
        path.write_bytes(content)
        return str(path)

    def test_stripped(self):
        self.assertEqual(read_text(self.file(b"  4200000\n")), "4200000")

    def test_undecodable_bytes_are_replaced(self):
        self.assertEqual(read_text(self.file(b"Intel\xff\n")), "Intel�")

    def test_a_long_file_whole(self):
        """/proc/cpuinfo of a big processor runs past any single read."""
        lines = b"".join(b"processor\t: %d\n" % n for n in range(40_000))
        self.assertEqual(read_text(self.file(lines)), lines.decode().strip())

    def test_what_is_not_there(self):
        self.assertIsNone(read_text(str(self.folder / "missing")))
        self.assertIsNone(read_text(str(self.folder)))          # a folder
        self.assertIsNone(read_text("/sys/bad\0path"))

    def test_an_unreadable_file(self):
        if os.geteuid() == 0:
            self.skipTest("root reads anything")
        path = self.file(b"secret")
        os.chmod(path, 0)
        self.assertIsNone(read_text(path))

    def test_read_int_on_top(self):
        self.assertEqual(read_int(self.file(b"0x1f\n")), 31)
        self.assertIsNone(read_int(self.file(b"n/a\n")))


if __name__ == "__main__":
    unittest.main()
