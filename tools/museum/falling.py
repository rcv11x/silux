"""How a punched card falls: a sheet of 187 by 83 mm that weighs two grams and a half.
The air holds it back twelve times more flat than on edge, and pushes ahead of its
middle: that is why it sways, turns over and glides, and why no two do the same.

The model is the usual one of falling paper (Andersen, Pesavento and Wang, «Unsteady
aerodynamics of fluttering and tumbling plates», 2005), in three dimensions: what
pushes depends on how the sheet meets the air, plus the air it drags along with it.

Only numbers, no Blender:

    ../museo/blender/blender-5.2.6-linux-x64/5.2/python/bin/python3.13 \\
        tools/museum/falling.py     checks it against what real cards do
"""

import math

import numpy as np

G, AIR = 9.81, 1.2
LONG, WIDE = 0.1873, 0.0826
# Of the stock they were made of: 0.178 mm thick.
WEIGHS = 2.4e-3
AREA = LONG * WIDE
# How it is held back: flat, on edge, and how much it is lifted askew.
FLAT, EDGE, LIFT = 1.28, 0.05, 1.0
STEP, RATE = 1 / 1200, 60
CORNERS = np.array([(x, y, 0.0) for x in (-1, 1) for y in (-1, 1)]) * (LONG / 2, WIDE / 2, 0)
# Round its long side, round its short one, and round what crosses it, with the air it
# drags along.
_THIN = np.array([WIDE, LONG])
INERTIA = np.array(
    [
        WEIGHS * WIDE**2 / 12 + AIR * math.pi / 128 * WIDE**4 * LONG,
        WEIGHS * LONG**2 / 12 + AIR * math.pi / 128 * WIDE**2 * LONG**3 * 0.6,
        WEIGHS * (LONG**2 + WIDE**2) / 12,
    ]
)
DRAGGED = AIR * math.pi / 4 * WIDE**2 * LONG * 0.65


def matrices(turns):
    """Of quaternions (x, y, z, w): each one's three axes, as columns."""
    x, y, z, w = turns.T
    return np.stack(
        [
            np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
            np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
            np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1),
        ],
        1,
    )


def quaternions(axes):
    """The other way round."""
    m = np.asarray(axes, dtype=np.float64)
    found = np.empty((len(m), 4))
    for n, a in enumerate(m):
        trace = np.trace(a)
        four = [
            1 + 2 * a[0, 0] - trace,
            1 + 2 * a[1, 1] - trace,
            1 + 2 * a[2, 2] - trace,
            1 + trace,
        ]
        k = int(np.argmax(four))
        s = 2 * math.sqrt(max(four[k], 1e-12))
        if k == 3:
            q = ((a[2, 1] - a[1, 2]) / s, (a[0, 2] - a[2, 0]) / s, (a[1, 0] - a[0, 1]) / s, s / 4)
        else:
            i, j = (k + 1) % 3, (k + 2) % 3
            q = np.empty(4)
            q[k], q[i], q[j] = s / 4, (a[i, k] + a[k, i]) / s, (a[j, k] + a[k, j]) / s
            q[3] = (a[j, i] - a[i, j]) / s
        found[n] = q
    return found / np.linalg.norm(found, axis=1, keepdims=True)


def pushed(speed, spin):
    """What the air does to a card, in the card's own axes: how it pushes and how it
    turns it. `speed` and `spin` are its own, in those axes."""
    along, across = speed[:, :2], speed[:, 2]
    fast = np.linalg.norm(speed, axis=1) + 1e-9
    slide = np.linalg.norm(along, axis=1) + 1e-9
    # The sine and the cosine of how askew it meets the air.
    sine, cosine = np.abs(across) / fast, slide / fast
    press = 0.5 * AIR * AREA
    drag = EDGE + (FLAT - EDGE) * sine**2
    force = -press * drag[:, None] * fast[:, None] * speed
    # Askew, it is also pushed across the way it goes, towards its back.
    lift = press * LIFT * 2 * sine * cosine * fast
    into = along / slide[:, None]
    force[:, 2] -= np.sign(across) * lift * slide
    force[:, :2] += into * (lift * np.abs(across))[:, None]
    # And, turning, as a ball with spin is.
    force += 0.55 * AIR * AREA * WIDE * np.cross(spin * (1, 1, 0), speed)
    # It pushes ahead of the middle, the more so the more on edge it goes.
    wide = np.hypot(into[:, 0] * LONG, into[:, 1] * WIDE)
    ahead = 0.23 * wide * cosine**2
    arm = np.concatenate([into * ahead[:, None], np.zeros((len(speed), 1))], axis=1)
    turn = np.cross(arm, force * (0, 0, 1))
    # What it costs to turn over in the air: its far edges go fast.
    size = np.array([LONG * WIDE**4, WIDE * LONG**4]) / 64
    turn[:, :2] -= AIR * FLAT * size * np.abs(spin[:, :2]) * spin[:, :2]
    turn[:, :2] -= 0.35 * AIR * size / _THIN[None] * fast[:, None] * spin[:, :2]
    turn[:, 2] -= 2.0e-6 * spin[:, 2] + 6.0e-8 * np.abs(spin[:, 2]) * spin[:, 2]
    return force, turn


class Ground:
    """How high everything is, from above: the floor, what stands on it, and the cards
    that are already down."""

    CELL = 0.02

    def __init__(self, low, high, solids):
        """From one corner to another of the room; `solids`, the boxes there are, by
        their lowest corner and their highest."""
        self.low = np.asarray(low, dtype=np.float64)[:2]
        size = np.ceil((np.asarray(high)[:2] - self.low) / self.CELL).astype(int) + 1
        self.height, self.solids = np.zeros(size), [np.asarray(s, np.float64) for s in solids]
        for bottom, top in self.solids:
            a, b = self._cell(np.stack([bottom, top]))
            self.height[a[0] : b[0] + 1, a[1] : b[1] + 1] = np.maximum(
                self.height[a[0] : b[0] + 1, a[1] : b[1] + 1], top[2]
            )

        self.solid = self.height > 0

    def is_solid(self, points):
        """Whether there is something there, and not only the floor and its cards."""
        cell = self._cell(points)
        return self.solid[cell[..., 0], cell[..., 1]]

    def _cell(self, points):
        cell = np.floor((points[..., :2] - self.low) / self.CELL).astype(int)
        return np.clip(cell, 0, np.array(self.height.shape) - 1)

    def under(self, points):
        cell = self._cell(points)
        return self.height[cell[..., 0], cell[..., 1]]

    def lay(self, where, axes, loose):
        """A card stays there: as flat as what is under it lets it. Gives where its
        middle ends and its axes."""
        ahead = axes[:, 0] * (1, 1, 0)
        ahead /= np.linalg.norm(ahead) + 1e-9
        aside = np.cross((0, 0, 1), ahead)
        u, v = np.meshgrid(np.linspace(-0.5, 0.5, 11), np.linspace(-0.5, 0.5, 6))
        u, v = u.ravel() * LONG, v.ravel() * WIDE
        spots = where + np.outer(u, ahead) + np.outer(v, aside)
        high = self.under(spots)
        # Off the edge of a table, what is far below doesn't hold it; nor, beside one, its
        # top.
        near = high < where[2] + 0.06
        near |= ~near.any()
        held = near & (high > high[near].max() - 0.06)
        plane = np.stack([np.ones(held.sum()), u[held], v[held]], axis=1)
        (_, along, over), *_ = np.linalg.lstsq(plane, high[held], rcond=None)
        along, over = np.clip([along, over], -0.5, 0.5)
        middle = (high - along * u - over * v)[held].max() + loose
        x = ahead + (0, 0, along)
        x /= np.linalg.norm(x)
        z = np.cross(x, aside + (0, 0, over))
        z /= np.linalg.norm(z)
        z *= 1 if axes[2, 2] >= 0 else -1
        rests = np.array([*where[:2], middle])
        cell = self._cell(spots)
        there = middle + along * u + over * v + 0.0004
        np.maximum.at(self.height, (cell[:, 0], cell[:, 1]), np.where(held, there, 0))
        return rests, np.stack([x, np.cross(z, x), z], axis=1)


def fall(where, axes, speed, spin, begins, ground, rng, lasts=9.0, keep_off=None, wind=None):
    """Lets them go, each when it `begins`. Gives, of each, its places and its turns, so
    many a second (`RATE`) from when it begins until it lies still. `keep_off`: a ball,
    by its middle and how far, that none goes into: where one looks from. `wind`: how the
    air moves in some places at a moment."""
    count = len(where)
    where, speed, spin = (np.array(a, dtype=np.float64) for a in (where, speed, spin))
    turns = quaternions(axes)
    order = np.argsort(begins, kind="stable")
    ends = float(np.max(begins)) + lasts
    kept = [([], []) for _ in range(count)]
    still, calm = np.zeros(count, dtype=bool), np.zeros(count)
    every = round(1 / STEP / RATE)
    began = np.round((np.asarray(begins) - np.min(begins)) / STEP).astype(int)
    for step in range(int((ends - np.min(begins)) / STEP)):
        there = np.nonzero((began <= step) & ~still)[0]
        if not len(there):
            if (began <= step).all():
                break
            continue
        for n in there[(step - began[there]) % every == 0]:
            kept[n][0].append(where[n].copy())
            kept[n][1].append(turns[n].copy())
        m = matrices(turns[there])
        through = speed[there]
        if wind is not None:
            through = through - wind(where[there], np.min(begins) + step * STEP)
        own = np.einsum("nji,nj->ni", m, through)
        force, turn = pushed(own, spin[there])
        force = np.einsum("nij,nj->ni", m, force)
        force[:, 2] -= WEIGHS * G
        # Across, it drags the air with it, and weighs more.
        normal = m[:, :, 2]
        across = np.einsum("ni,ni->n", force, normal)
        gain = force / WEIGHS - normal * (across * (1 / WEIGHS - 1 / (WEIGHS + DRAGGED)))[:, None]
        speed[there] += gain * STEP
        w = spin[there]
        w = w + (turn - np.cross(w, INERTIA * w)) / INERTIA * STEP
        spin[there] = np.clip(w, -70, 70)
        where[there] += speed[there] * STEP
        held = _touch(there, where, speed, spin, m, ground, rng, keep_off)
        q = turns[there]
        w = spin[there]
        x, y, z, s = q.T
        a, b, c = w.T
        change = np.stack(
            [
                s * a + y * c - z * b,
                s * b + z * a - x * c,
                s * c + x * b - y * a,
                -x * a - y * b - z * c,
            ],
            axis=1,
        )
        q = q + 0.5 * STEP * change
        turns[there] = q / np.linalg.norm(q, axis=1, keepdims=True)
        # Slow and near what holds it: it stays, one after another as they come.
        moves = np.linalg.norm(speed[there], axis=1) + 0.05 * np.linalg.norm(spin[there], axis=1)
        low = where[there][:, 2] - ground.under(where[there]) < 0.05
        quiet = (low & (moves < 0.75)) | (held & (moves < 0.45))
        # One that leans on something trembles for ever: it is given less and less.
        calm[there] = np.where(quiet, calm[there] + STEP, np.maximum(calm[there] - STEP, 0))
        for n in there[calm[there] > 0.07]:
            still[n] = True
            _settle(n, kept[n], where, turns, ground, rng)
    for n in order[~still[order]]:
        _settle(n, kept[n], where, turns, ground, rng)
    return [(np.array(places), np.array(turned)) for places, turned in kept]


def _touch(there, where, speed, spin, m, ground, rng, keep_off):
    """What a card does on meeting something: it hardly bounces, it slides a little, and
    where it touches makes it turn. Gives which ones touch."""
    arms = np.einsum("nij,kj->nki", m, CORNERS)
    corners = where[there][:, None] + arms
    deep = ground.under(corners) - corners[..., 2]
    # Into the side of something, not onto it: see below. Under it there is floor too.
    beside = (deep > 0.05) & ground.is_solid(corners)
    deep = np.minimum(np.where(beside, -corners[..., 2], deep), 0.05)
    for k in range(4):
        hits = np.nonzero(deep[:, k] > 0)[0]
        if not len(hits):
            continue
        n, arm = there[hits], arms[hits, k]
        turning = np.einsum("nij,nj->ni", m[hits], spin[n])
        goes = speed[n] + np.cross(turning, arm)
        down = np.minimum(goes[:, 2], 0)
        push = np.zeros((len(hits), 3))
        push[:, 2] = -1.12 * down
        drags = np.linalg.norm(goes[:, :2], axis=1) + 1e-9
        slows = np.minimum(0.42 * push[:, 2] + 0.02, drags) / drags
        push[:, :2] = -goes[:, :2] * slows[:, None]
        # A quarter of what it weighs is over each corner.
        push *= 0.42 * WEIGHS
        speed[n] += push / WEIGHS
        spin[n] += np.einsum("nji,nj->ni", m[hits], np.cross(arm, push)) / INERTIA * 0.6
        spin[n] *= 0.985
        where[n, 2] += deep[hits, k] * 0.35
    spots = where[there]
    for bottom, top in ground.solids:
        into = np.minimum(spots - (bottom - 0.02), (top + 0.02) - spots)
        inside = np.nonzero((into > 0).all(axis=1) & (spots[:, 2] < top[2] - 0.03))[0]
        for i in inside:
            n = there[i]
            side = int(np.argmin(into[i, :2]))
            sign = 1 if spots[i, side] > (bottom[side] + top[side]) / 2 else -1
            where[n, side] += sign * into[i, side]
            speed[n, side] = sign * abs(speed[n, side]) * 0.25
            spin[n] += rng.normal(0, 5.0, 3)
    if keep_off is not None:
        middle, far = keep_off
        away = where[there] - middle
        long = np.linalg.norm(away, axis=1)
        for i in np.nonzero(long < far)[0]:
            n, out = there[i], away[i] / (long[i] + 1e-9)
            speed[n] += out * (1.5 * (far - long[i]) / far) * STEP * 60
    return (deep > -0.002).any(axis=1)


def _settle(n, kept, where, turns, ground, rng):
    """From how it was to how it lies, in a tenth of a second."""
    places, turned = kept
    axes = matrices(turns[n : n + 1])[0]
    rests, lies = ground.lay(where[n], axes, rng.uniform(0.0002, 0.0022))
    end = quaternions(lies[None])[0]
    begin = turns[n] if np.dot(turns[n], end) >= 0 else -turns[n]
    many = 7
    for k in range(1, many + 1):
        share = k / many
        share = share * share * (3 - 2 * share)
        q = begin * (1 - share) + end * share
        places.append(where[n] * (1 - share) + rests * share)
        turned.append(q / np.linalg.norm(q))
    where[n], turns[n] = rests, end


def check():
    """What is known of real ones: flat it falls at a metre and a half a second; turning
    over, slower than that and a few turns a second, going to one side; and dropped
    from a metre they scatter."""
    rng = np.random.default_rng(3)
    count = 60
    ground = Ground((-4, -4), (4, 4), [])
    tilt = rng.normal(0, 0.35, (count, 2))
    x = np.stack([np.cos(tilt[:, 0]), np.zeros(count), np.sin(tilt[:, 0])], -1)
    y = np.stack([np.zeros(count), np.cos(tilt[:, 1]), np.sin(tilt[:, 1])], -1)
    z = np.cross(x, y)
    z /= np.linalg.norm(z, axis=1, keepdims=True)
    axes = np.stack([x, np.cross(z, x), z], axis=2)
    where = np.tile((0.0, 0.0, 2.5), (count, 1))
    zero = np.zeros((count, 3))
    ways = fall(where, axes, zero, zero, np.arange(count) * 0.4, ground, rng)
    took = np.array([len(places) / RATE for places, _turns in ways])
    ends = np.array([places[-1] for places, _turns in ways])
    far = np.linalg.norm(ends[:, :2], axis=1)
    over = []
    for _places, turned in ways:
        up = matrices(turned)[:, 2, 2]
        over.append((np.diff(np.sign(up)) != 0).sum() / 2)
    print(f"from 2.5 m: {took.min():.2f} to {took.max():.2f} s, {np.median(took):.2f} the usual")
    print(f"they end {np.median(far):.2f} m away, {far.max():.2f} the furthest")
    print(f"turns over: {np.median(over):.1f} the usual, {max(over):.0f} the most")
    print(f"the pile is {ground.height.max() * 1000:.0f} mm high")
    # Two and a half metres at between 0.8 and 2.2 m/s.
    assert 1.1 < np.median(took) < 3.1, "they fall as something else does"
    assert took.max() / took.min() > 1.15, "all fall alike"
    assert 0.15 < np.median(far) < 2.5, "they don't glide as a card does"
    for places, turned in ways:
        assert np.isfinite(places).all() and np.isfinite(turned).all()
        assert places[:, 2].min() > -0.01, "one goes under the floor"
        jump = np.linalg.norm(np.diff(places, axis=0), axis=1).max() * RATE
        assert jump < 9.0, f"one jumps at {jump:.1f} m/s"
        assert matrices(turned[-1:])[0][2, 2] ** 2 > 0.6, "one ends on its edge"
    print("they fall as cards do")


if __name__ == "__main__":
    check()
