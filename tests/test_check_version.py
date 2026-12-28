"""The CI builds no AppImage for a tag that isn't the code's version, and hands
out none a release could be made from while that version is already out."""

import importlib.util
import pathlib
import re
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("check_version", ROOT / "tools" / "check_version.py")
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

HEAD, OTHER = "a" * 40, "b" * 40


class TestTheVerdict(unittest.TestCase):

    def test_what_is_built_and_what_may_be_published(self):
        for tag, published_from, build, publishable, when in (
                ("", "", True, True, "the number changed, not published yet"),
                ("", OTHER, True, False, "a commit after the release, the number as it was"),
                ("2026.12.23", "", True, True, "its tag"),
                ("2026.12.23", HEAD, True, True, "its tag, already on GitHub"),
                ("2026.12.24", "", False, False, "a tag of another version"),
                ("v2026.12.23", "", False, False, "with a «v»"),
                ("2026.12.23", OTHER, True, False, "the tag moved to another commit")):
            with self.subTest(when):
                self.assertEqual(tool.verdict("2026.12.23", tag, HEAD, published_from)[:2],
                                 (build, publishable))

    def test_it_stops_the_build_and_tells_github(self):
        with tempfile.TemporaryDirectory() as folder:
            output = pathlib.Path(folder) / "output"
            for tag, code, said in ((tool.__version__, 0, "publishable=yes\n"),
                                    ("1999.1.1", 1, "publishable=no\n")):
                output.write_text("", encoding="utf-8")
                with self.subTest(tag=tag), \
                        mock.patch.object(tool, "git", return_value=HEAD), \
                        mock.patch.object(tool, "tagged_commit", return_value=""), \
                        mock.patch.dict("os.environ", {"GITHUB_OUTPUT": str(output)}), \
                        mock.patch("builtins.print"):
                    self.assertEqual(tool.main(["--tag", tag]), code)
                    self.assertEqual(output.read_text(encoding="utf-8"), said)

    def test_the_commit_of_a_tag(self):
        """Against a repository of its own: a plain tag, an annotated one, whose
        own object isn't the commit, and none."""
        with tempfile.TemporaryDirectory() as folder:
            def git(*words):
                return subprocess.run(
                    ["git", "-c", "user.name=a", "-c", "user.email=a@example.com",
                     "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", "-C", folder, *words],
                    check=True, capture_output=True, text=True).stdout.strip()

            git("init", "-q")
            git("commit", "-q", "--allow-empty", "-m", "one")
            head = git("rev-parse", "HEAD")
            git("tag", "2026.1.1")
            git("tag", "-a", "2026.1.2", "-m", "two")
            git("remote", "add", "origin", folder)
            with mock.patch.object(tool, "ROOT", pathlib.Path(folder)):
                self.assertEqual(tool.tagged_commit("2026.1.1"), head)
                self.assertEqual(tool.tagged_commit("2026.1.2"), head)
                self.assertEqual(tool.tagged_commit("2026.1.3"), "")


class TestTheWorkflow(unittest.TestCase):

    def test_it_asks_before_building_and_heeds_the_answer(self):
        text = (ROOT / ".github" / "workflows" / "appimage.yml").read_text(encoding="utf-8")
        self.assertRegex(text, r'(?m)^    tags: \["\*\*"\]$')
        self.assertLess(text.index("tools/check_version.py --tag"),
                        text.index("tools/build_appimage.py --container"))
        # The one thing a name made up by others reaches is an environment
        # variable, never the command itself.
        self.assertNotRegex(text, r"run:.*\$\{\{ *github\.ref_name")
        handed_out = text[re.search(r"(?m)^  appimages:$", text).start():]
        self.assertIn("&& needs.build.outputs.publishable == 'yes'\n", handed_out)


if __name__ == "__main__":
    unittest.main()
