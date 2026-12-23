"""One picture of each material, under the museum's light: a ball and a worked
block, so that a curve, a flat and an edge are all seen.

    tools/museum/blender.sh tools/museum/render_samples.py --material brass --out brass.png
"""

import argparse
import math
import os
import sys
import warnings

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
warnings.filterwarnings("ignore", category=DeprecationWarning)

import room as museum  # noqa: E402
import stage  # noqa: E402
import surfaces  # noqa: E402
from shapes import aim, box, emission, lamp, lathe, material, rod  # noqa: E402

MATERIALS = {
    "painted metal": surfaces.painted_metal,
    "brass": surfaces.brass,
    "bakelite": surfaces.bakelite,
    "wood": surfaces.varnished_wood,
    "marble": surfaces.polished_marble,
    "glass": surfaces.used_glass,
}


def ball(mat, radius, at):
    steps = 48
    outline = []
    for i in range(steps + 1):
        a = -math.pi / 2 + math.pi * i / steps
        outline.append((max(radius * math.cos(a), 0.0), radius * math.sin(a)))
    return lathe("ball", outline, mat, at, steps=96)


def block(mat):
    """A slab with a step, a round hole's rim and soft edges."""
    box("slab", (0.120, 0.070, 0.022), (0.052, -0.012, 0.0), mat, 0.0022, (0, 0, math.radians(-16)))
    box(
        "step",
        (0.070, 0.044, 0.016),
        (0.066, -0.008, 0.022),
        mat,
        0.0018,
        (0, 0, math.radians(-16)),
    )
    lathe(
        "ring",
        [
            (0.0110, 0),
            (0.0170, 0),
            (0.0182, 0.0012),
            (0.0182, 0.0068),
            (0.0168, 0.0082),
            (0.0126, 0.0082),
            (0.0110, 0.0066),
        ],
        mat,
        (0.054, -0.006, 0.038),
        steps=72,
    )


def set_the_light():
    museum.night_sky(0.35)
    # The torch from the left, its spot's edge across the piece.
    museum.torch((-0.52, -0.42, 0.44), (-0.004, 0.0, 0.034), 17, 15, 60)
    # A tall window behind, for the rim and for what the polish reflects.
    window = emission("window", museum.NIGHT, 1.1)
    for x in (0.10, 0.32, 0.54):
        for z in (0.12, 0.40):
            pane = box("window", (0.19, 0.004, 0.25), (x, 0.95, z), window, 0.0)
            pane.visible_diffuse = True
    moon = lamp("AREA", "moon", 1.3, museum.NIGHT, (0.62, 0.62, 0.52), size=0.25)
    aim(moon, (0, 0, 0.03))
    # And a valve somewhere to the right.
    lamp(
        "POINT",
        "valve",
        0.045,
        (1.0, 0.30, 0.055),
        (0.21, -0.11, 0.05),
        seen=True,
        shadow_soft_size=0.012,
    )


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--material", choices=MATERIALS, required=True)
    stage.add_arguments(parser, width=1080, samples=72)
    args = parser.parse_args(argv)

    stage.new_scene(args)
    mat = MATERIALS[args.material]()
    box("table", (3.0, 2.4, 0.02), (0, 0.4, -0.02), material("table", 0.035, 0.42), 0.0)
    if args.material == "glass":
        # A pane on its edge, with brass and marble behind to look at.
        box("pane", (0.30, 0.006, 0.21), (0.012, -0.030, 0.0), mat, 0.0008, (0, 0, math.radians(9)))
        rod(
            "foot", 0.004, 0.32, (0.012, -0.030, 0.003), surfaces.brass(), "X"
        ).rotation_euler.z = math.radians(9)
        ball(surfaces.brass("brass behind"), 0.036, (-0.045, 0.085, 0.036))
        ball(surfaces.bakelite("bakelite behind"), 0.026, (0.055, 0.075, 0.026))
    else:
        ball(mat, 0.047, (-0.052, 0.004, 0.047))
        block(mat)
    set_the_light()
    stage.camera((0.015, -0.42, 0.165), (0.004, 0.0, 0.040), 62, (-0.01, -0.035, 0.045), 9.0)
    stage.render(args, exposure=0.9, square=True)


main()
