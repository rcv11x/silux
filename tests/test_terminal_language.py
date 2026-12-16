"""The terminal speaks English; the report, the language chosen in Settings.

Its options, help and messages are in English whatever the interface's
language: a terminal is read and copied into scripts and searches, and
half of it was argparse's English anyway. What it writes of the machine as
a report is content, like the window's pages: in the chosen language.
"""

import contextlib
import io
import pathlib
import tempfile
import types
import unittest
from unittest import mock

from silux import cli, i18n
from tests.test_equipos import EQUIPOS, shared_snapshot

# Letters English doesn't use.
SPANISH_LETTERS = set("áéíóúñ¿¡")


def _run(argv, language="es"):
    """`cli.main` with Settings in `language`, on a dump, without Qt: what it
    printed on each stream and its exit code."""
    # Read in the language of the moment, as the collector does: its
    # sensors' names and notes come out translated.
    collector = mock.MagicMock()
    collector.sample.side_effect = lambda: shared_snapshot(EQUIPOS / "7800x3d")
    collector.snapshot.side_effect = collector.sample.side_effect
    out, err = io.StringIO(), io.StringIO()
    before = i18n.current()
    try:
        with mock.patch("silux.settings.load",
                        return_value=types.SimpleNamespace(language=language)), \
                mock.patch.object(cli, "Collector", return_value=collector), \
                mock.patch.object(cli, "qt_can_start", return_value=False), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = cli.main(argv)
            except SystemExit as exit_:
                code = exit_.code
    finally:
        i18n.set_language(before)
    return code, out.getvalue(), err.getvalue()


class TestTheTerminalSpeaksEnglish(unittest.TestCase):

    def test_its_help(self):
        code, out, _err = _run(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("usage:", out)
        self.assertFalse(SPANISH_LETTERS & set(out), out)
        self.assertNotIn("informe", out)

    def test_its_dump(self):
        code, out, _err = _run(["--no-color"])
        self.assertEqual(code, 0)
        lines = [line for line in out.splitlines() if SPANISH_LETTERS & set(line)]
        self.assertEqual(lines, [])

    def test_its_messages_around_a_report(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "r.md"
            code, out, err = _run(["--report", str(path), "--short", "--without-permissions"])
            self.assertEqual(code, 0)
            self.assertIn(str(path), out)
            self.assertFalse(SPANISH_LETTERS & set(out + err), out + err)
            self.assertNotIn("Informe guardado", out)

    def test_its_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            code, _out, err = _run(["--report", str(pathlib.Path(folder) / "no" / "r.md"),
                                    "--short", "--without-permissions"])
        self.assertEqual(code, 1)
        self.assertNotIn("No se pudo", err)


class TestTheReportInTheChosenLanguage(unittest.TestCase):

    def test_in_spanish(self):
        code, out, _err = _run(["--report", "-", "--short", "--without-permissions"], "es")
        self.assertEqual(code, 0)
        self.assertIn("# Informe de Silux", out)

    def test_read_in_it_too(self):
        # The sensors' names and the notes come translated from the reading:
        # read in English, a Spanish report had them in English.
        code, out, _err = _run(["--report", "-", "--short", "--without-permissions"], "es")
        self.assertEqual(code, 0)
        self.assertIn("Regulador gráfico", out)
        self.assertNotIn("Graphics regulator", out)

    def test_the_terminal_is_english_again_after_it(self):
        # The report is made in Spanish; what comes after it is the
        # terminal's.
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "r.md"
            _code, out, _err = _run(["--report", str(path), "--short",
                                     "--without-permissions"], "es")
            self.assertTrue(path.read_text(encoding="utf-8").startswith("# Informe de Silux"))
        self.assertFalse(SPANISH_LETTERS & set(out), out)


if __name__ == "__main__":
    unittest.main()
