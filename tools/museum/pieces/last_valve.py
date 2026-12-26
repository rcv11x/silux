"""What the museum ends in: a valve of the ones that showed numbers, as tall as an
arm, on a processor's legs, and in it, alight, an S. One on each side of the plate
in its middle, for it to be read from any door; it goes round slowly.

`at` is the middle of the top of its block. It faces -Y, and what goes round is in
`turning`.
"""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import add, box, emission, lamp, lathe, lathe_mesh, material, rod, tube

from pieces.great_sketches import shot
from pieces.last_sketches import _block, _stroke
from pieces.parts import outline_plate, rounded

SHOT = shot((0.10, -2.75, 1.62), (0.0, 0.0, 1.42), 28)
# How much bigger than it was drawn, and how high the board is over the block.
BIG, LEGS = 1.50, 0.085
# How far from the plate each S is.
OFF = 0.0125
UPRIGHT = (math.pi / 2, 0, 0)
FIRE = (1.0, 0.30, 0.060)


def around():
    from pieces.last_sketches import desk_around

    desk_around()


def materials():
    return {
        "glass": surfaces.valve_glass("last glass", None, 0.0),
        "gold": surfaces.valve_metal("last gold", (0.95, 0.66, 0.26), 1.0, 0.20),
        "steel": surfaces.valve_metal("last steel", (0.46, 0.46, 0.47), 1.0, 0.28),
        "base": material("last base", (0.012, 0.012, 0.013), 0.16),
        "board": material("last board", (0.0060, 0.0300, 0.0220), 0.26),
        "plate": material("last plate", (0.022, 0.021, 0.021), 0.60, 0.4),
        "mica": material("last mica", (0.42, 0.38, 0.30), 0.22),
        "brass": surfaces.brass("last ring", 0.05),
    }


class Valve:
    def __init__(self, at, fire, k=BIG):
        """`fire`, what the S is made of; `k`, how much bigger than it was drawn."""
        self.at, self.turning, mats = Vector(at), [], materials()
        low = Vector((0, 0, LEGS * k))

        def here(px, py, pz):
            return self.at + low + Vector((px * k, py * k, pz * k))

        def turns(obj):
            self.turning.append(obj)
            return obj

        # What it goes round on, flush with the stone.
        disc = [(0.262 * k, 0.0), (0.262 * k, 0.006), (0.250 * k, 0.010), (0, 0.010)]
        lathe("last disc", disc, mats["brass"], self.at, steps=96)
        # A processor, on its own legs.
        turns(outline_plate("last board", rounded(0.460 * k, 0.460 * k, 0.014 * k, 5), [], 0.014 * k, mats["board"],
                            here(0, 0, -0.014), (0, 0, 0), 0.0020))  # fmt: skip
        leg = lathe_mesh(
            "last leg", [(0.0044 * k, 0.0), (0.0044 * k, -0.003 * k), (0.0024 * k, -0.006 * k), (0.0024 * k, -0.064 * k), (0, -0.0640 * k)],
            mats["gold"], 10)  # fmt: skip
        for i in range(17):
            for j in range(17):
                if max(abs(i - 8), abs(j - 8)) > 5:
                    turns(
                        add(
                            "last leg", leg, None, here((i - 8) * 0.0262, (j - 8) * 0.0262, -0.0140)
                        )
                    )
        for n in range(64):
            a = 2 * math.pi * n / 64
            reach = 0.5 / max(abs(math.cos(a)), abs(math.sin(a)))
            far = min(reach * 0.43, 0.29)
            middle, long = (0.182 + far) / 2, far - 0.182
            turns(box("last trace", (long * k, 0.0022 * k, 0.0008), here(middle * math.cos(a), middle * math.sin(a), 0.0),
                      mats["gold"], 0.0, (0, 0, a)))  # fmt: skip
        foot = [(0.180, 0.0), (0.184, 0.006), (0.184, 0.040), (0.172, 0.052), (0.160, 0.056), (0, 0.056)]  # fmt: skip
        lathe("last foot", [(r * k, h * k) for r, h in foot], mats["base"], here(0, 0, 0), steps=96)
        ring = [(0.1845, 0.016), (0.1870, 0.018), (0.1870, 0.030), (0.1845, 0.032)]
        lathe(
            "last ring", [(r * k, h * k) for r, h in ring], mats["brass"], here(0, 0, 0), steps=96
        )
        # The bell, with the point where its air was taken out.
        wide = 0.156
        bell = [(wide * 0.97, 0.052), (wide, 0.075), (wide, 0.250), (wide, 0.420)]
        bell += [(wide * math.cos(a), 0.420 + wide * 0.92 * math.sin(a)) for a in np.linspace(0.08, 1.44, 22)]  # fmt: skip
        bell += [(0.016, 0.566), (0.010, 0.580), (0.0085, 0.604), (0.004, 0.616), (0, 0.618)]
        lathe(
            "last bell", [(r * k, h * k) for r, h in bell], mats["glass"], here(0, 0, 0), steps=96
        )
        middle = 0.285
        # The plate between both, that hides from each what is behind it: they are close
        # to it, and it is wide enough, for the other not to show until it is seen edge on.
        turns(outline_plate("last plate", rounded(0.236 * k, 0.330 * k, 0.050 * k, 10), [], 0.006 * k, mats["plate"],
                            here(0, 0.003, middle), UPRIGHT, 0.0016)).visible_shadow = False  # fmt: skip
        self.fires = []
        for side in (0, math.pi):
            about = Matrix.Rotation(side, 3, "Z")
            line = []
            for px, pz in _stroke():
                spot = about @ Vector((px * 1.18, -OFF, middle + pz * 1.10))
                line.append(here(*spot))
            self.fires.append(turns(tube("last wire", line, 0.0058 * k, fire, 4)))
            for px, pz in (_stroke()[0], _stroke()[-1]):
                spot = about @ Vector((px * 1.18, -OFF / 2, middle + pz * 1.10))
                turns(
                    rod(
                        "last stay",
                        0.0022 * k,
                        OFF * k,
                        here(*spot),
                        mats["steel"],
                        "Y",
                        0.0005,
                        10,
                    )
                ).rotation_euler = (math.pi / 2, 0, side)
            # A cage of wire before it: what makes the gas light evenly.
            for n in range(9):
                a = math.radians(-150 + n * 15)
                spot = about @ Vector((0.128 * math.cos(a), 0.128 * math.sin(a), middle))
                turns(rod("last cage", 0.00075 * k, 0.360 * k, here(*spot), mats["steel"], "Z", 0.0001, 6))  # fmt: skip
            for n in range(7):
                up, arc = middle - 0.180 + n * 0.060, []
                for a in np.linspace(math.radians(-150), math.radians(-30), 17):
                    arc.append(here(*(about @ Vector((0.128 * math.cos(a), 0.128 * math.sin(a), up)))))  # fmt: skip
                turns(tube("last cage", arc, 0.00075 * k, mats["steel"], 2))
        for up in (middle - 0.190, middle + 0.186):
            leaf = [(0.134 * k, 0.0), (0.134 * k, 0.0022 * k), (0, 0.0022 * k)]
            lathe("last leaf", leaf, mats["mica"], here(0, 0, up), steps=72)
        for n in range(4):
            a = math.radians(45 + 90 * n)
            rod("last post", 0.0032 * k, 0.420 * k, here(0.118 * math.cos(a), 0.118 * math.sin(a), 0.265), mats["steel"], "Z",
                0.0005, 12)  # fmt: skip
        self.middle = here(0, 0, middle)


def build(at):
    x, y, z = at
    _block(at, math.radians(0))
    valve = Valve((x, y, z + 0.84), emission("last fire", FIRE, 26.0))
    lamp("POINT", "S light", 16.0, (1.0, 0.36, 0.09), valve.middle, shadow_soft_size=0.10)
    return valve
