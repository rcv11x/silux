"""Asking git which commit this copy is writes nothing in the repository.

`git status` refreshes the index as it goes, under an `index.lock`; cut short
by the five seconds it is given, it left it behind, and the next commit said
«another git process seems to be running».
"""

import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

import silux


class TestItOnlyLooks(unittest.TestCase):

    def test_the_index_isnt_written(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)

            def git(*words):
                subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@example.com",
                                "-c", "commit.gpgsign=false", "-C", folder, *words],
                               check=True, capture_output=True)

            package = root / "silux"
            package.mkdir()
            source = package / "__init__.py"
            source.write_text("", encoding="utf-8")
            git("init", "-q")
            git("add", ".")
            git("commit", "-qm", "one")
            # The same file with another date: what makes `status` refresh.
            os.utime(source, (1_000_000_000, 1_000_000_000))
            index = root / ".git" / "index"
            before = index.read_bytes()
            with mock.patch.object(silux, "__file__", str(source)), \
                    mock.patch.object(os, "geteuid", return_value=1000):
                build = silux._ask_git()
            self.assertRegex(build, r"^\d{8}\.[0-9a-f]{7,}$")
            self.assertEqual(index.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
