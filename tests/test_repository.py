"""What git does with the repository's files (`.gitattributes`)."""

import pathlib
import re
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
        for table in ("silux/db/cpu_ids.json", "silux/db/intel_specs.json"):
            self.assertEqual(_attributes(table).get("linguist-generated"), "set", table)
        self.assertNotIn("linguist-vendored", _attributes("silux/model.py"))


class TestEditorConfig(unittest.TestCase):
    """What an editor writes (`.editorconfig`)."""

    def setUp(self):
        self.text = (ROOT / ".editorconfig").read_text()

    def _section(self, name: str) -> str:
        return self.text.split(f"\n[{name}]\n", 1)[1].split("\n[", 1)[0]

    def test_python_lines_as_long_as_ruff_lets_them(self):
        pyproject = (ROOT / "pyproject.toml").read_text()
        ruff = re.search(r"(?m)^\[tool\.ruff\]\n(?:.*\n)*?line-length = (\d+)", pyproject)
        self.assertIn(f"max_line_length = {ruff.group(1)}", self._section("*.py"))

    def test_no_rule_touches_a_dump(self):
        rules = re.findall(r"(?m)^([a-z_]+) = ", self._section("*"))
        self.assertTrue(rules)
        fixtures = self._section("tests/fixtures/**")
        for rule in rules:
            with self.subTest(rule=rule):
                self.assertIn(f"{rule} = unset", fixtures)


class TestPreCommit(unittest.TestCase):
    """What `pre-commit install` checks before each commit."""

    def setUp(self):
        self.config = (ROOT / ".pre-commit-config.yaml").read_text()

    def test_the_privacy_check_runs_on_every_commit(self):
        """It was a step to remember: a string that read as an e-mail got
        into a commit, and only the CI would have stopped it."""
        hook = self.config[self.config.index("- id: comprobar-privacidad"):]
        self.assertIn("entry: python3 tools/comprobar_privacidad.py", hook)
        self.assertIn("pass_filenames: false", hook)
        self.assertIn("always_run: true", hook)

    def test_no_hook_tidies_a_dump(self):
        self.assertRegex(self.config, r"(?m)^exclude: \^tests/fixtures/$")


class TestPytestIsStrict(unittest.TestCase):
    """A marker written wrong is an error, not a test in the wrong run.

    `-m "not a_solas"` runs everything else in parallel: a measuring test
    marked `a_sola` would be measured with the others beside it. Pytest only
    warns of an unknown marker unless its configuration is strict.
    """

    def test_an_unknown_marker_stops_the_run(self):
        import sys
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            test = pathlib.Path(folder) / "test_misspelt.py"
            # A line each: «…\n@pytest…» reads as an address to the privacy check.
            test.write_text("\n".join(["import pytest", "", "",
                                       "@pytest.mark.a_sola",
                                       "def test_measures():",
                                       "    pass", ""]))
            run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                  "-c", str(ROOT / "pyproject.toml"), "--rootdir", folder, str(test)],
                                 capture_output=True, text=True, timeout=120)
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("'a_sola' not found in `markers` configuration option", run.stdout)


if __name__ == "__main__":
    unittest.main()
