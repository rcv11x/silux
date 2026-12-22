"""A release is published by a tool that refuses an AppImage with the old
version. Every AppImage of the CI before the publishing commit says it, and
one published so would offer itself the update forever."""

import importlib.util
import pathlib
import tempfile
import unittest
from unittest import mock

from tests.test_comprobar_appimages import folder

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("publish_release",
                                               ROOT / "tools" / "publish_release.py")
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

HEAD = "1a2b3c4d" + "0" * 32
NOTES = ("| File | |\n\n- Something better\n\n"
         "[CHANGELOG.md](https://github.com/rcv11x/silux/blob/{}/CHANGELOG.md)\n")
APPIMAGES = tool.comprobar_appimages.APPIMAGES


class TestTheOnlyWay(unittest.TestCase):
    """What `main` does, with the git and GitHub of a release ready to go but
    for what each test spoils."""

    def publish(self, *words, version="2026.12.23", built=None, published="2026.12.19 2026.12.17",
                head=HEAD, master=HEAD, changes="", notes=None, changelog=None,
                answer="publicar 2026.12.23", terminal=True):
        where = folder(self, {name: built or version for name in APPIMAGES})
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        written = pathlib.Path(tmp.name) / "notes.md"
        written.write_text(notes if notes is not None else NOTES.format(version), encoding="utf-8")

        def ask(*asked):
            if asked[0] == "gh":
                return published
            return {"status": changes, "rev-parse": head,
                    "ls-remote": f"{master}\trefs/heads/master"}[
                        next(w for w in asked if w in ("status", "rev-parse", "ls-remote"))]

        said, done = [], []
        create = mock.Mock(side_effect=lambda command, **_k: done.append(command)
                           or mock.Mock(returncode=0))
        real_run = tool.subprocess.run
        heads = [] if changelog is None else [changelog]
        with mock.patch.object(tool, "__version__", version), \
                mock.patch.object(tool, "ask", side_effect=ask), \
                mock.patch.object(tool, "problems_with_the_changelogs", return_value=heads), \
                mock.patch("builtins.print", side_effect=lambda *a, **_k: said.append(a[0])), \
                mock.patch.object(tool.sys, "stdin", mock.Mock(isatty=lambda: terminal)), \
                mock.patch("builtins.input", side_effect=[answer]), \
                mock.patch.object(tool.subprocess, "run",
                                  side_effect=lambda c, **k: create(c, **k) if c[0] == "gh"
                                  else real_run(c, **k)):
            code = tool.main([str(where), str(written), *words])
        return code, "\n".join(said), done

    def refused(self, *words, **state):
        code, said, done = self.publish("--publicar", *words, **state)
        self.assertEqual((code, done), (1, []), said)
        return said

    def test_nothing_is_published_without_the_ok_written_then(self):
        for answer in ("", "s", "sí", "publicar", "publicar 2026.12.19", "PUBLICAR 2026.12.23"):
            with self.subTest(answer=answer):
                self.refused(answer=answer)
        # Piped in, by a script or an assistant.
        self.assertIn("a mano", self.refused(terminal=False))

    def test_the_trial_shows_what_it_would_do_and_does_nothing(self):
        code, said, done = self.publish("--titulo", "2026.12.23 «Hopper»")
        self.assertEqual((code, done), (0, []))
        for shown in ("2026.12.23 «Hopper»", HEAD[:9], *APPIMAGES, "gh release create",
                      "no se ha publicado nada"):
            self.assertIn(shown, said)

    def test_ready_it_only_checks_until_told(self):
        self.assertEqual(self.publish()[::2], (0, []))
        code, _said, [command] = self.publish("--publicar", "--titulo", "2026.12.23 «Hopper»")
        self.assertEqual(code, 0)
        self.assertEqual(command[:4], ["gh", "release", "create", "2026.12.23"])
        self.assertIn(HEAD, command)
        self.assertEqual(sum(word.endswith(".AppImage") for word in command), 2)

    def test_an_appimage_with_the_old_version_is_refused(self):
        self.assertIn("2026.12.19", self.refused(built="2026.12.19"))

    def test_the_number_not_changed_yet_is_refused(self):
        """The first step, forgotten: the code and the AppImages agree, both
        on what is already published."""
        self.assertIn("__version__", self.refused(version="2026.12.19"))

    def test_one_built_from_another_commit_is_refused(self):
        self.assertIn("hecha desde", self.refused(head="9" * 40, master="9" * 40))

    def test_out_of_master_or_with_changes_is_refused(self):
        self.assertIn("master", self.refused(master="9" * 40))
        self.assertIn("sin commitear", self.refused(changes=" M silux/x.py"))

    def test_unfinished_notes_are_refused(self):
        for left in ("- …", "- **…**", "## 2026.12.2X", "<!-- a", "blob/VERSION/CHANGELOG.md"):
            with self.subTest(left=left):
                self.refused(notes=NOTES.format("2026.12.23") + left + "\n")
        self.refused(notes=NOTES.format("2026.12.19"))

    def test_without_github_or_with_an_old_changelog_it_is_refused(self):
        self.assertIn("GitHub", self.refused(published=""))
        self.refused(changelog="CHANGELOG.md empieza por «Sin publicar»")

    def test_a_title_of_another_version_is_refused(self):
        self.refused("--titulo", "2026.12.19 «Hopper»")


class TestTheChangelogs(unittest.TestCase):

    def test_both_begin_with_the_version(self):
        with tempfile.TemporaryDirectory() as where:
            root = pathlib.Path(where)
            for spanish, english, wrong in (
                    ("2026.12.23 «Hopper» (2026-12-23)", '2026.12.23 "Hopper" (2026-12-23)', 0),
                    ("Sin publicar", "Unreleased", 2),
                    ("2026.12.23 (2026-12-23)", "2026.12.19 (2026-12-19)", 1)):
                for name, heading in zip(tool.CHANGELOGS, (spanish, english)):
                    (root / name).write_text(f"# C\n\n## {heading}\n\n- a\n", encoding="utf-8")
                with self.subTest(spanish=spanish):
                    self.assertEqual(
                        len(tool.problems_with_the_changelogs("2026.12.23", root)), wrong)


if __name__ == "__main__":
    unittest.main()
