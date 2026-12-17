#!/usr/bin/env python3
"""Measure the machine the processor test's score is set against, which
scores 1000, and with --write keep it in silux/db/cpu_bench.json.

    python3 tools/measure_cpu_reference.py                # five of each, and show
    python3 tools/measure_cpu_reference.py --json runs.json   # every run, whole, too
    python3 tools/measure_cpu_reference.py --write        # and keep it
    python3 tools/measure_cpu_reference.py --runs 1 --seconds 60   # a try, never kept

Each run is the standard test as anyone runs it: a minute warming up and
five counted, every thread and then one, one after the other. The figure
kept for each is the median of its runs, with the clock each ran at.

A score is the result's rate over the reference's for the same table, engine
version and threads, so the reference is measured once for each of them: a
new one has no score until it is measured, and those from before stay.
Writing changes everyone's score, which is why it refuses what doesn't
measure the machine as it is: a run something took from (other programs,
power saving, throttling, its sensor's high limit, a virtual machine) is
run again, and the runs of each kind have to agree within
`MAX_SPREAD_PCT`.

Run it with the machine idle, on mains, with Silux closed and nothing else
open, and with the screen kept awake: `systemd-inhibit --what=idle:sleep
python3 tools/measure_cpu_reference.py --write`.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import pathlib
import statistics
import sys
import time
from typing import Optional, Sequence

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from silux import cputest  # noqa: E402

# Other programs may take this share of the machine while a run counts.
MAX_BACKGROUND_PCT = 2.0
# The runs of each kind may differ this much, the slowest to the fastest:
# one thread moves more from a run to the next.
MAX_SPREAD_PCT = {"all": 1.0, "one": 2.0}
# A run something took from is run again this many times at most.
ATTEMPTS = 3
# Before each run the machine has to be this quiet for `QUIET_S`.
QUIET_PCT = 2.0
QUIET_S = 5.0
QUIET_WAIT_S = 600.0


def refused(result: cputest.Result, max_background: float = MAX_BACKGROUND_PCT) -> Optional[str]:
    """Why a run can't be part of the reference, or None if it can."""
    if not result.measured:
        return result.reason or "not measured"
    warnings = cputest.warnings_after(result)
    if warnings:
        return ", ".join(warnings)
    # This tool's own share too: every score is set against these runs,
    # whoever took from them.
    if (result.background_pct is None
            or result.background_pct + (result.silux_pct or 0.0) > max_background):
        return (f"other programs took {result.background_pct} % of the machine, "
                f"and Silux {result.silux_pct} %")
    return None


def spread_pct(rates: Sequence[float]) -> float:
    return (max(rates) / min(rates) - 1) * 100


def reference(results: Sequence[cputest.Result]) -> dict:
    """The rate kept for each kind of run: the median of its runs."""
    kinds: dict[str, list[float]] = {}
    for result in results:
        kinds.setdefault(result.threads_asked, []).append(result.rate)
    return {kind: statistics.median(rates) for kind, rates in kinds.items()}


def run_record(result: cputest.Result) -> dict:
    """What a run says beside its rate, for whoever reads the file."""
    mhz = cputest.mean_mhz(result)
    return {"rate": result.rate, "rays_per_s": result.rays_per_s,
            "ghz": None if mhz is None else round(mhz / 1000, 3),
            "temperature_start_c": result.temperature_start_c,
            "temperature_peak_c": result.temperature_peak_c,
            "background_pct": result.background_pct, "silux_pct": result.silux_pct,
            "when": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(result.timestamp))}


def write(path: pathlib.Path, results: Sequence[cputest.Result], about: dict) -> dict:
    """Keep the reference of the results' scale (their table and engine) in
    `path`, beside those measured before: results of an earlier engine keep
    their score. A new one goes last, which is how the newest is told."""
    scales = {result.scale for result in results}
    if len(scales) != 1 or None in scales:
        raise ValueError(f"the runs aren't on one scale: {sorted(map(str, scales))}")
    scale = scales.pop()
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        kept = {}
    kept.setdefault("score", cputest.REFERENCE_SCORE)
    kept.setdefault("tables", {})[scale] = reference(results)
    runs = {}
    for result in results:
        runs.setdefault(result.threads_asked, []).append(run_record(result))
    kept.setdefault("measured", {})[scale] = {**about, "runs": runs}
    path.write_text(json.dumps(kept, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return kept


def busy_pct(seconds: float) -> float:
    """The share of the machine in use over `seconds`, from /proc/stat."""
    def read() -> tuple[int, int]:
        with open("/proc/stat", encoding="ascii") as handle:
            fields = [int(field) for field in handle.readline().split()[1:]]
        idle = fields[3] + fields[4]
        return sum(fields) - idle, sum(fields)
    busy0, total0 = read()
    time.sleep(seconds)
    busy1, total1 = read()
    return (busy1 - busy0) / max(1, total1 - total0) * 100


def wait_quiet() -> bool:
    deadline = time.monotonic() + QUIET_WAIT_S
    while time.monotonic() < deadline:
        busy = busy_pct(QUIET_S)
        if busy <= QUIET_PCT:
            return True
        print(f"  waiting: the machine is {busy:.1f} % busy", flush=True)
    return False


def describe(result: cputest.Result) -> str:
    mhz = cputest.mean_mhz(result)
    ghz = "?" if mhz is None else f"{mhz / 1000:.2f}"
    return (f"{result.rate / 1e6:9.2f} M work/s  {result.rays_per_s / 1e6:6.2f} M rays/s  "
            f"{ghz} GHz  {result.temperature_start_c}→{result.temperature_peak_c} °C  "
            f"background {result.background_pct} %  Silux {result.silux_pct} %")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", type=int, default=5, help="of each kind (default 5)")
    parser.add_argument("--seconds", type=float, default=cputest.STANDARD_S)
    parser.add_argument("--json", type=pathlib.Path, default=None,
                        help="every run, kept or not, whole, to this file")
    parser.add_argument("--write", action="store_true", help=f"keep it in {cputest.REFERENCE}")
    args = parser.parse_args()
    if args.write and args.seconds != cputest.STANDARD_S:
        print("the reference is the standard test: --write goes without --seconds",
              file=sys.stderr)
        return 2
    module = cputest.native_module()
    if module is None:
        print("no native module with the processor test where Python looks", file=sys.stderr)
        return 1

    from silux.collector import Collector

    collector = Collector()
    info = module.cpu_info()
    snapshot = collector.snapshot()
    types = snapshot.cpu.types if snapshot.cpu else ()
    brand = types[0].brand if types else None
    print(f"{brand} · table {info['table']} · {info['widest']} · "
          f"{len(module.allowed_cpus())} CPUs · {args.runs} × {args.seconds:.0f} s of each, "
          f"warming up {cputest.warmup_for(args.seconds):.0f} s", flush=True)

    kept: list[cputest.Result] = []
    every: list[dict] = []
    for number in range(1, args.runs + 1):
        for threads in (cputest.ALL, cputest.ONE):
            for attempt in range(1, ATTEMPTS + 1):
                if not wait_quiet():
                    print("the machine didn't go quiet: stopped", file=sys.stderr)
                    return 1
                result = cputest.run_watched(collector, module.allowed_cpus(), threads,
                                             args.seconds)
                why = refused(result)
                every.append({"refused": why, **dataclasses.asdict(result)})
                if args.json is not None:
                    args.json.write_text(json.dumps(every, indent=1, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
                label = f"{threads} {number}/{args.runs}"
                if why is None:
                    print(f"{label:>8}: {describe(result)}", flush=True)
                    kept.append(result)
                    break
                print(f"{label:>8}: not kept ({why}), attempt {attempt} of {ATTEMPTS}",
                      flush=True)
            else:
                print(f"{threads}: no run could be kept", file=sys.stderr)
                return 1

    ok = True
    for threads, rate in reference(kept).items():
        rates = [result.rate for result in kept if result.threads_asked == threads]
        spread = spread_pct(rates)
        mhz = [cputest.mean_mhz(result) for result in kept if result.threads_asked == threads]
        ghz = ", ".join("?" if m is None else f"{m / 1000:.2f}" for m in mhz)
        print(f"{threads}: {rate / 1e6:.2f} M work/s (median), runs {spread:.2f} % apart, "
              f"at {ghz} GHz")
        if spread > MAX_SPREAD_PCT[threads]:
            print(f"  more than {MAX_SPREAD_PCT[threads]} % apart", file=sys.stderr)
            ok = False
    if not args.write:
        return 0 if ok else 1
    if not ok:
        print("not kept: the runs don't agree", file=sys.stderr)
        return 1
    first = kept[0]
    about = {"machine": brand, "isa": first.isa, "seconds": args.seconds,
             "warmup_s": cputest.warmup_for(args.seconds), "version": first.version,
             "governor": first.governor, "driver": first.driver,
             "energy_preference": first.energy_preference,
             "platform_profile": first.platform_profile, "kernel": os.uname().release}
    write(cputest.REFERENCE, kept, about)
    print(f"kept in {cputest.REFERENCE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
