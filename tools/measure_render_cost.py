#!/usr/bin/env python3
"""What the window costs while the processor test runs: the window's own
processor time, with the test's tab in view, with another page open and
with the window hidden.

    python3 tools/measure_render_cost.py                  # 60 s each way
    python3 tools/measure_render_cost.py --seconds 30 --states view,hidden
    python3 tools/measure_render_cost.py --json cost.json

Measure it with the machine idle. The window opens without a screen
(`QT_QPA_PLATFORM=offscreen`) with preferences and a history of its own in
a temporary folder, reads this machine with the sampler at one second, as
it would on screen, and runs a test on every thread. What is counted is the
window's process, every thread of it: not the child that renders. Without a
screen Qt paints all the same, in memory; what the compositor pays isn't
in it.

The objective is the proposal's: less than 1 % of a two-core processor,
which is 2 % of one core. Exit code 1 if a state goes over it.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 1 % of a two-core processor, in % of one core.
OBJECTIVE_CORE_PCT = 2.0
STATES = ("view", "page", "hidden")
# After starting: the child starts, builds the scene and warms up.
SETTLE_S = 6.0


def child(state: str, seconds: float) -> dict:
    """In a process of its own: one window, one test, one state."""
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
    section.plans = lambda: tuple(
        cputest.Plan(seconds=seconds + SETTLE_S + 10, cpus=plan.cpus, threads=plan.threads)
        for plan in plans)
    marks: dict[str, float] = {}

    def own() -> float:
        times = os.times()
        return times.user + times.system

    def begin() -> None:
        if state == "page":
            window.select_section("Inicio")
        elif state == "hidden":
            window.hide()
        marks["cpu"], marks["wall"] = own(), time.monotonic()
        QTimer.singleShot(round(seconds * 1000), end)

    def end() -> None:
        marks["cpu"] = own() - marks["cpu"]
        marks["wall"] = time.monotonic() - marks["wall"]
        section.stop()
        application.quit()

    QTimer.singleShot(1000, section.start)
    QTimer.singleShot(round((1 + SETTLE_S) * 1000), begin)
    application.exec()
    deadline = time.monotonic() + cputest.GRACE_S + 3
    while section.running and time.monotonic() < deadline:
        application.processEvents()
        time.sleep(0.05)
    core_pct = marks["cpu"] / marks["wall"] * 100 if marks.get("wall") else None
    return {"state": state, "seconds": round(marks.get("wall", 0.0), 1),
            "core_pct": None if core_pct is None else round(core_pct, 2),
            "cpus": os.cpu_count()}


def measure(state: str, seconds: float) -> dict:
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
                               "--seconds", str(seconds)],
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
    parser.add_argument("--child", default=None, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        print(json.dumps(child(args.child, args.seconds)))
        return 0
    rows = [measure(state, args.seconds) for state in args.states.split(",")]
    print(f"{'state':<8} {'s':>6} {'% of a core':>12} {'% of the machine':>17}")
    worst = 0.0
    for row in rows:
        core = row["core_pct"] or 0.0
        worst = max(worst, core)
        print(f"{row['state']:<8} {row['seconds']:>6} {core:>12.2f} "
              f"{core / row['cpus']:>17.3f}")
    print(f"objective: under {OBJECTIVE_CORE_PCT} % of a core (1 % of a two-core processor)")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump({"rows": rows, "date": time.strftime("%Y-%m-%dT%H:%M:%S")}, handle,
                      indent=2)
    return 0 if worst < OBJECTIVE_CORE_PCT else 1


if __name__ == "__main__":
    raise SystemExit(main())
