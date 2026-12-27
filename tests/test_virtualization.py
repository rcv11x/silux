"""VT-x or AMD-V: CPU, Motherboard, the terminal, the JSON and the report say
the same, decided once. CPU said «supported» beside a Motherboard that said
«active», and also where the BIOS had it turned off, which sent people to look
for the fault in VirtualBox."""

import dataclasses
import json
import unittest

from silux import cli, render, report
from silux.i18n import _, in_spanish
from silux.model import Platform
from silux.providers.pci import virtualization_state
from tests import screens
from tests.architecture import is_x86
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot

# CPUID declares it and /proc/cpuinfo doesn't list it.
OFF = {"a8-6410": "AMD-V", "athlon-3000g": "AMD-V", "athlon-ii-x2-250u": "AMD-V",
       "ryzen3-4100-acpi-cpufreq": "AMD-V", "ryzen7-5700x-7900gre": "AMD-V",
       "ryzen7-5800x-arc-a770": "AMD-V", "celeron-g3900": "VT-x",
       "celeron-g3900-kernel7": "VT-x", "core2-p8400": "VT-x", "core2-p8400-antix": "VT-x",
       "i5-2450m": "VT-x", "i5-8600k": "VT-x"}
UNSUPPORTED = {"atom-n470", "celeron-560", "core2-e7400", "core2-t5550"}

INTEL, AMD, NEITHER, UNREAD = (frozenset({"lm", "vmx"}), frozenset({"lm", "svm"}),
                               frozenset({"lm"}), frozenset())


class TestTheDecision(unittest.TestCase):

    def test_every_case(self):
        for (declared, cpuid, flags, kvm, guest), decided in (
                # KVM's module only loads with it on.
                (("VT-x", True, INTEL, True, False), ("VT-x", "active")),
                (("AMD-V", True, AMD, True, False), ("AMD-V", "active")),
                # No /dev/kvm: the module isn't loaded, or a container hides it.
                (("AMD-V", True, AMD, False, False), ("AMD-V", "present")),
                (("VT-x", True, NEITHER, False, False), ("VT-x", "off")),
                # A flag missing outweighs a /dev/kvm that something else left.
                (("VT-x", True, NEITHER, True, False), ("VT-x", "off")),
                # No list to compare with isn't «off».
                (("VT-x", True, UNREAD, False, False), ("VT-x", "present")),
                ((None, True, NEITHER, False, False), (None, "unsupported")),
                # CPUID couldn't be asked: the kernel's list says it, or nobody.
                ((None, False, AMD, True, False), ("AMD-V", "active")),
                ((None, False, NEITHER, False, False), (None, None)),
                # An ARM: neither CPUID nor `flags`.
                ((None, False, UNREAD, True, False), (None, None)),
                # A guest's is its hypervisor's, but for nested KVM.
                (("VT-x", True, INTEL, True, True), ("VT-x", "active")),
                (("VT-x", True, INTEL, False, True), ("VT-x", "guest")),
                (("VT-x", True, NEITHER, False, True), ("VT-x", "guest")),
                ((None, True, NEITHER, False, True), (None, "guest"))):
            with self.subTest(declared=declared, cpuid=cpuid, flags=sorted(flags), kvm=kvm,
                              guest=guest):
                self.assertEqual(virtualization_state(declared, cpuid, flags, kvm, guest), decided)

    def test_under_xen_a_missing_flag_says_nothing(self):
        """Xen uses it itself and hides it from the system that manages its
        guests: neither «off» nor «not supported»."""
        for declared in ("VT-x", None):
            self.assertEqual(virtualization_state(declared, True, NEITHER, False, False, xen=True),
                             (None, None))
        self.assertEqual(virtualization_state("VT-x", True, INTEL, False, False, xen=True),
                         ("VT-x", "present"))

    def test_what_each_one_says(self):
        for state, kind, said in (
                ("active", "AMD-V", "activa (AMD-V), con el módulo KVM cargado"),
                ("present", "VT-x", "soportada (VT-x)"), ("off", "VT-x", "desactivada (VT-x)"),
                ("guest", "VT-x", "dentro de una máquina virtual (VT-x)"),
                ("guest", None, "dentro de una máquina virtual"),
                ("unsupported", None, "no soportada"), (None, None, None)):
            with self.subTest(state=state):
                platform = Platform(virtualization=state, virtualization_kind=kind)
                self.assertEqual(render.virtualization(platform, in_spanish), said)
                # Only what can be done something about has more to say.
                self.assertEqual(bool(render.virtualization_tip(platform)),
                                 state in ("present", "off"))


class TestWhereItIsSaid(unittest.TestCase):

    def test_terminal_json_and_report(self):
        for dump in ("5800x3d", "i5-8600k", "athlon-3000g", "core2-t5550", "qemu-kvm"):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                said = render.virtualization(snapshot.platform)
                for section, field in (("cpu", "cpu.field.virt"), ("board", "board.plat.virt")):
                    rows = [line for line in cli.dump(snapshot, cli.Style(False),
                                                      [section]).splitlines()
                            if line.strip().startswith(_(field))]
                    self.assertTrue(rows and rows[0].endswith(said), (section, rows))
                self.assertIn(f"- Virtualización: {render.virtualization(snapshot.platform, in_spanish)}",
                              report.build(snapshot))
                data = json.loads(json.dumps(dataclasses.asdict(snapshot.platform), default=str))
                self.assertEqual(data["virtualization"], snapshot.platform.virtualization)

    def test_not_known_has_no_row(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        unknown = dataclasses.replace(snapshot, platform=Platform())
        self.assertNotIn(_("cpu.field.virt"), cli.dump(unknown, cli.Style(False), ["cpu", "board"]))
        self.assertNotIn("Virtualización", report.build(unknown))


class TestOnThePage(unittest.TestCase):
    pass


def _on_its_page(self, folder):
    """CPU, on each core type, and Motherboard say the same, and it is what
    this machine has."""
    said = {page: [line for line in screens.section(folder, page).splitlines()
                   if line.startswith("- Virtualización:")] for page in ("CPU", "Placa base")}
    snapshot = shared_snapshot(folder)
    if not is_x86(snapshot):
        # AMD-V and VT-x are an x86's: an ARM says nothing of it.
        self.assertEqual((said["CPU"], said["Placa base"], snapshot.platform.virtualization),
                         ([], [], None))
        return
    line = f"- Virtualización: {render.virtualization(snapshot.platform, in_spanish)}"
    self.assertEqual(said["CPU"], [line] * len(snapshot.cpu.types))
    self.assertEqual(said["Placa base"], [line])
    state = snapshot.platform.virtualization
    self.assertEqual(state == "off", folder.name in OFF)
    self.assertEqual(state == "unsupported", folder.name in UNSUPPORTED)
    if state == "off":
        self.assertEqual(snapshot.platform.virtualization_kind, OFF[folder.name])


per_dump(TestOnThePage, "on_its_page", _on_its_page)


if __name__ == "__main__":
    unittest.main()
