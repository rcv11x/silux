"""Who supports Silux, by name, and only as each asked to be named.

The names live in silux/db/donors.json, which only the author fills. About
and the two READMEs take theirs from there, and the sidebar's coffee is
always there, without a name of anyone.
"""

import json
import pathlib
import re
import tempfile
import unittest
from unittest import mock

from silux import db
from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, foto

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUBLISHED = ROOT / "silux" / "db" / "donors.json"

# The names the author has approved, written here by hand and only by the
# author: a name in donors.json that is not here fails the suite.
APPROVED: frozenset[str] = frozenset()
READMES = ("README.md", "README.es.md")
BETWEEN_MARKS = re.compile(r"<!-- donors:start -->\n(.*?)<!-- donors:end -->", re.S)


def _with(names) -> mock._patch:
    """db.donors reading another file, for as long as the test lasts."""
    folder = tempfile.mkdtemp()
    path = pathlib.Path(folder) / "donors.json"
    path.write_text(names if isinstance(names, str) else json.dumps(names), encoding="utf-8")
    db.donors.cache_clear()
    return mock.patch.object(db, "DONORS", path)


class TestTheList(unittest.TestCase):

    def tearDown(self):
        db.donors.cache_clear()

    def test_only_approved_names_are_published(self):
        published = json.loads(PUBLISHED.read_text(encoding="utf-8"))
        self.assertLessEqual(set(published), APPROVED)

    def test_once_each_and_in_order(self):
        with _with(["zeta", "Alba", "zeta", " ", 7]):
            self.assertEqual(db.donors(), ("Alba", "zeta"))

    def test_a_broken_file_names_nobody(self):
        with _with("[no es json"):
            self.assertEqual(db.donors(), ())

    def test_the_readmes_name_the_same(self):
        for readme in READMES:
            with self.subTest(readme=readme):
                found = BETWEEN_MARKS.search((ROOT / readme).read_text(encoding="utf-8"))
                self.assertIsNotNone(found)
                names = [line[2:].strip() for line in found.group(1).splitlines()
                         if line.startswith("- ")]
                self.assertEqual(names, list(db.donors()))

    def test_never_in_the_changelog(self):
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        for name in db.donors():
            with self.subTest(name=name):
                self.assertNotIn(name, changelog)


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestInAbout(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.photo = foto(EQUIPOS / "i5-10400")[0]

    def tearDown(self):
        db.donors.cache_clear()

    def _texts(self, names):
        with _with(names), pantalla.Ventana(self.photo) as window:
            window.select_section("Ajustes")
            return pantalla.textos_de(window.settings_page)

    def test_nobody_no_section(self):
        self.assertNotIn(_("about.donors").upper(), self._texts([]))

    def test_each_name(self):
        texts = self._texts(["Alba", "Bruno"])
        self.assertIn(_("about.donors").upper(), texts)
        for name in ("Alba", "Bruno"):
            self.assertIn(name, texts)


if __name__ == "__main__":
    unittest.main()
