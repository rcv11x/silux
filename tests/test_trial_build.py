"""A trial build, aarch64's for now: it says what it is, never replaces itself
and never downloads an x86-64 file; and the tests written for x86-64 say they
aren't for this processor instead of failing.

Nothing here runs on ARM: what `os.uname` and the build's mark say is put in
their place. The AppImage itself is tried by .github/workflows/arm-prueba.yml.
"""

import contextlib
import io
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import cli, render, updates
from silux.i18n import _
from silux.settings import Preferences

ROOT = pathlib.Path(__file__).resolve().parent.parent
TRIAL = "20261227.0123abcd-prueba"
NORMAL = "20261227.0123abcd"


def _machine(name: str):
    real = os.uname()
    return mock.patch.object(os, "uname", lambda: os.uname_result((*real[:4], name)))


class TestItNeverUpdates(unittest.TestCase):

    def test_it_is_known_by_its_mark(self):
        self.assertTrue(updates.is_trial(TRIAL))
        for build in (NORMAL, NORMAL + "-compat", "", NORMAL + "+"):
            self.assertFalse(updates.is_trial(build), build)

    def test_the_mark_is_the_packagers(self):
        from tools import build_appimage

        self.assertEqual(build_appimage.TRIAL_MARK, updates.TRIAL_MARK)

    def _replaceable(self, build: str, machine: str):
        with tempfile.TemporaryDirectory() as tmp, _machine(machine), \
                mock.patch.object(updates, "build_id", return_value=build), \
                mock.patch.object(updates, "own_appimage",
                                  return_value=pathlib.Path(tmp) / "silux.AppImage"):
            return updates.replaceable_path()

    def test_nothing_to_replace_in_a_trial_nor_on_arm(self):
        self.assertIsNotNone(self._replaceable(NORMAL, "x86_64"))
        self.assertIsNotNone(self._replaceable(NORMAL + "-compat", "x86_64"))
        self.assertIsNone(self._replaceable(TRIAL, "x86_64"))
        self.assertIsNone(self._replaceable(TRIAL, "aarch64"))
        self.assertIsNone(self._replaceable(NORMAL, "aarch64"))

    def test_asked_all_the_same_nothing_is_downloaded(self):
        def network(*_args):
            self.fail("it went on the network")

        release = updates.release_for_tag("2099.1.1")
        for build, machine in ((TRIAL, "aarch64"), (NORMAL, "aarch64"), (TRIAL, "x86_64")):
            with self.subTest(build, machine=machine), tempfile.TemporaryDirectory() as tmp, \
                    _machine(machine), mock.patch.object(updates, "build_id", return_value=build):
                target = pathlib.Path(tmp) / "silux-aarch64-prueba.AppImage"
                target.write_bytes(b"as it was")
                with self.assertRaises(updates.UpdateError):
                    updates.install(release, target, opener=network)
                self.assertEqual([p.name for p in pathlib.Path(tmp).iterdir()], [target.name])
                self.assertEqual(target.read_bytes(), b"as it was")


class TestItSaysSo(unittest.TestCase):

    def setUp(self):
        from tests import qt

        qt.app()

    def _about(self, build: str) -> str:
        from silux.ui import full_report
        from silux.ui.pages.about import AboutPage
        from silux.ui.theme import DARK

        with mock.patch.object(updates, "build_id", return_value=build):
            return full_report.page_text(AboutPage(DARK))

    def test_in_about(self):
        self.assertIn(_("about.trial"), self._about(TRIAL))
        self.assertNotIn(_("about.trial"), self._about(NORMAL))


class TestTheTestsForX86(unittest.TestCase):

    def _tabs(self, machine: str):
        from silux.ui.pages.benchmarks import BenchmarksPage
        from silux.ui.theme import DARK
        from tests import qt

        qt.app()
        with _machine(machine):
            return BenchmarksPage(DARK, Preferences())._tests

    def test_on_arm_the_window_says_why_and_the_button_is_off(self):
        tests = self._tabs("aarch64")
        for key in ("render", "memory"):
            with self.subTest(key):
                self.assertFalse(tests[key].run_button.isEnabled())
                self.assertEqual(tests[key].blocked_note.text(), _("bench.notx86"))
                self.assertFalse(tests[key].blocked_note.isHidden())
        # A disk is read the same on any processor.
        self.assertEqual(tests["disk"].blocked_note.text(), "")

    def test_on_x86_nothing_changes(self):
        for test in self._tabs("x86_64").values():
            self.assertEqual(test.blocked_note.text(), "")
            self.assertTrue(test.blocked_note.isHidden())
        with _machine("x86_64"):
            self.assertIsNone(render.test_blocked(None))
            self.assertEqual(render.test_blocked("Disk"),
                             _("bench.tabs.busy").format(test="Disk"))

    def test_the_terminal_says_it_too(self):
        with _machine("aarch64"), contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(cli.cpu_test(None, "all", 5), 1)
        self.assertEqual(said.getvalue().strip(), _("bench.notx86"))


class TestTheWorkflow(unittest.TestCase):

    def setUp(self):
        self.text = (ROOT / ".github" / "workflows" / "arm-prueba.yml").read_text()

    def test_it_runs_on_its_branch_alone_and_publishes_nothing(self):
        self.assertIn("branches: [arm]", self.text)
        self.assertIn("if: github.ref == 'refs/heads/arm' && "
                      "contains(github.event.head_commit.message, '[appimage]')\n", self.text)
        for word in ("contents: write", "gh release", "softprops", "tags:", "pull_request"):
            self.assertNotIn(word, self.text)

    def test_what_it_builds_has_no_releases_name(self):
        from tools import build_appimage

        with mock.patch.multiple(build_appimage, TRIAL=True, ARCH="aarch64"):
            name = build_appimage.appimage_name(False)
        self.assertEqual(name, "silux-aarch64-prueba.AppImage")
        self.assertIn(name, self.text)
        self.assertNotIn(name, (updates.NORMAL, updates.COMPAT))


class TestWhatAnArmv8Lacks(unittest.TestCase):

    def test_by_the_instruction_and_not_by_its_operands(self):
        from tools.build_appimage import ARM_SETS

        def found(line):
            return next((name for name, pattern in ARM_SETS if pattern.search(line)), None)

        for line, name in (("  4010:\tldaddal\tw1, w0, [x2]", "atomics"),
                           ("  4010:\tcasa\tw1, w0, [x2]", "atomics"),
                           ("  4010:\tswpb\tw1, w0, [x2]", "atomics"),
                           ("  4010:\tsdot\tv0.4s, v1.16b, v2.16b", "asimddp"),
                           ("  4010:\tldapr\tx0, [x1]", "lrcpc"),
                           ("  4010:\taese\tv0.16b, v1.16b", "aes"),
                           # ARMv8.0's own.
                           ("  4010:\tldaxr\tw0, [x1]", None), ("  4010:\tstlxr\tw2, w0, [x1]", None),
                           ("  4010:\tpaciasp", None), ("  4010:\tcrc32b\tw0, w0, w1", None),
                           ("  4010:\tfcvtn\tv0.4h, v1.4s", None),
                           ("  4010:\tbl\t5000 <ldadd_table>", None)):
            with self.subTest(line):
                self.assertEqual(found(line), name)


if __name__ == "__main__":
    unittest.main()
