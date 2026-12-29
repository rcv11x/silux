"""A picture of one of the pieces in its case, in the room the first one was
lit in and by the same torch, to be judged beside it.

    tools/museum/blender.sh tools/museum/render_piece.py --piece disc --out disc.png --device HIP
    tools/museum/blender.sh tools/museum/render_piece.py --piece disc --out disc.png --width 2560 --samples 1024 --noise 0.01

`--eye x y z --look x y z --lens 50` looks from somewhere else, and `--turn 180`
turns the piece round.
"""

import argparse
import importlib
import math
import os
import sys
import warnings

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
warnings.filterwarnings("ignore", category=DeprecationWarning)

import bpy  # noqa: E402
import room as museum  # noqa: E402
import stage  # noqa: E402
import surfaces  # noqa: E402
from pieces.parts import Facing  # noqa: E402

PIECES = (
    "disc",
    "compact_disc",
    "wafer",
    "relay",
    "transistor",
    "mouse",
    "floppies",
    "paper_tape",
    "memory_stick",
    "calculator",
    "modem",
    "microprocessor",
    "graphics_card",
    "suitcase",
    "drum",
    "first_message",
    "watchman",
    "desk",
    "great_machine",
    "great_tapes",
    "tapes_things",
    "valves_things",
    "traces",
    "last_valve",
    # Not in the museum: sketches of what is still in grey, to choose from.
    "great_open",
    "great_glass",
    "tapes_tall",
    "tapes_round",
    "last_heart",
    "last_tube",
    "end_strip",
)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--piece", choices=PIECES, required=True)
    parser.add_argument("--eye", type=float, nargs=3)
    parser.add_argument("--look", type=float, nargs=3)
    parser.add_argument("--lens", type=float)
    parser.add_argument("--turn", type=float, default=0.0, help="degrees; 180, from behind")
    stage.add_arguments(parser)
    args = parser.parse_args(argv)
    piece = importlib.import_module(f"pieces.{args.piece}")
    shot = piece.SHOT

    stage.new_scene(args)
    # What isn't shown in a case stands on the floor, in a room of its own.
    foot = (0.0, 0.0, 0.0 if shot.get("alone") else museum.SHELF)
    if shot.get("alone"):
        # Few lights, and one of them a hand from what it lights: choosing among
        # them drew a wedge of shadow in the lamp's shade.
        bpy.context.scene.cycles.use_light_tree = shot.get("many", False)
        piece.around()
    else:
        of_room = museum.materials(aged=True)
        if "board" in shot:
            of_room["board"] = surfaces.lining("piece board", shot["board"])
        museum.room(of_room)
        museum.neighbours(of_room)
        museum.case(of_room, card=False)
    with Facing(foot, math.radians(args.turn)):
        piece.build(foot)
        # And its company, where it has some: see `showcase.fill`.
        if hasattr(piece, "beside"):
            piece.beside(foot)
    museum.moon(shot["moon"])
    museum.night_sky()
    museum.torch(*shot["torch"], share=shot.get("spill", 0.05), lens=shot.get("lens", True))
    eye, look, lens = shot["cam"]
    focus = args.look or shot["focus"]
    stage.camera(args.eye or eye, args.look or look, args.lens or lens, focus, shot["stop"])
    stage.render(args, shot["exposure"])


if __name__ == "__main__":
    main()
