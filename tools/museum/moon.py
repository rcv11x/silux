"""The side of the moon that is seen from here, out of NASA's map of all of it:
full and with its north up, as a newspaper prints it, or as it is in the sky at
three in the morning. `materials.json` says whose the map is and its conditions.
"""

import math
import pathlib

import numpy as np

CHART = pathlib.Path(__file__).resolve().parents[3] / "museo/texturas/moon/lroc_color_2k.jpg"
# A day before it is full: how far the sun is from being behind whoever looks.
# And how its north leans to the right by then, from the latitude of Madrid and
# as high as the museum has it.
BEFORE, LEANS = math.radians(12), math.radians(59)


def chart():
    """The map's colours, linear, its first row the lowest: the south."""
    import bpy

    if not CHART.exists():
        raise FileNotFoundError(f"no {CHART}: run fetch_materials.py")
    image = bpy.data.images.load(str(CHART))
    image.colorspace_settings.name = "Non-Color"
    wide, high = image.size
    values = np.empty(wide * high * 4, dtype=np.float32)
    image.pixels.foreach_get(values)
    bpy.data.images.remove(image)
    values = values.reshape(high, wide, 4)[:, :, :3]
    return np.where(values <= 0.04045, values / 12.92, ((values + 0.055) / 1.055) ** 2.4)


def near_side(colours, side, before=0.0, leans=0.0):
    """A square of `side` points with the disc from edge to edge, its first row
    the lowest. Past the disc its edge goes on, for nothing dark to creep in
    from outside when it is seen small."""
    across = (np.arange(side) + 0.5) / side * 2 - 1
    x, y = np.meshgrid(across, across)
    far = np.maximum(np.hypot(x, y), 1e-6)
    kept = np.minimum(far, 0.995) / far
    x, y = x * kept, y * kept
    c, s = math.cos(leans), math.sin(leans)
    x, y = x * c - y * s, x * s + y * c
    z = np.sqrt(np.maximum(1 - x * x - y * y, 0))
    # Its east, where the Sea of Crises is, is on the right.
    east, north = np.arctan2(x, z), np.arcsin(np.clip(y, -1, 1))
    high, wide = colours.shape[:2]
    column = (east / (2 * math.pi) + 0.5) * wide - 0.5
    row = np.clip((north / math.pi + 0.5) * high - 0.5, 0, high - 1.001)
    left, low = np.floor(column).astype(int), np.floor(row).astype(int)
    a, b = (column - left)[:, :, None], (row - low)[:, :, None]
    found = (colours[low, left % wide] * (1 - a) + colours[low, (left + 1) % wide] * a) * (
        1 - b
    ) + (colours[low + 1, left % wide] * (1 - a) + colours[low + 1, (left + 1) % wide] * a) * b
    # Its dust sends light back to where it comes from: full, it is as bright at
    # its edge as in its middle (Lommel and Seeliger). It grows from the right.
    sun = np.maximum(x * math.sin(before) + z * math.cos(before), 0)
    return found * (2 * sun / np.maximum(sun + z, 1e-6))[:, :, None]
