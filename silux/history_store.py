"""The charts' history on disk: every series the charts draw, kept by age.

What the charts draw (`charts.ChartHistory`) lives a minute and a half in
memory. This keeps it in an SQLite file in the data folder
(`history.data_dir()`), so a chart can be looked at hours or days back:

- **Three tiers by age**, each for its span (`TIERS`). The seconds live in
  memory only, one number a second (`_Seconds`): never written, they go
  when Silux closes. The minutes and the hours go to the file, each point
  keeping the minimum, the mean and the maximum of its stretch, so a long
  view never loses a peak. On disk the seconds were most of what was
  written.
- **One thread writes**, in batches (`FLUSH_S`), with the database in WAL
  mode: each batch the minutes finished since the last one. A second Silux
  on the same file doesn't write (`fcntl.flock` on a lock file): it reads
  the file, without the other's seconds.
- **It never breaks Silux.** The schema has a version (`PRAGMA
  user_version`); before migrating, a copy of the file is made. A database
  newer than this Silux is opened only to read. One that is damaged is set
  aside (`silux.db.roto`) and a new one made, with what could still be read
  of the old one, table by table: losing the history is acceptable, Silux
  not starting isn't.
- **The file is `silux.db`**, the program's database (decided on 14
  December): the history's tables today, others later; «Borrar» empties
  only the history's.
- **A gap stays a gap**: nothing is filled in or interpolated. A stretch with
  no point has no row.
- **Nothing private**: a series is the charts' key ("cpu/usage",
  "disk:sda/read") and its base unit, never a serial number or an address:
  a network adapter named after its MAC goes by its USB port
  (`pages.network.series_name`).
  The file stays on this machine; the report doesn't carry it.
"""

from __future__ import annotations

import fcntl
import logging
import math
import os
import pathlib
import re
import sqlite3
import struct
import threading
import time
from array import array
from typing import Callable, Iterable, Iterator, NamedTuple, Optional

from .history import make_private

log = logging.getLogger(__name__)

FILE_NAME = "silux.db"
# Its name until 14 December, in the branch only: taken over if found.
OLD_FILE_NAME = "historial.db"
# Left by the writer when it finds the file damaged: the next start rescues
# what it can and sets the file aside. A file whose header still reads opens
# as if nothing happened, so without the mark it would be used again.
DAMAGED_MARK = FILE_NAME + ".dañada"
SCHEMA_VERSION = 4
# How often the writer takes what came: every five minutes (decided by the
# author on 14 December), and every ten on battery or with the file on
# spinning disks, charger or not. Each batch rewrites a page per series and
# tier: at 5 s a window wrote 4.6 GB a day for 29 series, and at 300 s it
# wrote 3.4 times less than at 60 (20 minutes measured on 14 December). A
# view reads what is still in memory too, so it isn't behind. A power cut
# loses at most a batch of minutes.
FLUSH_S = 300.0
SLOW_FLUSH_S = 600.0
# A minute is written once it ended this long ago: a sample's point comes
# a moment after its time.
LATE_S = 15.0
# How long a point can take to be in the file: the slowest batch, the minute
# it is in and a little more.
UNWRITTEN_S = SLOW_FLUSH_S + 120.0
# The seconds kept in memory never go below this, whatever their span: the
# minutes are made from them, a batch or two later.
SECONDS_AT_LEAST = 3600
FLOAT32_MAX = 3.4028234663852886e38
# How often the tiers are rolled up and the old points let go.
SWEEP_S = 600.0
# The WAL is moved into the file once it holds this much: SQLite's own
# threshold, 1000 pages of 4 KiB.
CHECKPOINT_BYTES = 1000 * 4096


class Tier(NamedTuple):
    """A table of points, each the summary of `step` seconds, kept `keep`
    seconds."""

    table: str
    step: int
    keep: int


# Decided by the author on 13 December 2026: 6 hours of seconds and 7 days
# of minutes, which took 29 series from 176 MB to 51; the hours, a year. Each
# can be changed in Settings (`HistoryStore.set_keeps`). The seconds are in
# memory (`_Seconds`); the others, tables of the file (`FILE_TIERS`).
TIERS = (
    Tier("seconds", 1, 6 * 3600),
    Tier("minutes", 60, 7 * 24 * 3600),
    Tier("hours", 3600, 365 * 24 * 3600),
)
SECONDS, MINUTES, HOURS = TIERS
FILE_TIERS = TIERS[1:]
# The most the file holds. Past it, a sweep lets the oldest go: the minutes
# first, and the hours last (cutting the hours first, a machine with many
# series passed the cap in its first week and never kept an hour). It grows
# with the series a machine keeps, which each take a little under a MiB
# full (7 days of minutes and a year of hours): a MiB each, from 64 to 128
# (`HistoryStore.cap_bytes`), so many series don't cut all the time.
CAP_BYTES = 64 * 1024 * 1024
CAP_PER_SERIES = 1024 * 1024
CAP_MOST = 128 * 1024 * 1024
# How far the wall clock may move against the time since boot before it
# counts as set by hand or by a sync: past it, nothing goes by age until
# the next start. A clock set two years ahead deleted the whole history.
CLOCK_JUMP_S = 600.0

# The units a series is kept in: the charts' base units. Sensors keep their
# clocks in MHz, as `Sensor` has them: stored in Hz like the rest.
TO_BASE = {"MHz": ("Hz", 1e6)}


class Bucket(NamedTuple):
    """A stretch of a series as read back: when it starts (seconds since the
    epoch), the minimum, mean and maximum of what it holds, how many samples
    that is (to weigh its mean), and how many seconds it covers: more than
    its neighbours when it was read from a coarser tier."""

    at: float
    low: float
    mean: float
    high: float
    n: int = 1
    span: float = 0


class Read(NamedTuple):
    """What `HistoryStore.read` gives: the stretches that have points, the
    step of the coarsest tier they came from, and how wide each is asked to
    be (`fixed_width`)."""

    buckets: list[Bucket]
    step: int
    width: int = 1


# How wide a stretch can be, in seconds. Each divides the day, those under a
# minute divide the minute and those under an hour the hour, so a tier's
# point always falls whole in one stretch.
WIDTHS = (1, 2, 3, 4, 5, 6, 10, 12, 15, 20, 30, 60, 2 * 60, 3 * 60, 4 * 60, 5 * 60, 6 * 60,
          10 * 60, 12 * 60, 15 * 60, 20 * 60, 30 * 60, 3600, 2 * 3600, 3 * 3600, 4 * 3600,
          6 * 3600, 8 * 3600, 12 * 3600, 24 * 3600)


def fixed_width(least: float, step: int) -> int:
    """How wide the stretches of a view are: the first of `WIDTHS` that is at
    least `least` seconds and holds whole points of a tier of `step`, and
    whole days past the last. They start at multiples of it since the epoch,
    so they stay put while the view slides."""
    # What a view asks is worked out from two clock readings: a hair over a
    # width is that width, or it would change from one refresh to the next.
    least *= 0.999
    day = WIDTHS[-1]
    return next((width for width in WIDTHS if width >= least and width % step == 0),
                math.ceil(least / day) * day)


# Between two samples there can be up to three intervals, and never less than
# this: a sample that took long isn't Silux closed.
QUIET_S = 5.0
# The slowest Silux samples (`settings.Preferences.interval_s`).
SLOWEST_INTERVAL_S = 10.0
# How many stretches to each side say how often it was sampled there.
BESIDE = 5


def silence_allowed(buckets: list[Bucket], place: int, interval_s: float) -> float:
    """The most seconds with nothing just before `buckets[place]` (after the
    last one, with their count) that are still two samples of a line: past
    it, there is no data. By how far apart the samples are on each side of
    that place, since the interval can be changed: what came at ten seconds
    is no gap beside what came at one. Where little has come after it, the
    interval in use says."""
    def usual(first: int, last: int) -> float:
        apart = sorted((after.at - before.at) / before.n for before, after in
                       zip(buckets[first:last], buckets[first + 1:last]))
        return apart[len(apart) // 2] if apart else 0.0

    spacing = max(usual(max(0, place - BESIDE - 1), place), usual(place, place + BESIDE + 1))
    if len(buckets) - place <= BESIDE // 2 + 1:
        spacing = max(spacing, interval_s)
    return max(QUIET_S, 3 * min(spacing, SLOWEST_INTERVAL_S))


def runs(buckets: list[Bucket], interval_s: float) -> list[list[Bucket]]:
    """The stretches in runs with no gap inside (`silence_allowed`): each run
    is a line."""
    found: list[list[Bucket]] = []
    for place, bucket in enumerate(buckets):
        if found:
            before = found[-1][-1]
            silence = bucket.at - before.at - before.span
            if silence <= QUIET_S or silence <= silence_allowed(buckets, place, interval_s):
                found[-1].append(bucket)
                continue
        found.append([bucket])
    return found


class _Seconds:
    """A series' seconds in memory, for `span` seconds: one number a second,
    the mean of what came in it (the seconds keep no band), in a ring of
    float32 that keeps 7 digits, more than a chart draws. A second with
    nothing is NaN. Four bytes a second and one of count: six hours, about
    130 KB a series."""

    __slots__ = ("span", "values", "counts", "first", "newest")

    def __init__(self, span: int) -> None:
        self.span = span
        self.values = array("f", [math.nan]) * span
        self.counts = bytearray(span)
        self.first: Optional[int] = None
        self.newest: Optional[int] = None

    def starts_over(self, second: int) -> bool:
        """Whether `second` is a whole span away from the newest, after a
        long sleep or with the clock set: nothing it holds stays beside it."""
        return self.newest is not None and abs(second - self.newest) >= self.span

    def leaving(self, second: int, since: int) -> Iterator[tuple[int, float, int]]:
        """What it holds from `since` that goes when `second` comes."""
        if self.newest is None:
            return iter(())
        until = self.newest + 1 if self.starts_over(second) else second - self.span + 1
        return self.items(since, until)

    def add(self, second: int, value: float) -> None:
        """`value` for `second`. One before the first comes only with a clock
        set back: it is kept too."""
        if self.starts_over(second):
            self.values = array("f", [math.nan]) * self.span
            self.counts = bytearray(self.span)
            self.newest = None
        if self.newest is None:
            self.first = self.newest = second
        elif second > self.newest:
            # The seconds between are a gap: what the ring held there is
            # older than the span.
            for gap in range(self.newest + 1, second + 1):
                self.values[gap % self.span] = math.nan
                self.counts[gap % self.span] = 0
            self.newest = second
        elif second < self.first:
            self.first = second
        index = second % self.span
        n = self.counts[index]
        if n == 0:
            self.values[index] = value
            self.counts[index] = 1
        else:
            self.values[index] += (value - self.values[index]) / (n + 1)
            self.counts[index] = min(n + 1, 255)

    def oldest(self) -> Optional[int]:
        """The first second it still holds, or None."""
        if self.newest is None:
            return None
        return max(self.first, self.newest - self.span + 1)

    def items(self, since: float, until: float) -> Iterator[tuple[int, float, int]]:
        """(second, value, count) of each second with a point, from `since`
        to `until`."""
        oldest = self.oldest()
        if oldest is None:
            return
        for second in range(max(math.ceil(since), oldest), min(math.ceil(until), self.newest + 1)):
            n = self.counts[second % self.span]
            if n:
                yield second, self.values[second % self.span], n

    def resized(self, span: int) -> "_Seconds":
        """The same seconds in a ring of `span`, the newest kept."""
        other = _Seconds(span)
        oldest = self.oldest()
        if oldest is None:
            return other
        since = max(oldest, self.newest - span + 1)
        for second, value, n in self.items(since, self.newest + 1):
            other.values[second % span] = value
            other.counts[second % span] = n
        other.first, other.newest = since, self.newest
        return other


def _summaries(points: Iterable[tuple], step: int) -> list[tuple[int, float, float, float, int]]:
    """The points, (time, low, mean, high, n) each, by stretches of `step`
    seconds: the same of each stretch that has any, its mean weighed by each
    point's count."""
    stretches: dict[int, list[float]] = {}
    for t, low, mean, high, n in points:
        _join(stretches, t // step * step, low, mean, high, n)
    return [(t, low, total / n, high, n) for t, (low, total, high, n)
            in sorted(stretches.items())]


def _minute_summaries(seconds: Iterable[tuple[int, float, int]]
                      ) -> list[tuple[int, float, float, float, int]]:
    """The minutes of some seconds, (second, value, count) each."""
    return _summaries(((second, value, value, value, n) for second, value, n in seconds), 60)


# Version 2 kept the seconds in the file, a row per series and minute: its
# 60 seconds in a blob, each the low, mean and high in float32 and how many
# samples in a byte. Only its migration from version 1 still writes it.
_SLOT = struct.Struct("<fffB")
SLOTS = 60
_NO_SECOND = (0.0, 0.0, 0.0, 0)


def _unpack(data: bytes) -> list[tuple[float, float, float, int]]:
    """A minute's blob as its 60 seconds, (low, mean, high, n) each."""
    if len(data) != _SLOT.size * SLOTS:
        raise sqlite3.DatabaseError(f"a minute of {len(data)} bytes")
    return list(_SLOT.iter_unpack(data))


def _pack(seconds: list[tuple[float, float, float, int]]) -> bytes:
    return b"".join(_SLOT.pack(*second) for second in seconds)


def _pack_seconds(connection: sqlite3.Connection) -> None:
    """Version 2: the seconds of version 1, a row each, packed into a row per
    series and minute. Nothing is lost but the digits past float32's."""
    connection.execute("""CREATE TABLE seconds_by_minute (
        series INTEGER NOT NULL,
        t INTEGER NOT NULL,
        data BLOB NOT NULL,
        PRIMARY KEY (series, t)) WITHOUT ROWID""")
    packed: list[tuple[int, int, bytes]] = []
    current: Optional[tuple[int, int]] = None
    seconds: list[tuple[float, float, float, int]] = []
    for series, t, low, mean, high, n in connection.execute(
            "SELECT series, t, low, mean, high, n FROM seconds ORDER BY series, t"):
        minute = t - t % SLOTS
        if (series, minute) != current:
            if current is not None:
                packed.append((*current, _pack(seconds)))
            current, seconds = (series, minute), [_NO_SECOND] * SLOTS
        seconds[t - minute] = (low, mean, high, min(n, 255))
    if current is not None:
        packed.append((*current, _pack(seconds)))
    connection.executemany("INSERT INTO seconds_by_minute VALUES (?, ?, ?)", packed)
    connection.execute("DROP TABLE seconds")
    connection.execute("ALTER TABLE seconds_by_minute RENAME TO seconds")


def _seconds_out_of_the_file(connection: sqlite3.Connection) -> None:
    """Version 3: the seconds leave the file. Each close rolled them up into
    minutes; what a crash left without its minute is rolled up first."""
    row = connection.execute("SELECT until FROM rolled WHERE tier = 'minutes'").fetchone()
    rows = []
    for series, t, data in connection.execute("SELECT series, t, data FROM seconds WHERE t >= ?",
                                              (row[0] if row else 0,)):
        kept = [second for second in _unpack(data) if second[3]]
        if kept:
            n = sum(second[3] for second in kept)
            rows.append((series, t, min(second[0] for second in kept),
                         sum(second[1] * second[3] for second in kept) / n,
                         max(second[2] for second in kept), n))
    connection.executemany(_merge_sql(MINUTES.table), rows)
    connection.execute("DROP TABLE seconds")
    connection.execute("DELETE FROM rolled WHERE tier = 'minutes'")


def _apply(connection: sqlite3.Connection, step: int) -> None:
    """A version's steps, SQL or a function for what SQL can't do, and its
    number, in one transaction: begun by hand, because sqlite3 commits a
    CREATE at once otherwise, and a step that failed half way (a full disk)
    would leave its new table behind for the next start to trip on."""
    with connection:
        connection.execute("BEGIN")
        for statement in MIGRATIONS[step]:
            if callable(statement):
                statement(connection)
            else:
                connection.execute(statement)
        connection.execute(f"PRAGMA user_version = {step}")


_SCHEMA_V1 = [
    """CREATE TABLE series (
        id INTEGER PRIMARY KEY,
        key TEXT NOT NULL,
        unit TEXT NOT NULL,
        UNIQUE (key, unit))""",
    *(f"""CREATE TABLE {tier.table} (
        series INTEGER NOT NULL,
        t INTEGER NOT NULL,
        low REAL NOT NULL,
        mean REAL NOT NULL,
        high REAL NOT NULL,
        n INTEGER NOT NULL,
        PRIMARY KEY (series, t)) WITHOUT ROWID""" for tier in TIERS),
    # How far each tier has been rolled up into the next.
    """CREATE TABLE rolled (tier TEXT PRIMARY KEY, until INTEGER NOT NULL)""",
]

def _keyed_by_time(connection: sqlite3.Connection) -> None:
    """Version 4: the minutes and the hours keyed by time first, `(t,
    series)`. Keyed by series, each batch rewrote a page per series to add
    its rows and another to let the oldest go; by time, the new rows go
    together at one end and the old leave together from the other. A read
    of one series goes through the others' rows of its stretch, which costs
    little: the views of the last hours are read from memory."""
    for tier in FILE_TIERS:
        connection.execute(f"""CREATE TABLE {tier.table}_by_time (
            series INTEGER NOT NULL,
            t INTEGER NOT NULL,
            low REAL NOT NULL,
            mean REAL NOT NULL,
            high REAL NOT NULL,
            n INTEGER NOT NULL,
            PRIMARY KEY (t, series)) WITHOUT ROWID""")
        connection.execute(f"INSERT INTO {tier.table}_by_time SELECT series, t, low, mean, "
                           f"high, n FROM {tier.table} ORDER BY t, series")
        connection.execute(f"DROP TABLE {tier.table}")
        connection.execute(f"ALTER TABLE {tier.table}_by_time RENAME TO {tier.table}")


# Each version's steps, from the one before. A version only ever adds to
# this: a database is taken through every step after its own.
MIGRATIONS: dict[int, list] = {1: _SCHEMA_V1, 2: [_pack_seconds], 3: [_seconds_out_of_the_file],
                               4: [_keyed_by_time]}


def _damaged(exc: sqlite3.Error) -> bool:
    """Whether SQLite says the file is damaged (SQLITE_CORRUPT, SQLITE_NOTADB),
    by its message: `sqlite_errorcode` is Python 3.11, and the floor is 3.10."""
    text = str(exc).lower()
    return "malformed" in text or "not a database" in text


def on_spinning_disks(folder: pathlib.Path) -> bool:
    """Whether the file in `folder` lives on spinning disks: any disk under
    its mount with `queue/rotational` at 1 (a btrfs over several, an LVM or a
    RAID count each disk). Where the disks can't be told (a network folder,
    tmpfs, a layer Silux doesn't follow), as if it did: writing less often
    is the side that can't hurt."""
    from . import disktest, sysroot

    place = disktest.where(folder)
    if place is None or not place.disks:
        return True
    for disk in place.disks:
        try:
            rotational = pathlib.Path(sysroot.path(f"/sys/block/{disk}/queue/rotational")
                                      ).read_text().strip()
        except OSError:
            return True
        if rotational != "0":
            return True
    return False


# The copies `_migrate` and `_set_aside` leave beside the file, by the exact
# names they give them: nothing else in the folder is the history's.
_COPIES = re.compile(re.escape(FILE_NAME) + r"\.(?:v[1-9]\d*\.copia"
                     r"|roto(?:\.(?:[2-9]|[1-9]\d+))?(?:-wal|-shm)?)")


def copies_in(folder: pathlib.Path) -> list[pathlib.Path]:
    """The history's older copies in `folder`: from before a migration, and
    the damaged files set aside. Files of its own, never a link's target."""
    try:
        with os.scandir(folder) as entries:
            return sorted(pathlib.Path(entry.path) for entry in entries
                          if _COPIES.fullmatch(entry.name)
                          and entry.is_file(follow_symlinks=False))
    except OSError:
        return []


def copies_bytes(folder: pathlib.Path) -> int:
    total = 0
    for copy in copies_in(folder):
        try:
            total += copy.stat().st_size
        except OSError:
            pass
    return total


def _delete_copies(folder: pathlib.Path) -> None:
    for copy in copies_in(folder):
        try:
            copy.unlink()
        except OSError as exc:
            log.warning("history: %s stays (%s)", copy.name, exc)


def used_in(folder: pathlib.Path) -> Optional[int]:
    """What the history in `folder` takes, read only: what Settings says
    with the history off. None without a file, or one that can't be read;
    0 when only its copies are left."""
    path = pathlib.Path(folder) / FILE_NAME
    if not path.exists():
        return 0 if copies_in(folder) else None
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=1.0)
        try:
            return HistoryStore._used(connection)
        finally:
            connection.close()
    except sqlite3.Error:
        return None


def clear_in(folder: pathlib.Path) -> bool:
    """«Borrar» with the history off: the file opened for that alone and let
    go again. False when another Silux writes it, or it couldn't be done."""
    if not (pathlib.Path(folder) / FILE_NAME).exists():
        had = bool(copies_in(folder))
        _delete_copies(folder)
        return had and not copies_in(folder)
    store = HistoryStore(folder)
    try:
        return store.clear()
    finally:
        store.close()


def _merge_sql(table: str) -> str:
    """Adds a summary to a stretch, weighting each mean by its count."""
    return (f"INSERT INTO {table} (series, t, low, mean, high, n) VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT (series, t) DO UPDATE SET "
            "low = min(low, excluded.low), high = max(high, excluded.high), "
            "mean = (mean * n + excluded.mean * excluded.n) / (n + excluded.n), "
            "n = n + excluded.n")


def _join(stretches: dict[int, list[float]], b: int, low: float, mean: float, high: float,
          n: int) -> None:
    """Adds to stretch `b` what another source has of it: the lowest, the
    total for the weighted mean, the highest and the count."""
    slot = stretches.get(b)
    if slot is None:
        stretches[b] = [low, mean * n, high, n]
    else:
        slot[0] = min(slot[0], low)
        slot[1] += mean * n
        slot[2] = max(slot[2], high)
        slot[3] += n


def _without(point: tuple, also: list[tuple]) -> Optional[tuple]:
    """A point (low, mean, high, n) without what `also` has of it, points
    alike: what is left, or None. The mean and the count are exact. Its
    lowest and its highest are known to be there only when `also` doesn't
    reach them; otherwise all that is known of them is the mean."""
    low, mean, high, n = point
    if not also:
        return point
    left = n - sum(other[3] for other in also)
    if left <= 0:
        return None
    rest = (mean * n - sum(other[1] * other[3] for other in also)) / left
    rest = min(max(rest, low), high)
    return (low if low < min(other[0] for other in also) else rest, rest,
            high if high > max(other[2] for other in also) else rest, left)


class HistoryStore:
    """The history file of one data folder. `record` from any thread; `read`
    from the window's; `close` when the window goes."""

    def __init__(self, folder: pathlib.Path, clock: Callable[[], float] = time.time,
                 boot_clock: Optional[Callable[[], float]] = None) -> None:
        self.path = pathlib.Path(folder) / FILE_NAME
        self._clock = clock
        # The time since boot, suspensions included: what the wall clock is
        # checked against (`_jumped`). A clock given without it (a test's, a
        # measure's) moves with itself: it is never taken as set.
        if boot_clock is None:
            boot_clock = ((lambda: time.clock_gettime(time.CLOCK_BOOTTIME))
                          if clock is time.time else clock)
        self._boot_clock = boot_clock
        self._boot_offset = clock() - self._boot_clock()
        self._clock_jumped = False
        # Each series' seconds, by (key, unit): the seconds' tier, in memory
        # only. The minutes are in the file up to `_minutes_until` (seconds
        # since the epoch, a minute's start), and from there on still only
        # here: a read takes each side from its own, so nothing is counted
        # twice nor missed.
        self._seconds: dict[tuple[str, str], _Seconds] = {}
        self._minutes_until: Optional[int] = None
        # What the next batch adds apart from `_seconds`, as (second, value,
        # count): the points whose minute was already in the file when they
        # came (the clock was set back), and what a ring that started over
        # had not given yet.
        self._late: dict[tuple[str, str], list[tuple[int, float, int]]] = {}
        # `_lock` keeps a commit and a read apart; `_queue_lock`, only what
        # is in memory (`_seconds`, `_asked`), so `record` in the window's
        # thread never waits for a commit. Taken in that order when both are.
        self._lock = threading.Lock()
        self._queue_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock_file = None
        # Whether that lock is this one's. The mode doesn't say it: with the
        # writer stopped (a full disk) or a newer database, it still is.
        self.holds_lock = False
        self._reader: Optional[sqlite3.Connection] = None
        self._ids: dict[tuple[str, str], int] = {}
        # How long each tier keeps, by its table: the decided spans, or what
        # Settings asks.
        self._keeps = {tier.table: tier.keep for tier in TIERS}
        # The writer's wake-up, and what it is asked to do now: write what
        # waits, or clear the file. Each request is answered on its Event,
        # with True in its list when it went well.
        self._wake = threading.Event()
        self._asked: list[tuple[str, threading.Event, list]] = []
        # Where the cap cut each tier last (seconds since the epoch), for
        # Settings to say a tier holds less than asked.
        self.cut_by_cap: dict[str, float] = {}
        # Called from the writer's thread once a batch is written or the file
        # cleared: what it takes has changed (`MainWindow.keep_history`).
        self.on_written: Optional[Callable[[], None]] = None
        # What makes the writer wait ten minutes instead of one: the machine
        # on battery (the window says), or the file on spinning disks.
        self._on_battery = False
        self._spinning = False
        # "write", "read" (another Silux writes, or a newer database) or
        # "off" (it couldn't be opened at all).
        self.mode = "off"
        try:
            make_private(self.path.parent)
            self._take_over_the_old_file()
            self.mode = self._prepare()
        except (OSError, sqlite3.Error) as exc:
            log.warning("history: off (%s)", exc)
            self.mode = "off"
        if self.mode == "write":
            self._spinning = on_spinning_disks(self.path.parent)
            self._thread = threading.Thread(target=self._write_loop, name="silux-history",
                                            daemon=True)
            self._thread.start()

    def flush_interval(self) -> float:
        """How long the writer waits between batches now."""
        return SLOW_FLUSH_S if self._on_battery or self._spinning else FLUSH_S

    def set_on_battery(self, on_battery: bool) -> None:
        """The machine runs on its battery (the window, from each sample):
        a batch every ten minutes, from the next wait on. Never a batch of
        its own: a charger that comes and goes would make one every few
        seconds."""
        self._on_battery = on_battery

    # -- opening --------------------------------------------------------------

    def _take_over_the_old_file(self) -> None:
        """The branch's `historial.db`, with its WAL, becomes `silux.db` if
        there is none yet."""
        old = self.path.with_name(OLD_FILE_NAME)
        if old == self.path or not old.exists() or self.path.exists():
            return
        for suffix in ("", "-wal", "-shm"):
            source = old.with_name(OLD_FILE_NAME + suffix)
            if source.exists():
                os.replace(source, self.path.with_name(self.path.name + suffix))

    def _prepare(self) -> str:
        """Takes the lock, sets the file aside if it's damaged (rescuing what
        still reads), creates or migrates it, and says whether this Silux
        writes or only reads."""
        self._lock_file = open(self.path.with_name(FILE_NAME + ".lock"), "a+")
        try:
            fcntl.flock(self._lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            # Another Silux has it: it writes, this one reads.
            return "read" if self.path.exists() else "off"
        self.holds_lock = True
        mark = self.path.with_name(DAMAGED_MARK)
        if mark.exists():
            if self.path.exists():
                self._rescue_and_set_aside("marked damaged by its writer")
            mark.unlink(missing_ok=True)
        try:
            version = self._version()
        except sqlite3.DatabaseError as exc:
            # Only a damaged file is set aside: «database is locked» (a
            # backup holding it) or «disk I/O error» (a network folder) would
            # set the whole history aside, a new copy at each start.
            if not _damaged(exc):
                raise
            self._rescue_and_set_aside(exc)
            version = self._version()
        if version > SCHEMA_VERSION:
            # A newer Silux made it: read it as it is, never migrate it back.
            return "read"
        connection = self._connect()
        try:
            connection.execute("PRAGMA journal_mode = WAL")
        finally:
            connection.close()
        if version < SCHEMA_VERSION:
            self._migrate(version)
        return "write"

    def _connect(self, read_only: bool = False) -> sqlite3.Connection:
        if read_only:
            return sqlite3.connect(f"file:{self.path}?mode=ro", uri=True,
                                   check_same_thread=False, timeout=1.0)
        return sqlite3.connect(self.path, timeout=5.0)

    def _version(self) -> int:
        connection = self._connect()
        try:
            # Reading the schema reads the header: a file that isn't a
            # database fails here.
            connection.execute("SELECT count(*) FROM sqlite_master").fetchone()
            return connection.execute("PRAGMA user_version").fetchone()[0]
        finally:
            connection.close()

    def _rescue_and_set_aside(self, why) -> None:
        """Before a damaged file is set aside, what can still be read of it
        goes into a new one, table by table (decided by the author on 14
        December): a damaged table loses what it couldn't give, the rest
        nothing. Only the tables this version knows; rows go in as they are
        read, so a table damaged half way keeps its first half."""
        rescue = self.path.with_name(FILE_NAME + ".rescate")
        for suffix in ("", "-wal", "-shm", "-journal"):
            rescue.with_name(rescue.name + suffix).unlink(missing_ok=True)
        saved = 0
        try:
            old = sqlite3.connect(self.path, timeout=5.0)
            new = sqlite3.connect(rescue)
        except sqlite3.Error as exc:
            log.warning("history: nothing could be rescued (%s)", exc)
            old = new = None
        if old is not None and new is not None:
            try:
                for step in range(1, SCHEMA_VERSION + 1):
                    _apply(new, step)
                known = {name for (name,) in new.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'")}
                try:
                    tables = [name for (name,) in old.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'")]
                except sqlite3.DatabaseError as exc:
                    log.warning("history: its tables can't be listed (%s)", exc)
                    tables = []
                for table in tables:
                    if table not in known:
                        continue
                    saved += self._rescue_table(old, new, table)
                # Points whose series wasn't rescued go too: a new series
                # takes the next free id, and could take one of theirs, a
                # curve in °C with another's B/s.
                with new:
                    for tier in FILE_TIERS:
                        saved -= new.execute(f"DELETE FROM {tier.table} WHERE series NOT IN "
                                             "(SELECT id FROM series)").rowcount
            finally:
                old.close()
                new.close()
        self._set_aside(why)
        if saved:
            os.replace(rescue, self.path)
            log.warning("history: %d rows rescued", saved)
        for suffix in ("", "-wal", "-shm", "-journal"):
            rescue.with_name(rescue.name + suffix).unlink(missing_ok=True)

    @staticmethod
    def _rescue_table(old: sqlite3.Connection, new: sqlite3.Connection, table: str) -> int:
        """The rows of `table` that still read, into `new`; how many."""
        before = new.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        try:
            columns = len(old.execute(f"SELECT * FROM {table} LIMIT 0").description)
            marks = ", ".join("?" * columns)
            # Not `with new`: it would undo the rows read before a failure.
            new.executemany(f"INSERT OR IGNORE INTO {table} VALUES ({marks})",
                            old.execute(f"SELECT * FROM {table}"))
        except sqlite3.DatabaseError as exc:
            log.warning("history: %s rescued only in part (%s)", table, exc)
        new.commit()
        return new.execute(f"SELECT count(*) FROM {table}").fetchone()[0] - before

    def _set_aside(self, why) -> None:
        """Moves a damaged file out of the way, with its WAL, as
        `silux.db.roto` (numbered if one is already there)."""
        log.warning("history: damaged, set aside (%s)", why)
        target = self.path.with_name(FILE_NAME + ".roto")
        n = 1
        while target.exists():
            n += 1
            target = self.path.with_name(f"{FILE_NAME}.roto.{n}")
        os.replace(self.path, target)
        for suffix in ("-wal", "-shm"):
            extra = self.path.with_name(FILE_NAME + suffix)
            if extra.exists():
                os.replace(extra, target.with_name(target.name + suffix))

    def _migrate(self, version: int) -> None:
        """Takes the file from `version` to `SCHEMA_VERSION`, after copying
        it (`silux.db.vN.copia`) if it held anything."""
        connection = self._connect()
        try:
            if version > 0:
                copy = self.path.with_name(f"{FILE_NAME}.v{version}.copia")
                with sqlite3.connect(copy) as target:
                    connection.backup(target)
            for step in range(version + 1, SCHEMA_VERSION + 1):
                _apply(connection, step)
        finally:
            connection.close()

    # -- writing --------------------------------------------------------------

    def record(self, key: str, unit: str, value: float, at: Optional[float] = None) -> None:
        """A point of a series, `at` seconds since the epoch (now if None),
        into its seconds in memory; the writer makes the minutes from them.
        What isn't a finite number, or doesn't fit in float32 (the ring
        would keep it as infinite), isn't a point."""
        if self.mode != "write":
            return
        unit, factor = TO_BASE.get(unit, (unit, 1.0))
        value = float(value) * factor
        if not math.isfinite(value) or abs(value) > FLOAT32_MAX:
            return
        second = math.floor(self._clock() if at is None else at)
        with self._queue_lock:
            seconds = self._seconds.get((key, unit))
            if seconds is None:
                seconds = self._seconds[(key, unit)] = _Seconds(self._seconds_span())
            # A long sleep or a clock set can push out what waits to be written.
            if waiting := list(seconds.leaving(second, self._minutes_until or 0)):
                self._late.setdefault((key, unit), []).extend(waiting)
            seconds.add(second, value)
            if self._minutes_until is not None and second < self._minutes_until:
                self._late.setdefault((key, unit), []).append((second, value, 1))

    def _seconds_span(self) -> int:
        """How many seconds each series keeps in memory."""
        return max(self._keeps[SECONDS.table], SECONDS_AT_LEAST)

    def record_monotonic(self, key: str, unit: str, value: float, at_ns: int) -> None:
        """The same, with the charts' time (`time.monotonic_ns`): turned into
        the epoch's now, so a suspension in between doesn't shift it."""
        if self.mode != "write":
            return
        offset = self._clock() - time.monotonic()
        self.record(key, unit, value, at_ns / 1e9 + offset)

    def _write_loop(self) -> None:
        try:
            connection = self._connect()
            connection.execute("PRAGMA synchronous = NORMAL")
            # The checkpoint is done by hand, out of `_lock`
            # (`_checkpoint`): the automatic one runs inside a commit, and
            # its fsync kept the window waiting.
            connection.execute("PRAGMA wal_autocheckpoint = 0")
        except sqlite3.Error as exc:
            log.warning("history: the writer couldn't open it (%s)", exc)
            self.mode = "off"
            return
        last_sweep = 0.0
        try:
            while True:
                self._wake.wait(self.flush_interval())
                self._wake.clear()
                stopping = self._stop.is_set()
                with self._queue_lock:
                    asked, self._asked = self._asked, []
                now = self._clock()
                sweep = stopping or now - last_sweep >= SWEEP_S
                cleared = any(what == "clear" for what, _done, _ok in asked)
                wrote = False
                try:
                    if cleared:
                        self._clear(connection)
                    wrote = self._flush(connection, now, sweep, final=stopping)
                    for _what, _done, ok in asked:
                        ok.append(True)
                except sqlite3.DatabaseError as exc:
                    # Damaged under it (or the disk full): stop writing. The
                    # window goes on without history, and what was asked
                    # says it failed. Damaged, a mark for the next start to
                    # rescue and set it aside; a full disk isn't that.
                    log.warning("history: writing failed, stopped (%s)", exc)
                    if _damaged(exc):
                        self._mark_damaged()
                    self._stop_writing()
                    return
                except Exception:
                    # Anything else (a value float32 can't hold, no memory)
                    # would end the thread with the mode still «write», and
                    # `record` would queue without end.
                    log.exception("history: the writer failed, stopped")
                    self._stop_writing()
                    return
                finally:
                    for _what, done, _ok in asked:
                        done.set()
                # After answering: «Borrar» is done once the points are
                # gone, and giving the space back can take a while.
                self._checkpoint(connection, compact=cleared)
                # What the file takes has changed: Settings says it again,
                # if it is in sight. From this thread: the window's side has
                # to take it to its own.
                if (wrote or cleared) and self.on_written is not None:
                    self.on_written()
                if sweep:
                    last_sweep = now
                if stopping:
                    return
        finally:
            connection.close()

    def _stop_writing(self) -> None:
        """No more writing: `record` stops, and the seconds in memory go."""
        self.mode = "off"
        with self._lock, self._queue_lock:
            self._forget_memory()

    def _forget_memory(self) -> None:
        self._seconds.clear()
        self._late.clear()

    def _mark_damaged(self) -> None:
        try:
            self.path.with_name(DAMAGED_MARK).touch()
        except OSError as exc:
            log.warning("history: the damage couldn't be marked (%s)", exc)

    def _ask(self, what: str, timeout: float = 10.0) -> bool:
        """Has the writer do `what` now ("flush" or "clear") and waits for
        it; False if no writer runs here."""
        if self.mode != "write" or self._thread is None or not self._thread.is_alive():
            return False
        done, ok = threading.Event(), []
        with self._queue_lock:
            self._asked.append((what, done, ok))
        self._wake.set()
        return done.wait(timeout) and bool(ok)

    def flush_now(self) -> bool:
        """Writes what waits, now: what a measure or a test needs."""
        return self._ask("flush")

    def clear(self) -> bool:
        """Lets the whole history go, from the file and from memory, and
        gives the space back («Borrar» in Settings). False when this Silux
        only reads (another one writes)."""
        return self._ask("clear")

    def _clear(self, connection: sqlite3.Connection) -> None:
        with self._lock:
            with self._queue_lock:
                self._forget_memory()
                self._minutes_until = None
            with connection:
                for tier in FILE_TIERS:
                    connection.execute(f"DELETE FROM {tier.table}")
                connection.execute("DELETE FROM rolled")
                # The series' names too: what a chart was called is part of
                # what was kept.
                connection.execute("DELETE FROM series")
            self._ids.clear()
        # Its copies hold the same history (up to the cap each): «Borrar» is
        # all of it.
        _delete_copies(self.path.parent)

    def _checkpoint(self, connection: sqlite3.Connection, compact: bool = False) -> None:
        """Moves the WAL into the file once it holds `CHECKPOINT_BYTES`, as
        SQLite's own checkpoint would, but out of `_lock`: its fsync can
        take a while on a busy disk. `compact`: after «Borrar», the file and
        its WAL back to their size. A failure only waits for the next try."""
        try:
            if compact:
                # Outside a transaction, as VACUUM needs.
                connection.execute("VACUUM")
            elif self.path.with_name(FILE_NAME + "-wal").stat().st_size < CHECKPOINT_BYTES:
                return
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        except (OSError, sqlite3.Error) as exc:
            log.warning("history: checkpoint left for later (%s)", exc)

    def set_keeps(self, keeps: dict[str, int]) -> None:
        """How long each tier keeps, in seconds, by its table ("seconds",
        "minutes", "hours"); 0 keeps nothing. The next sweep lets go of what
        is older; the seconds in memory, at once."""
        for table, seconds in keeps.items():
            if table in self._keeps:
                self._keeps[table] = max(0, int(seconds))
        span = self._seconds_span()
        with self._queue_lock:
            for key, kept in self._seconds.items():
                if kept.span != span:
                    self._seconds[key] = kept.resized(span)

    def keeps(self) -> dict[str, int]:
        return dict(self._keeps)

    def _flush(self, connection: sqlite3.Connection, now: float, sweep: bool,
               final: bool = False) -> bool:
        """Writes the minutes finished since the last batch, made from the
        seconds in memory, and on a sweep rolls the minutes up into hours and
        lets the old points go. The last one (`final`) writes the minute
        under way too: nothing more comes from this Silux, and the next one
        adds its seconds to that same row; and what is ahead of now, from
        before the clock was set back. Whether it wrote anything."""
        until = math.floor(now - LATE_S) // 60 * 60
        with self._queue_lock:
            if final:
                newest = [kept.newest for kept in self._seconds.values()
                          if kept.newest is not None]
                until = (max([math.floor(now), *newest]) // 60 + 1) * 60
            since = self._minutes_until
            if since is None:
                oldest = [first for first in (kept.oldest() for kept in self._seconds.values())
                          if first is not None]
                since = min(oldest) // 60 * 60 if oldest else until
            rows = [(key, unit, summary) for (key, unit), kept in self._seconds.items()
                    for summary in _minute_summaries(kept.items(since, until))]
            late = {key: list(points) for key, points in self._late.items()}
        rows += [(key, unit, summary) for (key, unit), points in late.items()
                 for summary in _minute_summaries(points)]
        if not rows and not sweep:
            with self._lock:
                self._minutes_until = max(since, until)
            return False
        try:
            connection.executemany(_merge_sql(MINUTES.table), [
                (self._series_id(connection, key, unit), *summary) for key, unit, summary in rows])
            self._add_to_their_hours(connection, rows)
            if sweep:
                self._let_old_seconds_go(now)
                settled = now if final else now - 2 * self.flush_interval()
                self._roll_up(connection, min(settled, max(since, until)), now)
                if not self._jumped(now):
                    for tier in FILE_TIERS:
                        connection.execute(f"DELETE FROM {tier.table} WHERE t < ?",
                                           (int(now) - self._keeps[tier.table],))
                self._within_the_cap(connection, now)
            # Committed and its mark moved in one step: a read takes each
            # minute from the file or from memory, never from both nor from
            # neither.
            with self._lock:
                connection.commit()
                self._minutes_until = max(since, until)
                with self._queue_lock:
                    for key, points in late.items():
                        del self._late[key][:len(points)]
                        if not self._late[key]:
                            del self._late[key]
            return True
        except BaseException:
            connection.rollback()
            raise

    def _add_to_their_hours(self, connection: sqlite3.Connection, rows: list[tuple]) -> None:
        """What a batch adds to minutes whose hour was already summarised (the
        clock was set back) goes into that hour too: it isn't made again, and
        with its minutes gone it would be all that is left."""
        row = connection.execute("SELECT until FROM rolled WHERE tier = ?",
                                 (HOURS.table,)).fetchone()
        behind: dict[tuple[str, str], list[tuple]] = {}
        for key, unit, summary in rows:
            if row is not None and summary[0] < row[0]:
                behind.setdefault((key, unit), []).append(summary)
        connection.executemany(_merge_sql(HOURS.table), [
            (self._series_id(connection, key, unit), *hour)
            for (key, unit), minutes in behind.items() for hour in _summaries(minutes, HOURS.step)])

    def cap_bytes(self) -> int:
        """The most the file holds now: a MiB for each series the charts
        hand over (those in memory), between `CAP_BYTES` and `CAP_MOST`."""
        with self._queue_lock:
            series = len(self._seconds)
        return min(CAP_MOST, max(CAP_BYTES, series * CAP_PER_SERIES))

    def _let_old_seconds_go(self, now: float) -> None:
        """A series no chart hands points to any more (a disk unplugged)
        leaves memory once its last second is older than its span: its
        minutes are in the file by then."""
        with self._queue_lock:
            for key in [key for key, kept in self._seconds.items()
                        if kept.newest is not None and kept.newest < now - kept.span]:
                del self._seconds[key]

    @staticmethod
    def _used(connection: sqlite3.Connection) -> int:
        """The bytes the file's pages hold, without the free ones a delete
        left (the file itself only shrinks with VACUUM). Both counts of the
        same moment: with the writer's VACUUM between them, a file just
        cleared read as full."""
        own = not connection.in_transaction
        if own:
            connection.execute("BEGIN")
        try:
            pages = connection.execute("PRAGMA page_count").fetchone()[0]
            free = connection.execute("PRAGMA freelist_count").fetchone()[0]
            return (pages - free) * connection.execute("PRAGMA page_size").fetchone()[0]
        finally:
            if own:
                connection.rollback()

    def _within_the_cap(self, connection: sqlite3.Connection, now: float) -> None:
        """Past the cap (`cap_bytes`), the oldest points go, a quarter of
        what is left of a tier at a time: the minutes first, and the hours
        last."""
        cap = self.cap_bytes()
        for table in (MINUTES.table, HOURS.table):
            for _turn in range(16):
                if self._used(connection) <= cap:
                    return
                oldest = connection.execute(f"SELECT min(t) FROM {table}").fetchone()[0]
                newest = int(now)
                if oldest is None or oldest >= newest:
                    break
                cut = oldest + max(1, (newest - oldest) // 4)
                connection.execute(f"DELETE FROM {table} WHERE t < ?", (cut,))
                self.cut_by_cap[table] = float(cut)

    def _series_id(self, connection: sqlite3.Connection, key: str, unit: str) -> int:
        found = self._ids.get((key, unit))
        if found is None:
            connection.execute("INSERT OR IGNORE INTO series (key, unit) VALUES (?, ?)",
                               (key, unit))
            found = connection.execute("SELECT id FROM series WHERE key = ? AND unit = ?",
                                       (key, unit)).fetchone()[0]
            self._ids[(key, unit)] = found
        return found

    def _jumped(self, now: float) -> bool:
        """Whether the wall clock has been set since the file was opened,
        by its distance to the time since boot. Once it has, until the next
        start: a clock set ahead and back would delete twice."""
        if not self._clock_jumped and abs(
                now - self._boot_clock() - self._boot_offset) > CLOCK_JUMP_S:
            log.warning("history: the clock was set; nothing goes by age until the next start")
            self._clock_jumped = True
        return self._clock_jumped

    def _roll_up(self, connection: sqlite3.Connection, settled: float, now: float) -> None:
        """Summarises each finished hour of the minutes into the hours (the
        minutes come from memory, `_flush`). An hour is finished when it ends
        by `settled`, a batch behind now while minutes may still come."""
        for finer, coarser in ((MINUTES, HOURS),):
            row = connection.execute("SELECT until FROM rolled WHERE tier = ?",
                                     (coarser.table,)).fetchone()
            start = row[0] if row else 0
            until = int(settled) // coarser.step * coarser.step
            if start > now:
                # Rolled up past now: the clock was ahead then, or is behind
                # now. Left there, nothing would be rolled up again until
                # the clock got there. It goes back to just after the last
                # stretch rolled up before now, and what the coarser tier
                # has from there is made again from the finer one, which
                # still has it.
                newest = connection.execute(f"SELECT max(t) FROM {coarser.table} WHERE t <= ?",
                                            (now,)).fetchone()[0]
                start = 0 if newest is None else newest + coarser.step
                connection.execute(f"DELETE FROM {coarser.table} WHERE t >= ?", (start,))
                connection.execute("INSERT OR REPLACE INTO rolled (tier, until) VALUES (?, ?)",
                                   (coarser.table, start))
            if until <= start:
                continue
            step = coarser.step
            rows = connection.execute(
                f"SELECT series, t / {step} * {step}, min(low), sum(mean * n) / sum(n), "
                f"max(high), sum(n) FROM {finer.table} WHERE t >= ? AND t < ? "
                f"GROUP BY series, t / {step}", (start, until)).fetchall()
            connection.executemany(_merge_sql(coarser.table), rows)
            connection.execute("INSERT OR REPLACE INTO rolled (tier, until) VALUES (?, ?)",
                               (coarser.table, until))

    # -- reading --------------------------------------------------------------

    def read(self, key: str, unit: str, start: float, end: float, buckets: int) -> Read:
        """A series between `start` and `end` (seconds since the epoch), in
        about `buckets` stretches at most, from the finest tier that still
        keeps `start`; past what that tier has been rolled up to, from the
        finer ones; and the seconds in memory, up to the last one. Stretches
        with no point aren't there.

        The stretches are fixed to the clock (`fixed_width`): two reads a
        moment apart give the same ones, and only the last differs. The first
        is whole, so it can start a little before `start`."""
        unit, _factor = TO_BASE.get(unit, (unit, 1.0))
        age = self._clock() - start
        # The finest tier that keeps that far back, a little past its span:
        # a view of «7 días» asks a moment more than seven days. One set to
        # keep nothing isn't read.
        kept = [t for t in TIERS if self._keeps[t.table] > 0] or [TIERS[0]]
        tier = next((t for t in kept if age <= self._keeps[t.table] * 1.01 + 2 * FLUSH_S),
                    kept[-1])
        width = fixed_width((end - start) / max(1, buckets), tier.step)
        if self.mode == "off" or end <= start or buckets <= 0:
            return Read([], tier.step, width)
        start = math.floor(start / width) * width
        stretches: dict[int, list[float]] = {}
        try:
            connection = self._reading()
            # The file and memory under one lock with the writer's commit:
            # each minute is taken from one of them only.
            with self._lock:
                row = connection.execute("SELECT id FROM series WHERE key = ? AND unit = ?",
                                         (key, unit)).fetchone()
                mark = self._minutes_until
                before, meets = ([], None) if row is None else self._before(
                    connection, row[0], tier, start, end, width, (key, unit))
                found = before + ([] if row is None else self._rows(
                    connection, row[0], tier, start, end, width, mark))
                with self._queue_lock:
                    kept = self._seconds.get((key, unit))
                    # The seconds' tier reads every second in memory; the
                    # others, those whose minute isn't in the file yet; and
                    # both, what waits apart from them (`_late`).
                    since = start if tier is SECONDS or mark is None else max(start, mark)
                    memory = list(kept.items(since, end)) if kept else []
                    # A late second is in the ring as well, if it reaches it.
                    held = (range(kept.oldest(), kept.newest + 1) if kept and tier is SECONDS
                            else ())
                    memory += [point for point in self._late.get((key, unit), ())
                               if start <= point[0] < end and point[0] not in held]
        except sqlite3.Error as exc:
            log.warning("history: reading failed (%s)", exc)
            return Read([], tier.step, width)
        for b, low, mean, high, n in found:
            _join(stretches, b, low, mean, high, n)
        for second, value, n in memory:
            _join(stretches, second // width, value, value, value, n)
        # Filled from a coarser tier, a stretch covers that tier's step: with
        # the view's width, every one of them looked like a gap.
        step = self._coarser(tier).step if before else tier.step
        coarse = {row[0] for row in before}

        def covers(b: int) -> int:
            if b not in coarse:
                return width
            # Up to where the finer points begin, if that is inside it.
            ends = b * width + step if meets is None else min(b * width + step, meets)
            return max(width, ends - b * width)

        return Read([Bucket(b * width, low, total / n, high, n, covers(b))
                     for b, (low, total, high, n) in sorted(stretches.items())], step, width)

    def _coarser(self, tier: Tier) -> Optional[Tier]:
        """The next tier after `tier` that keeps anything."""
        index = TIERS.index(tier)
        return next((t for t in TIERS[index + 1:] if self._keeps[t.table] > 0), None)

    def _before(self, connection: sqlite3.Connection, series: int, tier: Tier, start: int,
                end: float, width: int,
                name: tuple[str, str]) -> tuple[list[tuple], Optional[int]]:
        """What the next tier that keeps anything has from `start` (the
        point it falls in included) to where `tier` begins for the series: a
        tier just lengthened in Settings, or cut by the cap, holds less than
        its span, and the coarser one has the rest. The seconds begin where
        memory does: before Silux last opened, a view of seconds shows
        minutes.

        `tier` can begin inside a coarse point: Silux closed and opened
        again within a minute, or the first minutes of an hour already let
        go. That point is in it too, only with what it has from before
        (`_without`), and with it where the first stretch of `tier` starts,
        which is where the point is seen to end."""
        coarser = self._coarser(tier)
        if coarser is None:
            return [], None
        also: list[tuple] = []
        waiting: list[tuple] = []
        if tier is SECONDS:
            with self._queue_lock:
                kept = self._seconds.get(name)
                oldest = kept.oldest() if kept else None
                if oldest is not None:
                    also = [(value, value, value, n) for _second, value, n
                            in kept.items(oldest, (oldest // coarser.step + 1) * coarser.step)]
                    # Of those, the ones the file doesn't have yet.
                    waiting = [(value, value, value, n)
                               for second, value, n in self._late.get(name, ())
                               if oldest <= second < (oldest // coarser.step + 1) * coarser.step]
        else:
            oldest = connection.execute(f"SELECT min(t) FROM {tier.table} WHERE series = ?",
                                        (series,)).fetchone()[0]
        until = end if oldest is None else min(end, oldest)
        if until <= start:
            return [], None
        step = coarser.step
        inside = oldest // step * step if oldest is not None and oldest < end else None
        found = connection.execute(
            f"SELECT t / ? AS b, min(low), sum(mean * n) / sum(n), "
            f"max(high), sum(n) FROM {coarser.table} WHERE series = ? AND t > ? "
            f"AND t < ? GROUP BY b",
            (width, series, start - step, until if inside is None else inside)).fetchall()
        if inside is None or inside == oldest:
            return found, None
        point = connection.execute(
            f"SELECT low, mean, high, n FROM {coarser.table} WHERE t = ? AND series = ?",
            (inside, series)).fetchone()
        mark = self._minutes_until
        if tier is not SECONDS:
            also = connection.execute(
                f"SELECT low, mean, high, n FROM {tier.table} WHERE series = ? AND t >= ? "
                f"AND t < ?", (series, inside, inside + step)).fetchall()
        elif coarser is MINUTES and (mark is None or inside >= mark):
            # This session's part of it isn't in the file yet.
            also = []
        elif point and waiting:
            [(_inside, *point)] = _summaries(((inside, *part) for part in (point, *waiting)), step)
        point = _without(point, also) if point else None
        if point is None:
            return found, None
        return found + [(inside // width, *point)], max(inside, oldest // width * width)

    @staticmethod
    def _rows(connection: sqlite3.Connection, series: int, tier: Tier, start: int,
              end: float, width: int, mark: Optional[int]) -> list[tuple]:
        """A series' rows in the file by stretch: from `tier` up to where it
        has been rolled up, and on from the minutes up to `mark`, where the
        minutes still in memory begin (`read` takes those). Without that, a
        long stretch read from the hours stopped short of now."""
        found: list[tuple] = []
        boundary = start
        for each in reversed(FILE_TIERS[:TIERS.index(tier)]):
            if each is MINUTES:
                until = end if mark is None else min(end, mark)
            else:
                row = connection.execute("SELECT until FROM rolled WHERE tier = ?",
                                         (each.table,)).fetchone()
                until = min(end, row[0]) if row else boundary
            if until <= boundary:
                continue
            found += connection.execute(
                f"SELECT t / ? AS b, min(low), sum(mean * n) / sum(n), "
                f"max(high), sum(n) FROM {each.table} WHERE series = ? AND t >= ? AND t < ? "
                f"GROUP BY b", (width, series, boundary, until)).fetchall()
            boundary = until
        return found

    def known_until(self) -> float:
        """Up to when what isn't here wasn't measured. This Silux knows it of
        now; one that only reads, of what the one that writes has had time to
        put in the file; and one whose file failed knows nothing."""
        if self.mode == "write":
            return self._clock()
        return self._clock() - UNWRITTEN_S if self.mode == "read" else -math.inf

    def _reading(self) -> sqlite3.Connection:
        if self._reader is None:
            self._reader = self._connect(read_only=True)
        return self._reader

    def used_bytes(self) -> int:
        """What the points take in the file, without the space a delete
        freed for the next ones; 0 when there is no file."""
        if self.mode == "off" or not self.path.exists():
            return 0
        try:
            return self._used(self._reading())
        except sqlite3.Error:
            return 0

    def oldest(self) -> dict[str, Optional[float]]:
        """How far back each tier reaches now, by its table: what Settings
        says it keeps, which the cap can make shorter than asked."""
        found: dict[str, Optional[float]] = {tier.table: None for tier in TIERS}
        if self.mode == "off" or not self.path.exists():
            return found
        with self._queue_lock:
            firsts = [first for first in (kept.oldest() for kept in self._seconds.values())
                      if first is not None]
        found[SECONDS.table] = float(min(firsts)) if firsts else None
        try:
            connection = self._reading()
            for tier in FILE_TIERS:
                found[tier.table] = connection.execute(
                    f"SELECT min(t) FROM {tier.table}").fetchone()[0]
        except sqlite3.Error:
            pass
        return found

    def size_bytes(self) -> int:
        """What the file takes on disk, with its WAL."""
        total = 0
        for suffix in ("", "-wal", "-shm"):
            try:
                total += self.path.with_name(FILE_NAME + suffix).stat().st_size
            except OSError:
                pass
        return total

    def close(self) -> None:
        """Writes what is left and lets the file go. The reader first: with
        it open the writer's connection isn't the last, and SQLite leaves the
        WAL behind instead of moving it into the file and removing it."""
        if self._reader is not None:
            self._reader.close()
            self._reader = None
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout=10.0)
            self._thread = None
        if self._lock_file is not None:
            self._lock_file.close()
            self._lock_file = None
            self.holds_lock = False
