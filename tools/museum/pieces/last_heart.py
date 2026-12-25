"""A sketch of the case of the S: a processor in the air. See `last_sketches`."""

from pieces.great_sketches import shot
from pieces.last_sketches import around
from pieces.last_sketches import heart as build

SHOT = shot((0.62, -2.15, 1.66), (0.02, 0.0, 1.40), 40, 0.7) | {"many": True, "moon": 0.5}
SHOT |= {"torch": ((-0.9, -1.9, 1.9), (0.0, 0.0, 1.4), 60, 30, 80)}

__all__ = ("SHOT", "around", "build")
