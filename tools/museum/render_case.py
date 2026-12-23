"""The first display case of the museum, rendered in Blender: the picture the
real-time engine has to match. Blender runs it, never Silux:

    tools/museum/blender.sh tools/museum/render_case.py --shot A --out a.png

`--shot`: A, the case from the front; B, close to the keys; C, passing by.
`--aged` puts on the real materials, from `fetch_materials.py`; without it,
everything is in plain grey, to judge the shapes and the light.
`--device HIP` renders on a Radeon; without it, on the processor.
"""

import argparse
import os
import sys
import warnings

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
warnings.filterwarnings("ignore", category=DeprecationWarning)

import machine as desk  # noqa: E402
import room as museum  # noqa: E402
import stage  # noqa: E402

SHOTS = {
    "A": dict(
        cam=((0.17, -1.22, 1.205), (0.012, 0.0, 1.068), 35),
        focus=(0.0, -0.13, 1.0),
        stop=11.0,
        # Held near the camera and wide enough for the whole machine, so that
        # its round edge crosses the glass over it and not beside it. And high
        # enough for no pane to show its lens: lower, the brass cut it in half.
        torch=((-0.50, -1.12, 1.50), (-0.045, 0.0, 0.990), 105, 18, 62),
        spill=0.075,
        valves=0.110,
        moon=2.2,
        air=0.008,
        exposure=1.35,
    ),
    "B": dict(
        cam=((-0.315, -0.470, 1.095), (0.000, 0.060, 1.028), 32),
        focus=(-0.165, -0.095, 0.96),
        stop=3.2,
        torch=((0.50, -0.95, 1.44), (-0.10, -0.04, 0.97), 34, 15, 46),
        valves=0.095,
        moon=1.5,
        air=0.0,
        exposure=1.15,
    ),
    "C": dict(
        cam=((-0.84, -1.56, 1.45), (-0.25, 0.80, 1.17), 28),
        focus=(0, 0, 1.0),
        stop=5.6,
        torch=((-1.95, -0.80, 1.32), (0.03, 0.0, 1.00), 95, 15, 40),
        valves=0.07,
        moon=3.0,
        air=0.018,
        beam=(0.55, 1.55),
        exposure=1.1,
    ),
}


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shot", choices=SHOTS, required=True)
    parser.add_argument("--aged", action="store_true", help="with the real materials")
    stage.add_arguments(parser)
    args = parser.parse_args(argv)
    shot = SHOTS[args.shot]

    stage.new_scene(args)
    of_room = museum.materials(args.aged)
    museum.room(of_room)
    museum.neighbours(of_room)
    museum.case(of_room)
    desk.machine(desk.materials(args.aged), (0.0, 0.015, museum.SHELF), shot["valves"])
    museum.torch(*shot["torch"], share=shot.get("spill", 0.028))
    museum.moon(shot["moon"])
    museum.night_sky()
    if shot["air"]:
        museum.air(shot["air"])
    if shot.get("beam"):
        at, target, _watts, spot, _spill = shot["torch"]
        museum.beam(at, target, spot, *shot["beam"])
    stage.camera(*shot["cam"], shot["focus"], shot["stop"])
    stage.render(args, shot["exposure"])


if __name__ == "__main__":
    main()
