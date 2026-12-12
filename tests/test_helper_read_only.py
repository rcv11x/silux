"""The helper where /usr can't be written (SteamOS, Silverblue and its kin).

On SteamOS «Install the helper» showed «OSError: [Errno 30] Read-only file
system» as it came; on Silverblue it left a helper without its rule that
nobody removed. Now: what can't be done isn't offered, the installer leaves
nothing half done and says why by its exit code, and what an older version
left is offered for removal, from the installer's own fixed paths.
"""

import contextlib
import dataclasses
import errno
import io
import os
import pathlib
import tempfile
import types
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from silux.i18n import _
from silux.model import PrivilegedState
from silux.privileged import client, instalar
from tests import SYSTEM_READ_ONLY_DESTINATION, qt
from tests.test_ajustes import _pagina
from tests.test_equipos import EQUIPOS, foto

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

ROOT = os.geteuid() == 0


def _real(path) -> pathlib.Path:
    return pathlib.Path(os.path.realpath(path))


class TestTellingItWithoutRoot(unittest.TestCase):
    """By what the system publishes, never by the distribution's name."""

    def _read_only(self, flags: int, answer: int) -> bool:
        with mock.patch.object(instalar.os, "statvfs", return_value=mock.Mock(f_flag=flags)), \
             mock.patch.object(instalar, "_access_errno", return_value=answer):
            return instalar.read_only(pathlib.Path("/usr"))

    def test_a_read_only_mount(self):
        # ostree's /usr: a user asking `access` gets EACCES, as anywhere in /usr.
        self.assertTrue(self._read_only(os.ST_RDONLY, errno.EACCES))

    def test_a_read_only_subvolume_on_a_mount_that_is_not(self):
        # SteamOS: `/` mounted `rw`, the subvolume read-only.
        self.assertTrue(self._read_only(0, errno.EROFS))

    def test_a_folder_of_root_s_is_not_read_only(self):
        self.assertFalse(self._read_only(0, errno.EACCES))
        self.assertFalse(self._read_only(0, 0))

    @unittest.skipIf(ROOT, "root may write any folder")
    def test_access_is_asked_of_the_libc(self):
        # Its own answer: a folder of ours can be written, and one without the
        # write bit says EACCES, which isn't a read-only system.
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(instalar._access_errno(pathlib.Path(tmp)), 0)
            os.chmod(tmp, 0o555)
            try:
                self.assertEqual(instalar._access_errno(pathlib.Path(tmp)), errno.EACCES)
                self.assertFalse(instalar.read_only(pathlib.Path(tmp)))
            finally:
                os.chmod(tmp, 0o755)

    def test_the_folder_looked_at_is_the_nearest_that_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            (base / "actions").mkdir()
            target = base / "libexec" / "silux" / "silux-helper"
            with mock.patch.object(instalar, "TARGET", target), \
                 mock.patch.object(instalar, "POLICY", base / "actions" / "rule.policy"), \
                 mock.patch.object(instalar, "read_only", side_effect=lambda f: f == _real(base)):
                self.assertEqual(SYSTEM_READ_ONLY_DESTINATION(), _real(base))

    def test_a_linked_folder_is_looked_at_where_it_leads(self):
        # Silverblue: /usr/local is a link to /var/usrlocal, which can be
        # written while /usr can't.
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            (base / "var" / "usrlocal").mkdir(parents=True)
            (base / "usr").mkdir()
            (base / "usr" / "local").symlink_to("../var/usrlocal")
            target = base / "usr" / "local" / "libexec" / "silux" / "silux-helper"
            self.assertEqual(instalar._nearest_folder(target.parent),
                             _real(base / "var" / "usrlocal"))


class TestNothingHalfDone(unittest.TestCase):
    """The installer, with its destinations in a temporary folder: tests
    aren't root, and `OWNER` is whoever runs them."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.helper = self.root / "libexec" / "silux" / "silux-helper"
        self.rule = self.root / "actions" / "org.silux.helper.policy"
        self.rule.parent.mkdir()
        for patch in (mock.patch.object(instalar, "TARGET", self.helper),
                      mock.patch.object(instalar, "POLICY", self.rule),
                      mock.patch.object(instalar.os, "fchown", lambda *a: None),
                      mock.patch.object(instalar, "OWNER", os.getuid())):
            patch.start()
            self.addCleanup(patch.stop)

    def _install(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            instalar.install(instalar.from_package())

    def _left(self) -> list[str]:
        return sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*"))

    def _rule_folder_locked(self) -> None:
        self.rule.parent.chmod(0o555)
        self.addCleanup(self.rule.parent.chmod, 0o755)

    @unittest.skipIf(ROOT, "root writes a folder without the write bit")
    def test_a_rule_folder_it_cant_write_leaves_nothing(self):
        # What Silverblue does: the helper's folder can be written, the
        # rule's can't, and the helper was left without its rule.
        self._rule_folder_locked()
        with self.assertRaises((SystemExit, OSError)):
            self._install()
        self.assertEqual(self._left(), ["actions"])

    @unittest.skipIf(ROOT, "root writes a folder without the write bit")
    def test_it_is_seen_before_anything_is_written(self):
        self._rule_folder_locked()
        with self.assertRaises(SystemExit) as caught:
            self._install()
        self.assertEqual(caught.exception.code, instalar.EXIT_NOT_WRITABLE)

    def test_a_read_only_destination_says_so(self):
        locked = _real(self.rule.parent)
        with mock.patch.object(instalar, "read_only", side_effect=lambda f: f == locked), \
             self.assertRaises(SystemExit) as caught:
            self._install()
        self.assertEqual(caught.exception.code, instalar.EXIT_READ_ONLY)
        self.assertEqual(self._left(), ["actions"])

    @unittest.skipIf(ROOT, "root writes a folder without the write bit")
    def test_the_second_temporary_failing_leaves_nothing(self):
        # The check before passed, and the rule's temporary can't be made:
        # what changes between one write and the next, a disk filling up.
        self._rule_folder_locked()
        with mock.patch.object(instalar, "_access_errno", return_value=0), \
             self.assertRaises(OSError):
            self._install()
        self.assertEqual(self._left(), ["actions"])

    def test_the_rule_not_put_in_place_takes_the_new_helper_away(self):
        replace = os.replace

        def failing(source, target):
            if pathlib.Path(target) == self.rule:
                raise OSError(errno.EIO, "I/O error")
            return replace(source, target)

        with mock.patch.object(instalar.os, "replace", side_effect=failing), \
             self.assertRaises(OSError):
            self._install()
        self.assertEqual(self._left(), ["actions"])

    def test_an_update_whose_rule_fails_keeps_the_old_helper(self):
        self._install()
        self.helper.write_text("#!/usr/bin/python3 -IS\nthe old one\n")
        replace = os.replace

        def failing(source, target):
            if pathlib.Path(target) == self.rule:
                raise OSError(errno.EIO, "I/O error")
            return replace(source, target)

        with mock.patch.object(instalar.os, "replace", side_effect=failing), \
             self.assertRaises(OSError):
            self._install()
        self.assertEqual(self.helper.read_text(), "#!/usr/bin/python3 -IS\nthe old one\n")
        self.assertEqual(sorted(p.name for p in self.helper.parent.iterdir()), ["silux-helper"])
        self.assertEqual(sorted(p.name for p in self.rule.parent.iterdir()),
                         ["org.silux.helper.policy"])

    def test_a_folder_failing_half_way_takes_the_others_away(self):
        mkdir = pathlib.Path.mkdir

        def failing(path, *args, **kwargs):
            if path.name == "silux":
                raise OSError(errno.ENOSPC, "No space left")
            return mkdir(path, *args, **kwargs)

        with mock.patch.object(pathlib.Path, "mkdir", failing), self.assertRaises(OSError):
            self._install()
        self.assertEqual(self._left(), ["actions"])

    def test_its_folders_are_0755_whatever_the_umask(self):
        old = os.umask(0o027)
        try:
            self._install()
        finally:
            os.umask(old)
        self.assertEqual(self.helper.parent.stat().st_mode & 0o777, 0o755)

    def test_a_failure_says_its_code(self):
        with mock.patch.object(instalar.os, "geteuid", return_value=0), \
             mock.patch.object(instalar, "install", side_effect=OSError(errno.ENOSPC, "full")), \
             contextlib.redirect_stderr(io.StringIO()), \
             self.assertRaises(SystemExit) as caught:
            instalar.main([])
        self.assertEqual(caught.exception.code, instalar.EXIT_FAILED)

    def test_each_reason_its_own_code(self):
        codes = {instalar.EXIT_READ_ONLY, instalar.EXIT_NOT_WRITABLE, instalar.EXIT_UNSAFE_FOLDER,
                 instalar.EXIT_NO_PYTHON, instalar.EXIT_NO_HELPER, instalar.EXIT_NOT_ROOT,
                 instalar.EXIT_FAILED}
        self.assertEqual(len(codes), 7)
        # Python's uncaught error, argparse's, and pkexec's two.
        self.assertFalse(codes & {0, 1, 2, 126, 127})


class TestWhatAnInstallLeft(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = pathlib.Path(tmp.name)
        self.helper = base / "libexec" / "silux" / "silux-helper"
        self.rule = base / "actions" / "org.silux.helper.policy"
        for patch in (mock.patch.object(client, "INSTALLED_HELPER", self.helper),
                      mock.patch.object(client, "INSTALLED_POLICY", self.rule)):
            patch.start()
            self.addCleanup(patch.stop)

    def test_one_without_the_other(self):
        for helper, rule, left in ((True, False, "helper"), (False, True, "policy"),
                                   (True, True, None), (False, False, None)):
            with self.subTest(helper=helper, rule=rule):
                for path, there in ((self.helper, helper), (self.rule, rule)):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.unlink(missing_ok=True)
                    if there:
                        path.write_text("x\n")
                        path.chmod(0o755)
                self.assertEqual(client.PrivilegedClient.leftover(), left)

    def test_what_can_t_be_looked_at_isn_t_missing(self):
        # A helper's folder this user can't enter: «a rule without its
        # helper» would be false.
        self.rule.parent.mkdir(parents=True)
        self.rule.write_text("x\n")
        lstat = os.lstat

        def refused(path, *args, **kwargs):
            if pathlib.Path(path) == self.helper:
                raise PermissionError(errno.EACCES, "Permission denied")
            return lstat(path, *args, **kwargs)

        with mock.patch.object(client.os, "lstat", side_effect=refused):
            self.assertIsNone(client.PrivilegedClient.leftover())

    def test_a_dump_has_none_of_this_machine_s(self):
        self.helper.parent.mkdir(parents=True)
        self.helper.write_text("x\n")
        with mock.patch.object(client.sysroot, "root", return_value=EQUIPOS / "i5-10400"), \
             mock.patch.object(instalar, "read_only_destination",
                               return_value=pathlib.Path("/usr")) as asked:
            self.assertIsNone(client.PrivilegedClient.leftover())
            self.assertIsNone(client.PrivilegedClient.install_blocked())
        # Not even asked: this machine's /usr isn't the dump's.
        asked.assert_not_called()

    def test_the_path_to_remove_is_the_installer_s_own(self):
        # It goes in a `sudo rm -r` someone may copy: only ever these two.
        self.assertEqual(instalar.leftover_path("helper"), instalar.TARGET.parent)
        self.assertEqual(instalar.leftover_path("helper").name, "silux")
        self.assertEqual(instalar.leftover_path("policy"), instalar.POLICY)


@unittest.skipIf(QApplication is None, "without PySide6")
class TestWhatTheWindowOffers(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.photo = foto(EQUIPOS / "i5-10400")[0]

    def _settings(self, state: PrivilegedState, *, left=None, blocked=None):
        from silux.privileged.client import PrivilegedClient

        page = _pagina(self.app)
        self.addCleanup(qt.close_and_delete, page)
        snapshot = dataclasses.replace(self.photo, privileged=state)
        with mock.patch.object(PrivilegedClient, "installed", return_value=False), \
             mock.patch.object(PrivilegedClient, "needs_reinstall", return_value=False), \
             mock.patch.object(PrivilegedClient, "leftover", return_value=left), \
             mock.patch.object(PrivilegedClient, "install_blocked", return_value=blocked):
            page.set_privileges(snapshot)
        return page

    def test_settings_says_it_can_t_be_installed(self):
        page = self._settings(PrivilegedState(supported=True), blocked=pathlib.Path("/usr"))
        self.assertIn(_("perm.readonly"), page.permission_row.explicacion.text())
        self.assertTrue(page.remove_helper_button.isHidden())

    def test_a_helper_without_its_rule_can_be_removed(self):
        page = self._settings(PrivilegedState(supported=True), left="helper")
        text = page.permission_row.explicacion.text()
        self.assertIn(_("settings.perm.leftover.helper").format(path=instalar.TARGET.parent), text)
        self.assertFalse(page.remove_helper_button.isHidden())

    def test_a_rule_without_its_helper_can_be_removed(self):
        page = self._settings(PrivilegedState(supported=True), left="policy")
        text = page.permission_row.explicacion.text()
        self.assertIn(_("settings.perm.leftover.policy").format(path=instalar.POLICY), text)
        self.assertFalse(page.remove_helper_button.isHidden())

    def test_without_pkexec_the_command_from_the_installer_s_paths(self):
        # Wherever the helper was found, the `sudo rm -r` names the
        # installer's fixed folder, which ends in `silux`; the rule is a file,
        # and goes without `-r`.
        for left, command in (("helper", f"sudo rm -r {instalar.TARGET.parent}"),
                              ("policy", f"sudo rm {instalar.POLICY}")):
            with self.subTest(left=left), tempfile.TemporaryDirectory() as tmp, \
                 mock.patch.object(client, "INSTALLED_HELPER", pathlib.Path(tmp) / "silux-helper"), \
                 mock.patch.object(client, "INSTALLED_POLICY", pathlib.Path(tmp) / "rule.policy"):
                page = self._settings(PrivilegedState(supported=False), left=left)
                text = page.permission_row.explicacion.text()
                self.assertIn(command, text)
                self.assertNotIn(tmp, text)
                self.assertTrue(page.remove_helper_button.isHidden())
                # `-r` only before a path that ends in the helper's folder.
                for removal in text.split("sudo rm")[1:]:
                    words = removal.split()
                    if words[0] == "-r":
                        self.assertEqual(words[1].rstrip("."), str(instalar.TARGET.parent))
                        self.assertTrue(words[1].rstrip(".").endswith("/silux"))

    def test_the_dialog_offers_only_this_time(self):
        from silux.ui.dialogs import PermissionsDialog

        # Asked as where it isn't installed: read-only takes «install» away.
        dialog = PermissionsDialog(permanente=True, read_only=True)
        self.addCleanup(qt.close_and_delete, dialog)
        self.assertTrue(dialog.permanent_button.isHidden())
        self.assertFalse(dialog.grant_button.isHidden())
        shown = [p.text() for p in dialog.paragraphs]
        self.assertIn(_("perm.readonly"), shown)
        self.assertNotIn(_("perm.explain.always"), shown)

    def test_updating_where_it_can_t_be_installed_offers_this_time(self):
        # An outdated helper hid every button but «Update»; on a read-only
        # /usr that led to the installer's refusal, every time.
        from silux.privileged.client import PrivilegedClient
        from silux.ui.app import MainWindow

        window = types.SimpleNamespace(_instalacion=None, _explicar_permisos=mock.Mock())
        with mock.patch.object(PrivilegedClient, "install_blocked",
                               return_value=pathlib.Path("/usr")):
            MainWindow._on_permanent_requested(window)
        window._explicar_permisos.assert_called_once()
        self.assertIsNone(window._instalacion)

    def test_no_installer_failure_is_shown_as_it_came(self):
        from silux.ui.app import MainWindow

        said = "Traceback (most recent call last):\nOSError: [Errno 30] Read-only file system"
        for code, text in (
                (instalar.EXIT_READ_ONLY, _("perm.readonly")),
                (instalar.EXIT_NO_PYTHON,
                 _("perm.install.failed").format(error=_("perm.nopython.install"))),
                (1, _("perm.install.notdone")),
                (instalar.EXIT_UNSAFE_FOLDER, _("perm.install.notdone"))):
            with self.subTest(code=code):
                shown = []
                window = types.SimpleNamespace(
                    _instalacion=None, _aviso_permanente=shown.append,
                    _restaurar_botones_permanentes=lambda: None)
                MainWindow._instalacion_terminada(
                    window, types.SimpleNamespace(error=None, returncode=code, stderr=said))
                self.assertEqual(shown, [text])


if __name__ == "__main__":
    unittest.main()
