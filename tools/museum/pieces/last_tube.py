"""A sketch of the case of the S: a number tube. See `last_sketches`."""

from pieces.great_sketches import shot
from pieces.last_sketches import around
from pieces.last_sketches import number_tube as build

SHOT = shot((0.62, -2.15, 1.62), (0.0, 0.0, 1.32), 40, 0.7) | {"many": True, "moon": 0.5}
SHOT |= {"torch": ((-0.9, -1.9, 1.9), (0.0, 0.0, 1.3), 36, 30, 80)}

__all__ = ("SHOT", "around", "build")
