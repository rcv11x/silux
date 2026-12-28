"""Each copy updates itself with the file of its own architecture, and with no
other, whatever is asked, published or downloaded; and where a release has
none for ARM, those copies are told so and nothing is downloaded.

Nothing reaches GitHub (`test_actualizaciones.Red`), and nothing runs on an
ARM: what this copy is built for is put in its place.
"""

import hashlib
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import render, updates
from silux.i18n import _
from tests import qt
from tests.architecture import appimage, machine
from tests.test_actualizaciones import Red, llega_a

NEW = "2099.1.1"
AT = f"{updates.DOWNLOAD_URL}/{NEW}/"
EVERY = (updates.NORMAL, updates.COMPAT, updates.ARM)
MADE_FOR = {updates.NORMAL: "x86_64", updates.COMPAT: "x86_64", updates.ARM: "aarch64"}
# Which file each copy is, by what it is built for and its mark.
COPIES = (("x86_64", "20991231.abc", updates.NORMAL),
          ("x86_64", "20991231.abc-compat", updates.COMPAT),
          ("aarch64", "20991231.abc", updates.ARM))


def _sums(files: dict[str, bytes]) -> bytes:
    return "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                   for name, data in files.items()).encode()


def _published(**changed) -> dict[str, bytes]:
    """Each file a release has, by its name."""
    return {name: appimage(MADE_FOR[name], name.encode()) for name in EVERY} | changed


class TestEachItsOwn(unittest.TestCase):

    def _install(self, built_for: str, build: str, files: dict[str, bytes], name=None):
        """What is left in place of the copy, and what was asked for."""
        net = Red({AT + updates.SUMS: _sums(files), **{AT + n: data for n, data in files.items()}})
        with tempfile.TemporaryDirectory() as tmp, machine(built_for), \
                mock.patch.object(updates, "build_id", return_value=build):
            target = pathlib.Path(tmp) / "renamed-by-somebody.AppImage"
            target.write_bytes(b"as it was")
            try:
                updates.install(updates.release_for_tag(NEW), target, name, net)
                error = None
            except updates.UpdateError as failed:
                error = failed.code
            self.assertEqual([p.name for p in pathlib.Path(tmp).iterdir()], [target.name])
            return target.read_bytes(), net.pedidas, error

    def test_the_one_of_its_kind(self):
        files = _published()
        for built_for, build, name in COPIES:
            with self.subTest(built_for, build=build):
                left, asked, error = self._install(built_for, build, files)
                self.assertEqual((left, error), (files[name], None))
                self.assertEqual(asked, [AT + updates.SUMS, AT + name])

    def test_asked_for_another_s_it_isnt_even_downloaded(self):
        for built_for, build, own in COPIES:
            for name in EVERY:
                if MADE_FOR[name] == built_for:
                    continue
                with self.subTest(own, asked=name):
                    self.assertEqual(self._install(built_for, build, _published(), name),
                                     (b"as it was", [], "otherarch"))

    def test_one_published_under_its_name_and_for_another_isnt_installed(self):
        """Its sum is right: it is what was published. Swapped when it was
        built, or uploaded, every copy would have been left without Silux."""
        for built_for, build, name in COPIES:
            other = "aarch64" if built_for == "x86_64" else "x86_64"
            for what, data in ((other, appimage(other)), ("riscv64", appimage("riscv64")),
                               ("not an AppImage", b"<html>404</html>")):
                with self.subTest(name, what=what):
                    left, _asked, error = self._install(built_for, build, _published(**{name: data}))
                    self.assertEqual((left, error), (b"as it was", "otherarch"))

    def test_by_its_own_python_and_not_by_the_system(self):
        """Under an emulator `uname` may say the machine's: an x86-64 copy on
        an ARM is still an x86-64's."""
        import sys

        for multiarch, uname, said in (("x86_64-linux-gnu", "aarch64", "x86_64"),
                                       ("aarch64-linux-gnu", "x86_64", "aarch64"),
                                       ("", "aarch64", "aarch64")):
            with self.subTest(multiarch), \
                    mock.patch.object(sys, "implementation", mock.Mock(_multiarch=multiarch)), \
                    mock.patch.object(updates.os, "uname", lambda: mock.Mock(machine=uname)):
                self.assertEqual(updates.own_architecture(), said)
        self.assertIn(updates.own_architecture(), updates.FILES)


class TestAReleaseWithoutArms(unittest.TestCase):

    def _check(self, copy, files) -> tuple:
        net = Red({updates.LATEST_URL: llega_a(f"{updates.RELEASES_URL}/tag/{NEW}"),
                   AT + updates.SUMS: _sums(files)})
        return updates.check(net, copy), net.pedidas

    def test_arm_s_copies_are_told_and_the_rest_dont_ask(self):
        whole, x86 = _published(), _published()
        del x86[updates.ARM]
        latest, sums = updates.LATEST_URL, AT + updates.SUMS
        for copy, files, there, asked in (
                (updates.ARM, whole, True, [latest, sums]),
                (updates.ARM, x86, False, [latest, sums]),
                (updates.NORMAL, x86, True, [latest]),
                (updates.COMPAT, x86, True, [latest]),
                # From the source code, on any machine: it only tells.
                (None, x86, True, [latest])):
            with self.subTest(copy=copy, files=len(files)):
                release, went = self._check(copy, files)
                self.assertEqual((release.version_text, release.for_this_copy, went),
                                 (NEW, there, asked))

    def test_one_that_isnt_newer_isnt_looked_into(self):
        net = Red({updates.LATEST_URL: llega_a(f"{updates.RELEASES_URL}/tag/2026.12.7")})
        self.assertTrue(updates.check(net, updates.ARM).for_this_copy)

    def test_it_goes_through_the_child(self):
        release = updates.replace(updates.release_for_tag(NEW), for_this_copy=False)
        self.assertEqual(updates._release_from(updates.asdict(release)), release)

    def test_the_window_offers_nothing_and_says_it(self):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        qt.app()
        window = MainWindow(Preferences(check_updates=False).normalized())
        self.addCleanup(qt.close_and_delete, window)
        release = updates.release_for_tag(NEW)
        window._buscada(updates.replace(release, for_this_copy=False), None)
        said = window.settings_page.update_status.text()
        self.assertEqual(said, _("updates.elsewhere").format(version=render.version(NEW)))
        self.assertIsNone(window._version_nueva)
        self.assertTrue(window.update_button.isHidden())
        self.assertEqual(window.update_check().found, "elsewhere")
        # And one that has it is offered, as ever.
        window._buscada(release, None)
        self.assertFalse(window.update_button.isHidden())

    def test_the_report_says_it(self):
        import dataclasses

        from silux import report
        from silux.i18n import in_spanish
        from silux.model import UpdateCheck
        from tests.test_equipos import EQUIPOS, shared_snapshot

        snapshot = dataclasses.replace(shared_snapshot(EQUIPOS / "5800x3d"), update_check=UpdateCheck(
            at_start=True, runs="appimage", at_s=1.0, found="elsewhere", version=NEW))
        self.assertIn(in_spanish("report.diag.updates.elsewhere").format(version=render.version(NEW)),
                      report.build(snapshot))


class TestAbout(unittest.TestCase):

    def test_arm_s_says_it_is_experimental(self):
        from silux.ui import full_report
        from silux.ui.pages.about import AboutPage
        from silux.ui.theme import DARK

        qt.app()
        for built_for, build, said in (("aarch64", "20991231.abc", True),
                                       ("aarch64", "20991231.abc-prueba", False),
                                       ("x86_64", "20991231.abc", False)):
            with self.subTest(built_for, build=build), machine(built_for), \
                    mock.patch.object(updates, "build_id", return_value=build):
                self.assertEqual(_("about.arm") in full_report.page_text(AboutPage(DARK)), said)


if __name__ == "__main__":
    unittest.main()
