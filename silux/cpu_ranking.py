"""Other processors' standard processor tests, to set this machine's beside.

The table ships with each version (`db/cpu_ranking.json`) and is filled from
the full reports people send, with `tools/add_cpu_result.py`: nothing is
fetched. Only entries on the scale the reference scores now count: another
table is another picture, and another engine, another speed.
"""

from __future__ import annotations

import json
import pathlib
import statistics
from dataclasses import dataclass
from typing import NamedTuple, Optional, Sequence

from .cputest import ALL, FIRST_ENGINE, braked_by_heat, reference_scales, scale_of
from .model import short_brand

TABLE = pathlib.Path(__file__).resolve().parent / "db" / "cpu_ranking.json"
FORMAT = 1
# Fewer processors than this make a list, not a comparison.
MIN_PROCESSORS = 5


@dataclass(frozen=True)
class Entry:
    brand: str
    threads: str
    score: float
    rays_per_s: float
    table: str
    # The Silux that measured, and the day, «2026-12-04».
    version: str
    day: str
    # What other programs took of the machine while it ran, on average, in
    # percent (`cputest.RANKED_BUSY_PCT` at most).
    background_pct: Optional[float] = None
    # Whether the machine is a laptop, by its annex's DMI chassis; None when
    # the report didn't say.
    laptop: Optional[bool] = None
    # What it warned of and went in with (`cputest.RANKED_WARNINGS`).
    warnings: tuple[str, ...] = ()
    # The version of the engine that measured (`cputest.Result`).
    engine_version: int = FIRST_ENGINE
    # What the Silux that started it took meanwhile, in percent; None where
    # the report didn't tell it apart from other programs.
    silux_pct: Optional[float] = None
    # How many of that processor the machine has: two of them give a figure
    # that isn't one's.
    processors: int = 1

    @property
    def scale(self) -> Optional[str]:
        return scale_of(self.table, self.engine_version)


class Row(NamedTuple):
    brand: str
    score: float
    # How many tests its figure is the median of; 0 for this machine's own.
    tests: int
    mine: bool
    # Whether any of its tests was a laptop's.
    laptop: bool = False
    # On this machine's row, when the table has its processor too: the
    # table's figure for it and how many tests that is the median of.
    table_score: Optional[float] = None
    table_tests: int = 0
    # Whether the heat held it down (`cputest.HEAT_BRAKES`): in this machine's
    # test, or in half or more of those its figure is the median of.
    braked: bool = False
    processors: int = 1


def load(path: Optional[pathlib.Path] = None) -> list[Entry]:
    """The table's entries, `TABLE`'s unless `path`; none if it is missing,
    of another format or unreadable."""
    try:
        raw = json.loads((path or TABLE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(raw, dict) or raw.get("format") != FORMAT:
        return []
    entries = []
    for item in raw.get("entries") or ():
        try:
            entries.append(Entry(brand=str(item["brand"]), threads=str(item["threads"]),
                                 score=float(item["score"]),
                                 rays_per_s=float(item["rays_per_s"]),
                                 table=str(item["table"]), version=str(item["version"]),
                                 day=str(item["day"]),
                                 background_pct=(float(item["background_pct"])
                                                 if item.get("background_pct") is not None
                                                 else None),
                                 laptop=(bool(item["laptop"])
                                         if item.get("laptop") is not None else None),
                                 warnings=tuple(map(str, item.get("warnings") or ())),
                                 engine_version=int(item.get("engine_version", FIRST_ENGINE)),
                                 silux_pct=(float(item["silux_pct"])
                                            if item.get("silux_pct") is not None else None),
                                 processors=int(item.get("processors", 1))))
        except (KeyError, TypeError, ValueError):
            continue
    return entries


def save(entries: Sequence[Entry], path: Optional[pathlib.Path] = None) -> None:
    ordered = sorted(entries, key=lambda e: (e.brand, e.processors, e.threads, e.day, e.score))
    # «processors» only where there are several: one is what the rest are.
    written = [{field: value for field, value in entry.__dict__.items()
                if field != "processors" or value > 1} for entry in ordered]
    (path or TABLE).write_text(json.dumps({"format": FORMAT, "entries": written},
                               indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def default_scale(entries: Sequence[Entry], threads: str) -> Optional[str]:
    """The scale to show where this machine has no comparable test: the
    newest with enough processors, so a new engine doesn't empty the
    comparison until people have sent theirs; without any, the newest."""
    scales = reference_scales()
    return next((scale for scale in reversed(scales) if rows(entries, threads, scale)),
                scales[-1] if scales else None)


def rows(entries: Sequence[Entry], threads: str, scale: Optional[str],
         mine: Optional[tuple[str, float]] = None,
         mine_day: Optional[str] = None, mine_braked: bool = False,
         mine_processors: int = 1) -> list[Row]:
    """One row a processor, the median of its tests with `threads` on
    `scale` (`cputest.scale_of`), highest first, and this machine's own
    figure, `mine` (its brand and score). Empty while the table has fewer than `MIN_PROCESSORS`
    processors. A processor is its short name (`model.short_brand`), however
    its brand string is written; and with every thread, how many of it the
    machine has (`mine_processors`): two of them are never beside one as if
    they were one.

    This machine's processor is one row, its own: when the table has it too,
    the table's figure goes beside it (`table_score`), not in a row of its
    own. The table's entry that is `mine` itself, sent in this machine's
    report, isn't counted: the same processor, the same day (`mine_day`) and
    the figure as the report writes it, a whole number."""
    if scale is None:
        return []
    def key_of(brand: str, count: int) -> tuple[str, int]:
        return short_brand(brand), count if threads == ALL else 1

    scores: dict[tuple[str, int], list[float]] = {}
    names: dict[tuple[str, int], str] = {}
    braked: dict[tuple[str, int], int] = {}
    laptops = set()
    processors = set()
    mine_key = key_of(mine[0], mine_processors) if mine is not None else None
    for entry in entries:
        if entry.threads != threads or entry.scale != scale:
            continue
        key = key_of(entry.brand, entry.processors)
        processors.add(key)
        if (key == mine_key and mine_day is not None and entry.day == mine_day
                and round(entry.score) == round(mine[1])):
            continue
        scores.setdefault(key, []).append(entry.score)
        names.setdefault(key, entry.brand)
        braked[key] = braked.get(key, 0) + braked_by_heat(entry.warnings)
        if entry.laptop:
            laptops.add(key)
    if len(processors) < MIN_PROCESSORS:
        return []
    found = [Row(names[key], statistics.median(values), len(values), False, key in laptops,
                 braked=2 * braked[key] >= len(values), processors=key[1])
             for key, values in scores.items() if key != mine_key]
    if mine is not None:
        table_figures = scores.get(mine_key)
        found.append(Row(mine[0], mine[1], 0, True,
                         table_score=statistics.median(table_figures) if table_figures else None,
                         table_tests=len(table_figures or ()), braked=mine_braked,
                         processors=mine_key[1]))
    return sorted(found, key=lambda row: (-row.score, not row.mine, row.brand))
