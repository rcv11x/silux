"""Each dump's full report with tests on record: a processor test, a memory
test and a disk test run on a pen drive.

The tests that walk every dump's report ran with an empty history, so the
sections that only exist with one were never checked: in English, for
Spanish left in them, and for what a pen drive's mount carries.
"""

import dataclasses
import re
import unittest

from silux import cputest, disktest, i18n, memtest
from silux.i18n import _
from tests.per_dump import per_dump
from tests.test_disktest import recorded as disk_run
from tests.test_equipos import shared_snapshot
from tests.test_memtest import recorded as memory_run

SPANISH = re.compile(r"[áéíóúñ¿¡]", re.I)
OWNER, LABEL = "lucia", "VIAJE 2026"


def cpu_result() -> cputest.Result:
    """A clean standard processor test against the reference's scene."""
    table = cputest.reference_tables()[0]
    return cputest.Result(timestamp=1764855900.0, threads_asked=cputest.ALL,
                          seconds_asked=cputest.STANDARD_S, rate=2.0e9, rays_per_s=4.6e7,
                          table=table, checked=900, logical=16, cpus_allowed=16,
                          curve=(2.0e9, 2.0e9), clock_curve=(4400.0, 4400.0))


class TestTheReportWithHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tests import qt

        qt.app()
        cls.previous = i18n.current()
        i18n.set_language("en")

    @classmethod
    def tearDownClass(cls):
        i18n.set_language(cls.previous)

    def setUp(self):
        for clear in (cputest.clear_history, memtest.clear_history, disktest.clear_history):
            clear()
            self.addCleanup(clear)
        cputest.save_history([cpu_result()])
        memtest.save_history([memory_run()])
        disktest.save_history([dataclasses.replace(disk_run("cruzer-blade-fat32"),
                                                   mountpoint=f"/run/media/{OWNER}/{LABEL}")])

    def _in_english(self, folder):
        from silux.ui import full_report

        text = full_report.build(shared_snapshot(folder), anonymous=True)
        self.assertEqual([line for line in text.splitlines() if SPANISH.search(line)], [])
        for title in ("## Memory test", "## Disk test"):
            self.assertIn(title, text)
        # The processor test on record, on the Performance page.
        for title in ("cputest.history.title", "cputest.last.title"):
            self.assertIn(f"### {_(title)}", text)
        self.assertNotIn(OWNER, text)
        self.assertNotIn(LABEL, text)


per_dump(TestTheReportWithHistory, "in_english", TestTheReportWithHistory._in_english)


if __name__ == "__main__":
    unittest.main()
