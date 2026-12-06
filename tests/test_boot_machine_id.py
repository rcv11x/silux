"""systemd-boot names a machine's entries with its machine-id, unless
/etc/kernel/entry-token says otherwise: «Entrada elegida» read
«<machine-id>-6.12.1-arch1-1.conf», and the kernel command line carries it
in «initrd=\\<machine-id>\\…». It came out as is, also in an anonymous
report, though the annex refused to go out with it. Hidden when read, in the
window, the report and the dump; and the dump's guard now looks for it in
UTF-16 too, which is how EFI variables keep their text.
"""

import pathlib
import shutil
import tempfile
import unittest

from silux import privacidad, volcado
from tests.test_equipos import EQUIPOS, foto

# Made up, with the machine-id's shape: 32 hex digits.
MACHINE_ID = "c0ffee00c0ffee00c0ffee00c0ffee00"
ENTRY = f"{MACHINE_ID}-6.12.1-arch1-1.conf"
CMDLINE = (f"initrd=\\{MACHINE_ID}\\6.12.1-arch1-1\\initrd "
           f"BOOT_IMAGE=/{MACHINE_ID}/6.12.1-arch1-1/linux quiet rw")
VARIABLE = "sys/firmware/efi/efivars/LoaderEntrySelected-4a67b082-0a4c-41cf-b6c7-440b29bb8c4f"


def _write(path: pathlib.Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    (path.write_bytes if isinstance(data, bytes) else path.write_text)(data)


def _efi(text: str) -> bytes:
    return b"\x06\x00\x00\x00" + text.encode("utf-16-le")


class TestHidden(unittest.TestCase):
    def test_in_the_command_line(self):
        hidden = privacidad.hide_cmdline_identifiers(CMDLINE)
        self.assertNotIn(MACHINE_ID, " ".join(hidden))
        self.assertEqual(hidden, ("initrd=\\…\\6.12.1-arch1-1\\initrd",
                                  "BOOT_IMAGE=/…/6.12.1-arch1-1/linux", "quiet", "rw"))

    def test_in_the_entry(self):
        self.assertEqual(privacidad.hide_boot_identifiers(ENTRY), "…-6.12.1-arch1-1.conf")
        self.assertEqual(privacidad.hide_boot_identifiers("linux-cachyos.conf"),
                         "linux-cachyos.conf")

    def test_a_token_of_its_own_is_hidden_and_the_distributions_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write(root / "etc/os-release", 'NAME="Arch Linux"\nID=arch\n')
            _write(root / "etc/kernel/entry-token", "portatil-de-ana\n")
            token = privacidad.custom_entry_token(tmp)
            self.assertEqual(token, "portatil-de-ana")
            self.assertEqual(privacidad.hide_boot_identifiers(
                "portatil-de-ana-6.12.1-arch1-1.conf", token), "…-6.12.1-arch1-1.conf")
            _write(root / "etc/kernel/entry-token", "arch\n")
            self.assertIsNone(privacidad.custom_entry_token(tmp))


class TestOnADump(unittest.TestCase):
    """A systemd-boot dump with the machine-id where systemd-boot puts it:
    neither the snapshot nor the report has it."""

    def test_the_window_and_the_report(self):
        from silux.ui import full_report
        from tests import qt

        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp) / "i5-1135g7"
            shutil.copytree(EQUIPOS / "i5-1135g7", folder, symlinks=True)
            _write(folder / VARIABLE, _efi(ENTRY))
            _write(folder / "proc/cmdline", CMDLINE + "\n")
            snapshot = foto(folder)[0]
        boot = snapshot.system.boot
        self.assertEqual(boot.entry, "…-6.12.1-arch1-1.conf")
        self.assertNotIn(MACHINE_ID, " ".join(boot.cmdline))
        qt.app()
        for anonymous in (True, False):
            with self.subTest(anonymous=anonymous):
                report = full_report.build(snapshot, sections=["system"], anonymous=anonymous)
                self.assertIn("…-6.12.1-arch1-1.conf", report)
                self.assertNotIn(MACHINE_ID, report)


class TestTheDumpsGuard(unittest.TestCase):
    def _tree(self, tmp) -> pathlib.Path:
        root = pathlib.Path(tmp)
        _write(root / VARIABLE, _efi(ENTRY))
        _write(root / "proc/cmdline", CMDLINE + "\n")
        return root

    def test_it_sees_the_machine_id_in_utf_16(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree(tmp)
            found = volcado.found_in(root, {}, own={MACHINE_ID: "el machine-id"})
        self.assertIn(VARIABLE, {path for path, _kind, _wanted in found})

    def test_and_after_cleaning_there_is_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree(tmp)
            volcado._Anonymizer(root, {}).clean_contents()
            found = volcado.found_in(root, {}, own={MACHINE_ID: "el machine-id"})
            entry = (root / VARIABLE).read_bytes()[4:].decode("utf-16-le")
        self.assertEqual(found, [])
        self.assertEqual(entry, "…-6.12.1-arch1-1.conf")


if __name__ == "__main__":
    unittest.main()
