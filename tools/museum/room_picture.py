"""A picture in Blender of one of the rooms that go apart, to judge it before its light is
worked out for the engine.

    tools/museum/blender.sh tools/museum/room_picture.py --room street --view window \\
        --out OUT.png --samples 96 --device HIP

`--view` is one of those the room has in its `VIEWS`, or several with commas, and `all` draws
every one of them, with its name before the end of OUT's.
"""

import argparse
import importlib
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.dont_write_bytecode = True

import bpy  # noqa: E402
import room as display  # noqa: E402
import stage  # noqa: E402
from plan import at  # noqa: E402
from room_to_engine import ROOMS  # noqa: E402
from shapes import aim, lamp  # noqa: E402


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    stage.add_arguments(parser)
    parser.add_argument("--room", choices=ROOMS, required=True)
    parser.add_argument("--view", default="all")
    parser.add_argument("--exposure", type=float, default=2.4)
    parser.add_argument("--torch", type=float, default=0.0, help="watts of the guard's torch")
    args = parser.parse_args(argv)
    stage.new_scene(args)
    display.night_sky(0.35)
    room = importlib.import_module(f"{args.room}_room")
    room.build()
    # What lights it from outside of it, if it isn't its own: see `gallery_room.py`.
    getattr(room, "around", lambda: None)()
    if room.MOONLIT:
        # As it comes into the museum: see `grey_museum._moon`.
        display.moon(2.6, 38, 20)
    out = pathlib.Path(args.out)
    views = room.VIEWS if args.view == "all" else {k: room.VIEWS[k] for k in args.view.split(",")}
    torch = None
    if args.torch:
        torch = lamp("SPOT", "torch", args.torch, (1.0, 0.93, 0.82), (0, 0, 0), spot_size=0.40, spot_blend=0.5, shadow_soft_size=0.02)  # fmt: skip
    for name, (eye, look, lens) in views.items():
        eye, look = at(*eye), at(*look)
        if torch:
            torch.location = eye[0], eye[1], eye[2] - 0.22
            aim(torch, look)
        for old in [obj for obj in bpy.data.objects if obj.type == "CAMERA"]:
            bpy.data.objects.remove(old)
        stage.camera(eye, look, lens, look, 8.0)
        args.out = str(out.with_name(f"{out.stem}-{name}{out.suffix}"))
        stage.render(args, args.exposure)


if __name__ == "__main__":
    main()
