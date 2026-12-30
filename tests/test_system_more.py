"""What Sistema says besides the kernel: packages and the desktop's version
from each manager's own database, the access control module, time zone and
language, failed services and the kernel's errors since boot, grouped. The
anonymous report and a dump leave out the city, a unit's instance and any
MAC a kernel message names."""

import dataclasses
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import privacidad, render
from silux.i18n import _
from silux.providers import system
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

# As `journalctl --dmesg --boot --priority=err --output=cat` printed them on
# a Ryzen 7 5800X3D with a Radeon RX 9070 XT.
JOURNAL = [
    "virt/tdx: TDX not supported by the host platform",
    "usb 5-4.3: device descriptor read/64, error -32",
    "usb 1-5: 1:1: cannot get freq at ep 0x82",
    "usb 1-5: 1:2: cannot get freq at ep 0x82",
    "usb 1-5: 2:1: cannot get freq at ep 0x2",
    "logitech-djreceiver 0003:046D:C54D.000C: logi_dj_recv_query_paired_devices error:-32",
    "logitech-djreceiver 0003:046D:C54D.000C: logi_dj_recv_query_paired_devices error:-32",
]

# A warning and the kernel's dump under it, as the journal gives its lines.
WARNING = [
    "[drm:nv_drm_atomic_commit [nvidia_drm]] *ERROR* [nvidia-drm] [GPU ID 0x00000100] "
    "Flip event timeout on head 0",
    "Modules linked in: snd_seq_dummy nvidia_uvm(O) nvidia_drm(O) vfat fat",
    " crypto_user zram nvme uas nvme_core",
    "CPU: 11 UID: 0 PID: 652 Comm: nvidia-modeset/ Tainted: G           O        7.3.7 #1",
    "Tainted: [O]=OOT_MODULE",
    "Hardware name: Maker's board/BOARD, BIOS F1 01/01/2026",
    "RIP: 0010:__nv_drm_handle_flip_event+0x1e4/0x1f0 [nvidia_drm]",
    "Code: 89 df 48 83 c4 18 5b 41 5c <0f> 0b 31 db eb",
    "RSP: 0018:ffffd570 EFLAGS: 00010282", "RAX: ffff8e7c RBX: ffff8e7c RCX: 00000001",
    "R10: 00000100 R11: ffffffff R12: ffff8e7c", "FS:  00000000(0000) GS:ffff8e81(0000)",
    "CS:  0010 DS: 0000 ES: 0000 CR0: 80050033", "CR2: 00007f5a CR3: 96c12000 CR4: 00f50ef0",
    "PKRU: 55555554", "Call Trace:", " <TASK>", " ? up+0x76/0x100", " kthread+0xfd/0x130",
    " </TASK>", "---[ end trace 0 ]---"]

# dpkg's status file, two installed and one removed.
DPKG = """Package: plasma-workspace
Status: install ok installed
Version: 4:5.27.5-2+deb12u2

Package: libfoo1
Status: install ok installed
Version: 1.2.3+dfsg-1

Package: oldthing
Status: deinstall ok config-files
Version: 0.9-1
"""


class TestTheSources(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)

    def paths(self, **changes):
        # The running machine's RPM database stays out unless a test sets one.
        changes.setdefault("RPM_DATABASES", (str(self.root / "none"),))
        patcher = mock.patch.multiple(system, **changes)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_pacman_folders_and_the_plasma_version(self):
        local = self.root / "local"
        for entry in ("plasma-workspace-6.8.3-1.1", "linux-7.3.6-3", "lib32-glibc-2:2.42-1"):
            (local / entry).mkdir(parents=True)
        (local / "ALPM_DB_VERSION").write_text("9\n")
        flatpak = self.root / "flatpak"
        for app in ("org.mozilla.firefox", "com.valvesoftware.Steam"):
            (flatpak / app).mkdir(parents=True)
        self.paths(PACMAN_LOCAL=str(local), DPKG_STATUS=str(self.root / "none"),
                   FLATPAK_APPS=(str(flatpak),),
                   SNAPS=str(self.root / "none"))
        found = system.installed_software("KDE")
        self.assertEqual(found, {"packages": [["pacman", 3], ["flatpak", 2]],
                                 "desktop_version": "6.8.3"})

    def test_a_compositor_s_version_from_its_package(self):
        # Hyprland, sway and niri are the desktop on their own: the session
        # names them and their package carries the version.
        for desktop, entry, version in (("Hyprland", "hyprland-0.52.1-1", "0.52.1"),
                                        ("sway", "sway-1:1.10.1-2", "1.10.1"),
                                        ("niri", "niri-25.08-1", "25.08")):
            with self.subTest(desktop=desktop):
                local = self.root / desktop / "local"
                (local / entry).mkdir(parents=True)
                self.paths(PACMAN_LOCAL=str(local), DPKG_STATUS=str(self.root / "none"),
                           FLATPAK_APPS=(), SNAPS=str(self.root / "none"))
                self.assertEqual(system.installed_software(desktop)["desktop_version"], version)
                self.assertEqual(render.desktop(desktop, version), f"{desktop} {version}")

    def test_dpkg_counts_what_is_installed_and_strips_epoch_and_revision(self):
        status = self.root / "status"
        status.write_text(DPKG)
        snaps = self.root / "snaps"
        snaps.mkdir()
        for snap in ("core22_1663.snap", "core22_1722.snap", "firefox_5091.snap"):
            (snaps / snap).write_text("")
        self.paths(PACMAN_LOCAL=str(self.root / "none"), DPKG_STATUS=str(status),
                   FLATPAK_APPS=(),
                   SNAPS=str(snaps))
        found = system.installed_software("KDE")
        # Two revisions of one snap are one snap.
        self.assertEqual(found["packages"], [["dpkg", 2], ["snap", 2]])
        self.assertEqual(found["desktop_version"], "5.27.5")

    def rpm_answers(self, out: str, database=True):
        """rpm, as `rpm -qa --queryformat '%{NAME}\\t%{VERSION}\\n'` prints."""
        rpmdb = self.root / "rpm"
        rpmdb.mkdir()
        if database:
            (rpmdb / "rpmdb.sqlite").write_text("")
        self.paths(PACMAN_LOCAL=str(self.root / "none"), DPKG_STATUS=str(self.root / "none"),
                   FLATPAK_APPS=(), SNAPS=str(self.root / "none"),
                   RPM_DATABASES=(str(rpmdb),))
        done = mock.Mock(returncode=0, stdout=out)
        run = mock.patch.object(system.subprocess, "run", return_value=done)
        self.addCleanup(run.stop)
        found = mock.patch.object(system.system_deps, "program_path", return_value="/usr/bin/rpm")
        self.addCleanup(found.stop)
        return run.start(), found.start()

    def test_rpm_on_fedora_counts_and_finds_the_plasma_version(self):
        run, _found = self.rpm_answers("plasma-workspace\t6.5.3\nkernel-core\t6.17.8\n"
                                       "gpg-pubkey\te99d6ad1\n")
        found = system.installed_software("KDE")
        self.assertEqual(found, {"packages": [["rpm", 3]], "desktop_version": "6.5.3"})
        command = run.call_args.args[0]
        self.assertEqual(command[:2], ["/usr/bin/rpm", "-qa"])

    def test_opensuse_names_plasma_with_its_generation(self):
        self.rpm_answers("plasma6-workspace\t6.5.3\nzypper\t1.14.89\n")
        self.assertEqual(system.installed_software("KDE")["desktop_version"], "6.5.3")

    def test_xfce_on_an_rpm_system(self):
        self.rpm_answers("xfce4-session\t4.20.2\n")
        self.assertEqual(system.installed_software("XFCE")["desktop_version"], "4.20.2")

    def test_rpm_installed_without_its_database_is_not_asked(self):
        """Debian can carry the rpm tool with no packages of its own."""
        run, _found = self.rpm_answers("", database=False)
        self.assertEqual(system.installed_software("KDE")["packages"], [])
        run.assert_not_called()

    def test_access_control_from_the_active_modules(self):
        lsm = self.root / "lsm"
        enforce = self.root / "enforce"
        self.paths(LSM=str(lsm), SELINUX_ENFORCE=str(enforce))
        lsm.write_text("capability,landlock,lockdown,yama,bpf\n")
        self.assertEqual(system.access_control(), ["", None])
        lsm.write_text("lockdown,capability,landlock,yama,apparmor,bpf\n")
        self.assertEqual(system.access_control(), ["apparmor", None])
        lsm.write_text("lockdown,capability,yama,selinux,bpf\n")
        enforce.write_text("1")
        self.assertEqual(system.access_control(), ["selinux", "enforcing"])
        lsm.unlink()
        self.assertIsNone(system.access_control())

    def test_the_same_fault_repeated_is_one_line(self):
        groups = system.group_errors(JOURNAL)
        self.assertEqual([times for _text, times in groups], [1, 1, 3, 2])
        self.assertEqual(groups[2][0], "usb 1-5: 1:1: cannot get freq at ep 0x82")

    def test_a_dump_is_its_fault_s_detail_not_faults_of_its_own(self):
        """An NVIDIA's flip timeout, twice, each with the kernel's dump:
        «Modules linked in», «RIP», «Code», the registers and the call
        trace came out as 42 kinds of error, from a Ryzen 5 5500's report."""
        lines = [*JOURNAL, *(2 * WARNING)]
        groups = dict(system.group_errors(lines))
        self.assertEqual(groups["[drm:nv_drm_atomic_commit [nvidia_drm]] *ERROR* "
                         "[nvidia-drm] [GPU ID 0x00000100] Flip event timeout on head 0"], 2)
        for text in groups:
            with self.subTest(text=text):
                self.assertFalse(text.startswith((" ", "Modules linked in:", "RIP:", "Code:",
                                                  "RSP:", "RAX:", "CR2:", "PKRU:",
                                                  "Call Trace:", "Hardware name:")), text)
        self.assertEqual(len(groups), 5)

    def test_journal_and_systemd_asked_every_half_minute(self):
        from silux.providers.base import Draft
        provider = system.SystemHealth()
        with mock.patch.object(system, "failed_units", return_value=["x.service"]) as units, \
             mock.patch.object(system, "kernel_error_lines", return_value=JOURNAL) as lines, \
             mock.patch.object(system.time, "monotonic", side_effect=[100.0, 110.0, 131.0]):
            for _sample in range(3):
                provider.collect(draft := Draft())
        self.assertEqual(units.call_count, 2)
        self.assertEqual(lines.call_count, 2)
        self.assertEqual(draft.system.failed_units, ("x.service",))
        self.assertEqual(len(draft.system.kernel_errors), 4)

    def test_a_journal_it_cant_read_is_not_none(self):
        """Outside `adm` and `systemd-journal`, journalctl answers with no
        lines and says why only in a hint `--quiet` hides: it read as «no
        errors» in a Debian where there were 47."""
        from silux.providers.base import Draft
        provider = system.SystemHealth()
        with mock.patch.object(system, "failed_units", return_value=[]), \
             mock.patch.object(system, "kernel_error_lines", return_value=[]), \
             mock.patch.object(system, "system_journal_readable", return_value=False):
            provider.collect(draft := Draft())
        self.assertIsNone(draft.system.kernel_errors)
        self.assertIs(draft.system.kernel_journal_readable, False)

    def test_whether_the_system_journal_can_be_read(self):
        with tempfile.TemporaryDirectory() as root:
            journal = pathlib.Path(root, "var/log/journal/abc/system.journal")
            journal.parent.mkdir(parents=True)
            journal.write_bytes(b"")
            with mock.patch.object(system, "JOURNAL_GLOBS",
                                   (f"{root}/var/log/journal/*/system.journal",)):
                self.assertTrue(system.system_journal_readable())
                with mock.patch.object(system.os, "access", return_value=False):
                    self.assertFalse(system.system_journal_readable())
            with mock.patch.object(system, "JOURNAL_GLOBS", (f"{root}/none/*",)):
                self.assertIsNone(system.system_journal_readable())


class TestTheTexts(unittest.TestCase):
    def test_render(self):
        self.assertEqual(render.packages((("pacman", 1837), ("flatpak", 11))),
                         f"{render.thousands(1837)} (pacman) · 11 (Flatpak)")
        self.assertEqual(render.desktop("KDE", "6.8.3"), "KDE Plasma 6.8.3")
        self.assertEqual(render.desktop("GNOME", None), "GNOME")
        self.assertEqual(render.access_control(("", None)), _("sys.access.none"))
        self.assertEqual(render.access_control(("selinux", "enforcing")),
                         _("sys.access.enforcing").format(name="SELinux"))
        self.assertIsNone(render.failed_units(None))
        self.assertEqual(render.failed_units(()), _("sys.failed.none"))
        # A template's instances, covered, are one name, said once.
        covered = "getty@….service"
        self.assertEqual(render.failed_units((covered,) * 33 + ("x.service",)),
                         _("sys.failed.repeated").format(name=covered, n=33) + ", x.service")
        # The first, TDX's, isn't a fault (tests/test_harmless_errors.py).
        self.assertEqual(render.kernel_errors(system.group_errors(JOURNAL)),
                         _("sys.kerr.kinds").format(n=6, kinds=3)
                         + " · " + _("sys.kerr.harmless.one"))
        self.assertEqual(render.kernel_errors(((JOURNAL[1], 1),)),
                         render.counted("sys.kerr.count", 1))


class TestAnApplicationThatCrashedIsNoService(unittest.TestCase):
    """What takes note of each crash (systemd's, KDE's) is an instance of a
    unit, and KDE's fails often: a Ryzen 9 3900X said 34 failed services,
    33 of them applications closed badly."""

    def test_the_dump_says_its_one(self):
        system_ = shared_snapshot(EQUIPOS / "ryzen9-3900x").system
        self.assertEqual(len(system_.failed_units), 34)
        self.assertEqual(render.failed_services(system_.failed_units),
                         ("systemd-tmpfiles-clean.service",))
        self.assertEqual(render.failed_units(system_.failed_units),
                         "systemd-tmpfiles-clean.service")

    def test_with_nothing_else_none_failed(self):
        # In two pieces: whole, the source would read as an email address.
        units = ("drkonqi-coredump-processor@" + "3-1-2.service", "systemd-coredump@….service")
        self.assertEqual(render.failed_services(units), ())
        self.assertEqual(render.failed_units(units), _("sys.failed.none"))

    def test_the_rest_stay_and_not_knowing_stays_not_knowing(self):
        # Their own sockets and any other template are the machine's.
        units = ("systemd-coredump.socket", "getty@….service", "cups.service")
        self.assertEqual(render.failed_services(units), units)
        self.assertIsNone(render.failed_services(None))


def with_health(snapshot, **values):
    return dataclasses.replace(snapshot, system=dataclasses.replace(snapshot.system, **values))


class TestPrivacy(unittest.TestCase):
    # A router's address, from the documentation range like every MAC here.
    LINE = "wlp4s0: associated with 00:00:5e:00:53:42 (try 1/3)"
    # In two pieces: whole, the source would read as an email address.
    UNIT = "wg-quick@" + "casa.service"

    def test_the_anonymous_report_leaves_out_city_instance_and_router(self):
        snapshot = with_health(
            shared_snapshot(EQUIPOS / "5800x3d"), timezone="Europe/Madrid",
            failed_units=(self.UNIT, "cups.service"),
            kernel_errors=((self.LINE, 2),))
        system_ = privacidad.anonymize(snapshot).system
        self.assertIsNone(system_.timezone)
        self.assertEqual(system_.failed_units, ("wg-quick@….service", "cups.service"))
        self.assertEqual(system_.kernel_errors, (("wlp4s0: …", 2),))

    def test_a_dump_says_how_each_unit_failed(self):
        """In the units' order, by systemd's own words: a mount runs no
        program, and what isn't one of those words isn't kept."""
        answer = ("Result=exit-code\nExecMainStatus=1\n\nResult=timeout\n\n"
                  "Result=Fotos de Ana\nExecMainStatus=-1\n")
        done = mock.Mock(returncode=0, stdout=answer)
        with mock.patch.object(system.subprocess, "run", return_value=done) as run:
            found = system.unit_results(["a.service", "b.mount", "c.service"])
        self.assertEqual(found, [["exit-code", 1], ["timeout", None], [None, None]])
        self.assertEqual(run.call_args[0][0][-4:], ["--", "a.service", "b.mount", "c.service"])
        with mock.patch.object(system.subprocess, "run", side_effect=OSError):
            self.assertIsNone(system.unit_results(["a.service"]))

    def test_it_is_asked_only_for_a_dump_and_with_something_failed(self):
        from silux import sysroot
        from silux.providers.base import Draft
        for recording, units, asked in ((True, ["a.service"], True), (True, [], False),
                                        (False, ["a.service"], False)):
            with self.subTest(recording=recording, units=units), \
                    mock.patch.object(system, "failed_units", return_value=units), \
                    mock.patch.object(system, "kernel_error_lines", return_value=[]), \
                    mock.patch.object(system, "unit_results",
                                      return_value=[["timeout", None]]) as results:
                if recording:
                    sysroot.start_recording()
                    self.addCleanup(sysroot.recorded_data)
                system.SystemHealth().collect(Draft())
                data = sysroot.recorded_data() if recording else {}
                self.assertEqual(results.called, asked)
                self.assertEqual("resultados" in data.get("systemd", {}), asked)

    def test_only_systemds_own_words(self):
        self.assertEqual(system.checked_unit_results([["juan-perez", 1], ["oom-kill", 9]]),
                         [[None, 1], ["oom-kill", 9]])

    def test_which_chiplet_goes_first_is_one_of_two_words(self):
        """At the dump and at the import: an annex can bring any text there."""
        from silux import volcado
        for given, kept in (("frequency\n", "frequency\n"), ("cache", "cache"),
                            ("juanito calle mayor\n", ""), ("cache\nAna\n", "")):
            for clean in (lambda folder: volcado._Anonymizer(folder, {}).clean_contents(),
                          volcado.bring_up_to_date):
                with self.subTest(given=given), tempfile.TemporaryDirectory() as target:
                    file = pathlib.Path(target, "sys/devices/platform/AMDI0101:00/amd_x3d_mode")
                    file.parent.mkdir(parents=True)
                    file.write_text(given)
                    clean(pathlib.Path(target))
                    self.assertEqual(file.read_text(), kept)

    def test_an_annex_with_it_and_without_it_both_come_in(self):
        """Somebody else's is only taken by its form."""
        from silux import volcado
        for given, kept in ((None, None), ([["exit-code", 1]], [["exit-code", 1]]),
                            ([["Ana", "x"], "y", [1]], [[None, None]] * 3), ("Ana", [])):
            with self.subTest(given=given), tempfile.TemporaryDirectory() as target:
                recording = {"systemd": {"fallidos": ["a.service"]}}
                if given is not None:
                    recording["systemd"]["resultados"] = given
                cleaner = volcado._Anonymizer(pathlib.Path(target), recording)
                cleaner.cover_names_again()
                self.assertEqual(cleaner.recording["systemd"].get("resultados"), kept)

    def test_and_so_does_a_dump(self):
        from silux import volcado
        with tempfile.TemporaryDirectory() as target:
            cleaner = volcado._Anonymizer(pathlib.Path(target), {
                "plataforma": {"zona_horaria": "Europe/Madrid"},
                "systemd": {"fallidos": [self.UNIT]},
                "kernel": {"errores": [self.LINE]}})
            clean = cleaner.clean_recording()
        self.assertNotIn("zona_horaria", clean["plataforma"])
        self.assertEqual(clean["systemd"]["fallidos"], ["wg-quick@….service"])
        self.assertEqual(clean["kernel"]["errores"], ["wlp4s0: …"])


@unittest.skipIf(QApplication is None, "no PySide6")
class TestOnThePage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        qt.app()

    def page_of(self, snapshot):
        from silux.ui.pages.system import SystemPage
        window = pantalla.Ventana(snapshot)
        self.addCleanup(window.__exit__, None, None, None)
        window.__enter__().select_section("nav.system")
        QApplication.processEvents()
        page = window.ventana.stack.currentWidget()
        self.assertIsInstance(page, SystemPage)
        return page

    def test_every_new_row_shows(self):
        snapshot = with_health(
            shared_snapshot(EQUIPOS / "5800x3d"), desktop="KDE", desktop_version="6.8.3",
            packages=(("pacman", 1837), ("flatpak", 11)), access_control=("", None),
            timezone="Europe/Madrid", locale="es_ES.UTF-8", failed_units=(),
            kernel_errors=system.group_errors(JOURNAL))
        page = self.page_of(snapshot)
        values = {**{k: v.full_text() for k, v in page.os._values.items() if v.isVisible()},
                  **{k: v.full_text() for k, v in page.kernel._values.items() if v.isVisible()},
                  **{k: v.full_text() for k, v in page.activity._values.items()
                     if v.isVisible()}}
        self.assertEqual(values[_("sys.os.packages")], render.packages(snapshot.system.packages))
        self.assertEqual(values[_("sys.os.timezone")], "Europe/Madrid")
        self.assertEqual(values[_("sys.os.locale")], "es_ES.UTF-8")
        self.assertEqual(values[_("sys.kernel.desktop")], "KDE Plasma 6.8.3")
        self.assertEqual(values[_("sys.kernel.access")], _("sys.access.none"))
        self.assertEqual(values[_("sys.act.failed")], _("sys.failed.none"))
        self.assertIn(_("sys.act.load"), values)
        self.assertTrue(page.kernel_errors_card.isVisible())
        # The most repeated first.
        self.assertEqual(page.kernel_errors._cells[0][0].full_text(),
                         "usb 1-5: 1:1: cannot get freq at ep 0x82")

    def test_what_couldnt_be_read_is_not_a_row(self):
        page = self.page_of(shared_snapshot(EQUIPOS / "5800x3d-noviembre"))
        for grid, key in ((page.os, "sys.os.packages"), (page.os, "sys.os.timezone"),
                          (page.kernel, "sys.kernel.access"), (page.activity, "sys.act.failed"),
                          (page.activity, "sys.act.kernelerrors")):
            with self.subTest(key=key):
                self.assertFalse(grid._values[_(key)].isVisible())
        self.assertFalse(page.kernel_errors_card.isVisible())

    def test_a_journal_it_cant_read_is_said_so(self):
        page = self.page_of(with_health(shared_snapshot(EQUIPOS / "5800x3d"),
                                        kernel_errors=None, kernel_journal_readable=False))
        value = page.activity._values[_("sys.act.kernelerrors")]
        self.assertTrue(value.isVisible())
        self.assertEqual(value.full_text(), _("sys.kerr.unreadable"))
        self.assertFalse(page.kernel_errors_card.isVisible())

    def test_no_errors_is_said(self):
        page = self.page_of(with_health(shared_snapshot(EQUIPOS / "5800x3d"), kernel_errors=()))
        self.assertEqual(page.activity._values[_("sys.act.kernelerrors")].full_text(),
                         _("sys.kerr.none"))
        self.assertFalse(page.kernel_errors_card.isVisible())


if __name__ == "__main__":
    unittest.main()
