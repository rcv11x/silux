"""One of the rooms that go apart from the rest of the museum, out of Blender for the engine:
its shapes and their light, worked out with nothing else there. It takes minutes, and not
the hour of all of it.

    tools/museum/blender.sh tools/museum/room_to_engine.py --room street \\
        --out ../museo/calle --samples 256 --device HIP

It leaves the same two files as `museum_to_engine.py`, with only what is the room's own, for
`pack_museum.py` to put them with the rest. Whatever is worked out is kept as it ends, as
there: see `passes.py`.
"""

import argparse
import contextlib
import importlib
import json
import pathlib
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.dont_write_bytecode = True

import bpy  # noqa: E402
import museum_to_engine as whole_one  # noqa: E402
import numpy as np  # noqa: E402
import room as display  # noqa: E402
import stage  # noqa: E402
from passes import Passes  # noqa: E402

ROOMS = ("street", "servers", "stairs", "baths", "hall", "gallery", "front", "yard", "helsinki")
# What the great museum has and none of these does, for `collect` not to look for it.
NOTHING = SimpleNamespace(object=None)
BARE = SimpleNamespace(
    labels=(), sparks=(), drop=None, shade=None, cards=NOTHING, splinters=NOTHING,
    turning=(), reels=(), blades=(), valve=True,
)  # fmt: skip


@contextlib.contextmanager
def lit_by(switched, these):
    """With only the lamps, and what shines, that go by one of those names; or with all but
    them."""
    out = []
    for obj in bpy.data.objects:
        gives = obj.type == "LIGHT" or (obj.type == "MESH" and obj.material_slots and _glows(obj))
        if gives and obj.name.startswith(switched) != these and not obj.hide_render:
            obj.hide_render = True
            out.append(obj)
    try:
        yield
    finally:
        for obj in out:
            obj.hide_render = False


def light(found, samples, passes, switched=()):
    """What falls on everything, of what is always lit and of what goes by one of the names
    in `switched`, a share of the shapes at a time."""
    objects = [obj for obj, _name, _s in found if not _glows(obj)]
    sizes = [len(obj.data.loops) for obj in objects]
    every = [np.ones(len(obj.data.polygons), dtype=bool) for obj in objects]
    lit = [None] * len(objects)
    later = [np.zeros((size, 3), dtype=np.float32) for size in sizes]
    began = time.monotonic()
    parts = whole_one.shares(sizes)
    for k, some in enumerate(parts):
        one = whole_one.Whole(objects, passes, [of & (n in some) for n, of in enumerate(every)])
        whole_one._painted_over(one.whole.data)
        for name, into, these in (("room", lit, False), ("later", later, True)):
            if these and not switched:
                continue
            with lit_by(switched, these) if switched else contextlib.nullcontext():
                parts_of_it = one.kept(f"{name}-{k}", samples, {"DIRECT", "INDIRECT"})
            for n in some:
                into[n] = parts_of_it[n]
        one.close()
        print(f"{k + 1} of {len(parts)}: {time.monotonic() - began:.0f} s", flush=True)
    told = {}
    for obj, steady, other in zip(objects, lit, later, strict=True):
        points, normals, _face = whole_one._corners(obj.data)
        nothing = np.zeros_like(steady)
        told[obj.name] = tuple(whole_one.healed(points, normals, (steady, other, nothing)))
    return told


def _glows(obj):
    nodes = obj.data.materials[0].node_tree.nodes
    return any(node.type == "EMISSION" for node in nodes)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    stage.add_arguments(parser, samples=192)
    parser.add_argument("--room", choices=ROOMS, required=True)
    args = parser.parse_args(argv)
    folder = pathlib.Path(args.out).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    stage.new_scene(args)
    display.night_sky(0.12)
    began = time.monotonic()
    room = importlib.import_module(f"{args.room}_room")
    room.build()
    bpy.context.view_layer.update()
    # Where a shadow has an edge that its corners have to tell.
    whole_one.FINE.update(getattr(room, "FINE", {}))
    found = whole_one.collect(BARE)
    # From now on nothing is its own: what lights it from outside, and the moon as it comes
    # into the museum (`grey_museum._moon`).
    getattr(room, "around", lambda: None)()
    if room.MOONLIT:
        display.moon(2.6, 38, 20)
    corners = sum(len(obj.data.loops) for obj, _name, _s in found)
    print(f"{len(found)} shapes, {corners} corners: {time.monotonic() - began:.0f} s", flush=True)
    stage.prepare(args, 0.0)
    bpy.context.scene.cycles.use_denoising = False
    passes = Passes(folder)
    # What has a switch of its own: see `pilots.rs`.
    switch, switched = getattr(room, "SWITCHED", (0, ()))
    lit = light(found, args.samples, passes, switched)
    data, about = whole_one.arrays(found, lit, {})
    for shape in about:
        shape["room"] = switch
        shape["switch"] = switch if shape["name"].startswith(switched or ("-",)) else 0
    np.savez(folder / "museum.npz", **data)
    told = {"shapes": about, "room": args.room}
    (folder / "museum.json").write_text(json.dumps(told) + "\n", encoding="utf-8")
    passes.over()
    size = (folder / "museum.npz").stat().st_size / 1e6
    print(f"museum.npz: {size:.0f} MB, {time.monotonic() - began:.0f} s", flush=True)


if __name__ == "__main__":
    main()
