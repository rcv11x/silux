"""That a report's raw data fit where it is sent: what isn't read to describe
the machine doesn't go, no file takes more than its share, and what is cut is
said.

A Raspberry Pi's report weighed 2.7 MB for its server's 1 MB (December 2026):
its Wi-Fi's firmware, whole and in hexadecimal, as it hangs from a link in
Debian's /etc/alternatives.
"""

import contextlib
import json
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import annex, i18n, report_send, sysroot, volcado
from silux.collector import Collector
from tests.test_annex_on_other_machines import EQUIPOS, _dump, _link, _machine


@contextlib.contextmanager
def _reading(path: pathlib.Path):
    """The Collector also reads this, by where its links end, as it reads
    which chip a firmware file is for."""
    snapshot = Collector.snapshot

    def reading(self):
        with open(os.path.realpath(path), "rb") as file:
            file.read(1)
        return snapshot(self)

    with mock.patch.object(Collector, "snapshot", reading):
        yield


def _program(root: pathlib.Path, path: str, size: int) -> None:
    file = root / path.lstrip("/")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(bytes(range(256)) * (size // 256))


class TestWhatIsLeftOut(unittest.TestCase):

    def test_a_firmware_by_debians_alternatives(self):
        """Neither it nor the programs chosen on that machine, which are its
        neighbours there."""
        with _machine("i5-12450h") as (root, out):
            _program(root, "/usr/lib/firmware/cypress/card-standard.bin", 600 << 10)
            _link(root, "/etc/alternatives/card.bin", "../../usr/lib/firmware/cypress/card-standard.bin")
            _link(root, "/etc/alternatives/editor", "../../usr/bin/nano")
            _link(root, "/usr/lib/firmware/brcm/card.bin", "../../../../etc/alternatives/card.bin")
            with _reading(root / "usr/lib/firmware/brcm/card.bin"):
                folder, manifest, everything = _dump(out)
            self.assertFalse((folder / "etc/alternatives").exists())
            self.assertNotIn(b"nano", everything)
            self.assertNotIn("recortados", manifest)

    def test_the_first_process_program_where_it_can_be_read(self):
        """By root, or in a container: which one it is, is all that is asked,
        and its link says it. With the program in its place it said nothing."""
        with _machine("i5-12450h") as (root, out):
            _program(root, "/usr/lib/systemd/systemd", 185_000)
            _link(root, "/proc/1/exe", "../../usr/lib/systemd/systemd")
            folder, manifest, _bytes = _dump(out)
            self.assertEqual(os.readlink(folder / "proc/1/exe"), "../../usr/lib/systemd/systemd")
            self.assertNotIn("recortados", manifest)
            self.assertLess(len(annex.to_text(folder).encode()), report_send.MAX_BYTES // 2)
            self.assertEqual(volcado.snapshot_of(folder).system.init, "systemd")


class TestAFilesShare(unittest.TestCase):

    def test_what_fits(self):
        most, line = volcado.MAX_WRITTEN, b"a line of text\n"
        for why, data, kept in (
                ("nothing", b"", b""),
                ("text", line * 9, line * 9),
                ("text to the byte", b"x" * most, b"x" * most),
                ("more text", line * most, line * (most // len(line))),
                ("text in one line too long", b"x" * (most + 1), None),
                ("a letter where it is cut", ("ñ" * 99 + "\n").encode() * most,
                 ("ñ" * 99 + "\n").encode() * (most // 199)),
                ("few bytes", bytes(range(256)), bytes(range(256))),
                ("bytes that take five times as much", bytes(range(256)) * (most // 1024), None)):
            with self.subTest(why):
                self.assertEqual(volcado._what_fits(data), kept)

    def test_what_is_cut_is_said(self):
        with _machine("i5-12450h") as (root, out):
            cpuinfo = root / "proc/cpuinfo"
            one = cpuinfo.read_bytes()
            cpuinfo.write_bytes(one * (400_000 // len(one) + 1))
            edid = next(root.glob("sys/devices/pci0000:00/**/edid"))
            edid.write_bytes(edid.read_bytes() + bytes(range(256)) * 400)
            folder, manifest, _bytes = _dump(out)
            where = sysroot.unrooted(str(edid))
            left = (folder / "proc/cpuinfo").read_bytes()
            edid_left = (folder / where.lstrip("/")).exists()
            block = annex.to_text(folder)
        self.assertEqual([cut["ruta"] for cut in manifest["recortados"]], ["/proc/cpuinfo", where])
        self.assertEqual([cut["van"] for cut in manifest["recortados"]], [len(left), 0])
        self.assertTrue(volcado.MAX_WRITTEN - 4096 < len(left) <= volcado.MAX_WRITTEN)
        self.assertFalse(edid_left)
        self.assertLess(len(block.encode()), report_send.MAX_BYTES)
        for language, words in (("es", "Por su tamaño, esto no va entero: /proc/cpuinfo ("),
                                ("en", "Too large to go whole: /proc/cpuinfo (")):
            with i18n.speaking(language):
                for preview in (True, False):
                    text = annex.section(block, None, preview=preview)
                    self.assertIn(words, text)
                    self.assertIn(where, text)
        # And a report's is a dump again.
        with tempfile.TemporaryDirectory() as tmp:
            annex.to_folder(block, pathlib.Path(tmp) / "again")
            self.assertEqual((pathlib.Path(tmp) / "again/proc/cpuinfo").read_bytes(), left)

    def test_nothing_is_cut_from_the_machines_there_are(self):
        for dump in sorted(p for p in EQUIPOS.iterdir() if p.is_dir()):
            with self.subTest(dump.name):
                self.assertNotIn("recortados", json.loads((dump / volcado.MANIFEST).read_text()))
                for file in dump.rglob("*"):
                    if file.is_file() and not file.is_symlink() and file.parent != dump:
                        data = file.read_bytes()
                        self.assertEqual(volcado._what_fits(data), data, file)


if __name__ == "__main__":
    unittest.main()
