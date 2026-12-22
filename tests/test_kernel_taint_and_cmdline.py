"""System: whether the kernel is tainted, and its command line.

Two cheap readings without permissions. The command line names the
machine's disks (root=UUID=…), its encrypted volumes and sometimes its name
or address: that is hidden when it is read, so neither the window nor a
report nor a dump holds it.
"""

import glob
import re
import unittest
from unittest import mock

from silux import cli, i18n, privacidad, render
from silux.i18n import _
from tests import pantalla, qt
from tests.arbol import arbol
from tests.test_equipos import EQUIPOS, foto, volcados

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

def _load(language):
    import json
    import pathlib
    from silux import i18n
    return json.loads((pathlib.Path(i18n.__file__).parent / "db" / "lang"
                       / f"{language}.json").read_text(encoding="utf-8"))


UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


class TestHidingTheCommandLine(unittest.TestCase):

    def test_what_names_the_machine_is_hidden(self):
        line = ("BOOT_IMAGE=/vmlinuz-linux rw quiet rootflags=subvol=/@ "
                "root=UUID=1234abcd-12ab-34cd-56ef-1234567890ab resume=PARTUUID=0a1b-02 "
                "cryptdevice=UUID=0a1b2c3d-1111-2222-3333-444455556666:root "
                "rd.luks.name=0a1b2c3d-1111-2222-3333-444455556666=cryptroot "
                "ip=192.0.2.5::192.0.2.1:255.255.255.0 systemd.hostname=casa "
                "foo=LABEL=MiDisco")
        hidden = privacidad.hide_cmdline_identifiers(line)
        self.assertEqual(hidden, (
            "BOOT_IMAGE=/vmlinuz-linux", "rw", "quiet", "rootflags=subvol=/@", "root=…",
            "resume=…", "cryptdevice=…", "rd.luks.name=…", "ip=…", "systemd.hostname=…",
            "foo=LABEL=…"))

    def test_no_dump_holds_a_uuid_in_its_command_line(self):
        for dump in volcados():
            path = dump / "proc" / "cmdline"
            if path.is_file():
                with self.subTest(dump=dump.name):
                    self.assertIsNone(UUID.search(path.read_text()))


class TestTaint(unittest.TestCase):

    def test_reasons(self):
        self.assertEqual(render.tainted(4096 + 8192),
                         f"{_('sys.taint.12')} · {_('sys.taint.13')}")
        self.assertEqual(render.tainted(0), _("sys.taint.no"))
        self.assertEqual(render.tainted(None), render.DASH)
        # A bit newer than the table is said, not dropped.
        self.assertIn("1048576", render.tainted(1 << 20))

    def test_p_is_the_license_not_proprietary(self):
        # The kernel sets P for any module whose license isn't GPL-compatible:
        # ZFS, under the CDDL, is free software.
        snapshot = foto(EQUIPOS / "celeron-g3900")[0]
        self.assertIn(("zfs", "PO"), snapshot.system.tainting_modules)
        text = render.tainted(snapshot.system.tainted, snapshot.system.tainting_modules)
        self.assertIn("con licencia no compatible con la GPL", text)
        self.assertEqual(len(re.findall(r"\bzfs\b", text)), 1)
        for language in ("es", "en"):
            for key in ("sys.taint.0", "sys.taint.which.0"):
                with self.subTest(language, key=key):
                    reason = _load(language)[key].lower()
                    self.assertNotIn("propietario", reason)
                    self.assertNotIn("proprietary", reason)
                    self.assertIn("gpl", reason)


MODULES = {"/proc/meminfo": "MemTotal: 1 kB\n",
           "/proc/sys/kernel/tainted": "12289\n",
           "/sys/module/nvidia/taint": "POE\n",
           "/sys/module/vboxdrv/taint": "OE\n",
           "/sys/module/ext4/taint": "\n"}


def _state(files=MODULES):
    from silux.providers.base import Draft
    from silux.providers.system import SystemState
    with arbol(files):
        draft = Draft()
        SystemState().collect(draft)
    return draft.system


class TestWhichModuleTaintsIt(unittest.TestCase):

    def test_the_modules_are_read_with_their_letters(self):
        self.assertEqual(_state().tainting_modules, (("nvidia", "POE"), ("vboxdrv", "OE")))

    def test_each_module_once_with_all_it_is(self):
        """The modules alike together, one or several; the others apart; what
        no module says, as it was."""
        # (mask, modules, Spanish, English)
        cases = (
            # Two modules, each out of tree and unsigned.
            (12288, (("it87", "OE"), ("v4l2loopback", "OE")),
             "módulos de fuera del kernel y sin firmar: it87, v4l2loopback",
             "out-of-tree and unsigned modules: it87, v4l2loopback"),
            # One alone, with a kernel warning before it.
            (12801, (("wl", "POE"),),
             "módulo con licencia no compatible con la GPL, de fuera del kernel y sin firmar: wl"
             " · el kernel dio un aviso",
             "GPL-incompatible, out-of-tree and unsigned module: wl"
             " · the kernel issued a warning"),
            # Not the same ones: only some unsigned.
            (12288, (("nvidia", "O"), ("nvidia_uvm", "O"), ("vboxdrv", "OE")),
             "módulos de fuera del kernel: nvidia, nvidia_uvm"
             " · módulo de fuera del kernel y sin firmar: vboxdrv",
             "out-of-tree modules: nvidia, nvidia_uvm"
             " · out-of-tree and unsigned module: vboxdrv"),
            # In the tree, unsigned: a kernel built by hand.
            (8192, (("amdgpu", "E"), ("btusb", "E")),
             "módulos sin firmar: amdgpu, btusb", "unsigned modules: amdgpu, btusb"),
            # The unsigned one was unloaded: the mark stays, and nobody says whose.
            (12288, (("zfs", "O"),),
             "módulo de fuera del kernel: zfs · un módulo sin firmar",
             "out-of-tree module: zfs · an unsigned module"),
            # A mark of the kernel's own keeps its sentence.
            (32768, (("livepatch_fix", "K"),),
             "el kernel está parcheado en vivo (livepatch_fix)",
             "the kernel is live patched (livepatch_fix)"),
        )
        for mask, modules, spanish, english in cases:
            for language, wanted in (("es", spanish), ("en", english)):
                with self.subTest(language, mask=mask, modules=modules), \
                     i18n.speaking(language):
                    self.assertEqual(render.tainted(mask, modules), wanted)

    def test_a_warning_is_no_module_and_nothing_is_read(self):
        files = {**MODULES, "/proc/sys/kernel/tainted": "512\n"}
        with mock.patch("glob.glob", wraps=glob.glob) as listed:
            system = _state(files)
        self.assertEqual(system.tainting_modules, ())
        self.assertFalse([c for c in listed.call_args_list if "module" in str(c)])

    def test_read_again_only_when_something_changes(self):
        from silux.providers.base import Draft
        from silux.providers.system import SystemState
        provider = SystemState()
        with arbol(MODULES), mock.patch("glob.glob", wraps=glob.glob) as listed:
            for _sample in range(3):
                provider.collect(Draft())
            self.assertEqual(len([c for c in listed.call_args_list if "module" in str(c)]), 1)


@unittest.skipIf(QApplication is None, "no PySide6")
class TestOnTheSystemPage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def page(self, window):
        window.select_section("Sistema")
        self.app.processEvents()
        return window.system_page

    def test_shown_when_the_machine_publishes_them(self):
        photo = foto(EQUIPOS / "5800x3d")[0]
        self.assertEqual(photo.system.tainted, 12288)
        with pantalla.Ventana(photo) as window:
            page = self.page(window)
            tainted = page.kernel._values[_("sys.kernel.tainted")]
            self.assertTrue(tainted.isVisible())
            self.assertEqual(tainted.full_text(),
                             render.tainted(12288, photo.system.tainting_modules))
            line = page.boot._values[_("sys.boot.cmdline")]
            self.assertTrue(line.isVisible())
            self.assertIn("root=…", line.full_text())

    def test_the_modules_are_named_on_the_page(self):
        import dataclasses
        photo = foto(EQUIPOS / "5800x3d")[0]
        state = _state()
        photo = dataclasses.replace(photo, system=dataclasses.replace(
            photo.system, tainted=state.tainted, tainting_modules=state.tainting_modules))
        with pantalla.Ventana(photo) as window:
            tainted = self.page(window).kernel._values[_("sys.kernel.tainted")]
            self.assertIn("de fuera del kernel y sin firmar: vboxdrv", tainted.full_text())

    def test_amdgpus_overdrive_is_named(self):
        """An RX 7900 XTX with OverDrive on: amdgpu marks the kernel out of
        spec (bit 2, S) when it loads with it, and says so in the log."""
        photo = foto(EQUIPOS / "7800x3d")[0]
        self.assertTrue(photo.system.tainted >> 2 & 1)
        with pantalla.Ventana(photo) as window:
            tainted = self.page(window).kernel._values[_("sys.kernel.tainted")]
            self.assertIn(f"{_('sys.taint.2')} ({_('sys.taint.overdrive')})",
                          tainted.full_text())
        # In the terminal too.
        self.assertIn(f"{_('sys.taint.2')} ({_('sys.taint.overdrive')})",
                      cli.dump(photo, cli.Style(False)))

    def test_hidden_when_the_dump_has_no_reading(self):
        with pantalla.Ventana(foto(EQUIPOS / "i5-10400")[0]) as window:
            page = self.page(window)
            self.assertFalse(page.kernel._values[_("sys.kernel.tainted")].isVisible())
            self.assertFalse(page.boot._values[_("sys.boot.cmdline")].isVisible())


if __name__ == "__main__":
    unittest.main()
