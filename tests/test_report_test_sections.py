"""The reports carry the latest memory and disk tests whole, and where the
disk test ran is covered as every other mount.

The full report, the one people send, walked the pages and left both out:
only Memory's one-line summary reached it. And the short one wrote the
disk test's mount as it was, which on a pen drive carries its owner's name
and its label.
"""

import dataclasses
import pathlib
import re
import unittest
from unittest import mock

from silux import cputest, disktest, i18n, memtest, privacidad, render, report
from silux.i18n import _
from tests.test_disktest import recorded as disk_run
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_memtest import recorded as memory_run

# Where a desktop mounts a pen drive: its owner and its label.
OWNER, LABEL = "lucia", "VIAJE 2026"
PEN_DRIVE = f"/run/media/{OWNER}/{LABEL}"
# A card's address, from the block kept for documentation (RFC 7042), and not
# the one that covers addresses.
MAC = "00:00:5e:00:53:01"
SPANISH = re.compile(r"[áéíóúñ¿¡]", re.I)


def section(text: str, title: str) -> str:
    """One `## ` section of a report, to its end."""
    start = text.index(f"\n## {title}\n")
    end = text.find("\n## ", start + 1)
    return text[start:end if end != -1 else None]


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tests import qt

        qt.app()
        cls.snapshot = shared_snapshot(EQUIPOS / "5800x3d")

    def setUp(self):
        for module in (memtest, disktest):
            module.clear_history()
            self.addCleanup(module.clear_history)


class TestTheFullReport(Case):
    def test_carries_both_tests_whole(self):
        from silux.ui import full_report

        memtest.save_history([memory_run()])
        disktest.save_history([disk_run("sn850x-btrfs")])
        text = full_report.build(self.snapshot)
        memory = section(text, _("report.memtest.title"))
        self.assertIn("| RAM |", memory)
        # The curve, which no page shows.
        self.assertIn(_("report.memtest.points.columns"), memory)
        disk = section(text, _("report.disktest.title"))
        self.assertIn("SEQ1M Q8T1", disk)
        # Before the diagnosis, as in the short report.
        self.assertLess(text.index(memory), text.index(f"\n## {_('report.diag.title')}"))

    def test_in_english_with_no_spanish(self):
        from silux.ui import full_report

        memtest.save_history([memory_run()])
        disktest.save_history([disk_run("cruzer-blade-fat32")])
        previous = i18n.current()
        i18n.set_language("en")
        self.addCleanup(i18n.set_language, previous)
        text = full_report.build(shared_snapshot(EQUIPOS / "5800x3d"))
        tests = section(text, "Memory test") + section(text, "Disk test")
        self.assertEqual([line for line in tests.splitlines() if SPANISH.search(line)], [])


class TestWhereTheDiskTestRan(Case):
    def reports(self, snapshot):
        from silux.ui import full_report

        return {"short": report.build(snapshot), "full": full_report.build(snapshot)}

    def test_a_pen_drive_since_unplugged(self):
        disktest.save_history([dataclasses.replace(disk_run("cruzer-blade-fat32"),
                                                   mountpoint=PEN_DRIVE)])
        for name, text in self.reports(self.snapshot).items():
            with self.subTest(report=name):
                self.assertNotIn(OWNER, text)
                self.assertNotIn(LABEL, text)
                disk = section(text, _("report.disktest.title")
                               if name == "full" else "Prueba de disco")
                self.assertRegex(disk, r"/media/unidad\d+ \(vfat\)")

    def test_a_pen_drive_still_plugged_in_is_the_same_unit_as_in_storage(self):
        from silux.ui import full_report

        disk = next(d for d in self.snapshot.disks if d.partitions)
        plugged = dataclasses.replace(self.snapshot, disks=tuple(
            dataclasses.replace(d, partitions=(
                dataclasses.replace(d.partitions[0], mountpoint=PEN_DRIVE),
                *d.partitions[1:])) if d is disk else d
            for d in self.snapshot.disks))
        unit = privacidad.mount_substitutes(plugged)[PEN_DRIVE]
        disktest.save_history([dataclasses.replace(disk_run("cruzer-blade-fat32"),
                                                   mountpoint=PEN_DRIVE)])
        text = full_report.build(plugged)
        self.assertNotIn(OWNER, text)
        self.assertNotIn(LABEL, text)
        self.assertIn(unit, section(text, _("nav.storage")))
        self.assertIn(f"{unit} (vfat)", section(text, _("report.disktest.title")))

    def test_what_a_failed_test_wrote_names_nobody(self):
        # A test whose child died leaves the end of what it wrote, a
        # traceback, which the report carries: run from a checkout it names
        # the user's home, and an error the folder the test ran in.
        home = str(pathlib.Path.home())
        host = "lucia-portatil"
        said = (f'Traceback (most recent call last):\n  File "{home}/silux/silux/disktest.py"\n'
                f"OSError: [Errno 5] I/O error: '{PEN_DRIVE}/silux' on {host}\t\x1b[31m "
                f"{MAC}‮\n")
        snapshot = dataclasses.replace(self.snapshot, system=dataclasses.replace(
            self.snapshot.system, hostname=host))
        disktest.save_history([dataclasses.replace(
            disk_run("cruzer-blade-fat32"), mountpoint=PEN_DRIVE, reason="failed", detail=said)])
        for name, text in self.reports(snapshot).items():
            with self.subTest(report=name):
                disk = section(text, _("report.disktest.title")
                               if name == "full" else "Prueba de disco")
                for private in (home, OWNER, LABEL, MAC, "\x1b", "‮"):
                    self.assertNotIn(private, disk)
                said_line = next(line for line in disk.splitlines() if "I/O error" in line)
                self.assertIn("Traceback", said_line)
                self.assertRegex(said_line, r"/media/unidad\d+/silux")


    def test_why_looking_for_a_version_failed_names_nobody(self):
        # The same channel: the updates' child died, and the report listed
        # its traceback as it came.
        from silux.model import UpdateCheck

        home = str(pathlib.Path.home())
        said = (f'Traceback (most recent call last):\n  File "{home}/silux/silux/updates.py"\n'
                f"KeyError: 'tag_name' \x1b[1;35m{PEN_DRIVE}/x\x1b[0m\n")
        snapshot = dataclasses.replace(self.snapshot, update_check=UpdateCheck(
            at_start=True, runs="source", at_s=NOW, found="error", code="nochild",
            detail=said))
        # The pen drive is in the media folder of whoever runs Silux.
        login = mock.patch.object(privacidad, "person_login", return_value=OWNER)
        login.start()
        self.addCleanup(login.stop)
        for name, text in self.reports(snapshot).items():
            with self.subTest(report=name):
                for private in (home, OWNER, LABEL, "\x1b", "[1;35m"):
                    self.assertNotIn(private, text)
                line = next(line for line in text.splitlines() if "`nochild`" in line)
                self.assertIn("KeyError: 'tag_name'", line)


# The moment the update check above ran: any, as long as it is one.
NOW = 1_795_910_400.0


class TestWhatAProgramWrote(unittest.TestCase):
    """`privacidad.program_text`: a path written another way than the mount's
    gave its owner and its label away."""

    def covered(self, text: str, mounts: dict) -> str:
        return privacidad.program_text(text, None, mounts)

    def test_a_label_with_a_format_character(self):
        label = "/run/media/lucia/نامه‌ها"
        shown = self.covered(f"OSError: '{label}/x'", {label: "/media/unidad1"})
        self.assertNotIn("lucia", shown)
        self.assertIn("/media/unidad1/x", shown)

    def test_a_path_as_python_writes_it_in_an_error(self):
        label = "/run/media/lucia/USB\tB"
        shown = self.covered(f"OSError: {repr(label + '/x')}", {label: "/media/unidad1"})
        self.assertNotIn("lucia", shown)

    def test_a_path_at_the_end_of_a_sentence(self):
        for end in (".", ">", "!", "}"):
            with self.subTest(end=end):
                shown = self.covered(f"in {PEN_DRIVE}{end}", {PEN_DRIVE: "/media/unidad1"})
                self.assertEqual(shown, f"in /media/unidad1{end}")

    def test_the_home_under_a_mount_and_mounts_one_in_another(self):
        home = str(pathlib.Path.home())
        mount = str(pathlib.Path(home).parent)
        shown = self.covered(f"{home}/silux and {mount}/other", {mount: "/media/unidad1"})
        self.assertEqual(shown, "~/silux and /media/unidad1/other")
        shown = self.covered("/media/x and /run/media/lucia/USB/y",
                             {"/media": "/media/unidad2", "/run/media/lucia/USB": "/media/unidad1"})
        self.assertEqual(shown, "/media/unidad2/x and /media/unidad1/y")

    def test_a_mount_inside_another_word_is_left(self):
        self.assertEqual(self.covered("/srv/data/x", {"/data": "/media/unidad1"}), "/srv/data/x")

    def test_a_label_no_longer_mounted_in_the_user_s_media_folder(self):
        user = privacidad.person_login()
        if user is None:
            self.skipTest("no login name")
        shown = self.covered(f"OSError: '/run/media/{user}/VIAJE 2026/x'", {})
        self.assertNotIn("VIAJE", shown)
        self.assertIn("/media/…/x", shown)

    def test_escape_sequences_go_whole(self):
        self.assertEqual(privacidad.one_line("\x1b[1;35mOSError\x1b[0m: boom"), "OSError: boom")

    def test_its_end_is_kept(self):
        self.assertEqual(privacidad.one_line("abcdef", limit=4), "…def")
        self.assertEqual(privacidad.one_line("abcdef", limit=1), "…")


class TestAFailedProcessorTest(unittest.TestCase):

    def test_on_its_page_it_names_nobody(self):
        # The page says the traceback's last line, and the full report
        # copies what the pages say.
        home = str(pathlib.Path.home())
        result = cputest.Result(timestamp=0.0, reason="failed", detail=(
            f"Traceback (most recent call last):\nOSError: [Errno 2] No such file: "
            f"'{home}/.local/share/silux/x'\x1b[0m\n"))
        shown = render.cpu_test_outcome(result)
        self.assertNotIn(home, shown)
        self.assertNotIn("\x1b", shown)
        self.assertIn("~/.local/share/silux/x", shown)


if __name__ == "__main__":
    unittest.main()
