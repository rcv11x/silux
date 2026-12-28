"""A release is published by a tool that refuses an AppImage with the old
version. Every AppImage of the CI before the publishing commit says it, and
one published so would offer itself the update forever."""

import datetime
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
NOTES = ("| `silux-aarch64.AppImage` | For ARM |\n\n- Something better\n\n"
         "[CHANGELOG.en.md](https://github.com/rcv11x/silux/blob/{0}/CHANGELOG.en.md)\n\n"
         "<details>\n\n| `silux-aarch64.AppImage` | Para ARM |\n\n"
         "[CHANGELOG.md](https://github.com/rcv11x/silux/blob/{0}/CHANGELOG.md)\n")
ARM = tool.comprobar_appimages.ARM
APPIMAGES = tool.comprobar_appimages.files_of()
ONLY_X86 = tool.comprobar_appimages.files_of(without_arm=True)


class TestTheOnlyWay(unittest.TestCase):
    """What `main` does, with the git and GitHub of a release ready to go but
    for what each test spoils."""

    def publish(self, *words, version="2026.12.23", built=None, published="2026.12.19 2026.12.17",
                head=HEAD, master=HEAD, changes="", notes=None, changelog=None,
                answer="publicar 2026.12.23", terminal=True, mark="", drafts="",
                runs="success", tagged="", today=datetime.date(2026, 12, 23), left_out=None,
                files=APPIMAGES):
        where = folder(self, {name: built or version for name in files}, mark=mark)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        written = pathlib.Path(tmp.name) / "notes.md"
        written.write_text(notes if notes is not None else NOTES.format(version), encoding="utf-8")

        def ask(*asked):
            if asked[0] == "gh":
                # Never whatever repository `GH_REPO` says.
                self.assertIn("rcv11x/silux", asked)
                if asked[1] == "run":
                    self.assertIn(head, asked)
                    return runs
                return drafts if "== true" in asked[-1] else published
            return {"status": changes, "rev-parse": head,
                    "ls-remote": master and f"{master}\trefs/heads/master"}[
                        next(w for w in asked if w in ("status", "rev-parse", "ls-remote"))]

        said, done = [], []
        create = mock.Mock(side_effect=lambda command, **_k: done.append(command)
                           or mock.Mock(returncode=0))
        real_run = tool.subprocess.run
        heads = [] if changelog is None else [changelog]
        with mock.patch.object(tool, "__version__", version), \
                mock.patch.object(tool, "ask", side_effect=ask), \
                mock.patch.object(tool, "today", return_value=today), \
                mock.patch.object(tool.check_version, "tagged_commit", return_value=tagged), \
                mock.patch.object(tool, "problems_with_the_changelogs", return_value=heads), \
                mock.patch.object(tool, "problems_with_what_is_left_out",
                                  return_value=[left_out] if left_out else []), \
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
        # Piped in.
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
        self.assertIn("rcv11x/silux", command)
        self.assertEqual({pathlib.Path(word).name for word in command if word.startswith("/")
                          and "notes" not in word}, {*APPIMAGES, "SHA256SUMS"})

    def test_without_the_one_for_arm_only_on_purpose(self):
        """If it can't be built, the version waits: `--sin-arm` is the way
        out, and nothing else is."""
        only_x86 = NOTES.format("2026.12.23").replace(ARM, "x")
        for how in ({}, {"notes": only_x86}):
            with self.subTest(how=how):
                self.assertIn(f"falta {ARM}", self.refused(files=ONLY_X86, **how))
        code, said, [command] = self.publish("--publicar", "--sin-arm", files=ONLY_X86, notes=only_x86)
        self.assertEqual(code, 0)
        self.assertIn("sin la de ARM, a propósito", said)
        self.assertEqual([pathlib.Path(word).name for word in command if word.endswith(".AppImage")],
                         list(ONLY_X86))
        # Of a run that did build it, its sums name it: not that one.
        self.assertIn("nombra", self.refused("--sin-arm", notes=only_x86))

    def test_the_notes_offer_what_is_there(self):
        """Someone with an ARM machine opens the one the notes tell them to."""
        self.assertIn("sale sin ella", self.refused("--sin-arm", files=ONLY_X86))
        for language in ("For ARM", "Para ARM"):
            with self.subTest(language=language):
                notes = NOTES.format("2026.12.23").replace(f"| `{ARM}` | {language} |", "")
                self.assertIn("los dos idiomas", self.refused(notes=notes))
        template = (ROOT / ".github" / "release-notes.md").read_text(encoding="utf-8").split("-->", 1)[1]
        self.assertEqual(tool.problems_with_arm_in_the_notes(template, without_arm=False), [])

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
        self.assertIn("sin commitear", self.refused(mark="+"))

    def test_without_a_ci_that_passed_it_is_refused(self):
        """The packages of a red run are there to be downloaded too."""
        for runs in ("", "failure", "cancelled failure"):
            with self.subTest(runs=runs):
                self.assertIn("CI en verde", self.refused(runs=runs))
        self.assertEqual(self.publish(runs="failure success")[0], 0, "run again, it passed")

    def test_a_tag_left_on_another_commit_is_refused(self):
        self.assertIn("ya existe", self.refused(tagged="9" * 40))
        self.assertEqual(self.publish(tagged=HEAD)[0], 0)
        self.assertIn("borrador", self.refused(drafts="2026.12.23"))

    def test_a_day_that_isnt_one_or_hasnt_come_is_refused(self):
        for version in ("2026.21.23", "2026.12.32", "2026.12.023", "2026.12.25", "2027.1.1"):
            with self.subTest(version=version):
                self.refused(version=version, answer=f"publicar {version}")
        # Past midnight, or a while before it: said, and that's all.
        for day in (22, 24):
            code, said, _done = self.publish(today=datetime.date(2026, 12, day))
            self.assertEqual(code, 0, said)
            self.assertIn(f"hoy es {day}-12-2026", said)

    def test_unfinished_notes_are_refused(self):
        for left in ("- …", "- **…**", "  - …", "- ...", "- ", "## 2026.12.2X", "2026.12.XX",
                     "a <!-- a", "TODO", "## Sin publicar", "blob/VERSION/CHANGELOG.md",
                     "https://github.com/rcv11x/silux/blob/2026.12.19/CHANGELOG.md"):
            with self.subTest(left=left):
                self.refused(notes=NOTES.format("2026.12.23") + left + "\n")
        self.refused(notes=NOTES.format("2026.12.19"))
        # One language's link alone, the other's forgotten.
        self.refused(notes=NOTES.format("2026.12.23").replace("CHANGELOG.en.md)", "x)"))

    def test_what_cant_be_asked_is_refused(self):
        self.assertIn("GitHub", self.refused(published=""))
        self.assertIn("GitHub", self.refused(published=None))
        self.assertIn("no se ha podido mirar", self.refused(changes=None))
        self.assertIn("no se ha podido preguntar a GitHub por `master`", self.refused(master=None))
        self.assertIn("por el CI", self.refused(runs=None))
        self.assertIsNone(tool.ask("silux-no-such-program"))
        self.assertIsNone(tool.ask("false"))

    def test_an_old_changelog_is_refused(self):
        self.refused(changelog="CHANGELOG.md empieza por «Sin publicar»")

    def test_notes_with_a_point_left_out_are_refused(self):
        self.assertIn("les faltan 17", self.refused(left_out="a las notas les faltan 17 de los 27"))

    def test_a_title_of_another_version_is_refused(self):
        for title in ("2026.12.19 «Hopper»", "2026.12.239", "«Hopper»"):
            with self.subTest(title=title):
                self.refused("--titulo", title)


class TestTheChangelogs(unittest.TestCase):

    def test_both_begin_with_the_version(self):
        with tempfile.TemporaryDirectory() as where:
            root = pathlib.Path(where)
            for spanish, english, wrong in (
                    ("2026.12.23 «Hopper» (2026-12-23)", '2026.12.23 "Hopper" (2026-12-23)', 0),
                    ("Sin publicar", "Unreleased", 2),
                    ("", "2026.12.23", 2),
                    ("2026.12.23 (2026-12-23)", "2026.12.19 (2026-12-19)", 1)):
                for name, heading in zip(tool.CHANGELOGS, (spanish, english)):
                    (root / name).write_text(f"# C\n\n## {heading}\n\n- a\n", encoding="utf-8")
                with self.subTest(spanish=spanish):
                    self.assertEqual(
                        len(tool.problems_with_the_changelogs("2026.12.23", root)), wrong)


class TestNothingLeftOut(unittest.TestCase):
    """2026.12.26 came out with 10 of its 27 points, and nothing said so."""

    ENGLISH = ("### Improved\n\n- One thing in `x`\n- Another, told\n  in two lines\n\n### Fixed\n\n- A third\n")
    SPANISH = "### Mejoras\n\n- Una cosa en `x`\n- Otra\n\n### Arreglos\n\n- La tercera\n"

    def _problems(self, english=ENGLISH, spanish=SPANISH, version="2026.12.23", notes=None):
        with tempfile.TemporaryDirectory() as where:
            root = pathlib.Path(where)
            for name, entry in (("CHANGELOG.en.md", self.ENGLISH), ("CHANGELOG.md", self.SPANISH)):
                (root / name).write_text(
                    f"# C\n\n- of the introduction\n\n## 2026.12.23 «Hopper» (2026-12-23)\n\n{entry}\n"
                    "## 2026.12.2 (2026-12-02)\n\n- an older one\n", encoding="utf-8")
            return tool.problems_with_what_is_left_out(
                version, notes or f"| File |\n\n{english}\n<details><summary>Español</summary>\n\n"
                                  f"{spanish}\n</details>\n", root)

    def test_whole_in_both_languages(self):
        self.assertEqual(self._problems(), [])
        # The order and where a line breaks are the notes' own.
        self.assertEqual(self._problems(english="- A third\n- Another, told in two lines\n"
                                                "- One thing in `x`\n"), [])

    def test_one_missing_in_either_is_named(self):
        [said] = self._problems(english=self.ENGLISH.replace("- A third\n", ""))
        self.assertIn("faltan 1 de los 3 puntos de CHANGELOG.en.md", said)
        self.assertIn("«A third»", said)
        [said] = self._problems(spanish=self.SPANISH.replace("- Otra\n", ""))
        self.assertIn("CHANGELOG.md", said)
        self.assertIn("«Otra»", said)

    def test_one_told_otherwise_is_missing(self):
        self.assertEqual(len(self._problems(english=self.ENGLISH.replace("A third", "A 3rd"))), 1)

    def test_one_language_s_dont_stand_for_the_other_s(self):
        # The Spanish in the open and no <details>: what 2026.12.26's notes
        # were for a moment.
        self.assertEqual(len(self._problems(notes=self.SPANISH)), 2)
        self.assertEqual(len(self._problems(notes=self.ENGLISH + self.SPANISH)), 1)

    def test_a_version_with_nothing_to_tell_is_a_mistake(self):
        # Nor is 2026.12.2 taken for 2026.12.23.
        self.assertEqual(len(self._problems(version="2026.12.24")), 2)
        self.assertEqual(self._problems(version="2026.12.2", notes="- an older one\n<details>\n- an older one"), [])


if __name__ == "__main__":
    unittest.main()
