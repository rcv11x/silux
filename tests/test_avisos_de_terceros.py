"""Los avisos que piden las licencias de lo que Silux lleva de otros.

`silux/db/cpu_ids.json` sale de las tablas de libcpuid (BSD-2) y de la de
encapsulados de CPU-X (GPL-3.0 o posterior). BSD-2 pide conservar su
copyright, sus dos condiciones y su renuncia de garantía con el código, y
reproducirlos en lo que acompaña al binario. Solo se los nombraba en
Ajustes, `--db-info` y el generador; el AppImage no llevaba ni el `LICENSE`
de Silux.
"""

import os
import pathlib
import re
import tempfile
import unittest
from unittest import mock

from silux import db
from tests import qt

try:
    from PySide6.QtWidgets import QApplication, QLabel
except ImportError:                                    # pragma: no cover
    QApplication = None

RAIZ = pathlib.Path(__file__).resolve().parent.parent
AVISOS = RAIZ / "silux" / "db" / "THIRD_PARTY_NOTICES.md"
LICENSES = RAIZ / "silux" / "db" / "licenses"


def _avisos() -> str:
    return AVISOS.read_text(encoding="utf-8")


# The heading after which the notices are of what only the repository has.
REPOSITORY_ONLY = "\n# Solo en el repositorio\n"

class TestElArchivo(unittest.TestCase):

    def test_cada_fuente_de_la_tabla_tiene_su_aviso(self):
        """Se compara con lo que la tabla dice que lleva, no con una lista
        aparte: una fuente nueva sin su aviso no pasa."""
        fuentes = db.load()["sources"]
        self.assertTrue(fuentes)
        texto = _avisos()
        for nombre, datos in fuentes.items():
            with self.subTest(fuente=nombre):
                self.assertRegex(texto, rf"(?im)^## {re.escape(nombre)}\s*$")
                self.assertIn(datos["repo"].removesuffix(".git"), texto)

    def test_the_disk_table_too(self):
        """smart_units.json, from smartmontools' drivedb.h (GPL-2.0-or-later)."""
        import json

        tabla = json.loads((RAIZ / "silux" / "db" / "smart_units.json").read_text(encoding="utf-8"))
        texto = _avisos()
        for nombre, datos in tabla["sources"].items():
            with self.subTest(fuente=nombre):
                self.assertRegex(texto, rf"(?im)^## {re.escape(nombre)}\s*$")
                self.assertIn(datos["repo"], texto)
        self.assertIn("SPDX-License-Identifier: GPL-2.0-or-later", texto)

    def test_the_memory_makers_too(self):
        """jep106.json, from OpenOCD's jep106.inc (GPL-2.0-or-later, the list
        JEDEC's): its notice with the header it carries."""
        import json

        tabla = json.loads((RAIZ / "silux" / "db" / "jep106.json").read_text(encoding="utf-8"))
        texto = _avisos()
        for nombre, datos in tabla["sources"].items():
            with self.subTest(fuente=nombre):
                self.assertRegex(texto, rf"(?im)^## {re.escape(nombre)}\s*$")
                self.assertIn(datos["repo"], texto)
        self.assertIn(f"revision {tabla['revision']}", texto)
        self.assertIn("Copyright (c) 2026 JEDEC", texto)

    def test_the_intel_graphics_names_too(self):
        """intel_gpus.json, from Mesa's PCI ID tables (MIT)."""
        import json

        tabla = json.loads((RAIZ / "silux" / "db" / "intel_gpus.json").read_text(encoding="utf-8"))
        texto = _avisos()
        for nombre, datos in tabla["sources"].items():
            with self.subTest(fuente=nombre):
                self.assertRegex(texto, rf"(?im)^## {re.escape(nombre)}\s*$")
                self.assertIn(datos["repo"], texto)
        self.assertIn("Permission is hereby granted, free of charge", texto)

    def test_the_gigabyte_names_too(self):
        """gigabyte_siv.json, from the it87 driver's configs (GPL-2.0)."""
        import json

        table = json.loads((RAIZ / "silux" / "db" / "gigabyte_siv.json").read_text(encoding="utf-8"))
        notices = _avisos()
        for name, source in table["sources"].items():
            with self.subTest(source=name):
                self.assertRegex(notices, rf"(?im)^## {re.escape(name)}\s*$")
                self.assertIn(source["repo"], notices)

    def test_libdrms_names_too(self):
        """amdgpu_ids.json, from libdrm's amdgpu.ids (its code, MIT)."""
        import json

        table = json.loads((RAIZ / "silux" / "db" / "amdgpu_ids.json").read_text(encoding="utf-8"))
        notices = _avisos()
        for name, source in table["sources"].items():
            with self.subTest(source=name):
                self.assertRegex(notices, rf"(?im)^## {re.escape(name)}\s*$")
                self.assertIn(source["repo"], notices)
        self.assertIn("Copyright © 2017 Advanced Micro Devices, Inc.", notices)

    def test_every_crate_of_the_native_module_is_named(self):
        """What the native module is built with, from its lock file: a crate
        added there without its notice here fails."""
        lock = (RAIZ / "native" / "silux_bench" / "Cargo.lock").read_text(encoding="utf-8")
        crates = set(re.findall(r'^name = "(.+)"$', lock, re.M)) - {"silux_bench"}
        self.assertGreater(len(crates), 10)
        notices = AVISOS.read_text(encoding="utf-8")
        section = notices[notices.index("## PyO3"):notices.index("# Solo en el repositorio")]
        for crate in sorted(crates):
            with self.subTest(crate=crate):
                self.assertRegex(section, rf"(?<![\w-]){re.escape(crate)}(?![\w-])")
        self.assertIn("Permission is hereby granted, free of charge", section)
        # Each crate that is linked in, with its own copyright line.
        for holder in ("Copyright (c) 2019 quininer", "PyO3 Project and Contributors",
                       "Copyright (c) 2014 Alex Crichton", "The Rust Project Developers"):
            self.assertIn(holder, section)

    def test_libcpuid_con_el_aviso_entero(self):
        texto = _avisos()
        for trozo in ("Copyright 2008  Veselin Georgiev",
                      "1. Redistributions of source code must retain the above copyright",
                      "2. Redistributions in binary form must reproduce the above copyright",
                      "THIS SOFTWARE IS PROVIDED BY THE AUTHOR ``AS IS''",
                      "EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE."):
            with self.subTest(trozo=trozo[:40]):
                self.assertIn(trozo, texto)

    def test_cpux_con_su_copyright(self):
        texto = _avisos()
        self.assertIn("Copyright © 2014-2025 The Tumultuous Unicorn Of Darkness", texto)
        self.assertIn("either version 3 of the License, or", texto)


class TestInsideEachAppImage(unittest.TestCase):
    """What the packages carry besides Silux. They shipped Qt, PySide6, glib
    and OpenSSL without a word on their licences or on where their source
    is, which the GPL, the LGPL and the Apache-2.0 ask for."""

    def setUp(self):
        notices = _avisos()
        start = notices.index("\n# Dentro de cada AppImage\n")
        self.section = notices[start:notices.index(REPOSITORY_ONLY)]

    def test_each_copyleft_library_says_its_licence_and_where_its_source_is(self):
        for name, licence, source in (
                ("Qt", "GPL-3.0", "https://download.qt.io/archive/qt/"),
                ("PySide6", "GPL-3.0", "https://download.qt.io/official_releases/QtForPython/"),
                ("glib", "LGPL-2.1", "https://launchpad.net/ubuntu/+source/glib2.0"),
                ("libsystemd", "LGPL-2.1", "https://launchpad.net/ubuntu/+source/systemd"),
                ("libgcrypt", "LGPL-2.1", "https://launchpad.net/ubuntu/+source/libgcrypt20"),
                ("libgpg-error", "LGPL-2.1", "https://launchpad.net/ubuntu/+source/libgpg-error"),
                ("libfuse", "LGPL-2.1", "https://github.com/libfuse/libfuse/releases/")):
            with self.subTest(library=name):
                for said in (name, licence, source):
                    self.assertIn(said, self.section)

    def test_each_appimage_has_its_versions_and_their_source(self):
        """Qt's and PySide6's, as the packager chooses them, one source for
        each: the GPL asks where the source of the copy handed out is."""
        import tools.build_appimage as build
        from tests.test_empaquetado import _admite

        for name, folder in (("Qt", r"/archive/qt/[\d.]+/([\d.]+)/single/"),
                             ("PySide6 y shiboken6", r"/PySide6-([\d.]+)-src/")):
            row = next(line for line in self.section.splitlines() if line.startswith(f"| {name} |"))
            versions = [cell.strip() for cell in row.split("|")[2:5]]
            with self.subTest(name):
                self.assertEqual(re.findall(folder, row), versions)
                for asked, version in zip((build.RANGO_PYSIDE[False], build.RANGO_PYSIDE[True],
                                           build.ARM_PYSIDE), versions):
                    self.assertTrue(_admite(asked, version), (asked, version))

    def test_the_sentences_two_licences_ask_for(self):
        self.assertIn("This software is based in part on the work of the Independent JPEG Group",
                      self.section)
        self.assertIn("The FreeType Project", self.section)

    def test_the_licence_texts_named_are_there_whole(self):
        named = set(re.findall(r"silux/db/licenses/([\w.-]+\.txt)", _avisos()))
        self.assertEqual(named, {p.name for p in LICENSES.glob("*")})
        for name, last in (("LGPL-2.1.txt", "END OF TERMS AND CONDITIONS"),
                           ("Apache-2.0.txt", "END OF TERMS AND CONDITIONS")):
            with self.subTest(text=name):
                self.assertIn(last, (LICENSES / name).read_text(encoding="utf-8"))

    def test_about_says_qts_licence(self):
        import json

        for language in ("es", "en"):
            texts = json.loads((RAIZ / "silux" / "db" / "lang" / f"{language}.json")
                               .read_text(encoding="utf-8"))
            with self.subTest(language=language):
                self.assertIn("GPL-3.0", texts["about.qt"])

    def test_a_release_says_where_the_source_is(self):
        notes = (RAIZ / ".github" / "release-notes.md").read_text(encoding="utf-8")
        link = "silux/db/THIRD_PARTY_NOTICES.md#dentro-de-cada-appimage"
        self.assertEqual(notes.count(link), 2)               # once in each language


class TestVaConElPrograma(unittest.TestCase):

    def test_en_el_paquete_de_pip(self):
        texto = (RAIZ / "pyproject.toml").read_text(encoding="utf-8")
        archivos = re.search(r"^license-files\s*=\s*\[(.*?)\]", texto, re.M | re.S)
        self.assertIsNotNone(archivos)
        self.assertIn('"silux/db/THIRD_PARTY_NOTICES.md"', archivos.group(1))
        self.assertIn('"LICENSE"', archivos.group(1))
        # The NVIDIA logos', which this package carries too.
        self.assertIn('"silux/db/licenses/*.txt"', archivos.group(1))

    def test_dentro_del_appimage(self):
        import tools.build_appimage as build
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(build, "APPDIR", pathlib.Path(tmp) / "silux.AppDir"):
            build.copiar_silux()
            doc = build.APPDIR / "usr" / "share" / "doc" / "silux"
            self.assertEqual((doc / "LICENSE").read_bytes(), (RAIZ / "LICENSE").read_bytes())
            self.assertEqual((doc / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8"),
                             _avisos())
            # Y junto a la tabla, que es lo que lee «Acerca de».
            self.assertTrue((build.APPDIR / "usr" / "lib" / "python" / "silux" / "db"
                             / "THIRD_PARTY_NOTICES.md").is_file())
            inside = build.APPDIR / "usr" / "lib" / "python" / "silux" / "db" / "licenses"
            self.assertEqual({p.name: p.read_bytes() for p in inside.glob("*")},
                             {p.name: p.read_bytes() for p in LICENSES.glob("*")})
            self.assertIn("usr/lib/python/silux/db/licenses/", _avisos())


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestEnAcercaDe(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        parche = mock.patch.dict(os.environ, {"XDG_DATA_HOME": tmp.name})
        parche.start()
        self.addCleanup(parche.stop)
        from silux.ui import theme
        from silux.ui.pages.about import AboutPage
        self.pagina = AboutPage(theme.palette_for(self.app, "dark"))
        self.addCleanup(self.pagina.deleteLater)
        self.pagina.resize(1200, 900)
        self.pagina.show()
        # Folded by default (tests/test_about.py): opened, it names them.
        self.pagina.third_party.set_abierto(True)
        self.app.processEvents()

    def test_dice_de_donde_salen_los_datos_y_de_quien_son(self):
        texto = " ".join(w.text() for w in self.pagina.findChildren(QLabel)
                         if w.isVisibleTo(self.pagina))
        for quien in ("libcpuid", "Veselin Georgiev", "CPU-X",
                      "The Tumultuous Unicorn Of Darkness"):
            with self.subTest(quien=quien):
                self.assertIn(quien, texto)

    def test_every_source_with_a_notice_is_named(self):
        # Each section of the notices, by the name the page gives it.
        names = {"amd.com": "AMD"}
        texto = " ".join(w.text() for w in self.pagina.findChildren(QLabel)
                         if w.isVisibleTo(self.pagina))
        # What the program is made with. What only the repository carries
        # (the suite's font) is no part of it, and About doesn't name it.
        notices, only_here = AVISOS.read_text(encoding="utf-8").split(REPOSITORY_ONLY)
        for heading in re.findall(r"^## (.+)$", notices, re.M):
            with self.subTest(heading=heading):
                self.assertIn(names.get(heading, heading), texto)
        for heading in re.findall(r"^## (.+)$", only_here, re.M):
            with self.subTest(heading=heading):
                self.assertNotIn(heading, texto)

    def test_the_suites_font_has_its_notice_among_the_repositorys(self):
        only_here = AVISOS.read_text(encoding="utf-8").split(REPOSITORY_ONLY)[1]
        self.assertEqual(re.findall(r"^## (.+)$", only_here, re.M), ["DejaVu"])
        licence = (qt.FONTS / "LICENSE").read_text(encoding="utf-8")
        for line in ("Fonts are (c) Bitstream (see below). DejaVu changes are in public domain.",
                     "Copyright (c) 2003 by Bitstream, Inc. All Rights Reserved. Bitstream Vera is",
                     "Copyright (c) 2006 by Tavmjong Bah. All Rights Reserved."):
            with self.subTest(line=line):
                self.assertIn(line, only_here)
                self.assertIn(line, licence)

    def test_el_boton_enseña_los_avisos_enteros(self):
        self.pagina.notices_button.click()
        self.app.processEvents()
        dialogo = self.pagina.notices
        self.addCleanup(dialogo.close)
        self.assertTrue(dialogo.isVisible())
        self.assertIn("Redistribution and use in source and binary forms",
                      dialogo.text.toPlainText())

    def test_los_enlaces_se_leen_sobre_el_fondo(self):
        """El azul de serie no se leía sobre el fondo oscuro; se vio en la
        captura. Van del color del acento."""
        self.pagina.notices_button.click()
        self.app.processEvents()
        documento = self.pagina.notices.text.document()
        self.addCleanup(self.pagina.notices.close)
        colores = set()
        bloque = documento.begin()
        while bloque.isValid():
            trozo = bloque.begin()
            while not trozo.atEnd():
                formato = trozo.fragment().charFormat()
                if formato.isAnchor():
                    colores.add(formato.foreground().color().name().lower())
                trozo += 1
            bloque = bloque.next()
        self.assertEqual(colores, {self.pagina._p.accent.lower()})


if __name__ == "__main__":
    unittest.main()
