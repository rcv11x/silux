"""Other processors' standard processor tests, to set this machine's beside.

The table ships with each version (`db/cpu_ranking.json`) and is filled from
the full reports people send, with `tools/add_cpu_result.py`: nothing is
fetched. Only entries measured against the scene the reference scores now
count; another table is another picture.
"""

from __future__ import annotations

import json
import pathlib
import statistics
from dataclasses import dataclass
from typing import NamedTuple, Optional, Sequence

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


class Row(NamedTuple):
    brand: str
    score: float
    # How many tests its figure is the median of; 0 for this machine's own.
    tests: int
    mine: bool
    # Whether any of its tests was a laptop's.
    laptop: bool = False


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
                                         if item.get("laptop") is not None else None)))
        except (KeyError, TypeError, ValueError):
            continue
    return entries


def save(entries: Sequence[Entry], path: Optional[pathlib.Path] = None) -> None:
    ordered = sorted(entries, key=lambda e: (e.brand, e.threads, e.day, e.score))
    (path or TABLE).write_text(json.dumps({"format": FORMAT,
                                "entries": [entry.__dict__ for entry in ordered]},
                               indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def rows(entries: Sequence[Entry], threads: str, table: Optional[str],
         mine: Optional[tuple[str, float]] = None,
         mine_day: Optional[str] = None) -> list[Row]:
    """One row a processor, the median of its tests with `threads` against
    `table`, highest first, and this machine's own figure, `mine` (its brand
    and score), as a row of its own. Empty while the table has fewer than
    `MIN_PROCESSORS` processors.

    The table's entry that is `mine` itself, sent in this machine's report,
    isn't counted again: the same brand, the same day (`mine_day`) and the
    figure as the report writes it, a whole number."""
    if table is None:
        return []
    scores: dict[str, list[float]] = {}
    laptops = set()
    processors = set()
    for entry in entries:
        if entry.threads != threads or entry.table != table:
            continue
        processors.add(entry.brand)
        if (mine is not None and mine_day is not None and entry.brand == mine[0]
                and entry.day == mine_day and round(entry.score) == round(mine[1])):
            continue
        scores.setdefault(entry.brand, []).append(entry.score)
        if entry.laptop:
            laptops.add(entry.brand)
    if len(processors) < MIN_PROCESSORS:
        return []
    found = [Row(brand, statistics.median(values), len(values), False, brand in laptops)
             for brand, values in scores.items()]
    if mine is not None:
        found.append(Row(mine[0], mine[1], 0, True))
    return sorted(found, key=lambda row: (-row.score, not row.mine, row.brand))
