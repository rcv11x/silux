"""KVM's module of the other maker says so at error level, and it is no fault.

`kvm_amd` on an Intel processor writes «isn't AMD or Hygon», which can't mean
anything else. `kvm_intel` on an AMD one writes «VMX not supported by CPU 1»,
the same line as on an Intel one that should have VMX: there it is an error,
so it takes the processor's maker to tell. Only those two messages, whole.
"""

import dataclasses
import unittest

from silux import cli, harmless_errors, privacidad, render
from silux.i18n import _
from silux.model import to_jsonable
from tests.test_equipos import EQUIPOS, shared_snapshot

AMD, HYGON, INTEL = "AuthenticAMD", "HygonGenuine", "GenuineIntel"
NO_VMX = "kvm_intel: VMX not supported by CPU 11"
NO_SVM = "kvm_amd: CPU 9 isn't AMD or Hygon"
# Others of KVM's, and that one with something more or without its module.
OTHERS = ("kvm_intel: VMX not enabled (by BIOS) in MSR_IA32_FEAT_CTL on CPU 11",
          "kvm_intel: VMX not supported by CPU 11, error -5",
          "kvm_amd: SVM not supported by CPU 9",
          "kvm_amd: SVM disabled (by BIOS) in MSR_VM_CR on CPU 9",
          "kvm: already loaded vendor module 'kvm_amd'",
          "kvm [1564041]: vcpu0, guest rIP: 0x1 Unhandled WRMSR(0xc0010007) = 0xffff",
          "kvm: VMX not supported by CPU 11")


class TestByTheProcessorsMaker(unittest.TestCase):
    def test_intel_s_module_on_each_maker(self):
        for vendor, why in ((AMD, "kvm_intel"), (HYGON, "kvm_intel"), (INTEL, None),
                            # They have VMX: Zhaoxin's and VIA's.
                            ("CentaurHauls", None), ("  Shanghai  ", None),
                            (None, None), ("", None)):
            with self.subTest(vendor=vendor):
                self.assertEqual(harmless_errors.reason(NO_VMX, vendor), why)

    def test_amd_s_module_says_it_itself(self):
        for vendor in (INTEL, "CentaurHauls", None):
            with self.subTest(vendor=vendor):
                self.assertEqual(harmless_errors.reason(NO_SVM, vendor), "kvm_amd")

    def test_any_other_of_kvm_s_is_an_error(self):
        for vendor in (AMD, INTEL, None):
            for message in OTHERS:
                with self.subTest(vendor=vendor, message=message):
                    self.assertIsNone(harmless_errors.reason(message, vendor))


class TestOnTheDumps(unittest.TestCase):
    def test_two_amd_with_intel_s_and_an_intel_with_amd_s(self):
        for dump, vendor, why in (("ryzen7-5800x", AMD, "kvm_intel"),
                                  ("ryzen7-8700g", AMD, "kvm_intel"),
                                  ("core-ultra5-225u", INTEL, "kvm_amd")):
            with self.subTest(dump=dump):
                system = shared_snapshot(EQUIPOS / dump).system
                self.assertEqual(system.cpu_vendor_id, vendor)
                self.assertIn(why, {why for _text, _times, why in system.harmless_kernel_errors})
                # The report's copy tells the same.
                covered = privacidad.anonymize(shared_snapshot(EQUIPOS / dump)).system
                self.assertEqual(covered.harmless_kernel_errors, system.harmless_kernel_errors)

    def test_on_an_intel_it_stays_an_error_everywhere(self):
        amd = shared_snapshot(EQUIPOS / "ryzen7-5800x")
        intel = dataclasses.replace(amd, system=dataclasses.replace(
            amd.system, cpu_vendor_id=INTEL))
        [times] = [n for text, n in amd.system.kernel_errors if text.startswith("kvm_intel: VMX")]
        for snapshot, harmless in ((amd, True), (intel, False)):
            with self.subTest(harmless=harmless):
                system = snapshot.system
                count = render.kernel_errors(system.kernel_errors, True, system.cpu_vendor_id)
                self.assertEqual(_("sys.kerr.harmless").format(n=times) in count, harmless)
                text = " ".join(cli.dump(snapshot, cli.Style(enabled=False),
                                         only=["system"]).split())
                self.assertEqual(render.harmless_reason("kvm_intel") in text, harmless)
                said = to_jsonable(system)
                self.assertEqual("kvm_intel" in {row[2] for row in said["harmless_kernel_errors"]},
                                 harmless)
                # For telling it, not one more datum: the processor has its own.
                self.assertNotIn("cpu_vendor_id", said)

    def test_the_page_puts_it_apart(self):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.system import SystemPage
        from tests import qt
        from tests.pantalla import textos_de

        page = SystemPage(theme.palette_for(qt.app(), "dark"), Preferences().normalized())
        page.apply(shared_snapshot(EQUIPOS / "ryzen7-5800x"))
        self.assertIn(render.harmless_reason("kvm_intel"), textos_de(page))
        self.assertNotIn("kvm_intel", " ".join(
            row[0].full_text() for row in page.kernel_errors._cells))


if __name__ == "__main__":
    unittest.main()
