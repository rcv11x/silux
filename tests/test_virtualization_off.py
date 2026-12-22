"""VT-x or AMD-V that the processor has and the system doesn't see active,
usually because the BIOS turned it off: «supported» sent people to look for
the fault in VirtualBox."""

import dataclasses
import unittest

from silux import cli, render, report
from silux.i18n import _
from silux.model import CpuType, Platform
from tests import screens
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot

# CPUID declares it and /proc/cpuinfo doesn't list it.
OFF = {"a8-6410": "AMD-V", "athlon-3000g": "AMD-V", "athlon-ii-x2-250u": "AMD-V",
       "ryzen3-4100-acpi-cpufreq": "AMD-V", "ryzen7-5700x-7900gre": "AMD-V",
       "ryzen7-5800x-arc-a770": "AMD-V", "celeron-g3900": "VT-x",
       "celeron-g3900-kernel7": "VT-x", "core2-p8400": "VT-x", "core2-p8400-antix": "VT-x",
       "i5-2450m": "VT-x", "i5-8600k": "VT-x"}


def with_type(snapshot, **changes):
    types = tuple(dataclasses.replace(t, **changes) for t in snapshot.cpu.types)
    return dataclasses.replace(snapshot, cpu=dataclasses.replace(snapshot.cpu, types=types))


class TestWhatIsSaid(unittest.TestCase):

    def test_terminal_and_report(self):
        for dump, kind in (("i5-8600k", "VT-x"), ("athlon-3000g", "AMD-V")):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                off = _("cpu.virt.off").format(kind=kind)
                self.assertRegex(cli.dump(snapshot, cli.Style(False), ["cpu"]),
                                 rf"{_('cpu.field.virt')}\s+{off}")
                self.assertRegex(cli.dump(snapshot, cli.Style(False), ["board"]),
                                 rf"{_('board.plat.virt')}\s+{off}")
                self.assertIn(f"- Virtualización: {kind} · desactivada", report.build(snapshot))

    def test_not_known_is_not_off(self):
        # Nothing to compare with (no `flags` in /proc/cpuinfo).
        unknown = CpuType("general", "", virtualization="VT-x")
        self.assertFalse(render.virtualization_off(unknown))
        self.assertIsNone(render.virtualization(Platform(), unknown))

    def test_a_virtual_machine_is_its_hypervisors(self):
        guest = CpuType("general", "", virtualization="VT-x", virtualization_active=False,
                        in_virtual_machine=True)
        self.assertFalse(render.virtualization_off(guest))

    def test_a_processor_without_it_has_nothing_off(self):
        self.assertFalse(render.virtualization_off(CpuType("general", "")))

    def test_an_active_one_says_the_same_as_before(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        self.assertTrue(snapshot.cpu.types[0].virtualization_active)
        self.assertEqual(render.virtualization(snapshot.platform, snapshot.cpu.types[0]),
                         _("plat.virt.active").format(tipo="AMD-V"))


class TestOnThePage(unittest.TestCase):
    pass


def _on_its_page(self, folder):
    """CPU and Motherboard say it's off on the machines where it is, and only
    there."""
    kind = OFF.get(folder.name)
    for page in ("CPU", "Placa base"):
        said = [line for line in screens.section(folder, page).splitlines()
                if line.startswith("- Virtualización:") and "desactivada" in line]
        with self.subTest(page=page):
            self.assertEqual(bool(said), kind is not None)
            if kind:
                self.assertIn(f"{kind} · desactivada", said[0])


per_dump(TestOnThePage, "on_its_page", _on_its_page)


if __name__ == "__main__":
    unittest.main()
