"""The body of the guard, that is only ever seen in what reflects. It is out of MakeHuman's own
mesh and of its features, that are CC0: a man of some fifty years, out of six that the program
has in the middle of what it knows, from three parts of the world, and then with a jaw, a nose
and a belly of his own. Nobody was looked at. Here it is read, given its size and put in a pose.
No Blender.

    python3 tools/museum/guard_body.py [FOLDER]      checks it

It is told from between their feet: X to their right, Y ahead and Z up, in metres.
"""

import json
import math
import pathlib
import sys

import numpy as np
from guard_palm import longer

HERE = pathlib.Path(__file__).resolve().parent
# Where `fetch_materials.py` leaves it.
FOLDER = HERE.parents[2] / "museo" / "guardia" / "bajado"
# How high their eyes are, as `museum.py` walks; and how thick the soles of their shoes are.
EYES, SOLES = 1.62, 0.026
# How far behind where the fingers come apart the knuckles are.
KNUCKLE = 0.017
# Twenty five is young for MakeHuman, and ninety old.
AGE = {"young": 0.60, "old": 0.40}
FROM = {"caucasian": 0.60, "african": 0.20, "asian": 0.20}
FEATURES = {
    **{f"{of}-male-{age}": a * b for of, a in FROM.items() for age, b in AGE.items()},
    # A little heavy, and not from any gym.
    **{f"universal-male-{age}-averagemuscle-maxweight": 0.26 * b for age, b in AGE.items()},
    **{f"universal-male-{age}-maxmuscle-averageweight": 0.06 * b for age, b in AGE.items()},
    # Of shoulders as wide as anybody's, for the padding of a coat goes over them: any wider, and
    # his head looked like that of someone else. And with a belly over his belt.
    "torso-scale-depth-incr": 0.16,
    "stomach-pregnant-incr": 0.20,
    "stomach-tone-decr": 0.50,
    "neck-scale-horiz-incr": 0.26,
    "neck-scale-depth-incr": 0.26,
    "neck-scale-vert-decr": 0.25,
    "neck-double-incr": 0.30,
    # A wide jaw, going soft.
    "head-age-incr": 0.36,
    "head-fat-incr": 0.24,
    "head-rectangular": 0.12,
    "chin-width-incr": 0.20,
    "chin-bones-incr": 0.22,
    "chin-prominent-incr": 0.24,
    "chin-jaw-drop-incr": 0.22,
    "chin-height-incr": 0.14,
    # Brows that weigh, and tired eyes under them; the right one closes a little more.
    "eyebrows-trans-forward": 0.22,
    "eyebrows-trans-down": 0.24,
    "forehead-trans-backward": 0.06,
    "forehead-nubian-decr": 0.06,
    **{
        f"{side}-eye-{what}": much
        for side in "lr"
        for what, much in (
            ("bag-incr", 0.62),
            ("eyefold-down", 0.48),
            ("corner2-down", 0.30),
            ("scale-decr", 0.05),
        )
    },
    "l-eye-height2-decr": 0.28,
    "r-eye-height2-decr": 0.34,
    # A nose that has been broken once.
    "nose-hump-incr": 0.26,
    "nose-width1-incr": 0.26,
    "nose-width2-incr": 0.24,
    "nose-width3-incr": 0.24,
    "nose-scale-vert-incr": 0.10,
    "nose-scale-depth-incr": 0.16,
    "nose-point-down": 0.10,
    "nose-volume-incr": 0.18,
    "l-cheek-trans-down": 0.40,
    "r-cheek-trans-down": 0.40,
    "l-cheek-volume-decr": 0.18,
    "r-cheek-volume-decr": 0.18,
    "mouth-laugh-lines-in": 0.50,
    "mouth-dimples-in": 0.24,
    "mouth-angles-down": 0.26,
    "mouth-upperlip-volume-decr": 0.28,
    "mouth-upperlip-height-decr": 0.24,
    "mouth-lowerlip-volume-decr": 0.24,
    "mouth-scale-horiz-incr": 0.16,
    "l-ear-scale-incr": 0.26,
    "r-ear-scale-incr": 0.22,
    "l-ear-lobe-incr": 0.40,
    "r-ear-lobe-incr": 0.40,
    "l-ear-wing-incr": 0.16,
    "r-ear-wing-incr": 0.24,
}
# What is skin, and what is an eye.
GROUPS = {"body": 0, "helper-l-eye": 1, "helper-r-eye": 1}


# How much nearer to his middle each of his shoulders is than those of the mesh, whose head is
# small for them. His arms come with them; not his neck nor his hips.
NARROWER = 0.009


def narrower(points):
    points = np.array(points, dtype=np.float64)
    x, z = np.abs(points[..., 0]), points[..., 2]

    def ramp(a, b, v):
        t = np.clip((v - a) / (b - a), 0, 1)
        return t * t * (3 - 2 * t)

    much = np.maximum(ramp(0.98, 1.18, z), ramp(0.24, 0.30, x)) * ramp(0.055, 0.150, x)
    points[..., 0] -= np.sign(points[..., 0]) * NARROWER * much
    return points


def _straight(points):
    """From MakeHuman's own way, in tenths of a metre, with Y up and Z ahead."""
    return np.stack([-points[:, 0], points[:, 2], points[:, 1]], 1) / 10


# What no face has alike on both sides: about where, how wide, and how far it goes from there.
CROOKED = (
    # His nose, that was broken: over to one side from the hump down.
    ((0.000, 0.222, 1.576), 0.0150, (0.0028, 0.0, -0.0004)),
    ((0.000, 0.212, 1.602), 0.0110, (-0.0012, 0.0, 0.0)),
    # One corner of his mouth lower than the other, and the lips after it.
    ((-0.027, 0.196, 1.545), 0.0150, (-0.0004, -0.0006, -0.0026)),
    ((0.027, 0.196, 1.546), 0.0140, (0.0008, 0.0010, 0.0011)),
    # A brow up, from asking the same thing every night.
    ((0.034, 0.200, 1.645), 0.0170, (0.0, 0.0006, 0.0024)),
    ((-0.030, 0.203, 1.643), 0.0160, (0.0, 0.0004, -0.0010)),
    # And his chin and his jaw, that chew on one side.
    ((0.000, 0.198, 1.512), 0.0200, (-0.0024, 0.0, 0.0)),
    ((-0.056, 0.130, 1.532), 0.0260, (-0.0026, 0.0, -0.0008)),
    ((0.048, 0.170, 1.572), 0.0200, (-0.0012, -0.0012, 0.0)),
)


def crooked(points):
    """The same places, once his face is his own."""
    moved = points.copy()
    for middle, wide, goes in CROOKED:
        far = ((points - middle) ** 2).sum(1) / wide**2
        moved += np.exp(-far)[:, None] * np.array(goes)
    return moved


class Body:
    """Its corners, its faces of three or four corners, what each is part of and how much of
    each bone each corner goes with."""

    def __init__(self, folder=FOLDER, features=None):
        folder = pathlib.Path(folder)
        corners, self.faces, self.parts, group = [], [], [], None
        for line in (folder / "base.obj").read_text(encoding="utf-8").splitlines():
            what, *rest = line.split() or [""]
            if what == "v":
                corners.append([float(one) for one in rest[:3]])
            elif what == "g":
                group = GROUPS.get(rest[0])
            elif what == "f" and group is not None:
                self.faces.append(tuple(int(one.split("/")[0]) - 1 for one in rest))
                self.parts.append(group)
        points = np.array(corners)
        for name, share in (features or FEATURES).items():
            text = (folder / "rasgos" / f"{name}.target").read_text(encoding="utf-8")
            rows = [line.split() for line in text.splitlines() if line and line[0] != "#"]
            if not rows:
                continue
            which = np.array([int(row[0]) for row in rows])
            points[which] += np.array([[float(v) for v in row[1:4]] for row in rows]) * share
        points = _straight(points)
        bones = json.loads((folder / "default.mhskel").read_text(encoding="utf-8"))
        joints = {name: points[which].mean(0) for name, which in bones["joints"].items()}
        used = np.unique([corner for face in self.faces for corner in face])
        low = points[used, 2].min()
        eyes = (joints["eye.L____head"][2] + joints["eye.R____head"][2]) / 2
        scale = (EYES - SOLES) / (eyes - low)
        middle = np.array([0.0, joints["spine01____head"][1], low])

        def placed(at):
            return narrower((at - middle) * scale + (0.0, 0.0, SOLES))

        self.points = crooked(placed(points))
        # What makes them bigger only moves them: so it says which corners are his ears.
        self.ears = np.zeros(len(points), bool)
        for side in "lr":
            text = (folder / "rasgos" / f"{side}-ear-scale-incr.target").read_text(encoding="utf-8")
            rows = [line.split() for line in text.splitlines() if line and line[0] != "#"]
            self.ears[[int(row[0]) for row in rows]] = True
        # But some of the skin round them moves too.
        x, y, z = self.points.T
        self.ears &= (np.abs(x) > 0.0705) & (y > 0.066) & (y < 0.127) & (z > 1.545) & (z < 1.650)
        self.heads = {name: placed(joints[f"{name}____head"]) for name in bones["bones"]}
        self.tails = {name: placed(joints[f"{name}____tail"]) for name in bones["bones"]}
        self.parents = {name: bone["parent"] for name, bone in bones["bones"].items()}
        # Each bone after the one it hangs from.
        self.order = []
        while len(self.order) < len(self.parents):
            for name, parent in self.parents.items():
                if name not in self.order and (parent is None or parent in self.order):
                    self.order.append(name)
        weights = json.loads((folder / "default_weights.mhw").read_text(encoding="utf-8"))
        self.weights = {
            name: (np.array([w[0] for w in rows]), np.array([w[1] for w in rows]))
            for name, rows in weights["weights"].items()
            if rows
        }
        self.knuckles()
        total = np.zeros(len(points))
        for which, much in self.weights.values():
            np.add.at(total, which, much)
        self.total = np.maximum(total, 1e-9)
        longer(self)

    def knuckles(self):
        """The mesh bends its fingers where they come apart. A hand does it further back, in its
        knuckles, and without them no fist closes."""
        for side in "LR":
            for k in (2, 3, 4, 5):
                back, first = f"metacarpal{k - 1}.{side}", f"finger{k}-1.{side}"
                way = self.heads[first] - self.heads[back]
                way /= np.linalg.norm(way)
                along = self.tails[first] - self.heads[first]
                along = along / np.linalg.norm(along) + way
                along /= np.linalg.norm(along)
                self.heads[first] = self.tails[back] = self.heads[first] - way * KNUCKLE
                shares = np.zeros((2, len(self.points)))
                for n, bone in enumerate((back, first)):
                    which, much = self.weights[bone]
                    shares[n, which] = much
                both = shares.sum(0)
                past = (self.points - self.heads[first]) @ along
                share = np.clip(past / 0.024 + 0.5, 0, 1)
                share = share * share * (3 - 2 * share)
                # What was all of the finger's still is.
                share = np.maximum(share, np.where(past > 0.012, 1.0, 0.0))
                for bone, much in ((back, both * (1 - share)), (first, both * share)):
                    which = np.nonzero(much > 1e-4)[0]
                    self.weights[bone] = (which, much[which])

    def posed(self, turns, moves=None):
        """Where its corners are with each bone turned so, about its own head and by the axes
        of the room, on top of whatever it hangs from has turned. And where each bone is."""
        placed = {}
        for name in self.order:
            head, parent = self.heads[name], self.parents[name]
            own = np.eye(4)
            own[:3, :3] = turns.get(name, np.eye(3))
            own[:3, 3] = head - own[:3, :3] @ head + (moves or {}).get(name, 0.0)
            placed[name] = placed[parent] @ own if parent else own
        points = np.zeros_like(self.points)
        for name, (which, much) in self.weights.items():
            at = placed[name]
            points[which] += (self.points[which] @ at[:3, :3].T + at[:3, 3]) * much[:, None]
        left = self.total < 1e-6
        points[~left] /= self.total[~left, None]
        points[left] = self.points[left]
        return points, placed


def about(axis, degrees):
    """The turn round that axis."""
    x, y, z = np.asarray(axis, float) / np.linalg.norm(axis)
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    across = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) * c + s * across + (1 - c) * np.outer((x, y, z), (x, y, z))


def towards(one, other):
    """The shortest turn that takes one way to the other."""
    one, other = (np.asarray(way, float) / np.linalg.norm(way) for way in (one, other))
    axis = np.cross(one, other)
    if np.linalg.norm(axis) < 1e-9:
        return np.eye(3)
    return about(axis, math.degrees(math.atan2(np.linalg.norm(axis), one @ other)))


def bent(shoulder, wrist, upper, lower, out):
    """Where the elbow is, for an arm with those two lengths to get from one to the other,
    leaning towards `out`."""
    way = wrist - shoulder
    far = np.linalg.norm(way)
    way /= far
    far = min(far, (upper + lower) * 0.999)
    along = (upper**2 - lower**2 + far**2) / (2 * far)
    out = out - way * (out @ way)
    return (
        shoulder + way * along + out / np.linalg.norm(out) * math.sqrt(max(upper**2 - along**2, 0))
    )


def check(folder=FOLDER):
    body = Body(folder)
    skin = np.unique([c for face, part in zip(body.faces, body.parts) if part == 0 for c in face])
    points = body.points[skin]
    tall = points[:, 2].max()
    assert 1.70 < tall < 1.80, tall
    eyes = [body.heads[f"eye.{side}"] for side in "LR"]
    assert all(abs(eye[2] - EYES) < 0.005 for eye in eyes)
    # Their right is at their right, and their nose is before them.
    assert body.heads["wrist.R"][0] > 0.3 > -0.3 > body.heads["wrist.L"][0]
    face = points[np.abs(points[:, 2] - EYES + 0.03) < 0.04]
    assert face[:, 1].max() > max(eye[1] for eye in eyes)
    wide = body.heads["upperarm01.R"][0] - body.heads["upperarm01.L"][0]
    assert 0.32 < wide < 0.44, wide
    # The skin has no holes: every side is of two faces, but round the eyes and in the mouth.
    sides = {}
    for face, part in zip(body.faces, body.parts):
        for a, b in zip(face, face[1:] + face[:1]) if part == 0 else ():
            sides[min(a, b), max(a, b)] = sides.get((min(a, b), max(a, b)), 0) + 1
    open_at = np.array([body.points[list(side)].mean(0) for side, many in sides.items() if many == 1]).reshape(-1, 3)  # fmt: skip
    eye = np.array([body.heads[f"eye.{side}"] for side in "LR"])
    if len(open_at):
        near = np.linalg.norm(open_at[:, None] - eye[None], axis=2).min(1)
        assert near.max() < 0.03, open_at[near > 0.03][:4]
    # Without turning anything it is as it was; and a turn of the root takes all of it along.
    still, _ = body.posed({})
    assert np.abs(still - body.points)[skin].max() < 1e-9
    turned, _ = body.posed({"root": about((0, 0, 1), 90)})
    assert abs(np.ptp(turned[skin, 1]) - np.ptp(points[:, 0])) < 1e-6
    elbow = bent(np.zeros(3), np.array([0.3, 0, 0]), 0.25, 0.25, np.array([0, 0, -1.0]))
    assert abs(np.linalg.norm(elbow) - 0.25) < 1e-9 and elbow[2] < -0.1
    print(f"{len(skin)} corners, {tall:.2f} m tall, {wide:.2f} m from one shoulder to the other")


if __name__ == "__main__":
    check(*sys.argv[1:2])
