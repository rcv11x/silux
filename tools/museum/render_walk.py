"""The guard's round through the museum in grey boxes, one picture at a time.
`walk.sh` runs it; this is what Blender does.

    tools/museum/blender.sh tools/museum/render_walk.py --out FOLDER --at 5 29 105
    tools/museum/blender.sh tools/museum/render_walk.py --out FOLDER --part 0/3

It is to judge the pace, the sizes and what is seen from where, so it uses
Blender's fast renderer, which needs a graphics card but not HIP. A picture
that is already there isn't made again.
"""

import argparse
import math
import pathlib
import sys
import time
import warnings

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
warnings.filterwarnings("ignore", category=DeprecationWarning)

import bpy  # noqa: E402
import machine as desk  # noqa: E402
import room as display  # noqa: E402
import stage  # noqa: E402
from grey_museum import Museum  # noqa: E402
from mathutils import Euler, Vector  # noqa: E402
from plan import at  # noqa: E402
from render_case import SHOTS  # noqa: E402
from render_video import finished, order  # noqa: E402
from shapes import aim, box, haze  # noqa: E402
from walk import brightness, eased, round_of  # noqa: E402


def fast(args):
    """Blender's fast renderer, for a scene with a lot of small lights."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    eevee = scene.eevee
    eevee.taa_render_samples = args.samples
    eevee.use_raytracing = True
    eevee.ray_tracing_options.resolution_scale = "2"
    eevee.use_fast_gi = True
    eevee.shadow_pool_size = "1024"
    eevee.shadow_resolution_scale = 0.6
    eevee.volumetric_tile_size = "8"
    eevee.volumetric_samples = 48
    eevee.volumetric_end = 26.0
    scene.view_settings.view_transform = "AgX"
    out = scene.render
    out.resolution_x, out.resolution_y = args.width, args.width * 9 // 16
    out.image_settings.file_format, out.image_settings.color_mode = "PNG", "RGB"
    out.image_settings.compression = 15
    out.use_persistent_data = True
    for field in dir(out):
        if field.startswith("use_stamp"):
            setattr(out, field, False)


def first_case(fine=False):
    """The real one; but for a `fine` picture, set for the fast renderer."""
    mats = display.materials(aged=True)
    display.case(mats)
    before = set(bpy.data.objects)
    desk.machine(desk.materials(aged=True), (0.0, 0.015, display.SHELF), 0.110)
    if fine:
        return
    for obj in set(bpy.data.objects) - before:
        if obj.type == "LIGHT":
            # Fifty of them: their light doesn't reach far, nor its shadow.
            obj.data.use_shadow = False
            obj.data.use_custom_distance, obj.data.cutoff_distance = True, 0.9
    for mat in bpy.data.materials:
        if mat.name.startswith(("pane", "valve glass", "valve inside", "foot glass", "big glass")):
            mat.surface_render_method = "BLENDED"


class Torch:
    """The guard's: a round spot with an edge, and what spills round it."""

    def __init__(self):
        self.parts = display.torch((0, 0, 0), (0, 1, 0), 150, 21, 66, share=0.09, lens=False)

    def hold(self, t, eye, heading, tilt, away):
        turned = Euler((math.pi / 2 + tilt, 0, heading - math.pi / 2)).to_matrix()
        # In the left hand, under the eyes, and pointed at what they look at.
        hand = Vector(eye) + turned @ Vector((-0.26, -0.24, -0.10))
        target = Vector(eye) + turned @ Vector((0, 0, -away))
        # Eyes get used to what is far and dark: here, the torch does it.
        watts = 150 * min(max((away / 2.6) ** 1.3, 0.25), 6.0)
        # At the first case, where its two pictures have it.
        there = eased((t - 9.4) / 1.4) * (1 - eased((t - 17.0) / 1.4))
        if there > 0:
            first, last = SHOTS["A"]["torch"], SHOTS["B"]["torch"]
            share = eased((t - 12.2) / 4.0)
            where, to, power = (
                Vector(a).lerp(Vector(b), share) if isinstance(a, tuple) else a + (b - a) * share
                for a, b in zip(first[:3], last[:3])
            )
            hand, target = hand.lerp(where, there), target.lerp(to, there)
            watts += (power - watts) * there
        for part, much in zip(self.parts, (1.0, 0.09)):
            part.location, part.data.energy = hand, watts * much
            aim(part, target)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--samples", type=int, default=12)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--at", type=float, nargs="+", help="only these seconds of the round")
    parser.add_argument("--part", default="0/1", help="which share of the pictures: 0/3, 1/3, 2/3")
    parser.add_argument("--only", type=int, help="this many pictures and stop, to time them")
    parser.add_argument("--save", help="the scene at the first of them, as a .blend")
    parser.add_argument(
        "--fine",
        action="store_true",
        help="the finished museum and not the grey one, with every ray: what the engine is held to",
    )
    parser.add_argument("--device", choices=("CPU", "HIP"), default="CPU")
    parser.add_argument("--noise", type=float, default=0.03)
    args = parser.parse_args(argv)
    folder = pathlib.Path(args.out).resolve()
    folder.mkdir(parents=True, exist_ok=True)

    pictures = round_of(args.fps)
    if args.at:
        wanted = [min(round(t * args.fps), len(pictures) - 1) for t in args.at]
    else:
        share, parts = (int(n) for n in args.part.split("/"))
        wanted = [n for k, n in enumerate(order(len(pictures))) if k % parts == share]
    left = [n for n in wanted if not finished(folder / f"{n:04d}.png")]
    print(f"{len(wanted) - len(left)} of {len(wanted)} pictures were done.", flush=True)
    if not left:
        return

    if args.fine:
        args.textures = args.crop = None
        stage.new_scene(args)
        stage.prepare(args, 0.0)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        fast(args)
    # Hardly any light from everywhere: in the fast one it goes through walls.
    display.night_sky(0.12)
    first_case(args.fine)
    museum, torch = Museum(finished=args.fine), Torch()
    box("air", (28.6, 38.0, 8.2), at(14.0, 18.6, -0.3), haze("air", 0.010, 0.45), 0.0)
    data = bpy.data.cameras.new("eyes")
    data.sensor_width, data.clip_start, data.clip_end = 36.0, 0.03, 80.0
    eyes = bpy.data.objects.new("eyes", data)
    scene = bpy.context.scene
    scene.collection.objects.link(eyes)
    scene.camera = eyes

    taken = []
    for done, number in enumerate(left[: args.only]):
        began = time.monotonic()
        now = pictures[number]
        eye = at(*now["eye"])
        eyes.location, data.lens = eye, now["lens"]
        eyes.rotation_euler = (math.pi / 2 + now["tilt"], 0, now["heading"] - math.pi / 2)
        torch.hold(now["t"], eye, *now["torch"])
        museum.show(now["t"], eye)
        scene.view_settings.exposure = brightness(now["t"])
        part = folder / f"part-{number:04d}.png"
        scene.render.filepath = str(part)
        if args.save and not done:
            bpy.ops.wm.save_as_mainfile(filepath=str(pathlib.Path(args.save).resolve()))
        bpy.ops.render.render(write_still=True)
        part.replace(folder / f"{number:04d}.png")
        taken.append(time.monotonic() - began)
        if done < 3 or done % 50 == 0:
            usual = taken[1:][-40:] or taken
            rest = sum(usual) / len(usual) * (len(left) - done - 1)
            end = time.strftime("%H:%M", time.localtime(time.time() + rest))
            print(
                f"picture {number:04d}: {taken[-1]:.2f} s; {len(left) - done - 1} left, until {end}",
                flush=True,
            )


if __name__ == "__main__":
    main()
