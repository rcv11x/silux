"""The guard's skin, laid flat: the colour of MakeHuman's own, that is CC0, and over it what
nobody could tell from two metres and everybody misses: pores, the lines of fifty years, each
hair he hasn't shaved since the morning, his brows and the veins of his nose. No Blender.

    python3 tools/museum/guard_skin.py [FOLDER]      makes it; without a folder, only checks it

His head is laid as the globe is on a map, with more room for what is ahead than for what is
under his cap (`laid`). It keeps three pictures: his colour, how each point leans from the
surface it is on, and four numbers: how rough it is, how much light goes through it, how much
of it is hair, and how much of a hollow it is.
"""

import pathlib
import sys

import numpy as np
from guard_body import FOLDER, Body
from guard_cloth import finer, normals
from guard_face import marks, ramp

WIDE, TALL = 4096, 2048
# From where his head is laid, and how much closer together what is ahead is.
CENTRE, AHEAD = np.array([0.0, 0.098, 1.600]), 0.42
PIECES = FOLDER.parent / "piezas"
SKIN = "middleage_lightskinned_male_diffuse.png"


def laid(p):
    """Where on the map each place of his head is, from nought to one."""
    way = p - CENTRE
    turn = np.arctan2(way[..., 0], way[..., 1]) / np.pi
    up = np.arctan2(way[..., 2], np.hypot(way[..., 0], way[..., 1])) / (np.pi / 2)
    return 0.5 + 0.5 * turn * (1 + AHEAD * (1 - turn * turn)), 0.5 - 0.5 * up * (
        1 + 0.3 * (1 - up * up)
    )


def chance(cells):
    """A number for each cell, always the same."""
    n = (cells[..., 0] * 73856093) ^ (cells[..., 1] * 19349663) ^ (cells[..., 2] * 83492791)
    n = ((n ^ (n >> 13)) * 1274126177) & 0x7FFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF).astype(np.float32) / 16777215


def lumps(p):
    base = np.floor(p)
    f = (p - base).astype(np.float32)
    f, base = f * f * (3 - 2 * f), base.astype(np.int64)
    x, y, z = f[..., 0], f[..., 1], f[..., 2]
    c = [chance(base + (i, j, k)) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    near = (c[0] * (1 - z) + c[1] * z) * (1 - y) + (c[2] * (1 - z) + c[3] * z) * y
    far = (c[4] * (1 - z) + c[5] * z) * (1 - y) + (c[6] * (1 - z) + c[7] * z) * y
    return near * (1 - x) + far * x


def cloud(p, times):
    total = sum(lumps(p * 2.0**k + 7.3 * k) * 0.5**k for k in range(times))
    return total / sum(0.5**k for k in range(times))


def dots(p, cell):
    """How far the nearest of some places, one to each cell, is, in metres; and a number of its
    own."""
    q = p / cell
    base = np.floor(q).astype(np.int64)
    best, own = np.full(p.shape[:-1], 9.0, np.float32), np.zeros(p.shape[:-1], np.float32)
    for step in np.ndindex(3, 3, 3):
        c = base + np.array(step) - 1
        spot = c + 0.5 + 0.75 * (np.stack([chance(c), chance(c + 31), chance(c + 77)], -1) - 0.5)
        far = np.sqrt(((q - spot) ** 2).sum(-1)).astype(np.float32)
        closer = far < best
        best, own = np.where(closer, far, best), np.where(closer, chance(c + 151), own)
    return best * cell, own


def to_line(p, line):
    """How far each place is from a line of points, and how far along it that is."""
    best, share = np.full(len(p), 9.0), np.zeros(len(p))
    line = np.asarray(line, float)
    lengths = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    for k, (a, b) in enumerate(zip(line, line[1:])):
        way = b - a
        t = np.clip((p - a) @ way / (way @ way), 0, 1)
        far = np.linalg.norm(p - a - t[:, None] * way, axis=1)
        closer = far < best
        best = np.where(closer, far, best)
        share = np.where(
            closer, (lengths[k] + t * (lengths[k + 1] - lengths[k])) / lengths[-1], share
        )
    return best, share


def lines():
    """The lines of his face, seen from ahead: each as points across and up, how deep it is and
    how wide, in metres."""
    found = []
    for k, (up, deep) in enumerate(
        ((1.6575, 0.00036), (1.6680, 0.00052), (1.6795, 0.00044), (1.6900, 0.00026))
    ):
        x = np.linspace(-0.046 + 0.004 * k, 0.043 - 0.003 * k, 13)
        wave = 0.0022 * np.cos(x / 0.021 + 0.3 * k) + 0.0009 * np.sin(x / 0.0066 + 1.9 * k)
        found.append((np.stack([x, up + wave], 1), deep, 0.0011))
    # Between his brows.
    found.append((((-0.0062, 1.6270), (-0.0072, 1.6350), (-0.0060, 1.6455)), 0.00060, 0.0010))
    found.append((((0.0066, 1.6285), (0.0070, 1.6350), (0.0064, 1.6420)), 0.00042, 0.0009))
    for side in (-1, 1):
        # By his eyes, from laughing and from looking at the dark.
        for angle, long, deep in (
            (34, 0.013, 0.00030),
            (14, 0.017, 0.00046),
            (-7, 0.018, 0.00050),
            (-27, 0.015, 0.00036),
            (-45, 0.012, 0.00022),
        ):
            a = np.radians(angle + 3 * side)
            t = np.linspace(0.0025, long, 6)
            bend = 9 * t * t * np.sign(angle)
            found.append(
                (
                    np.stack([side * (0.0465 + t * np.cos(a)), 1.6165 + t * np.sin(a) - bend], 1),
                    deep,
                    0.0007,
                )
            )
        # Under them.
        for far, deep in ((0.0118, 0.00034), (0.0158, 0.00026)):
            a = np.radians(np.linspace(-150, -28, 9))
            found.append(
                (
                    np.stack(
                        [
                            side * (0.029 - far * 1.25 * np.cos(a)) * 1.0,
                            1.6195 + far * np.sin(a) * 0.86,
                        ],
                        1,
                    ),
                    deep,
                    0.0009,
                )
            )
        # From the nose to the mouth, and past it.
        found.append(
            (
                (
                    (side * 0.0195, 1.5740),
                    (side * 0.0235, 1.5660),
                    (side * 0.0288, 1.5560),
                    (side * 0.0318, 1.5465 + 0.001 * side),
                    (side * 0.0326, 1.5380),
                ),
                0.00040,
                0.0021,
            )
        )
        found.append(
            (
                ((side * 0.0282, 1.5370), (side * 0.0296, 1.5300), (side * 0.0290, 1.5225)),
                0.00018,
                0.0016,
            )
        )
    return found


def creases(p):
    """How deep the lines are in each place."""
    found = np.zeros(len(p))
    ahead = (p[:, 1] > 0.128) & (p[:, 2] > 1.50)
    q = p[ahead][:, [0, 2]] + 0.0011 * (
        np.stack([lumps(p[ahead] / 0.0055), lumps(p[ahead] / 0.0055 + 9)], 1) - 0.5
    )
    deep = np.zeros(len(q))
    for line, much, wide in lines():
        far, share = to_line(q, line)
        # A fold is not a cut: skin sinks to it little by little from both sides, and only at
        # its bottom is there a line, that comes and goes.
        there = np.sin(np.pi * np.clip(share, 0.0, 1.0)) ** 0.8
        sinks = 0.62 * np.exp(-((far / (2.6 * wide)) ** 2)) + 0.38 * np.exp(
            -((far / (0.55 * wide)) ** 2)
        ) * np.clip(
            0.3 + 1.2 * lumps(np.stack([share * 9, share * 0, share * 0 + much * 1e4], 1)), 0, 1
        )
        deep += much * sinks * there
    # And between them, the finest ones, that cross.
    near = np.clip(deep / 0.0003, 0, 1)
    fine = np.abs(cloud(np.stack([q[:, 0] / 0.0042, q[:, 1] / 0.0011, q[:, 0] * 0], 1), 2) - 0.5)
    deep += 0.00006 * np.clip(1 - fine / 0.05, 0, 1) * (0.25 + 0.75 * near)
    found[ahead] = deep
    # Round his neck.
    for up in (1.4660, 1.4520):
        off = p[:, 2] - up - 0.004 * np.sin(p[:, 0] / 0.03) - 0.10 * (p[:, 1] - 0.13)
        found += 0.0006 * np.exp(-((off / 0.0016) ** 2)) * (p[:, 1] > 0.07)
    return found


def told(p, colour, ear):
    """What the skin is like at those places of his head: its colour, how high it stands, how
    rough it is, how much light goes through it and how much of it is hair. `ear`, how much of
    one each is: they have no hair, and blood near."""
    beard, brow, lip, oil, red, hair = marks(p).T.astype(np.float32)
    beard, hair = beard * ramp(0.6, 0.2, ear), hair * ramp(0.55, 0.15, ear)
    red = np.maximum(red, 0.85 * ear)
    deep = creases(p)
    pores, own = dots(p, 0.00092)
    pore = np.clip(1 - pores / (0.00022 + 0.00020 * oil), 0, 1) * (1 - lip) * (0.45 + 0.55 * own)
    leather = cloud(p / 0.0016, 2)
    # The lips have folds up and down, no two as deep.
    fold = p[:, 0] + 0.0010 * (lumps(p / 0.0024) - 0.5)
    grooves = (
        np.clip(1 - np.abs((fold / 0.00125) % 1 - 0.5) * 3.2, 0, 1)
        * np.clip(
            1.6 * lumps(np.stack([fold / 0.0021, p[:, 2] / 0.006, p[:, 0] * 0], 1)) - 0.35, 0, 1
        )
        * lip**2
    )
    high = -0.00005 * pore + 0.00004 * leather - 0.00011 * grooves - deep

    colour = (
        colour
        * (0.88 + 0.24 * cloud(p / 0.012, 3))[:, None]
        * (0.95 + 0.10 * cloud(p / 0.0024 + 4, 2))[:, None]
    )
    # Blood: more where it is near, and not even there the same all over.
    much = red * (0.55 + 0.7 * cloud(p / 0.006 + 2, 2))
    colour = colour * (1 + (np.array((1.08, 0.76, 0.72)) - 1) * much[:, None])
    colour = colour * (1 + (np.array((0.90, 0.72, 0.72)) - 1) * (lip * 0.6)[:, None])
    # Little veins by the wings of his nose, and the dark under his eyes.
    x, z = np.abs(p[:, 0]), p[:, 2]
    beside = np.exp(-(((x - 0.017) / 0.009) ** 2) - ((z - 1.573) / 0.009) ** 2) * (p[:, 1] > 0.17)
    vein = np.clip(1 - np.abs(cloud(p / 0.0042 + 21, 2) - 0.5) / 0.018, 0, 1) * beside
    colour = colour * (1 - vein[:, None] * np.array((0.08, 0.34, 0.30)))
    under = np.exp(-(((x - 0.029) / 0.013) ** 2) - ((z - 1.6060) / 0.0062) ** 2) * (p[:, 1] > 0.15)
    colour = colour * (1 - under[:, None] * np.array((0.20, 0.27, 0.20)))
    # What the sun leaves in fifty years: round, of every size, and few.
    far, own = dots(p + 0.0006 * (lumps(p / 0.0016)[:, None] - 0.5), 0.0085)
    size = 0.0004 + 0.0016 * own**3
    spots = np.clip((size - far) / (0.35 * size), 0, 1) * (0.35 + 0.65 * own) * (own > 0.45)
    colour = colour * (1 - (spots * 0.50)[:, None] * np.array((0.26, 0.40, 0.50)))
    colour = (
        colour * (1 - np.clip(deep / 0.0007, 0, 1) * 0.09)[:, None] * (1 - 0.16 * pore)[:, None]
    )

    # A day's beard: a shade under the skin.
    thick = beard * (0.50 + 0.75 * cloud(p / 0.013 + 5, 2))
    colour = colour * (1 - thick[:, None] * np.array((0.34, 0.27, 0.20)))
    # And under his brows skin is darker too. Their hairs are drawn one by one: see `grown`.
    colour = colour * (1 - (brow * 0.34)[:, None] * np.array((1.0, 0.95, 0.88)))

    # What shows of his hair: short, going grey, all of it combed back and down.
    turn = np.arctan2(p[:, 0], p[:, 1] - 0.10) * 0.085
    flows = p[:, 2] + 0.45 * p[:, 1]
    warp = 0.0016 * (cloud(p / 0.009, 2) - 0.5)
    strands = 0.5 * lumps(
        np.stack([(turn + warp) / 0.00030, flows / 0.0100, x * 0], 1)
    ) + 0.5 * lumps(np.stack([(turn + 1.6 * warp) / 0.00062, flows / 0.0150, x * 0 + 5], 1))
    locks = cloud(p / 0.0085 + 2, 2)
    cover = np.clip((hair * (1.10 + 0.40 * locks) - 0.16 - 0.60 * (1 - strands)) * 2.8, 0, 1)
    grey = np.clip(
        (
            lumps(np.stack([turn / 0.00042, flows / 0.022, x * 0 + 9], 1))
            - 0.52
            + 0.30 * ramp(1.665, 1.600, z)
        )
        / 0.14,
        0,
        1,
    )
    tone = (
        np.array((0.036, 0.029, 0.024)) * (1 - grey[:, None])
        + np.array((0.215, 0.205, 0.190)) * grey[:, None]
    )
    colour = (
        colour * (1 - cover[:, None]) + tone * (0.30 + 1.05 * strands)[:, None] * cover[:, None]
    )
    high = high + cover * (0.0011 * strands + 0.0008 * locks)

    rough = 0.56 - 0.13 * oil - 0.12 * lip + 0.09 * thick + 0.10 * (leather - 0.5) + 0.05 * pore
    rough = rough * (1 - cover) + (0.52 - 0.12 * strands) * cover
    # Through his ears and the wings of his nose, light gets.
    wing = np.exp(-(((x - 0.014) / 0.006) ** 2) - ((z - 1.568) / 0.007) ** 2) * (p[:, 1] > 0.195)
    through = np.clip(ear + 0.5 * wing, 0, 1) * (1 - cover)
    return colour, high, np.clip(rough, 0.2, 0.9), through, cover


def grown(places, valid, colour, high, seed=50):
    """The hairs that are seen one by one, laid over the map: what has grown since the morning
    and his brows. Each comes out of the skin somewhere, goes its own way and thins out."""
    rng = np.random.default_rng(seed)
    tall, wide = valid.shape
    across = np.roll(places, -1, 1) - np.roll(places, 1, 1)
    down = np.roll(places, -1, 0) - np.roll(places, 1, 0)
    flat = np.cross(across, down)
    area = np.linalg.norm(flat, axis=2) / 4
    area[
        (np.linalg.norm(across, axis=2) > 0.004) | (np.linalg.norm(down, axis=2) > 0.004) | ~valid
    ] = 0
    out = flat / np.maximum(np.linalg.norm(flat, axis=2, keepdims=True), 1e-12)
    out = np.where(((places - CENTRE) * out).sum(2, keepdims=True) < 0, -out, out)
    marked = np.zeros((tall, wide, 2), np.float32)
    marked[valid] = marks(places[valid].astype(float))[:, :2]
    covered = np.zeros((tall, wide), np.float32)
    # How many to a square metre, and where.
    for which, thick in ((0, 560_000), (1, 1_350_000)):
        share = area * marked[..., which] * thick
        if not which:
            # Over his lip it grows closer.
            share *= 1 + 1.1 * (np.abs(places[..., 0]) < 0.030) * (places[..., 2] > 1.547)
        many = rng.poisson(share.sum())
        spots = np.searchsorted(np.cumsum(share.ravel()), rng.uniform(0, share.sum(), many))
        rows, cols = np.unravel_index(np.minimum(spots, share.size - 1), share.shape)
        for row, col in zip(rows, cols):
            root, up = places[row, col].astype(float), out[row, col].astype(float)
            side = -1.0 if root[0] < 0 else 1.0
            if which:
                x = abs(root[0])
                lean = np.interp(
                    x, (0.010, 0.020, 0.036, 0.058), (1.20, 0.66, 0.20, -0.40)
                ) + rng.normal(0, 0.17)
                way = np.array([side * np.cos(lean), 0.0, np.sin(lean)])
                long = rng.uniform(0.0045, 0.0088) * np.interp(
                    x, (0.010, 0.022, 0.050, 0.060), (0.75, 1.0, 0.95, 0.60)
                )
                turn, half = np.array([side * 0.35, 0.0, -0.55]), rng.uniform(0.000055, 0.000090)
                tone = (
                    np.array((0.026, 0.020, 0.016))
                    if rng.random() > 0.16
                    else np.array((0.17, 0.155, 0.14))
                )
            else:
                way = np.array([side * 0.25, 0.25, -1.0]) + rng.normal(0, 0.28, 3)
                long = rng.uniform(0.00035, 0.00085)
                turn, half = np.zeros(3), rng.uniform(0.000040, 0.000062)
                tone = (
                    np.array((0.022, 0.018, 0.015))
                    if rng.random() > 0.36
                    else np.array((0.30, 0.285, 0.265))
                )
            way = way - up * (way @ up)
            way /= np.linalg.norm(way)
            t = np.linspace(0, 1, 5 if which else 2)[:, None]
            line = root + way * long * t + (turn - up * (turn @ up)) * long * 0.45 * t * t
            u, v = laid(line)
            x0, x1 = int(u.min() * wide) - 3, int(u.max() * wide) + 4
            y0, y1 = max(int(v.min() * tall) - 3, 0), min(int(v.max() * tall) + 4, tall)
            if x0 < 0 or x1 > wide or x1 - x0 > 300:
                continue
            here = places[y0:y1, x0:x1].reshape(-1, 3)
            far, share_ = to_line(here, line)
            # Never thinner than a point of the map: it is paler then.
            point = np.sqrt(area[row, col])
            real = half * (1 - 0.75 * share_ if which else np.ones(len(here)))
            drawn = np.clip((np.maximum(real, 0.5 * point) - far) / point + 0.5, 0, 1) * np.minimum(
                real / (0.5 * point), 1
            )
            drawn = (0.94 * drawn * valid[y0:y1, x0:x1].ravel()).reshape(y1 - y0, x1 - x0)
            colour[y0:y1, x0:x1] = (
                colour[y0:y1, x0:x1] * (1 - drawn[..., None]) + tone * drawn[..., None]
            )
            high[y0:y1, x0:x1] += drawn * (0.00016 if which else 0.00005)
            covered[y0:y1, x0:x1] = np.maximum(covered[y0:y1, x0:x1], drawn)
    return covered


def mapped(places, uv, faces, seen, wide, tall):
    """Three corners at a time, what is where on the map: `seen` is how far out each corner is,
    and of two in the same place the one further out is kept."""
    found = np.zeros((tall, wide, places.shape[1]), np.float32)
    out = np.full((tall, wide), -1.0, np.float32)
    u, v = uv[:, 0] * wide, uv[:, 1] * tall
    for tri in faces:
        x, y = u[tri], v[tri]
        # Not across the seam, behind his head.
        if x.max() - x.min() > wide / 3:
            x = np.where(x < wide / 2, x + wide, x)
        x0, x1 = int(np.floor(x.min() - 0.5)), int(np.ceil(x.max() + 0.5))
        y0, y1 = max(int(np.floor(y.min() - 0.5)), 0), min(int(np.ceil(y.max() + 0.5)), tall)
        size = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(size) < 1e-9 or y1 <= y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        a = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / size
        b = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / size
        c = 1 - a - b
        far = a * seen[tri[0]] + b * seen[tri[1]] + c * seen[tri[2]]
        col, row = gx.astype(int) % wide, gy.astype(int)
        inside = (a > -1e-4) & (b > -1e-4) & (c > -1e-4)
        inside &= far > out[row, col]
        if inside.any():
            row, col = row[inside], col[inside]
            out[row, col] = far[inside]
            share = np.stack([a[inside], b[inside], c[inside]], 1)
            found[row, col] = share @ places[tri]
    return found, out


def looks(places, high, valid):
    """Which way each point of the map looks, with its skin raised by so much."""
    across = np.roll(places, -1, 1) - np.roll(places, 1, 1)
    down = np.roll(places, -1, 0) - np.roll(places, 1, 0)
    flat = np.cross(across, down)
    length = np.linalg.norm(flat, axis=2, keepdims=True)
    flat = flat / np.maximum(length, 1e-12)
    outward = np.where((flat * (places - CENTRE)).sum(2, keepdims=True) < 0, -flat, flat)
    raised = places + outward * high[..., None]
    across = np.roll(raised, -1, 1) - np.roll(raised, 1, 1)
    down = np.roll(raised, -1, 0) - np.roll(raised, 1, 0)
    found = np.cross(across, down)
    found /= np.maximum(np.linalg.norm(found, axis=2, keepdims=True), 1e-12)
    found = np.where((found * outward).sum(2, keepdims=True) < 0, -found, found)
    jump = (
        (np.linalg.norm(across, axis=2) > 0.004) | (np.linalg.norm(down, axis=2) > 0.004) | ~valid
    )
    return np.where(jump[..., None], outward, found), outward


def read_mesh(folder):
    """The corners of the map each face of the body has in MakeHuman's own."""
    spots, faces, group = [], [], None
    for line in (pathlib.Path(folder) / "base.obj").read_text(encoding="utf-8").splitlines():
        what, *rest = line.split() or [""]
        if what == "vt":
            spots.append([float(v) for v in rest[:2]])
        elif what == "g":
            group = rest[0]
        elif what == "f" and group == "body":
            corners = [one.split("/") for one in rest]
            faces.append([(int(c[0]) - 1, int(c[1]) - 1) for c in (corners + corners[-1:])[:4]])
    faces = np.array(faces)
    return np.array(spots), faces[..., 0], faces[..., 1]


def head(body, times=2):
    """His head, with its faces finer: where it is, and where in MakeHuman's own map."""
    spots, faces, on = read_mesh(FOLDER)
    # Down to where his collar hides it, and none of his shoulders.
    x, y, z = np.moveaxis(body.points[faces], 2, 0)
    keep = z.min(1) > 1.505
    keep |= (z.min(1) > 1.425) & (np.abs(x).max(1) < 0.074) & (y.min(1) > 0.030)
    keep |= (z.min(1) > 1.470) & (np.hypot(x, y - 0.050).max(1) < 0.092)
    faces, on = faces[keep], spots[on[keep]]
    used, faces = np.unique(faces, return_inverse=True)
    points, faces = body.points[used], faces.reshape(-1, 4)
    # How much of an ear each corner is, that goes finer as they do.
    ear = np.repeat(body.ears[used].astype(float)[:, None], 3, 1)
    for _ in range(times):
        ear, _ = finer(ear, faces)
        points, faces = finer(points, faces)
        middle = on.mean(1)
        halves = [(on[:, k] + on[:, (k + 1) % 4]) / 2 for k in range(4)]
        on = np.concatenate(
            [np.stack([on[:, k], halves[k], middle, halves[k - 1]], 1) for k in range(4)]
        )
    return points, faces, on, ear[:, 0]


def leaning(places, out, way):
    """Which way each point looks, told from the surface it is on: to where the map goes
    right, across that and out. It is still good when he moves, as `guard.glsl` reads it."""

    def unit(one):
        return one / np.maximum(np.linalg.norm(one, axis=2, keepdims=True), 1e-12)

    out = unit(out)
    across = np.roll(places, -1, 1) - np.roll(places, 1, 1)
    across = unit(across - out * (across * out).sum(2, keepdims=True))
    told = np.stack([(way * one).sum(2) for one in (across, np.cross(out, across), out)], 2)
    # Where the map ends, or there is no telling, as smooth as it is.
    lost = (np.linalg.norm(across, axis=2) < 0.5) | (told[..., 2] < 0.2)
    return np.where(lost[..., None], (0.0, 0.0, 1.0), told)


def make(folder, wide=WIDE, tall=TALL):
    from PIL import Image

    points, faces, on, ear = head(Body())
    smooth = normals(points, np.concatenate([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]]))
    # Each corner of each face by itself, for its own place in the other map.
    flat = faces.reshape(-1)
    places = np.concatenate([points[flat], on.reshape(-1, 2), ear[flat, None], smooth[flat]], 1)
    places = places.astype(np.float32)
    uv = np.stack(laid(points[flat]), 1)
    first = np.arange(len(faces)) * 4
    tris = np.concatenate(
        [np.stack([first, first + 1, first + 2], 1), np.stack([first, first + 2, first + 3], 1)]
    )
    seen = np.linalg.norm(points[flat] - CENTRE, axis=1)
    found, out = mapped(places, uv, tris, seen, wide, tall)
    valid = out > 0
    source = np.asarray(Image.open(PIECES / SKIN).convert("RGB"), np.float32) / 255
    source = source**2.2
    at = found[valid]
    x, y = at[:, 3] * source.shape[1] - 0.5, (1 - at[:, 4]) * source.shape[0] - 0.5
    i, j = (
        np.clip(x.astype(int), 0, source.shape[1] - 2),
        np.clip(y.astype(int), 0, source.shape[0] - 2),
    )
    fx, fy = (x - i)[:, None], (y - j)[:, None]
    colour = (source[j, i] * (1 - fx) + source[j, i + 1] * fx) * (1 - fy) + (
        source[j + 1, i] * (1 - fx) + source[j + 1, i + 1] * fx
    ) * fy
    parts = [
        told(at[k : k + 400_000, :3].astype(float), colour[k : k + 400_000], at[k : k + 400_000, 5])
        for k in range(0, len(at), 400_000)
    ]
    colour, high, rough, through, hair = (np.concatenate(one) for one in zip(*parts))

    def back(values, like=0.0):
        whole = np.full((tall, wide, *values.shape[1:]), like, np.float32)
        whole[valid] = values
        return whole

    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    shown, raised, hair = back(colour), back(high), back(hair)
    hollow = np.clip(1 + np.minimum(raised, 0) / 0.0012, 0, 1)
    covered = grown(found[..., :3], valid, shown, raised)
    way, _ = looks(found[..., :3], raised, valid)
    shown[~valid] = colour.mean(0)
    hair = np.maximum(hair, 0.7 * covered)
    Image.fromarray((np.clip(shown, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)).save(
        folder / "head-colour.png"
    )
    leans = leaning(found[..., :3], found[..., 6:9], way)
    Image.fromarray(((leans * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)).save(
        folder / "head-leans.png"
    )
    four = np.stack([back(rough, 0.55), back(through), hair, hollow], 2)
    Image.fromarray((np.clip(four, 0, 1) * 255 + 0.5).astype(np.uint8)).save(
        folder / "head-told.png"
    )
    print(f"{valid.mean():.0%} of the map has skin; its lines are {high.min() * -1000:.2f} mm deep")


def check():
    p = CENTRE + np.array(
        [(0.0, 0.1, 0.0), (0.1, 0.0, 0.0), (0.0, 0.05, 0.08), (-0.07, 0.07, -0.02)]
    )
    u, v = laid(p)
    assert (
        abs(u[0] - 0.5) < 1e-9
        and abs(v[0] - 0.5) < 1e-9
        and u[1] > 0.7
        and v[2] < 0.3
        and u[3] < 0.4
    )
    # It never goes back: two places apart on him are apart on it.
    turn = np.linspace(-np.pi, np.pi, 400)[1:-1]
    u, _ = laid(CENTRE + np.stack([np.sin(turn), np.cos(turn), turn * 0], 1) * 0.1)
    assert (np.diff(u) > 0).all() and u.min() >= 0 and u.max() <= 1
    rng = np.random.default_rng(1)
    some = CENTRE + rng.normal(0, 1, (4000, 3)) * (0.05, 0.05, 0.06) + (0, 0.05, 0)
    grey = np.full((4000, 3), 0.4, np.float32)
    colour, high, rough, through, hair = told(some, grey, rng.random(4000))
    assert np.isfinite(colour).all() and colour.min() >= 0 and high.min() > -0.004
    assert 0.2 <= rough.min() and rough.max() <= 0.9 and hair.max() <= 1 and through.max() <= 1
    # What is kept of him has no holes but his eyes: its only border is under his collar.
    points, faces, _, ear = head(Body(), 0)
    ears = points[ear > 0.5]
    assert np.abs(ears[:, 0]).min() > 0.045 and 1.53 < ears[:, 2].min() < ears[:, 2].max() < 1.67
    sides = np.sort(np.concatenate([faces[:, [k, (k + 1) % 4]] for k in range(4)]), 1)
    sides = sides[sides[:, 0] != sides[:, 1]]
    only, many = np.unique(sides, axis=0, return_counts=True)
    border = points[only[many == 1]].mean(1)
    eyes = np.hypot(np.abs(border[:, 0]) - 0.029, border[:, 2] - 1.62) < 0.03
    ahead = np.abs(border[:, 0]) < 0.060
    assert (border[~eyes][:, 2] < 1.49).all() and (
        border[~eyes & ahead & (border[:, 1] > 0.05)][:, 2] < 1.45
    ).all()
    print("every place of his head has its own on the map")


if __name__ == "__main__":
    make(sys.argv[1]) if len(sys.argv) > 1 else check()
