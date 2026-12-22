"""A machine whose kernel's log names a disk still gives its annex, and the
annex says of each error what the report does: a btrfs missing a disk is the
one that most needs both.

The errors go where the dumper finds them, in what `journalctl` answered, and
not into the snapshot by hand: that way nobody saw the dump leave a UUID at
zero, `anonymize` take it for a real one, and the report go without its annex.
"""

import json
import pathlib
import shutil
import tempfile
import unittest
import uuid

from silux import privacidad, sysroot, volcado
from silux.collector import Collector
from tests.test_equipos import EQUIPOS

DISK = str(uuid.uuid5(uuid.NAMESPACE_URL, "https://example.invalid/disk"))
ERRORS = {
    f"BTRFS error (device sda3): devid 2 uuid {DISK} is missing":
        "BTRFS error (device sda3): devid 2 uuid … is missing",
    f"BTRFS error (device sda3): device belongs to fsid {DISK}":
        "BTRFS error (device sda3): device belongs to fsid …",
    f"/dev/disk/by-uuid/{DISK}: Can't lookup blockdev":
        "/dev/disk/by-uuid/…: Can't lookup blockdev",
    "/dev/disk/by-label/Fotos: Can't lookup blockdev":
        "/dev/disk/by-label/…: Can't lookup blockdev",
    "wlan0: deauthenticated from 00:00:5e:00:53:01 (Reason: 6)":
        f"wlan0: deauthenticated from {privacidad.MAC} (Reason: 6)",
    "Failed to mount mnt-Fotos.mount - /mnt/Fotos.": "Failed to mount mnt-….mount - /mnt/….",
    "nfs: server nas.casa not responding, timed out":
        "nfs: server … not responding, timed out"}
UNITS = {"mnt-Fotos.mount": "mnt-….mount", "var-lib-docker.mount": "var-lib-docker.mount",
         "wg-quick@" + "casa.service": "wg-quick@….service", "swapfile.swap": "swapfile.swap"}


def machine_with_errors(folder: pathlib.Path) -> pathlib.Path:
    machine = folder / "machine"
    shutil.copytree(EQUIPOS / "i5-10400", machine, symlinks=True)
    recorded = machine / sysroot.RECORDING_FILE
    answers = json.loads(recorded.read_text())
    answers["systemd"]["fallidos"] = list(UNITS)
    answers["kernel"] = {"errores": list(ERRORS), "diario_legible": True}
    recorded.write_text(json.dumps(answers))
    return machine


class TestTheAnnexIsThere(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        folder = pathlib.Path(temporary.name)
        with volcado.mounted(machine_with_errors(folder)):
            collector = Collector()
            try:
                cls.system = privacidad.anonymize(collector.snapshot()).system
            finally:
                collector.close()
            cls.dump = volcado.dump("out", folder)      # refused, there is no annex

    def test_the_report_and_the_annex_say_the_same(self):
        answers = json.loads((self.dump / sysroot.RECORDING_FILE).read_text())
        for where, errors, units in (
                ("report", [text for text, _times in self.system.kernel_errors],
                 list(self.system.failed_units)),
                ("annex", answers["kernel"]["errores"], answers["systemd"]["fallidos"])):
            with self.subTest(where=where):
                self.assertEqual(errors, list(ERRORS.values()))
                self.assertEqual(units, list(UNITS.values()))

    def test_an_older_annex_is_covered_when_it_becomes_a_dump(self):
        recorded = self.dump / sysroot.RECORDING_FILE
        answers = json.loads(recorded.read_text())
        old = dict(answers, kernel={"errores": list(ERRORS)}, systemd={"fallidos": list(UNITS)})
        copy = self.dump.parent / "older"
        shutil.copytree(self.dump, copy, symlinks=True)
        (copy / sysroot.RECORDING_FILE).write_text(json.dumps(old))
        volcado.bring_up_to_date(copy)
        now = json.loads((copy / sysroot.RECORDING_FILE).read_text())
        self.assertEqual(now["kernel"]["errores"], list(ERRORS.values()))
        self.assertEqual(now["systemd"]["fallidos"], list(UNITS.values()))

    def test_a_text_made_long_on_purpose_is_cut(self):
        """Another's annex can hold anything, and what the rules take grows
        with the square of a text's length."""
        copy = self.dump.parent / "long"
        shutil.copytree(self.dump, copy, symlinks=True)
        recorded = copy / sysroot.RECORDING_FILE
        answers = json.loads(recorded.read_text())
        answers["kernel"]["errores"] = ["a:" * 50_000]
        recorded.write_text(json.dumps(answers))
        (copy / "proc/cmdline").write_text("quiet " + "x=1 " * 50_000)
        volcado.bring_up_to_date(copy)
        (line,) = json.loads(recorded.read_text())["kernel"]["errores"]
        self.assertLessEqual(len(line), volcado.LONGEST_TEXT)
        self.assertLessEqual(len((copy / "proc/cmdline").read_text()), volcado.LONGEST_TEXT + 1)


if __name__ == "__main__":
    unittest.main()
