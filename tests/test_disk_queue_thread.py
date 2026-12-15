"""The disk test says when the disk may not have been the limit, and the
path the requests took (P2).

With the queue's thread at almost a whole core, the figure may be the
processor's or the file system's rather than the disk's. Measured on this
5800X3D's NVMe with btrfs and io_uring, 14 December 2026: RND4K Q32T1
writing had the thread at 93 % of a core, nearly all of it in the kernel;
reading, at 70 %; the sequential tests under 20 %. The figures below are
those. The I/O path (scheduler, write cache, queued requests and SATA's NCQ)
changes the figure too, and the validation noted it by hand: now the method
line says it.
"""

import dataclasses
import itertools
import unittest

from silux import disktest
from silux.disktest import Lap
from silux.i18n import _
from tests.arbol import arbol
from tests.test_disktest import recorded
from tests.test_disktest_page import TabCase, visible_texts

LAP_NS = 2_000_000_000
# (user, system) of the queue's thread in each lap, as measured.
WRITING_4K_Q32 = ((10_000_000, 1_860_000_000), (12_000_000, 1_870_000_000),
                  (9_000_000, 1_875_000_000))
READING_SEQ = ((18_000_000, 22_000_000), (14_000_000, 26_000_000), (17_000_000, 23_000_000))
# This machine's two kinds of disk, as sysfs gives them.
SYSFS = {
    "/sys/block/nvme0n1/queue/scheduler": "[none] mq-deadline kyber adios bfq \n",
    "/sys/block/nvme0n1/queue/write_cache": "write back\n",
    "/sys/block/nvme0n1/queue/nr_requests": "1023\n",
    "/sys/block/sda/queue/scheduler": "none mq-deadline kyber adios [bfq] \n",
    "/sys/block/sda/queue/write_cache": "write back\n",
    "/sys/block/sda/queue/nr_requests": "64\n",
    "/sys/block/sda/device/queue_depth": "32\n",
    "/sys/block/sda/device/vendor": "ATA     \n",
    # A disk in a UAS enclosure: its queue isn't NCQ.
    "/sys/block/sdd/queue/scheduler": "none mq-deadline kyber adios [bfq] \n",
    "/sys/block/sdd/device/queue_depth": "30\n",
    "/sys/block/sdd/device/vendor": "JMicron \n",
}


def with_cpu(measure, times):
    """A measure's counted laps with the processor time its thread had,
    the measured laps over again for the recorded run's five."""
    laps = list(measure.laps)
    counted = [i for i, lap in enumerate(laps) if lap.number > 0]
    for index, (user, system) in zip(counted, itertools.cycle(times)):
        laps[index] = dataclasses.replace(laps[index], elapsed_ns=LAP_NS,
                                          cpu_user_ns=user, cpu_system_ns=system)
    return dataclasses.replace(measure, laps=tuple(laps))


def busy_result():
    """A recorded run with its RND4K Q32T1 writing at a whole core, and its
    sequential reading well under."""
    result = recorded("sn850x-btrfs")
    measures = tuple(
        with_cpu(m, WRITING_4K_Q32) if (m.name, m.direction) == ("RND4K Q32T1", "write")
        else with_cpu(m, READING_SEQ) if (m.name, m.direction) == ("SEQ1M Q8T1", "read")
        else m for m in result.measures)
    result = dataclasses.replace(result, measures=measures, io_path=(
        disktest.IoPath("nvme0n1", "none", "write back", 1023, None),))
    return dataclasses.replace(result, warnings=disktest.warnings_of(result))


class TestTheQueuesThread(unittest.TestCase):

    def test_how_much_of_a_core_each_lap_took(self):
        lap = Lap(1, elapsed_ns=LAP_NS, cpu_user_ns=10_000_000, cpu_system_ns=1_860_000_000)
        self.assertAlmostEqual(lap.cpu_share, 0.935)
        # A history from before says nothing.
        self.assertIsNone(Lap(1).cpu_share)

    def test_a_thread_at_a_whole_core_is_said(self):
        result = busy_result()
        self.assertIn("queue_thread_busy", result.warnings)
        self.assertEqual([(m.name, m.direction) for m in disktest.busy_queue_threads(result)],
                         [("RND4K Q32T1", "write")])
        # Without the figures, nothing is supposed.
        self.assertNotIn("queue_thread_busy", recorded("sn850x-btrfs").warnings)
        # Nor where it went through the page cache: copying memory took the
        # thread, and that has its own note.
        cached = dataclasses.replace(result, measures=tuple(
            dataclasses.replace(m, cached_bytes=1 << 20) for m in result.measures))
        self.assertEqual(disktest.busy_queue_threads(cached), [])

    def test_it_survives_the_history(self):
        result = busy_result()
        disktest.save_history([result])
        self.addCleanup(lambda: disktest.history_path().unlink(missing_ok=True))
        loaded = disktest.load_history()[0]
        self.assertEqual(loaded.io_path, result.io_path)
        self.assertEqual(loaded.measure("RND4K Q32T1", "write").median.cpu_share,
                         result.measure("RND4K Q32T1", "write").median.cpu_share)


class TestTheIoPath(unittest.TestCase):

    def test_what_sysfs_says_of_each_disk(self):
        with arbol(SYSFS):
            self.assertEqual(disktest.io_path("nvme0n1"),
                             disktest.IoPath("nvme0n1", "none", "write back", 1023, None))
            self.assertEqual(disktest.io_path("sda"),
                             disktest.IoPath("sda", "bfq", "write back", 64, 32, ata=True))
            self.assertFalse(disktest.io_path("sdd").ata)
            # A disk that publishes none of it.
            self.assertEqual(disktest.io_path("sdz"), disktest.IoPath("sdz"))


class TestOnThePage(TabCase):

    def test_the_note_the_column_and_the_method_line(self):
        disktest.save_history([busy_result()])
        tab = self.tab()
        tab.detail_button.setChecked(True)
        self.app.processEvents()
        text = visible_texts(tab)
        self.assertIn(_("disktest.note.queue_thread_busy"), text)
        self.assertIn(f"RND4K Q32T1 ({_('disktest.dir.write')})", text)
        cells = [[cell.full_text() for cell in row] for row in tab.laps_table._cells]
        rows = {(row[0], row[1]): row[-1].replace(" ", " ") for row in cells}
        self.assertEqual(set(rows["RND4K Q32T1", _("disktest.dir.write")].split("  ")),
                         {"94 %"})
        self.assertEqual(set(rows["SEQ1M Q8T1", _("disktest.dir.read")].split("  ")), {"2 %"})
        # Where the run didn't say, a dash.
        self.assertEqual(rows["RND4K Q1T1", _("disktest.dir.read")], "—")
        self.assertIn(_("disktest.method.path.noscheduler"), tab.method.text())
        self.assertIn(_("disktest.method.path.requests").format(n=1023), tab.method.text())


if __name__ == "__main__":
    unittest.main()
