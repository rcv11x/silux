"""If the dump and the anonymous report ever stop agreeing on a kernel error or
a failed unit, the annex goes without them and says so, instead of not going.
"""

import json
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import annex, i18n, render, sysroot, volcado
from tests.test_annex_with_disk_errors import machine_with_errors


class TestWhatNobodyForesaw(unittest.TestCase):

    def test_an_annex_without_the_errors_and_not_none(self):
        """A dump that leaves the texts as they were, as one did."""
        with tempfile.TemporaryDirectory() as name:
            folder = pathlib.Path(name)
            with volcado.mounted(machine_with_errors(folder)), mock.patch.object(
                    volcado._Anonymizer, "_unit", lambda self, unit: unit), mock.patch.object(
                    volcado, "covered_errors", list):
                dump = volcado.dump("out", folder)
            answers = json.loads((dump / sysroot.RECORDING_FILE).read_text())
            self.assertNotIn("errores", answers["kernel"])
            self.assertNotIn("fallidos", answers["systemd"])
            removed = json.loads((dump / volcado.MANIFEST).read_text())["quitados"]
            self.assertLessEqual(
                {"grabado.json: kernel.errores", "grabado.json: systemd.fallidos"},
                {entry["ruta"] for entry in removed})
            # Each said as what it is, and not as the computer's name in a
            # text, nor counted as a file.
            texts = [entry for entry in removed if entry["ruta"].endswith(("errores", "fallidos"))]
            for language, told, thing in (
                    ("es", "un nombre dentro de un error del kernel o de un servicio que falla",
                     "archivo"),
                    ("en", "a name inside a kernel error or a service that failed", "file")):
                with self.subTest(language=language), i18n.speaking(language):
                    said = render.annex_removed(texts)
                    self.assertEqual(said.count(told), 2, said)
                    self.assertNotIn(thing, said)
                    self.assertNotIn(thing, render.annex_removed(texts[:1]))
            self.assertNotIn("Fotos", annex.to_text(dump))


if __name__ == "__main__":
    unittest.main()
