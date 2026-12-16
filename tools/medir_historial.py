#!/usr/bin/env python3
"""What the charts' history costs (rule 7): how big its file grows, tier by
tier, what writing a batch costs, what reading a long stretch costs, and the
window's memory with the big view open.

    python3 tools/medir_historial.py                # the series of a real session
    python3 tools/medir_historial.py --series 60    # or as many as said
    python3 tools/medir_historial.py --memoria      # the window's memory, big view open

Without a screen and without touching whoever runs it: the file goes to a
temporary folder.

- **The series**: as many as a real session keeps on this machine, counted
  by opening the window without a screen for a few samples with a history
  (`--series N` to skip that).
- **Size**: the file at its steady state, written for real tier by tier
  (the spans of `history_store.FILE_TIERS`: 7 days of a point a minute and
  a year of a point an hour, for every series; the seconds live in memory),
  with what each tier weighs. From that, what the file grows by each day
  until it is full: a day of minutes and one of hours until the 7th, and
  one of hours until a year. Then it stays.
- **Writing**: a batch of the writer (the minutes of `FLUSH_S` seconds of
  every series), on that full file, and a sweep (rolling up and letting
  go), mean and worst.
- **Reading**: 4 hours in 450 stretches (a big view at 900 px; a second
  Silux has no seconds, so from the minutes), 7 days from the minutes and a
  year from the hours.
- **Memory** (`--memoria`): the window as the program runs it, sampling every
  second, over a full file with the series of a real session. Its memory
  (RSS) without the big view; with it open on the processor's usage; at
  «4 h»; dragged back and forth; zoomed with the wheel; and a while after
  closing it, with the most it reached (VmHWM). The view is driven with
  mouse and wheel events through its own window, as a compositor sends them.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import pathlib
import random
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import threading
import time

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from silux import history_store  # noqa: E402
from silux.history_store import FILE_NAME, FILE_TIERS, TIERS, HistoryStore  # noqa: E402

NOW = float(int(time.time()) // 3600 * 3600)
DAY = 24 * 3600
# The memory budget of rule 6 in AGENTS.md, as medir_consumo.py checks it:
# over it fails, past the warning it says so.
MEMORY_MB = 200
WARNING_MB = 180


def session_keys(samples: int = 6) -> list[tuple[str, str]]:
    """The series a real session hands to the history, with their units:
    the window, without a screen, with a history in a temporary folder."""
    with tempfile.TemporaryDirectory(prefix="silux-medir-historial-") as data:
        code = (
            "import json, os, sys, time; sys.path.insert(0, %r)\n"
            "from silux.ui import app as appmod\n"
            "from silux.collector import Collector\n"
            "from silux.history_store import HistoryStore\n"
            "from silux.history import data_dir\n"
            "app, window, _a = appmod.build_app([])\n"
            "store = HistoryStore(data_dir()); window.keep_history(store)\n"
            "window.show(); c = Collector(); c.interval_s = 1.0\n"
            "for i in range(%d):\n"
            "    window._on_sample(c.snapshot()); app.processEvents(); time.sleep(1.0)\n"
            "store.close()\n"
            "import sqlite3; db = sqlite3.connect(store.path)\n"
            "print(json.dumps(db.execute('SELECT key, unit FROM series ORDER BY id')"
            ".fetchall()), flush=True)\n"
            "os._exit(0)\n") % (str(RAIZ), samples)
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", XDG_DATA_HOME=data,
                   XDG_CONFIG_HOME=data)
        out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True,
                             text=True, cwd=RAIZ, timeout=300)
        if out.returncode != 0:
            raise SystemExit(f"counting the series failed:\n{out.stderr[-2000:]}")
        return [tuple(pair) for pair in json.loads(out.stdout.strip().splitlines()[-1])]


def add_series(path: pathlib.Path, keys: list[tuple[str, str]]) -> list[int]:
    """The series, by key and unit, into an empty file: their ids."""
    connection = sqlite3.connect(path)
    with connection:
        ids = [connection.execute("INSERT INTO series (key, unit) VALUES (?, ?)", pair).lastrowid
               for pair in keys]
    connection.close()
    return ids


def _file_bytes(connection: sqlite3.Connection, path: pathlib.Path) -> int:
    connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    return path.stat().st_size


def fill(path: pathlib.Path, ids: list[int], now: float) -> dict[str, dict]:
    """The steady state, written straight into the tables up to `now`, one
    tier at a time: every tier full for each of `ids`, with values that
    change as a real series does. What each tier holds, what the file grew
    by with it, and how long it keeps."""
    rng = random.Random(13)
    connection = sqlite3.connect(path)
    tiers = {}
    size = _file_bytes(connection, path)
    for tier in FILE_TIERS:
        first = int(now) - tier.keep
        rows = 0
        batch = []
        for s in ids:
            value = 50.0
            for t in range(first, int(now), tier.step):
                value = min(100.0, max(0.0, value + rng.uniform(-2, 2)))
                spread = 0.0 if tier.step == 1 else rng.uniform(0, 10)
                batch.append((s, t, value - spread, value, value + spread, tier.step))
                if len(batch) >= 50_000:
                    connection.executemany(
                        f"INSERT INTO {tier.table} VALUES (?, ?, ?, ?, ?, ?)", batch)
                    rows += len(batch)
                    batch.clear()
        connection.executemany(f"INSERT INTO {tier.table} VALUES (?, ?, ?, ?, ?, ?)", batch)
        rows += len(batch)
        connection.commit()
        grown = _file_bytes(connection, path)
        tiers[tier.table] = {"rows": rows, "bytes": grown - size, "keep_s": tier.keep}
        size = grown
    connection.execute("INSERT OR REPLACE INTO rolled VALUES (?, ?)",
                       (history_store.HOURS.table, int(now)))
    connection.commit()
    connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    connection.close()
    return tiers


def growth(tiers: dict[str, dict]) -> list[tuple[int, int, float]]:
    """What the file grows by each day until it is full, in bytes, as
    stretches of days that grow alike: (first day, last day, bytes a day).
    A tier that keeps K days fills over the first K, a K-th of itself a day;
    one that keeps a day or less (the seconds: 6 hours) fills on the first."""
    def days(tier: dict) -> int:
        return max(1, math.ceil(tier["keep_s"] / DAY))

    stretches, first = [], 1
    for last in sorted({days(t) for t in tiers.values() if t["keep_s"] > 0}):
        per_day = sum(t["bytes"] / days(t) for t in tiers.values()
                      if t["keep_s"] > 0 and days(t) >= last)
        stretches.append((first, last, per_day))
        first = last + 1
    return stretches


def _kept(keep_s: int) -> str:
    if keep_s <= DAY:
        return f"{keep_s / 3600:g} h"
    return f"{keep_s / DAY:g} days"


def _days(first: int, last: int) -> str:
    return f"day {first}" if first == last else f"days {first}-{last}"


def _bare_store(path: pathlib.Path, clock, mode: str) -> HistoryStore:
    """A store over `path` without its writer's thread or its lock file, so
    a batch, a sweep or a read is timed alone."""
    store = HistoryStore.__new__(HistoryStore)
    store.path, store._clock, store.mode, store._reader = path, clock, mode, None
    store._seconds, store._minutes_until, store._lock = {}, None, threading.Lock()
    store._queue_lock = threading.Lock()
    store._keeps = {tier.table: tier.keep for tier in TIERS}
    store._on_battery, store._spinning, store.cut_by_cap = False, False, {}
    # Its clock is the measure's, moved by hand: never taken as set.
    store._boot_clock, store._boot_offset, store._clock_jumped = clock, 0.0, False
    store._jumped = lambda _now: False
    store._ids = {}
    return store


def timed(action, times: int) -> tuple[float, float]:
    """Mean and worst, in ms."""
    found = []
    for _ in range(times):
        start = time.perf_counter()
        action()
        found.append((time.perf_counter() - start) * 1000)
    return statistics.mean(found), max(found)


def size_and_speed(series: int, counted: bool) -> dict:
    """The file at its steady state, a batch, a sweep and the reads."""
    print(f"series: {series}" + (" (a real session on this machine)" if counted else ""))
    with tempfile.TemporaryDirectory(prefix="silux-medir-historial-") as folder:
        clock = lambda: NOW  # noqa: E731
        store = HistoryStore(pathlib.Path(folder), clock=clock)
        store.close()
        path = pathlib.Path(folder) / FILE_NAME
        ids = add_series(path, [(f"series/{s}", "%") for s in range(series)])
        started = time.perf_counter()
        tiers = fill(path, ids, NOW)
        print(f"filled in {time.perf_counter() - started:.0f} s")
        size = path.stat().st_size
        print(f"steady state: {size / 1e6:.1f} MB")
        for name, tier in tiers.items():
            print(f"  {name}: {tier['rows']:,} rows, {tier['bytes'] / 1e6:.1f} MB "
                  f"({_kept(tier['keep_s'])})")
        stretches = growth(tiers)
        print("growing until full: " + "; ".join(
            f"{_days(first, last)}, {per_day / 1e6:.2f} MB a day"
            for first, last, per_day in stretches))

        writer = sqlite3.connect(path)
        writer.execute("PRAGMA journal_mode = WAL")
        writer.execute("PRAGMA synchronous = NORMAL")
        live = _bare_store(path, clock, "write")
        seconds = int(history_store.FLUSH_S)
        tick = [NOW]

        def batch() -> None:
            for s in range(series):
                for k in range(seconds):
                    live.record(f"series/{s}", "%", 42.0, tick[0] + k)
            tick[0] += seconds
            live._flush(writer, tick[0] + history_store.LATE_S, sweep=False)

        write_mean, write_worst = timed(batch, 60)
        print(f"a batch ({seconds} s of {series} series): {write_mean:.2f} ms mean, "
              f"{write_worst:.2f} ms worst")
        sweep_mean, sweep_worst = timed(lambda: live._flush(writer, tick[0] + 600, sweep=True), 5)
        print(f"a sweep (roll up, let go): {sweep_mean:.1f} ms mean, {sweep_worst:.1f} ms worst")
        writer.close()

        reader = _bare_store(path, clock, "read")
        reads = {}
        for name, span in (("4 h", 4 * 3600), ("7 days", 7 * DAY), ("a year", 364 * DAY)):
            mean, worst = timed(lambda: reader.read("series/0", "%", NOW - span, NOW, 450), 10)
            got = len(reader.read("series/0", "%", NOW - span, NOW, 450).buckets)
            reads[name] = (mean, worst)
            print(f"reading {name} in 450 stretches ({got} found): {mean:.1f} ms mean, "
                  f"{worst:.1f} ms worst")
        reader._reader.close()

    return {"series": series, "steady_mb": round(size / 1e6, 1),
            "tiers": {name: {"rows": t["rows"], "mb": round(t["bytes"] / 1e6, 2)}
                      for name, t in tiers.items()},
            "growth_mb_a_day": [{"days": _days(first, last), "mb": round(per_day / 1e6, 3)}
                                for first, last, per_day in stretches],
            "batch_ms": round(write_mean, 2), "batch_worst_ms": round(write_worst, 2),
            "sweep_ms": round(sweep_mean, 1), "sweep_worst_ms": round(sweep_worst, 1),
            "read_ms": {k: round(v[0], 1) for k, v in reads.items()}}


def memory(keys: list[tuple[str, str]], settle_s: float) -> dict:
    """The window's memory with the big view, over a full file of `keys`, in
    a process of its own."""
    with tempfile.TemporaryDirectory(prefix="silux-medir-historial-") as folder:
        data = pathlib.Path(folder) / "silux"
        HistoryStore(data).close()
        path = data / FILE_NAME
        fill(path, add_series(path, keys), time.time())
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", XDG_DATA_HOME=folder,
                   XDG_CONFIG_HOME=folder)
        out = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve()),
                              "--hijo-memoria", str(settle_s)],
                             env=env, capture_output=True, text=True, cwd=RAIZ, timeout=900)
    if out.returncode != 0:
        raise SystemExit(f"the memory measure failed:\n{out.stderr[-2000:]}")
    return json.loads(out.stdout.strip().splitlines()[-1])


def memory_child(settle_s: float) -> None:
    """Inside the measured process: the window as the program runs it, and
    the big view driven with the mouse and the wheel."""
    import gc

    from PySide6.QtCore import QPoint, QPointF, Qt, QTimer
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from silux.history import data_dir
    from silux.ui import app as appmod

    app, window, _args = appmod.build_app([])
    window.keep_history(HistoryStore(data_dir()))
    window.resize(1440, 900)
    window.show()
    window.start()
    window.select_section("CPU")

    def status(field: str) -> float:
        for line in open("/proc/self/status"):
            if line.startswith(field + ":"):
                return int(line.split()[1]) / 1024
        return 0.0

    stages: list[dict] = []
    highest = [0.0]

    def watch() -> None:
        highest[0] = max(highest[0], status("VmRSS"))

    watcher = QTimer()
    watcher.timeout.connect(watch)
    watcher.start(250)

    def stage(name: str) -> None:
        now = status("VmRSS")
        stages.append({"stage": name, "rss_mb": round(now, 1),
                       "highest_mb": round(max(highest[0], now), 1)})
        highest[0] = 0.0

    view = []

    def open_view() -> None:
        window.open_history(window.cpu_page.live.tile_usage.chart)
        view.append(window._history_view)

    def four_hours() -> None:
        next(b for b in view[0]._pills.buttons() if b.property("span") == 4 * 3600).click()

    def at(fraction: float) -> QPoint:
        plot = view[0].plot
        return plot.mapTo(view[0], QPoint(int(plot.width() * fraction), plot.height() // 2))

    def drag(back: bool) -> None:
        # A quarter of the width to the right goes back in time.
        handle = view[0].windowHandle()
        start, end = (at(0.4), at(0.65)) if back else (at(0.65), at(0.4))
        QTest.mousePress(handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
        QTest.mouseMove(handle, end)
        QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)

    def wheel(notches: int) -> None:
        plot = view[0].plot
        point = QPointF(plot.width() * 0.6, plot.height() / 2)
        event = QWheelEvent(point, plot.mapToGlobal(point), QPoint(), QPoint(0, 120 * notches),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                            Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(plot, event)

    def close_view() -> None:
        view.pop().close()

    def finish() -> None:
        print(json.dumps({"stages": stages, "peak_mb": round(status("VmHWM"), 1)}), flush=True)
        app.quit()

    # Seconds after the step before, and the step.
    steps = [(settle_s, lambda: stage("without the big view")), (0, open_view),
             (3, lambda: stage("open, live")), (0, four_hours),
             (3, lambda: stage("at 4 h"))]
    steps += [(0.5, lambda: drag(True))] * 8 + [(0.5, lambda: drag(False))] * 8
    steps += [(1, lambda: stage("dragged back and forth"))]
    steps += [(0.5, lambda: wheel(1))] * 6 + [(0.5, lambda: wheel(-1))] * 6
    steps += [(1, lambda: stage("zoomed with the wheel")), (0, close_view), (2, gc.collect),
              (8, lambda: stage("closed, 10 s later")), (30, lambda: stage("closed, 40 s later")),
              (0, finish)]

    def run(index: int = 0) -> None:
        if index < len(steps):
            delay, action = steps[index]
            QTimer.singleShot(int(delay * 1000), lambda: (action(), run(index + 1)))

    run()
    app.exec()
    window.sampler.stop()
    os._exit(0)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--series", type=int, help="as many series as this (else counted)")
    parser.add_argument("--memoria", action="store_true",
                        help="the window's memory with the big view, instead of size and speed")
    parser.add_argument("--asentar", type=float, default=20.0,
                        help="seconds of samples before opening the big view (20)")
    parser.add_argument("--json", help="keeps the figures")
    parser.add_argument("--hijo-memoria", type=float, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.hijo_memoria is not None:
        memory_child(args.hijo_memoria)
        return 0

    if not args.memoria:
        if args.series:
            figures = size_and_speed(args.series, counted=False)
        else:
            figures = size_and_speed(len(session_keys()), counted=True)
        failed = False
    else:
        keys = session_keys()
        figures = memory(keys, args.asentar)
        figures["series"] = len(keys)
        print(f"memory (RSS, MB), the window over a full file of {len(keys)} series:")
        for found in figures["stages"]:
            print(f"  {found['stage']}: {found['rss_mb']} (highest {found['highest_mb']})")
        failed = figures["peak_mb"] > MEMORY_MB
        print(f"the most it reached (VmHWM): {figures['peak_mb']} MB; the budget, {MEMORY_MB} MB, "
              f"a warning past {WARNING_MB}"
              + (": OVER" if failed else ": WARNING" if figures["peak_mb"] > WARNING_MB else ""))
    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(figures, indent=1))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
