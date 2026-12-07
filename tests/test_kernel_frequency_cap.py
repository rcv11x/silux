"""«Máxima (kernel)» is the ceiling the kernel applies, the policy's
included.

It came from `cpuinfo_max_freq`, the hardware's, and `scaling_max_freq` was
never read: a cap set with TLP, cpupower or auto-cpufreq didn't show, nor
did «El kernel limita a…».
"""

import pathlib
import shutil
import tempfile
import unittest

from silux import render, volcado
from silux.collector import Collector
from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "i5-10400-turbo"
CAP_KHZ = 3_500_000


def _capped_snapshot():
    with tempfile.TemporaryDirectory() as root:
        folder = pathlib.Path(root) / DUMP
        shutil.copytree(EQUIPOS / DUMP, folder, symlinks=True)
        cpufreq = folder / "sys" / "devices" / "system" / "cpu" / "cpufreq"
        for policy in cpufreq.glob("policy*"):
            (policy / "scaling_max_freq").write_text(f"{CAP_KHZ}\n")
        with volcado.mounted(folder):
            collector = Collector()
            try:
                return collector.snapshot()
            finally:
                collector.close()


class TestThePolicyCap(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.snapshot = _capped_snapshot()

    def test_it_is_the_ceiling(self):
        clocks = self.snapshot.cpu.types[0].clocks
        self.assertEqual(clocks.max_hz, CAP_KHZ * 1000)
        self.assertEqual(clocks.max_turbo_hz, 4_300_000_000)

    def test_it_is_said(self):
        clocks = self.snapshot.cpu.types[0].clocks
        self.assertEqual(render.turbo_note(clocks), _("clock.turbo.capped").format(
            actual=render.hz(CAP_KHZ * 1000), max=render.hz(4_300_000_000)))

    def test_on_the_cpu_page(self):
        from silux.ui import full_report
        from tests import qt

        qt.app()
        page = full_report.build(self.snapshot, sections=["cpu"])
        self.assertIn(render.hz(CAP_KHZ * 1000), page)
        self.assertIn(render.turbo_note(self.snapshot.cpu.types[0].clocks), page)

    def test_without_a_cap_nothing_changes(self):
        clocks = shared_snapshot(EQUIPOS / DUMP).cpu.types[0].clocks
        self.assertEqual(clocks.max_hz, 4_300_000_000)
        self.assertIsNone(render.turbo_note(clocks))


if __name__ == "__main__":
    unittest.main()
