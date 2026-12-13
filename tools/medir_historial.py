#!/usr/bin/env python3
"""What the charts' history costs (rule 7): how big its file grows, what
writing a batch costs, and what reading a long stretch costs.

    python3 tools/medir_historial.py                # the series of a real session
    python3 tools/medir_historial.py --series 60    # or as many as said

Without a screen and without touching whoever runs it: the file goes to a
temporary folder.

- **The series**: as many as a real session keeps on this machine, counted
  by opening the window without a screen for a few samples with a history
  (`--series N` to skip that).
- **Size**: the file at its steady state, written for real: 24 hours of a
  point a second, 30 days of a point a minute and a year of a point an hour,
  for every series. Divided by the tiers, what a day of use adds.
- **Writing**: a batch of the writer (`FLUSH_S` seconds of every series), on
  that full file, and a sweep (rolling up and letting go), mean and worst.
- **Reading**: 4 hours from the seconds in 450 stretches (a big view at
  900 px), 30 days from the minutes and a year from the hours.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import random
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from silux import history_store  # noqa: E402
from silux.history_store import FILE_NAME, TIERS, HistoryStore  # noqa: E402

NOW = float(int(time.time()) // 3600 * 3600)


def session_series(samples: int = 6) -> int:
    """How many series a real session hands to the history: the window,
    without a screen, with a history in a temporary folder."""
    with tempfile.TemporaryDirectory(prefix="silux-medir-historial-") as data:
        code = (
            "import os, sys, time; sys.path.insert(0, %r)\n"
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
            "print(db.execute('SELECT count(*) FROM series').fetchone()[0], flush=True)\n"
            "os._exit(0)\n") % (str(RAIZ), samples)
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", XDG_DATA_HOME=data,
                   XDG_CONFIG_HOME=data)
        out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True,
                             text=True, cwd=RAIZ, timeout=300)
        if out.returncode != 0:
            raise SystemExit(f"counting the series failed:\n{out.stderr[-2000:]}")
        return int(out.stdout.strip().splitlines()[-1])


def fill(path: pathlib.Path, series: int) -> dict[str, int]:
    """The steady state, written straight into the tables: every tier full
    for every series, with values that change as a real series does."""
    rng = random.Random(13)
    connection = sqlite3.connect(path)
    counts = {}
    with connection:
        for s in range(series):
            connection.execute("INSERT INTO series (key, unit) VALUES (?, ?)",
                               (f"series/{s}", "%"))
        for tier in TIERS:
            first = int(NOW) - tier.keep
            rows = 0
            batch = []
            for s in range(1, series + 1):
                value = 50.0
                for t in range(first, int(NOW), tier.step):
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
            counts[tier.table] = rows
        connection.execute("INSERT OR REPLACE INTO rolled VALUES ('minutes', ?)", (int(NOW),))
        connection.execute("INSERT OR REPLACE INTO rolled VALUES ('hours', ?)", (int(NOW),))
    connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    connection.close()
    return counts


def timed(action, times: int) -> tuple[float, float]:
    """Mean and worst, in ms."""
    found = []
    for _ in range(times):
        start = time.perf_counter()
        action()
        found.append((time.perf_counter() - start) * 1000)
    return statistics.mean(found), max(found)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--series", type=int, help="as many series as this (else counted)")
    parser.add_argument("--json", help="keeps the figures")
    args = parser.parse_args(argv)
    series = args.series or session_series()
    print(f"series: {series}" + ("" if args.series else " (a real session on this machine)"))

    with tempfile.TemporaryDirectory(prefix="silux-medir-historial-") as folder:
        clock = lambda: NOW  # noqa: E731
        store = HistoryStore(pathlib.Path(folder), clock=clock)
        store.close()
        path = pathlib.Path(folder) / FILE_NAME
        started = time.perf_counter()
        counts = fill(path, series)
        print(f"filled in {time.perf_counter() - started:.0f} s: "
              + ", ".join(f"{t} {n:,}" for t, n in counts.items()))
        size = path.stat().st_size
        per_day = size / (1 + 30 + 365 / 24)   # what each tier's day weighs, roughly
        print(f"steady state: {size / 1e6:.1f} MB "
              f"(24 h of seconds, 30 days of minutes, a year of hours)")

        writer = sqlite3.connect(path)
        writer.execute("PRAGMA journal_mode = WAL")
        writer.execute("PRAGMA synchronous = NORMAL")
        live = HistoryStore.__new__(HistoryStore)
        live._queue = __import__("queue").SimpleQueue()
        live._ids = {}
        live._clock = clock
        live.mode = "write"
        seconds = int(history_store.FLUSH_S)
        tick = [NOW]

        def batch() -> None:
            for s in range(series):
                for k in range(seconds):
                    live._queue.put((f"series/{s}", "%", 42.0, tick[0] + k))
            tick[0] += seconds
            live._flush(writer, tick[0], sweep=False)

        write_mean, write_worst = timed(batch, 60)
        print(f"a batch ({seconds} s of {series} series): {write_mean:.2f} ms mean, "
              f"{write_worst:.2f} ms worst")
        sweep_mean, sweep_worst = timed(lambda: live._flush(writer, tick[0] + 600, sweep=True), 5)
        print(f"a sweep (roll up, let go): {sweep_mean:.1f} ms mean, {sweep_worst:.1f} ms worst")
        writer.close()

        reader = HistoryStore.__new__(HistoryStore)
        reader.path, reader._clock, reader.mode, reader._reader = path, clock, "read", None
        reads = {}
        for name, span in (("4 h", 4 * 3600), ("30 days", 30 * 24 * 3600),
                           ("a year", 364 * 24 * 3600)):
            mean, worst = timed(lambda: reader.read("series/0", "%", NOW - span, NOW, 450), 10)
            got = len(reader.read("series/0", "%", NOW - span, NOW, 450).buckets)
            reads[name] = (mean, worst)
            print(f"reading {name} in 450 stretches ({got} found): {mean:.1f} ms mean, "
                  f"{worst:.1f} ms worst")
        reader._reader.close()

    figures = {"series": series, "steady_mb": round(size / 1e6, 1),
               "batch_ms": round(write_mean, 2), "batch_worst_ms": round(write_worst, 2),
               "sweep_ms": round(sweep_mean, 1),
               "read_ms": {k: round(v[0], 1) for k, v in reads.items()},
               "rows": counts, "per_day_mb_rough": round(per_day / 1e6, 2)}
    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(figures, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
