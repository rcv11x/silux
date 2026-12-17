"""Silux as root runs only with an environment it chose, and only in the
terminal.

With `sudo -E`, `su` without a dash or `doas` with keepenv, root inherited
the user's environment, and what runs as the user could choose what Silux
ran as root: PYTHONPATH, the drivers' VK_ICD_FILENAMES, SSL_CERT_FILE,
PATH. And in X11 any program of the session can click a root window.
"""

import io
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from unittest import mock

from silux import as_root, launch, pychild
from silux.i18n import _

ROOT_HOME = as_root.root_home()
DIRTY = {"TERM": "xterm-256color", "LANG": "es_ES.UTF-8", "LC_TIME": "C",
         "PATH": "/home/ana/bin:/usr/bin", "HOME": "/home/ana",
         "PYTHONPATH": "/home/ana/.evil", "VK_ICD_FILENAMES": "/home/ana/icd.json",
         "SSL_CERT_FILE": "/home/ana/ca.pem", "XDG_CONFIG_HOME": "/home/ana/.config",
         "APPIMAGE": "/home/ana/Mis descargas/silux-x86_64.AppImage"}


def _as_root():
    return mock.patch.object(os, "geteuid", return_value=0)


class TestTheEnvironment(unittest.TestCase):

    def test_only_what_it_keeps_a_fixed_path_and_root_s_home(self):
        clean = as_root.clean(DIRTY)
        self.assertEqual(clean["PATH"], as_root.PATH)
        self.assertEqual(clean["HOME"], ROOT_HOME)
        for kept in ("TERM", "LANG", "LC_TIME", "APPIMAGE"):
            self.assertEqual(clean[kept], DIRTY[kept])
        for gone in ("VK_ICD_FILENAMES", "SSL_CERT_FILE", "XDG_CONFIG_HOME"):
            self.assertNotIn(gone, clean)
        # Only Silux's own folder, the one its code already comes from.
        self.assertEqual(clean["PYTHONPATH"],
                         str(pathlib.Path(as_root.__file__).resolve().parent.parent))

    def test_a_path_in_the_language_is_not_kept(self):
        # LANGUAGE=/folder made gettext load a catalogue from there, which
        # put the user's words in argparse's help; sudo drops them too.
        tainted = {**DIRTY, "LANGUAGE": "/home/ana/x", "LC_ALL": "/home/ana/loc",
                   "LC_TIME": "es_ES%", "TERM": "../../home/ana/t"}
        clean = as_root.clean(tainted)
        for gone in ("LANGUAGE", "LC_ALL", "LC_TIME", "TERM"):
            self.assertNotIn(gone, clean)
        self.assertEqual(clean["LANG"], "es_ES.UTF-8")
        self.assertIn("LANGUAGE", as_root.unexpected({**as_root.clean(DIRTY),
                                                      "LANGUAGE": "/home/ana/x"}))

    def test_who_became_root_is_kept_to_cover_them(self):
        clean = as_root.clean({**DIRTY, "SUDO_UID": "1000", "SUDO_USER": "ana",
                               "PKEXEC_UID": "1000", "DOAS_USER": "ana"})
        self.assertEqual((clean["SUDO_UID"], clean["SUDO_USER"]), ("1000", "ana"))
        self.assertEqual((clean["PKEXEC_UID"], clean["DOAS_USER"]), ("1000", "ana"))

    def test_as_root_it_starts_again_clean(self):
        with _as_root(), mock.patch.object(os, "execve") as execve:
            as_root.start_clean("silux.cli", ["--json"], DIRTY)
        program, arguments, environment = execve.call_args.args
        self.assertEqual(arguments, pychild.command("silux.cli", "--json"))
        self.assertEqual(environment, as_root.clean(DIRTY))

    def test_once_clean_it_goes_on_never_again(self):
        with _as_root(), mock.patch.object(os, "execve") as execve:
            self.assertIsNone(as_root.start_clean("silux.cli", [], as_root.clean(DIRTY)))
        execve.assert_not_called()

    def test_as_the_user_nothing_changes(self):
        with mock.patch.object(os, "geteuid", return_value=1000), \
                mock.patch.object(os, "execve") as execve:
            self.assertIsNone(as_root.start_clean("silux.cli", [], DIRTY))
        execve.assert_not_called()

    def test_the_apprun_s_own_only_when_they_are_that_appimage_s(self):
        folder = os.path.realpath(os.path.join(os.path.dirname(sys.executable), "..", ".."))
        own = {**as_root.clean({}), "SILUX_APPDIR": folder, "PYTHONHOME": f"{folder}/usr",
               "PYTHONNOUSERSITE": "1", "LD_LIBRARY_PATH": f"{folder}/usr/lib"}
        # Without an AppRun beside it, the interpreter's folder is no AppImage.
        self.assertIn("PYTHONHOME", as_root.unexpected(own))
        real_isfile = os.path.isfile
        apprun = os.path.join(folder, "AppRun")
        patch = mock.patch.object(as_root.os.path, "isfile",
                                  side_effect=lambda p: p == apprun or real_isfile(p))
        patch.start()
        self.addCleanup(patch.stop)
        self.assertEqual(as_root.unexpected(own), [])
        # A «1» only where the AppRun sets one; nor any relative path, which
        # from inside the AppImage's folder would seem to be its own.
        self.addCleanup(os.chdir, os.getcwd())
        for where in ("/", folder):
            os.chdir(where)
            for relative in ("1", "usr/lib", f"{folder}/usr/lib:usr/lib"):
                with self.subTest(where=where, relative=relative):
                    self.assertEqual(as_root.unexpected({**own, "LD_LIBRARY_PATH": relative}),
                                     ["LD_LIBRARY_PATH"])
        # Said to be another folder: then they are anyone's.
        elsewhere = {**own, "SILUX_APPDIR": "/home/ana/fake",
                     "PYTHONHOME": "/home/ana/fake/usr"}
        self.assertIn("PYTHONHOME", as_root.unexpected(elsewhere))
        # And one entry outside it is enough.
        outside = {**own, "LD_LIBRARY_PATH": f"{folder}/usr/lib:/home/ana/lib"}
        self.assertEqual(as_root.unexpected(outside), ["LD_LIBRARY_PATH"])
        # Started again for something else, its own go with it: its Python
        # finds nothing without them.
        with _as_root(), mock.patch.object(os, "execve") as execve:
            as_root.start_clean("silux.cli", [], {**own, "VK_ICD_FILENAMES": "/x"})
        environment = execve.call_args.args[2]
        self.assertEqual(environment["PYTHONHOME"], f"{folder}/usr")
        self.assertEqual(environment["LD_LIBRARY_PATH"], f"{folder}/usr/lib")
        self.assertNotIn("VK_ICD_FILENAMES", environment)

    def test_a_dump_is_refused_as_root(self):
        with _as_root(), mock.patch.object(os, "execve") as execve:
            self.assertEqual(as_root.start_clean("silux.cli", [], {
                **as_root.clean({}), "SILUX_SYSROOT": "/tmp/dump"}), "sysroot")
        execve.assert_not_called()
        err = io.StringIO()
        with _as_root(), mock.patch.dict(os.environ, {"SILUX_SYSROOT": "/tmp/dump"}), \
                redirect_stderr(err):
            self.assertEqual(launch.main(["--json"]), 2)
        self.assertIn(_("launch.root.sysroot"), err.getvalue())


class TestNoGitAsRoot(unittest.TestCase):

    def test_the_user_s_repository_is_not_asked(self):
        # Its config is the user's: core.fsmonitor runs a program on
        # `git status`, and git trusts it as root in SUDO_UID's folder.
        import silux

        with _as_root(), mock.patch.object(subprocess, "run") as run:
            self.assertEqual(silux._ask_git(), "")
        run.assert_not_called()


class TestNothingSavedAsRoot(unittest.TestCase):

    def test_the_processor_test_is_printed_not_saved(self):
        import dataclasses

        from silux import cli, cputest

        @dataclasses.dataclass
        class Measured:
            measured: bool = True

        out = io.StringIO()
        with _as_root(), mock.patch.object(cputest, "native_module"), \
                mock.patch.object(cputest, "run_watched", return_value=Measured()), \
                mock.patch.object(cputest, "append_history") as saved, \
                mock.patch.object(sys, "stdout", out):
            self.assertEqual(cli.cpu_test(mock.Mock(), "all", 1.0), 0)
        saved.assert_not_called()
        self.assertIn('"measured": true', out.getvalue())


class TestTheSentReportAsRoot(unittest.TestCase):

    def test_its_path_whole_and_read_with_sudo(self):
        # In the person's shell «~» is their own folder, and only root can
        # read root's.
        from silux import cli

        path = pathlib.Path(ROOT_HOME, ".cache", "silux", "send", "report.md")
        with _as_root(), mock.patch.dict(os.environ, {"HOME": ROOT_HOME}):
            shown = cli._shown_path(path)
        self.assertEqual(shown, str(path))
        self.assertIn("sudo less", _("cli.send.written.root"))
        self.assertNotIn("sudo", _("cli.send.written"))


class TestTheTerminalOnly(unittest.TestCase):

    def _main(self, argv):
        err = io.StringIO()
        with _as_root(), mock.patch.object(as_root, "start_clean", return_value=None), \
                mock.patch.dict(os.environ, {"DISPLAY": ":0"}), \
                mock.patch("silux.cli.main", return_value=0) as terminal, \
                mock.patch("silux.ui.app.main", return_value=0) as window, \
                redirect_stderr(err):
            code = launch.main(argv)
        return code, terminal, window, err.getvalue()

    def test_with_a_display_and_no_option_the_terminal(self):
        code, terminal, window, _err = self._main([])
        self.assertEqual(code, 0)
        terminal.assert_called_once_with([])
        window.assert_not_called()

    def test_a_window_option_says_to_open_it_as_the_user(self):
        code, terminal, window, err = self._main(["--page", "cpu"])
        self.assertEqual(code, 2)
        terminal.assert_not_called()
        window.assert_not_called()
        self.assertIn(_("launch.root.window"), err)

    def test_nor_by_the_window_s_own_module(self):
        try:
            from silux.ui import app
        except ImportError:                              # pragma: no cover
            self.skipTest("without PySide6")
        err = io.StringIO()
        with _as_root(), redirect_stderr(err):
            self.assertEqual(app.main([]), 2)
        self.assertIn(_("launch.root.window"), err.getvalue())


class TestTheAppRun(unittest.TestCase):
    """The AppRun cleans the environment in shell, before Python starts:
    PYTHONPATH and the rest act as the interpreter starts, too early for
    Python to undo."""

    def setUp(self):
        import tools.build_appimage as build

        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        appdir = pathlib.Path(self._tmp.name) / "silux.AppDir"
        (appdir / "usr" / "bin").mkdir(parents=True)
        python = appdir / "usr" / "bin" / "python3"
        python.write_text("#!/bin/sh\nenv\n")
        python.chmod(0o755)
        # As root: `id` is the only thing a test can't be, so it says 0.
        script = build.APPRUN.replace("# %%GUARDA%%\n", "").replace(
            "$(command -p id -u)", "0")
        self.assertNotEqual(script, build.APPRUN.replace("# %%GUARDA%%\n", ""))
        self.apprun = appdir / "AppRun"
        self.apprun.write_text(script)
        self.apprun.chmod(0o755)

    def test_it_starts_again_with_only_its_list(self):
        done = subprocess.run([str(self.apprun), "--json"], env=DIRTY,
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        seen = dict(line.split("=", 1) for line in done.stdout.splitlines() if "=" in line)
        self.assertEqual(seen["PATH"], as_root.PATH)
        self.assertEqual(seen["HOME"], ROOT_HOME)
        self.assertEqual(seen["LANG"], "es_ES.UTF-8")
        # Spaces and all.
        self.assertEqual(seen["APPIMAGE"], DIRTY["APPIMAGE"])
        for gone in ("VK_ICD_FILENAMES", "SSL_CERT_FILE", "XDG_CONFIG_HOME"):
            self.assertNotIn(gone, seen)
        # Its own, not the user's.
        self.assertTrue(seen["PYTHONPATH"].endswith("/usr/lib/python"), seen["PYTHONPATH"])

    def _seen(self, environ):
        done = subprocess.run([str(self.apprun), "--json"], env=environ,
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        return dict(line.split("=", 1) for line in done.stdout.splitlines() if "=" in line)

    def test_a_newline_in_a_value_starts_it_again_once(self):
        # Through `env` it read as a second name that never went away, and
        # it started again until killed.
        self._seen({**DIRTY, "TERM": "xterm\nEVIL=1"})

    def test_without_the_names_it_does_not_go_on(self):
        # It couldn't tell what came: the list of extra names would be empty
        # and only PATH and HOME would decide.
        self.apprun.write_text(self.apprun.read_text().replace(
            "/proc/$$/environ", "/nonexistent/environ"))
        done = subprocess.run([str(self.apprun), "--json"], env=DIRTY,
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 1)
        self.assertIn("/proc is not readable", done.stderr)
        self.assertNotIn("PYTHONPATH", done.stdout)

    def test_a_path_in_the_language_does_not_reach_python(self):
        # Nothing else to clean: only the language's own values decide.
        seen = self._seen({"PATH": as_root.PATH, "HOME": ROOT_HOME, "LANG": "es_ES.UTF-8",
                           "LANGUAGE": "/home/ana/x", "LC_ADDRESS": "x%n",
                           "LC_ALL": "en_US.UTF-8\nLANG=/home/ana/y"})
        for gone in ("LANGUAGE", "LC_ADDRESS", "LC_ALL"):
            self.assertNotIn(gone, seen)
        self.assertEqual(seen["LANG"], "es_ES.UTF-8")

    def test_who_became_root_and_a_dump_go_on_to_python(self):
        seen = self._seen({**DIRTY, "SUDO_UID": "1000", "SILUX_SYSROOT": "/tmp/dump"})
        self.assertEqual(seen["SUDO_UID"], "1000")
        # Python refuses it, saying why (`as_root.start_clean`).
        self.assertEqual(seen["SILUX_SYSROOT"], "/tmp/dump")

    @unittest.skipUnless(os.path.realpath("/bin/sh").endswith("bash"), "/bin/sh is not bash")
    def test_an_exported_function_does_not_skip_it(self):
        # Bash as sh imports exported functions: a `sed` that says nothing
        # made the list of extra names empty.
        # PATH and HOME already right, so only the list of names decides.
        seen = self._seen({**DIRTY, "PATH": as_root.PATH, "HOME": ROOT_HOME,
                           "BASH_FUNC_sed%%": "() { :; }"})
        self.assertNotIn("VK_ICD_FILENAMES", seen)
        self.assertTrue(seen["PYTHONPATH"].endswith("/usr/lib/python"), seen["PYTHONPATH"])


class TestTheReportAsRoot(unittest.TestCase):

    """`sudo silux --report FILE` writes in the person's folder, where a
    link to a file or to a folder on the way would have root write wherever
    it points."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.folder = pathlib.Path(self._tmp.name)

    def test_written_as_the_person_who_became_root(self):
        from silux import cli

        # Root can't be a test: the child is started as the person (the
        # kernel then decides, link or not), and what it writes is real.
        me = os.getuid()
        who = mock.Mock(pw_name="ana", pw_uid=me, pw_gid=os.getgid())
        report = self.folder / "informe.md"
        real_run = subprocess.run

        def as_the_test(argv, **kwargs):
            asked.append({k: kwargs.pop(k) for k in ("user", "group", "extra_groups")})
            return real_run(argv, **kwargs)

        asked = []
        with _as_root(), mock.patch.object(cli.privacidad, "person", return_value=who), \
                mock.patch.object(os, "getgrouplist", return_value=[os.getgid(), 27]), \
                mock.patch.object(subprocess, "run", side_effect=as_the_test):
            cli._write_report(str(report), "# report\n")
            self.assertEqual(report.read_text(), "# report\n")
            self.assertEqual(asked, [{"user": me, "group": os.getgid(),
                                      "extra_groups": [os.getgid(), 27]}])
            # What the person can't do comes back as an error.
            with self.assertRaises(OSError):
                cli._write_report(str(self.folder / "no" / "informe.md"), "# report\n")

    def _as_root_alone(self):
        from silux import cli

        patches = (_as_root(), mock.patch.object(cli.privacidad, "person", return_value=None))
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        return cli

    def test_logged_in_as_root_only_a_plain_file_of_its_own(self):
        cli = self._as_root_alone()
        target = self.folder / "passwd"
        target.write_text("root:x:0:0\n")
        link = self.folder / "link.md"
        link.symlink_to(target)
        second_name = self.folder / "hard.md"
        os.link(target, second_name)
        fifo = self.folder / "fifo.md"
        os.mkfifo(fifo)
        for refused in (link, second_name, fifo):
            with self.subTest(refused.name), self.assertRaises(OSError):
                cli._write_report(str(refused), "# report\n")
        self.assertEqual(target.read_text(), "root:x:0:0\n")
        # A plain file is written, a longer one cut to the report, and a new
        # one made.
        plain = self.folder / "plain.md"
        plain.write_text("x" * 100)
        cli._write_report(str(plain), "# report\n")
        self.assertEqual(plain.read_text(), "# report\n")
        cli._write_report(str(self.folder / "new.md"), "# new\n")
        self.assertEqual((self.folder / "new.md").read_text(), "# new\n")


class TestTheDisksAsRoot(unittest.TestCase):
    """As root the view reads what needs permissions and wakes nothing, and
    leaves each disk's diagnosis to --report: read on every sample, it
    would wake a sleeping disk (rule 6)."""

    def test_the_view_says_where_the_health_is(self):
        import dataclasses

        from silux import cli, i18n
        from silux.model import PrivilegedState
        from tests.test_equipos import EQUIPOS, shared_snapshot

        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language(i18n.TERMINAL)
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        as_root = dataclasses.replace(snapshot, privileged=PrivilegedState(already_root=True))
        plain = cli.Style(enabled=False)
        self.assertIn(_("cli.dump.health.report"), cli.dump(as_root, plain, ["storage"]))
        self.assertNotIn(_("cli.dump.health.report"), cli.dump(snapshot, plain, ["storage"]))

    def test_in_a_container_a_note_says_why_and_nothing_is_promised(self):
        import dataclasses

        from silux import cli, i18n
        from silux.model import Need, Note, PrivilegedState
        from silux.providers import storage
        from tests.test_equipos import EQUIPOS, shared_snapshot

        with mock.patch.object(storage, "already_root", return_value=True), \
                mock.patch.object(storage, "in_container", return_value=True):
            provider = storage.Disks(client=mock.Mock())
            draft = mock.MagicMock()
            draft.disks = [mock.Mock(asks_for_smart=True)]
            provider._diagnosis(draft)
        self.assertEqual(draft.note.call_args.args[:3], (
            "disks.health", Need.PLATFORM, _("prov.disk.health.container")))
        provider.client.read_smart.assert_not_called()
        # And the view doesn't say --report would read it.
        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language(i18n.TERMINAL)
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        noted = dataclasses.replace(
            snapshot, privileged=PrivilegedState(already_root=True),
            notes=snapshot.notes + (Note(path="disks.health", need=Need.PLATFORM,
                                         message=_("prov.disk.health.container")),))
        self.assertNotIn(_("cli.dump.health.report"),
                         cli.dump(noted, cli.Style(enabled=False), ["storage"]))

    def test_the_report_reads_it_without_permissions_too(self):
        # As root no password is asked: «only what can be read without it»
        # is all of it, the disks' diagnosis included.
        from silux import cli

        class Asked(Exception):
            pass

        collector = mock.Mock()
        collector.request_elevation.side_effect = Asked
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch("silux.privileged.client.already_root", return_value=True), \
                mock.patch.object(cli, "Collector", return_value=collector), \
                self.assertRaises(Asked):
            cli.main(["--report", f"{folder}/r.md", "--without-permissions"])

    def test_no_note_that_permissions_are_missing(self):
        from silux.providers import storage

        from silux.privileged import client

        with mock.patch.object(client, "already_root", return_value=True), \
                mock.patch.object(storage, "already_root", return_value=True):
            provider = storage.Disks(client=client.PrivilegedClient())
            draft = mock.MagicMock()
            draft.disks = [mock.Mock(asks_for_smart=True)]
            provider._diagnosis(draft)
        draft.note.assert_not_called()


if __name__ == "__main__":
    unittest.main()
