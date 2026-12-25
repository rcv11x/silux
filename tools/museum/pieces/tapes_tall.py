"""A sketch of the tape cabinets: with their columns. See `great_sketches`."""

from pieces.great_sketches import around, shot
from pieces.great_sketches import tall_tapes as build

SHOT = shot((1.30, -3.40, 1.58), (-0.10, 0.0, 1.02), 27) | {"many": True}

__all__ = ("SHOT", "around", "build")
