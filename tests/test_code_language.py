"""New code is in English: its names, its comments and its docstrings.

What is older is on a list that only gets shorter (`tools/code_language.py`)."""

import subprocess
import unittest

from tools import code_language

HELP = "\nIn English, please; what is old is on tests/fixtures/spanish_code.json (tools/code_language.py)"


def _git(*arguments) -> str:
    done = subprocess.run(["git", "-C", str(code_language.ROOT), *arguments], capture_output=True, text=True)
    return done.stdout if done.returncode == 0 else ""


class TestTheCode(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.found = code_language.in_the_code()
        cls.listed = code_language.listed()

    def test_nothing_new_is_in_spanish(self):
        new = code_language.more(self.found, self.listed)
        self.assertEqual(new, [], HELP)

    def test_what_is_gone_is_off_the_list(self):
        gone = code_language.more(self.listed, self.found)
        self.assertEqual(gone, [], "\nWell done: python3 tools/code_language.py --write")

    def test_the_list_only_gets_shorter(self):
        # Against the one committed, and the one before it.
        file = code_language.LIST.relative_to(code_language.ROOT).as_posix()
        commits = _git("log", "-2", "--format=%H", "--", file).split()
        if not commits:
            self.skipTest("no history here")
        for commit in commits:
            if text := _git("show", f"{commit}:{file}"):
                self.assertEqual(code_language.grown(self.listed, code_language.listed(text)), [], HELP)


class TestTheCheck(unittest.TestCase):

    def setUp(self):
        self.words = code_language.spanish_words()

    def test_it_sees_a_name_wherever_it_is_given(self):
        for line in ("carpeta = 1", "def f(ruta): pass", "def mover_archivo(): pass", "class LaVentana: pass",
                     "self._anchoDeFila = 1", "for fila in rows: pass", "with x as archivo: pass",
                     "import os as sistema", "f = lambda valor: 1", "[celda for celda in row]",
                     "try: pass\nexcept OSError as fallo: pass", "año = 1", "async def leer(): pass",
                     "(uno, b) = 1, 2", "if (boton := 1): pass", "def f(*filas, **opciones): pass"):
            self.assertTrue(code_language.in_source(line, self.words), line)

    def test_and_a_comment(self):
        for source in ("# Lo que se lee de la tabla.", '"""Una fila por cada sensor que hay."""',
                       "def f():\n    '''Devuelve la ruta del archivo.'''",
                       "x = 1  # el ancho de la columna\n"):
            self.assertEqual(code_language.in_source(source, self.words), {code_language.PROSE: 1}, source)

    def test_english_passes(self):
        # With a text of the interface or an old name in it, and what is used
        # and not given.
        for source in ("folder = 1", "def move_file(path, on=True): pass", "class TheWindow: pass",
                       "# «Desinstalar Silux…»: what goes, and what stays.",
                       "# The old `carpeta_de_datos` is what this one was.",
                       '"""The width of a column, and of the row it is in."""',
                       "x = carpeta(ruta)", "x = 'la carpeta de los datos'", "x['ancho'] = 1",
                       "sin = cos = 1", "total = version = control = 1", "VAN_GOGH = 1", "# noqa: E501"):
            self.assertEqual(code_language.in_source(source, self.words), {}, source)

    def test_another_one_of_an_old_name_is_new(self):
        before = {"a.py": {"fila": 2, "comments": 1}}
        self.assertEqual(code_language.more({"a.py": {"fila": 3, "comments": 1}}, before),
                         ["a.py: fila (3, 2 before)"])
        self.assertEqual(code_language.more({"a.py": {"fila": 1}}, before), [])
        self.assertEqual(code_language.more({"b.py": {"fila": 1}}, before), ["b.py: fila"])

    def test_moved_to_another_file_it_isn_t_more(self):
        before = {"a.py": {"fila": 2}}
        self.assertEqual(code_language.grown({"a.py": {"fila": 1}, "b.py": {"fila": 1}}, before), [])
        self.assertEqual(code_language.grown({"a.py": {"fila": 2}, "b.py": {"fila": 1}}, before), ["fila"])


if __name__ == "__main__":
    unittest.main()
