"""One valve, close up, with its real materials: the piece the camera sees
most.

    tools/museum/blender.sh tools/museum/render_valve.py --out valve.png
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
import valve as one  # noqa: E402
from shapes import aim, box, emission, lamp, lathe, rod  # noqa: E402


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    stage.add_arguments(parser, width=1280, samples=96)
    parser.add_argument("--tall", action="store_true", help="a square picture")
    args = parser.parse_args(argv)

    stage.new_scene(args)
    mats = one.materials()
    deck = surfaces.brushed_aluminium("deck")
    box("deck", (0.60, 0.30, 0.004), (0.02, 0.06, -0.004), deck, 0.0010)
    for x, y, turn in (
        (0.0, 0.0, 0.22),
        (0.078, 0.052, 0.9),
        (0.152, 0.100, 0.1),
        (-0.092, 0.094, 0.5),
    ):
        lathe(
            "socket",
            [
                (0.0300, 0),
                (0.0300, 0.0018),
                (0.0285, 0.0026),
                (0.0225, 0.0030),
                (0.0215, 0.0050),
                (0.0, 0.0050),
            ],
            mats["bakelite"],
            (x, y, 0.0),
            steps=96,
        )
        for side in (-1, 1):
            rod(
                "screw",
                0.0022,
                0.0016,
                (x + side * 0.0262, y, 0.0032),
                mats["brass"],
                "Z",
                0.0004,
                24,
            )
        # The name a little to the left: the torch shines on the glass right of
        # the middle, and its two reflections would fall on the figures.
        one.valve(mats, (x, y, 0.0050), turn=turn, watts=0.050, facing=math.radians(-116))

    museum.night_sky(0.07)
    # The torch, from the left and well to one side: a glancing light finds
    # the dust and leaves the glass clear.
    # Its lens is left out: on so small a glass it is only white dots, and
    # nobody can tell what they are.
    museum.torch((-0.42, -0.26, 0.22), (-0.006, 0.0, 0.060), 8, 20, 60, lens=False)
    # Tall windows: their long reflections are what says it is glass.
    window = emission("window", museum.NIGHT, 0.85)
    for x, y, turn in ((0.62, 0.30, -62), (0.80, -0.06, -86), (-0.70, 0.62, 48)):
        for up in (-0.02, 0.25):
            box("window", (0.17, 0.004, 0.24), (x, y, up), window, 0.0, (0, 0, math.radians(turn)))
    moon = lamp("AREA", "moon", 0.55, museum.NIGHT, (0.36, 0.42, 0.34), size=0.20)
    aim(moon, (0, 0, 0.06))
    # The panes over the room: what the silvered tops have to look at.
    for x in (-0.34, 0.0, 0.34):
        pane = box("skylight", (0.22, 0.46, 0.004), (x, 0.10, 0.80), window, 0.0)
        pane.visible_diffuse = pane.visible_camera = False
    # The room, far behind and out of focus: the wall by the moon, the way
    # out and the tape cabinets' lamps.
    box(
        "wall", (6.0, 0.02, 3.0), (0.6, 3.0, -0.9), surfaces.scanned("wall", "grey_plaster_02"), 0.0
    )
    far = lamp("AREA", "far moon", 2.2, museum.NIGHT, (2.6, 1.3, 1.1), size=0.5)
    aim(far, (1.1, 3.0, 0.2))
    sign = emission("sign", (0.02, 0.80, 0.24), 1.3)
    box("sign", (0.18, 0.004, 0.065), (0.06, 2.6, 0.31), sign, 0.0)
    lamp("POINT", "sign glow", 0.22, (0.03, 1.0, 0.30), (0.06, 2.5, 0.28), shadow_soft_size=0.05)
    standby = emission("standby", (1.0, 0.42, 0.07), 6.0)
    for x, up in ((0.62, 0.30), (0.70, 0.30), (1.12, 0.30), (1.20, 0.30), (1.62, 0.30)):
        box("standby", (0.012, 0.004, 0.012), (x, 2.4, up), standby, 0.0)

    stage.camera((-0.060, -0.332, 0.108), (0.024, 0.0, 0.0680), 41.5, (0.0, -0.020, 0.070), 7.1)
    stage.render(args, exposure=1.0, square=args.tall)


main()
