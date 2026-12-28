"""A report whose raw data don't fit where it is sent goes without them, and
says so before and in it.

The server takes 1 MB. Each thread of a processor adds some 5 kB of raw data,
so a machine with some hundred and forty of them, a server, had a report it
couldn't send. No such machine has been seen: the one here is MADE UP, a Ryzen
9 9950X3D's dump with its package eight times.
"""

import contextlib
import importlib.util
import json
import pathlib
import re
import shutil
import tempfile
import unittest
from unittest import mock

from silux import annex, cli, i18n, render, report_send, volcado
from silux.i18n import _
from tests import qt, test_send
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_send import DUMP

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("silux_informes", ROOT / "server" / "silux-informes.py")
service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)

CPUS = "sys/devices/system/cpu"


@contextlib.contextmanager
def _a_server(packages: int):
    """The dump mounted with its package `packages` times: each thread's
    folders, its part of /proc/cpuinfo and its line in /proc/stat."""
    with volcado.mounted(EQUIPOS / "ryzen9-9950x3d") as mounted:
        root = pathlib.Path(mounted)
        cpus, info, stat = root / CPUS, root / "proc/cpuinfo", root / "proc/stat"
        threads = len(list(cpus.glob("cpu[0-9]*")))
        blocks, lines = info.read_text().rstrip("\n").split("\n\n"), stat.read_text()
        each = re.findall(r"^cpu\d+ .*$", lines, re.M)
        for package in range(1, packages):
            for thread in range(threads):
                new = package * threads + thread
                shutil.copytree(cpus / f"cpu{thread}", cpus / f"cpu{new}", symlinks=True)
                (cpus / f"cpu{new}/topology/physical_package_id").write_text(f"{package}\n")
                policy = cpus / f"cpu{new}/cpufreq"
                policy.unlink()
                policy.symlink_to(f"../cpufreq/policy{new}")
                shutil.copytree(cpus / f"cpufreq/policy{thread}", cpus / f"cpufreq/policy{new}",
                                symlinks=True)
                # Whose cache each is, in the package's own numbers.
                for shared in (cpus / f"cpu{new}/cache").glob("index*/shared_cpu_list"):
                    shared.write_text(re.sub(
                        r"\d+", lambda n: str(int(n[0]) + package * threads), shared.read_text()))
                blocks.append(re.sub(r"(?m)^(processor|physical id)(\s*): \d+$", lambda line: (
                    f"{line[1]}{line[2]}: {new if line[1] == 'processor' else package}"),
                    blocks[thread]))
                each.append(re.sub(r"^cpu\d+", f"cpu{new}", each[thread]))
        info.write_text("\n\n".join(blocks) + "\n\n")
        first, rest = lines.split("\n", 1)
        rest = "\n".join(line for line in rest.split("\n") if not re.match(r"cpu\d", line))
        stat.write_text("\n".join([first, *each, rest]))
        (cpus / "online").write_text(f"0-{packages * threads - 1}\n")
        yield root


class TestAServer(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from silux.ui import full_report

        qt.app()
        with _a_server(8) as _root, tempfile.TemporaryDirectory() as tmp:
            folder = volcado.dump("server", pathlib.Path(tmp), own={})
            cls.block = annex.to_text(folder)
            cls.snapshot = volcado.snapshot_of(folder)
            cls.manifest = json.loads((folder / volcado.MANIFEST).read_text())
        cls.report = full_report.build(cls.snapshot, anonymous=True, inside_app=True)

    def _dialog(self, block=None):
        from silux.ui.report_preview import ReportPreviewDialog

        dialog = ReportPreviewDialog()
        self.addCleanup(qt.close_and_delete, dialog)
        dialog._annex = (block or self.block, None)
        dialog.set_report(self.report, 0)
        return dialog

    def test_it_is_a_server_and_doesnt_fit(self):
        self.assertEqual((self.snapshot.cpu.total_threads, self.snapshot.cpu.sockets), (256, 8))
        self.assertGreater(annex.too_large_to_send(self.report, self.block), report_send.MAX_BYTES)
        # With all of `/proc/cpuinfo` it would be more still: it is cut, and
        # it is said, and it isn't enough.
        self.assertEqual([cut["ruta"] for cut in self.manifest["recortados"]], ["/proc/cpuinfo"])

    def test_the_window_says_it_before_and_sends_it_without_them(self):
        for language in ("es", "en"):
            with self.subTest(language), i18n.speaking(language):
                dialog = self._dialog()
                why = annex.why_too_large(annex.too_large_to_send(self.report, self.block))
                self.assertEqual(dialog.annex_status.text(), _("report.annex.status.onlysaved"))
                seen = " ".join(dialog.text.toPlainText().split())
                self.assertIn(_("report.annex.onlysaved").format(reason=why), seen)
                self.assertNotIn(_("report.annex.onsave"), seen)
                self.assertTrue(dialog.upload_button.isEnabled())
                sent, saved = dialog.report(to_send=True), dialog.report()
                self.assertEqual(sent.rstrip("\n").splitlines()[-1],
                                 _("report.annex.failed").format(reason=why))
                self.assertLess(len(sent.encode()), report_send.MAX_BYTES)
                # As the server reads it, and what is kept, whole.
                self.assertEqual(service.read_report(sent.encode(), ""), sent)
                self.assertTrue(report_send.is_report(sent))
                self.assertEqual(annex.find(saved), self.block)

    def test_one_that_fits_goes_as_it_did(self):
        dialog = self._dialog(annex.to_text(DUMP))
        self.assertEqual(dialog.report(to_send=True), dialog.report())
        self.assertNotIn(_("report.annex.status.onlysaved"), dialog.annex_status.text())

    def test_what_fits_to_the_byte(self):
        block = annex.to_text(DUMP)
        without = len(annex.section(block, None).encode()) + 1
        room = report_send.MAX_BYTES - without
        self.assertIsNone(annex.too_large_to_send("x" * room, block))
        self.assertEqual(annex.too_large_to_send("x" * (room + 1), block), report_send.MAX_BYTES + 1)
        self.assertIsNone(annex.too_large_to_send("x" * report_send.MAX_BYTES, None))


class TestFromTheTerminal(unittest.TestCase):
    """`--send`, on that machine: the rest of it, as on any other."""

    setUp = test_send.TestSendFromTheTerminal.setUp
    _run = test_send.TestSendFromTheTerminal._run
    _upload = test_send.TestSendFromTheTerminal._upload

    def test_it_says_it_and_sends_it_without_them(self):
        raw = "x" * 99 + "\n"
        block = annex.to_text(DUMP) + "in /proc\nfile big\n" + ("| " + raw) * 11_000
        with mock.patch.object(annex, "of_this_machine", return_value=(block, None)):
            code, _out, errors = self._run(["--send", "--short"])
        self.assertEqual(code, 0, errors)
        [sent] = self.sent
        self.assertNotIn(raw, sent)
        self.assertTrue(report_send.is_report(sent))
        self.assertLess(len(sent.encode()), report_send.MAX_BYTES)
        weight = annex.too_large_to_send(sent[:sent.index(annex_heading(sent))], block)
        self.assertIn(render.size(report_send.MAX_BYTES), errors)
        self.assertIn(_("cli.send.noraw").split("{")[0], errors)
        self.assertIsNotNone(weight)

    def test_a_saved_report_that_is_too_large_says_what_to_do(self):
        path = pathlib.Path(self.cache) / "saved.md"
        path.write_text("x" * (report_send.MAX_BYTES + 1))
        code, _out, errors = self._run(["--send", str(path)])
        self.assertEqual((code, self.sent), (1, []))
        self.assertIn(_("cli.send.err.toolarge"), errors)

    def test_the_file_of_a_report_keeps_them(self):
        """`--report` writes a file: nothing is sent, and it is whole."""
        block = "silux-annex 1\nin /proc\nfile big\n" + ("| " + "x" * 99 + "\n") * 11_000
        with mock.patch.object(annex, "of_this_machine", return_value=(block, None)), \
                mock.patch.object(cli, "qt_can_start", return_value=True), \
                mock.patch.object(cli, "qt_missing_library", return_value=None):
            text, full = cli.report_text(shared_snapshot(DUMP), False, None, True)
        self.assertTrue(full)
        self.assertEqual(annex.find(text), block)


def annex_heading(report: str) -> str:
    return next(h for h in report_send.ANNEX_HEADINGS if h in report)


if __name__ == "__main__":
    unittest.main()
