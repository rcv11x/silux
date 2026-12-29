#!/usr/bin/env python3
"""Add the processor test of full reports to the comparison table.

    python3 tools/add_cpu_result.py REPORT…           # what it would add
    python3 tools/add_cpu_result.py --write REPORT…   # adds it

The table, `silux/db/cpu_ranking.json`, ships with each version: the
Comparison card sets this machine's standard test beside it. Only what can
be checked goes in, and whatever is refused says why:

- a full report, with its annex, whose processor is the one tested;
- the standard test with every thread or one, with nothing that keeps it out
  of the comparison in the window (`cputest.unranked_by`): battery, a saving
  mode, turbo off, a virtual machine, part of the processor or other
  programs. At its temperature or power limit it goes in, and the table
  keeps that warning;
- against the table and with the engine the reference machine was measured with;
- a score that matches its rays per second, as the reference's do.
"""

from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from silux import annex, cpu_ranking, cputest, updates  # noqa: E402
from silux.providers import dmi  # noqa: E402

LANG = ROOT / "silux" / "db" / "lang"
# How far a score may be from what its rays per second give against the
# reference's: both count the same work.
RAYS_TOLERANCE = 0.03
_ROW = re.compile(r"^\|\s*(.*?)\s*\|(.+)\|\s*$")
_MODEL = re.compile(r"^\|?\s*model name\s*:\s*(.+?)\s*$", re.MULTILINE)
# Which package each thread is of, in the annex's /proc/cpuinfo.
_PACKAGE = re.compile(r"^\|?\s*physical id\s*:\s*(\d+)\s*$", re.MULTILINE)
_DAY = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
# The DMI chassis the annex writes, «file chassis_type = 10».
_CHASSIS = re.compile(r"^file chassis_type = (\d+)\s*$", re.MULTILINE)
# What the reports up to 2026.12.7 call the other programs' row.
OLD_BACKGROUND_ROWS = ("Carga de fondo (media · pico)", "Background load (mean · peak)")
_PERCENT = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*%")
# The last Silux whose report has no row for the engine's version.
LAST_WITHOUT_ENGINE = "2026.12.17"


def _words(key: str) -> set[str]:
    """What `key` says in every language: a report is written in one."""
    found = set()
    for path in LANG.glob("*.json"):
        value = json.loads(path.read_text(encoding="utf-8")).get(key)
        if value:
            found.add(value)
    return found


def section(report: str) -> list[str]:
    """The lines of the report's processor test section."""
    titles = _words("report.cputest.title")
    lines = report.splitlines()
    for start, line in enumerate(lines):
        if line.startswith("## ") and line[3:].strip() in titles:
            end = next((n for n in range(start + 1, len(lines)) if lines[n].startswith("## ")),
                       len(lines))
            return lines[start + 1:end]
    return []


def columns(lines: list[str]) -> dict[str, dict[str, str]]:
    """The section's table by column («all», «one») and row key."""
    rows = [match.groups() for match in map(_ROW.match, lines) if match]
    if not rows:
        return {}
    heads = [cell.strip() for cell in rows[0][1].split("|")]
    threads = {}
    for kind, key in (("all", "report.cputest.threads.all"),
                      ("one", "report.cputest.threads.one")):
        threads.update({head: kind for head in heads if head in _words(key)})
    by_name = {name: field for field, key in
               (("score", "report.cputest.row.score"), ("rays", "report.cputest.row.rays"),
                ("table", "report.cputest.row.table"), ("engine", "report.cputest.row.engine"),
                ("machine", "report.cputest.row.machine"),
                ("silux", "report.cputest.row.silux"), ("date", "report.cputest.row.date"),
                ("warnings", "report.cputest.row.warnings"),
                ("background", "report.cputest.row.background"),
                ("own", "report.cputest.row.own"))
               for name in _words(key)}
    by_name.update({name: "background" for name in OLD_BACKGROUND_ROWS})
    found: dict[str, dict[str, str]] = {kind: {} for kind in threads.values()}
    for name, cells in rows[1:]:
        field = by_name.get(name)
        if field is None:
            continue
        for head, cell in zip(heads, cells.split("|")):
            if head in threads:
                found[threads[head]][field] = cell.strip()
    return found


def entries(report: str) -> tuple[list[cpu_ranking.Entry], list[str]]:
    """What the report adds to the table, and why anything is left out."""
    refused = []
    try:
        block = annex.find(report)
    except annex.AnnexError:
        return [], ["not a full report: it has no annex"]
    models = set(_MODEL.findall(block))
    # By the annex: the report's section says the processor, not how many.
    processors = len(set(_PACKAGE.findall(block))) or 1
    chassis = _CHASSIS.search(block)
    laptop = (dmi.CHASSIS_TYPES.get(chassis[1]) in dmi.PORTABLE_CHASSIS) if chassis else None
    none = _words("report.cputest.none")
    found = []
    for threads, values in columns(section(report)).items():
        why = []
        share = _PERCENT.match(values.get("background", ""))
        background = float(share[1]) if share else None
        said = values.get("warnings")
        warnings = () if said is None or said in none else tuple(said.split(", "))
        if said is None:
            why.append("no row of warnings")
        # The window's own rule, on what the report says.
        kept_out = cputest.unranked_by(warnings, background)
        if told := [code for code in kept_out if code not in ("busy", "others_unknown")]:
            why.append(f"warnings: {', '.join(told)}")
        if "others_unknown" in kept_out:
            why.append("what other programs took wasn't measured")
        if "busy" in kept_out:
            why.append(f"other programs took {background} % of the machine "
                       f"(at most {cputest.RANKED_BUSY_PCT} %)")
        # A report from before the engine had a version has no row for it. If
        # a later Silux measured, the report was written after going back to
        # an older one, which doesn't know the engine it scores.
        engine = values.get("engine", str(cputest.FIRST_ENGINE))
        measured_by = updates.version_order(values.get("silux", ""))
        if ("engine" not in values and measured_by is not None
                and measured_by > updates.version_order(LAST_WITHOUT_ENGINE)):
            why.append(f"measured by {values['silux']}, and the report doesn't say its engine")
        if not engine.isdecimal():
            why.append(f"engine version {engine!r} isn't a number")
            engine = "0"
        scale = cputest.scale_of(values.get("table"), int(engine))
        if scale not in cputest.reference_scales():
            why.append(f"table {values.get('table')} with engine {engine} isn't the reference's")
        if models and values.get("machine") not in models:
            why.append(f"{values.get('machine')} isn't the processor in the annex")
        if len(models) > 1:
            why.append(f"{len(models)} processors that aren't alike: {', '.join(sorted(models))}")
        try:
            score = float(values["score"])
            rays = float(values["rays"].split()[0]) * 1e6
        except (KeyError, ValueError, IndexError):
            why.append("no score or rays per second")
            score = rays = 0.0
        reference_rays = _reference_rays(scale, threads)
        if score and reference_rays:
            expected = rays / reference_rays * cputest.REFERENCE_SCORE
            if abs(score / expected - 1) > RAYS_TOLERANCE:
                why.append(f"score {score:.0f} doesn't match its rays ({expected:.0f})")
        day = _DAY.search(values.get("date", ""))
        if day is None:
            why.append(f"no date in {values.get('date')!r}")
        own = _PERCENT.match(values.get("own", ""))
        if why:
            refused.append(f"{threads}: " + "; ".join(why))
            continue
        found.append(cpu_ranking.Entry(
            brand=values["machine"], threads=threads, score=round(score, 1),
            rays_per_s=round(rays), table=values["table"], version=values.get("silux", ""),
            day=datetime.date(int(day[3]), int(day[2]), int(day[1])).isoformat(),
            background_pct=background, laptop=laptop, warnings=warnings,
            engine_version=int(engine), silux_pct=float(own[1]) if own else None,
            processors=processors))
    if not found and not refused:
        refused.append("no processor test in the report")
    return found, refused


def _reference_rays(scale, threads) -> float:
    """The reference machine's mean rays per second on `scale`."""
    measured = json.loads(cputest.REFERENCE.read_text(encoding="utf-8")).get("measured", {})
    runs = (measured.get(scale) or {}).get("runs", {}).get(threads) or []
    rays = [run["rays_per_s"] for run in runs if run.get("rays_per_s")]
    return sum(rays) / len(rays) if rays else 0.0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("reports", nargs="+", type=pathlib.Path)
    parser.add_argument("--write", action="store_true", help="add them to the table")
    args = parser.parse_args()
    table = cpu_ranking.load()
    added = updated = 0
    for path in args.reports:
        found, refused = entries(path.read_text(encoding="utf-8"))
        for entry in found:
            if entry in table:
                print(f"{path.name}: {entry.threads} already in the table")
                continue
            # The same test, taken before the table kept what this report
            # now says too (whether it is a laptop's): brought up to date.
            same = next((i for i, old in enumerate(table) if _same_test(old, entry)), None)
            if same is not None:
                table[same] = entry
                updated += 1
                print(f"{path.name}: {entry.threads} brought up to date")
                continue
            table.append(entry)
            added += 1
            print(f"{path.name}: + {entry.brand} · {entry.threads} · {entry.score:.0f}")
        for line in refused:
            print(f"{path.name}: refused, {line}")
    if args.write and (added or updated):
        cpu_ranking.save(table)
        print(f"{added} added and {updated} brought up to date in "
              f"{cpu_ranking.TABLE.relative_to(ROOT)}")
    return 0


def _same_test(old: cpu_ranking.Entry, new: cpu_ranking.Entry) -> bool:
    """Whether two entries are one test: the processor, the threads, the
    scale, the day and its figures."""
    return ((old.brand, old.threads, old.scale, old.day, old.score, old.rays_per_s)
            == (new.brand, new.threads, new.scale, new.day, new.score, new.rays_per_s))


if __name__ == "__main__":
    sys.exit(main())
