"""From shot A to shot B, slowly: the video of the display case, one picture
at a time. `video.sh` runs it; this is what Blender does.

Every picture is written as it is finished and never made twice, so a cut
costs only the one that was being made. They don't go in order: first one of
every sixteen, then those in between, and so on, so that whatever there is
in the morning is the whole way from A to B, only less smooth.
"""

import argparse
import hashlib
import json
import os
import pathlib
import sys
import time
import warnings

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
warnings.filterwarnings("ignore", category=DeprecationWarning)

import bpy  # noqa: E402
import machine as desk  # noqa: E402
import room as museum  # noqa: E402
import stage  # noqa: E402
from mathutils import Vector  # noqa: E402
from render_case import SHOTS  # noqa: E402
from shapes import aim  # noqa: E402

COARSEST = 16
PNG_END = b"IEND\xaeB`\x82"


def order(count):
    """Every picture once, the coarsest pass first."""
    done, step = set(), COARSEST
    while step:
        for number in range(0, count, step):
            if number not in done:
                done.add(number)
                yield number
        step //= 2


def finished(path):
    """Whether a picture is there and whole: its last bytes say so."""
    try:
        with path.open("rb") as file:
            file.seek(-len(PNG_END), os.SEEK_END)
            return file.read() == PNG_END
    except OSError:
        return False


def fingerprint(args, count):
    """What the pictures depend on: with other scripts or another size, they
    would be of another video."""
    digest = hashlib.sha256()
    for path in sorted([*HERE.glob("*.py"), HERE / "materials.json"]):
        digest.update(path.read_bytes())
    return {
        "scripts": digest.hexdigest(),
        "width": args.width,
        "samples": args.samples,
        "noise": args.noise,
        "pictures": count,
        "fps": args.fps,
    }


def between(a, b, share):
    if isinstance(a, tuple):
        return tuple(between(x, y, share) for x, y in zip(a, b))
    return a + (b - a) * share


def eased(share):
    """Starts and stops without a jolt."""
    return share**3 * (share * (share * 6 - 15) + 10)


class Way:
    """The camera, the torch and the exposure along the way."""

    def __init__(self, torch):
        self.first, self.last = SHOTS["A"], SHOTS["B"]
        self.torch = torch
        self.scene = bpy.context.scene

    def go(self, share):
        def mixed(key):
            return between(self.first[key], self.last[key], share)

        at, target, lens = mixed("cam")
        eye = self.scene.camera
        eye.location, eye.data.lens = at, lens
        aim(eye, target)
        eye.data.dof.focus_distance = (Vector(mixed("focus")) - Vector(at)).length
        eye.data.dof.aperture_fstop = mixed("stop")
        self.scene.view_settings.exposure = mixed("exposure")

        at, target, watts, _spot, _spill = mixed("torch")
        spill = between(self.first.get("spill", 0.028), self.last.get("spill", 0.028), share)
        for part in self.torch:
            part.location = at
            aim(part, target)
        self.torch[0].data.energy, self.torch[1].data.energy = watts, watts * spill


def clock(seconds):
    hours, minutes = divmod(int(seconds) // 60, 60)
    return f"{hours} h {minutes:02d} min" if hours else f"{minutes} min"


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    stage.add_arguments(parser, width=2560, samples=64)
    parser.add_argument("--seconds", type=float, default=10)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--only", type=int, help="this many pictures and stop, to time them")
    args = parser.parse_args(argv)
    count = round(args.seconds * args.fps) + 1

    folder = pathlib.Path(args.out).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    about, wanted = folder / "video.json", fingerprint(args, count)
    if about.exists():
        if json.loads(about.read_text(encoding="utf-8")) != wanted:
            print(f"{folder} has pictures of another video: choose another folder.", flush=True)
            sys.exit(5)  # what tells `video.sh` that trying again is no use
    else:
        about.write_text(json.dumps(wanted, indent=2) + "\n", encoding="utf-8")

    left = [n for n in order(count) if not finished(folder / f"{n:04d}.png")]
    print(f"{count - len(left)} of {count} pictures were done; {len(left)} to go.", flush=True)
    if not left:
        return

    stage.new_scene(args)
    of_room = museum.materials(aged=True)
    museum.room(of_room)
    museum.neighbours(of_room)
    museum.case(of_room)
    shot = SHOTS["A"]
    desk.machine(desk.materials(aged=True), (0.0, 0.015, museum.SHELF), shot["valves"])
    torch = museum.torch(*shot["torch"], share=shot["spill"])
    museum.moon(shot["moon"])
    museum.night_sky()
    museum.air(shot["air"])
    stage.camera(*shot["cam"], shot["focus"], shot["stop"])
    stage.prepare(args, shot["exposure"])
    scene = bpy.context.scene
    # The scene stays in memory from one picture to the next.
    scene.render.use_persistent_data = True
    way = Way(torch)

    taken = []
    for done, number in enumerate(left[: args.only]):
        began = time.monotonic()
        way.go(eased(number / (count - 1)))
        # The grain changes from one to the next, or it would look like a
        # dirty pane in front of the video.
        scene.cycles.seed = number
        # Under another name until it is whole: a cut never leaves half of one.
        part = folder / f"part-{number:04d}.png"
        scene.render.filepath = str(part)
        bpy.ops.render.render(write_still=True)
        part.replace(folder / f"{number:04d}.png")
        taken.append(time.monotonic() - began)
        # The first one also loads everything: it says nothing of the rest.
        usual = taken[1:][-12:] or taken
        rest = sum(usual) / len(usual) * (len(left) - done - 1)
        end = time.strftime("%a %H:%M", time.localtime(time.time() + rest))
        print(
            f"picture {number:04d}: {taken[-1]:.0f} s. {len(left) - done - 1} left, "
            f"{clock(rest)}: until {end}",
            flush=True,
        )


if __name__ == "__main__":
    main()
