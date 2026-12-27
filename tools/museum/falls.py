"""How a sheet falls over things: it is let go flat over them, and it bends, slides and folds
until it lies still. Only numbers, the same every time.

    python3 tools/museum/falls.py       checks it

It is a net of threads that hardly stretch and bend easily (position based: Müller and others,
2007). What is under it is told as balls, bars and boxes with their edges round, that nobody
sees: only how the cloth lies on them.
"""

import math

import numpy as np

# How many times further apart its threads are than what is asked for: whoever only checks
# that something fits doesn't need every fold.
COARSER = 1.0


def ball(middle, radius):
    middle = np.array(middle, dtype=np.float64)

    def out(p):
        way = p - middle
        # What has got inside came from above, and goes back there.
        way[..., 2] = np.abs(way[..., 2])
        far = np.linalg.norm(way, axis=-1)
        return far - radius, way / np.maximum(far, 1e-9)[..., None]

    return out


def bar(a, b, radius, other=None):
    """From one place to another, with its two ends round; `other`, how thick at the second."""
    a, b = np.array(a, dtype=np.float64), np.array(b, dtype=np.float64)
    along, other = b - a, radius if other is None else other

    def out(p):
        share = np.clip(((p - a) @ along) / max(along @ along, 1e-12), 0, 1)
        way = p - a - share[..., None] * along
        far = np.linalg.norm(way, axis=-1)
        return far - radius - share * (other - radius), way / np.maximum(far, 1e-9)[..., None]

    return out


def box(low, high, soft=0.012, turn=0.0):
    """From one corner to the other, with its edges as round as `soft`; `turn` round its middle."""
    low, high = np.array(low, dtype=np.float64), np.array(high, dtype=np.float64)
    middle, half = (low + high) / 2, (high - low) / 2 - soft
    c, s = math.cos(turn), math.sin(turn)
    turned = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

    def out(p):
        q = (p - middle) @ turned
        past = np.abs(q) - half
        outside = np.maximum(past, 0)
        far = np.linalg.norm(outside, axis=-1)
        # Inside, out by its nearest side; and never by its foot, that cloth comes from above.
        high = np.where(q[..., 2] < 0, -9.0, past[..., 2])
        which = np.stack([past[..., 0], past[..., 1], high], axis=-1).argmax(axis=-1)
        within = np.take_along_axis(past, which[..., None], axis=-1)[..., 0]
        nearest = np.eye(3)[which]
        way = np.where((far > 1e-9)[..., None], outside / np.maximum(far, 1e-9)[..., None], nearest)
        far, way = np.where(far > 1e-9, far, within) - soft, way * np.sign(q)
        # Under its top by a hair, always up, however thin it is.
        under = q[..., 2] - half[2] - soft
        fell = (past[..., :2].max(axis=-1) < soft) & (under < -soft * 0.6) & (under > -0.07)
        far, way = np.where(fell, under, far), np.where(fell[..., None], np.eye(3)[2], way)
        return far, way @ turned.T

    return out


def _nearer(p, one, other, long, stiff):
    """Those pairs of threads, as far from each other as they are along the cloth."""
    way = p[other] - p[one]
    far = np.linalg.norm(way, axis=-1, keepdims=True)
    moves = way * (0.5 * stiff * (1 - long / np.maximum(far, 1e-9)))
    p[one] += moves
    p[other] -= moves


def _pairs(rows, wide):
    """The pairs of a net, in groups where nobody is twice."""
    s = slice
    for first in (0, 1):
        last = first + 2 * ((wide - first) // 2)
        yield (s(None), s(first, last, 2)), (s(None), s(first + 1, last, 2)), 0
        last = first + 2 * ((rows - first) // 2)
        yield (s(first, last, 2), s(None)), (s(first + 1, last, 2), s(None)), 1
        yield (s(first, last, 2), s(0, wide - 1)), (s(first + 1, last, 2), s(1, wide)), 2
        yield (s(first, last, 2), s(1, wide)), (s(first + 1, last, 2), s(0, wide - 1)), 2


def fallen(under, size, middle, turn=0.0, each=0.024, seed=1, steps=300, walls=(), floor=0.003, tied=None):  # fmt: skip
    """The sheet once it lies still, as rows of places. `under`, what there is under it;
    `size`, how long and wide it is, `middle`, over where its middle is let go and how high,
    and `turn`, how it is turned. `walls`, what it can't go through: a place of each and which
    way it looks. `tied`, the rope that somebody puts round it once it has fallen: how high,
    and how far from the middle it goes by x and by y."""
    each *= COARSER
    rng = np.random.default_rng(seed)
    rows, wide = (int(round(v / each)) + 1 for v in size)
    x, y = (np.arange(many) * each for many in (rows, wide))
    x, y = np.meshgrid(x - x.mean(), y - y.mean(), indexing="ij")
    c, s = math.cos(turn), math.sin(turn)
    p = np.stack([middle[0] + x * c - y * s, middle[1] + x * s + y * c, np.full_like(x, middle[2])], axis=-1)  # fmt: skip
    # It was never quite flat: how it was folded in its cupboard, and whoever threw it.
    for _ in range(9):
        way, at = rng.normal(size=2) * 9, rng.uniform(0, 2 * math.pi)
        p[..., 2] += 0.004 * np.sin(x * way[0] + y * way[1] + at)
    pairs, long = list(_pairs(rows, wide)), (each, each, each * math.sqrt(2))
    walls = [(np.array(at, float), np.array(way, float)) for at, way in walls]
    speed, dt = np.zeros_like(p), 1 / 70
    for step in range(steps):
        # Heavier air as it settles, for it to end up still.
        speed *= 0.975 if step < steps * 0.6 else 0.90
        # As light as it is with its threads as stiff as these few turns leave them: with all
        # its weight it would stretch as rubber does.
        speed[..., 2] -= 4.0 * dt
        # No faster than what is under it is thick, or it would go through.
        speed *= np.minimum(1, 0.9 / np.maximum(np.linalg.norm(speed, axis=-1, keepdims=True), 1e-9))  # fmt: skip
        old = p.copy()
        p += speed * dt
        for _ in range(12):
            for one, other, which in pairs:
                _nearer(p, one, other, long[which], 0.95 if which < 2 else 0.35)
            # It would rather not bend: what is two threads away is nearly twice as far.
            for axis in (0, 1):
                a, b = ((slice(None, -2), slice(2, None)) if axis == k else (slice(None),) * 2 for k in (0, 1))  # fmt: skip
                one, other = (a[0], b[0]), (a[1], b[1])
                way = p[other] - p[one]
                far = np.linalg.norm(way, axis=-1, keepdims=True)
                moves = way * np.minimum(0.030 * (1 - 1.97 * each / np.maximum(far, 1e-9)), 0.0)
                p[one] += moves
                p[other] -= moves
            for out in under:
                far, way = out(p)
                inside = np.maximum(0.004 - far, 0)[..., None]
                p += way * inside
                # Cotton holds on to what it lies on.
                slid = p - old
                slid -= way * (slid * way).sum(axis=-1, keepdims=True)
                p -= slid * np.where(inside > 0, 0.22, 0.0)
            for at, way in walls:
                p += np.maximum(-((p - at) @ way), 0)[..., None] * way
            if tied and step > steps * 0.45:
                high, *half = tied
                pulls = min((step - steps * 0.45) / (steps * 0.2), 1.0)
                past = ((np.abs(p[..., :2]) / np.array(half)) ** 6).sum(axis=-1) ** (1 / 6)
                caught = np.abs(p[..., 2] - high) < max(each * 0.7, 0.012)
                share = np.where(caught & (past > 1), 1 - pulls * (1 - 1 / np.maximum(past, 1)), 1)
                p[..., :2] *= share[..., None]
            low = p[..., 2] < floor
            p[..., 2] = np.maximum(p[..., 2], floor)
            p[low, :2] += (old[low, :2] - p[low, :2]) * 0.35
        speed = (p - old) / dt
    return p


def finer(net, times=3):
    """The same cloth with more threads: soft between the ones there were (Catmull and Rom)."""
    for _axis in (0, 1):
        ends = np.concatenate([2 * net[:1] - net[1:2], net, 2 * net[-1:] - net[-2:-1]])
        a, b, c, d = ends[:-3], ends[1:-2], ends[2:-1], ends[3:]
        found = []
        for k in range(times):
            t = k / times
            found.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3))  # fmt: skip
        between = np.stack(found, axis=1).reshape(-1, *net.shape[1:])
        net = np.concatenate([between, net[-1:]]).swapaxes(0, 1)
    return net


def lay(heap, mat, net, thick=0.0011, times=3):
    """It, with its two faces and its hem, that is twice as thick and stands out a hair.
    `times`, how many threads there are between two of the ones that fell."""
    net = finer(net, times)
    heap.cloth(mat, net[::-1], thick=thick)
    around = [net[0], net[:, -1], net[-1][::-1], net[::-1, 0]]
    # A tube of cloth all round it, as wide as a seam.
    for side in around:
        heap.pipe(mat, side.tolist(), 0.0016, 6)


def check():
    """It lies on what it was let fall over, on nothing else, and is as big as it was."""
    under = [box((-0.3, -0.2, 0.0), (0.3, 0.2, 0.8))]
    net = fallen(under, (1.6, 1.4), (0.02, 0.0, 0.84), 0.2, each=0.05, steps=260)
    assert np.isfinite(net).all() and net[..., 2].min() > 0
    far = min(float(out(net)[0].min()) for out in under)
    assert -0.004 < far < 0.012, far
    for axis, long in ((0, 0.05), (1, 0.05)):
        each = np.linalg.norm(np.diff(net, axis=axis), axis=-1)
        assert abs(np.median(each) / long - 1) < 0.03, np.median(each)
        assert np.quantile(each, 0.98) < long * 1.25, np.quantile(each, 0.98)
    top = net[..., 2] > 0.78
    assert 0.05 < top.mean() < 0.4, top.mean()
    again = fallen(under, (1.6, 1.4), (0.02, 0.0, 0.84), 0.2, each=0.05, steps=260)
    assert (net == again).all()
    assert finer(net).shape == (32 * 3 + 1, 28 * 3 + 1, 3)
    print(f"a sheet falls, folds and lies still, {far * 1000:.1f} mm from what is under it")


if __name__ == "__main__":
    check()
