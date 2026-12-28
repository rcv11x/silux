"""The round to come, as a way for the engine to follow (`tour.rs`): the one there is as far as
the courtyard and, from there, by the servers, up the service stairs, round the balcony, down
the spiral and to the fountain, that ends as it does now. It begins with the guard before the
mirror of the lavatories, that is where one sees who makes it, and goes by the hall to the
first case; or at his desk, as the one there is.

    python3 tools/museum/tour.py FILE     writes it; with --desk, from his desk
    silux_gpu --museum … --views FILE --round 0:170:60 --out FILM
    silux_gpu --museum … --views FILE --test          times it

It isn't the round yet: a test goes by it only if it is asked to.
"""

import math
import sys

import baths
import gallery
import hall
import numpy as np
import plan
import servers
import stairs
from walk import EYES, round_of

# Until when it is the round there is, and from which moment of it on it is again.
LEAVES, BACK = 73.0, 84.0
# When one gets to the door of the servers, to the stairs, to the balcony, to the spiral and to
# its foot.
SERVERS, STAIRS, BALCONY, SPIRAL, FOOT = 80.0, 96.4, 104.6, 125.8, 132.6
# Until which moment of the museum it is the round there is again, and at which one the end
# begins, with one still before the S: which way from it, how far and at what height one looks,
# as `ending.rs` has them (`WAITS`, `stands` and `view`).
STOPS, ENDS = 92.5, 97.0
WAITS, ENDS_LOOKING = (-70.0, 4.85), 2.323
# How the way is smoothed: seconds for the body, and for where one looks; and how many places
# a second there are in the file.
BODY, TURNS, EACH = 0.30, 0.38, 10
# How fast he walks at most, in metres a second, and looks from one thing to another, in
# degrees.
WALKS, LOOKS_ROUND = 1.45, 48.0
# Each step of it: when, the eye, what is looked at, the lens and how much of the torch is on.
UP = gallery.UP + EYES
S = (*plan.LAST_CASE, 2.30)
NEW = (
    (75.2, (22.4, 24.3, EYES), (25.6, 18.0, 1.60), 28, 1),
    (77.4, (25.0, 21.6, EYES), (27.6, 15.4, 1.50), 28, 1),
    # Wide of the banner that hangs before one gets to the door.
    (79.1, (25.05, 17.3, EYES), (28.6, 14.6, 1.45), 28, 1),
    (SERVERS + 0.4, (26.9, 14.5, EYES), (33.0, 14.4, 1.40), 26, 1),
    # It wakes up, and for a couple of seconds the torch is out: there is only a city of
    # pilots, that comes on before one. Then, on again, to see what it is.
    (82.4, (29.3, 14.4, EYES), (36.0, 14.4, 1.35), 26, 0.9),
    (83.6, (30.2, 14.4, EYES), (37.2, 14.3, 1.28), 26, 0),
    (85.0, (31.3, 14.45, EYES), (36.6, 13.9, 1.20), 27, 0),
    (86.0, (32.1, 14.5, EYES), (36.0, 13.6, 1.12), 28, 0.9),
    (87.2, (33.0, 14.55, EYES), (35.6, 13.4, 1.05), 28, 1),
    (89.0, (34.2, 14.65, EYES), (35.4, 13.5, 0.95), 32, 1),
    (91.0, (36.2, 14.6, EYES), (39.0, 15.6, 1.30), 28, 1),
    (93.0, (38.3, 14.35, EYES), (42.0, 14.2, 1.30), 26, 1),
    (94.9, (40.3, 13.95, EYES), (41.9, 14.9, 1.35), 26, 1),
    (STAIRS, (41.65, 14.70, EYES), (41.60, 17.4, 2.10), 26, 1),
    (97.4, (41.74, 16.30, EYES), (38.6, 17.0, 3.10), 26, 1),
)
# Up the stairs, in a hurry and with the skylight ahead: when and where along them; how high,
# `stairs.over` says. And when the museum's own time goes back on them, for its end to be the end.
GOES_BACK = 100.0
CLIMB = ((98.0, 41.05), (99.0, 39.1), (100.0, 37.1), (100.6, 36.0), (101.6, 34.1), (102.7, 32.0), (103.6, 30.4))  # fmt: skip
# How high the floor of the balcony is, for what is on it.
ON = gallery.UP
ABOVE = (
    # Through the open door, before one gets to it, the courtyard.
    (BALCONY, (29.10, 18.10, UP), (28.3, 20.9, UP - 0.25), 26, 1),
    (105.7, (28.70, 19.95, UP), (26.6, 20.8, UP - 0.9), 26, 1),
    (106.6, (28.05, 20.62, UP), (26.9, 19.5, UP - 1.1), 26, 1),
    # The one who writes, from ahead of his desk: first all of him, and then what he says.
    (107.8, (27.26, 20.95, UP), (27.34, 18.80, ON + 0.92), 27, 1),
    (109.4, (27.30, 20.35, UP - 0.05), (27.34, 18.95, ON + 0.76), 34, 1),
    (111.0, (27.33, 20.18, UP - 0.08), (27.35, 19.00, ON + 0.70), 40, 1),
    # And from up here one sees what the floor is.
    (112.6, (27.18, 21.10, UP), (24.0, 19.0, 2.4), 28, 1),
    (114.2, (27.10, 22.90, UP), (20.8, 19.0, 0.2), 22, 1),
    (116.0, (26.60, 25.15, UP), (21.0, 20.6, 0.0), 22, 1),
    (118.4, (22.60, 25.36, UP), (18.6, 21.4, 1.6), 23, 1),
    (120.4, (18.70, 25.36, UP), (14.8, 23.4, ON + 0.6), 26, 1),
    # What draws, with its S half done.
    (122.2, (14.60, 25.20, UP), (12.72, 22.2, ON + 0.85), 28, 1),
    (123.4, (13.16, 23.92, UP - 0.04), (12.78, 21.75, ON + 0.86), 32, 1),
    (124.4, (13.12, 23.80, UP - 0.06), (12.76, 21.60, ON + 0.88), 36, 1),
    (125.2, (14.00, 24.85, UP), (13.9, 22.4, UP - 1.2), 30, 1),
    (SPIRAL, (15.02, 25.00, UP), (15.2, 22.2, 3.2), 26, 1),
)


# From the mirror to the first case, that takes longer than from the desk: by how many seconds,
# and from which moment of the round on it is the same.
LONGER, JOINS = 10.0, 12.0
_X, _Y = plan.BATHS[0]
_GLASS = _Y + 0.012
MIRRORED = (
    # Himself, and then what there is round him.
    # From far enough for the mirror to have an edge, and a basin under it: any nearer, he was
    # another man on the other side of a window.
    (0.0, (_X + 2.30, _Y + 1.40, EYES), (_X + 2.42, _GLASS, 1.405), 27, 0.55),
    (2.6, (_X + 2.32, _Y + 1.28, EYES), (_X + 2.42, _GLASS, 1.440), 30, 0.55),
    (4.2, (_X + 2.30, _Y + 1.26, EYES), (_X + 2.10, _GLASS, 1.45), 30, 0.8),
    (5.4, (_X + 2.10, _Y + 1.35, EYES), (_X + 0.70, _Y + 0.80, 1.45), 29, 1),
    (6.6, (_X + 1.10, _Y + 1.85, EYES), (_X - 1.60, _Y + 2.10, 1.45), 26, 1),
    (7.7, (_X - 0.12, _Y + 2.00, EYES), (_X - 4.40, _Y + 2.70, 1.45), 26, 1),
    (9.6, (19.6, 2.80, EYES), (15.4, 4.30, 1.35), 26, 1),
    (12.0, (15.9, 3.72, EYES), (11.6, 3.90, 1.40), 26, 1),
    (14.4, (12.1, 3.90, EYES), (8.40, 4.80, 1.45), 26, 1),
    (15.7, (10.1, 3.90, EYES), (6.90, 6.00, 1.45), 26, 1),
    (18.0, (7.10, 5.40, EYES), (5.80, 9.00, 1.35), 27, 1),
    (19.7, (5.60, 7.30, 1.52), (7.00, 9.90, 1.12), 29, 1),
    (20.9, (6.25, 8.35, 1.36), (7.40, 9.95, 1.10), 32, 1),
)


# How far under what he looks at the torch points, in metres, and until when: before the mirror,
# as whoever stands at a basin holds it. Any higher, what comes back goes over his head and his
# face has no light of its own.
UNDER = ((0.0, 0.33), (2.6, 0.33), (5.6, 0.0))


def heading_of(picture):
    """What is looked at in one of the pictures of the round, some metres ahead."""
    flat, away = math.cos(picture["tilt"]), 4.0
    x, y, z = picture["eye"]
    a = picture["heading"]
    return x + math.cos(a) * flat * away, y + math.sin(a) * flat * away, z + math.sin(picture["tilt"]) * away  # fmt: skip


# The server that is open, seen without a hurry: from when to when of the round it is instead of
# what there was, and how many seconds longer it takes.
COMES, GOES_ON, LINGERS = 86.0, 91.0, 11.5
_X, _Y = plan.SERVERS[0]
_OPEN = _X + servers.FIRST + (servers.OPEN[1] + 0.5) * servers.RACK
_FRONT = _Y - servers.AISLE / 2 + servers.OUT - 0.075
_HIGH = servers.FOOT + servers.AT * servers.UNIT + 0.05
CLOSE = (
    # All of it, with its lid beside it; and then bent over it, from its fans to its back.
    (87.6, (_OPEN - 1.55, _FRONT + 0.42, EYES), (_OPEN + 0.05, _FRONT - 0.30, _HIGH), 29, 1),
    (89.4, (_OPEN - 0.92, _FRONT + 0.34, EYES - 0.06), (_OPEN, _FRONT - 0.28, _HIGH), 32, 1),
    (91.2, (_OPEN - 0.44, _FRONT + 0.20, 1.44), (_OPEN - 0.10, _FRONT - 0.24, _HIGH), 38, 1),
    (93.2, (_OPEN - 0.30, _FRONT + 0.08, 1.34), (_OPEN - 0.11, _FRONT - 0.34, _HIGH), 48, 1),
    (95.4, (_OPEN - 0.24, _FRONT + 0.02, 1.31), (_OPEN - 0.12, _FRONT - 0.39, _HIGH), 56, 1),
    (97.3, (_OPEN + 0.02, _FRONT + 0.06, 1.35), (_OPEN + 0.04, _FRONT - 0.46, _HIGH), 46, 1),
    (99.2, (_OPEN + 0.34, _FRONT + 0.34, 1.50), (_OPEN + 0.52, _FRONT - 0.42, 0.42), 33, 1),
    (100.6, (_OPEN + 0.72, _FRONT + 0.38, 1.58), (_OPEN + 1.80, _FRONT + 0.20, 0.95), 28, 1),
)


def by_the_open_one(found):
    """The same round, with what it takes to look at it."""
    before = [one for one in found if one[0] <= COMES]
    close = [(when, eye, look, lens, when, torch) for when, eye, look, lens, torch in CLOSE]
    after = [
        # The museum's own time goes on with it, until it goes back on the stairs.
        (when + LINGERS, *how, moment + (LINGERS if when < GOES_BACK else 0.0), torch)
        for when, *how, moment, torch in found
        if when >= GOES_ON
    ]
    return [*before, *close, *after]


def places():
    """All of it, in the metres of the plan: when, the eye, what it looks at, the lens, the
    moment of the museum and the torch."""
    each, found = 4, []
    pictures = list(round_of(each, steps=False))
    for picture in pictures:
        if picture["t"] <= LEAVES:
            found.append((picture["t"], picture["eye"], heading_of(picture), picture["lens"], picture["t"], 1.0))  # fmt: skip
    for when, eye, look, lens, torch in NEW:
        found.append((when, eye, look, lens, when, torch))
    y, (whens, xs) = (stairs.SOUTH + stairs.NORTH) / 2 - 0.06, zip(*CLIMB)
    for when in np.arange(whens[0], whens[-1] + 0.01, 0.4):
        x = float(np.interp(when, whens, xs))
        ahead = max(x - 2.6, 28.9)
        # On these stairs nothing of the museum is seen: here its time goes back.
        moment = when if when < GOES_BACK else BACK + when - FOOT
        look = (ahead, y, stairs.over(ahead) + EYES - 0.10)
        found.append((float(when), (x, y, stairs.over(x) + EYES), look, 26, moment, 1.0))
    for when, eye, look, lens, torch in ABOVE:
        found.append((when, eye, look, lens, BACK + when - FOOT, torch))
    # Down the spiral, with the S going round on the other side of its bars.
    cx, cy, near, far, begins, goes, _rises = plan.SPIRAL
    r = (near + far) / 2 + 0.12
    for k in range(1, 15):
        share = k / 14
        a = math.radians(begins + goes * (1 - share))
        spot = cx + r * math.cos(a), cy + r * math.sin(a), gallery.UP * (1 - share) + EYES
        # Ahead and down, and more and more at the S.
        on = a - 1.0
        ahead = np.array((cx + r * 1.6 * math.cos(on), cy + r * 1.6 * math.sin(on), spot[2] - 0.75))
        looks = ahead + (np.array(S) - ahead) * (0.25 + 0.55 * share)
        when = SPIRAL + 0.8 + (FOOT - SPIRAL - 0.8) * share
        found.append((when, spot, tuple(looks), 26, BACK + when - FOOT, 1.0))
    for picture in pictures:
        # From the last step, by the pool, to where the round is by then.
        if BACK + 4.0 <= picture["t"] <= STOPS:
            when = FOOT + picture["t"] - BACK
            found.append((when, picture["eye"], heading_of(picture), picture["lens"], picture["t"], 1.0))  # fmt: skip
    # And there one stays before the S, for the end to begin: from where `ending.rs` looks.
    cx, cy = plan.LAST_CASE
    a, heart = math.radians(WAITS[0]), (cx, cy, ENDS_LOOKING)
    waits = cx + WAITS[1] * math.cos(a), cy + WAITS[1] * math.sin(a), EYES
    for moment, share, lens in ((STOPS + 2.2, 0.90, 28.0), (STOPS + 3.4, 1.0, 30.5), (ENDS, 1.0, 31.0)):  # fmt: skip
        last = found[-1][1]
        spot = tuple(p + (q - p) * share for p, q in zip(last, waits))
        found.append((FOOT + moment - BACK, spot, heart, lens, moment, 1.0))
    return found


def unhurried(found):
    """The same places, each as much later as it takes for nobody to have to run nor to turn
    their head at once. The museum's own time waits for them."""
    made, late = [found[0]], 0.0
    for one, other in zip(found, found[1:]):
        long = other[0] - one[0]
        if long < 0.05:
            made.append((other[0] + late, *other[1:]))
            continue
        ways = [np.subtract(p[2], p[1]) for p in (one, other)]
        cos = np.dot(*ways) / (np.linalg.norm(ways[0]) * np.linalg.norm(ways[1]))
        turn = math.degrees(math.acos(min(max(cos, -1.0), 1.0)))
        late += max(math.dist(one[1], other[1]) / WALKS, turn / LOOKS_ROUND, long) - long
        made.append((other[0] + late, *other[1:]))
    return made


def smoothed(found):
    """The same way as somebody who carries a camera with care: neither the body nor the eyes
    begin, stop nor turn at once. As many places as `EACH` a second; what jumps, as the
    museum's own time, still does."""
    whens = np.array([one[0] for one in found])
    eyes, looks = (np.array([one[k] for one in found]) for k in (1, 2))
    ways = looks - eyes
    fars = np.linalg.norm(ways, axis=1)
    heading = np.unwrap(np.arctan2(ways[:, 1], ways[:, 0]))
    tilt = np.arcsin(ways[:, 2] / fars)
    rate = 60
    times = np.arange(0, whens[-1] + 0.5 / rate, 1 / rate)
    over = [
        _even(_through(times, whens, values), rate * spread)
        for values, spread in (
            *((eyes[:, k], BODY) for k in range(3)),
            (heading, TURNS),
            (tilt, TURNS),
            (fars, TURNS),
            (np.array([one[3] for one in found]), TURNS),
        )
    ]
    made = []
    for n in range(0, len(times), rate // EACH):
        x, y, z, a, b, far, lens = (float(values[n]) for values in over)
        flat = math.cos(b) * far
        look = x + math.cos(a) * flat, y + math.sin(a) * flat, z + math.sin(b) * far
        made.append((float(times[n]), (x, y, z), look, lens, *_told(found, whens, times[n])))
    # The museum's own time goes back between two of them, and not little by little.
    back = [n for n in range(1, len(made)) if abs(made[n][4] - made[n - 1][4]) > 2.0]
    for n in reversed(back):
        one, other = made[n - 1], made[n]
        # Where one is by then, a hundredth of a second before, or they would stumble.
        share = 1.0 - 0.01 * EACH
        eye, look = (tuple(p + (q - p) * share for p, q in zip(one[k], other[k])) for k in (1, 2))
        moment = one[4] + share / EACH
        made.insert(n, (other[0] - 0.01, eye, look, other[3], moment, other[5]))
    return made


def _told(found, whens, now):
    """The moment of the museum and how much of the torch there is then."""
    after = int(np.clip(np.searchsorted(whens, now, side="right"), 1, len(found) - 1))
    one, other = found[after - 1], found[after]
    share = min(max((now - one[0]) / (other[0] - one[0]), 0.0), 1.0)
    moment = one[4] + (other[4] - one[4]) * share
    if abs(other[4] - one[4]) > 2.0 * (other[0] - one[0]) + 1.0:
        moment = one[4] + now - one[0]
    return float(moment), float(one[5] + (other[5] - one[5]) * share)


def _through(times, whens, values):
    """A curve that goes by all of them, as fast as from the one before to the one after."""
    pace = np.gradient(values, whens)
    n = np.clip(np.searchsorted(whens, times, side="right") - 1, 0, len(whens) - 2)
    long = whens[n + 1] - whens[n]
    s = np.clip((times - whens[n]) / long, 0, 1)
    two, three = s * s, s * s * s
    return (
        values[n] * (2 * three - 3 * two + 1)
        + pace[n] * long * (three - 2 * two + s)
        + values[n + 1] * (3 * two - 2 * three)
        + pace[n + 1] * long * (three - two)
    )


def _even(values, spread):
    """Without what goes quicker than so many of them; at both ends one stands still."""
    wide = int(spread * 3)
    by = np.exp(-0.5 * (np.arange(-wide, wide + 1) / spread) ** 2)
    padded = np.concatenate([np.full(wide, values[0]), values, np.full(wide, values[-1])])
    return np.convolve(padded, by / by.sum(), mode="valid")


def from_the_mirror(found):
    """The same, but for how it begins. The museum's own time goes slower until then: nothing in
    those two rooms tells it."""
    begins = [
        (when, eye, look, lens, when * JOINS / (LONGER + JOINS), torch)
        for when, eye, look, lens, torch in MIRRORED
    ]
    return begins + [(one[0] + LONGER, *one[1:]) for one in found if one[0] >= JOINS]


def free(found):
    """Nobody goes through what there is in the lavatories, in the hall nor in between."""
    solid = [
        (x + a, y + b, x + c, y + d)
        for (x, y), things in ((plan.BATHS[0], baths.solid()), (plan.HALL[0], hall.solid()))
        for a, b, c, d in things
    ]
    for (_, one, *_), (when, other, *_) in zip(found, found[1:]):
        if when > MIRRORED[-1][0]:
            break
        for x, y in np.linspace(one[:2], other[:2], 40):
            off = [math.hypot(max(a - x, x - c, 0), max(b - y, y - d, 0)) for a, b, c, d in solid]
            assert min(off) > 0.22, f"through something at {when:.1f} s: {x:.2f}, {y:.2f}"


def by_the_banners(found):
    """How near one's head gets to a banner: they hang lower than that."""
    half, low = plan.BANNER[0] / 2, plan.BANNER[2] - plan.BANNER[1]
    nearest = (math.inf, 0.0)
    for (_, one, *_), (when, other, *_) in zip(found, found[1:]):
        for x, y, z in np.linspace(one, other, 40):
            for bx, by, turn in plan.BANNERS if low - 0.2 < z < plan.BANNER[2] else ():
                a = math.radians(turn)
                along = (x - bx) * math.cos(a) + (y - by) * math.sin(a)
                off = (y - by) * math.cos(a) - (x - bx) * math.sin(a)
                nearest = min(nearest, (math.hypot(max(abs(along) - half, 0), off), when))
    return nearest


def check(found, most=3.0):
    """It never goes back but in the museum's own time, no faster than `most` metres a second,
    and what is looked at is never where the eye is."""
    near, when = by_the_banners(found)
    assert near > 0.50, f"{near:.2f} m from a banner at {when:.1f} s"
    for (a, eye, *_), (b, other, *_) in zip(found, found[1:]):
        assert b > a, (a, b)
        fast = math.dist(eye, other) / (b - a)
        assert fast < most or b - a < 0.05, f"{fast:.1f} m/s at {a:.1f} s"
    for when, eye, look, *_ in found:
        assert math.dist(eye, look) > 0.5, when


def steady(found):
    """Nobody is made dizzy: the head neither jerks nor turns as if it were called."""
    whens = np.array([one[0] for one in found])
    whole = np.concatenate([[True], np.diff(whens) > 0.05])
    whens = whens[whole]
    eyes = np.array([one[1] for one in found])[whole]
    ways = np.array([one[2] for one in found])[whole] - eyes
    heading = np.degrees(np.unwrap(np.arctan2(ways[:, 1], ways[:, 0])))
    turns = np.gradient(heading, whens)
    jerks = np.linalg.norm(np.gradient(np.gradient(eyes, whens, axis=0), whens, axis=0), axis=1)
    fast, hard = int(np.abs(turns).argmax()), int(jerks.argmax())
    begins = np.abs(np.gradient(turns, whens))
    print(
        f"the fastest turn, {abs(turns[fast]):.0f} degrees a second at {whens[fast]:.1f} s; "
        f"begun at most at {begins.max():.0f} a second at {whens[int(begins.argmax())]:.1f} s; "
        f"and pushed at most by {jerks[hard]:.1f} m/s² at {whens[hard]:.1f} s"
    )
    assert abs(turns[fast]) < 85 and jerks[hard] < 2.5


def main():
    names = [name for name in sys.argv[1:] if not name.startswith("--")]
    found = by_the_open_one(places())
    check(found)
    if "--desk" not in sys.argv:
        found = from_the_mirror(found)
    found = smoothed(unhurried(found))
    check(found, 1.25 * WALKS)
    steady(found)
    if "--desk" not in sys.argv:
        free(found)
    dx, dy = plan.FIRST_CASE
    under = lambda when: 0.0 if "--desk" in sys.argv else float(np.interp(when, *zip(*UNDER)))  # noqa: E731, E501
    lines = [
        " ".join(f"{v:.3f}" for v in (when, x - dx, y - dy, z, p - dx, q - dy, r, lens, moment, torch, under(when)))
        for when, (x, y, z), (p, q, r), lens, moment, torch in found
    ]  # fmt: skip
    if names:
        with open(names[0], "w", encoding="utf-8") as file:
            file.write("\n".join([*lines, "the end"]) + "\n")
    print(f"{len(found)} places, {found[-1][0]:.0f} seconds")


if __name__ == "__main__":
    main()
