"""A microcode older than the newest the kernel knows of is said beside it (it
was only in System, among the processor's vulnerabilities), and only where
the kernel can be trusted on it."""

import unittest
from unittest import mock

from silux import cli, render, report
from silux.i18n import _
from silux.model import CpuType
from silux.providers import sysfs_cpu
from tests import screens
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot

OLD = {"i5-10400-b560m", "i5-4570", "i9-12900k"}
# «Vulnerable» too, with a 6.18, which calls old some that are up to date.
NOT_SURE = {"i5-2450m", "i7-10700f"}


def newer(said="Vulnerable", kernel=(7, 1), revision="0xf6") -> bool:
    with mock.patch.object(sysfs_cpu, "read_text", return_value=said), \
            mock.patch.object(sysfs_cpu.kernel, "running", return_value=kernel):
        return sysfs_cpu.newer_microcode(revision)


class TestWhenItIsKnown(unittest.TestCase):

    def test_only_where_the_kernel_tells_the_platforms_apart(self):
        # A Core 2 06-0f-0b is up to date at 0xba on some platforms and at
        # 0xbc on others: up to Linux 7.0, 0xba was old on all of them.
        for kernel, known in (((6, 16), False), ((6, 18), False), ((7, 0), False),
                              ((7, 1), True), ((7, 3), True), ((8, 0), True), (None, False)):
            with self.subTest(kernel=kernel):
                self.assertEqual(newer(kernel=kernel, revision="0xba"), known)

    def test_a_debug_one_may_have_none_newer(self):
        self.assertFalse(newer(revision="0x800000f4"))
        self.assertTrue(newer(revision="0x7fffffff"))

    def test_what_else_the_kernel_says(self):
        # Up to date, or not on its list; a guest, whose host makes it up; a
        # kernel without the file.
        for said in ("Not affected", "Unknown: running under hypervisor", None):
            with self.subTest(said=said):
                self.assertFalse(newer(said))

    def test_no_revision(self):
        for revision in (None, "", "unknown"):
            with self.subTest(revision=revision):
                self.assertFalse(newer(revision=revision))


class TestWhereItIsSaid(unittest.TestCase):

    def test_terminal_and_report(self):
        snapshot = shared_snapshot(EQUIPOS / "i5-10400-b560m")
        old = _("cpu.microcode.old").format(revision=snapshot.cpu.types[0].microcode)
        self.assertIn(old, cli.dump(snapshot, cli.Style(False), ["cpu"]))
        self.assertIn(f"- Microcódigo: {old}", report.build(snapshot))

    def test_no_microcode_is_a_dash(self):
        self.assertEqual(render.microcode(CpuType("general", "", microcode_old=True)), render.DASH)


class TestOnThePage(unittest.TestCase):

    def test_the_kernel_calls_old_the_ones_it_isnt_said_of(self):
        for dump in OLD | NOT_SURE:
            with self.subTest(dump=dump):
                path = EQUIPOS / dump / "sys/devices/system/cpu/vulnerabilities/old_microcode"
                self.assertEqual(path.read_text().strip(), "Vulnerable")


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
