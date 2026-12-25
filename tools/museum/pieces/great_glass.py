"""A sketch of the great machine: behind glass. See `great_sketches`."""

from pieces.great_sketches import around, shot
from pieces.great_sketches import glass_machine as build

SHOT = shot((1.55, -4.70, 1.62), (-0.25, 0.0, 1.30), 26) | {"many": True}

__all__ = ("SHOT", "around", "build")
