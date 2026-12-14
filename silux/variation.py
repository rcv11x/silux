"""Whether a figure moved more than it varies on this machine (P1).

Change a setting in the BIOS, run a test again, and a 3 % gain reads as an
improvement. Whether it is depends on how much that figure varies on this
machine, and the tests already measure it: the spread of their own laps or
samples, and with earlier runs of the same test, how far those were from
each other. A change within that is said to be within it; past it, past it;
without either, nothing is said. The threshold is always this machine's
measure, never a number per model (rules 1 and 5 of AGENTS.md).
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from typing import Optional, Sequence

# The median absolute deviation over the median, as a standard deviation of
# a normal distribution: σ ≈ 1.4826 × MAD.
MAD_TO_SIGMA = 1.4826
# The standard error of a median of n draws, as a multiple of σ/√n: π/2
# under the square root, 1.2533 (for a normal distribution).
MEDIAN_ERROR = math.sqrt(math.pi / 2)
# A difference this many of its standard errors away is past what the
# measure varies: about one in twenty by chance alone.
STANDARD_ERRORS = 2.0
# Earlier runs of the same test it takes to say how far they vary between
# themselves, the one before included.
LEAST_EARLIER = 2


@dataclass(frozen=True)
class Verdict:
    """What a change is, against what the measure varies here."""

    fraction: float          # the change, as a fraction of the figure before
    margin: float            # what it varies, as a fraction: ±margin
    beyond: bool             # past the margin
    basis: str               # "history": earlier runs; "laps": its own laps
    runs: int = 0            # with "history", how many earlier runs


def _median_error(spread: Optional[float], count: int) -> Optional[float]:
    """The relative standard error of a median of `count` values whose
    spread (MAD over median) is `spread`."""
    if spread is None or count < 2:
        return None
    return MEDIAN_ERROR * MAD_TO_SIGMA * spread / math.sqrt(count)


def between_runs(figures: Sequence[float]) -> Optional[float]:
    """How far earlier runs' figures are from each other, as a relative
    standard deviation (from their MAD); None with too few."""
    figures = [f for f in figures if f and f > 0]
    if len(figures) < LEAST_EARLIER:
        return None
    middle = statistics.median(figures)
    deviation = statistics.median(abs(f - middle) for f in figures)
    return MAD_TO_SIGMA * deviation / middle


def judge(now: Optional[float], before: Optional[float],
          now_spread: Optional[float] = None, now_count: int = 0,
          before_spread: Optional[float] = None, before_count: int = 0,
          earlier: Sequence[float] = ()) -> Optional[Verdict]:
    """A figure `now` against `before`, each the median of its laps (their
    spread and count), with `earlier` the same test's figures in this
    machine's history (before included). None when there is nothing to
    measure the change against.

    It takes earlier runs: the laps of one run vary much less than one run
    from the next (the SN850X's sequential read, 0.13 % between its laps;
    the same disk's runs, a few percent apart), and a margin from laps
    alone would call a run's ordinary difference a change. The laps widen
    the margin where they are more scattered than the runs."""
    if not now or not before or before <= 0:
        return None
    runs = between_runs(earlier)
    if runs is None:
        return None
    fraction = now / before - 1
    # A run against another: both vary as much as runs do.
    margin, basis = STANDARD_ERRORS * math.sqrt(2) * runs, "history"
    errors = [_median_error(now_spread, now_count), _median_error(before_spread, before_count)]
    if None not in errors and STANDARD_ERRORS * math.hypot(*errors) > margin:
        margin, basis = STANDARD_ERRORS * math.hypot(*errors), "laps"
    return Verdict(fraction=fraction, margin=margin, beyond=abs(fraction) > margin,
                   basis=basis, runs=len(earlier))
