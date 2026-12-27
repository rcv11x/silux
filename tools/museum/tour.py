"""The round to come, as a way for the engine to follow (`tour.rs`): the one there is as far as
the courtyard and, from there, by the servers, up the service stairs, round the balcony, down
the spiral and to the fountain, that ends as it does now.

    python3 tools/museum/tour.py FILE     writes it
    silux_gpu --museum … --views FILE --round 0:179:60 --out FILM

It isn't the round, nor does a test know of it: it is only for one to be seen before the other
goes.
"""

import math
import sys

import gallery
import numpy as np
import plan
import stairs
from walk import EYES, LENGTH, round_of

# Until when it is the round there is, and from which moment of it on it is again.
LEAVES, BACK = 73.0, 78.0
# When one gets to the door of the servers, to the stairs, to the balcony, to the spiral and to
# its foot.
SERVERS, STAIRS, BALCONY, SPIRAL, FOOT = 80.0, 102.0, 115.0, 136.0, 147.0
OVER = FOOT + LENGTH - BACK
# Each step of it: when, the eye, what is looked at, the lens and how much of the torch is on.
UP = gallery.UP + EYES
S = (*plan.LAST_CASE, 2.30)
NEW = (
    (75.2, (22.4, 24.3, EYES), (25.6, 18.0, 1.60), 28, 1),
    (77.4, (25.0, 21.6, EYES), (27.6, 15.4, 1.50), 28, 1),
    (79.0, (25.7, 17.6, EYES), (28.6, 14.6, 1.45), 28, 1),
    (SERVERS + 0.4, (26.9, 14.5, EYES), (33.0, 14.4, 1.40), 26, 1),
    # Its lamps go out, and for a couple of seconds so does the torch: there is only a city of
    # pilots. Then, on again, to see what it is.
    (83.0, (29.3, 14.4, EYES), (36.0, 14.4, 1.35), 26, 0.9),
    (84.6, (30.2, 14.4, EYES), (37.2, 14.3, 1.28), 26, 0),
    (86.6, (31.4, 14.45, EYES), (36.6, 13.9, 1.20), 27, 0),
    (87.8, (32.1, 14.5, EYES), (36.0, 13.6, 1.12), 28, 0.9),
    (89.4, (33.0, 14.55, EYES), (35.6, 13.4, 1.05), 28, 1),
    (91.8, (34.2, 14.65, EYES), (35.4, 13.5, 0.95), 32, 1),
    (94.6, (36.2, 14.6, EYES), (39.0, 15.6, 1.30), 28, 0.9),
    (97.6, (38.3, 14.35, EYES), (42.0, 14.2, 1.30), 26, 0.9),
    (100.4, (40.3, 13.95, EYES), (41.9, 15.6, 1.45), 26, 1),
    (STAIRS, (41.65, 14.70, EYES), (41.75, 17.2, 1.70), 26, 1),
    (103.6, (41.74, 16.35, EYES), (39.6, 17.0, 2.40), 26, 1),
)
# Up the stairs: when and where along them; how high, `stairs.over` says. And when the museum's
# own time goes back on them, for its end to be the end.
GOES_BACK = 108.0
CLIMB = ((104.8, 41.05), (106.6, 39.2), (108.6, 37.2), (109.8, 36.0), (111.6, 34.1), (113.4, 32.1), (114.4, 30.6))  # fmt: skip
ABOVE = (
    (BALCONY + 0.4, (29.05, 17.40, UP), (28.8, 20.6, UP - 0.1), 26, 1),
    (116.8, (28.86, 19.60, UP), (27.0, 20.6, UP - 0.5), 26, 1),
    (118.2, (28.10, 20.50, UP), (22.0, 19.4, 3.4), 24, 1),
    # From up here one sees what it is.
    (120.4, (27.25, 20.90, UP), (20.6, 18.6, 0.6), 22, 1),
    (123.4, (27.15, 23.40, UP), (22.6, 19.6, 0.0), 22, 1),
    (125.8, (26.90, 25.20, UP), (21.4, 20.6, 0.0), 22, 1),
    (129.2, (23.20, 25.36, UP), (19.8, 20.8, 0.0), 22, 1),
    (132.4, (19.10, 25.36, UP), (17.6, 20.4, 0.0), 22, 1),
    (134.6, (16.40, 25.30, UP), (16.2, 21.8, 0.8), 24, 1),
    (SPIRAL, (15.05, 25.00, UP), (15.2, 22.2, 3.2), 26, 1),
)


def heading_of(picture):
    """What is looked at in one of the pictures of the round, some metres ahead."""
    flat, away = math.cos(picture["tilt"]), 4.0
    x, y, z = picture["eye"]
    a = picture["heading"]
    return x + math.cos(a) * flat * away, y + math.sin(a) * flat * away, z + math.sin(picture["tilt"]) * away  # fmt: skip


def places():
    """All of it, in the metres of the plan: when, the eye, what it looks at, the lens, the
    moment of the museum and the torch."""
    each, found = 4, []
    pictures = list(round_of(each))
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
        # A stride from the last step to where the round is by then.
        if picture["t"] >= BACK + 2.0:
            when = FOOT + picture["t"] - BACK
            found.append((when, picture["eye"], heading_of(picture), picture["lens"], picture["t"], 1.0))  # fmt: skip
    return found


def check(found):
    """It never goes back but in the museum's own time, no faster than somebody walks, and what
    is looked at is never where the eye is."""
    for (a, eye, *_), (b, other, *_) in zip(found, found[1:]):
        assert b > a, (a, b)
        fast = math.dist(eye, other) / (b - a)
        assert fast < 2.6 or b - a < 0.05, f"{fast:.1f} m/s at {a:.1f} s"
    for when, eye, look, *_ in found:
        assert math.dist(eye, look) > 0.5, when


def main():
    found = places()
    check(found)
    dx, dy = plan.FIRST_CASE
    lines = [
        " ".join(f"{v:.3f}" for v in (when, x - dx, y - dy, z, p - dx, q - dy, r, lens, moment, torch))
        for when, (x, y, z), (p, q, r), lens, moment, torch in found
    ]  # fmt: skip
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as file:
            file.write("\n".join(lines) + "\n")
    print(f"{len(found)} places, {found[-1][0]:.0f} seconds")


if __name__ == "__main__":
    main()
