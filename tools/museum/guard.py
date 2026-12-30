"""The guard, all of him, as the engine takes him: his head, his hands and all he wears as one
mesh, standing with the torch in his hand, and how much of each of his bones each corner goes
with. The engine moves those bones (`guard.rs`), so from here he only stands. No Blender.

    python3 tools/museum/guard.py SKIN FILE      makes it, with the maps `guard_skin.py` made
    python3 tools/museum/guard.py                checks it

He has fewer bones than a man: the ones that show under a coat. What he wears follows what is
under it, but a skirt, that goes half way with each leg.
"""

import pathlib
import struct
import sys

import numpy as np
from guard_body import FOLDER
from guard_cloth import normals
from guard_coat import BELT, Coat, ramp
from guard_dress import MADE, Dress, Seen
from guard_folds import fold
from guard_hands import ISLANDS
from guard_palm import made as made_hand
from guard_skin import head, laid, read_mesh
from guard_stance import THICK

MAGIC = b"SILUX GUARD 1\0\0\0"
# What each bone hangs from, where it starts, and which of the body's go with it, by how they
# begin; what is under one of those and isn't said goes with it too.
BONES = (
    ("hips", None, "spine05", ("root", "spine05", "pelvis")),
    ("waist", "hips", "spine04", ("spine04", "spine03")),
    ("chest", "waist", "spine02", ("spine02",)),
    ("neck", "chest", "neck01", ("neck01",)),
    ("head", "neck", "head", ("head",)),
    ("eye.L", "head", "eye.L", ("eye.L",)),
    ("eye.R", "head", "eye.R", ("eye.R",)),
    ("lid.L", "head", "eye.L", ("orbicularis03.L",)),
    ("lid.R", "head", "eye.R", ("orbicularis03.R",)),
    ("shoulder.L", "chest", "clavicle.L", ("clavicle.L",)),
    ("arm.L", "shoulder.L", "upperarm01.L", ("upperarm01.L",)),
    ("forearm.L", "arm.L", "lowerarm01.L", ("lowerarm01.L",)),
    ("twist.L", "forearm.L", "lowerarm02.L", ("lowerarm02.L",)),
    ("hand.L", "twist.L", "wrist.L", ("wrist.L",)),
    ("shoulder.R", "chest", "clavicle.R", ("clavicle.R",)),
    ("arm.R", "shoulder.R", "upperarm01.R", ("upperarm01.R",)),
    ("forearm.R", "arm.R", "lowerarm01.R", ("lowerarm01.R",)),
    ("twist.R", "forearm.R", "lowerarm02.R", ("lowerarm02.R",)),
    ("hand.R", "twist.R", "wrist.R", ("wrist.R",)),
    ("thigh.L", "hips", "upperleg01.L", ("upperleg01.L",)),
    ("shin.L", "thigh.L", "lowerleg01.L", ("lowerleg01.L",)),
    ("foot.L", "shin.L", "foot.L", ("foot.L",)),
    ("thigh.R", "hips", "upperleg01.R", ("upperleg01.R",)),
    ("shin.R", "thigh.R", "lowerleg01.R", ("lowerleg01.R",)),
    ("foot.R", "shin.R", "foot.R", ("foot.R",)),
)
NUMBER = {name: k for k, (name, *_) in enumerate(BONES)}
# How round an eye is, and how much its front stands out: `guard_dress` has none of him.
EYE = 0.0153
# What he wears is told by its own part of the map: three maps to each, one after another.
MAPS = ("head", "hand-l", "hand-r")
KINDS = ("colour", "leans", "told")


def shares(body):
    """How much of each of these bones each corner of the body goes with."""
    of = {}
    for name in body.order:
        mine = next((k for k, bone in enumerate(BONES) if name in bone[3]), None)
        of[name] = mine if mine is not None else of.get(body.parents[name], 0)
    found = np.zeros((len(body.points), len(BONES)))
    for name, (which, much) in body.weights.items():
        np.add.at(found[:, of[name]], which, much)
    return found / np.maximum(found.sum(1, keepdims=True), 1e-9)


def nearest(points, known, many=6, wide=0.08):
    """The nearest of `known` to each point, and how much each of them counts. Those that are
    in the same box look only at what is near it."""
    which = np.empty((len(points), many), int)
    much = np.empty((len(points), many))
    _, box = np.unique(np.floor(points / wide).astype(int), axis=0, return_inverse=True)
    order = np.argsort(box.ravel(), kind="stable")
    for mine in np.split(order, np.nonzero(np.diff(box.ravel()[order]))[0] + 1):
        some, room = points[mine], wide / 2
        while True:
            there = (known > some.min(0) - room) & (known < some.max(0) + room)
            there = np.nonzero(there.all(1))[0]
            if len(there) >= many:
                far = ((some[:, None] - known[there][None]) ** 2).sum(2)
                near = np.argpartition(far, many - 1, axis=1)[:, :many]
                far = np.sqrt(np.take_along_axis(far, near, 1))
                # Nothing out of what was looked at may be nearer.
                if far.max() <= room or len(there) == len(known):
                    break
            room *= 2
        which[mine], much[mine] = there[near], 1 / (far + 0.004) ** 2
    return which, much / much.sum(1, keepdims=True)


def only(weights, names):
    """The same without any of the other bones."""
    keep = np.zeros(len(BONES))
    keep[[NUMBER[name] for name in names]] = 1
    left = weights * keep
    total = left.sum(1, keepdims=True)
    left[total[:, 0] < 1e-6, NUMBER[names[0]]] = 1
    return left / left.sum(1, keepdims=True)


def evened(weights, faces, times):
    """Little by little from each corner to the ones beside it."""
    sides = np.concatenate([faces[:, [k, (k + 1) % 4]] for k in range(4)])
    sides = np.concatenate([sides, sides[:, ::-1]])
    sides = sides[np.argsort(sides[:, 0], kind="stable")]
    some, starts, many = np.unique(sides[:, 0], return_index=True, return_counts=True)
    weights = weights.copy()
    for _ in range(times):
        beside = np.add.reduceat(weights[sides[:, 1]], starts) / many[:, None]
        weights[some] = 0.4 * weights[some] + 0.6 * beside
    return weights


class Finely(Seen):
    """For the edge of a lid, and nothing past it."""

    STEP, PAST = 0.0003, 0


class Guard:
    def __init__(self, dress):
        self.dress, self.stance = dress, dress.stance
        body = self.stance.body
        self.body, self.under = body, shares(body)
        self.parts = []
        self.skin()
        self.eyes()
        self.clothes()
        self.joined()

    def add(self, points, faces, made, weights, uv=None, out=None, hangs=None):
        points, faces = np.asarray(points, float), np.asarray(faces)
        tris = np.concatenate([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
        ends = tris[:, [1, 2, 0]] != tris
        tris = tris[ends.all(1)]
        out = normals(points, tris) if out is None else out
        uv = np.zeros((len(points), 2)) if uv is None else uv
        hangs = np.zeros(len(points)) if hangs is None else hangs
        made = np.full(len(points), MADE.index(made))
        self.parts.append((points, tris, out, uv, made, weights, hangs))

    # -- what is his -------------------------------------------------------------------------

    def skin(self):
        """His head, twice as fine as it comes; and his hands."""
        body, stance = self.body, self.stance
        rest, faces, *_ = head(body, 1)
        spots, corners, on = read_mesh(FOLDER)
        x, y, z = np.moveaxis(body.points[corners], 2, 0)
        keep = z.min(1) > 1.505
        keep |= (z.min(1) > 1.425) & (np.abs(x).max(1) < 0.074) & (y.min(1) > 0.030)
        keep |= (z.min(1) > 1.470) & (np.hypot(x, y - 0.050).max(1) < 0.092)
        used, inner = np.unique(corners[keep], return_inverse=True)
        from guard_cloth import finer

        inner = inner.reshape(-1, 4)
        points, again = finer(stance.points[used], inner)
        assert len(points) == len(rest) and (again == faces).all()
        weights = np.concatenate(
            [finer(self.under[used][:, k : k + 3], inner)[0] for k in range(0, 24, 3)]
            + [finer(np.repeat(self.under[used][:, 24:], 3, 1), inner)[0][:, :1]],
            1,
        )
        self.lashes(points, faces, weights)
        u, v = laid(rest)
        tris = np.concatenate([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
        out = normals(points, tris)
        # Behind his head the map begins again: what goes across has its own corners past it.
        across = np.ptp(u[faces], axis=1) > 0.5
        past = np.unique(faces[across][u[faces[across]] < 0.5])
        fresh = np.arange(len(points))
        fresh[past] = len(points) + np.arange(len(past))
        faces = faces.copy()
        faces[across] = np.where(u[faces[across]] < 0.5, fresh[faces[across]], faces[across])
        points, out, weights, v = (np.concatenate([a, a[past]]) for a in (points, out, weights, v))
        u = np.concatenate([u, u[past] + 1])
        self.add(points, faces, "skin", weights, np.stack([u, v], 1) / 2, out)
        for n, side in enumerate("LR"):
            left, low, wide, tall = ISLANDS[side]
            place = (spots[on] - (left, low)) / (wide, tall)
            wrist = body.heads[f"wrist.{side}"]
            keep = ((place > 0) & (place < 1)).all((1, 2))
            keep &= np.linalg.norm(body.points[corners].mean(1) - wrist, axis=1) < 0.26
            # All of a hand goes with it: its fingers are closed and stay so.
            weights = only(self.under, (f"hand.{side}", f"twist.{side}"))
            points, faces, uv, out, as_fine = made_hand(stance.hands[side], body, stance.points, corners[keep], place[keep], holds=(stance.lens, THICK) if side == "L" else None)  # fmt: skip
            weights = as_fine(weights)
            # A corner of the mesh may be in two places of the map.
            both = np.stack([faces.reshape(-1), *np.round(uv.reshape(-1, 2) * 1e6).T], 1)
            all_of_it, which = np.unique(both, axis=0, return_inverse=True)
            corner, place = all_of_it[:, 0].astype(int), all_of_it[:, 1:] / 1e6
            uv = np.stack([place[:, 0], 1 - place[:, 1]], 1)
            self.add(points[corner], which.reshape(-1, 4), "hand", weights[corner], (uv + (n, 0)) / 2, out[corner])  # fmt: skip

    def lashes(self, points, faces, weights):
        """Hair by hair along the edge of each lid, that is where from before him one stops seeing
        skin and sees an eye: those of above long and turned up, those of below few and short."""
        rng = np.random.default_rng(27)
        for side in "LR":
            eye = self.body.heads[f"eye.{side}"]
            near = (np.linalg.norm(points[faces] - eye, axis=2) < 0.030).all(1)
            mine = np.unique(faces[near])
            seen = Finely(points, faces[near])
            x, z = (seen.low[k] + np.arange(seen.far.shape[k]) * seen.STEP for k in (0, 1))
            off = EYE**2 - (x[:, None] - eye[0]) ** 2 - (z[None] - eye[2]) ** 2
            shows = (off > 0) & (eye[1] + np.sqrt(np.maximum(off, 0)) > seen.far)
            # Only what is one with its middle: past the lids one sees through nothing.
            open_, under, high = [], [], []
            middle = np.nonzero(shows[np.abs(x - eye[0]).argmin()])[0]
            for way in (-1, 1):
                k = int(np.abs(x - eye[0]).argmin()) + (way > 0)
                low = top = int(middle[len(middle) // 2])
                while 0 <= k < len(x) and shows[k, low : top + 1].any():
                    # Up and down from what was open in the one before.
                    low = top = low + int(np.nonzero(shows[k, low : top + 1])[0].mean())
                    while shows[k, low - 1]:
                        low -= 1
                    while shows[k, top + 1]:
                        top += 1
                    open_.append(k)
                    under.append(z[low])
                    high.append(z[top])
                    k += way
            order = np.argsort(open_)
            open_, under, high = (np.array(one)[order] for one in (open_, under, high))
            for above, hairs, long in ((True, 88, 0.0074), (False, 26, 0.0019)):
                t = np.sort(rng.uniform(0.03, 0.97, hairs))
                at = t * (len(open_) - 1)
                edge = np.convolve(np.pad(high if above else under, 4, "edge"), np.ones(9) / 9, "valid")  # fmt: skip
                across, up = (np.interp(at, np.arange(len(open_)), one) for one in (x[open_], edge))
                # On the rim of the lid, that stands out before the eye.
                up = up + (0.0005 if above else -0.0004)
                i, j = (((one - seen.low[k]) / seen.STEP).astype(int) for k, one in enumerate((across, up)))  # fmt: skip
                rim = [seen.far[i, np.clip(j + (k if above else -k), 0, seen.far.shape[1] - 1)] for k in range(5)]  # fmt: skip
                ahead = np.max(rim, 0)
                deep = np.maximum(EYE**2 - (across - eye[0]) ** 2 - (up - eye[2]) ** 2, 0)
                ahead = np.where(ahead < -1, eye[1] + np.sqrt(deep) + 0.0012, ahead)
                roots = np.stack([across, ahead - 0.0002, up], 1)
                which, much = nearest(roots, points[mine], 4)
                much = (weights[mine][which] * much[..., None]).sum(1)
                # Out from the eye, and a little to the side it is on.
                way = roots - eye
                way /= np.linalg.norm(way, axis=1, keepdims=True)
                along = np.array([1.0, 0.0, 0.0])
                way = way + (t - 0.5)[:, None] * along * 0.7 + rng.normal(0, 0.07, way.shape)
                size = long * rng.uniform(0.7, 1.1, hairs) * (1 - 0.45 * (2 * t - 1) ** 2)
                # His lids are heavy: those of above come out from under a fold of skin, down
                # and ahead, and only then up.
                way = way - (0.0, 0.0, 0.42 if above else 0.0)
                turn = np.array([0, 0.1, 0.55]) if above else np.array([0, 0.2, -0.7])
                rows = []
                for s, wide in ((0.0, 0.00011), (0.35, 0.00010), (0.7, 0.00007), (1.0, 0.00001)):
                    middle = roots + (way * s + turn * 0.62 * s * s) * size[:, None]
                    rows += [middle - along * wide, middle + along * wide]
                net = np.stack(rows, 1)
                first = np.arange(hairs)[:, None] * 8
                strips = np.concatenate([first + (k, k + 1, k + 3, k + 2) for k in (0, 2, 4)])
                # As dull as the lining of his coat, and as dark: a hair has no face to shine.
                self.add(net.reshape(-1, 3), strips, "lining", np.repeat(much, 8, 0))

    def eyes(self):
        many = 28
        a, b = np.meshgrid(np.arange(many + 1), np.arange(2 * many), indexing="ij")
        a, b = (one.ravel() * np.pi / many for one in (a, b))
        way = np.stack([np.sin(a) * np.cos(b), np.cos(a), np.sin(a) * np.sin(b)], 1)
        k, j = np.meshgrid(np.arange(many), np.arange(2 * many), indexing="ij")
        at = lambda k, j: (k * 2 * many + j % (2 * many)).ravel()  # noqa: E731
        faces = np.stack([at(k, j), at(k, j + 1), at(k + 1, j + 1), at(k + 1, j)], 1)
        # What is clear before the iris stands out a little.
        out = EYE * (1 + 0.055 * np.clip((way[:, 1] - 0.86) / 0.14, 0, 1) ** 0.8)
        for side in "LR":
            weights = np.zeros((len(way), len(BONES)))
            weights[:, NUMBER[f"eye.{side}"]] = 1
            points = way * out[:, None] + self.body.heads[f"eye.{side}"]
            self.add(points, faces, "eye", weights, out=way)

    # -- what he wears -----------------------------------------------------------------------

    def clothes(self):
        coat, points = self.dress.coat, self.stance.points
        known = np.unique(np.concatenate([np.unique(face) for face in self.body.faces]))
        near = lambda at: nearest(at, points[known])  # noqa: E731

        def under(at, names):
            which, much = near(at)
            return only((self.under[known][which] * much[..., None]).sum(1), names)

        top = ("chest", "hips", "waist", "neck", "shoulder.L", "shoulder.R", "arm.L", "arm.R")
        body_at, body_faces = coat.body.fine(1)
        self.of_body = evened(self.skirt(body_at, under(body_at, top)), body_faces, 12)
        self.of_body = self.stiff(body_at, self.of_body)
        self.body_at = body_at
        sleeves = {}
        for side, sleeve in coat.sleeves.items():
            at, faces = sleeve.fine(1)
            names = [f"{name}.{side}" for name in ("arm", "forearm", "twist", "shoulder")]
            sleeves[side] = (at, evened(under(at, (*names, "chest")), faces, 8))
        self.cloth = (
            np.concatenate([self.body_at, *(at for at, _ in sleeves.values())]),
            np.concatenate([self.of_body, *(weights for _, weights in sleeves.values())]),
        )
        for at, faces, made, bone in self.dress.pieces:
            made = MADE[made]
            # What is as high as a collar goes round his neck, or is a strap on one shoulder.
            high = at[:, 2].min() > 1.385
            if bone is not None:
                weights = np.zeros((len(at), len(BONES)))
                weights[:, self.of(bone)] = 1
            elif self.is_a_leg(at):
                side = "L" if at[:, 0].mean() < 0 else "R"
                # Over his shoe it still goes with his shin.
                names = (f"shin.{side}", f"thigh.{side}", "hips")
                weights = evened(under(at, names), faces, 10)
            elif made in ("shirt", "tie"):
                # With his chest, and its collar a little with his neck. Not with his shoulders:
                # they would pull its corners apart when he raises an arm.
                weights = np.zeros((len(at), len(BONES)))
                weights[:, NUMBER["neck"]] = 0.5 * ramp(1.405, 1.480, at[:, 2])
                weights[:, NUMBER["chest"]] = 1 - weights[:, NUMBER["neck"]]
            elif high:
                # Each bit with the cloth under it: a strap goes with his arm at its other end,
                # and a collar that went on its own would show where the cloth is cut.
                which, much = nearest(at, self.cloth[0], 4)
                weights = (self.cloth[1][which] * much[..., None]).sum(1)
            else:
                weights = self.on_the_coat(at, sleeves)
            hard = made in ("brass", "steel", "glass", "horn", "bulb") and bone is None
            if hard:
                weights = np.repeat(weights.mean(0, keepdims=True), len(weights), 0)
            hangs = None
            if bone is None and not self.is_a_leg(at):
                weights, hangs = self.hanging(weights)
            self.add(at, faces, made, weights, hangs=hangs)

    @staticmethod
    def of(bone):
        """Which of these a bone of the body is."""
        name, _, side = bone.partition(".")
        known = {"wrist": "hand", "lowerarm02": "twist", "foot": "foot", "head": "head"}
        return NUMBER[known[name] + (f".{side}" if side else "")]

    @staticmethod
    def is_a_leg(at):
        return at[:, 2].min() < 0.12 and at[:, 2].max() > 0.5

    @staticmethod
    def stiff(at, weights):
        """Near the middle, what would go with his shoulders goes with his chest: his collar and
        his lapels are lined, and stay round his neck however he raises an arm."""
        weights = weights.copy()
        which = [NUMBER[f"{name}.{side}"] for name in ("shoulder", "arm") for side in "LR"]
        gone = weights[:, which] * (1 - ramp(0.070, 0.165, np.abs(at[:, 0])))[:, None]
        weights[:, which] -= gone
        weights[:, NUMBER["chest"]] += gone.sum(1)
        return weights

    @staticmethod
    def skirt(at, weights):
        """From the belt down, more and more with the legs, each side with its own: how much of it
        they push, that `hanging` takes away from them."""
        x, _, z = at.T
        goes = ramp(BELT - 0.03, BELT - 0.16, z)
        right = ramp(-0.13, 0.13, x)
        legs = np.zeros_like(weights)
        legs[:, NUMBER["thigh.R"]], legs[:, NUMBER["thigh.L"]] = right, 1 - right
        hips = np.zeros_like(weights)
        hips[:, NUMBER["hips"]] = 1
        low = ramp(BELT + 0.02, BELT - 0.06, z)[:, None]
        weights = weights * (1 - low) + hips * low
        return weights * (1 - goes[:, None]) + legs * goes[:, None]

    @staticmethod
    def hanging(weights):
        """What would go with his legs hangs from his hips, and they only push it out of their way
        (`skin.comp`): cloth that went with them would go through whichever goes the other way."""
        weights = weights.copy()
        legs = [NUMBER["thigh.L"], NUMBER["thigh.R"]]
        hangs = weights[:, legs].sum(1)
        weights[:, legs] = 0
        weights[:, NUMBER["hips"]] += hangs
        return weights, hangs

    def on_the_coat(self, at, sleeves):
        """What is laid on it goes with the cloth under it, whatever is."""
        places, weights = [self.body_at], [self.of_body]
        for side in "LR":
            places.append(sleeves[side][0])
            weights.append(sleeves[side][1])
        # The cloth that is nearest to all of it: a sleeve, or the body of the coat.
        some = at[:: max(len(at) // 60, 1)]
        far = np.array([((some[:, None] - place[None]) ** 2).sum(2).min(1) for place in places])
        k = int(np.argmin(far.mean(1)))
        lies = np.bincount(np.argmin(far, 0), minlength=len(places)) / far.shape[1]
        if np.sort(lies)[-2] > 0.25:
            # Across the seam: each end with what is under it.
            on = lies > 0.25
            places = [np.concatenate([one for one, mine in zip(places, on) if mine])]
            weights = [np.concatenate([one for one, mine in zip(weights, on) if mine])]
            k = 0
        which, much = nearest(at, places[k], 4)
        return (weights[k][which] * much[..., None]).sum(1)

    # -- all of it ---------------------------------------------------------------------------

    def joined(self):
        first, tris = 0, []
        for points, some, *_ in self.parts:
            tris.append(some + first)
            first += len(points)
        self.tris = np.concatenate(tris)
        self.points, self.out, self.uv, self.made, self.weights, self.hangs = (
            np.concatenate([part[k] for part in self.parts]) for k in (0, 2, 3, 4, 5, 6)
        )
        used = np.unique(self.tris)
        fresh = np.full(len(self.points), -1)
        fresh[used] = np.arange(len(used))
        self.tris = fresh[self.tris]
        for name in ("points", "out", "uv", "made", "weights", "hangs"):
            setattr(self, name, getattr(self, name)[used])
        self.open = hollows(self.points, self.out, self.tris)

    def four(self):
        """Of each corner, the four bones that count the most, and how much of 255 each."""
        order = np.argsort(-self.weights, axis=1)[:, :4]
        much = np.take_along_axis(self.weights, order, 1)
        much = much / much.sum(1, keepdims=True) * 255
        whole = np.floor(much).astype(int)
        # What is lost goes to the first, for them to be all of it.
        whole[:, 0] += 255 - whole.sum(1)
        return order, whole

    def packed(self):
        which, much = self.four()
        corners = np.zeros(len(self.points), CORNER)
        corners["at"] = self.points
        out = self.out / np.maximum(np.linalg.norm(self.out, axis=1, keepdims=True), 1e-9)
        corners["out"] = np.round(folded(out) * 32767).astype(np.int16)
        corners["on"] = np.round(np.clip(self.uv, 0, 1) * 65535).astype(np.uint16)
        corners["made"], corners["open"] = self.made, np.round(self.open * 255)
        corners["hangs"] = np.round(np.clip(self.hangs, 0, 1) * 65535).astype(np.uint16)
        corners["which"], corners["much"] = which, much
        return corners.tobytes(), self.tris.astype("<u4").tobytes()

    def bones(self):
        heads, placed = self.body.heads, self.stance.placed
        rows = []
        for _name, parent, joint, _ in BONES:
            at = (placed[joint] @ np.append(heads[joint], 1))[:3]
            rows.append(struct.pack("<i3f", -1 if parent is None else NUMBER[parent], *at))
        return b"".join(rows)


CORNER = np.dtype([("at", "<f4", 3), ("out", "<i2", 2), ("on", "<u2", 2), ("made", "u1"), ("open", "u1"), ("hangs", "<u2"), ("which", "u1", 4), ("much", "u1", 4)])  # fmt: skip


def folded(n):
    """A way in two numbers, as `cast.glsl` has it (Meyer and others, 2010)."""
    n = n / np.abs(n).sum(1, keepdims=True)
    turned = (1 - np.abs(n[:, [1, 0]])) * np.where(n[:, :2] >= 0, 1.0, -1.0)
    return np.where(n[:, 2:] >= 0, n[:, :2], turned)


CELL = 0.008


def hollows(points, out, tris):
    """How much of what is round each corner gets to it: what there is before it, near and not
    so near, by the room it takes up in a grid."""
    low = points.min(0) - 0.25
    size = np.ceil((points.max(0) + 0.25 - low) / CELL).astype(int)
    full = np.zeros(size, np.float32)
    middles = points[tris].mean(1)
    halves = (points[tris] + points[tris[:, [1, 2, 0]]]) / 2
    for some in (points, middles, *np.moveaxis(halves, 1, 0)):
        full[tuple(((some - low) / CELL).astype(int).T)] = 1
    found = np.ones(len(points))
    # How far ahead of it one looks, how much round that, and how much it counts.
    for far, wide, much in ((0.030, 1, 0.55), (0.065, 3, 0.75), (0.130, 6, 0.90)):
        soft = full
        for axis in range(3):
            for _ in range(2):
                total = np.cumsum(soft, axis)
                pad = [(wide + 1, wide) if k == axis else (0, 0) for k in range(3)]
                total = np.pad(total, pad, mode="edge")
                ends = [np.take(total, np.arange(size[axis]) + k, axis) for k in (2 * wide + 1, 0)]
                soft = (ends[0] - ends[1]) / (2 * wide + 1)
        there = ((points + out * far - low) / CELL).astype(int)
        # A wall right across takes up about that much of what is looked at.
        wall = 1 / (1.6 * wide + 1)
        found *= 1 - much * np.clip(soft[tuple(there.T)] / wall, 0, 1)
    return np.clip(found, 0.04, 1)


def maps(folder):
    """His skin, in blocks, with its smaller sizes."""
    from blocks import _coded, _linear, bc7, levels
    from PIL import Image

    for name in MAPS:
        for kind in KINDS:
            image = np.asarray(Image.open(pathlib.Path(folder) / f"{name}-{kind}.png"))
            if image.shape[2] == 3:
                image = np.dstack([image, np.full(image.shape[:2], 255, np.uint8)])
            tall, wide = image.shape[:2]
            many = int(np.log2(tall)) - 1
            how = (_linear, _coded) if kind == "colour" else (lambda a: a.astype(np.float32), lambda a: np.round(a).astype(np.uint8))  # fmt: skip
            data = b"".join(bc7(small) for small in levels(image, many, *how))
            yield struct.pack("<4I", wide, tall, many, int(kind == "colour")) + data


def write(folder, file):
    guard = Guard(Dress(fold(Coat(steps=200))))
    corners, order = guard.packed()
    lens = guard.stance.lens
    eyes = [guard.body.heads[f"eye.{side}"] for side in "LR"]
    with open(file, "wb") as out:
        out.write(MAGIC)
        out.write(struct.pack("<4I", len(corners) // CORNER.itemsize, len(order) // 4, len(BONES), len(MAPS) * len(KINDS)))  # fmt: skip
        out.write(struct.pack("<9f", *lens, *eyes[0], *eyes[1]))
        out.write(guard.bones() + corners + order)
        for one in maps(folder):
            out.write(one)
    size = pathlib.Path(file).stat().st_size
    print(f"{len(guard.points)} corners, {len(guard.tris)} triangles, {size / 1e6:.0f} MB")
    return guard


def check():
    assert CORNER.itemsize == 32
    guard = Guard(Dress(fold(Coat(steps=20))))
    which, much = guard.four()
    assert (much.sum(1) == 255).all() and much.min() >= 0 and which.max() < len(BONES)
    assert np.isfinite(guard.points).all() and guard.tris.max() < len(guard.points)
    assert np.abs(np.linalg.norm(guard.out, axis=1) - 1).max() < 0.01
    # What he holds goes with his hand, and what he looks with, with his head.
    glass = guard.made == MADE.index("glass")
    assert (guard.weights[glass][:, NUMBER["hand.L"]] == 1).all()
    for side, right in (("L", False), ("R", True)):
        legs = guard.weights[:, NUMBER[f"thigh.{side}"]] > 0.7
        assert ((guard.points[legs][:, 0] > 0) == right).mean() > 0.97
    skin = guard.made == MADE.index("skin")
    assert guard.weights[skin & (guard.points[:, 2] > 1.60)][:, NUMBER["head"]].mean() > 0.80
    # The straps on his shoulders, and the seams before them, go with the cloth they are on, or
    # they float over it as soon as he raises an arm.
    straps = [
        (points, weights)
        for points, _, _, _, made, weights, _ in guard.parts
        if made[0] == MADE.index("wool") and points[:, 2].min() > 1.385
        if np.abs(points[:, 0]).min() > 0.05
    ]
    assert len(straps) == 4, len(straps)
    for points, weights in straps:
        far = ((points[:, None] - guard.cloth[0][None]) ** 2).sum(2)
        apart = np.abs(weights - guard.cloth[1][far.argmin(1)]).sum(1).max()
        assert apart < 0.15, f"a strap goes its own way: {apart:.2f}"
    # Under his cap it is dark, and out on his shoulders it isn't.
    crown = skin & (guard.points[:, 2] > 1.72)
    shoulder = (guard.made == MADE.index("wool")) & (guard.points[:, 2] > 1.44)
    assert guard.open[crown].mean() < 0.5 < guard.open[shoulder & (guard.out[:, 2] > 0.8)].mean()
    some = np.random.default_rng(2).normal(0, 1, (500, 3))
    some /= np.linalg.norm(some, axis=1, keepdims=True)
    two = folded(some)
    back = np.concatenate([two, 1 - np.abs(two).sum(1, keepdims=True)], 1)
    low = back[:, 2] < 0
    back[low, :2] = (1 - np.abs(back[low][:, [1, 0]])) * np.where(back[low, :2] >= 0, 1.0, -1.0)
    back /= np.linalg.norm(back, axis=1, keepdims=True)
    assert np.abs(back - some).max() < 1e-6
    print(f"{len(guard.points)} corners and {len(guard.tris)} triangles, on {len(BONES)} bones")


if __name__ == "__main__":
    write(sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else check()
