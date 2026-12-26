"""What each thing in a case does while it is plugged in, and when: they wake up as the
guard comes by. The disc gets up to speed, the relay shuts and lets go, the card's fan
turns, and the modem talks to somebody.

`showcase.fill` gives what a case has in it, and `wake` tells each part how it moves: a
turn that never stops, a track of `moves.py`, or how its lamp comes and goes. What moves
a lot has somewhere still beside it: the transistor, the mouse, the discs and the first
microprocessor stay as they are.

    ../museo/blender/blender-5.2.6-linux-x64/5.2/python/bin/python3.13 tools/museum/alive.py

checks the tracks, with no Blender.
"""

import math
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import moves  # noqa: E402

# When each is looked at, in seconds of the round (`walk.LOOKS`), and how long before
# that it wakes up.
SEEN = {21: 19.6, 25: 51.0, 32: 88.6, 35: 91.5}
BEFORE = 2.2
# What turns: which parts, the one whose middle and axis they turn by, how many radians a
# second and whether it is still until somebody comes.
TURNS = {
    25: (("plate", "plate rim", "oxide", "clamp", "hub", "spindle", "centre"), "plate", 3.6, True),
    32: (("fan hub", "fan blade", "fan word", "fan glue"), "fan hub", 7.5, True),
    35: (("wafer", "wafer edge", "wafer back", "mark"), "wafer", 0.10, False),
    22: (("pin wheel", "pin", "roller", "roller cap"), None, 0.9, False),
}
# The relay: how far its plate swings, how often it shuts and for how long.
SWING, EVERY, SHUT = math.radians(3.0), 3.7, 1.15


def shutting(rate=60.0):
    """How shut the relay is at each moment of `EVERY` seconds, from nought to one: it
    goes at once, knocks and settles; and lets go a little slower."""
    now = np.arange(round(rate * EVERY)) / rate
    begins = 0.4
    gone, back = now - begins, now - begins - SHUT
    shut = np.clip(gone / 0.030, 0, 1) ** 2
    knock = 0.16 * np.exp(-np.maximum(gone - 0.030, 0) / 0.022) * np.abs(np.sin(np.maximum(gone - 0.030, 0) * 95)) * (gone > 0.030)  # fmt: skip
    opened = np.clip(back / 0.055, 0, 1)
    rebound = 0.10 * np.exp(-np.maximum(back - 0.055, 0) / 0.035) * np.abs(np.sin(np.maximum(back - 0.055, 0) * 60)) * (back > 0.055)  # fmt: skip
    return np.clip((shut - knock) * (1 - opened) + rebound, 0, 1)


def hinged(tracks, pivot, axis, angle, starts):
    """Something that swings with the relay round one of its points."""
    turns = moves.about(axis, -angle * shutting())
    return tracks.add(pivot, starts, 60.0, turns, [(0, 0, 0)], again=True)


def lifted(tracks, up, starts):
    """And what it pushes."""
    way = np.asarray(up, dtype=np.float64)
    return tracks.add((0, 0, 0), starts, 60.0, [(0, 0, 0, 1)], shutting()[:, None] * way, again=True)  # fmt: skip


def _named(made, names):
    from showcase import plain

    return [obj for obj in made if plain(obj.name) in names]


def _turning(number, made, since):
    """Each part of what turns, by the same point and axis for them to be one thing."""
    from mathutils import Vector

    names, middle, speed, sleeps = TURNS[number]
    start = since if sleeps else -1e4
    for obj in _named(made, names):
        axle = _named(made, (middle,))[0] if middle else obj
        way = axle.rotation_euler.to_matrix() @ Vector((0, 0, 1))
        obj["spin"] = [*axle.location, *way, speed, start]


def _relay(museum, made, since):
    """The plate goes to the pole, its arm lifts the card, and the card, the long
    springs. Its own directions come from the core, that lies along it."""
    from mathutils import Vector

    core, plate = _named(made, ("core",))[0], _named(made, ("armature",))[0]
    pole = _named(made, ("pole",))[0]
    along = (pole.matrix_world.translation - core.matrix_world.translation).normalized()
    up = Vector((0, 0, 1))
    across = up.cross(along)
    # It hangs from its lower end, a hair away from the pole.
    hinge = plate.matrix_world @ Vector((-0.0034, 0, 0.002))
    swings = hinged(museum.tracks, hinge, across, SWING, since)
    for obj in _named(made, ("armature", "arm", "stop")):
        obj["track"] = swings
    rise = lifted(museum.tracks, up * 0.0036, since)
    for obj in _named(made, ("card",)):
        obj["track"] = rise
    # The long springs bend from the pile: as stiff as they are, a turn round it will do.
    springs = _named(made, ("spring",))
    long = [obj for obj in springs if _reach(obj, along) > 0.165]
    pile = _named(made, ("clamp",))[0].matrix_world.translation
    root = pile + along * 0.024
    bends = hinged(museum.tracks, root, across, 0.0036 / 0.105, since)
    for obj in long:
        obj["track"] = bends


def _reach(obj, along):
    points = [obj.matrix_world @ v.co for v in obj.data.vertices]
    far = [p.dot(along) for p in points]
    return max(far) - min(far)


def _blinking(made, name, told, colour=None):
    """A lamp of its own for that part, that comes and goes: see `great_machine.tell`."""
    from pieces.great_machine import tell
    from shapes import emission

    for obj in _named(made, (name,)):
        if colour:
            obj.data.materials[0] = emission(f"alive {name}", colour, 5.0)
        tell(obj, told)


def wake(museum, number, made):
    """`made`, what is in that case."""
    import bpy
    from grey_museum import MACHINE_STARTS

    # Until then, all that has just been made says it is at nought.
    bpy.context.view_layer.update()
    since = SEEN.get(number, 0.0) - BEFORE
    if number in TURNS:
        _turning(number, made, since)
    if number == 21:
        _relay(museum, made, since)
    # Counted from when the great machine starts, that is before any of these is seen.
    if number == 31:
        data = [obj for obj in _named(made, ("pilot",)) if "off" in obj.data.materials[0].name]
        _blinking(data, "pilot", (68.0 - MACHINE_STARTS, 3.0, 0.31), (1.0, 0.24, 0.06))
    if number == 33:
        _blinking(made, "led", (68.0 - MACHINE_STARTS, 3.0, 0.77))


def check():
    """The relay ends as it begins, never goes through its pole, and it shuts once each
    time and well apart from the next."""
    way = shutting()
    assert way[0] == 0 and way[-1] < 0.02, "it doesn't end as it begins"
    assert way.min() >= 0 and way.max() <= 1, "it goes too far"
    shut = (way > 0.5).astype(int)
    assert np.sum(np.diff(shut) == 1) == 1, "it shuts more than once"
    assert 0.9 < np.sum(shut) / 60 < 1.4, "it isn't shut for long enough to be seen"
    tracks = moves.Tracks()
    n = hinged(tracks, (0, 0, 0), (0, 1, 0), SWING, 3.0)
    told, poses = tracks.packed()
    assert told[n][7] == 1 and len(poses) == round(60 * EVERY)
    turned = 2 * np.degrees(np.arcsin(np.abs(poses[:, 1])))
    assert abs(turned.max() - math.degrees(SWING)) < 0.05, "the plate doesn't get there"
    print("the relay shuts and lets go, and begins again where it was")


if __name__ == "__main__":
    check()
