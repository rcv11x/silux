"""Why a report has no annex, without whose machine it is.

With the disk full or read-only, the annex's process can write nowhere, and
Python's error lists every folder it tried. The last is the one Silux was
opened from, which from a desktop is the person's own, and the report sent
from the window carried it.
"""

import os
import pathlib
import resource
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from silux import annex, privacidad


def _nowhere_to_write(folder: str) -> str:
    """What Python says in `folder` when no file can be written: the last
    line of its error, as the annex's process leaves it."""
    done = subprocess.run(
        [sys.executable, "-c", "import tempfile; tempfile.gettempdir()"], cwd=folder,
        env={k: v for k, v in os.environ.items() if k not in ("TMPDIR", "TEMP", "TMP")},
        preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0)),
        capture_output=True, text=True, check=False)
    return done.stderr


class TestTheReasonCarriesNoFolderOfTheirs(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = pathlib.Path(os.path.realpath(folder.name))
        self.home = base / "var" / "home" / "anagarcia"
        self.home.mkdir(parents=True)
        (base / "home").symlink_to(base / "var" / "home")
        # As $HOME says it on Fedora Atomic, where /home is a link.
        self.linked = base / "home" / "anagarcia"

    def _reasons(self, home: pathlib.Path) -> list[str]:
        """The reason as the terminal and the window write it."""
        from silux.ui.background import CommandResult
        from silux.ui.report_preview import ReportPreviewDialog
        from tests import qt

        qt.app()
        error = _nowhere_to_write(str(self.home))
        self.assertIn(str(self.home), error.splitlines()[-1])
        slow = str(subprocess.TimeoutExpired([f"{home}/silux/.venv/bin/python", "-c", "…"], 90))
        said = []
        with mock.patch.dict(os.environ, {"HOME": str(home)}):
            said.append(annex.outcome(1, "", error)[1])
            for result in (CommandResult(returncode=1, stderr=error), CommandResult(error=slow)):
                dialog = ReportPreviewDialog()
                self.addCleanup(dialog.deleteLater)
                dialog.set_report("# Silux\n", 0)
                dialog._annex_done(result)
                said.append(dialog.report())
        return said

    def test_the_persons_folder(self):
        for home in (self.home, self.linked):
            with self.subTest(home=home.parent.parent.name):
                terminal, window, slow = self._reasons(home)
                for text in (terminal, window, slow):
                    self.assertNotIn("anagarcia", text)
                    self.assertIn("~", text)
                # What went wrong is still said.
                self.assertIn("No usable temporary directory", terminal)
                self.assertIn("'/tmp'", window)
                self.assertIn("timed out after 90 seconds", slow)

    def test_a_program_that_cant_be_started(self):
        with mock.patch.dict(os.environ, {"HOME": str(self.home)}), \
                mock.patch.object(annex, "command", return_value=[f"{self.home}/python"]):
            _block, reason = annex.of_this_machine()
        self.assertIn("~/python", reason)
        self.assertNotIn("anagarcia", reason)

    def test_a_mount_they_chose_and_not_the_systems(self):
        table = ("/dev/sda2 / btrfs rw 0 0\n/dev/sda3 /home ext4 rw 0 0\n"
                 "/dev/sdb1 /run/media/ana/FOTOS\\0402025 exfat rw 0 0\n"
                 "/dev/sdc1 /mnt/discos/copias-de-ana ext4 rw 0 0\n"
                 "//nas/ana /srv/nas-de-ana cifs rw 0 0\n"
                 "tmpfs /tmp tmpfs rw 0 0\n/dev/sda2 /etc btrfs rw 0 0\n"
                 "portal /run/user/1000/doc fuse.portal rw 0 0\n"
                 # A subvolume of its own on CachyOS, and NixOS's store.
                 "/dev/sda2 /var/tmp btrfs rw 0 0\n/dev/sda2 /nix/store btrfs ro 0 0\n"
                 # Fedora Atomic: its /home, a person's own folder mounted
                 # apart, another's, and a disk in the person's.
                 "/dev/sda3 /var/home btrfs rw 0 0\n/dev/sda4 /var/home/luisa btrfs rw 0 0\n"
                 "/dev/sda5 /var/home/marta btrfs rw 0 0\n"
                 "/dev/sdd1 /var/home/luisa/Fotos-de-Luisa ext4 rw 0 0\n")
        original = pathlib.Path.read_text

        def read_text(path, *args, **kwargs):
            return table if str(path) == "/proc/mounts" else original(path, *args, **kwargs)

        with mock.patch.object(pathlib.Path, "read_text", read_text):
            with self.subTest("Atomic"), mock.patch.dict(os.environ, {"HOME": "/var/home/luisa"}):
                self.assertEqual(
                    annex.covered_reason("OSError: ['/var/home/luisa/x', '/var/home/marta', "
                                         "'/var/home/luisa/Fotos-de-Luisa']"),
                    "OSError: ['~/x', '/media/…', '/media/…']")
            for folder in ("/run/media/ana/FOTOS 2025", "/mnt/discos/copias-de-ana",
                           "/srv/nas-de-ana"):
                with self.subTest(folder=folder):
                    said = annex.covered_reason(f"FileNotFoundError: ['/tmp', '{folder}']")
                    self.assertEqual(said, "FileNotFoundError: ['/tmp', '/media/…']")
            for text in ("PermissionError: '/etc/os-release'", "OSError: '/usr/lib/python3.14'",
                         "FileNotFoundError: ['/tmp', '/var/tmp', '/usr/tmp', '/']",
                         "OSError: '/nix/store/abc-python3/bin/python3'",
                         "exit code 1", "OSError: [Errno 28] No space left on device"):
                with self.subTest(text=text):
                    self.assertEqual(annex.covered_reason(text), text)

    def test_every_text_of_a_program_covers_the_linked_home(self):
        """A traceback says the real folder, and `without_home` too."""
        with mock.patch.dict(os.environ, {"HOME": str(self.linked)}):
            text = f'File "{self.home}/silux/cli.py", from {self.linked}/x'
            for cover in (privacidad.without_home, lambda t: privacidad.program_text(t, None, {})):
                self.assertEqual(cover(text), 'File "~/silux/cli.py", from ~/x')
        with mock.patch.dict(os.environ, {"HOME": "/var/home/ana"}):
            self.assertEqual(privacidad.without_home("/home/ana/x /var/home/ana/y"), "~/x ~/y")


if __name__ == "__main__":
    unittest.main()
