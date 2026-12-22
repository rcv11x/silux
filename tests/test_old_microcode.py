"""A microcode older than the newest the kernel knows of is said beside it:
it was only in System, among the processor's vulnerabilities."""

import unittest
from unittest import mock

from silux import cli, render, report
from silux.i18n import _
from silux.model import CpuType
from silux.providers import sysfs_cpu
from silux.providers.base import Draft
from tests import screens
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot

OLD = {"i5-10400-b560m", "i5-2450m", "i5-4570", "i7-10700f", "i9-12900k"}


def said_by(kernel: str) -> bool:
    """What is taken from the kernel's `old_microcode` saying `kernel`."""
    real = sysfs_cpu.read_text

    def read(path):
        return kernel if path == sysfs_cpu.OLD_MICROCODE else real(path)

    draft = Draft()
    with mock.patch.object(sysfs_cpu, "read_text", read):
        sysfs_cpu.SysfsTopology().collect(draft)
    return {t["microcode_old"] for t in draft.types.values()} == {True}


class TestWhatIsSaid(unittest.TestCase):

    def test_terminal_and_report(self):
        snapshot = shared_snapshot(EQUIPOS / "i5-10400-b560m")
        old = _("cpu.microcode.old").format(revision=snapshot.cpu.types[0].microcode)
        self.assertIn(old, cli.dump(snapshot, cli.Style(False), ["cpu"]))
        self.assertIn(f"- Microcódigo: {old}", report.build(snapshot))

    def test_only_what_the_kernel_is_sure_of(self):
        self.assertTrue(said_by("Vulnerable"))
        # Up to date, or not on its list; a guest, whose host makes it up.
        for kernel in ("Not affected", "Unknown: running under hypervisor", None):
            with self.subTest(kernel=kernel):
                self.assertFalse(said_by(kernel))

    def test_no_microcode_is_a_dash(self):
        self.assertEqual(render.microcode(CpuType("general", "", microcode_old=True)), render.DASH)


class TestOnThePage(unittest.TestCase):
    pass


def _on_its_page(self, folder):
    """The CPU page says it on every core type of the machines with an old
    one, and on no other."""
    rows = [line for line in screens.section(folder, "CPU").splitlines()
            if line.startswith("- Microcódigo:")]
    said = ["hay uno más nuevo" in line for line in rows]
    self.assertEqual(any(said), folder.name in OLD)
    self.assertEqual(any(said), all(said) and bool(said))


per_dump(TestOnThePage, "on_its_page", _on_its_page)


if __name__ == "__main__":
    unittest.main()
