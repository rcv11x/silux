"""How wide a processor's physical addresses are and what they reach, among
the numbers that identify it (folded): from the kernel's «address sizes». Its
name mustn't read as the RAM the machine takes."""

import re
import unittest
from unittest import mock

from silux import cli, render, report
from silux.i18n import _
from silux.model import CpuType
from silux.providers import sysfs_cpu
from tests import screens
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestWhatIsSaid(unittest.TestCase):

    def test_real_processors(self):
        for dump, said in (("5800x3d", "48 bits (256 TiB)"), ("i5-10400", "39 bits (512 GiB)"),
                           ("core2-t5550", "36 bits (64 GiB)"), ("atom-n470", "32 bits (4 GiB)")):
            with self.subTest(dump=dump):
                cpu_type = shared_snapshot(EQUIPOS / dump).cpu.types[0]
                self.assertEqual(render.physical_addresses(cpu_type), said)

    def test_another_architecture_says_nothing(self):
        with mock.patch.object(sysfs_cpu, "read_text", return_value="processor : 0\nCPU part : 0xd0b"):
            self.assertIsNone(sysfs_cpu.physical_address_bits())
        self.assertIsNone(render.physical_addresses(CpuType("general", "")))

    def test_terminal_and_report(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        self.assertRegex(cli.dump(snapshot, cli.Style(False), ["cpu"]),
                         rf"{_('cpu.field.address')}\s+48 bits \(256 TiB\)")
        self.assertIn("- Direcciones físicas: 48 bits (256 TiB)", report.build(snapshot))


class TestOnThePage(unittest.TestCase):
    pass


def _on_its_page(self, folder):
    """Each core type's identification says what its /proc/cpuinfo does."""
    text = (folder / "proc" / "cpuinfo").read_text(encoding="utf-8")
    bits = re.search(r"address sizes\s*: (\d+) bits physical", text).group(1)
    rows = re.findall(r"^- Direcciones físicas: (\d+) bits \(\d+ [GT]iB\)$",
                      screens.section(folder, "CPU"), re.M)
    self.assertEqual(rows, [bits] * len(shared_snapshot(folder).cpu.types))


per_dump(TestOnThePage, "on_its_page", _on_its_page)


if __name__ == "__main__":
    unittest.main()
