"""What the charts draw, kept apart from the widgets that draw it."""

from __future__ import annotations

from typing import NamedTuple, Optional


class Series(NamedTuple):
    """What a chart draws: one quantity, of one thing, in one unit.

    `key` says what and of what, raw ("gpu:0000:00:02.0/power"); `unit` is
    one of `model.PLAUSIBLE`, and `ceiling` lowers its top where the thing
    itself says it (a link's speed). Inicio's GPU chart drew megahertz over
    percentages when a sample came without usage: a chart never draws one
    series over another.
    """

    key: str
    unit: str
    ceiling: Optional[float] = None
