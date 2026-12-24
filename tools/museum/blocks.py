"""Pictures as a card likes to keep them: colours in blocks of four by four (BC7),
a fourth of what they take up as they are, and light with one exponent for its
three channels (RGB9E5), half of it. Every level of each, since the card can't
make a smaller one out of blocks.

Only one of BC7's eight ways of saying a block is used, the sixth: two colours
with their alpha and sixteen steps between them. It is the one for what changes
softly, and paint, wood and marble do."""

import numpy as np

# How far from the first colour to the second each step is, in 64ths.
STEPS = np.array([0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64], dtype=np.float32)
BETWEEN = (STEPS[1:] + STEPS[:-1]) / 128


def shared(light):
    """Three lights that share their exponent, in four bytes (RGB9E5)."""
    light = np.clip(light, 0, 65408).astype(np.float64)
    most = light.max(axis=-1)
    power = np.maximum(np.floor(np.log2(np.maximum(most, 1e-12))), -16) + 16
    step = 2.0 ** (power - 24)
    over = np.round(most / step) >= 512
    power, step = np.where(over, power + 1, power), np.where(over, step * 2, step)
    three = np.minimum(np.round(light / step[..., None]), 511).astype(np.uint32)
    return three[..., 0] | three[..., 1] << 9 | three[..., 2] << 18 | power.astype(np.uint32) << 27


def halved(image):
    """Half as wide and as tall: each point, the mean of four."""
    return 0.25 * (image[0::2, 0::2] + image[1::2, 0::2] + image[0::2, 1::2] + image[1::2, 1::2])


def levels(image, many, there=None, back=None):
    """An image and the smaller ones after it. `there` and `back`, to and from
    where its values can be added: a colour's can't, as eight bits keep it."""
    found = [image]
    small = there(image) if there else image
    for _ in range(many - 1):
        small = halved(small)
        found.append(back(small) if back else small)
    return found


def _ends(points, weights):
    """The two colours that, `weights` of the way between them, come closest to
    the points of each block."""
    w = weights[..., None]
    aa, ab, bb = ((1 - w) ** 2).sum(1), ((1 - w) * w).sum(1), (w**2).sum(1)
    pa, pb = ((1 - w) * points).sum(1), (w * points).sum(1)
    under = aa * bb - ab * ab
    flat = under < 1e-6
    under = np.where(flat, 1, under)
    mean = points.mean(axis=1)
    first = np.where(flat, mean, (pa * bb - pb * ab) / under)
    last = np.where(flat, mean, (pb * aa - pa * ab) / under)
    return first, last


def _kept(colour):
    """A colour as mode six keeps it: seven bits a channel and one for all four."""
    best, which, least = None, None, None
    for bit in (0, 1):
        seven = np.clip(np.round((colour - bit) / 2), 0, 127)
        wrong = ((seven * 2 + bit - colour) ** 2).sum(axis=1)
        if best is None:
            best, which, least = seven, np.zeros(len(colour)), wrong
            continue
        nearer = wrong < least
        best = np.where(nearer[:, None], seven, best)
        which = np.where(nearer, bit, which)
        least = np.minimum(wrong, least)
    return best.astype(np.int64), which.astype(np.int64)


def _chosen(points, first, last):
    """Which step each point is nearest to, and how wrong the block comes out."""
    (a, pa), (b, pb) = _kept(first), _kept(last)
    one = (a * 2 + pa[:, None]).astype(np.float32)
    other = (b * 2 + pb[:, None]).astype(np.float32)
    way = other - one
    long = np.maximum((way**2).sum(axis=1), 1e-6)
    share = ((points - one[:, None]) * way[:, None]).sum(axis=2) / long[:, None]
    step = np.searchsorted(BETWEEN, np.clip(share, 0, 1).ravel()).reshape(share.shape)
    w = STEPS[step][..., None]
    shown = np.floor(((64 - w) * one[:, None] + w * other[:, None] + 32) / 64)
    return (a, pa, b, pb, step), ((shown - points) ** 2).sum(axis=(1, 2))


def _blocks(points):
    """Sixteen bytes for each block of sixteen points of four channels."""
    mean = points.mean(axis=1, keepdims=True)
    off = points - mean
    spread = np.einsum("nij,nik->njk", off, off)
    way = spread.sum(axis=2) + np.array([1.0, 0.7, 0.4, 0.2], dtype=np.float32)
    for _ in range(8):
        way = np.einsum("njk,nk->nj", spread, way)
        way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
    along = np.einsum("nij,nj->ni", off, way)
    first = mean[:, 0] + way * along.min(axis=1, keepdims=True)
    last = mean[:, 0] + way * along.max(axis=1, keepdims=True)
    best, wrong = _chosen(points, first, last)
    for _ in range(2):
        # Now that it is known which step each one takes, better ends for them.
        found, now = _chosen(points, *_ends(points, STEPS[best[4]] / 64))
        nearer = now < wrong
        best = tuple(
            np.where(nearer.reshape(-1, *([1] * (new.ndim - 1))), new, old)
            for new, old in zip(found, best, strict=True)
        )
        wrong = np.minimum(now, wrong)
    a, pa, b, pb, step = best
    # The first point's step has no fourth bit: it is always in the first half.
    swap = step[:, 0] >= 8
    a, b = np.where(swap[:, None], b, a), np.where(swap[:, None], a, b)
    pa, pb = np.where(swap, pb, pa), np.where(swap, pa, pb)
    step = np.where(swap[:, None], 15 - step, step)
    low = np.full(len(points), 1 << 6, dtype=np.uint64)
    at = 7
    for channel in range(4):
        for end in (a, b):
            low |= end[:, channel].astype(np.uint64) << np.uint64(at)
            at += 7
    low |= pa.astype(np.uint64) << np.uint64(63)
    high = pb.astype(np.uint64) | step[:, 0].astype(np.uint64) << np.uint64(1)
    for k in range(1, 16):
        high |= step[:, k].astype(np.uint64) << np.uint64(4 * k)
    return np.stack([low, high], axis=1)


def bc7(image, many=1 << 16):
    """A picture of four channels, from 0 to 255, in blocks."""
    high, wide = image.shape[:2]
    blocks = image.reshape(high // 4, 4, wide // 4, 4, 4).transpose(0, 2, 1, 3, 4)
    blocks = blocks.reshape(-1, 16, 4).astype(np.float32)
    parts = [_blocks(blocks[k : k + many]) for k in range(0, len(blocks), many)]
    return np.concatenate(parts).astype("<u8").tobytes()


# Under this, in decibels and in its worst channel, what the blocks lose could be
# told: those stay as they are.
ENOUGH = 42.0
# How a picture is kept: see `Reader::sheet` in `scene.rs`.
AS_IT_IS, IN_BLOCKS, AS_LIGHT = 0, 1, 2


def _linear(image):
    """Eight bits as a colour keeps them, to light, but for the alpha."""
    share = image.astype(np.float32) / 255
    three = share[:, :, :3]
    share[:, :, :3] = np.where(three <= 0.04045, three / 12.92, ((three + 0.055) / 1.055) ** 2.4)
    return share


def _coded(image):
    share = np.clip(image, 0, 1)
    three = share[:, :, :3]
    low, high = three * 12.92, 1.055 * np.maximum(three, 1e-9) ** (1 / 2.4) - 0.055
    share[:, :, :3] = np.where(three <= 0.0031308, low, high)
    return np.round(share * 255).astype(np.uint8)


def _filled(image):
    """At least four by four, as a block is."""
    more = [(0, max(4 - side, 0)) for side in image.shape[:2]]
    return np.pad(image, (*more, (0, 0)), mode="edge")


def _head(side, how):
    return np.array([side, how], dtype="<u4").tobytes()


def picture(image, many, colour, enough=ENOUGH):
    """A square picture of four channels and eight bits, for the engine: up to
    `many` levels of it in blocks or, if it would lose too much, only itself."""
    side = len(image)
    first = bc7(image)
    used = image[:, :, :3].max(axis=2) > 0
    wrong = unpacked(first, side, side)[used].astype(np.float32) - image[used]
    worst = float((wrong**2).mean(axis=0).max()) if used.any() else 0.0
    if worst and 10 * np.log10(255**2 / worst) < enough:
        return _head(side, AS_IT_IS) + image.tobytes()
    many = min(many, side.bit_length())
    how = (
        (_linear, _coded)
        if colour
        else (lambda a: a.astype(np.float32), lambda a: np.round(a).astype(np.uint8))
    )
    smaller = levels(image, many, *how)[1:]
    return b"".join([_head(side, IN_BLOCKS), first, *(bc7(_filled(small)) for small in smaller)])


def glow(image, many):
    """Light, with every level of it."""
    parts = [shared(level[:, :, :3]).astype("<u4").tobytes() for level in levels(image, many)]
    return _head(len(image), AS_LIGHT) + b"".join(parts)


def plain(side, data):
    """What the engine takes as it is, or nothing."""
    return _head(side, AS_IT_IS) + data


def unpacked(data, high, wide):
    """What a card would read back from blocks of mode six: to see what is lost."""
    low, up = np.frombuffer(data, dtype="<u8").reshape(-1, 2).T
    ends = [((low >> np.uint64(7 + 7 * k)) & np.uint64(127)).astype(np.int64) for k in range(8)]
    pa, pb = (low >> np.uint64(63)).astype(np.int64), (up & np.uint64(1)).astype(np.int64)
    one = np.stack([ends[2 * c] * 2 + pa for c in range(4)], axis=1)[:, None]
    other = np.stack([ends[2 * c + 1] * 2 + pb for c in range(4)], axis=1)[:, None]
    step = [(up >> np.uint64(1)) & np.uint64(7)]
    step += [(up >> np.uint64(4 * k)) & np.uint64(15) for k in range(1, 16)]
    w = STEPS.astype(np.int64)[np.stack(step, axis=1).astype(np.int64)][..., None]
    points = ((64 - w) * one + w * other + 32) >> 6
    points = points.reshape(high // 4, wide // 4, 4, 4, 4).transpose(0, 2, 1, 3, 4)
    return points.reshape(high, wide, 4).astype(np.uint8)
