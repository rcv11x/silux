"""What `tools/dump_fingerprint.py` calls a change.

It is run before a branch is joined, to see that no machine's data moved. A
dump the branch brings has nothing to be compared with, so it isn't one; a
dump that is gone is, or the rest would be all the same with one less.
"""

import contextlib
import io
import pathlib
import tempfile
import unittest
from unittest import mock

from tests import test_equipos
from tests.test_equipos import EQUIPOS
from tools import dump_fingerprint

DUMP = "i5-10400"


class TestWhatIsAChange(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = pathlib.Path(tmp.name)
        patch = mock.patch.object(test_equipos, "volcados", lambda: [EQUIPOS / DUMP])
        patch.start()
        self.addCleanup(patch.stop)
        self._run("--save")

    def _run(self, mode: str) -> tuple[int, list[str]]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = dump_fingerprint.main([mode, "--dir", str(self.folder)])
        return code, out.getvalue().splitlines()

    def test_the_same_code_gives_the_same(self):
        code, said = self._run("--compare")
        self.assertEqual(code, 0)
        # Its JSON, its report and what the terminal says of it.
        self.assertEqual(said, [f"same     {DUMP}.{kind}" for kind in ("json", "md", "txt")])

    def test_one_line_of_the_terminal_is_a_change(self):
        saved = self.folder / f"{DUMP}.txt"
        text = saved.read_text(encoding="utf-8")
        self.assertIn("i5-10400", text)
        saved.write_text(text.replace("i5-10400", "i5-10500", 1), encoding="utf-8")
        code, said = self._run("--compare")
        self.assertEqual(code, 1)
        self.assertIn(f"changed  {DUMP}.txt", said)

    def test_a_dump_that_wasnt_there_is_new(self):
        for saved in self.folder.iterdir():
            saved.unlink()
        code, said = self._run("--compare")
        self.assertEqual(code, 0)
        self.assertEqual(said, [f"new      {DUMP}.{kind}" for kind in ("json", "md", "txt")])

    def test_one_that_is_gone_is_a_change(self):
        (self.folder / "gone-machine.json").write_text("{}\n", encoding="utf-8")
        code, said = self._run("--compare")
        self.assertEqual(code, 1)
        self.assertIn("gone     gone-machine.json", said)


if __name__ == "__main__":
    unittest.main()
