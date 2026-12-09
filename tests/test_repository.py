"""What git does with the repository's files (`.gitattributes`)."""

import pathlib
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _attributes(path: str) -> dict[str, str]:
    """Each attribute git gives `path`: «set», «unset», «unspecified» or a
    value."""
    out = subprocess.run(["git", "-C", str(ROOT), "check-attr", "-a", "--", path],
                         capture_output=True, text=True, check=True).stdout
    found = {}
    for line in out.splitlines():
        _path, name, value = line.split(": ", 2)
        found[name] = value
    return found


@unittest.skipUnless(shutil.which("git") and (ROOT / ".git").exists(),
                     "needs git and the repository")
class TestGitAttributes(unittest.TestCase):

    def test_no_dump_byte_is_converted(self):
        """A dump is /sys and /proc as the machine had them: a
        `core.autocrlf` must not touch a byte of it, text or not."""
        for path in ("tests/fixtures/equipos/i5-10400/proc/cpuinfo",
                     "tests/fixtures/screens/i5-10400.md"):
            with self.subTest(path=path):
                self.assertEqual(_attributes(path).get("text"), "unset")

    def test_binaries_are_binaries(self):
        for path in ("capturas/es/inicio.webp", "silux/ui/assets/render-teaser.jpg",
                     "native/silux_bench/src/cpu/render/table.bin"):
            with self.subTest(path=path):
                attributes = _attributes(path)
                self.assertEqual(attributes.get("binary"), "set")
                self.assertEqual(attributes.get("text"), "unset")

    def test_github_counts_code_as_code(self):
        """The dumps are copied machines and the CPU table is generated:
        neither is the project's code in GitHub's languages."""
        self.assertEqual(_attributes("tests/fixtures/equipos/i5-10400/proc/cpuinfo")
                         .get("linguist-vendored"), "set")
        self.assertEqual(_attributes("silux/db/cpu_ids.json").get("linguist-generated"),
                         "set")
        self.assertNotIn("linguist-vendored", _attributes("silux/model.py"))


if __name__ == "__main__":
    unittest.main()
