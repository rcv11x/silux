"""The kernel's messages at error level that aren't a fault, apart from the
errors: only those of the table, whole and exact. They are still shown, each
with why, on the page, in the terminal, in the JSON and in the report."""

import dataclasses
import json
import unittest

from silux import cli, harmless_errors, kernel_log, privacidad, render
from silux.i18n import _
from silux.model import to_jsonable
from silux.providers import system
from tests import pantalla, qt, screens
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication, QLabel
except ImportError:                                    # pragma: no cover
    QApplication = None

# Each reason, with its message as a dump has it.
HARMLESS = {
    "tdx": "virt/tdx: TDX not supported by the host platform",
    "sgx": "x86/cpu: SGX disabled or unsupported by BIOS.",
    "pcspkr": "Module pcspkr is blacklisted",
    "kvm_amd": "kvm_amd: CPU 9 isn't AMD or Hygon",
}
# NVIDIA's greeting as it loads: with who built the module, and as a report
# has it.
GREETINGS = (
    "NVRM: loading NVIDIA UNIX Open Kernel Module for x86_64  620.85.02  Release Build  "
    "(ana@portatil)  Mon Dec 7 10:33:24 UTC 2026",
    "NVRM: loading NVIDIA UNIX Open Kernel Module for x86_64  …",
)
# What looks like one of those and is an error: the same subsystem with
# another reason, as the kernel's code words it, or another ending.
ERRORS = {
    "tdx": ("virt/tdx: XSAVE is required for TDX",
            "virt/tdx: initialization failed: too few private KeyIDs available.",
            "virt/tdx: TDX not supported by the host platform (-5)"),
    "sgx": ("x86/cpu: VMX (outside TXT) disabled by BIOS",
            "x86/cpu: SGX Launch Control is locked. Disable SGX.",
            "x86/cpu: SGX disabled or unsupported by BIOS. Reset"),
    "pcspkr": ("Module nvidia is blacklisted",
               "Module pcspkr is blacklisted, error -1"),
    "kvm_amd": ("kvm_amd: SVM not supported by CPU 9",
                "kvm_intel: VMX not supported by CPU 9",
                "kvm_amd: CPU 9 isn't AMD or Hygon, error -5"),
}
# In some dump, and often nothing: but the message alone doesn't show it.
IN_DOUBT = (
    "x86/cpu: VMX (outside TXT) disabled by BIOS",
    "kvm_intel: VMX not supported by CPU 1",
    "amdgpu: Overdrive is enabled, please disable it before reporting any bugs unrelated "
    "to overdrive.",
    "usb 5-1.1: 3:1: cannot get freq at ep 0x82",
    "logitech-djreceiver 0003:046D:C54D.000C: logi_dj_recv_query_paired_devices error:-32",
)
FAULT = "usb 5-4.3: device descriptor read/64, error -32"


def dumps_with_errors():
    """Each dump that recorded the kernel's errors, and them grouped."""
    for path in sorted(EQUIPOS.glob("*/grabado.json")):
        lines = json.loads(path.read_text()).get("kernel", {}).get("errores")
        if lines:
            yield path.parent.name, system.group_errors(lines)


def with_errors(*groups, dump="5800x3d", **values):
    snapshot = shared_snapshot(EQUIPOS / dump)
    return dataclasses.replace(snapshot, system=dataclasses.replace(
        snapshot.system, kernel_errors=groups, **values))


class TestTheTable(unittest.TestCase):
    def test_each_message_is_told_and_one_like_it_is_an_error(self):
        for why, message in HARMLESS.items():
            with self.subTest(message=message):
                self.assertEqual(harmless_errors.reason(message), why)
            for error in ERRORS[why]:
                with self.subTest(error=error):
                    self.assertIsNone(harmless_errors.reason(error))

    def test_nvidias_greeting_isnt_a_fault_and_its_errors_are(self):
        """A machine with nothing wrong had «1 error» for having a GeForce."""
        for message in GREETINGS:
            with self.subTest(message=message):
                self.assertEqual(harmless_errors.reason(message), "nvrm")
        for error in ("NVRM: None of the NVIDIA devices were initialized.",
                      "NVRM: The NVIDIA probe routine failed for 1 device(s).",
                      "NVRM: No NVIDIA devices probed.",
                      "NVRM: Xid (PCI:0000:01:00): 79, GPU has fallen off the bus.",
                      "NVRM: loading NVIDIA UNIX Open Kernel Module for x86_64",
                      f"{GREETINGS[1]}\nNVRM: Xid", f"kernel: {GREETINGS[1]}"):
            with self.subTest(error=error):
                self.assertIsNone(harmless_errors.reason(error))

    def test_who_built_nvidias_module_doesnt_leave_the_machine(self):
        whole, covered = GREETINGS
        self.assertFalse(harmless_errors.names_nobody(whole))
        self.assertEqual(kernel_log.covered(whole), covered)
        self.assertEqual(harmless_errors.split(((covered, 1),)), ((), ((covered, 1, "nvrm"),)))

    def test_nvidias_greeting_on_arm_is_the_same_once_covered(self):
        """The report counted as an error what the window called normal."""
        for whole in GREETINGS:
            message = whole.replace("x86_64", "aarch64")
            covered = kernel_log.covered(message)
            self.assertEqual(covered, GREETINGS[1].replace("x86_64", "aarch64"))
            self.assertEqual(harmless_errors.reason(covered), "nvrm")

    def test_all_of_the_table_is_tested(self):
        self.assertEqual({why for _pattern, why in harmless_errors._HARMLESS}, set(HARMLESS))
        self.assertEqual([why for _pattern, why in harmless_errors._HARMLESS_WITH_A_NAME], ["nvrm"])

    def test_a_line_written_another_way_is_an_error(self):
        # `journalctl --output=cat` gives the message alone. With a time or a
        # name before it, or cut, it isn't the message that was checked.
        for message in HARMLESS.values():
            for line in (f"[    0.412345] {message}", f"kernel: {message}", f"<3>{message}",
                         message[:-1], message.lower(), f"{message}\n", f"{message} "):
                with self.subTest(line=line):
                    self.assertIsNone(harmless_errors.reason(line))

    def test_another_number_doesnt_make_it_an_error(self):
        # `group_errors` joins the messages that differ only in a number and
        # keeps the first: a pattern that took only one of them would hide
        # the others behind it.
        for why, message in HARMLESS.items():
            prefix, colon, rest = message.partition(": ")
            other = prefix + colon + system._VARYING.sub("31", rest)
            with self.subTest(other=other):
                self.assertEqual(harmless_errors.reason(other), why)

    def test_only_messages_some_dump_has(self):
        seen = {why for _dump, groups in dumps_with_errors()
                for _text, _times, why in harmless_errors.split(groups)[1]}
        self.assertEqual(seen, {*HARMLESS, "nvrm"})

    def test_in_doubt_it_is_an_error(self):
        seen = {text for _dump, groups in dumps_with_errors() for text, _times in groups}
        for message in IN_DOUBT:
            with self.subTest(message=message):
                self.assertIn(message, seen)
                self.assertIsNone(harmless_errors.reason(message))

    def test_tdx_that_is_on_and_failed_is_an_error(self):
        """The kernel writes the same line after the one that says why it
        couldn't start it: «this computer doesn't have it» was false."""
        why = ("virt/tdx: initialization failed: Hibernation support is enabled", 1)
        line, other = (HARMLESS["tdx"], 1), (HARMLESS["sgx"], 1)
        for groups in ((why, line, other), (line, other, why)):
            errors, harmless = harmless_errors.split(groups)
            self.assertEqual(set(errors), {why, line})
            self.assertEqual([text for text, *_rest in harmless], [HARMLESS["sgx"]])

    def test_nothing_is_lost_in_any_dump(self):
        for dump, groups in dumps_with_errors():
            with self.subTest(dump=dump):
                errors, harmless = harmless_errors.split(groups)
                self.assertCountEqual(
                    errors + tuple((text, times) for text, times, _why in harmless), groups)
                self.assertTrue(all(text in HARMLESS.values() or why == "nvrm"
                                    for text, _times, why in harmless), harmless)

    def test_covering_a_report_changes_neither_group(self):
        # What the report covers (names, addresses, disks) isn't in them, but
        # for who built NVIDIA's module.
        for dump, _groups in dumps_with_errors():
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                self.assertEqual(
                    privacidad.anonymize(snapshot).system.harmless_kernel_errors,
                    tuple((GREETINGS[1] if why == "nvrm" else text, times, why)
                          for text, times, why in snapshot.system.harmless_kernel_errors))


class TestTheTexts(unittest.TestCase):
    def test_the_count(self):
        tdx, kvm = (HARMLESS["tdx"], 1), (HARMLESS["kvm_amd"], 3)
        none = _("sys.kerr.none")
        cases = (
            # Only errors, only what isn't, both, repeated, and nothing.
            (((FAULT, 1),), render.counted("sys.kerr.count", 1)),
            ((tdx,), f"{none} · {_('sys.kerr.harmless.one')}"),
            (((FAULT, 2), tdx, kvm), _("sys.kerr.kinds.one").format(n=2) + " · "
             + _("sys.kerr.harmless").format(n=4)),
            ((), none))
        for groups, said in cases:
            with self.subTest(groups=groups):
                self.assertEqual(render.kernel_errors(groups), said)

    def test_a_journal_it_cant_read(self):
        self.assertEqual(render.kernel_errors(None, False), _("sys.kerr.unreadable"))
        self.assertIsNone(render.kernel_errors(None))

    def test_every_reason_has_its_words(self):
        for why in (*HARMLESS, "nvrm"):
            with self.subTest(why=why):
                self.assertNotIn("sys.kerr", render.harmless_reason(why))


class TestOutsideTheWindow(unittest.TestCase):
    def test_the_terminal_lists_both_apart(self):
        text = cli.dump(with_errors((HARMLESS["tdx"], 1), (FAULT, 3)),
                        cli.Style(enabled=False), only=["system"])
        errors, harmless = text.split(_("sys.card.kernelharmless"))
        self.assertIn(f"{FAULT} × 3", errors)
        self.assertNotIn(HARMLESS["tdx"], errors)
        self.assertIn(HARMLESS["tdx"], harmless)
        self.assertIn(render.harmless_reason("tdx"), " ".join(harmless.split()))

    def test_with_more_kinds_than_fit_it_says_where_they_all_are(self):
        """Not «in the report»: it lists as many as the page."""
        kinds = [(f"driver{chr(97 + n)}: it failed", 1)
                 for n in range(render.KERNEL_ERRORS_SHOWN + 2)]
        text = cli.dump(with_errors(*kinds), cli.Style(enabled=False), only=["system"])
        self.assertIn(render.counted("sys.kerr.more", 2), text)
        self.assertIn("journalctl -k", text)

    def test_the_terminal_with_none_or_unreadable(self):
        for groups, readable, said in (((), True, "sys.kerr.none"),
                                       (None, False, "sys.kerr.unreadable")):
            with self.subTest(said=said):
                snapshot = with_errors(dump="5800x3d", kernel_journal_readable=readable)
                snapshot = dataclasses.replace(snapshot, system=dataclasses.replace(
                    snapshot.system, kernel_errors=groups))
                text = cli.dump(snapshot, cli.Style(enabled=False), only=["system"])
                self.assertIn(_(said), text)
                self.assertNotIn(_("sys.card.kernelerrors"), text)
                self.assertNotIn(_("sys.card.kernelharmless"), text)

    def test_the_json_keeps_them_all_and_says_which(self):
        groups = ((HARMLESS["tdx"], 1), (FAULT, 3))
        said = to_jsonable(with_errors(*groups).system)
        self.assertEqual(said["kernel_errors"], [list(group) for group in groups])
        self.assertEqual(said["harmless_kernel_errors"], [[HARMLESS["tdx"], 1, "tdx"]])
        snapshot = shared_snapshot(EQUIPOS / "5800x3d-noviembre")
        self.assertIsNone(snapshot.system.kernel_errors)
        self.assertIsNone(to_jsonable(snapshot.system)["harmless_kernel_errors"])

    def test_the_report_has_the_two_groups_whole(self):
        # An i5-10400: three that mean nothing, among real errors.
        page = screens.section("i5-10400-b560m", _("nav.system"))
        errors, harmless = page.split(f"### {_('sys.card.kernelharmless')}")
        for why in ("tdx", "sgx", "pcspkr"):
            with self.subTest(why=why):
                self.assertNotIn(HARMLESS[why], errors)
                self.assertIn(f"- {HARMLESS[why]}\n  - {render.harmless_reason(why)}", harmless)
        self.assertIn(f"### {_('sys.card.kernelerrors')}", errors)


@unittest.skipIf(QApplication is None, "no PySide6")
class TestInTheWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        qt.app()

    def window(self, snapshot, section):
        window = pantalla.Ventana(snapshot)
        self.addCleanup(window.__exit__, None, None, None)
        window.__enter__().select_section(section)
        QApplication.processEvents()
        return window.ventana

    def test_both_groups(self):
        page = self.window(with_errors((HARMLESS["tdx"], 1), (FAULT, 3)),
                           "nav.system").stack.currentWidget()
        self.assertTrue(page.kernel_errors_card.isVisible())
        self.assertEqual([row[0].full_text() for row in page.kernel_errors._cells], [FAULT])
        self.assertTrue(page.harmless_card.isVisible())
        labels = page.harmless.findChildren(QLabel)
        self.assertEqual([label.text() for label in labels],
                         [HARMLESS["tdx"], render.harmless_reason("tdx")])
        # In grey.
        self.assertEqual({label.objectName() for label in labels}, {"Muted"})

    def test_with_only_those_no_error_is_said(self):
        page = self.window(with_errors((HARMLESS["tdx"], 1)),
                           "nav.system").stack.currentWidget()
        self.assertFalse(page.kernel_errors_card.isVisible())
        self.assertTrue(page.harmless_card.isVisible())
        self.assertTrue(page.activity._values[_("sys.act.kernelerrors")].full_text()
                        .startswith(_("sys.kerr.none")))

    def test_they_go_when_they_are_no_longer_there(self):
        window = self.window(with_errors((HARMLESS["tdx"], 1)), "nav.system")
        page = window.stack.currentWidget()
        page.apply(with_errors((FAULT, 1)))
        self.assertFalse(page.harmless_card.isVisible())
        self.assertEqual(page.harmless.report_lines(), [])

    def test_home_is_all_in_order_with_them(self):
        home = self.window(with_errors(*((text, 1) for text in HARMLESS.values())),
                           "nav.home").home_page
        self.assertIn(_("home.status.ok"), home.status.text())
        self.assertNotIn(_("home.status.hardware"), home.status.text())


if __name__ == "__main__":
    unittest.main()
