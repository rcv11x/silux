"""The charts' history on disk (`silux.history_store`).

What the design asks of it (notes, «Las gráficas: aspecto e histórico»,
decided by the author on 3 and 13 December 2026): SQLite in WAL mode, one
thread writing in batches, a second a point for 24 hours, a minute for 30
days and an hour for a year, each keeping its minimum, mean and maximum; a
schema with a version, a copy before migrating, a newer database opened only
to read, a damaged one set aside; gaps never filled; clocks in Hz.
"""

import math
import pathlib
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest import mock

from silux import history_store
from silux.history_store import FILE_NAME, HistoryStore

# A fixed «now», far from the epoch so a year back is still positive.
NOW = 1_800_000_000.0


class Clock:
    def __init__(self, now: float = NOW) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


class StoreTest(unittest.TestCase):

    def setUp(self):
        self.folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-history-"))
        self.clock = Clock()

    def store(self) -> HistoryStore:
        store = HistoryStore(self.folder, clock=self.clock)
        self.addCleanup(store.close)
        return store

    def rows(self, table: str) -> list[tuple]:
        """A tier of the file, a row each."""
        with sqlite3.connect(self.folder / FILE_NAME) as connection:
            return connection.execute(
                f"SELECT s.key, s.unit, t.t, t.low, t.mean, t.high, t.n FROM {table} t "
                "JOIN series s ON s.id = t.series ORDER BY s.key, t.t").fetchall()

    @staticmethod
    def seconds(store: HistoryStore) -> list[tuple]:
        """The seconds a store holds in memory, as (key, unit, t, value, n)."""
        with store._queue_lock:
            return sorted((key, unit, second, value, n)
                          for (key, unit), kept in store._seconds.items()
                          if kept.newest is not None
                          for second, value, n in kept.items(kept.oldest(), kept.newest + 1))


class TestItsFile(StoreTest):

    def test_it_is_made_with_its_version_in_wal(self):
        store = self.store()
        self.assertEqual(store.mode, "write")
        store.close()
        with sqlite3.connect(self.folder / FILE_NAME) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0],
                             history_store.SCHEMA_VERSION)
            self.assertEqual(connection.execute("PRAGMA journal_mode").fetchone()[0], "wal")

    def test_it_is_silux_db(self):
        """The whole program's database, a table for each thing (decided on
        14 December, before it ships): not «historial.db»."""
        self.assertEqual(FILE_NAME, "silux.db")
        self.assertEqual(self.store().path, self.folder / "silux.db")

    def test_a_history_db_from_before_is_taken_over(self):
        """A machine that ran the branch before the rename keeps what it
        had: the old file, with its WAL, becomes silux.db."""
        with mock.patch.object(history_store, "FILE_NAME", "historial.db"):
            old = self.store()
            old.record("cpu/usage", "%", 7.0, NOW - 5)
            old.close()
        self.assertTrue((self.folder / "historial.db").exists())
        store = self.store()
        self.assertEqual(store.mode, "write")
        self.assertFalse((self.folder / "historial.db").exists())
        self.assertEqual([b.mean for b in store.read("cpu/usage", "%", NOW - 60, NOW, 60).buckets],
                         [7.0])

    def test_a_second_keeps_one_number_and_its_minute_the_band(self):
        """The seconds without a band (decided on 16 December): the mean of
        what came in it. Its minute in the file keeps the lowest, the mean
        and the highest of its seconds."""
        store = self.store()
        store.record("cpu/usage", "%", 10.0, NOW - 30.2)
        store.record("cpu/usage", "%", 30.0, NOW - 30.7)
        store.record("cpu/usage", "%", 50.0, NOW - 29.0)
        self.assertEqual(self.seconds(store), [
            ("cpu/usage", "%", int(NOW - 31), 20.0, 2),
            ("cpu/usage", "%", int(NOW - 29), 50.0, 1),
        ])
        store.close()
        self.assertEqual(self.rows("minutes"), [("cpu/usage", "%", int(NOW - 60), 20.0, 30.0,
                                                 50.0, 3)])

    def test_the_seconds_are_never_written(self):
        """Decided on 16 December: the seconds live in memory only; on disk
        they were most of what the history wrote."""
        store = self.store()
        store.record("cpu/usage", "%", 10.0, NOW - 5)
        store.close()
        with sqlite3.connect(self.folder / FILE_NAME) as connection:
            tables = {name for (name,) in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertNotIn("seconds", tables)

    def test_what_is_not_a_float32_is_not_a_point(self):
        store = self.store()
        for value in (math.inf, math.nan, 1e300):
            store.record("cpu/usage", "%", value, NOW - 5)
        self.assertEqual(self.seconds(store), [])

    def test_clocks_are_kept_in_hz(self):
        store = self.store()
        store.record("clock/cpu0", "MHz", 4066.2, NOW - 5)
        [(key, unit, _t, low, _n)] = self.seconds(store)
        self.assertEqual((key, unit), ("clock/cpu0", "Hz"))
        # A second keeps float32's seven digits: 64 Hz in 4 GHz.
        self.assertAlmostEqual(low / 4_066_200_000.0, 1.0, places=7)
        mean = store.read("clock/cpu0", "MHz", NOW - 60, NOW, 60).buckets[0].mean
        self.assertAlmostEqual(mean / 4_066_200_000.0, 1.0, places=7)

    def test_a_network_chart_is_keyed_by_no_address(self):
        """systemd names a USB adapter after its MAC, and ZeroTier its
        interface after the network it joined: the charts' keys carried
        them into the file, which the docstring says never holds an
        address. Decided on 16 December: a USB adapter by its port, so two
        are never one curve; ZeroTier as «zt»."""
        from silux.model import NetworkInterface
        from silux.ui.pages.network import series_name

        cases = ((NetworkInterface(name="enx001122334455", usb_port="1-3"), "usb1-3"),
                 (NetworkInterface(name="wlx0a1b2c3d4e5f", kind="wifi", usb_port="2-1.4"),
                  "usb2-1.4"),
                 (NetworkInterface(name="enx001122334455"), "enx"),
                 (NetworkInterface(name="ztabcdef1234", kind="virtual"), "zt"),
                 (NetworkInterface(name="enp6s0"), "enp6s0"))
        for interface, expected in cases:
            with self.subTest(name=interface.name):
                self.assertEqual(series_name(interface), expected)

    def test_the_charts_time_is_turned_into_the_epoch(self):
        store = self.store()
        store.record_monotonic("cpu/usage", "%", 42.0, time.monotonic_ns())
        [(_key, _unit, t, *_rest)] = self.seconds(store)
        self.assertLessEqual(abs(t - NOW), 1)


class TestReadingBack(StoreTest):

    def test_a_gap_stays_a_gap(self):
        store = self.store()
        for second in [*range(0, 10), *range(30, 40)]:
            store.record("cpu/temp", "°C", 40.0 + second, NOW - 40 + second)
        read = store.read("cpu/temp", "°C", NOW - 40, NOW, 40)
        self.assertEqual([round(b.at - (NOW - 40)) for b in read.buckets],
                         [*range(0, 10), *range(30, 40)])
        self.assertEqual(read.step, 1)

    def test_a_wide_stretch_keeps_its_peak(self):
        store = self.store()
        for second in range(600):
            store.record("cpu/usage", "%", 99.0 if second == 123 else 5.0, NOW - 600 + second)
        store.close()
        read = store.read("cpu/usage", "%", NOW - 600, NOW, 10)
        self.assertEqual(len(read.buckets), 10)
        self.assertEqual(max(b.high for b in read.buckets), 99.0)
        self.assertEqual(min(b.low for b in read.buckets), 5.0)
        self.assertEqual(sum(b.n for b in read.buckets), 600)

    def test_a_view_from_mid_second_starts_with_a_whole_stretch(self):
        # The view asks from «now minus its span», fraction and all. The
        # second before that crept into the first stretch, two points where
        # there was one: the band drawn at the left edge of «En vivo». The
        # first one is whole, and holds only its own.
        store = self.store()
        for second in range(45):
            store.record("cpu/usage", "%", float(second), NOW - 45 + second)
        store.close()
        read = store.read("cpu/usage", "%", NOW - 40.5, NOW, 90)
        self.assertEqual(read.width, 1)
        self.assertEqual(sum(b.n for b in read.buckets), 41)
        self.assertTrue(all(b.n == 1 for b in read.buckets))
        self.assertEqual(read.buckets[0].low, 4.0)

    def test_what_waits_to_be_written_is_read_too(self):
        # With a batch every minute or every ten, «En vivo» and «15 min»
        # would come late from the file: the points still in memory count.
        store = self.store()
        for second in range(30):
            store.record("cpu/usage", "%", float(second), NOW - 30 + second)
        read = store.read("cpu/usage", "%", NOW - 30, NOW, 30)
        self.assertEqual(sum(b.n for b in read.buckets), 30)
        self.assertEqual(read.buckets[-1].mean, 29.0)

    def test_the_file_and_memory_together_count_each_point_once(self):
        """The minutes a batch wrote come from the file, the ones after it
        from memory: none twice, none missing."""
        self.clock.now = NOW - 3 * 3600
        store = self.store()
        for second in range(3 * 3600):
            store.record("cpu/usage", "%", 1.0, NOW - 3 * 3600 + second)
            if second % 1800 == 0:
                self.clock.now = NOW - 3 * 3600 + second
                self.assertTrue(store.flush_now())
        self.clock.now = NOW
        # Eight hours back: read from the minutes, file and memory.
        read = store.read("cpu/usage", "%", NOW - 8 * 3600, NOW, 480)
        self.assertEqual(read.step, 60)
        self.assertEqual(sum(b.n for b in read.buckets), 3 * 3600)

    def test_reopened_its_seconds_from_before_are_gone(self):
        """What a close loses: the seconds. A short view shows the new ones,
        and the minutes, whole, before them."""
        first = HistoryStore(self.folder, clock=self.clock)
        for second in range(120):
            first.record("cpu/usage", "%", 1.0, NOW - 180 + second)
        first.close()
        store = self.store()
        for second in range(120, 180):
            store.record("cpu/usage", "%", 2.0, NOW - 180 + second)
        read = store.read("cpu/usage", "%", NOW - 180, NOW, 180)
        # Filled from the minutes: neighbours a minute apart aren't a gap.
        self.assertEqual(read.step, 60)
        # Two minutes of the first, a stretch of a minute each; a second
        # each of the new one.
        self.assertEqual([b.n for b in read.buckets], [60, 60] + [1] * 60)
        self.assertEqual({b.mean for b in read.buckets[2:]}, {2.0})

    def test_a_long_stretch_reaches_past_what_was_rolled_up(self):
        # Read from the minutes, the last ones not yet rolled up came from
        # nowhere: the line stopped short of now.
        self.clock.now = NOW - 25 * 3600 + 60
        early = HistoryStore(self.folder, clock=self.clock)
        early.record("cpu/usage", "%", 10.0, NOW - 25 * 3600 + 30)
        early.close()
        self.clock.now = NOW - 300
        later = HistoryStore(self.folder, clock=self.clock)
        for second in range(300):
            later.record("cpu/usage", "%", 50.0, NOW - 600 + second)
        later.close()
        self.clock.now = NOW
        read = self.store().read("cpu/usage", "%", NOW - 25 * 3600, NOW, 100)
        self.assertEqual(read.step, 60)
        self.assertEqual(sum(b.n for b in read.buckets), 301)
        self.assertEqual(read.buckets[-1].mean, 50.0)

    def test_an_unknown_series_has_nothing(self):
        store = self.store()
        self.assertEqual(store.read("nothing", "%", NOW - 60, NOW, 60).buckets, [])


class TestByAge(StoreTest):

    def test_the_tiers_are_rolled_up_with_a_weighted_mean(self):
        start = NOW - 2 * 3600
        store = self.store()
        # Two hours of a series: 10 for the first 90 s of each minute's
        # first half, and so on; what matters is the sums.
        for second in range(2 * 3600):
            store.record("gpu/power", "W", float(second % 60), start + second)
        store.close()
        minutes = self.rows("minutes")
        self.assertEqual(len(minutes), 120)
        self.assertTrue(all(row[3:] == (0.0, 29.5, 59.0, 60) for row in minutes))
        hours = self.rows("hours")
        self.assertEqual(len(hours), 2)
        self.assertTrue(all(row[3:] == (0.0, 29.5, 59.0, 3600) for row in hours))

    def test_a_stretch_is_read_from_the_tier_that_still_keeps_it(self):
        start = NOW - 3 * 3600
        store = self.store()
        for second in range(0, 3 * 3600, 10):
            store.record("cpu/usage", "%", 50.0, start + second)
        store.close()
        # A day and a half later, the seconds are gone and the minutes stay.
        self.clock.now = NOW + 36 * 3600
        later = HistoryStore(self.folder, clock=self.clock)
        later.close()
        read = later.read("cpu/usage", "%", start, NOW, 180)
        self.assertEqual(read.step, 60)
        self.assertEqual(len(read.buckets), 180)

    def test_old_points_go(self):
        store = self.store()
        store.record("cpu/usage", "%", 50.0, NOW - 10)
        store.close()
        self.clock.now = NOW + 400 * 24 * 3600
        HistoryStore(self.folder, clock=self.clock).close()
        for tier in history_store.FILE_TIERS:
            with self.subTest(tier=tier.table):
                self.assertEqual(self.rows(tier.table), [])


class TestAClockThatIsSet(StoreTest):
    """A wall clock set ahead deleted the history, and once set back the
    tiers were never rolled up again: their mark stayed where the clock had
    been (reproduced by the review of 16 December 2026)."""

    def test_the_tiers_are_rolled_up_again_once_the_clock_is_set_back(self):
        store = self.store()
        for second in range(1200):
            store.record("cpu/usage", "%", 50.0, NOW - 1200 + second)
        store.close()
        # A session with the clock two years ahead.
        self.clock.now = NOW + 2 * 365 * 86400
        ahead = self.store()
        ahead.record("cpu/usage", "%", 60.0, self.clock.now - 5)
        ahead.close()
        # Set right: what comes is rolled up into minutes again.
        self.clock.now = NOW + 3600
        right = self.store()
        for second in range(1200):
            right.record("cpu/usage", "%", 70.0, NOW + 2400 + second)
        right.close()
        minutes = [row for row in self.rows("minutes") if NOW + 2400 <= row[2] < NOW + 3600]
        self.assertEqual(len(minutes), 20)
        self.assertTrue(all(row[4] == 70.0 and row[6] == 60 for row in minutes))

    def samples(self, store: HistoryStore, start: float, seconds: int, value: float) -> None:
        """One a second from `start`, with the clock there and a batch every
        five minutes, as the program has them."""
        for second in range(seconds):
            self.clock.now = start + second
            store.record("cpu/usage", "%", value, self.clock.now)
            if second % 300 == 299:
                self.assertTrue(store.flush_now())

    def counted(self, table: str) -> int:
        return sum(row[6] for row in self.rows(table))

    def test_a_mean_is_never_worked_out_with_what_waits(self):
        """Set back into a minute from another session: what came late for
        it was taken away from the file, which didn't have it yet, and its
        mean read 10 instead of 20."""
        first = HistoryStore(self.folder, clock=self.clock)
        self.samples(first, NOW - 3600, 10, 20.0)
        first.close()
        store = self.store()
        self.samples(store, NOW, 900, 50.0)
        self.samples(store, NOW - 3600 + 30, 20, 30.0)
        for name in ("waiting", "written"):
            with self.subTest(minute=name):
                read = store.read("cpu/usage", "%", NOW - 3660, NOW - 3540, 120)
                self.assertEqual({b.mean for b in read.buckets if b.at < NOW - 3600 + 30}, {20.0})
                self.assertEqual({b.mean for b in read.buckets if b.at >= NOW - 3600 + 30}, {30.0})
                self.assertEqual(sum(b.n for b in read.buckets), 30)
            self.assertTrue(store.flush_now())

    def test_what_waits_is_written_when_memory_starts_over(self):
        """The clock set as far as memory reaches, back or ahead (a night
        asleep, too), empties it: the last batch went with it."""
        for name, jump in (("back", -2 * 86400), ("ahead", 8 * 3600),
                           ("ahead, almost all of it", 6 * 3600 - 60)):
            with self.subTest(clock=name):
                self.folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-jump-"))
                store = self.store()
                self.samples(store, NOW, 1400, 50.0)
                self.samples(store, NOW + 1400 + jump, 600, 60.0)
                if jump > 0:
                    # Still to be written, it is seen where it was.
                    read = store.read("cpu/usage", "%", NOW, self.clock.now + 1, 2000)
                    self.assertEqual(sum(b.n for b in read.buckets), 2000)
                store.close()
                self.assertEqual(self.counted("minutes"), 2000)

    def test_closing_writes_what_is_ahead(self):
        store = self.store()
        self.samples(store, NOW, 440, 50.0)
        self.samples(store, NOW - 7200, 600, 60.0)
        store.close()
        self.assertEqual(self.counted("minutes"), 1040)

    def test_an_hour_already_summarised_takes_what_comes_late(self):
        """Its minutes had it and it didn't: a week later the minutes go,
        and with them all that was measured after the clock was set back."""
        hour = NOW // 3600 * 3600
        first = HistoryStore(self.folder, clock=self.clock)
        self.samples(first, hour, 2 * 3600, 50.0)
        first.close()
        self.assertEqual(self.counted("hours"), 3600)
        # The next session begins back in that hour, and goes on in it.
        self.clock.now = hour + 600
        store = self.store()
        self.samples(store, hour + 600, 1800, 90.0)
        store.close()
        [row] = [row for row in self.rows("hours") if row[2] == hour]
        self.assertEqual((row[6], row[5]), (5400, 90.0))
        self.assertAlmostEqual(row[4], (3600 * 50 + 1800 * 90) / 5400)
        # And once: what is summarised later takes each minute as it is.
        self.clock.now = hour + 4 * 3600
        self.store().close()
        self.assertEqual(self.counted("hours"), self.counted("minutes"))
        self.assertEqual(self.counted("minutes"), 9000)

    def test_a_clock_set_ahead_while_it_runs_deletes_nothing(self):
        boot = [1000.0]
        store = HistoryStore(self.folder, clock=self.clock, boot_clock=lambda: boot[0])
        self.addCleanup(store.close)
        for second in range(600):
            store.record("cpu/usage", "%", 50.0, NOW - 600 + second)
        self.assertTrue(store.flush_now())
        # Ten minutes go by, and the clock is set two years ahead.
        boot[0] += 600
        self.clock.now = NOW + 600 + 2 * 365 * 86400
        self.assertTrue(store.flush_now())
        self.assertEqual(len(self.rows("minutes")), 10)

    def test_time_that_passes_is_not_a_clock_set(self):
        boot = [1000.0]
        store = HistoryStore(self.folder, clock=self.clock, boot_clock=lambda: boot[0])
        self.addCleanup(store.close)
        store.record("cpu/usage", "%", 50.0, NOW - 120)
        self.assertTrue(store.flush_now())
        self.assertEqual(len(self.rows("minutes")), 1)
        # Eight days of a machine that runs, suspended or not: the minutes
        # go, as always.
        boot[0] += 8 * 86400
        self.clock.now = NOW + 8 * 86400
        self.assertTrue(store.flush_now())
        self.assertEqual(self.rows("minutes"), [])


class TestHowLongItKeeps(StoreTest):
    """Decided by the author on 13 December: 6 hours of seconds and 7 days
    of minutes (176 MB for 29 series came down to 51), the hours a year;
    each of the three can be changed in Settings."""

    def test_the_decided_spans(self):
        self.assertEqual([(t.table, t.keep) for t in history_store.TIERS],
                         [("seconds", 6 * 3600), ("minutes", 7 * 24 * 3600),
                          ("hours", 365 * 24 * 3600)])

    def test_a_shorter_span_lets_the_older_points_go(self):
        store = self.store()
        for back in (2 * 3600, 30 * 60):
            store.record("cpu/usage", "%", 50.0, NOW - back)
        # The seconds in memory, at once.
        store.set_keeps({"seconds": 3600})
        self.assertEqual([row[2] for row in self.seconds(store)], [int(NOW - 30 * 60)])

    def test_a_span_of_nothing_keeps_nothing(self):
        store = self.store()
        store.set_keeps({"hours": 0})
        store.record("cpu/usage", "%", 50.0, NOW - 2 * 3600)
        store.close()
        self.assertEqual(self.rows("hours"), [])
        self.assertTrue(self.rows("minutes"))

    def test_a_long_stretch_is_read_from_a_tier_that_still_keeps_it(self):
        store = self.store()
        store.set_keeps({"seconds": 3600})
        # Two hours back: past the seconds kept, read from the minutes.
        self.assertEqual(store.read("cpu/usage", "%", NOW - 2 * 3600, NOW, 100).step, 60)

    def test_a_view_of_its_span_is_read_from_that_tier(self):
        # «7 días» asks a moment more than seven days back: still the
        # minutes, not the hours (a reviewer saw it read the hours).
        store = self.store()
        self.assertEqual(store.read("cpu/usage", "%", NOW - 7 * 86400 - 1, NOW, 100).step, 60)
        # With the hours set to keep nothing, the minutes still answer.
        store.set_keeps({"hours": 0})
        self.assertEqual(store.read("cpu/usage", "%", NOW - 30 * 86400, NOW, 100).step, 60)

    def test_a_tier_holding_less_than_its_span_is_filled_from_the_next(self):
        # Two hours of a series, then the seconds lengthened from 1 to 6
        # hours: the seconds hold one hour, the minutes the other, and a
        # view of 2 hours has both.
        store = self.store()
        store.set_keeps({"seconds": 3600})
        for back in range(2 * 3600, 0, -1):
            store.record("cpu/usage", "%", 50.0, NOW - back)
            if back % 1800 == 0:
                # A batch every half hour, as a window has them.
                self.clock.now = NOW - back
                self.assertTrue(store.flush_now())
        self.clock.now = NOW
        store.close()
        later = HistoryStore(self.folder, clock=self.clock)
        self.addCleanup(later.close)
        later.set_keeps({"seconds": 6 * 3600})
        read = later.read("cpu/usage", "%", NOW - 2 * 3600, NOW, 120)
        self.assertEqual(read.step, 60)
        self.assertLess(read.buckets[0].at, NOW - 3600 - 60)
        self.assertEqual(sum(b.n for b in read.buckets), 2 * 3600)


def traced(seen):
    """A `HistoryStore._connect` that tells `seen` each statement its
    connections run, and whether the store's `_lock` is held meanwhile."""
    connect = HistoryStore._connect

    def connected(store, read_only=False):
        connection = connect(store, read_only)
        connection.set_trace_callback(lambda sql: seen(sql, store._lock.locked()))
        return connection

    return connected


class TestTheWindowNeverWaitsForTheDisk(StoreTest):
    """`record` comes from the window's thread every sample, and waited for
    the lock a commit held: the commit that triggered SQLite's checkpoint
    did an fsync with it held, a stutter on a busy disk (the review of 16
    December 2026)."""

    def test_a_point_is_queued_while_a_commit_runs(self):
        store = self.store()
        with store._lock:
            recording = threading.Thread(target=store.record,
                                         args=("cpu/usage", "%", 1.0, NOW - 5))
            recording.start()
            recording.join(1.0)
            self.assertFalse(recording.is_alive())

    def test_the_checkpoint_runs_without_the_lock(self):
        statements = []
        with mock.patch.object(history_store, "CHECKPOINT_BYTES", 1), \
                mock.patch.object(HistoryStore, "_connect", autospec=True,
                                  side_effect=traced(lambda *seen: statements.append(seen))):
            store = self.store()
            store.record("cpu/usage", "%", 1.0, NOW - 5)
            self.assertTrue(store.flush_now())
            # The checkpoint comes after the answer: once the writer is done.
            store._stop.set()
            store._wake.set()
            store._thread.join(10.0)
            checkpoints = [locked for sql, locked in statements if "wal_checkpoint" in sql]
            self.assertTrue(checkpoints, statements)
            self.assertFalse(any(checkpoints))
            # Moved into the file, the WAL starts again from nothing (or is
            # gone, with the last connection closed).
            wal = self.folder / (FILE_NAME + "-wal")
            self.assertEqual(wal.stat().st_size if wal.exists() else 0, 0)


class TestHowOftenItWrites(StoreTest):
    """Decided on 13 December: every minute, and every ten on battery or
    with the file on spinning disks; on 14 December, every five minutes, as
    each batch rewrites a page per series (a 20-minute measure wrote 3.4
    times less). At every 5 s a window wrote 4.6 GB a day for 29 series."""

    def test_every_five_minutes_and_every_ten(self):
        self.assertEqual((history_store.FLUSH_S, history_store.SLOW_FLUSH_S), (300.0, 600.0))
        store = self.store()
        store._spinning = False
        self.assertEqual(store.flush_interval(), 300.0)
        store.set_on_battery(True)
        self.assertEqual(store.flush_interval(), 600.0)
        store.set_on_battery(False)
        store._spinning = True
        self.assertEqual(store.flush_interval(), 600.0)

    def test_a_charger_that_comes_and_goes_writes_nothing_more(self):
        """Each change woke the writer for a batch: a loose USB-C charger,
        or firmware flipping between «Discharging» and «Not charging», made
        one every few seconds, each rewriting a page per series."""
        store = self.store()
        store.record("cpu/usage", "%", 1.0, NOW - 120)
        flush = HistoryStore._flush
        with mock.patch.object(HistoryStore, "_flush", autospec=True,
                               side_effect=flush) as batches:
            for change in range(20):
                store.set_on_battery(change % 2 == 0)
                time.sleep(0.01)
            time.sleep(0.2)
            self.assertEqual(batches.call_count, 0)
        # What waits is still written, at its time.
        self.assertTrue(store.flush_now())
        self.assertEqual(len(self.rows("minutes")), 1)

    def test_which_disks_spin(self):
        from tests.arbol import arbol

        mounts = ("/dev/nvme0n1p2 / btrfs rw 0 0\n"
                  "/dev/sda1 /media/platos ext4 rw 0 0\n"
                  "tmpfs /tmp tmpfs rw 0 0\n")
        files = {"/proc/mounts": mounts, "/proc/self/mounts": mounts,
                 "/sys/block/nvme0n1/queue/rotational": "0\n",
                 "/sys/block/sda/queue/rotational": "1\n"}
        folders = ["/sys/block/nvme0n1/nvme0n1p2", "/sys/block/sda/sda1",
                   "/sys/class/block/nvme0n1p2", "/sys/class/block/sda1"]
        with arbol(files, folders):
            self.assertFalse(history_store.on_spinning_disks(pathlib.Path("/home/x/.local")))
            self.assertTrue(history_store.on_spinning_disks(pathlib.Path("/media/platos/d")))
            # What can't be told, as if it spun.
            self.assertTrue(history_store.on_spinning_disks(pathlib.Path("/tmp/x")))


class TestTheCap(StoreTest):
    """Past the cap, the oldest go: the minutes first, and the hours last
    (64 MB decided on 13 December, the order on 14 December; a small cap
    here). Cutting the hours first, a machine with many series went past the
    cap in its first week and never kept an hour. The seconds are in
    memory: the cap doesn't count them."""

    def _two_hours_of_ten_series(self):
        store = self.store()
        # Ten series, two hours each, a point a second: minutes and hours
        # rolled up.
        for series in range(10):
            for back in range(2 * 3600, 0, -1):
                store.record(f"cpu{series}/usage", "%", float(back % 97), NOW - back)
        store.flush_now()
        return store

    def test_the_oldest_minutes_go_first(self):
        store = self._two_hours_of_ten_series()
        hours = self.rows("hours")
        full = store.used_bytes()
        with mock.patch.object(history_store, "CAP_BYTES", int(full * 0.8)), \
                mock.patch.object(history_store, "CAP_PER_SERIES", 0):
            store.close()
        self.assertEqual(list(store.cut_by_cap), ["minutes"])
        # Closing rolls up what was left: more hours, none fewer.
        self.assertLessEqual({row[:3] for row in hours}, {row[:3] for row in self.rows("hours")})
        self.assertGreater(min(row[2] for row in self.rows("minutes")), NOW - 2 * 3600)

    def test_then_the_hours_last(self):
        store = self._two_hours_of_ten_series()
        with mock.patch.object(history_store, "CAP_BYTES", 1), \
                mock.patch.object(history_store, "CAP_PER_SERIES", 0):
            store.close()
        # Settings says what the cap cut, in the order it cut it.
        self.assertEqual(list(store.cut_by_cap), ["minutes", "hours"])
        self.assertEqual(self.rows("hours"), [])
        # Its quarters close in on now: the last minute or two of each.
        self.assertLessEqual(len(self.rows("minutes")), 20)


class TestTheCapGrowsWithTheSeries(StoreTest):
    """Decided by the author on 16 December: with 60 series the file was
    near the cap of 64 MiB, and past it the cap cut at every sweep. A MiB
    for each series the charts hand over, from 64 to 128 MiB."""

    def test_a_mib_each_between_64_and_128(self):
        store = self.store()
        mib = 1024 * 1024
        for series, cap in ((10, 64), (64, 64), (100, 100), (128, 128), (300, 128)):
            with self.subTest(series=series):
                for k in range(len(store._seconds), series):
                    store.record(f"s{k}/usage", "%", 1.0, NOW - 5)
                self.assertEqual(store.cap_bytes(), cap * mib)


class TestKeyedByTime(StoreTest):
    """Decided by the author on 16 December, after measuring it: keyed by
    series, each batch rewrote a page per series; by time, 38 MB a day for
    60 series where it was 161, reads of a week at 30 ms."""

    def keys(self, table: str) -> list[str]:
        with sqlite3.connect(self.folder / FILE_NAME) as connection:
            info = connection.execute(f"PRAGMA table_info({table})").fetchall()
        return [name for _cid, name, *_rest, pk in sorted(info, key=lambda row: row[-1]) if pk]

    def test_the_minutes_and_the_hours(self):
        self.store().close()
        for table in ("minutes", "hours"):
            with self.subTest(table=table):
                self.assertEqual(self.keys(table), ["t", "series"])

    def test_a_version_3_file_keeps_its_rows(self):
        store = self.store()
        for second in range(180):
            store.record("cpu/usage", "%", float(second % 60), NOW - 180 + second)
        store.close()
        before = self.rows("minutes")
        # The same rows as version 3 kept them, keyed by series.
        with sqlite3.connect(self.folder / FILE_NAME) as connection:
            for table in ("minutes", "hours"):
                connection.execute(f"ALTER TABLE {table} RENAME TO {table}_new")
                connection.execute(f"""CREATE TABLE {table} (series INTEGER NOT NULL,
                    t INTEGER NOT NULL, low REAL NOT NULL, mean REAL NOT NULL,
                    high REAL NOT NULL, n INTEGER NOT NULL,
                    PRIMARY KEY (series, t)) WITHOUT ROWID""")
                connection.execute(f"INSERT INTO {table} SELECT * FROM {table}_new")
                connection.execute(f"DROP TABLE {table}_new")
            connection.execute("PRAGMA user_version = 3")
        self.store().close()
        self.assertEqual(self.keys("minutes"), ["t", "series"])
        self.assertEqual(self.rows("minutes"), before)


class TestClearingIt(StoreTest):

    def test_everything_goes_and_it_keeps_writing(self):
        store = self.store()
        for second in range(600):
            store.record("cpu/usage", "%", 50.0, NOW - 600 + second)
        store.flush_now()
        self.assertTrue(self.rows("minutes"))
        store.clear()
        for tier in history_store.FILE_TIERS:
            self.assertEqual(self.rows(tier.table), [])
        # From memory too.
        self.assertEqual(self.seconds(store), [])
        self.assertEqual(store.read("cpu/usage", "%", NOW - 600, NOW, 60).buckets, [])
        store.record("cpu/usage", "%", 60.0, NOW)
        store.close()
        self.assertEqual([row[4] for row in self.rows("minutes")], [60.0])

    def test_only_its_own_tables(self):
        """silux.db will hold more than the history (the tests, the
        events): «Borrar» in Settings empties only the history's tables.
        It already did; this keeps it so."""
        store = self.store()
        store.close()
        with sqlite3.connect(self.folder / FILE_NAME) as connection:
            connection.execute("CREATE TABLE events (t INTEGER, what TEXT)")
            connection.execute("INSERT INTO events VALUES (1, 'kept')")
        store = self.store()
        store.record("cpu/usage", "%", 50.0, NOW - 5)
        store.flush_now()
        self.assertTrue(store.clear())
        store.close()
        self.assertEqual(self.rows("minutes"), [])
        with sqlite3.connect(self.folder / FILE_NAME) as connection:
            self.assertEqual(connection.execute("SELECT what FROM events").fetchall(), [("kept",)])

    def test_closed_it_leaves_no_wal_behind(self):
        """With the reader still open, the writer's connection wasn't the
        last one: SQLite left the WAL beside the file, also with the
        history turned off."""
        store = self.store()
        store.record("cpu/usage", "%", 50.0, NOW - 5)
        self.assertTrue(store.flush_now())
        store.used_bytes()
        store.close()
        self.assertFalse((self.folder / (FILE_NAME + "-wal")).exists())

    def test_the_series_names_go_too(self):
        """«Borrar» kept the series' names: what each chart was called,
        an interface's name among them, stayed in the file for good."""
        store = self.store()
        store.record("net:enp6s0/down", "B/s", 1e6, NOW - 120)
        self.assertTrue(store.flush_now())
        self.assertTrue(store.clear())
        with sqlite3.connect(self.folder / FILE_NAME) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM series").fetchone()[0], 0)
        # And it keeps writing, under a new name row.
        store.record("cpu/usage", "%", 50.0, NOW - 4)
        store.close()
        self.assertEqual([row[:2] for row in self.rows("minutes")], [("cpu/usage", "%")])

    def test_the_copy_from_before_a_migration_goes_too(self):
        """«Borrar» left `silux.db.v1.copia`, up to 64 MB of the same
        history, that nothing ever deleted."""
        store = self.store()
        copy = self.folder / f"{FILE_NAME}.v1.copia"
        copy.write_bytes(b"x" * 4096)
        unrelated = self.folder / "events.copia"
        unrelated.write_bytes(b"x")
        self.assertTrue(store.clear())
        self.assertFalse(copy.exists())
        self.assertTrue(unrelated.exists())

    def test_the_damaged_files_set_aside_go_too_and_nothing_else(self):
        """«Borrar» left `silux.db.roto`, the history a damaged file held.
        Only what Silux names, in its folder: never a file like it."""
        store = self.store()
        own = [f"{FILE_NAME}.roto", f"{FILE_NAME}.roto-wal", f"{FILE_NAME}.roto-shm",
               f"{FILE_NAME}.roto.2", f"{FILE_NAME}.roto.12-wal", f"{FILE_NAME}.v3.copia"]
        others = [f"{FILE_NAME}.roto.bak", f"{FILE_NAME}.roto.1", f"{FILE_NAME}.rotos",
                  f"mi-{FILE_NAME}.roto", f"{FILE_NAME}.vieja.copia", f"{FILE_NAME}.v3.copia.gz",
                  f"{FILE_NAME}.roto\n", "settings.json"]
        for name in own + others:
            (self.folder / name).write_bytes(b"x" * 1000)
        # A folder or a link by one of those names isn't Silux's either.
        (self.folder / f"{FILE_NAME}.roto.3").mkdir()
        (self.folder / f"{FILE_NAME}.roto.4").symlink_to(self.folder / "settings.json")
        below = self.folder / "aparte"
        below.mkdir()
        (below / f"{FILE_NAME}.roto").write_bytes(b"x")
        self.assertEqual(history_store.copies_bytes(self.folder), 1000 * len(own))
        self.assertTrue(store.clear())
        left = {path.name for path in self.folder.iterdir()}
        self.assertEqual(left & set(own), set())
        self.assertLessEqual({*others, f"{FILE_NAME}.roto.3", f"{FILE_NAME}.roto.4"}, left)
        self.assertTrue((below / f"{FILE_NAME}.roto").exists())
        self.assertEqual(history_store.copies_bytes(self.folder), 0)

    def test_the_names_are_those_it_gives(self):
        """What `_set_aside` writes is what `copies_in` finds, up to the
        second one."""
        for _time in range(2):
            store = self.store()
            store.close()
            for suffix in ("", "-wal", "-shm"):
                (self.folder / (FILE_NAME + suffix)).write_bytes(b"x")
            store._set_aside("test")
        self.assertEqual([path.name for path in history_store.copies_in(self.folder)],
                         sorted(FILE_NAME + end + suffix for end in (".roto", ".roto.2")
                                for suffix in ("", "-wal", "-shm")))

    def test_with_the_history_off_its_copies_alone_can_go(self):
        copy = self.folder / f"{FILE_NAME}.roto"
        copy.write_bytes(b"x" * 1000)
        self.assertEqual(history_store.used_in(self.folder), 0)
        self.assertTrue(history_store.clear_in(self.folder))
        self.assertFalse(copy.exists())
        self.assertIsNone(history_store.used_in(self.folder))
        self.assertFalse(history_store.clear_in(self.folder))

    def test_it_is_done_before_the_space_is_given_back(self):
        """VACUUM ran before answering, with the window waiting: past ten
        seconds «Borrar» said it failed although it hadn't."""
        slow = traced(lambda sql, _locked: time.sleep(1.5) if sql == "VACUUM" else None)
        with mock.patch.object(HistoryStore, "_connect", autospec=True, side_effect=slow):
            store = self.store()
            store.record("cpu/usage", "%", 50.0, NOW - 5)
            self.assertTrue(store.flush_now())
            self.assertTrue(store._ask("clear", timeout=1.0))
        self.assertEqual(self.rows("minutes"), [])

    def test_a_clear_that_failed_says_so(self):
        # The disk full in the middle of it: the window mustn't say it went.
        store = self.store()
        with mock.patch.object(HistoryStore, "_clear", side_effect=sqlite3.OperationalError("full")):
            self.assertFalse(store.clear())
        self.assertEqual(store.mode, "off")
        # And with no writer left, nothing waits for one.
        self.assertFalse(store.flush_now())

    def test_what_it_takes_is_said(self):
        store = self.store()
        empty = store.used_bytes()
        for series in range(30):
            for second in range(3600):
                store.record(f"cpu{series}/usage", "%", float(second % 100),
                             NOW - 3600 + second)
        store.flush_now()
        self.assertGreater(store.used_bytes(), empty)
        store.clear()
        self.assertLessEqual(store.used_bytes(), empty)

    def test_what_it_takes_is_of_one_moment(self):
        """After «Borrar» the writer gives the space back while Settings
        reads how much is used: with that between the pages and the free
        ones, a cleared file read as full, one time in many."""
        store = self.store()
        for series in range(30):
            store.record(f"cpu{series}/usage", "%", 5.0, NOW - 600)
            for minute in range(1, 200):
                store.record(f"cpu{series}/usage", "%", 5.0, NOW - 600 - minute * 60 + 0.5)
        empty = store.used_bytes()
        store.close()
        writer = sqlite3.connect(self.folder / FILE_NAME)
        self.addCleanup(writer.close)
        writer.execute("DELETE FROM minutes")
        writer.execute("DELETE FROM hours")
        writer.commit()
        reader = sqlite3.connect(f"file:{self.folder / FILE_NAME}?mode=ro", uri=True)
        self.addCleanup(reader.close)

        class Between:
            """The reader, with the writer's VACUUM just after the pages are
            counted."""
            in_transaction = False

            def execute(self, sql):
                found = reader.execute(sql).fetchall()
                if sql == "PRAGMA page_count":
                    writer.execute("VACUUM")
                return mock.Mock(fetchone=lambda: found[0])

            def rollback(self):
                reader.rollback()

        self.assertLessEqual(HistoryStore._used(Between()), empty)


class TestItNeverBreaksSilux(StoreTest):

    def test_a_damaged_file_is_set_aside(self):
        (self.folder / FILE_NAME).write_bytes(b"not a database, " * 100)
        store = self.store()
        self.assertEqual(store.mode, "write")
        self.assertEqual((self.folder / f"{FILE_NAME}.roto").read_bytes()[:16],
                         b"not a database, ")
        store.record("cpu/usage", "%", 1.0, NOW - 5)
        store.close()
        self.assertEqual(len(self.rows("minutes")), 1)

    def _damage(self, table: str) -> None:
        """Garbage over `table`'s root page, the rest of the file whole: the
        file still opens, and reading that table fails."""
        path = self.folder / FILE_NAME
        with sqlite3.connect(path) as connection:
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            page = connection.execute("PRAGMA page_size").fetchone()[0]
            root = connection.execute(
                "SELECT rootpage FROM sqlite_master WHERE name = ?", (table,)).fetchone()[0]
        with open(path, "r+b") as file:
            file.seek((root - 1) * page)
            file.write(b"\xa5" * page)

    def test_the_writer_marks_a_file_it_found_damaged(self):
        """Damaged under the writer, it stops, and leaves a mark for the
        next start to rescue it: a file whose header reads well opens as if
        nothing happened."""
        store = self.store()
        malformed = sqlite3.DatabaseError("database disk image is malformed")
        with mock.patch.object(HistoryStore, "_flush", side_effect=malformed):
            self.assertFalse(store.flush_now())
        self.assertEqual(store.mode, "off")
        self.assertTrue((self.folder / history_store.DAMAGED_MARK).exists())

    def test_a_full_disk_is_not_a_damaged_file(self):
        store = self.store()
        full = sqlite3.OperationalError("database or disk is full")
        with mock.patch.object(HistoryStore, "_flush", side_effect=full):
            self.assertFalse(store.flush_now())
        self.assertFalse((self.folder / history_store.DAMAGED_MARK).exists())

    def test_a_writer_that_fails_stops_the_queue(self):
        """Only DatabaseError was caught: anything else ended the writer's
        thread with the mode still «write», and `record` queued without
        end, some 2.5 million points a day."""
        store = self.store()
        store.record("cpu/usage", "%", 1.0, NOW - 5)
        with mock.patch.object(HistoryStore, "_flush", side_effect=MemoryError()):
            self.assertFalse(store.flush_now())
        self.assertEqual(store.mode, "off")
        store.record("cpu/usage", "%", 1.0, NOW - 4)
        self.assertEqual(self.seconds(store), [])

    def test_a_locked_file_is_not_a_damaged_one(self):
        """Any error at the start was taken for damage: a backup holding the
        file, or a network folder's I/O error, set the whole history aside,
        a new copy at each start."""
        store = self.store()
        store.record("cpu/usage", "%", 1.0, NOW - 5)
        store.close()
        for error in ("database is locked", "disk I/O error"):
            with self.subTest(error=error), mock.patch.object(
                    HistoryStore, "_version", side_effect=sqlite3.OperationalError(error)):
                failed = HistoryStore(self.folder, clock=self.clock)
                failed.close()
                self.assertEqual(failed.mode, "off")
        self.assertEqual([path.name for path in self.folder.iterdir()
                          if ".roto" in path.name], [])
        self.assertEqual(len(self.rows("minutes")), 1)

    def test_what_still_reads_is_rescued_before_setting_it_aside(self):
        """Decided on 14 December: before a damaged file is set aside, what
        can still be read of it is saved, table by table."""
        store = self.store()
        for second in range(120):
            store.record("cpu/usage", "%", float(second), NOW - 120 + second)
        store.close()
        before = self.rows("minutes")
        self.assertEqual(len(before), 2)
        self._damage("hours")
        (self.folder / history_store.DAMAGED_MARK).write_text("")
        rescued = self.store()
        self.assertEqual(rescued.mode, "write")
        self.assertTrue((self.folder / f"{FILE_NAME}.roto").exists())
        self.assertFalse((self.folder / history_store.DAMAGED_MARK).exists())
        rescued.close()
        self.assertEqual(self.rows("minutes"), before)
        with sqlite3.connect(self.folder / FILE_NAME) as connection:
            self.assertEqual(connection.execute("PRAGMA quick_check").fetchone()[0], "ok")
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0],
                             history_store.SCHEMA_VERSION)

    def test_a_rescue_never_gives_a_series_another_s_past(self):
        """With the series table damaged and the points whole, the points
        kept ids no series had, and a new series could take one of them: a
        curve in °C with the B/s of another."""
        store = self.store()
        for second in range(60):
            store.record("net:eth0/rx", "B/s", 5e6, NOW - 120 + second)
        store.close()
        self._damage("series")
        (self.folder / history_store.DAMAGED_MARK).write_text("")
        rescued = self.store()
        self.assertEqual(rescued.mode, "write")
        rescued.record("temp/cpu", "°C", 40.0, NOW - 5)
        self.assertTrue(rescued.flush_now())
        read = rescued.read("temp/cpu", "°C", NOW - 300, NOW, 300)
        self.assertEqual([bucket.mean for bucket in read.buckets], [40.0])

    def test_a_newer_file_is_only_read(self):
        store = self.store()
        store.record("cpu/usage", "%", 7.0, NOW - 5)
        store.close()
        with sqlite3.connect(self.folder / FILE_NAME) as connection:
            connection.execute(f"PRAGMA user_version = {history_store.SCHEMA_VERSION + 1}")
        newer = self.store()
        self.assertEqual(newer.mode, "read")
        newer.record("cpu/usage", "%", 8.0, NOW - 4)
        newer.close()
        self.assertEqual([row[4] for row in self.rows("minutes")], [7.0])
        self.assertEqual([b.mean for b in newer.read("cpu/usage", "%", NOW - 60, NOW, 60).buckets],
                         [7.0])

    def test_a_copy_is_made_before_migrating(self):
        store = self.store()
        store.record("cpu/usage", "%", 7.0, NOW - 5)
        store.close()
        version = history_store.SCHEMA_VERSION
        later = {**history_store.MIGRATIONS, version + 1: ["CREATE TABLE events (t INTEGER)"]}
        with mock.patch.object(history_store, "SCHEMA_VERSION", version + 1), \
                mock.patch.object(history_store, "MIGRATIONS", later):
            migrated = self.store()
            self.assertEqual(migrated.mode, "write")
            migrated.close()
        copy = self.folder / f"{FILE_NAME}.v{version}.copia"
        with sqlite3.connect(copy) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], version)
            self.assertEqual(connection.execute("SELECT count(*) FROM minutes").fetchone()[0], 1)
        with sqlite3.connect(self.folder / FILE_NAME) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], version + 1)
            connection.execute("SELECT count(*) FROM events").fetchone()

    def test_a_version_1_file_keeps_its_seconds_as_minutes(self):
        """The seconds of version 1, a row each, through version 2's minute
        rows, become version 3's minutes when they leave the file: none
        lost, and a copy of the file as it was."""
        path = self.folder / FILE_NAME
        with sqlite3.connect(path) as connection:
            for statement in history_store.MIGRATIONS[1]:
                connection.execute(statement)
            connection.execute("PRAGMA user_version = 1")
            connection.execute("INSERT INTO series (id, key, unit) VALUES (1, 'cpu/usage', '%')")
            connection.executemany(
                "INSERT INTO seconds VALUES (1, ?, ?, ?, ?, ?)",
                [(int(NOW) - 125, 1.5, 2.25, 3.0, 1), (int(NOW) - 124, 0.1, 0.2, 0.3, 2),
                 (int(NOW) - 5, 7.0, 7.0, 7.0, 1)])
        store = self.store()
        self.assertEqual(store.mode, "write")
        store.close()
        # Three seconds, two minutes: the weighted mean, and the lowest and
        # highest of each.
        [early, late] = self.rows("minutes")
        self.assertEqual(early[2], int(NOW) - 180)
        self.assertAlmostEqual(early[3], 0.1, places=6)
        self.assertAlmostEqual(early[4], (2.25 + 0.2 * 2) / 3, places=6)
        self.assertEqual(early[5:], (3.0, 3))
        self.assertEqual(late[2:], (int(NOW) - 60, 7.0, 7.0, 7.0, 1))
        with sqlite3.connect(self.folder / f"{FILE_NAME}.v1.copia") as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM seconds").fetchone()[0], 3)
        with sqlite3.connect(path) as connection:
            tables = {name for (name,) in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertNotIn("seconds", tables)

    def test_a_migration_that_fails_half_way_is_tried_again_whole(self):
        """A full disk in the middle of the step: nothing of it stays (the
        new table included), so the next start migrates as if it hadn't
        begun."""
        path = self.folder / FILE_NAME
        with sqlite3.connect(path) as connection:
            for statement in history_store.MIGRATIONS[1]:
                connection.execute(statement)
            connection.execute("PRAGMA user_version = 1")
            connection.execute("INSERT INTO series (id, key, unit) VALUES (1, 'cpu/usage', '%')")
            connection.execute("INSERT INTO seconds VALUES (1, ?, 7.0, 7.0, 7.0, 1)",
                               (int(NOW) - 5,))
        full = sqlite3.OperationalError("database or disk is full")
        with mock.patch.object(history_store, "_pack", side_effect=full):
            self.store().close()
        with sqlite3.connect(path) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 1)
        store = self.store()
        self.assertEqual(store.mode, "write")
        store.close()
        self.assertEqual([row[2:] for row in self.rows("minutes")],
                         [(int(NOW) - 60, 7.0, 7.0, 7.0, 1)])

    def test_a_second_silux_only_reads(self):
        first = self.store()
        second = self.store()
        self.assertEqual((first.mode, second.mode), ("write", "read"))

    def test_without_a_folder_it_is_off(self):
        blocked = self.folder / "a-file"
        blocked.write_text("")
        store = HistoryStore(blocked / "silux", clock=self.clock)
        self.assertEqual(store.mode, "off")
        store.record("cpu/usage", "%", 1.0)
        self.assertEqual(store.read("cpu/usage", "%", NOW - 60, NOW, 60).buckets, [])
        store.close()


class TestWhatTheChartsHandOver(unittest.TestCase):

    def test_each_kept_point_once(self):
        from silux.charts import ChartHistory, Series

        handed = []
        charts = ChartHistory(sink=lambda *point: handed.append(point))
        usage = Series("cpu/usage", "%")
        charts.add("home/cpu", usage, 12.0, at=1_000)
        # The same sample through CPU's chart: once.
        charts.add("cpu/usage", usage, 12.0, at=1_000)
        charts.add("home/cpu", usage, 140.0, at=2_000)    # not a percentage
        charts.add("home/cpu", usage, None, at=3_000)     # missing
        charts.record(Series("disk:sda/read", "B/s"), 4096.0, at=4_000)
        self.assertEqual(handed, [("cpu/usage", "%", 12.0, 1_000),
                                  ("disk:sda/read", "B/s", 4096.0, 4_000)])
        charts.set_sink(None)
        charts.add("home/cpu", usage, 13.0, at=5_000)
        self.assertEqual(len(handed), 2)


if __name__ == "__main__":
    unittest.main()
