"""How the guard stands: his elbow by his ribs and the torch at his hip, across his palm, with his
thumb on its switch, as whoever carries one all night does; the other arm by his side; and his
feet under him. No Blender.

    python3 tools/museum/guard_stance.py      checks it

The hand is closed by looking for it: the torch lies against the palm, each finger bends until
it touches it, joint after joint, and the thumb comes round the other side.
"""

import numpy as np
from guard_body import Body, about, bent, towards

# Where the glass of the torch is from between his eyes, to his right, ahead and up: the same as
# in `museum.rs`, for its light to come out of there. How long it is and how thick where it is
# held; how far behind its glass the middle of the hand is; and how aslant of the hand it lies.
LENS, LONG, THICK = (-0.265, 0.14, -0.66), 0.215, 0.0155
HELD, ASLANT = 0.128, 58.0
# How far ahead of the middle of the hand its switch is.
SWITCH = 0.052
# How deep a hand gives where it is pressed, and how far each joint of a finger may go.
GIVES, MOST = 0.0012, (92, 108, 74)
# Hanging, as a hand does when it does nothing; and the thumb: its root about the hand, about
# its palm and across it, and its other two joints.
LOOSE = ((13, 22, 12), (19, 30, 17), (25, 37, 21), (30, 43, 25))
RESTING = (0, 10, 6, 14, 12)
HAND = ("wrist", "finger", "metacarpal")
JAW = 1.2


def unit(way):
    way = np.asarray(way, float)
    return way / np.linalg.norm(way)


class Hand:
    """One of them by itself, in its own frame: along it, out of its palm and towards its little
    finger, from the wrist."""

    def __init__(self, body, side):
        self.body, self.side = body, side
        heads = body.heads
        self.wrist = heads[f"wrist.{side}"]
        first, middle, last = (heads[f"finger{k}-1.{side}"] for k in (2, 3, 5))
        along = unit(middle - self.wrist)
        little = unit((last - first) - along * ((last - first) @ along))
        out = np.cross(along, little) * (1 if side == "L" else -1)
        tips = np.mean([body.tails[f"finger{k}-3.{side}"] for k in (2, 3, 4, 5)], 0)
        roots = np.mean([heads[f"finger{k}-1.{side}"] for k in (2, 3, 4, 5)], 0)
        # Fingers at rest bend a little to where the palm looks.
        if (tips - roots) @ out < 0:
            out = -out
        self.frame = np.stack([along, out, little], 1)
        self.bones = [b for b in body.order if b.startswith(HAND) and b.endswith(side)]
        near = np.zeros(len(body.points))
        for bone in self.bones:
            which, much = body.weights[bone]
            near[which] += much
        self.corners = np.nonzero(near > 0.5)[0]
        where = {corner: k for k, corner in enumerate(self.corners)}
        self.shares = np.zeros((len(self.bones), len(self.corners)))
        for k, bone in enumerate(self.bones):
            for corner, much in zip(*body.weights[bone]):
                if corner in where:
                    self.shares[k, where[corner]] = much
        self.shares /= self.shares.sum(0)
        self.rest = body.points[self.corners]
        self.whose = np.array(self.bones)[self.shares.argmax(0)]

    def bones_turned(self, bends, thumb):
        """The turn of each bone of the fingers, about its own head."""
        body, side, turns = self.body, self.side, {}
        for k, joints in enumerate(bends):
            for j, much in enumerate(joints):
                name = f"finger{k + 2}-{j + 1}.{side}"
                along = unit(body.tails[name] - body.heads[name])
                turns[name] = about(np.cross(along, self.frame[:, 1]), much)
        root, palm, across, *joints = thumb
        turns[f"finger1-1.{side}"] = about(self.frame[:, 0], root) @ about(self.frame[:, 1], palm) @ about(self.frame[:, 2], across)  # fmt: skip
        for j, much in enumerate(joints):
            name = f"finger1-{j + 2}.{side}"
            along = unit(body.tails[name] - body.heads[name])
            turns[name] = about(np.cross(along, self.frame[:, 1]), much)
        return turns

    def closed(self, turns):
        """Where its corners are, in its own frame, with its fingers so; and its joints."""
        placed, points = {}, np.zeros_like(self.rest)
        for k, bone in enumerate(self.bones):
            own = np.eye(4)
            own[:3, :3] = turns.get(bone, np.eye(3))
            own[:3, 3] = self.body.heads[bone] - own[:3, :3] @ self.body.heads[bone]
            placed[bone] = placed.get(self.body.parents[bone], np.eye(4)) @ own
            points += (self.rest @ placed[bone][:3, :3].T + placed[bone][:3, 3]) * self.shares[k][:, None]  # fmt: skip
        return (points - self.wrist) @ self.frame, placed

    def tip(self, placed, name):
        return ((placed[name] @ np.append(self.body.tails[name], 1))[:3] - self.wrist) @ self.frame


class Grip:
    """The left hand round the torch: where the torch lies in it and how each joint is."""

    def __init__(self, hand):
        self.hand = hand
        side = hand.side
        a = np.radians(ASLANT)
        # Towards its glass, that is on the side of the thumb.
        self.way = np.array([np.cos(a), 0.0, -np.sin(a)])
        roots = [(hand.body.heads[f"finger{k}-1.{side}"] - hand.wrist) @ hand.frame for k in (2, 3, 4, 5)]  # fmt: skip
        middle = np.mean(roots, 0)
        open_ = hand.closed(hand.bones_turned([(0, 0, 0)] * 4, RESTING))[0]
        # The palm and the pads at the roots of the fingers, that are thicker.
        palm = open_[np.isin(hand.whose, [b for b in hand.bones if "finger" not in b or "-1" in b and "finger1" not in b])]  # fmt: skip
        # Well inside the palm, behind where the fingers begin, and down until it presses it.
        self.at = middle + (-0.017, 0.0, 0.0)
        high = np.linspace(0.06, 0.0, 241)
        for up in high:
            self.at[1] = middle[1] + up
            if self.far(palm).min() < -GIVES:
                break
        self.bends = self.fingers()
        self.thumb = self.round_it()

    def far(self, points):
        """How far from the skin of the torch, if it had no ends."""
        off = points - self.at
        off = off - np.outer(off @ self.way, self.way)
        return np.linalg.norm(off, axis=1) - THICK

    def fingers(self):
        """Each by itself: of all the ways it can bend, the one where its three bones touch the
        torch and none goes in, with its last joint bent about as much as they do by nature."""
        hand, side = self.hand, self.hand.side
        bends = [[50.0, 70.0, 40.0] for _ in range(4)]
        beyond = unit(np.array([1.0, 0.0, 0.0]) - self.way * self.way[0])
        for k in range(4):
            mine = [hand.whose == f"finger{k + 2}-{j + 1}.{side}" for j in range(3)]

            def wrong(three):
                bends[k] = list(three)
                points, _ = hand.closed(hand.bones_turned(bends, RESTING))
                far = [self.far(points[one]).min() + GIVES for one in mine]
                # In, it counts for more than away; and it goes round: from beyond the torch,
                # where it is nought, its tip has to get over it, that is ninety.
                total = sum((one * (1500 if one < 0 else 700)) ** 2 for one in far)
                off = points[mine[2]].mean(0) - self.at
                over = np.degrees(np.arctan2(off[1], off @ beyond))
                total += (np.clip(150 - over, 0, 360) / 16) ** 2
                # And its middle bone is the one that is beyond.
                past = (points[mine[1]].mean(0) - self.at) @ beyond
                total += (max(THICK + 0.004 - past, 0) * 900) ** 2
                return total + ((three[2] - 0.55 * three[1]) / 25) ** 2 * 0.3

            every = [
                (a, b, c)
                for a in range(20, 93, 9)
                for b in range(30, 109, 9)
                for c in range(8, 75, 11)
            ]
            best = min(every, key=wrong)
            step = 5.0
            while step > 0.6:
                near = [
                    tuple(np.clip(np.add(best, np.multiply(d, step)), 0, MOST))
                    for d in np.ndindex(3, 3, 3)
                    for d in [np.subtract(d, 1)]
                ]
                other = min(near, key=wrong)
                if wrong(other) < wrong(best) - 1e-9:
                    best = other
                else:
                    step *= 0.5
            bends[k] = [float(one) for one in best]
        return bends

    def round_it(self):
        """The thumb, looked for: against the torch at the other side from the palm, over the
        first two fingers or beside them, and not through any of them."""
        hand, side = self.hand, self.hand.side
        names = [f"finger1-{k}.{side}" for k in (1, 2, 3)]
        mine = [hand.whose == name for name in names]
        shut = hand.closed(hand.bones_turned(self.bends, RESTING))[0]
        others = shut[
            np.isin(hand.whose, [f"finger{k}-{j}.{side}" for k in (2, 3) for j in (1, 2, 3)])
        ]
        low, high = np.array([-55, -50, -60, -8, -8]), np.array([55, 50, 45, 62, 82])
        up = np.array([0.0, 1.0, 0.0])
        ahead = np.cross(self.way, up)

        def wrong(v):
            points, placed = hand.closed(hand.bones_turned(self.bends, v))
            total = 0.0
            # The last joint presses it, and the one before lies on it.
            last, before = self.far(points[mine[2]]), self.far(points[mine[1]])
            total += ((last.min() + GIVES) * 900) ** 2 + ((before.min() + 0.0002) * 500) ** 2
            total += (np.minimum(self.far(points[mine[0]]) + GIVES, 0) ** 2).sum() * 2e5
            off = hand.tip(placed, names[2]) - self.at
            # As far towards its glass as the switch is.
            total += (np.clip(abs(off @ self.way - SWITCH) - 0.008, 0, 1) * 220) ** 2
            off = off - self.way * (off @ self.way)
            # Across from the palm: ninety is right before it, and past that is where the tips
            # of the fingers come from.
            turn = np.degrees(np.arctan2(off @ up, off @ ahead))
            total += (np.clip(abs(turn - 75) - 30, 0, 180) / 14) ** 2
            apart = np.linalg.norm(points[mine[2]][:, None] - others[None], axis=2).min()
            total += (max(0.0065 - apart, 0) * 900) ** 2
            total += (np.clip(v - high, 0, 90) ** 2 + np.clip(low - v, 0, 90) ** 2).sum() * 0.05
            return total + (np.asarray(v) ** 2).sum() * 2e-5

        rng, best = np.random.default_rng(50), (1e9, None)
        for _ in range(7):
            v = rng.uniform(low * 0.6, high * 0.7)
            now, step = wrong(v), 18.0
            while step > 0.5:
                better = False
                for _ in range(22):
                    other = v + rng.normal(0, step, 5)
                    if (one := wrong(other)) < now:
                        v, now, better = other, one, True
                step *= 1.0 if better else 0.6
            best = min(best, (now, tuple(v)), key=lambda one: one[0])
        self.wrong = best[0]
        return best[1]


class Stance:
    def __init__(self, body=None, grip=None):
        self.body = body or Body()
        heads = self.body.heads
        self.eyes = (heads["eye.L"] + heads["eye.R"]) / 2
        self.lens = self.eyes + LENS
        self.turns, self.moves = {}, {}
        self.hands = {side: Hand(self.body, side) for side in "LR"}
        self.legs()
        # With the features he has, his lips don't quite meet.
        self.turns["jaw"] = about((1, 0, 0), JAW)
        self.grip = grip or Grip(self.hands["L"])
        self.holding()
        self.hanging()
        self.points, self.placed = self.body.posed(self.turns, self.moves)

    def turned(self, name):
        """How that bone has turned in the room."""
        turn = np.eye(3)
        while name:
            turn = self.turns.get(name, np.eye(3)) @ turn
            name = self.body.parents[name]
        return turn

    def put(self, name, turn):
        """That bone, turned so in the room, whatever it hangs from has done."""
        self.turns[name] = self.turned(self.body.parents[name]).T @ turn

    def arm(self, side, wrist, out, facing):
        """From where the shoulder is to that wrist, its elbow towards `out`, and the hand
        `facing` so. What the hand twists is shared along the arm, for none of it to wring."""
        heads = self.body.heads
        shoulder = self.body.posed(self.turns, self.moves)[1][f"upperarm01.{side}"]
        start = (shoulder @ np.append(heads[f"upperarm01.{side}"], 1))[:3]
        joints = [heads[f"{name}.{side}"] for name in ("upperarm01", "lowerarm01", "wrist")]
        upper, lower = (np.linalg.norm(b - a) for a, b in zip(joints, joints[1:]))
        elbow = bent(start, wrist, upper, lower, np.asarray(out, float))
        rest = [unit(joints[1] - joints[0]), unit(np.cross(joints[1] - joints[0], joints[2] - joints[1]))]  # fmt: skip
        want = [unit(elbow - start), unit(np.cross(elbow - start, wrist - elbow))]
        whole = [np.stack([a, b, np.cross(a, b)], 1) for a, b in (rest, want)]
        # The root of the arm turns about itself only half of what its other half does.
        straight = towards(rest[0], want[0]) @ self.turned(f"shoulder01.{side}")
        turn = whole[1] @ whole[0].T
        spin = self.spin(want[0], straight, turn)
        self.put(f"upperarm01.{side}", about(want[0], spin * 0.45) @ straight)
        self.put(f"upperarm02.{side}", turn)
        now = turn @ unit(joints[2] - joints[1])
        turn = towards(now, wrist - elbow) @ turn
        along = unit(wrist - elbow)
        spin = self.spin(along, turn, facing)
        self.put(f"lowerarm01.{side}", about(along, spin * 0.25) @ turn)
        self.put(f"lowerarm02.{side}", about(along, spin * 0.72) @ turn)
        self.put(f"wrist.{side}", facing)
        hand = facing @ self.hands[side].frame[:, 0]
        self.told = {**getattr(self, "told", {}), side: (elbow, spin, np.degrees(np.arccos(np.clip(hand @ along, -1, 1))), np.degrees(np.arccos(unit(start - elbow) @ along)))}  # fmt: skip

    @staticmethod
    def spin(along, one, other):
        """How much of what takes one turn to the other is about that way."""
        left = other @ one.T
        flat = unit(np.cross(along, (0.13, 0.31, 0.94)))
        seen = left @ flat
        seen = unit(seen - along * (seen @ along))
        return np.degrees(np.arctan2(along @ np.cross(flat, seen), flat @ seen))

    def holding(self):
        """The left one: the torch goes ahead, and the forearm comes down to it from the ribs."""
        hand, grip = self.hands["L"], self.grip
        self.turns.update(hand.bones_turned(grip.bends, grip.thumb))
        # The hand comes down to it from behind, with the thumb on top.
        down = unit((0.12, 0.0, -1.0))
        ahead = np.array([0.0, 1.0, 0.0])
        a = np.radians(ASLANT)
        along = np.cos(a) * ahead + np.sin(a) * down
        little = np.cos(a) * down - np.sin(a) * ahead
        whole = np.stack([along, np.cross(little, along), little], 1)
        # A left hand: its palm looks to his right.
        if whole[0, 1] < 0:
            whole[:, 1] *= -1
        facing = whole @ hand.frame.T
        if np.linalg.det(facing) < 0:
            raise ValueError("the hand would be inside out")
        wrist = self.lens - ahead * HELD - whole @ grip.at
        self.arm("L", wrist, (-0.32, 0.10, -1.0), facing)

    def hanging(self):
        hand = self.hands["R"]
        self.turns.update(hand.bones_turned(LOOSE, RESTING))
        shoulder = self.body.heads["upperarm01.R"]
        wrist = shoulder + (0.075, 0.045, -0.478)
        along = unit((-0.03, 0.14, -1.0))
        out = unit(np.array([-1.0, -0.22, 0.0]) - along * (along @ (-1.0, -0.22, 0.0)))
        whole = np.stack([along, out, np.cross(along, out)], 1)
        if np.linalg.det(whole @ hand.frame.T) < 0:
            whole[:, 2] *= -1
        self.arm("R", wrist, (0.30, -1.0, 0.0), whole @ hand.frame.T)

    def legs(self):
        """As far apart as whoever has been standing for hours: a little out, knees not quite
        straight, and the feet flat."""
        heads = self.body.heads
        for side, out in (("L", -1), ("R", 1)):
            hip, knee, foot = (
                heads[f"{name}.{side}"] for name in ("upperleg01", "lowerleg01", "foot")
            )
            thigh, shin = unit(knee - hip), unit(foot - knee)
            self.put(f"upperleg01.{side}", towards(thigh, (0.035 * out, 0.045, -1.0)))
            self.put(f"lowerleg01.{side}", towards(shin, (0.015 * out, -0.045, -1.0)))
            self.put(f"foot.{side}", about((0, 0, 1), -7 * out))


def check():
    stance = Stance()
    grip, hand = stance.grip, stance.hands["L"]
    points, _ = hand.closed(hand.bones_turned(grip.bends, grip.thumb))
    palm = np.isin(hand.whose, [b for b in hand.bones if "finger" not in b])
    print(f"the palm is {grip.far(points[palm]).min() * 1000:.1f} mm from it")
    for k in range(4):
        mine = [grip.far(points[hand.whose == f"finger{k + 2}-{j}.L"]).min() * 1000 for j in (1, 2, 3)]  # fmt: skip
        print(f"finger {k + 2}: {', '.join(f'{one:.1f}' for one in mine)} mm; bent {grip.bends[k]}")
        # Its tip touches it, and none of it goes in further than flesh gives: at its root there
        # is a pad, that is pressed against the torch and gives more.
        assert mine[0] > -5.0 and min(mine[1:]) > -3.0 and mine[2] < 2.0, (k, mine)
    mine = [grip.far(points[hand.whose == f"finger1-{j}.L"]).min() * 1000 for j in (1, 2, 3)]
    print(
        f"thumb: {', '.join(f'{one:.1f}' for one in mine)} mm; {np.round(grip.thumb)}, {grip.wrong:.2f} left"
    )
    assert min(mine) > -3.0 and mine[2] < 2.0, mine
    for side, (elbow, spin, wrist, shut) in stance.told.items():
        print(
            f"{side}: elbow at {elbow.round(2)}, bent to {shut:.0f}; the wrist {wrist:.0f} off straight, spun {spin:.0f}"
        )
        assert wrist < 32 and abs(spin) < 95 and shut > 40, side
    print("his hand is round the torch, and his wrist is at ease")


if __name__ == "__main__":
    check()
