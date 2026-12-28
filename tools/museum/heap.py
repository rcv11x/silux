"""Faces, by what they are made of: what the rooms that go apart are made with. Only numbers,
so that a room can be made and checked in seconds and without Blender.

    python3 tools/museum/heap.py        checks that every shape looks outwards
"""

import math

import numpy as np

# The faces of a box, by its corners: round it, its foot and its top.
SIDES = ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
ENDS = ((0, 3, 2, 1), (4, 5, 6, 7))
# How far what is round may be from being so, in metres: at half a metre nobody tells a tenth
# of a millimetre. What is only seen from the other side of a street may be a good deal more.
ROUND = 0.00012
# The most sides anything has, and how much a box's edges are cut where nothing else is said.
MOST_SIDES, EDGE = 112, 0.0014
# What goes flush with what is beside it: cut, there would be a groove between both.
FLUSH = ("plaster", "enamel", "paint", "wall", "ceiling", "mortar", "concrete", "marble")


def sides(radius, near=ROUND):
    """How many sides something that wide needs for them not to be seen."""
    if radius <= near * 2:
        return 5
    return min(max(math.ceil(math.pi / math.acos(1 - near / radius)), 6), MOST_SIDES)


def bent(points, steps=5):
    """What goes round through some points, with so many of them for each (Catmull and Rom,
    1974): of as many numbers as they have, a radius too."""
    ends = [points[0], *points, points[-1]]
    found = []
    for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:]):
        for k in range(steps):
            t = k / steps
            found.append(tuple(
                0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t**3)
                for p, q, r, s in zip(a, b, c, d)
            ))  # fmt: skip
    return [*found, tuple(points[-1])]


class Heap:
    """An object to each material and stretch, instead of one to every stone: what isn't seen
    from somewhere is left out by stretches as long as `long`, along x or along y."""

    def __init__(self, long=8.0, along=1, start=0.0, near=ROUND):
        self.long, self.along, self.start, self.near = long, along, start, near
        # By material and stretch: the corners, how many there are and the faces. And where
        # there is a light: which, and its place.
        self.parts, self.many, self.lights = {}, {}, []

    def add(self, mat, verts, faces):
        verts = np.asarray(verts, dtype=np.float64)
        key = mat, int((verts[:, self.along].mean() - self.start) // self.long)
        those, sides = self.parts.setdefault(key, ([], []))
        base = self.many.get(key, 0)
        those.append(verts)
        sides.extend(tuple(base + k for k in face) for face in faces)
        self.many[key] = base + len(verts)

    def light(self, what, x, y, z):
        self.lights.append((what, x, y, z))

    # -- shapes -----------------------------------------------------------------

    def box(self, mat, low, high, turn=0.0, about=None, open_ends=False):
        """From one corner to the other; `turn` round its middle, or round `about`. What is as
        big as a thing, and not as a wall, has its edges cut: a sharp one takes no light."""
        sizes = np.abs(np.subtract(high, low))
        if self.near <= ROUND and not open_ends and sizes.min() > 0.007 and sizes.max() < 2.6:
            if not mat.endswith(FLUSH):
                return self.block(mat, low, high, min(EDGE, sizes.min() * 0.16), turn, about)
        (a, b, c), (d, e, f) = low, high
        verts = [(a, b, c), (d, b, c), (d, e, c), (a, e, c), (a, b, f), (d, b, f), (d, e, f), (a, e, f)]  # fmt: skip
        verts = np.array(verts, dtype=np.float64)
        if turn:
            verts = spun(verts, turn, about or ((a + d) / 2, (b + e) / 2))
        return self.add(mat, verts, SIDES if open_ends else SIDES + ENDS)

    def block(self, mat, low, high, soft=0.003, turn=0.0, about=None):
        """The same with its edges cut, for what is seen from near: no real thing has a
        sharp one, and the light on it is what tells its size."""
        low, high = np.array(low, dtype=np.float64), np.array(high, dtype=np.float64)
        soft = min(soft, float((high - low).min()) * 0.45)
        # Three corners to each of its own, one for each face that meets there.
        verts, place = [], {}
        for corner in range(8):
            up = np.array([corner >> k & 1 for k in range(3)])
            for axis in range(3):
                inner = np.where(up, high - soft, low + soft)
                inner[axis] = high[axis] if up[axis] else low[axis]
                place[corner, axis] = len(verts)
                verts.append(inner)
        faces = []
        for axis in range(3):
            one, other = (axis + 1) % 3, (axis + 2) % 3
            for end in range(2):
                four = [end << axis | a << one | b << other for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]  # fmt: skip
                face = [place[corner, axis] for corner in four]
                faces.append(tuple(face if end else face[::-1]))
            # The four edges along that axis, between the other two.
            for a in range(2):
                for b in range(2):
                    foot, top = a << one | b << other, 1 << axis | a << one | b << other
                    face = [place[foot, one], place[foot, other], place[top, other], place[top, one]]  # fmt: skip
                    faces.append(tuple(face if a == b else face[::-1]))
        for corner in range(8):
            face = [place[corner, axis] for axis in range(3)]
            odd = bin(corner).count("1") % 2
            faces.append(tuple(face if odd else face[::-1]))
        verts = np.array(verts)
        if turn:
            middle = (low + high) / 2
            verts = spun(verts, turn, about or (middle[0], middle[1]))
        self.add(mat, verts, faces)

    def lining(self, mat, depth, across, top, thick=0.022):
        """The boards that cover a wall's thickness where a door is cut out of it: without
        them one sees that it is hollow. `depth`, from where to where along x, and `across`,
        from one side of the door to the other."""
        (near, far), (a, b) = depth, across
        for side in ((a, a + thick), (b - thick, b)):
            self.block(mat, (near, side[0], 0.0), (far, side[1], top), 0.003)
        self.block(mat, (near, a + thick, top - thick), (far, b - thick, top), 0.003)

    def lines(self, depth, across, top):
        """Whether there is something all along both sides of a door, as deep as its wall."""
        sides = dict.fromkeys(across, False)
        for verts, faces in self.parts.values():
            points = np.concatenate(verts)
            for face in faces:
                low, high = points[list(face)].min(axis=0), points[list(face)].max(axis=0)
                if low[0] > depth[0] + 0.01 or high[0] < depth[1] - 0.01:
                    continue
                if low[2] < 0.05 and high[2] > top - 0.05:
                    for y in across:
                        sides[y] |= bool(max(abs(low[1] - y), abs(high[1] - y)) < 0.03)
        return all(sides.values())

    def stone(self, mat, x, y, wide, long, top, deep=0.05, soft=0.012, tilt=(0.0, 0.0), turn=0.0):
        """A sett or a flag, worn at its edges: sides, a slope all round and its top."""
        ring = []
        cos, sin = math.cos(turn), math.sin(turn)
        for inset, down in ((0.0, deep), (0.0, soft * 0.8), (soft, 0.0)):
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                px, py = sx * (wide / 2 - inset), sy * (long / 2 - inset)
                lean = px * tilt[0] + py * tilt[1]
                ring.append((x + px * cos - py * sin, y + px * sin + py * cos, top - down + lean))
        faces = []
        for low in (0, 4):
            for k in range(4):
                n = (k + 1) % 4
                faces.append((low + k, low + n, low + 4 + n, low + 4 + k))
        self.add(mat, ring, [*faces, (8, 9, 10, 11)])

    def turned(self, mat, at, profile, steps=20, axis="z", part=1.0):
        """Something turned on a lathe: radius and how far along its axis, from its foot at
        `at`. `axis`, which way it goes, with a minus for the other; `part`, how much of the
        way round there is. `steps`, how many sides at the least: a nut has six, and says so
        with a minus."""
        whole, wide = part >= 1.0, max(r for r, _far in profile)
        enough = math.ceil(sides(wide, self.near) * part)
        steps = -steps if steps < 0 else max(steps, enough)
        many = steps if whole else steps + 1
        verts, faces = [], []
        for r, far in profile:
            for k in range(many):
                a = 2 * math.pi * part * k / steps
                verts.append((r * math.cos(a), r * math.sin(a), far))
        for row in range(len(profile) - 1):
            for k in range(steps):
                n = (k + 1) % many
                faces.append(tuple(row * many + i for i in (k, n, n + many, k + many)))
        verts = np.array(verts)
        # Turning the three ways round keeps what is outside, outside.
        ways = {"z": (0, 1, 2), "x": (2, 0, 1), "y": (1, 2, 0)}[axis[-1]]
        verts = verts[:, ways]
        if axis[0] == "-":
            # Looking the other way is turning round, and not a mirror.
            other = "xyz".index(axis[-1])
            verts[:, other] *= -1
            verts[:, (other + 1) % 3] *= -1
        self.add(mat, verts + np.array(at), faces)

    def pipe(self, mat, points, r, steps=6, shut=False):
        """A bar or a wire through those points; `shut`, with its two ends closed. `steps`, as
        in `turned`."""
        points = [np.array(p, dtype=np.float64) for p in points]
        wide = max(r) if isinstance(r, (list, tuple)) else r
        many = -steps if steps < 0 else max(steps, sides(wide, self.near))
        verts, faces, side = [], [], None
        for n, here in enumerate(points):
            way = points[min(n + 1, len(points) - 1)] - points[max(n - 1, 0)]
            way /= np.linalg.norm(way) or 1.0
            # Each ring as the one before it, turned no more than the pipe is: taken anew where
            # a pipe goes from lying to standing, it would be wrung there.
            if side is not None:
                side = side - way * (side @ way)
            if side is None or np.linalg.norm(side) < 1e-3:
                side = np.cross(way, (0, 0, 1) if abs(way[2]) < 0.9 else (1, 0, 0))
            side /= np.linalg.norm(side)
            up = np.cross(side, way)
            thick = r[n] if isinstance(r, (list, tuple)) else r
            for k in range(many):
                a = 2 * math.pi * k / many
                verts.append(here + thick * (math.cos(a) * side + math.sin(a) * up))
        for n in range(len(points) - 1):
            for k in range(many):
                m = (k + 1) % many
                faces.append(tuple(n * many + i for i in (k, k + many, m + many, m)))
        if shut:
            last = (len(points) - 1) * many
            faces += [tuple(range(many)), tuple(last + k for k in reversed(range(many)))]
        self.add(mat, verts, faces)

    def sheet(self, mat, grid, turned=False, skip=None):
        """A cloth of points, by rows; `turned`, seen from its other side, and `skip` says
        which of its squares aren't there."""
        rows, wide = len(grid), len(grid[0])
        faces = []
        for i in range(rows - 1):
            for k in range(wide - 1):
                if skip and skip(i, k):
                    continue
                a = i * wide + k
                four = (a, a + 1, a + wide + 1, a + wide)
                faces.append(four[::-1] if turned else four)
        self.add(mat, [p for row in grid for p in row], faces)

    def cloth(self, mat, grid, lining=None, thick=0.0006):
        """What is thin and seen from both sides, by rows of points: its two faces, a hair
        apart. In the same place, now one would be drawn and now the other. `lining`, what it
        is made of behind."""
        grid = np.asarray(grid, dtype=np.float64)
        way = np.cross(np.gradient(grid, axis=1), np.gradient(grid, axis=0))
        long = np.linalg.norm(way, axis=2, keepdims=True)
        off = way / np.maximum(long, 1e-12) * thick / 2
        # Each square in two, and both faces by the same line, the shorter: by another one, in
        # a fold, one face would come out through the other.
        rows, wide = grid.shape[:2]
        a = (np.arange(rows - 1)[:, None] * wide + np.arange(wide - 1)).ravel()
        b, c, d = a + 1, a + wide + 1, a + wide
        flat = grid.reshape(-1, 3)
        one = np.linalg.norm(flat[c] - flat[a], axis=1) <= np.linalg.norm(flat[d] - flat[b], axis=1)
        first = np.where(one[:, None], np.stack([a, b, c], 1), np.stack([a, b, d], 1))
        other = np.where(one[:, None], np.stack([a, c, d], 1), np.stack([b, c, d], 1))
        faces = np.concatenate([first, other])
        self.add(mat, (grid + off).reshape(-1, 3), faces.tolist())
        self.add(lining or mat, (grid - off).reshape(-1, 3), faces[:, ::-1].tolist())

    def triangles(self):
        return sum(len(f) - 2 for _verts, faces in self.parts.values() for f in faces)


def spun(verts, turn, about):
    """Those corners, turned round an upright line that goes through `about`."""
    x, y = about[:2]
    cos, sin = math.cos(turn), math.sin(turn)
    px, py = verts[:, 0] - x, verts[:, 1] - y
    found = verts.copy()
    found[:, 0], found[:, 1] = x + px * cos - py * sin, y + px * sin + py * cos
    return found


def walked(solid, start, wide=0.27, step=0.05):
    """Everywhere somebody that wide gets to from `start`, by places `step` apart, among what
    one bumps into: left, bottom, right and top of each thing."""
    boxes = np.array(solid, dtype=np.float64)

    def is_free(x, y):
        across = np.maximum(np.maximum(boxes[:, 0] - x, x - boxes[:, 2]), 0)
        up = np.maximum(np.maximum(boxes[:, 1] - y, y - boxes[:, 3]), 0)
        return (np.hypot(across, up) >= wide).all()

    left, bottom, right, top = (*boxes[:, :2].min(axis=0), *boxes[:, 2:].max(axis=0))
    here = tuple(round(v / step) for v in start)
    found, left_to_go = {here}, [here]
    while left_to_go:
        i, k = left_to_go.pop()
        for place in ((i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)):
            x, y = place[0] * step, place[1] * step
            if place not in found and left <= x <= right and bottom <= y <= top and is_free(x, y):
                found.add(place)
                left_to_go.append(place)
    return lambda x, y: (round(x / step), round(y / step)) in found


def turned_away(heap, mats, inside, near=0.05):
    """The faces of a room's walls that nobody sees, as where they are and which way they
    look: a hand's width before each there has to be room, as `inside` says of a place. One
    that looks out is as lit as what is out there, and its finish is laid askew."""
    found = []
    for (mat, _stretch), (verts, faces) in heap.parts.items():
        if mat not in mats:
            continue
        points = np.concatenate(verts)
        for face in faces:
            corners = points[list(face)]
            way = np.cross(corners[1] - corners[0], corners[2] - corners[0])
            long = np.linalg.norm(way)
            if long > 1e-9 and not inside(*(corners.mean(axis=0) + way / long * near)):
                found.append((mat, corners.mean(axis=0).round(2).tolist(), (way / long).round(2).tolist()))  # fmt: skip
    return found


# What is thin and seen from both sides. Two boxes that touch are back to back too, but there
# nobody sees them.
THIN = ("paper", "sheet", "towel", "coat", "shutter", "quill", "lining", "opal")


def back_to_back(heap):
    """Where two faces of something thin are in the same place looking opposite ways, by what
    they are made of: the card draws now one and now the other, a chequerboard. `Heap.cloth`
    is for that."""
    found, there = {}, {}
    for (mat, _stretch), (verts, faces) in heap.parts.items():
        points = np.concatenate(verts)
        for face in faces:
            corners = points[list(face)]
            way = np.cross(corners[1] - corners[0], corners[2] - corners[0])
            long = np.linalg.norm(way)
            # What is as small as a needle's head isn't seen to blink.
            if long < 1e-7:
                continue
            where = tuple(np.round(corners.mean(axis=0) * 1e5).astype(int))
            for other, other_way in there.get(where, ()):
                if other_way @ way / long < -0.99 and (other.endswith(THIN) or mat.endswith(THIN)):
                    found[other, mat] = found.get((other, mat), 0) + 1
            there.setdefault(where, []).append((mat, way / long))
    return found


def volume(heap):
    """How much there is inside of all of it: under nought, it is inside out."""
    found = 0.0
    for verts, faces in heap.parts.values():
        points = np.concatenate(verts)
        for face in faces:
            for k in range(1, len(face) - 1):
                a, b, c = points[face[0]], points[face[k]], points[face[k + 1]]
                found += float(a @ np.cross(b, c)) / 6
    return found


def check():
    def of(make):
        heap = Heap()
        make(heap)
        return volume(heap)

    ball = [(math.sin(a) * 0.5, -math.cos(a) * 0.5) for a in np.linspace(0, math.pi, 40)]
    exact = 4 / 3 * math.pi * 0.5**3
    assert abs(of(lambda h: h.box("a", (1, 2, 3), (2, 4, 6), 0.7)) - 6) < 1e-6
    chamfered = of(lambda h: h.block("a", (1, 2, 3), (2, 4, 6), 0.01, 0.7))
    assert 5.99 < chamfered < 6, chamfered
    for axis in ("x", "y", "z", "-x", "-y", "-z"):
        found = of(lambda h, axis=axis: h.turned("a", (3, 2, 1), ball, 60, axis))
        assert abs(found / exact - 1) < 0.02, f"{axis}: {found}"
    bar = of(lambda h: h.pipe("a", [(0, 0, 0), (0, 1, 0), (0, 2, 1)], 0.1, 24, shut=True))
    assert bar > 0.06, bar
    # One that lies and then hangs isn't wrung where it bends: a tap ended in a cone.
    heap = Heap()
    bend = bent([(0, 0, 0), (0, 0.6, 0), (0, 0.9, -0.3), (0.1, 0.9, -0.9)])
    heap.pipe("a", bend, 0.05, -12)
    rings = np.concatenate(heap.parts["a", 0][0]).reshape(-1, 12, 3)
    spokes = (rings - rings.mean(axis=1, keepdims=True)) / 0.05
    assert (np.einsum("nkd,nkd->nk", spokes[1:], spokes[:-1]) > 0.9).all()
    assert len(bend) == 16 and bend[5] == (0, 0.6, 0) and bend[-1] == (0.1, 0.9, -0.9)
    heap = Heap(long=2.0, along=0)
    for x in range(8):
        heap.box("a wall", (x, 0, 0), (x + 0.5, 1, 1))
    assert len(heap.parts) == 4 and heap.triangles() == 8 * 12
    # A thing has its edges cut, and what is seen from across a street doesn't need it.
    for near, faces in ((ROUND, 44), (0.001, 12)):
        heap = Heap(near=near)
        heap.box("wood", (0, 0, 0), (0.5, 0.4, 0.3))
        assert heap.triangles() == faces, heap.triangles()
    # As many sides as it takes, and six if it says that it has six.
    assert sides(0.0008) < 12 < sides(0.01) < 40 < sides(0.05) <= sides(3.0) == MOST_SIDES
    for steps, many in ((12, sides(0.05)), (-6, 6)):
        heap = Heap()
        heap.turned("a", (0, 0, 0), [(0.05, 0), (0.05, 0.1)], steps)
        assert heap.triangles() == many * 2, heap.triangles()
    # A cloth has two faces, and they aren't in the same place.
    grid = [[(x, y, 0.1 * x * y) for x in range(4)] for y in range(3)]
    twice, once = Heap(), Heap()
    twice.sheet("wool", grid)
    twice.sheet("lining", grid, turned=True)
    once.cloth("wool", grid, "lining")
    assert back_to_back(twice) == {("wool", "lining"): 6} and not back_to_back(once)
    assert once.triangles() == twice.triangles()
    # Nor does either come out through the other, however it folds: each triangle of one has the
    # same corners as one of the other.
    folded = [
        [(0.02 * k, 0.02 * i, 0.006 * (-1) ** ((i + k) // 2)) for k in range(9)] for i in range(7)
    ]
    cloth = Heap()
    cloth.cloth("wool", folded, "lining", 0.001)
    front, behind = (
        {tuple(sorted(f)) for f in cloth.parts[mat, 0][1]} for mat in ("wool", "lining")
    )
    assert front == behind and len(front) == 2 * 8 * 6
    # Two rooms and the gap between them: one gets by if it is as wide as they are.
    walls = [(0, -0.2, 4, 0), (0, 2, 4, 2.2), (-0.2, 0, 0, 2), (4, 0, 4.2, 2), (1.9, 0, 2.1, 1)]
    assert walked(walls, (1, 1))(3, 1) and not walked([*walls, (1.9, 1.5, 2.1, 2)], (1, 1))(3, 1)
    print("every shape looks outwards, and nobody goes through a wall")


if __name__ == "__main__":
    check()
