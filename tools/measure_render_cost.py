#!/usr/bin/env python3
"""What the window costs while the processor test runs: the window's own
processor time with a test on every thread, less the same window without
one, with the test's tab in view, with another page open and with the
window hidden.

    python3 tools/measure_render_cost.py                  # 60 s each way, twice
    python3 tools/measure_render_cost.py --seconds 30 --states view,hidden
    python3 tools/measure_render_cost.py --json cost.json
    python3 tools/measure_render_cost.py --states view --profile view.prof  # where it goes

Measure it with the machine idle. The window opens without a screen
(`QT_QPA_PLATFORM=offscreen`) with preferences and a history of its own in
a temporary folder, and reads this machine with the sampler at one second,
as it would on screen. Each state is measured twice, in their own
processes: with a test on every thread and without one. What Silux spends
anyway (the sampler, the page open) is in both, and the difference is what
the test costs to watch. What is counted is the window's process, every
thread of it: not the child that renders. Without a screen Qt paints all
the same, in memory; what the compositor pays isn't in it.

The objectives: with the tab in view, less than 1 % of a two-core
processor, which is 2 % of one core; with another page or the window
hidden, nothing beyond reading the child's reports. Exit code 1 if a state
goes over its objective.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import subprocess
import sys
import tempfile
import time
from typing import Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# What watching may cost, in % of one core, over the same window without a
# test. In view, 1 % of a two-core processor. Out of sight nothing is
# painted, but the child's reports are still read: some fifteen lines of
# JSON a second.
OBJECTIVES = {"view": 2.0, "page": 0.5, "hidden": 0.5}
STATES = tuple(OBJECTIVES)
# After starting: the child starts, builds the scene and warms up.
SETTLE_S = 6.0


def child(state: str, seconds: float, test: bool = True,
          profile: Optional[str] = None) -> dict:
    """In a process of its own: one window, one state, with a test or
    without. With `profile`, the window's thread is profiled while it is
    measured, into that file (pstats)."""
    import cProfile

    sys.path.insert(0, ROOT)
    from PySide6.QtCore import QTimer

    from silux import cputest
    from silux.ui import app as appmod

    application, window, _options = appmod.build_app(["--size", "1920x1080", "--dark"])
    window.show()
    window.start()
    window.select_section("nav.benchmark")
    window.benchmarks_page.select_tab("cpu")
    section = window.benchmarks_page.render_test
    plans = section.plans()
    # Longer, and otherwise the test's own plan: its depth changes what is
    # painted.
    section.plans = lambda: tuple(
        dataclasses.replace(plan, seconds=seconds + SETTLE_S + 10) for plan in plans)
    marks: dict[str, float] = {}
    profiler = cProfile.Profile() if profile else None

    def own() -> float:
        times = os.times()
        return times.user + times.system

    def begin() -> None:
        if state == "page":
            window.select_section("Inicio")
        elif state == "hidden":
            window.hide()
        marks["cpu"], marks["wall"] = own(), time.monotonic()
        if profiler is not None:
            profiler.enable()
        QTimer.singleShot(round(seconds * 1000), end)

    def end() -> None:
        if profiler is not None:
            profiler.disable()
            profiler.dump_stats(profile)
        marks["cpu"] = own() - marks["cpu"]
        marks["wall"] = time.monotonic() - marks["wall"]
        section.stop()
        application.quit()

    if test:
        QTimer.singleShot(1000, section.start)
    QTimer.singleShot(round((1 + SETTLE_S) * 1000), begin)
    application.exec()
    deadline = time.monotonic() + cputest.GRACE_S + 3
    while section.running and time.monotonic() < deadline:
        application.processEvents()
        time.sleep(0.05)
    core_pct = marks["cpu"] / marks["wall"] * 100 if marks.get("wall") else None
    return {"state": state, "test": test, "seconds": round(marks.get("wall", 0.0), 1),
            "core_pct": None if core_pct is None else round(core_pct, 2),
            "cpus": os.cpu_count()}


def measure(state: str, seconds: float, test: bool = True,
            profile: Optional[str] = None) -> dict:
    with tempfile.TemporaryDirectory(prefix="silux-render-cost-") as home:
        config = os.path.join(home, "config")
        os.makedirs(os.path.join(config, "silux"))
        # As someone uses it, without the network nor the welcome.
        with open(os.path.join(config, "silux", "settings.json"), "w", encoding="utf-8") as f:
            json.dump({"interval_s": 1.0, "fluid_charts": False, "theme": "dark",
                       "font_scale": "normal", "language": "es", "check_updates": False,
                       "check_updates_migrated": True, "welcome_shown": True}, f)
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", XDG_CONFIG_HOME=config,
                   XDG_DATA_HOME=os.path.join(home, "data"))
        done = subprocess.run([sys.executable, __file__, "--child", state,
                               "--seconds", str(seconds), *(() if test else ("--without",)),
                               *(("--profile", profile) if profile else ())],
                              env=env, capture_output=True, text=True, timeout=seconds + 120)
    lines = [line for line in done.stdout.splitlines() if line.startswith("{")]
    if not lines:
        raise SystemExit(f"{state}: no answer\n{done.stderr[-2000:]}")
    return json.loads(lines[-1])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--states", default=",".join(STATES))
    parser.add_argument("--json", default=None, help="write the figures here too")
    parser.add_argument("--profile", default=None, metavar="FILE",
                        help="instead of measuring, profile the window with a test in the "
                             "first of --states into FILE (pstats) and print where it goes")
    parser.add_argument("--child", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--without", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        print(json.dumps(child(args.child, args.seconds, test=not args.without,
                               profile=args.profile)))
        return 0
    if args.profile:
        # The profiler slows what it watches: its run isn't a measure.
        import pstats

        measure(args.states.split(",")[0], args.seconds, profile=args.profile)
        stats = pstats.Stats(args.profile)
        stats.sort_stats("tottime").print_stats(30)
        stats.sort_stats("cumulative").print_stats(30)
        return 0
    rows = []
    for state in args.states.split(","):
        rows.append(measure(state, args.seconds, test=False))
        rows.append(measure(state, args.seconds, test=True))
    print(f"{'state':<8} {'without':>8} {'with':>8} {'watching':>9} {'objective':>10}"
          "   (% of one core)")
    over = False
    for without, with_test in zip(rows[::2], rows[1::2]):
        state = with_test["state"]
        cost = (with_test["core_pct"] or 0.0) - (without["core_pct"] or 0.0)
        objective = OBJECTIVES[state]
        over = over or cost >= objective
        print(f"{state:<8} {without['core_pct'] or 0.0:>8.2f} "
              f"{with_test['core_pct'] or 0.0:>8.2f} {cost:>9.2f} {objective:>10.1f}")
    print(f"on {rows[0]['cpus']} logical CPUs; «watching» is with a test less without")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump({"rows": rows, "objectives": OBJECTIVES,
                       "date": time.strftime("%Y-%m-%dT%H:%M:%S")}, handle, indent=2)
    return 1 if over else 0


if __name__ == "__main__":
    raise SystemExit(main())
