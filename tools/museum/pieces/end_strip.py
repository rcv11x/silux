"""A sketch of how it ends: what the round was worth. See `last_sketches`."""

from pieces.great_sketches import shot
from pieces.last_sketches import desk_around as around
from pieces.last_sketches import strip as build

SHOT = shot((0.050, -0.530, 0.340), (0.010, -0.070, 0.010), 40, 1.5)
SHOT |= {"torch": ((-0.9, -1.2, 0.9), (0.0, 0.0, 0.0), 2, 30, 60)}

__all__ = ("SHOT", "around", "build")
