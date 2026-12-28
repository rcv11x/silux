"""The guard's round: where the eyes are, where they look and where the torch
points at every moment. Only sums, no Blender: the same moment gives always
the same picture, and `python3 tools/museum/walk.py` checks the whole round.

Everything is in the metres of `plan.py`. The guard walks from stop to stop at
an even pace and stands still in each; the looks are given apart, because one
looks at a thing before reaching it.
"""

import functools
import json
import math
import pathlib
import sys

from plan import LAST_CASE, clearance

LENGTH = 112.0
EYES = 1.62
STEP = 0.72
# How long it takes to get going, or to stand still.
START = 1.3

# A stop is (arrive, leave, x, y, how high the eyes are); what is between two
# only gives the way its shape.
WAY = (
    # Sitting at the desk, which looks to the door.
    (0.0, 2.7, 3.20, 2.22, 1.24),
    (4.50, 2.70),
    (4.80, 4.50),
    (5.15, 6.60),
    (5.30, 7.90),
    (6.35, 8.55),
    # The first display case: from the whole of it to its keys.
    (10.6, 12.2, 7.570, 8.780, 1.205),
    (16.2, 17.0, 7.085, 9.530, 1.095),
    (6.55, 9.25),
    (6.15, 10.10),
    (6.60, 11.70),
    (7.40, 13.60),
    # Far enough from the great machine to see all of it; and then to its rope, to see
    # what is wrong with it.
    (24.2, 26.6, 7.70, 15.98, EYES),
    (30.0, 32.0, 4.80, 16.75, EYES),
    (4.98, 18.60),
    (6.28, 21.20),
    (6.20, 22.80),
    (5.45, 25.20),
    (5.20, 27.60),
    (5.30, 29.40),
    # The card punch.
    (43.8, 49.4, 5.90, 31.30, EYES),
    (7.50, 32.70),
    (10.20, 33.20),
    (13.80, 32.70),
    # The home computer, by the door with the neon under it.
    (60.0, 64.4, 18.20, 31.70, EYES),
    # By the teletype.
    (20.00, 30.35),
    (20.20, 28.80),
    # The courtyard, from its door.
    (70.7, 73.2, 20.20, 26.30, EYES),
    (19.60, 24.60),
    (17.30, 23.40),
    (15.70, 21.40),
    (15.30, 18.40),
    (16.10, 15.80),
    (17.90, 13.65),
    # By the message of Linux, near enough to read it.
    (20.55, 12.95),
    # The last case: here until it breaks, and then on round its fountain.
    (94.4, 102.8, 21.50, 13.97, EYES),
    (22.92, 14.90),
    (23.80, 16.06),
    (108.2, 109.0, 24.17, 16.94, EYES),
    (111.4, 112.0, 23.97, 16.99, 1.55),
)

# From, to, and what is looked at in the meantime.
S = (*LAST_CASE, 2.28)
LOOKS = (
    (0.0, 2.2, (3.12, 3.12, 0.88)),
    (4.6, 6.4, (5.6, 9.5, 1.45)),
    (8.6, 9.2, (7.4, 10.0, 1.12)),
    (10.6, 12.2, (7.412, 10.000, 1.068)),
    (16.2, 17.0, (7.400, 10.060, 1.028)),
    # The relay, on going past it.
    (19.6, 21.2, (9.2, 12.3, 1.06)),
    (25.1, 27.4, (1.35, 16.40, 1.42)),
    # The shelf that goes out, and its smoke going up.
    (28.9, 31.8, (0.70, 16.90, 1.52)),
    (32.1, 32.1, (0.80, 17.05, 1.70)),
    # The drum at one side, the paper tape at the other.
    (34.6, 35.0, (5.2, 21.6, 1.10)),
    (37.0, 37.3, (7.3, 24.3, 1.06)),
    # The boxes of cards, and then what makes them.
    (40.4, 41.2, (2.6, 36.0, 0.80)),
    (43.8, 47.4, (1.7, 32.0, 1.15)),
    # The lamp somebody left on over the tapes.
    (49.2, 49.6, (4.75, 36.9, 1.15)),
    # The open disc and the first microprocessor.
    (51.6, 53.6, (11.8, 35.1, 1.06)),
    (55.8, 57.4, (18.4, 35.1, 1.04)),
    # The television, and what it makes blow.
    (60.2, 62.35, (26.9, 32.6, 1.30)),
    (62.9, 64.0, (27.4, 34.4, 1.45)),
    # What the teletype is typing just then: see `teletype.rs`.
    (65.3, 66.4, (21.46, 30.06, 1.00)),
    (69.0, 69.5, (20.2, 24.0, 1.85)),
    (70.2, 73.0, (20.0, 18.0, 2.10)),
    (75.4, 76.8, (18.6, 16.5, 5.20)),
    # The suitcase computer, and the compact disc.
    (78.8, 80.6, (13.0, 21.4, 1.08)),
    (82.0, 82.8, (13.0, 16.4, 1.10)),
    # The message of Linux, which has just written itself.
    (87.8, 91.2, (22.45, 11.1, 1.16)),
    # The memory stick, on the way to the S: without it, one turns the other way.
    (93.0, 93.0, (27.0, 17.6, 1.12)),
    (95.1, 95.2, S),
    # The lanterns, which go out one after another towards the last case.
    (97.4, 98.2, (27.0, 22.0, 2.55)),
    (99.7, 99.9, (22.6, 25.7, 2.50)),
    (101.8, LENGTH, S),
)

# The lens at some moments: longer for what is small, and between them it changes
# too slowly to be noticed.
LENSES = (
    (0.0, 35),
    (2.6, 35),
    (7.0, 28),
    (10.6, 35),
    (12.2, 35),
    (16.2, 32),
    (17.0, 32),
    (20.6, 34),
    (24.0, 26),
    (26.6, 26),
    (30.1, 40),
    (32.0, 40),
    (34.6, 34),
    (37.0, 34),
    (41.0, 26),
    (49.6, 26),
    (52.6, 34),
    (56.6, 34),
    (61.0, 26),
    (64.0, 26),
    (65.6, 46),
    (66.6, 46),
    (70.4, 26),
    (76.8, 26),
    (79.6, 36),
    (82.8, 36),
    (86.4, 40),
    (88.2, 40),
    (93.4, 26),
    (103.0, 28),
    (108.6, 28),
    (LENGTH, 34),
)

ENDING = 95.0


def eased(share):
    share = min(max(share, 0.0), 1.0)
    return share**3 * (share * (share * 6 - 15) + 10)


def keyed(keys, t):
    """A value given at some moments, softly between them."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t <= t1:
            return a + (b - a) * eased((t - t0) / (t1 - t0))
    return keys[-1][1]


@functools.cache
def _eye():
    told = json.loads((pathlib.Path(__file__).parent / "exposures.json").read_text("utf-8"))
    return told["a second"], told["stops"]


def brightness(t):
    """How bright the guard sees at that moment, in stops: `exposure.py` looks
    at the round, and works out how an eye would follow it."""
    each, stops = _eye()
    spot = min(max(t, 0.0) * each, len(stops) - 1)
    low = min(int(spot), len(stops) - 2)
    return stops[low] + (stops[low + 1] - stops[low]) * (spot - low)


class Way:
    """The line on the floor and the pace along it."""

    def __init__(self, way=WAY, fine=24):
        points = [p[2:4] if len(p) == 5 else p for p in way]
        self.line, self.far, marks = [points[0]], [0.0], [0.0]
        for i in range(len(points) - 1):
            before = points[max(i - 1, 0)]
            after = points[min(i + 2, len(points) - 1)]
            for k in range(1, fine + 1):
                p = _between(before, points[i], points[i + 1], after, k / fine)
                self.far.append(self.far[-1] + math.dist(self.line[-1], p))
                self.line.append(p)
            marks.append(self.far[-1])
        self.stops = [
            (p[0], p[1], mark, p[4]) for p, mark in zip(way, marks, strict=True) if len(p) == 5
        ]

    def gone(self, t):
        """How far along the line at `t`, how fast, and the eyes' height."""
        for (_a, leave, start, up), (arrive, stay, end, up2) in zip(self.stops, self.stops[1:]):
            if t <= leave:
                return start, 0.0, up
            if t < arrive:
                last, gone = arrive - leave, t - leave
                ramp = min(START, last * 0.35)
                pace = (end - start) / (last - ramp)
                share = min(gone, last - gone) / ramp
                edge = pace * ramp * (share**3 - share**4 / 2) if share < 1 else None
                if edge is None:
                    done, now = pace * (gone - ramp / 2), pace
                else:
                    done = edge if gone < last / 2 else end - start - edge
                    now = pace * (3 * share**2 - 2 * share**3)
                return start + done, now, up + (up2 - up) * eased(gone / last)
            if t <= stay:
                return end, 0.0, up2
        return self.stops[-1][2], 0.0, self.stops[-1][3]

    def spot(self, far):
        low, high = 0, len(self.far) - 1
        while high - low > 1:
            middle = (low + high) // 2
            low, high = (middle, high) if self.far[middle] <= far else (low, middle)
        long = self.far[high] - self.far[low]
        share = (far - self.far[low]) / long if long else 0.0
        (x0, y0), (x1, y1) = self.line[low], self.line[high]
        return x0 + (x1 - x0) * share, y0 + (y1 - y0) * share


def _between(p0, p1, p2, p3, share):
    """A smooth curve from `p1` to `p2` that doesn't loop where the points are
    unevenly spaced (Catmull-Rom, centripetal)."""

    def after(t, a, b):
        return t + max(math.dist(a, b), 1e-6) ** 0.5

    t0 = 0.0
    t1 = after(t0, p0, p1)
    t2 = after(t1, p1, p2)
    t3 = after(t2, p2, p3)
    t = t1 + (t2 - t1) * share

    def mix(a, b, ta, tb):
        return tuple((tb - t) / (tb - ta) * m + (t - ta) / (tb - ta) * n for m, n in zip(a, b))

    a1, a2, a3 = mix(p0, p1, t0, t1), mix(p1, p2, t1, t2), mix(p2, p3, t2, t3)
    b1, b2 = mix(a1, a2, t0, t2), mix(a2, a3, t1, t3)
    return mix(b1, b2, t1, t2)


def _towards(eye, target):
    dx, dy, dz = (b - a for a, b in zip(eye, target))
    return math.atan2(dy, dx), math.atan2(dz, math.hypot(dx, dy)), math.dist(eye, target)


def _look(eye, t):
    """Heading, tilt and how far, at `t`: turning, one goes from what was being
    looked at to what comes next, never through what is in the middle."""
    for i, (start, end, target) in enumerate(LOOKS):
        if t <= end or i == len(LOOKS) - 1:
            now = _towards(eye, target)
            if t >= start or i == 0:
                return now
            _s, before, last = LOOKS[i - 1]
            then = _towards(eye, last)
            share = eased((t - before) / (start - before))
            turn = (now[0] - then[0] + math.pi) % (2 * math.pi) - math.pi
            tilt, away = (a + (b - a) * share for a, b in zip(then[1:], now[1:]))
            return then[0] + turn * share, tilt, away
    raise ValueError(t)


def _smoothed(values, spread):
    """Without the small jolts, `spread` pictures wide."""
    reach = int(spread * 3)
    weights = [math.exp(-((k / spread) ** 2) / 2) for k in range(-reach, reach + 1)]
    found = []
    for i in range(len(values)):
        total = weight = 0.0
        for k, w in zip(range(i - reach, i + reach + 1), weights):
            if 0 <= k < len(values):
                total, weight = total + values[k] * w, weight + w
        found.append(total / weight)
    return found


def _unwound(angles):
    found = [angles[0]]
    for angle in angles[1:]:
        found.append(found[-1] + (angle - found[-1] + math.pi) % (2 * math.pi) - math.pi)
    return found


def stepped(gone, walking, now):
    """What walking does to the head, `gone` metres on: how much it goes aside and
    up, looks down and leans to the right. Two centimetres from the lowest, with
    both feet on the floor, to the highest, over the one that carries it; the knock
    of each heel, which is over at once; and, standing still, breathing. The same
    as `stepped` in the engine's `camera.rs`, for whoever walks free."""
    beat, side = gone / STEP, math.sin(math.pi * gone / STEP)
    since = beat % 1.0
    arch = math.sin(math.pi * since) ** 0.85 - 0.60
    knock = math.exp(-since * 9.0) * math.sin(since * 24.0)
    breath = math.sin(now * 1.65) * (1.0 - 0.75 * walking)
    return (
        0.013 * walking * side + 0.0035 * math.sin(now * 0.83) * (1.0 - walking),
        walking * (0.020 * arch - 0.0028 * knock) + 0.0036 * breath,
        walking * (0.0026 * arch - 0.0022 * knock) + 0.0013 * math.sin(now * 1.65 + 0.6),
        0.0055 * walking * side,
    )


# How hard the hand goes after the eyes, and how soon it calms down: it gets there
# an eighth of a second late, passes them by a tenth and settles.
PULL, CALM = 9.5, 0.62


def _follows(values, fps, parts=8):
    """A weight on a spring that goes after `values`."""
    at, speed, step, found = values[0], 0.0, 1 / fps / parts, []
    for n, value in enumerate(values):
        before = values[max(n - 1, 0)]
        for k in range(parts):
            wanted = before + (value - before) * (k + 1) / parts
            speed += ((wanted - at) * PULL * PULL - speed * 2 * CALM * PULL) * step
            at += speed * step
        found.append(at)
    return found


def round_of(fps=24, steps=True):
    """Every picture of the round: what `render_walk.py` needs of each. Without `steps`, as if
    whoever walks went on wheels: `tour.py` smooths it, and the engine gives them back."""
    way, count = Way(), round(LENGTH * fps)
    eyes, paces, fars = [], [], []
    for number in range(count):
        t = number / fps
        far, pace, up = way.gone(t)
        x, y = way.spot(far)
        eyes.append((x, y, up))
        paces.append(pace)
        fars.append(far)
    looks = [_look(eye, n / fps) for n, eye in enumerate(eyes)]
    heading = _smoothed(_unwound([look[0] for look in looks]), fps * 0.22)
    tilt = _smoothed([look[1] for look in looks], fps * 0.22)
    hand_heading, hand_tilt = _follows(heading, fps), _follows(tilt, fps)
    # Nobody goes from still to walking in one picture.
    walks = _smoothed([min(pace / 1.2, 1.0) for pace in paces], fps * 0.10)
    made = []
    for n in range(count):
        t, walking = n / fps, walks[n]
        x, y, up = eyes[n]
        side, rises, down, roll = stepped(fars[n], walking, t) if steps else (0.0,) * 4
        a = heading[n]
        made.append(
            {
                "t": t,
                "eye": (x - math.sin(a) * side, y + math.cos(a) * side, up + rises),
                "heading": a,
                "tilt": tilt[n] + down,
                "roll": roll,
                "torch": (
                    hand_heading[n] + 0.006 * math.sin(t * 2.3) + 0.60 * side,
                    hand_tilt[n] + 0.004 * math.sin(t * 3.1) + 1.60 * down,
                    looks[n][2],
                ),
                "lens": keyed(LENSES, t),
                "pace": paces[n],
                "room": room_at(t, x, y),
            }
        )
    return made


def room_at(t, x, y):
    if t >= ENDING:
        return "ending"
    if y < 8.0:
        return "guard"
    if y < 28.0 and x < 10.0:
        return "valves"
    return "tapes" if y >= 27.0 else "courtyard"


# What the video says in its corner. It is for the author, so in Spanish.
CAPTIONS = {
    "guard": "Mesa del vigilante",
    "valves": "1. Las válvulas",
    "tapes": "2. Las cintas",
    "courtyard": "3. El patio",
    "ending": "El final",
}


def main():
    """The round in figures, and what is wrong with it. `--count`, how many
    pictures it has; `--captions`, when each room starts and ends."""
    fps, wrong = 24, []
    if "--count" in sys.argv:
        print(round(LENGTH * fps))
        return 0
    made = round_of(fps)
    if "--captions" in sys.argv:
        start = 0.0
        for a, b in zip(made, [*made[1:], {"room": None, "t": LENGTH}]):
            if a["room"] != b["room"]:
                print(f"{start:.3f}\t{b['t']:.3f}\t{CAPTIONS[a['room']]}")
                start = b["t"]
        return 0
    way = Way()
    print(f"{way.far[-1]:.1f} m in {LENGTH:.0f} s")
    for a, b in zip(way.stops, way.stops[1:]):
        last = b[0] - a[1]
        pace = (b[2] - a[2]) / (last - min(START, last * 0.35))
        print(f"  {a[1]:5.1f} to {b[0]:5.1f} s: {b[2] - a[2]:5.1f} m at {pace:.2f} m/s")
        if pace > 1.45:
            wrong.append(f"{pace:.2f} m/s from {a[1]} s: that is running")
    rooms = {}
    for picture in made:
        rooms[picture["room"]] = rooms.get(picture["room"], 0) + 1 / fps
    print("  " + ", ".join(f"{name} {long:.1f} s" for name, long in rooms.items()))
    fastest = 0.0, 0.0
    for a, b in zip(made, made[1:]):
        fastest = max(fastest, (abs(math.degrees(b["heading"] - a["heading"])) * fps, a["t"]))
    print(f"  the fastest turn: {fastest[0]:.0f} degrees a second, at {fastest[1]:.1f} s")
    if fastest[0] > 75:
        wrong.append(f"a turn of {fastest[0]:.0f} degrees a second at {fastest[1]:.1f} s")
    near = min((*clearance(*p["eye"][:2]), p["t"]) for p in made)
    print(f"  the nearest thing: {near[1]}, {near[0]:.2f} m, at {near[2]:.1f} s")
    for picture in made:
        away, name = clearance(*picture["eye"][:2])
        if away < (0.12 if name == "desk computer" else 0.35):
            wrong.append(f"{away:.2f} m from the {name} at {picture['t']:.1f} s")
            break
    for problem in wrong:
        print("WRONG:", problem, file=sys.stderr)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
