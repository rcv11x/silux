"""The stone of the fountain, cut as a mason would: a parapet of sixteen blocks with their
joints, each with its panel; a bowl carved in gores, as a shell; a drum with its flutes and
its mouldings, and the slab the last case stands on, with its dentils and its pearls. Its
edges are worn, more where one sits, and here and there there is a chip gone.

    python3 tools/museum/fountain.py        checks it

Only numbers, from the middle of the fountain. Its veins, its lime and where it is wet are
painted by the engine (`case.frag`, `veined`), that knows where water falls.
"""

import math

import numpy as np
import plan
from heap import Heap

STONE = "old marble"
# How many blocks the parapet is of, and how wide and deep a joint is.
BLOCKS, JOINT, DEEP = 16, 0.0045, 0.0050
# The gores of the bowl, the flutes of the drum, the dentils and the pearls of the slab.
GORES, FLUTES, DENTILS, PEARLS = 32, 20, 56, 96
# The bowl: how far it gets, where it stands and how tall it is.
BOWL, BOWL_FOOT, BOWL_TALL = 1.56, 0.36, 0.46


def _lumps(many, reach, rng):
    """Even noise round a ring, from -1 to 1: no two hands wore it the same."""
    turns = np.arange(many) * 2 * math.pi / many
    found = np.zeros(many)
    for k in range(3, reach):
        found += rng.normal() / k**0.6 * np.cos(k * turns + rng.uniform(0, 2 * math.pi))
    return found / np.abs(found).max()


def _ring(heap, rows):
    """A skin through several rounds of corners, each a table of as many places, from the
    foot up and out: closed round, and looking out."""
    rows = np.asarray(rows)
    height, many = rows.shape[:2]
    faces = []
    for j in range(height - 1):
        for k in range(many):
            n = (k + 1) % many
            faces.append((j * many + k, j * many + n, (j + 1) * many + n, (j + 1) * many + k))
    heap.add(STONE, rows.reshape(-1, 3), faces)


def _round(profile, turns, change=None):
    """The places of a profile, (radius, height), at each turn. `change`, how much in and how
    much down each of them is moved: a table for each, of profile by turns."""
    r, z = (np.array(each)[:, None] * np.ones(len(turns)) for each in zip(*profile))
    if change:
        r, z = r - change[0], z - change[1]
    return np.stack([r * np.cos(turns), r * np.sin(turns), z], axis=-1)


def _bent(points, soft):
    """A profile with each of its corners cut round: `soft`, how far from each, by its number."""
    made = []
    for n, here in enumerate(points):
        if n not in soft or n in (0, len(points) - 1):
            made.append(here)
            continue
        here = np.array(here, dtype=float)
        before, after = np.array(points[n - 1], float), np.array(points[n + 1], float)
        one = here + (before - here) / np.linalg.norm(before - here) * soft[n]
        other = here + (after - here) / np.linalg.norm(after - here) * soft[n]
        for share in (0.0, 0.25, 0.5, 0.75, 1.0):
            # The curve three points make.
            a, b = one + (here - one) * share, here + (other - here) * share
            made.append(tuple(a + (b - a) * share))
    return made


def parapet(heap):
    """To sit on. Its foot, a dado with a panel in each block, and a slab with a round nose."""
    rng = np.random.default_rng(3620)
    rim, pool, high = plan.RIM, plan.POOL, plan.RIM_HIGH
    face = rim - 0.055
    points = [
        (rim, 0.0), (rim, 0.040), (rim - 0.006, 0.046), (rim - 0.006, 0.054), (rim - 0.014, 0.064), (rim - 0.030, 0.070),
        (rim - 0.046, 0.080), (face, 0.092), (face, 0.104), (face, 0.116), (face, 0.120), (face, 0.262), (face, 0.266),
        (face, 0.278), (face, 0.288), (rim - 0.046, 0.294), (rim - 0.034, 0.300), (rim - 0.020, 0.312), (rim - 0.006, 0.322),
        (rim - 0.004, 0.330), (rim + 0.010, 0.332), (rim + 0.014, 0.340), (rim + 0.014, high), (pool - 0.014, high), (pool - 0.014, high - 0.052),
        (pool - 0.004, high - 0.066), (pool, high - 0.074), (pool, plan.WATER_LEVEL - 0.05),
    ]  # fmt: skip
    # The nose of the slab, that is what wears most, and its edge over the water.
    profile = _bent(points, {22: 0.022, 23: 0.014})
    # More of the top, for its light to say what falls on it.
    top = [n for n, (r, z) in enumerate(profile) if z >= high - 1e-9]
    a, b = profile[top[0]], profile[top[-1]]
    between = [(a[0] + (b[0] - a[0]) * k / 9, high) for k in range(1, 9)]
    profile = [*profile[: top[0] + 1], *between, *profile[top[-1] :]]
    heights, radii = np.array([z for _r, z in profile]), np.array([r for r, _z in profile])

    # Each block with enough turns between a joint and the next, and four at each joint.
    each, half = 2 * math.pi / BLOCKS, JOINT / 2 / rim
    inside = np.linspace(half * 2.4, each - half * 2.4, 30)
    turns = np.concatenate([np.r_[-half, 0.0, half, inside] + n * each for n in range(BLOCKS)])
    joint = np.zeros(len(turns))
    joint[1 :: len(inside) + 3] = 1.0
    along = np.mod(turns, each) / each

    inwards = np.zeros((len(profile), len(turns)))
    down = np.zeros_like(inwards)
    out = radii >= pool + 0.05
    seen = out | (heights >= high - 0.06)
    # The joints: on its face they go in, and on its top, down.
    is_top = (heights > high - 0.012) & (radii < rim + 0.004) & (radii > pool - 0.010)
    inwards[seen & ~is_top] += joint * DEEP
    down[is_top] += joint * DEEP
    # The panel of each block, sunk between two fillets.
    panel = (heights > 0.117) & (heights < 0.265) & out
    side = (along > 0.075) & (along < 0.925)
    inwards[panel] += np.where(side, 0.016, 0.0)
    fillet = ((heights > 0.103) & (heights <= 0.117) | (heights >= 0.265) & (heights < 0.279)) & out
    inwards[fillet] -= np.where((along > 0.060) & (along < 0.940), 0.004, 0.0)
    # What sitting wears: the nose, unevenly, and a hollow in the top of some blocks.
    worn = 0.5 + 0.5 * _lumps(len(turns), 40, rng)
    nose = np.exp(-(((heights - high) / 0.020) ** 2)) * np.exp(
        -(((radii - rim - 0.010) / 0.016) ** 2)
    )
    down += nose[:, None] * 0.0075 * worn
    inwards += nose[:, None] * 0.0060 * worn
    sat = rng.uniform(0.2, 1.0, BLOCKS)[np.floor(turns / each + 1e-6).astype(int) % BLOCKS]
    middle = np.exp(-(((radii - (rim + pool) / 2) / 0.11) ** 2)) * (heights > high - 1e-6)
    down += middle[:, None] * 0.0035 * sat * np.sin(math.pi * along) ** 2
    # And the chips: a bite of the edge, a finger or two wide.
    for _ in range(26):
        where, wide = rng.uniform(0, 2 * math.pi), rng.uniform(0.008, 0.026) / rim
        off = (turns - where + math.pi) % (2 * math.pi) - math.pi
        bite = np.exp(-((off / wide) ** 2)) * rng.uniform(0.35, 1.0)
        inwards += nose[:, None] * bite * 0.013
        down += nose[:, None] * bite * 0.011
    _ring(heap, _round(profile, turns, (inwards, down)))


def bowl(heap):
    """Carved outside in gores that open as they go up, with a cord under its lip, and
    smooth inside. Its lip dips where each thread of water leaves it."""
    rng = np.random.default_rng(1560)
    r, h = BOWL, BOWL_TALL
    many = GORES * 12
    turns = np.arange(many) * 2 * math.pi / many
    outside = [
        (0.300, 0.0),
        (0.318, 0.010),
        (0.318, 0.030),
        (0.335, 0.040),
        (0.360, 0.055),
        (0.420, 0.105),
    ]
    outside += [(0.500, 0.185), (0.590, 0.285), (0.680, 0.392), (0.765, 0.500), (0.840, 0.606), (0.900, 0.704), (0.945, 0.790), (0.968, 0.845)]  # fmt: skip
    cord = [(0.972, 0.858), (0.990, 0.866), (1.000, 0.882), (0.990, 0.898), (0.974, 0.906)]
    lip = [
        (0.982, 0.914),
        (1.012, 0.926),
        (1.030, 0.945),
        (1.036, 0.968),
        (1.030, 0.988),
        (1.012, 1.000),
    ]
    within = [(0.990, 1.000), (0.970, 0.990), (0.950, 0.965), (0.925, 0.915), (0.890, 0.850), (0.800, 0.690), (0.680, 0.530), (0.500, 0.390), (0.250, 0.315), (0.02, 0.300)]  # fmt: skip
    profile = [(a * r, b * h) for a, b in (*outside, *cord, *lip, *within)]
    up = np.array([b for _a, b in profile]) / h
    n_out, n_cord, n_lip = len(outside), len(cord), len(lip)
    inwards, down = np.zeros((len(profile), many)), np.zeros((len(profile), many))
    # Between a gore and the next, a groove; the gore itself, round as a finger.
    gore = np.abs(np.sin(turns * GORES / 2))
    deep = np.zeros(len(profile))
    deep[:n_out] = np.interp(
        up[:n_out], (0.03, 0.09, 0.50, 0.80, 0.85), (0.0, 0.010, 0.034, 0.040, 0.012)
    )
    inwards += deep[:, None] * (1 - gore**0.55)
    # The strands of the cord go aslant.
    strands = np.arange(n_out, n_out + n_cord)
    for k in strands:
        inwards[k] += 0.0045 * (0.5 + 0.5 * np.cos(turns * GORES * 4 + (k - n_out) * 1.3))
    edge = np.arange(n_out + n_cord, n_out + n_cord + n_lip + 2)
    worn = 0.5 + 0.5 * _lumps(many, 30, rng)
    down[edge] += 0.0045 * worn
    # Sixteen threads leave it, half way between those that fall in: see `plan.THREADS`.
    count, first = plan.THREADS[1][:2]
    off = (turns / (2 * math.pi) * count - first + 0.5) % 1.0 - 0.5
    spout = np.exp(-((off * 2 * math.pi / count * r / 0.030) ** 2))
    down[edge] += 0.014 * spout * np.linspace(0.4, 1.0, len(edge))[:, None]
    rows = _round(profile, turns, (inwards, down))
    rows[..., 2] += BOWL_FOOT
    _ring(heap, rows)


def drum(heap):
    """A stretch of a column: its base, its flutes, round at both ends, and its neck."""
    foot, tall, r = 0.52, 0.80, 0.56
    # Its base, up from what is under water in the bowl.
    base = [(0.665, 0.000), (0.665, 0.026), (0.655, 0.034), (0.668, 0.046), (0.672, 0.058), (0.664, 0.070), (0.640, 0.078), (0.622, 0.088), (0.616, 0.104), (0.622, 0.116), (0.630, 0.122), (0.630, 0.130), (0.606, 0.134)]  # fmt: skip
    turns = np.arange(FLUTES * 12) * 2 * math.pi / (FLUTES * 12)
    share = np.linspace(0, 1, 23)
    low, high = 0.142, 0.700
    shaft = [(r * 1.04 - 0.030 * s**1.6, low + (high - low) * s) for s in share]
    neck = [(0.556, 0.706), (0.572, 0.712), (0.578, 0.722), (0.572, 0.732), (0.558, 0.738), (0.558, 0.752), (0.584, 0.764), (0.600, 0.782), (0.602, tall)]  # fmt: skip
    profile = [*base, *shaft, *neck]
    inwards = np.zeros((len(profile), len(turns)))
    phase = (turns * FLUTES / (2 * math.pi)) % 1.0
    for k, s in enumerate(share):
        # A flute ends as a half round: narrower and narrower, and then nothing.
        end = min(s, 1 - s) * (high - low) / 0.052
        half = 0.40 * math.sqrt(max(1 - max(1 - end, 0) ** 2, 0.0))
        off = np.abs(phase - 0.5)
        if half > 0:
            # An arc, that meets the next one in a narrow edge.
            inwards[len(base) + k] = 0.030 * np.clip(1 - (off / half) ** 2, 0, 1) * min(half / 0.40, 1)  # fmt: skip
    rows = _round(profile, turns, (inwards, np.zeros_like(inwards)))
    rows[..., 2] += foot
    _ring(heap, rows)


def slab(heap):
    """What the last case stands on: a cornice, with its dentils and a string of pearls."""
    rng = np.random.default_rng(1030)
    foot = plan.LAST_CASE_FOOT
    many = 192
    turns = np.arange(many) * 2 * math.pi / many
    points = [
        (0.600, -0.190), (0.612, -0.186), (0.625, -0.172), (0.640, -0.160), (0.672, -0.152), (0.700, -0.148), (0.700, -0.134),
        (0.720, -0.130), (0.770, -0.118), (0.820, -0.110), (0.838, -0.106), (0.838, -0.076), (0.905, -0.074), (0.918, -0.068),
        (0.950, -0.062), (0.985, -0.058), (1.004, -0.052), (1.010, -0.044), (1.022, -0.040), (1.030, -0.036), (1.030, 0.0), (0.0, 0.0),
    ]  # fmt: skip
    profile = _bent(points[:-1] + [(0.90, 0.0)], {20: 0.011})
    profile += [(r, 0.0) for r in (0.80, 0.68, 0.52, 0.34, 0.16, 0.004)]
    inwards, down = np.zeros((len(profile), many)), np.zeros((len(profile), many))
    radii, heights = (np.array(each) for each in zip(*profile))
    nose = np.exp(-(((heights) / 0.012) ** 2)) * np.exp(-(((radii - 1.028) / 0.012) ** 2))
    worn = 0.5 + 0.5 * _lumps(many, 34, rng)
    inwards += nose[:, None] * 0.0035 * worn
    down += nose[:, None] * 0.0035 * worn
    rows = _round(profile, turns, (inwards, down))
    rows[..., 2] += foot
    _ring(heap, rows)
    for k in range(DENTILS):
        a = 2 * math.pi * (k + 0.5) / DENTILS
        low = (0.836, -0.0240, foot - 0.1035)
        heap.block(STONE, low, (0.880, 0.0240, foot - 0.0735), 0.0028, a, (0.0, 0.0))
    ball = [(0.0075 * math.sin(b), -0.0075 * math.cos(b)) for b in np.linspace(0, math.pi, 7)]
    for k in range(PEARLS):
        a = 2 * math.pi * k / PEARLS
        place = (0.7045 * math.cos(a), 0.7045 * math.sin(a), foot - 0.1410)
        heap.turned(STONE, place, ball, 8)


def steps(heap):
    """Two steps of eight sides under the bowl, that the water hardly covers."""
    for r, low, tall in ((plan.STEPS, plan.WATER_LEVEL - 0.10, 0.12), (1.62, plan.WATER_LEVEL + 0.02, 0.10)):  # fmt: skip
        profile = _bent([(r, 0.0), (r, tall), (r - 0.30, tall), (0.5, tall)], {1: 0.018})
        rows = []
        for q, z in profile:
            # Each side straight, with its corners taken off.
            many = 12
            line = []
            for k in range(8):
                a, b = (math.pi / 4 * (k + n) + math.pi / 8 for n in (0, 1))
                one, other = (q * np.array((math.cos(t), math.sin(t))) for t in (a, b))
                for share in np.linspace(0.02, 0.98, many):
                    line.append((*(one + (other - one) * share), low + z))
            rows.append(line)
        _ring(heap, rows)


def mouth():
    """One of the ten the drum pours by: a rose of bronze with eight petals and the spout in
    its middle, along `z` from the stone."""
    rows = ((0.058, -0.020, 0.0), (0.064, 0.000, 0.10), (0.062, 0.006, 0.14), (0.054, 0.011, 0.16), (0.044, 0.010, 0.12), (0.034, 0.006, 0.06),
            (0.027, 0.012, 0.0), (0.022, 0.024, 0.0), (0.0175, 0.032, 0.0), (0.0160, 0.052, 0.0), (0.0190, 0.056, 0.0), (0.0190, 0.064, 0.0), (0.0125, 0.065, 0.0), (0.0110, 0.030, 0.0))  # fmt: skip
    many = 64
    turns = np.arange(many) * 2 * math.pi / many
    petal = np.abs(np.cos(turns * 4))
    verts = []
    for r, z, much in rows:
        q = r * (1 - much * (1 - petal**0.6))
        # Each petal is a little raised along its middle.
        verts += zip(q * np.cos(turns), q * np.sin(turns), z + much * 0.030 * petal)
    faces = []
    for j in range(len(rows) - 1):
        for k in range(many):
            n = (k + 1) % many
            faces.append((j * many + k, j * many + n, (j + 1) * many + n, (j + 1) * many + k))
    return [tuple(float(v) for v in vert) for vert in verts], faces


def made():
    heap = Heap(long=99.0, start=-50.0)
    for part in (parapet, bowl, drum, slab, steps):
        part(heap)
    return heap


def check():
    heap = made()
    ((name, _),) = heap.parts
    assert name == STONE
    verts, faces = next(iter(heap.parts.values()))
    points = np.concatenate(verts)
    far = np.hypot(points[:, 0], points[:, 1])
    # `ending.rs` and the round count on these.
    assert far.max() < plan.RIM + 0.020 and points[:, 2].min() > -1e-9
    assert abs(points[:, 2].max() - plan.LAST_CASE_FOOT) < 0.002
    dry = points[far > plan.POOL + 0.03]
    assert abs(dry[:, 2].max() - plan.RIM_HIGH) < 1e-6
    # Every skin looks out of the stone: what it shuts, with what is under it, is its own.
    looks, up = 0, 0
    for face in faces:
        a, b, c = (points[k] for k in face[:3])
        way = np.cross(b - a, points[face[-1]] - a) if len(face) == 4 else np.cross(b - a, c - a)
        long = np.linalg.norm(way)
        if long < 1e-10:
            continue
        middle = points[list(face)].mean(axis=0)
        # On the outside of the parapet, away from the middle; on its top, up.
        if math.hypot(*middle[:2]) > plan.RIM - 0.02 and middle[2] < 0.30:
            looks += 1
            assert way[:2] @ middle[:2] > -0.2 * long * math.hypot(*middle[:2]), (
                middle,
                way / long,
            )
        if middle[2] > plan.RIM_HIGH - 1e-3 and math.hypot(*middle[:2]) > plan.POOL + 0.05:
            up += 1
            assert way[2] > 0, middle
    assert looks > 500 and up > 500
    # The water of the bowl stays in it, and each thread leaves by its dip.
    lip = points[
        (far > BOWL * 0.94) & (far < BOWL * 1.04) & (points[:, 2] > BOWL_FOOT + BOWL_TALL * 0.95)
    ]
    assert lip[:, 2].min() > BOWL_FOOT + 0.86 * BOWL_TALL
    print(f"the fountain is of one skin and looks out: {heap.triangles()} triangles")


if __name__ == "__main__":
    check()
