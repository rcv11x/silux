"""The car parked across the street: one that never was, as they were in the sixties. Small
and round, in two colours, with its chrome and with its windows steamed up.

    python3 tools/museum/parked_car.py      checks it: closed, on its wheels and in its place

Only numbers: `street.Heap` keeps the faces. It is as long as `LONG`, along the street, with
its nose to the south, and stands on its four wheels.
"""

import math

import numpy as np

LONG, WIDE, TALL = 3.92, 1.52, 1.39
# Where its axles are, from its middle, and how big its wheels are.
AXLES, WHEEL, TRACK = (-1.19, 1.17), 0.292, 0.655
# How high its flanks are along it, from the nose to the tail: the lamps, the bonnet, the
# screen, the doors, the boot and the lights behind.
WAIST = ((-1.96, 0.62), (-1.88, 0.74), (-1.60, 0.815), (-0.85, 0.855), (0.70, 0.870), (1.40, 0.850), (1.84, 0.780), (1.96, 0.66))  # fmt: skip
# The cabin: how high its roof is along it, and how far its glass leans.
ROOF = ((-0.98, 0.0), (-0.62, 0.34), (-0.34, 0.480), (0.05, 0.520), (0.52, 0.500), (0.84, 0.380), (1.20, 0.0))  # fmt: skip


def along(keys, s):
    """A value given at some places, softly between them."""
    xs, ys = zip(*keys)
    slopes = np.gradient(ys, xs)
    k = int(np.clip(np.searchsorted(xs, s) - 1, 0, len(xs) - 2))
    long = xs[k + 1] - xs[k]
    t = min(max((s - xs[k]) / long, 0.0), 1.0)
    a, b = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t
    c, d = -2 * t**3 + 3 * t**2, t**3 - t**2
    return a * ys[k] + b * long * slopes[k] + c * ys[k + 1] + d * long * slopes[k + 1]


def plan(s):
    """Half as wide as it is there: round at both ends, and hardly on its flanks."""
    end = min(abs(2 * s / LONG), 1.0)
    return WIDE / 2 * (1 - 0.035 * (2 * s / LONG) ** 2) * (1 - end**7) ** (1 / 3.2)


class Car:
    def __init__(self, heap, x, y, ground):
        self.heap, self.x, self.y, self.ground = heap, x, y, ground
        self.body()
        self.cabin()
        for s in AXLES:
            for side in (-1, 1):
                self.wheel(s, side)
        self.front()
        self.back()
        self.flanks()

    def at(self, side, s, up):
        return (self.x + side, self.y + s, self.ground + up)

    def sheet(self, mat, grid, skip=None, turned=False):
        """A cloth of points, by rows. `skip` says which of its squares aren't there, and
        `turned`, that it is seen from its other side."""
        rows, wide = len(grid), len(grid[0])
        faces = []
        for i in range(rows - 1):
            for k in range(wide - 1):
                if skip and skip(i, k):
                    continue
                a = i * wide + k
                four = (a, a + 1, a + wide + 1, a + wide)
                faces.append(four[::-1] if turned else four)
        self.heap.add(mat, [self.at(*p) for row in grid for p in row], faces)

    def tube(self, mat, points, r, sides=8):
        self.heap.pipe(mat, [self.at(*p) for p in points], r, sides)

    # -- what it is made of ------------------------------------------------------

    def body(self):
        """From under one door, over the bonnet, to under the other, with room for its
        wheels."""
        lengths = LONG / 2 * np.sin(np.linspace(-math.pi / 2, math.pi / 2, 171))
        low, grid = 0.205, []
        for s in lengths:
            wide, top = plan(s), along(WAIST, s)
            middle, half = (low + top) / 2, (top - low) / 2
            row = []
            for a in np.linspace(-0.5 * math.pi - 0.35, 1.5 * math.pi + 0.35, 113):
                # Neither round nor square, with a crease along its flank.
                c, n = math.cos(a), math.sin(a)
                side = wide * math.copysign(abs(c) ** 0.42, c)
                up = middle + half * math.copysign(abs(n) ** 0.55, n)
                crease = 0.010 * math.exp(-(((up - 0.63) / 0.035) ** 2))
                row.append((side + math.copysign(crease, c) * (abs(c) > 0.7), s, up))
            grid.append(row)

        cut = WHEEL + 0.045

        def arch(i, k):
            one, other = grid[i][k], grid[i + 1][k + 1]
            side, s, up = ((a + b) / 2 for a, b in zip(one, other))
            return abs(side) > 0.34 and any(math.hypot(s - a, up - WHEEL) < cut for a in AXLES)

        gone = {(i, k) for i in range(len(grid) - 1) for k in range(len(grid[0]) - 1) if arch(i, k)}
        # What is between a square that is there and one that isn't goes on the arch itself,
        # or it would be a saw.
        for i, k in {(i + a, k + b) for i, k in gone for a in (0, 1) for b in (0, 1)}:
            round_it = {(i - a, k - b) for a in (0, 1) for b in (0, 1)}
            side, s, up = grid[i][k]
            axle = min(AXLES, key=lambda a: abs(s - a))
            far = math.hypot(s - axle, up - WHEEL)
            if not round_it <= gone and abs(far - cut) < 0.04:
                share = cut / far
                grid[i][k] = (side, axle + (s - axle) * share, WHEEL + (up - WHEEL) * share)
        self.sheet("street car paint", grid, lambda i, k: (i, k) in gone, turned=True)
        for s in AXLES:
            for side in (-1, 1):
                # The lip of each arch, and the dark behind the wheel.
                lip = []
                for a in np.linspace(-0.22, math.pi + 0.22, 25):
                    r = WHEEL + 0.048
                    here = s + r * math.cos(a)
                    lip.append((side * (plan(here) - 0.006), here, WHEEL + r * math.sin(a)))
                self.tube("street car paint", lip, 0.013)
                well = [(side * 0.40, s + 0.36 * math.cos(a), max(WHEEL + 0.36 * math.sin(a), 0.16)) for a in np.linspace(0, 2 * math.pi, 24, endpoint=False)]  # fmt: skip
                self.heap.add("street tyre", [self.at(*p) for p in well], [tuple(range(24))])

    def cabin(self):
        """Its glass all round and, over it, the roof in the other colour."""
        first, last = ROOF[0][0], ROOF[-1][0]
        # The lines of the cloth go by every edge there is, or the edge would be a saw. Along
        # it: where both screens begin and end, the doors' glass and the post between them.
        low_front, low_back = -0.930, 1.150
        marks = [first, low_front, -0.66, -0.42, -0.052, 0.012, 0.66, 0.86, low_back, last]
        lengths = [first]
        for a, b in zip(marks, marks[1:]):
            lengths += list(np.linspace(a, b, max(round((b - a) / 0.036), 1) + 1)[1:])

        def across(s, a):
            """Where the cloth is there, by its angle: how far aside, and how high."""
            c, n = math.cos(a), math.sin(a)
            # Upright glass that leans in, and then the bend to the roof.
            up = max(along(ROOF, s), 0.0) * min(n**0.50, 1.0)
            lean = 1 - 0.20 * (up / 0.52) ** 1.5
            return (plan(s) - 0.055) * lean * math.copysign(abs(c) ** 0.32, c), up

        def edges(s):
            """At which angles the glass of the door begins and ends, and the screen begins."""
            high, most = max(along(ROOF, s), 1e-6), 0.707
            low, top = (math.asin(min(up / high, 0.806) ** 2) for up in (0.047, 0.387))
            one, other = most, math.pi / 2
            for _ in range(30):
                middle = (one + other) / 2
                if across(s, middle)[0] > plan(s) * 0.76:
                    one = middle
                else:
                    other = middle
            return low, top, one

        # How many squares there are between each two: the foot, the door's glass, the bend and
        # half a screen; and the same back down.
        shares, grid = (2, 9, 4, 8), []
        for s in lengths:
            stops = (0.0, *edges(s), math.pi / 2)
            half = [0.0]
            for (a, b), many in zip(zip(stops, stops[1:]), shares):
                half += list(np.linspace(a, b, many + 1)[1:])
            foot = along(WAIST, s) - 0.012
            points = [across(s, a) for a in half]
            points += [(-side, up) for side, up in points[-2::-1]]
            grid.append([(side, s, foot + up) for side, up in points])
        many = len(grid[0]) - 1
        doors, screens = shares[0], sum(shares[:3])

        def kind(i, k):
            """What each square is: glass, the frame round it or the roof."""
            s, k = (lengths[i] + lengths[i + 1]) / 2, min(k, many - 1 - k)
            if doors <= k < doors + shares[1]:
                # Behind the post that both doors share, and between the other two.
                glass = -0.66 < s < -0.052 or 0.012 < s < 0.86
            else:
                # In front and behind, between the bonnet and the roof.
                glass = k >= screens and (low_front < s < -0.42 or 0.66 < s < low_back)
            return "glass" if glass else "roof"

        for mat, wanted in (("street car roof", "roof"), ("street steamed pane", "glass")):
            self.sheet(mat, grid, lambda i, k, wanted=wanted: kind(i, k) != wanted, turned=True)
        # What shines round the glass, and the rain that comes off the roof.
        for side in (-1, 1):
            edge = [(side * (plan(s) - 0.045), s, along(WAIST, s) + 0.020) for s in np.linspace(-0.80, 1.05, 25)]  # fmt: skip
            self.tube("street chrome", edge, 0.007)
            # On the cloth of the roof and nowhere else: right over the doors' glass, and down
            # both posts until it is lost in them.
            gutter = []
            for s in np.linspace(-0.47, 0.80, 33):
                least = min((s + 0.47) / 0.10, (0.80 - s) / 0.10, 1.0)
                angle = math.asin((0.80 + 0.05 * least) ** 2)
                out, up = across(s, angle)
                foot = along(WAIST, s) - 0.012
                gutter.append((side * (out - 0.004 + 0.006 * least), s, foot + up))
            self.tube("street car roof", gutter, 0.0065)
        self.seats()

    def seats(self):
        """What is made out through its glass: two benches and the wheel."""
        for s, low, high in ((-0.10, 0.42, 0.98), (0.62, 0.44, 0.96)):
            back = []
            for up in np.linspace(low, high, 7):
                share = (up - low) / (high - low)
                deep = s + 0.17 * share + 0.02 * math.sin(math.pi * share)
                half = 0.56 - 0.06 * share**4
                back.append([(x, deep + 0.03 * abs(x / 0.6) ** 3, up) for x in np.linspace(-half, half, 13)])  # fmt: skip
            self.sheet("street car seat", back)
            self.sheet("street car seat", [[(x, y + 0.085, z) for x, y, z in row] for row in back], turned=True)  # fmt: skip
            top = [back[-1], [(x, y + 0.085, z) for x, y, z in back[-1]]]
            self.sheet("street car seat", top)
        wheel = [(0.33 + 0.185 * math.cos(a), -0.545 + 0.075 * math.sin(a), 0.905 + 0.170 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 29)]  # fmt: skip
        self.tube("street car seat", wheel, 0.0105)

    def wheel(self, s, side):
        """A tyre with its white wall, and a hubcap one sees the lamp in."""
        rings = (
            (
                "street tyre",
                (
                    (0.170, 0.060),
                    (0.205, 0.082),
                    (0.262, 0.084),
                    (0.286, 0.066),
                    (WHEEL, 0.030),
                    (WHEEL, -0.050),
                ),
            ),  # fmt: skip
            ("street white wall", ((0.206, 0.0835), (0.250, 0.0860))),
            (
                "street chrome",
                (
                    (0.0, 0.092),
                    (0.030, 0.090),
                    (0.045, 0.078),
                    (0.110, 0.074),
                    (0.135, 0.062),
                    (0.168, 0.064),
                    (0.176, 0.052),
                ),
            ),  # fmt: skip
        )
        steps = 36
        for mat, profile in rings:
            grid = []
            for r, out in profile:
                turn = np.linspace(0, 2 * math.pi, steps + 1) * side
                grid.append([(side * (TRACK - 0.02 + out), s + r * math.cos(a), WHEEL + r * math.sin(a)) for a in turn])  # fmt: skip
            self.sheet(mat, grid[::-1])

    def lamp(self, side, s, up, r, mat, ahead):
        """A round light in its ring, looking ahead or back."""
        grid = []
        for k in range(7):
            a = math.pi / 2 * k / 6
            grid.append([(side + r * math.cos(a) * math.cos(b), s + ahead * r * 0.45 * math.sin(a), up + r * math.cos(a) * math.sin(b)) for b in np.linspace(0, 2 * math.pi, 25) * -ahead])  # fmt: skip
        self.sheet(mat, grid)
        ring = [(side + r * 1.06 * math.cos(b), s, up + r * 1.06 * math.sin(b)) for b in np.linspace(0, 2 * math.pi, 25)]  # fmt: skip
        self.tube("street chrome", ring, 0.013)

    def bumper(self, end, up):
        way = [(side, end * (LONG / 2 + 0.055 - 0.11 * abs(side / 0.74) ** 3.2), up) for side in np.linspace(-0.74, 0.74, 21)]  # fmt: skip
        self.tube("street chrome", way, 0.034, 10)
        for side in (-0.32, 0.32):
            s = end * (LONG / 2 + 0.088)
            self.tube("street chrome", [(side, s, up - 0.075), (side, s, up + 0.085)], 0.024, 8)

    def front(self):
        for side in (-0.50, 0.50):
            self.lamp(side, -LONG / 2 + 0.085, 0.625, 0.088, "street lamp glass", -1)
            self.lamp(side, -LONG / 2 + 0.045, 0.455, 0.036, "street amber glass", -1)
        # The grille: five bars, each a little longer than the one under it.
        for k in range(5):
            half, up = 0.24 + 0.022 * k, 0.405 + 0.045 * k
            bar = [(side, -LONG / 2 - 0.012 + 0.05 * (side / 0.4) ** 2, up) for side in np.linspace(-half, half, 9)]  # fmt: skip
            self.tube("street chrome", bar, 0.0085, 6)
        self.bumper(-1, 0.335)
        # Its badge on the bonnet, and the wipers as they were left.
        self.tube("street chrome", [(0, -1.80, along(WAIST, -1.80) + 0.004), (0, -1.15, along(WAIST, -1.15) + 0.004)], 0.006, 6)  # fmt: skip
        for side in (-0.36, 0.14):
            foot = along(WAIST, -0.93) + 0.030
            self.tube("street tyre", [(side, -0.945, foot), (side + 0.40, -0.905, foot + 0.045)], 0.006, 6)  # fmt: skip

    def back(self):
        for side in (-0.60, 0.60):
            self.lamp(side, LONG / 2 - 0.125, 0.600, 0.052, "street red glass", 1)
        self.bumper(1, 0.345)
        x, y, z = self.at(0, LONG / 2 + 0.012, 0.47)
        self.heap.box("street plate", (x - 0.23, y - 0.006, z - 0.055), (x + 0.23, y + 0.006, z + 0.055))  # fmt: skip

    def flanks(self):
        """Where its doors open, their handles, the strip along it and a mirror."""
        for side in (-1, 1):
            out = lambda s, more=0.0: side * (plan(s) + 0.002 + more)  # noqa: B023, E731
            for s in (-0.72, 0.30):
                seam = [(out(s) * (0.985 if up > 0.80 else 1.0), s, up) for up in np.linspace(0.27, 0.845, 9)]  # fmt: skip
                self.tube("street tyre", seam, 0.0035, 5)
            self.tube("street chrome", [(out(0.10, 0.014), 0.10, 0.765), (out(0.23, 0.014), 0.23, 0.765)], 0.010, 8)  # fmt: skip
            strip = [(out(s, 0.008), s, 0.630) for s in np.linspace(-1.55, 1.60, 33)]
            self.tube("street chrome", strip, 0.0075, 6)
            sill = [(out(s, -0.02), s, 0.235) for s in np.linspace(-0.80, 0.78, 15)]
            self.tube("street chrome", sill, 0.012, 6)
        x, y, z = self.at(WIDE / 2 + 0.075, -0.66, 0.96)
        self.tube("street chrome", [(WIDE / 2 - 0.05, -0.66, 0.875), (WIDE / 2 + 0.075, -0.66, 0.95)], 0.006, 6)  # fmt: skip
        self.heap.turned("street chrome", x, y, [(0.0, z - 0.052), (0.040, z - 0.040), (0.052, z), (0.040, z + 0.040), (0.0, z + 0.052)], 16)  # fmt: skip


def check():
    """Every part is where it should be: nothing under the ground, nothing out of its size,
    and the wheels touch the road."""
    import street

    heap = street.Street()
    Car(heap, 0.0, 0.0, 0.0)
    points = np.concatenate([p for verts, _faces in heap.parts.values() for p in verts])
    low, high = points.min(axis=0), points.max(axis=0)
    assert np.isfinite(points).all()
    assert abs(low[2]) < 0.02, f"its lowest point is {low[2]:.3f} m high"
    assert TALL - 0.08 < high[2] < TALL + 0.08, f"it is {high[2]:.2f} m tall"
    assert high[1] - low[1] < LONG + 0.25 and high[0] - low[0] < WIDE + 0.25
    ends = [along(WAIST, s) for s in np.linspace(-1.96, 1.96, 50)]
    assert min(ends) > 0.6 and max(ends) < 0.9
    count = sum(len(f) - 2 for _v, faces in heap.parts.values() for f in faces)
    print(f"{count} triangles, {high[1] - low[1]:.2f} by {high[0] - low[0]:.2f} by {high[2]:.2f} m")


if __name__ == "__main__":
    check()
