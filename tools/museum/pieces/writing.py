"""What somebody wrote by hand on a label: letters as strokes of a pen, no two of
them alike. Only the ones the pieces need."""

import math

import bpy
from mathutils import Vector

# Each letter, its strokes as points from (0, 0), its lower left, to (1, 1).
# Capitals, as on any label.
STROKES = {
    "A": [[(0, 0), (0.45, 1), (0.9, 0)], [(0.18, 0.36), (0.74, 0.38)]],
    "B": [
        [(0.05, 0), (0.08, 1)],
        [(0.05, 0.98), (0.55, 0.95), (0.62, 0.72), (0.12, 0.53)],
        [(0.12, 0.53), (0.7, 0.46), (0.72, 0.12), (0.04, 0.01)],
    ],
    "C": [[(0.80, 0.82), (0.48, 1.0), (0.10, 0.72), (0.08, 0.28), (0.44, 0.0), (0.84, 0.18)]],
    "D": [
        [(0.08, 0), (0.10, 1)],
        [(0.02, 0.98), (0.62, 0.86), (0.80, 0.45), (0.52, 0.06), (0.0, 0.0)],
    ],
    "E": [[(0.74, 0.98), (0.10, 0.96), (0.08, 0.02), (0.78, 0.0)], [(0.10, 0.50), (0.60, 0.53)]],
    "G": [
        [
            (0.80, 0.84),
            (0.46, 1.0),
            (0.10, 0.70),
            (0.10, 0.26),
            (0.46, 0.0),
            (0.80, 0.16),
            (0.82, 0.44),
            (0.48, 0.44),
        ]
    ],
    "H": [[(0.08, 1), (0.06, 0)], [(0.72, 1), (0.74, 0)], [(0.08, 0.50), (0.72, 0.53)]],
    "I": [[(0.12, 1), (0.10, 0)]],
    "J": [[(0.55, 1), (0.56, 0.24), (0.32, 0.0), (0.04, 0.16)]],
    "K": [[(0.10, 1), (0.08, 0)], [(0.70, 0.98), (0.14, 0.44), (0.74, 0.0)]],
    "L": [[(0.10, 1), (0.08, 0.02), (0.68, 0.0)]],
    "M": [[(0.02, 0), (0.12, 1), (0.42, 0.34), (0.74, 1.0), (0.84, 0)]],
    "N": [[(0.04, 0), (0.08, 1), (0.74, 0.02), (0.78, 1.02)]],
    "O": [
        [
            (0.44, 1.0),
            (0.10, 0.74),
            (0.08, 0.26),
            (0.42, 0.0),
            (0.80, 0.28),
            (0.78, 0.76),
            (0.42, 1.0),
        ]
    ],
    "P": [[(0.06, 0), (0.09, 1)], [(0.04, 0.97), (0.62, 0.92), (0.66, 0.60), (0.10, 0.46)]],
    "R": [
        [(0.06, 0), (0.09, 1)],
        [(0.04, 0.97), (0.60, 0.92), (0.62, 0.62), (0.10, 0.50), (0.78, 0.0)],
    ],
    "S": [
        [
            (0.72, 0.86),
            (0.40, 1.0),
            (0.10, 0.80),
            (0.24, 0.56),
            (0.62, 0.42),
            (0.70, 0.14),
            (0.36, 0.0),
            (0.04, 0.12),
        ]
    ],
    "T": [[(0.0, 0.97), (0.80, 1.0)], [(0.40, 0.98), (0.38, 0.0)]],
    "U": [[(0.08, 1), (0.10, 0.24), (0.40, 0.0), (0.70, 0.22), (0.74, 1.0)]],
    "X": [[(0.02, 1), (0.76, 0.0)], [(0.74, 1.0), (0.0, 0.02)]],
    "0": [
        [
            (0.38, 1.0),
            (0.08, 0.66),
            (0.10, 0.22),
            (0.36, 0.0),
            (0.66, 0.34),
            (0.64, 0.78),
            (0.34, 1.0),
        ]
    ],
    "1": [[(0.10, 0.80), (0.28, 0.98)], [(0.28, 1.0), (0.27, 0.5), (0.25, 0.0)]],
    "2": [[(0.06, 0.76), (0.34, 1.0), (0.62, 0.74), (0.40, 0.38), (0.02, 0.02), (0.72, 0.0)]],
    "3": [
        [
            (0.06, 0.90),
            (0.50, 0.98),
            (0.56, 0.70),
            (0.22, 0.54),
            (0.62, 0.40),
            (0.56, 0.06),
            (0.04, 0.08),
        ]
    ],
    "4": [[(0.46, 1.0), (0.02, 0.32), (0.74, 0.34)], [(0.52, 0.62), (0.50, 0.0)]],
    "5": [
        [
            (0.64, 0.98),
            (0.14, 0.96),
            (0.10, 0.58),
            (0.52, 0.60),
            (0.64, 0.26),
            (0.34, 0.0),
            (0.02, 0.12),
        ]
    ],
    "6": [
        [
            (0.56, 1.0),
            (0.16, 0.58),
            (0.10, 0.18),
            (0.38, 0.0),
            (0.62, 0.24),
            (0.42, 0.48),
            (0.12, 0.30),
        ]
    ],
    "7": [[(0.02, 0.97), (0.68, 1.0), (0.24, 0.0)], [(0.20, 0.50), (0.56, 0.52)]],
    "8": [
        [
            (0.40, 0.54),
            (0.10, 0.76),
            (0.36, 1.0),
            (0.60, 0.78),
            (0.10, 0.28),
            (0.34, 0.0),
            (0.64, 0.24),
            (0.38, 0.55),
        ]
    ],
    "9": [[(0.60, 0.74), (0.32, 0.52), (0.08, 0.76), (0.34, 1.0), (0.62, 0.78), (0.52, 0.0)]],
    ".": [[(0.10, 0.04), (0.16, 0.0)]],
    ",": [[(0.14, 0.06), (0.06, -0.16)]],
    "-": [[(0.06, 0.46), (0.52, 0.49)]],
    "/": [[(0.0, -0.05), (0.52, 1.05)]],
    "º": [[(0.22, 1.0), (0.06, 0.84), (0.22, 0.68), (0.38, 0.86), (0.22, 1.0)]],
}
NARROW = {"I": 0.34, "1": 0.56, ".": 0.34, ",": 0.30, "-": 0.66, "/": 0.62, "º": 0.50, "J": 0.72}


def written(line, size, mat, place, start, rng, pen=0.00022, slant=0.10):
    """`line`, its letters `size` tall, from `start`: `place` says where a point
    of the label, across and up, is in the scene, and how far off it: a pen
    leaves its ink on top. `pen`, half as wide as its stroke."""
    x, y = start
    for letter in line:
        if letter == " ":
            x += size * 0.55
            continue
        tall, lift = size * rng.uniform(0.92, 1.06), size * rng.normal(0, 0.030)
        lean = slant + rng.normal(0, 0.035)
        for stroke in STROKES[letter]:
            points = []
            for px, py in stroke:
                px, py = px + rng.normal(0, 0.028), py + rng.normal(0, 0.024)
                across = x + (px * 0.80 + py * lean) * tall
                points.append(place(across, y + lift + py * tall))
            _stroke(points, mat, pen * rng.uniform(0.85, 1.15))
        x += size * (NARROW.get(letter, 0.94) + 0.06 + rng.normal(0, 0.03))
    return x


def underlined(long, mat, place, start, rng, pen=0.00022):
    x, y = start
    points = [
        place(x + long * k / 6, y + long * 0.006 * math.sin(k * 1.1) + rng.normal(0, long * 0.004))
        for k in range(7)
    ]
    _stroke(points, mat, pen)


def _stroke(points, mat, pen):
    curve = bpy.data.curves.new("stroke", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", pen, 1
    curve.resolution_u, curve.use_fill_caps = 6, True
    line = curve.splines.new("BEZIER")
    line.bezier_points.add(len(points) - 1)
    for k, (point, at) in enumerate(zip(line.bezier_points, points)):
        point.co = Vector(at)
        point.handle_left_type = point.handle_right_type = "AUTO"
        # The pen comes down and goes up: thinner at both ends.
        point.radius = 0.55 if k in (0, len(points) - 1) else 1.0
    curve.materials.append(mat)
    obj = bpy.data.objects.new("stroke", curve)
    bpy.context.collection.objects.link(obj)
