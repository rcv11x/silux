"""The ways of what moves by itself in the museum: where each thing is at every
moment of the round, worked out here once and only looked up by the engine. The
same moment always gives the same place, so every round is the same.

Only numbers, no Blender. A track is a row of poses, so many a second, each a turn
round a point and how far that point has gone from where the thing is taken out of
Blender. See `moves.rs`, that reads them.
"""

import math

import numpy as np

G = 9.81


class Tracks:
    """All of them, one after another. What asks for one keeps its number."""

    def __init__(self):
        self.told, self.poses, self.count = [], [], 0

    def add(self, pivot, start, rate, turns, moved, again=False):
        """`turns`, a quaternion (x, y, z, w) to each pose; `moved`, how far."""
        turns = np.asarray(turns, dtype=np.float64).reshape(-1, 4)
        moved = np.asarray(moved, dtype=np.float64).reshape(-1, 3)
        many = max(len(turns), len(moved))
        turns, moved = (np.broadcast_to(a, (many, a.shape[1])) for a in (turns, moved))
        # The shortest way from each to the next, for what goes between them.
        turns = turns.copy()
        for n in range(1, many):
            if np.dot(turns[n], turns[n - 1]) < 0:
                turns[n] *= -1
        self.told.append(
            [*(float(v) for v in pivot), start, rate, self.count, many, float(bool(again))]
        )
        self.poses.append(np.concatenate([turns, moved], axis=1).astype("<f4"))
        self.count += many
        return len(self.told) - 1

    def packed(self):
        """What the engine reads: the tracks and their poses."""
        told = np.array(self.told, dtype="<f4").reshape(-1, 8)
        poses = np.concatenate(self.poses) if self.poses else np.zeros((0, 7), dtype="<f4")
        return told, poses


def about(axis, angles):
    """Turns round an axis, as quaternions."""
    axis = np.asarray(axis, dtype=np.float64)
    axis = axis / np.linalg.norm(axis, axis=-1, keepdims=True)
    half = np.asarray(angles, dtype=np.float64)[..., None] / 2
    return np.concatenate([np.sin(half) * axis, np.cos(half)], axis=-1)


def times(one, other):
    """First `other` and then `one`."""
    a, b = np.asarray(one), np.asarray(other)
    va, vb, wa, wb = a[..., :3], b[..., :3], a[..., 3:], b[..., 3:]
    xyz = wa * vb + wb * va + np.cross(va, vb)
    return np.concatenate([xyz, wa * wb - np.sum(va * vb, axis=-1, keepdims=True)], axis=-1)


def undone(turn):
    return np.asarray(turn) * np.array([-1.0, -1.0, -1.0, 1.0])


# -- each thing -------------------------------------------------------------------


def swinging(tracks, nail, long, begins, taken, along=(1, 0, 0), much=1.0):
    """A lamp on its cord, that somebody brushes against on going by, or a handset
    on its own: it swings round its nail, `along` one way and a little askew, and
    dies away. `much`, how much of what the lamp does."""
    rate, lasts = 24.0, 58.0
    gone = np.arange(int(rate * lasts) + 1) / rate
    pace = math.sqrt(G / long)
    swing = 0.34 * much * np.exp(-gone / 13) * np.sin(pace * gone)
    other = 0.10 * much**4 * np.exp(-gone / 17) * np.sin(pace * gone * 0.985 + 0.4) * (1 - np.exp(-gone / 2))  # fmt: skip
    calm = 1 - np.clip((gone - lasts + 8) / 8, 0, 1) ** 2
    across = np.cross((0, 0, 1), along)
    turns = times(about(across, -swing * calm), about(along, other * calm))
    assert taken > begins + lasts, "it has to be still when it is taken"
    return tracks.add(nail, begins, rate, turns, [(0, 0, 0)])


def looping(tracks, starts, side, rng):
    """The loop of tape in a column: it goes down as its reel gives more and up as
    it is asked for, never the same twice in a while, and the other's, contrary."""
    rate, lasts = 12.0, 26.0
    now = np.arange(int(rate * lasts)) / rate
    turn = 2 * math.pi * now / lasts
    a, b, c = rng.uniform(0, 2 * math.pi, 3)
    way = 0.062 * np.sin(4 * turn + a) + 0.030 * np.sin(11 * turn + b) + 0.016 * np.sin(19 * turn + c)  # fmt: skip
    # It starts from where it hangs.
    way = side * (way - way[0])
    moved = np.stack([0 * way, 0 * way, way], axis=1)
    return tracks.add((0, 0, 0), starts, rate, [(0, 0, 0, 1)], moved, again=True)


def needle(tracks, foot, share, starts, quick, axis, rng):
    """A meter's needle, which is drawn where it stays: at nought until the
    machine starts, past its place with the pull and then trembling on it."""
    rate, before, lasts = 15.0, 1.0, 104.0
    now = np.arange(int(rate * lasts) + 1) / rate - before
    wait = rng.uniform(0.0, 0.5)
    gone = np.maximum(now - wait, 0.0)
    up = 1 - np.exp(-gone / 0.16) * np.cos(gone * 9.0)
    pull = 0.55 * np.exp(-(((gone - 0.35) / 0.25) ** 2)) * (gone > 0)
    a, b, c = rng.uniform(0, 2 * math.pi, 3)
    tremble = 0.018 * np.sin(now * 2.1 + a) + 0.012 * np.sin(now * 5.3 + b)
    if quick:
        tremble = tremble * 2.2 + 0.05 * np.sin(now * 0.9 + c)
    found = np.clip(share * up + pull * (1 - share) + tremble * up, 0.0, 1.04)
    # From 140 degrees, at nought, to 40.
    angles = np.radians(100.0) * (found - share)
    return tracks.add(foot, starts - before, rate, about(axis, angles), [(0, 0, 0)])


def dripping(tracks, middle, high, water, every):
    """A drop from the skylight: it falls, and until the next it isn't there."""
    rate = 60.0
    now = np.arange(int(rate * every)) / rate
    z = high - G / 2 * now**2
    gone = z < water - 0.02
    moved = np.stack([0 * z, 0 * z, np.where(gone, water - 1.0, z) - middle[2]], axis=1)
    return tracks.add(middle, 0.0, rate, [(0, 0, 0, 1)], moved, again=True)


def when_it_hits(high, water):
    return math.sqrt(2 * (high - water) / G)


def paper(tracks, step, lines, every, starts):
    """Paper a printer pushes up a line at a time: after as many lines as its
    drawing has before it repeats, it is where it was and nobody can tell."""
    rate = 30.0
    now = np.arange(int(rate * every * lines)) / rate
    line, share = np.floor(now / every), (now / every) % 1.0
    # Still while it types, and a quick pull at the end of each line.
    pulled = np.clip((share - 0.86) / 0.14, 0, 1)
    up = (line + pulled * pulled * (3 - 2 * pulled)) * step
    moved = up[:, None] * np.array([[0.0, 0.0, 1.0]])
    return tracks.add((0, 0, 0), starts, rate, [(0, 0, 0, 1)], moved, again=True)


# When something throws sparks, how strong each time and where: one as the machine
# starts, a few more along the round, and closer and closer together at its end.
SPARKS = (
    (29.2, 0.6, "machine"),
    (50.4, 0.8, "panel"),
    (62.9, 0.8, "panel"),
    (74.4, 0.8, "way"),
    (83.4, 0.9, "way"),
    (89.4, 0.9, "way"),
    (95.6, 0.9, "last"),
    (98.0, 1.0, "last"),
    (99.8, 1.0, "last"),
    (101.3, 1.0, "last"),
    (102.6, 1.0, "last"),
)
EMBERS = 13


def sparks(tracks, places, rng):
    """What flies off each time: little embers that go up a hand, fall, bounce once
    or twice and lie there until they are cold. `places`, each with where it is,
    how high the floor is and which way it throws. It gives the first track and
    how many there are, and where each ends."""
    rate, lasts, first, rest = 60.0, 1.7, None, []
    now = np.arange(int(rate * lasts) + 1) / rate
    for when, strong, place in SPARKS:
        spot, floor, way = (np.asarray(v, dtype=np.float64) for v in places[place])
        for _k in range(EMBERS):
            speed = way * rng.uniform(0.4, 1.6) + rng.normal(0, 0.55, 3) * (1, 1, 0.7)
            speed = speed * (0.7 + 0.5 * strong) + np.array([0, 0, rng.uniform(0.2, 1.3)])
            here, points = spot + rng.normal(0, 0.008, 3), []
            for _step in now:
                points.append(here.copy())
                speed = speed * (1 - 1.1 / rate) - np.array([0, 0, G / rate])
                here = here + speed / rate
                if here[2] < floor + 0.004:
                    here[2] = floor + 0.004
                    bounce = rng.uniform(0.18, 0.42) if speed[2] < -0.5 else 0.0
                    speed = np.array([speed[0] * 0.55, speed[1] * 0.55, -speed[2] * bounce])
            points = np.array(points)
            ahead = np.gradient(points, axis=0)
            long = np.linalg.norm(ahead, axis=1, keepdims=True)
            # Lying still they look where they were going.
            for n in range(1, len(ahead)):
                if long[n] < 1e-4:
                    ahead[n], long[n] = ahead[n - 1], long[n - 1]
            ahead = ahead / np.maximum(long, 1e-9)
            turns = np.array([_from_x(a) for a in ahead])
            # Before and after, where nobody sees them.
            under = np.array([0, 0, floor - 1.5])
            under = np.array([spot[0], spot[1], under[2]])
            points = np.concatenate([[under], points, [under]])
            turns = np.concatenate([[turns[0]], turns, [turns[-1]]])
            track = tracks.add(under, when - 1 / rate, rate, turns, points - under)
            first = track if first is None else first
            rest.append(under)
    return first, rest


def _from_x(way):
    """The turn that takes +X to `way`."""
    way = np.asarray(way, dtype=np.float64)
    axis = np.cross((1.0, 0.0, 0.0), way)
    size = np.linalg.norm(axis)
    if size < 1e-6:
        return np.array([0, 0, 0, 1.0]) if way[0] > 0 else np.array([0, 0, 1.0, 0])
    return about(axis / size, math.atan2(size, way[0]))


def flashing(tracks, places):
    """Where the light of those sparks is: in the place of each, from well before
    it to well after."""
    rate = 10.0
    now = np.arange(int(rate * 126)) / rate
    times_, names = [s[0] for s in SPARKS], [s[2] for s in SPARKS]
    turns, moved = [], []
    base = np.asarray(places[names[0]][0], dtype=np.float64)
    for moment in now:
        # The next one, or the last while it is still hot.
        n = next((k for k, t in enumerate(times_) if moment < t + 1.4), len(times_) - 1)
        spot, _floor, way = (np.asarray(v, dtype=np.float64) for v in places[names[n]])
        turns.append(_from_x(way / np.linalg.norm(way)))
        moved.append(spot - base)
    return base, tracks.add(base, 0.0, rate, turns, moved)


class Cards:
    """Cards of 187 by 83 mm that a punch throws up and the air slows down, each
    with its track. `floor`, how high the ground is."""

    LONG, WIDE = 0.0935, 0.0415

    def __init__(self, tracks, mouth, begins, rng, count=520):
        """`mouth`, where they come out of, in the scene's metres."""
        rate, lasts = 24.0, 4.6
        heading, speed = rng.normal(-0.10, 0.62, count), rng.uniform(3.0, 11.0, count)
        launch = np.stack(
            [np.cos(heading) * speed, np.sin(heading) * speed, rng.uniform(3.5, 9.5, count)], axis=1
        )
        start = begins + np.sort(rng.uniform(0, 1, count)) ** 1.4 * 3.2
        axes = rng.normal(size=(count, 3))
        axes /= np.linalg.norm(axes, axis=1, keepdims=True)
        spin = rng.uniform(3, 11, count)
        base = np.asarray(mouth) + rng.uniform(-0.07, 0.07, (count, 3)) * (1, 1, 0.3)
        now = np.arange(int(rate * lasts) + 1) / rate
        # Air slows a card down so much that it falls at 1.9 m/s and no more.
        k, self.rest, self.first = G / 1.9, [], None
        for n in range(count):
            slowed = 1 - np.exp(-k * now)
            where = base[n] + launch[n] * slowed[:, None] / k * np.array([2.4, 2.4, 1.6])
            where[:, 2] += (G / k**2) * slowed - G / k * now
            # A card slides from side to side as it comes down.
            side = 0.10 * np.sin(now * (3.0 + 2.0 * (n % 5) / 5) + n) * np.clip(now - 0.6, 0, 1)
            where[:, 0] += side * math.cos(n)
            where[:, 1] += side * math.sin(n)
            lies = 0.003 + 0.009 * ((n * 7) % 11) / 11
            down = np.nonzero(where[:, 2] <= lies)[0]
            last = int(down[0]) if len(down) else len(now) - 1
            where[last:] = where[last]
            where[last:, 2] = lies
            flat = about((0, 0, 1), rng.uniform(0, 2 * math.pi))
            if rng.random() < 0.5:
                flat = times(flat, about((1, 0, 0), math.pi))
            flying = about(axes[n], spin[n] * now)
            # In the last tenths of a second it settles as it will lie.
            share = np.clip((now - now[last] + 0.35) / 0.35, 0, 1)[:, None]
            near = np.where(np.sum(flying * flat, axis=1, keepdims=True) < 0, -flat, flat)
            turned = flying * (1 - share) + near * share
            turned /= np.linalg.norm(turned, axis=1, keepdims=True)
            # Until it is thrown it waits inside.
            where = np.concatenate([[base[n] - (0, 0, 0.12)], where])
            turned = np.concatenate([[flat], turned])
            track = tracks.add(where[-1], start[n] - 1 / rate, rate, times(turned, undone(flat)), where - where[-1])  # fmt: skip
            self.first = track if self.first is None else self.first
            self.rest.append((where[-1], flat))
        self.count = count


def turned(points, turn):
    """Points turned as a quaternion says."""
    v, w = np.asarray(turn[:3]), turn[3]
    points = np.asarray(points, dtype=np.float64)
    twice = 2 * np.cross(v, points)
    return points + w * twice + np.cross(v, twice)


def check():
    """Nothing jumps, nothing goes under the floor, what begins again ends where it
    began, and no two sparks come too close together."""

    def steps(tracks, n):
        told, poses = tracks.packed()
        first, many = int(told[n][5]), int(told[n][6])
        return told[n], poses[first : first + many]

    rng, tracks = np.random.default_rng(5), Tracks()
    lamp = swinging(tracks, (0, 0, 4.5), 1.8, 20.0, 90.0)
    loop = looping(tracks, 50.0, 1, rng)
    hand = needle(tracks, (0, 0, 2), 0.6, 25.0, True, (0, 1, 0), rng)
    sheet = paper(tracks, 0.0118, 3, 1.7, 0.0)
    for n, most in ((lamp, 0.05), (loop, 0.05), (hand, 0.60), (sheet, 0.03)):
        told, poses = steps(tracks, n)
        jump = np.abs(np.diff(poses, axis=0)).max()
        assert jump < most, f"track {n} jumps {jump:.3f}"
        assert np.allclose(np.linalg.norm(poses[:, :4], axis=1), 1.0, atol=1e-5)
        if told[7] and n != sheet:
            assert np.abs(poses[0] - poses[-1]).max() < most, f"track {n} begins again with a jump"
    # The lamp is still where it was taken out of Blender.
    assert abs(steps(tracks, lamp)[1][-1][3]) > 0.99999
    # The paper goes up as much as its drawing takes to repeat.
    assert abs(steps(tracks, sheet)[1][-1][6] - 3 * 0.0118) < 0.002

    cards = Cards(tracks, (0, 0, 1.0), 44.6, rng, 120)
    for k in range(cards.count):
        told, poses = steps(tracks, cards.first + k)
        assert (told[2] + poses[1:, 6]).min() > 0, f"card {k} goes under the floor"
        assert np.abs(poses[-1] - (0, 0, 0, 1, 0, 0, 0)).max() < 1e-4 or abs(poses[-1][3]) > 0.999

    apart = np.diff([when for when, _strong, _place in SPARKS])
    assert apart.min() >= 1.0, "two sparks come too close together"
    assert apart[-3:].max() < apart[:3].min(), "they have to come closer as the end does"
    places = {name: ((0, 0, 1.2), 0.0, (0.5, 0, 0.5)) for _w, _s, name in SPARKS}
    first, rest = sparks(tracks, places, rng)
    assert len(rest) == len(SPARKS) * EMBERS
    for k in range(len(rest)):
        told, poses = steps(tracks, first + k)
        assert (told[2] + poses[1:-1, 6]).min() > 0, f"ember {k} goes under the floor"
    print(f"{len(tracks.told)} ways, and nothing jumps")


if __name__ == "__main__":
    check()
