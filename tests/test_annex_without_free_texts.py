"""If the dump and the anonymous report ever stop agreeing on a kernel error or
a failed unit, the annex goes without them and says so, instead of not going.
"""

import json
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import annex, render, sysroot, volcado
from tests.test_annex_with_disk_errors import machine_with_errors


class TestWhatNobodyForesaw(unittest.TestCase):

    def test_an_annex_without_the_errors_and_not_none(self):
        """A dump that leaves the texts as they were, as one did."""
        with tempfile.TemporaryDirectory() as name:
            folder = pathlib.Path(name)
            with volcado.mounted(machine_with_errors(folder)), mock.patch.object(
                    volcado._Anonymizer, "_free_text", lambda self, text, rule: text):
                dump = volcado.dump("out", folder)
            answers = json.loads((dump / sysroot.RECORDING_FILE).read_text())
            self.assertNotIn("errores", answers["kernel"])
            self.assertNotIn("fallidos", answers["systemd"])
            removed = json.loads((dump / volcado.MANIFEST).read_text())["quitados"]
            self.assertLessEqual(
                {"grabado.json: kernel.errores", "grabado.json: systemd.fallidos"},
                {entry["ruta"] for entry in removed})
            self.assertIn("kernel.errores", render.annex_removed(removed))
            self.assertNotIn("Fotos", annex.to_text(dump))


if __name__ == "__main__":
    unittest.main()
