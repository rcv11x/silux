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
from tests.architecture import machine as _machine

ROOT = pathlib.Path(__file__).resolve().parent.parent
TRIAL = "20261227.0123abcd-prueba"
NORMAL = "20261227.0123abcd"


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

    def test_nothing_to_replace_in_a_trial_nor_where_nothing_is_published(self):
        self.assertIsNotNone(self._replaceable(NORMAL, "x86_64"))
        self.assertIsNotNone(self._replaceable(NORMAL + "-compat", "x86_64"))
        self.assertIsNotNone(self._replaceable(NORMAL, "aarch64"))
        self.assertIsNone(self._replaceable(TRIAL, "x86_64"))
        self.assertIsNone(self._replaceable(TRIAL, "aarch64"))
        self.assertIsNone(self._replaceable(NORMAL, "riscv64"))

    def test_asked_all_the_same_nothing_is_downloaded(self):
        def network(*_args):
            self.fail("it went on the network")

        release = updates.release_for_tag("2099.1.1")
        for build, machine in ((TRIAL, "aarch64"), (NORMAL, "riscv64"), (TRIAL, "x86_64")):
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


class TestWhereTheTestsRun(unittest.TestCase):

    def _tabs(self, machine: str):
        from silux.ui.pages.benchmarks import BenchmarksPage
        from silux.ui.theme import DARK
        from tests import qt

        qt.app()
        with _machine(machine):
            return BenchmarksPage(DARK, Preferences())._tests

    def test_elsewhere_the_window_says_why_and_the_button_is_off(self):
        tests = self._tabs("riscv64")
        for key in ("render", "memory"):
            with self.subTest(key):
                self.assertFalse(tests[key].run_button.isEnabled())
                self.assertEqual(tests[key].blocked_note.text(), _("bench.notx86"))
                self.assertFalse(tests[key].blocked_note.isHidden())
        # A disk is read the same on any processor.
        self.assertEqual(tests["disk"].blocked_note.text(), "")

    def test_on_x86_and_64_bit_arm_they_are_offered(self):
        for machine in ("x86_64", "aarch64"):
            with self.subTest(machine):
                for test in self._tabs(machine).values():
                    self.assertEqual(test.blocked_note.text(), "")
                    self.assertTrue(test.blocked_note.isHidden())
                with _machine(machine):
                    self.assertIsNone(render.test_blocked(None))
                    self.assertEqual(render.test_blocked("Disk"),
                                     _("bench.tabs.busy").format(test="Disk"))

    def test_the_terminal_says_it_too(self):
        with _machine("riscv64"), contextlib.redirect_stderr(io.StringIO()) as said:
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

        with mock.patch.multiple(build_appimage, ARM=True, TRIAL=True, ARCH="aarch64"):
            name = build_appimage.appimage_name(False)
        self.assertEqual(name, "silux-aarch64-prueba.AppImage")
        self.assertIn(name, self.text)
        self.assertIn("tools/build_appimage.py --container --trial\n", self.text)
        self.assertNotIn(name, (updates.NORMAL, updates.COMPAT, updates.ARM))
        # Without it, on the same machine, a release's.
        with mock.patch.multiple(build_appimage, ARM=True, ARCH="aarch64"):
            self.assertEqual(build_appimage.appimage_name(False), updates.ARM)


class TestWhatGoesInIt(unittest.TestCase):
    """One file for every 64-bit ARM system: with what asked for glibc 2.38,
    Debian 12 and Ubuntu 22.04 had no window. What it really asks for comes
    out of each build, and the workflow opens it on those systems."""

    def _asked(self, arm: bool, *options: str) -> dict[str, str]:
        """What the container is told to install, its image and what the
        packager is called with inside."""
        from tools import build_appimage as build

        argv = ["build_appimage.py", "--container", *options]
        with mock.patch.multiple(build, ARM=arm, TRIAL=False, COMPAT=False), \
                mock.patch.object(build.shutil, "which", lambda _: "/usr/bin/docker"), \
                mock.patch.object(build, "build_native_module", return_value=0), \
                mock.patch.object(build.sys, "argv", argv), \
                mock.patch.object(build.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0)
            build.main()
        order = run.call_args[0][0]
        asked = dict(entry.split("=", 1) for flag, entry in zip(order, order[1:]) if flag == "-e")
        return {**asked, "image": order[order.index("bash") - 1],
                "inside": order[order.index("--") + 1:]}

    def test_an_old_base_and_the_last_qt_for_it(self):
        from tests.test_empaquetado import _admite

        for options in ((), ("--trial",)):
            with self.subTest(options):
                asked = self._asked(True, *options)
                self.assertEqual(asked["image"], "docker.io/library/ubuntu:20.04")
                self.assertTrue(_admite(asked["PYSIDE"], "6.8.0.2"))
                for newer in ("6.8.1", "6.9.0", "6.12.1"):  # manylinux_2_39 on aarch64
                    self.assertFalse(_admite(asked["PYSIDE"], newer), newer)
                self.assertIn("cpython-3.13-", asked["SILUX_PYTHON"])
                self.assertEqual(asked["inside"], list(options))

    def test_each_option_only_where_it_means_something(self):
        for arm, option in ((True, "--compat"), (False, "--trial")):
            with self.subTest(option), self.assertRaises(SystemExit), \
                    contextlib.redirect_stderr(io.StringIO()):
                self._asked(arm, option)

    def test_the_x86_ones_are_as_they_were(self):
        for compat, image, pyside, python in (
                (False, "ubuntu:22.04", "PySide6>=6.12", "3.14"),
                (True, "ubuntu:20.04", "PySide6>=6.6,<6.10", "3.10")):
            with self.subTest(compat=compat):
                asked = self._asked(False, *["--compat"] * compat)
                self.assertEqual(asked["image"], f"docker.io/library/{image}")
                self.assertEqual(asked["PYSIDE"], pyside)
                self.assertIn(f"cpython-{python}-", asked["SILUX_PYTHON"])
                self.assertNotIn("PIP_BREAK_SYSTEM_PACKAGES", asked)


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
