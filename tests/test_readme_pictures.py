"""What the README's pictures don't show: Spanish in the English ones, an IP
address, or CPU's and Graphics' charts without their guides.

The anonymizer names what it covers in Spanish whatever the window's
language («/media/unidad1»), and one of the first English pictures showed it.
"""

import dataclasses
import json
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import i18n
from silux.privacidad import anonymize
from silux.settings import Preferences
from silux.ui import theme
from tests import geometry, qt
from tests.test_equipos import EQUIPOS, shared_snapshot
from tools import capturas_readme


class TestNoAddress(unittest.TestCase):
    def test_none_is_left_and_the_rest_is_the_same(self):
        covered = anonymize(shared_snapshot(EQUIPOS / "5800x3d"))
        self.assertTrue(any(interface.ipv4 for interface in covered.network))
        bare = capturas_readme.without_addresses(covered)
        for interface in bare.network:
            self.assertEqual((interface.ipv4, interface.netmask, interface.ipv6, interface.gateway),
                             (None, None, (), None))
        self.assertEqual([i.name for i in bare.network], [i.name for i in covered.network])
        self.assertIs(bare.cpu, covered.cpu)


class TestWhatIsWrong(unittest.TestCase):
    def setUp(self):
        qt.app()
        self.addCleanup(i18n.set_language, "es")
        self.addCleanup(qt.reset_theme)

    def _said(self, language, size, asked):
        from silux.ui.app import MainWindow

        i18n.set_language(language)
        theme.apply(qt.app(), "dark", "normal", theme.letter_size("normal", *size))
        window = MainWindow(Preferences(window_width=size[0], window_height=size[1],
                                        font_scale="normal", language=language).normalized())
        self.addCleanup(qt.close_and_delete, window)
        window.resize(*size)
        window.show()
        for _n in range(3):
            window._on_sample(shared_snapshot(EQUIPOS / "5800x3d"))
        said = {}
        for section in ("nav.home", "nav.cpu", "nav.graphics"):
            window.select_section(section)
            geometry.settle(qt.app(), 6)
            said[section] = capturas_readme.what_is_wrong(window.stack.currentWidget(), asked)
        return said

    def test_nothing_at_the_pictures_size(self):
        size = tuple(map(int, capturas_readme.SIZE.split("x")))
        for language in ("es", "en"):
            with self.subTest(language=language):
                self.assertFalse(any(self._said(language, size, language).values()))

    def test_a_narrower_window_has_no_guides(self):
        said = self._said("es", (1280, 800), "es")
        self.assertIn("una gráfica sin sus guías", said["nav.cpu"])

    def test_a_window_in_spanish_isnt_an_english_picture(self):
        size = tuple(map(int, capturas_readme.SIZE.split("x")))
        for section, wrong in self._said("es", size, "en").items():
            with self.subTest(section=section):
                self.assertTrue([one for one in wrong if one.startswith("en español")])


class TestItsFolders(unittest.TestCase):
    def test_their_tests_are_copied_and_nothing_else(self):
        with tempfile.TemporaryDirectory() as folder:
            theirs, own = pathlib.Path(folder) / "theirs", pathlib.Path(folder) / "own"
            (theirs / "silux").mkdir(parents=True)
            own.mkdir()
            for name in ("cpu-tests.json", "silux.db", "silux.log"):
                (theirs / "silux" / name).write_text(json.dumps([]), encoding="utf-8")
            with mock.patch.dict(os.environ, XDG_DATA_HOME=str(theirs)):
                given = capturas_readme.data_for("es", own)
            self.assertEqual(set(given), {"XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"})
            for path in given.values():
                self.assertEqual(pathlib.Path(path).parent, own)
            copied = pathlib.Path(given["XDG_DATA_HOME"]) / "silux"
            self.assertEqual([path.name for path in copied.iterdir()], ["cpu-tests.json"])


class TestInEnglish(unittest.TestCase):
    def test_a_numbered_substitute(self):
        for covered, english in (("/media/unidad1", "/media/drive1"),
                                 ("/dev/mapper/volumen12-root", "/dev/mapper/volume12-root"),
                                 ("interfaz2", "interface2"), ("unidad", "unidad"),
                                 ("comunidad1", "comunidad1"), ("/media/unidad1x", "/media/unidad1x")):
            with self.subTest(covered=covered):
                self.assertEqual(capturas_readme.in_english(covered), english)

    def test_a_whole_snapshot(self):
        """The mounts change and nothing else does."""
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        first, *others = snapshot.disks
        partition, *rest = first.partitions
        covered = dataclasses.replace(snapshot, disks=(dataclasses.replace(first, partitions=(
            dataclasses.replace(partition, mountpoint="/media/unidad1"), *rest)), *others))
        english = capturas_readme.in_english(covered)
        self.assertEqual(english.disks[0].partitions[0].mountpoint, "/media/drive1")
        self.assertNotIn("unidad1", repr(english))
        # What has nothing covered is the same object, not a copy.
        self.assertIs(english.cpu, snapshot.cpu)
        self.assertEqual(english.board, snapshot.board)


if __name__ == "__main__":
    unittest.main()
