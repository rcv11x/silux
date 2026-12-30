"""Handwriting, by people who aren't the same: the strokes of an alphabet as they are
taught at school, and what each hand does to them afterwards. Only sums, no Blender.

    python3 tools/museum/pieces/hand.py     checks that all of it can be written, and that
                                            no two hands look alike
"""

import math
import random
from dataclasses import dataclass

# Of each letter: how wide it is and its strokes, the first one from where it is joined to
# the one before to where the next one begins. The body of a small letter goes from nought
# to one; what goes up and down, to 1.9 and to -0.8.
SMALL = {
    "a": (0.95, [[(0.74, 0.88), (0.45, 1.0), (0.10, 0.70), (0.10, 0.25), (0.40, 0.0), (0.72, 0.35), (0.78, 0.95), (0.76, 0.20), (0.95, 0.03)]]),
    "b": (0.85, [[(0.0, 0.1), (0.22, 1.2), (0.28, 1.85), (0.12, 1.4), (0.12, 0.15), (0.40, 0.0), (0.68, 0.35), (0.55, 0.85), (0.85, 0.75)]]),
    "c": (0.80, [[(0.72, 0.80), (0.45, 1.0), (0.10, 0.65), (0.12, 0.20), (0.45, 0.0), (0.80, 0.18)]]),
    "d": (0.95, [[(0.72, 0.85), (0.40, 1.0), (0.10, 0.60), (0.15, 0.15), (0.45, 0.0), (0.72, 0.40), (0.82, 1.85), (0.76, 0.30), (0.95, 0.03)]]),
    "e": (0.80, [[(0.02, 0.30), (0.50, 0.55), (0.62, 0.85), (0.40, 1.0), (0.12, 0.70), (0.12, 0.25), (0.42, 0.0), (0.80, 0.20)]]),
    "f": (0.62, [[(0.0, 0.1), (0.35, 1.0), (0.55, 1.80), (0.36, 1.75), (0.30, 0.80), (0.25, -0.60), (0.12, -0.50), (0.35, 0.10), (0.62, 0.25)]]),
    "g": (0.90, [[(0.72, 0.85), (0.40, 1.0), (0.10, 0.60), (0.20, 0.15), (0.50, 0.10), (0.74, 0.50), (0.76, 0.95), (0.68, -0.50), (0.35, -0.80), (0.15, -0.50), (0.90, 0.12)]]),
    "h": (0.90, [[(0.0, 0.1), (0.25, 1.2), (0.30, 1.85), (0.15, 1.50), (0.12, 0.0), (0.20, 0.70), (0.50, 1.0), (0.70, 0.70), (0.70, 0.15), (0.90, 0.05)]]),
    "i": (0.42, [[(0.0, 0.2), (0.20, 0.95), (0.20, 0.15), (0.42, 0.03)], [(0.25, 1.36), (0.28, 1.42)]]),
    "j": (0.42, [[(0.0, 0.2), (0.25, 0.95), (0.20, -0.60), (0.0, -0.75), (-0.05, -0.45), (0.42, 0.12)], [(0.29, 1.36), (0.32, 1.42)]]),
    "k": (0.85, [[(0.0, 0.1), (0.25, 1.2), (0.30, 1.85), (0.15, 1.40), (0.12, 0.0), (0.20, 0.50), (0.60, 0.95), (0.27, 0.52), (0.62, 0.05), (0.85, 0.08)]]),
    "l": (0.48, [[(0.0, 0.1), (0.30, 1.2), (0.35, 1.85), (0.18, 1.60), (0.15, 0.30), (0.32, 0.0), (0.48, 0.10)]]),
    "m": (1.12, [[(0.0, 0.3), (0.12, 0.95), (0.12, 0.0), (0.20, 0.70), (0.40, 1.0), (0.50, 0.70), (0.50, 0.0), (0.58, 0.70), (0.80, 1.0), (0.92, 0.70), (0.92, 0.15), (1.12, 0.03)]]),
    "n": (0.84, [[(0.0, 0.3), (0.12, 0.95), (0.12, 0.0), (0.20, 0.70), (0.46, 1.0), (0.62, 0.70), (0.62, 0.15), (0.84, 0.03)]]),
    "o": (0.88, [[(0.50, 1.0), (0.12, 0.70), (0.12, 0.25), (0.42, 0.0), (0.72, 0.30), (0.70, 0.80), (0.45, 1.0), (0.62, 0.86), (0.88, 0.90)]]),
    "p": (0.88, [[(0.0, 0.3), (0.15, 0.95), (0.10, -0.75), (0.15, 0.60), (0.45, 1.0), (0.72, 0.70), (0.62, 0.18), (0.32, 0.06), (0.88, 0.12)]]),
    "q": (0.90, [[(0.72, 0.85), (0.40, 1.0), (0.10, 0.60), (0.20, 0.10), (0.55, 0.15), (0.75, 0.95), (0.72, -0.75), (0.90, 0.10)]]),
    "r": (0.62, [[(0.0, 0.3), (0.15, 0.95), (0.20, 0.80), (0.48, 0.92), (0.42, 0.30), (0.62, 0.03)]]),
    "s": (0.72, [[(0.0, 0.05), (0.45, 1.05), (0.32, 0.75), (0.58, 0.30), (0.35, 0.0), (0.08, 0.12), (0.72, 0.12)]]),
    "t": (0.56, [[(0.0, 0.2), (0.30, 1.50), (0.22, 0.30), (0.38, 0.0), (0.56, 0.12)], [(0.04, 1.04), (0.54, 1.10)]]),
    "u": (0.86, [[(0.0, 0.3), (0.12, 0.95), (0.12, 0.25), (0.35, 0.0), (0.60, 0.30), (0.66, 0.95), (0.66, 0.20), (0.86, 0.03)]]),
    "v": (0.80, [[(0.0, 0.7), (0.10, 0.95), (0.35, 0.0), (0.62, 0.95), (0.80, 0.86)]]),
    "w": (1.10, [[(0.0, 0.7), (0.10, 0.95), (0.28, 0.0), (0.52, 0.85), (0.70, 0.0), (0.92, 0.95), (1.10, 0.86)]]),
    "x": (0.78, [[(0.0, 0.8), (0.18, 0.95), (0.55, 0.05), (0.78, 0.10)], [(0.68, 0.96), (0.08, 0.0)]]),
    "y": (0.84, [[(0.0, 0.3), (0.12, 0.95), (0.15, 0.40), (0.40, 0.20), (0.66, 0.95), (0.52, -0.55), (0.22, -0.80), (0.12, -0.50), (0.84, 0.12)]]),
    "z": (0.76, [[(0.0, 0.85), (0.60, 0.95), (0.08, 0.05), (0.76, 0.06)]]),
}  # fmt: skip
CAPITALS = {
    "A": (1.10, [[(0.02, 0.0), (0.50, 1.80), (0.56, 1.80), (0.98, 0.0)], [(0.22, 0.66), (0.86, 0.70)]]),
    "B": (1.05, [[(0.14, 0.0), (0.18, 1.80), (0.70, 1.62), (0.66, 1.10), (0.20, 0.96), (0.86, 0.78), (0.82, 0.12), (0.10, 0.0)]]),
    "C": (1.10, [[(0.98, 1.50), (0.62, 1.82), (0.12, 1.20), (0.16, 0.36), (0.62, 0.0), (1.02, 0.28)]]),
    "D": (1.15, [[(0.20, 1.76), (0.16, 0.04), (0.80, 0.20), (0.98, 1.0), (0.70, 1.68), (0.08, 1.80)]]),
    "E": (0.98, [[(0.86, 1.70), (0.36, 1.78), (0.18, 1.30), (0.52, 0.98), (0.14, 0.60), (0.36, 0.0), (0.92, 0.22)]]),
    "F": (0.92, [[(0.20, 1.76), (0.16, 0.0)], [(0.06, 1.74), (0.92, 1.80)], [(0.18, 0.96), (0.70, 1.0)]]),
    "G": (1.15, [[(0.98, 1.50), (0.60, 1.82), (0.12, 1.20), (0.16, 0.36), (0.62, 0.0), (0.98, 0.40), (0.98, 0.82), (0.60, 0.80)]]),
    "J": (0.92, [[(0.30, 1.74), (0.92, 1.80), (0.70, 1.60), (0.60, -0.30), (0.26, -0.42), (0.10, -0.05)]]),
    "K": (1.05, [[(0.18, 1.80), (0.14, 0.0)], [(0.92, 1.76), (0.20, 0.90), (0.98, 0.0)]]),
    "L": (0.92, [[(0.40, 1.60), (0.34, 1.82), (0.20, 1.40), (0.14, 0.10), (0.50, 0.06), (0.92, 0.12)]]),
    "M": (1.35, [[(0.06, 0.0), (0.22, 1.76), (0.28, 1.70), (0.64, 0.40), (1.02, 1.76), (1.10, 1.70), (1.24, 0.0)]]),
    "N": (1.15, [[(0.08, 0.0), (0.18, 1.76), (0.24, 1.70), (0.92, 0.06), (0.98, 0.10), (1.06, 1.80)]]),
    "O": (1.15, [[(0.62, 1.80), (0.12, 1.30), (0.14, 0.40), (0.58, 0.0), (1.02, 0.50), (1.0, 1.36), (0.56, 1.82)]]),
    "P": (1.0, [[(0.14, 0.0), (0.18, 1.70), (0.64, 1.80), (0.88, 1.36), (0.64, 0.92), (0.18, 0.86)]]),
    "R": (1.08, [[(0.14, 0.0), (0.18, 1.70), (0.64, 1.80), (0.84, 1.36), (0.60, 0.96), (0.22, 0.90), (0.98, 0.0)]]),
    "S": (0.98, [[(0.86, 1.52), (0.52, 1.82), (0.16, 1.42), (0.48, 1.0), (0.84, 0.52), (0.50, 0.0), (0.06, 0.30)]]),
    "T": (1.05, [[(0.06, 1.72), (1.04, 1.82)], [(0.56, 1.76), (0.50, 0.0)]]),
    "V": (1.08, [[(0.04, 1.78), (0.48, 0.0), (0.56, 0.0), (1.02, 1.82)]]),
    "W": (1.50, [[(0.04, 1.78), (0.38, 0.0), (0.72, 1.20), (1.06, 0.0), (1.44, 1.82)]]),
}  # fmt: skip
OTHERS = {
    " ": (0.62, []),
    ".": (0.36, [[(0.10, 0.02), (0.13, 0.05)]]),
    ",": (0.36, [[(0.14, 0.08), (0.06, -0.26)]]),
    "!": (0.46, [[(0.26, 1.80), (0.18, 0.46)], [(0.14, 0.02), (0.17, 0.05)]]),
    "¡": (0.46, [[(0.18, 0.60), (0.10, -0.74)], [(0.22, 1.0), (0.25, 1.03)]]),
    "?": (0.72, [[(0.12, 1.44), (0.36, 1.74), (0.62, 1.42), (0.34, 0.92), (0.30, 0.46)], [(0.25, 0.02), (0.28, 0.05)]]),
    "¿": (0.72, [[(0.42, 0.62), (0.36, 0.20), (0.10, -0.26), (0.32, -0.62), (0.60, -0.34)], [(0.44, 1.02), (0.47, 1.05)]]),
    "–": (0.80, [[(0.10, 0.62), (0.68, 0.66)]]),
    "Q": (1.20, [[(0.92, 1.58), (0.44, 1.76), (0.10, 0.88), (0.46, 0.0), (1.02, 0.62), (0.92, 1.58)], [(0.66, 0.40), (1.14, -0.14)]]),
    "&": (1.05, [[(0.98, 0.10), (0.22, 1.36), (0.44, 1.70), (0.62, 1.36), (0.10, 0.52), (0.36, 0.0), (0.90, 0.72)]]),
    ":": (0.40, [[(0.14, 0.12), (0.17, 0.15)], [(0.18, 0.92), (0.21, 0.95)]]),
    "0": (0.88, [[(0.46, 1.66), (0.12, 1.10), (0.14, 0.32), (0.44, 0.0), (0.76, 0.52), (0.74, 1.30), (0.42, 1.68)]]),
    "1": (0.60, [[(0.10, 1.20), (0.38, 1.66), (0.34, 0.0)]]),
    "2": (0.86, [[(0.12, 1.30), (0.40, 1.68), (0.72, 1.28), (0.50, 0.74), (0.10, 0.02), (0.82, 0.06)]]),
    "3": (0.84, [[(0.12, 1.50), (0.48, 1.68), (0.68, 1.28), (0.34, 0.92), (0.72, 0.52), (0.44, 0.0), (0.08, 0.20)]]),
    "4": (0.88, [[(0.52, 1.66), (0.10, 0.58), (0.80, 0.62)], [(0.58, 1.04), (0.54, 0.0)]]),
    "5": (0.86, [[(0.72, 1.66), (0.24, 1.60), (0.18, 0.96), (0.56, 1.04), (0.74, 0.50), (0.44, 0.0), (0.08, 0.16)]]),
    "6": (0.84, [[(0.62, 1.64), (0.20, 1.00), (0.14, 0.32), (0.44, 0.0), (0.72, 0.40), (0.46, 0.80), (0.16, 0.44)]]),
    "7": (0.86, [[(0.08, 1.60), (0.78, 1.66), (0.30, 0.0)], [(0.22, 0.86), (0.72, 0.92)]]),
    "8": (0.86, [[(0.62, 1.40), (0.38, 1.68), (0.18, 1.30), (0.68, 0.48), (0.42, 0.0), (0.12, 0.40), (0.62, 1.12), (0.64, 1.42)]]),
    "9": (0.84, [[(0.66, 1.30), (0.38, 1.66), (0.12, 1.24), (0.36, 0.86), (0.66, 1.24), (0.60, 0.50), (0.34, 0.0)]]),
}  # fmt: skip
ACCENTS = {
    "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ñ": "n",
}  # fmt: skip


@dataclass(frozen=True)
class Hand:
    """How somebody writes: how tall their small letters are, in metres; how much they lean
    to the right, how wide they are and how far apart; whether they join them; how much
    their pulse shakes; how the line goes up as it goes on; how flat the letters get as
    their hand gets tired of them; and how thick the pen is."""

    tall: float = 0.0050
    leans: float = 0.25
    wide: float = 1.0
    apart: float = 0.0
    joined: bool = True
    shakes: float = 0.02
    climbs: float = 0.0
    hurry: float = 0.0
    pen: float = 0.00042


def _strokes(letter):
    """How wide it is, its strokes and whether it can be joined."""
    if letter in ACCENTS:
        wide, strokes = SMALL[ACCENTS[letter]]
        middle = wide / 2
        if letter == "ñ":
            mark = [(middle - 0.32, 1.30), (middle - 0.12, 1.46), (middle + 0.10, 1.30), (middle + 0.32, 1.46)]  # fmt: skip
        else:
            mark = [(middle - 0.02, 1.28), (middle + 0.20, 1.62)]
        # Its dot gives way to the accent.
        return wide, [strokes[0], mark], True
    if letter in SMALL:
        return *SMALL[letter], True
    return *(CAPITALS.get(letter) or OTHERS[letter]), False


def written(words, hand, seed=0):
    """The strokes of `words` in that hand, one after another, from the foot of the first
    letter: each, a list of places in metres."""
    rng, lines, joined, x = random.Random(f"{words}/{seed}"), [], None, 0.0
    # Nobody makes two letters alike, nor all of them as tall.
    for n, letter in enumerate(words):
        wide, strokes, small = _strokes(letter)
        tired = 1.0 - hand.hurry * min(n / 6, 1.0)
        size = rng.uniform(1 - 2 * hand.shakes, 1 + 2 * hand.shakes)
        rises = rng.gauss(0, hand.shakes * 0.8)

        def there(px, py, x=x, size=size, tired=tired, rises=rises, small=small):
            up = (py * size * (tired if small else 1.0) + rises) + hand.climbs * (x + px)
            px = (px + rng.gauss(0, hand.shakes)) * hand.wide * size
            up += rng.gauss(0, hand.shakes)
            return ((x + px + hand.leans * up) * hand.tall, up * hand.tall)

        for k, stroke in enumerate(strokes):
            made = [there(px, py) for px, py in stroke]
            if k == 0 and small and hand.joined and joined is not None:
                # What begins at its top is closed there; the rest, where the last one ended.
                joined += made if letter in "acdgqoáó" else made[1:]
                continue
            lines.append(made)
            if k == 0:
                joined = made if small and hand.joined else None
        if not small:
            joined = None
        x += (wide + hand.apart) * hand.wide * size
    return lines


def long(lines):
    """How far a line of writing gets."""
    return max(x for line in lines for x, _y in line)


# Who signed that week, each as they write, and with which of the pens there were.
GUESTS = (
    ("Nuria P.", Hand(0.0050, 0.42, 0.95, joined=True, climbs=0.05), "blue"),
    ("J. Weber", Hand(0.0044, 0.05, 1.20, 0.10, False, 0.015, pen=0.00036), "ink"),
    ("Tomás y Elena", Hand(0.0056, 0.12, 1.12, shakes=0.030, pen=0.00050), "blue"),
    ("M. Rosell", Hand(0.0062, 0.75, 1.55, shakes=0.030, climbs=0.10, hurry=0.72), "ink"),
    ("Aiko", Hand(0.0036, 0.0, 0.92, 0.26, False, 0.012, pen=0.00030), "ink"),
    ("Carmen Vidal", Hand(0.0052, 0.30, 0.90, shakes=0.075, climbs=-0.04), "blue"),
    ("Pablo", Hand(0.0088, -0.08, 1.05, 0.22, False, 0.085, pen=0.00085), "wax 0"),
    ("O. Lindqvist", Hand(0.0040, 0.55, 0.78, shakes=0.018, pen=0.00034), "ink"),
    ("Fam. Duarte", Hand(0.0058, 0.20, 1.0, joined=True, shakes=0.022, pen=0.00055), "ink"),
    ("Priya S.", Hand(0.0046, 0.34, 1.30, shakes=0.026, climbs=0.08, pen=0.00038), "blue"),
    ("Luc", Hand(0.0074, 0.10, 1.65, shakes=0.035, hurry=0.45, pen=0.00048), "ink"),
)  # fmt: skip
SAID = (
    ("¡Volveremos!", Hand(0.0062, 0.28, 0.95, climbs=0.06, pen=0.00050), "blue"),
    ("Best museum ever", Hand(0.0046, 0.10, 1.05, 0.06, False, 0.022), "ink"),
    ("Leo, 7 años", Hand(0.0082, -0.10, 1.0, 0.18, False, 0.090, pen=0.00090), "wax 2"),
)


def check():
    looks = set()
    for words, hand, _pen in (*GUESTS, *SAID):
        lines = written(words, hand)
        far = long(lines)
        assert 0.012 < far < 0.120, f"{words}: {far:.3f} m"
        assert all(len(line) > 1 for line in lines), words
        assert lines == written(words, hand), "each round it would be another"
        looks.add((round(hand.leans, 2), round(hand.tall, 4), round(hand.wide, 2)))
        # Joined, it is a stroke to each word and what goes over it; apart, one to a letter.
        if not hand.joined:
            assert len(lines) >= len(words.replace(" ", ""))
    assert len(looks) == len(GUESTS) + len(SAID)
    # And all that can be written, with no two letters the same.
    every = {letter: _strokes(letter) for letter in (*SMALL, *CAPITALS, *OTHERS, *ACCENTS)}
    seen = [repr(strokes) for _wide, strokes, _small in every.values()]
    assert len(set(seen)) == len(seen)
    assert set("0123456789:") <= set(every)
    assert not math.isclose(long(written("Luc", GUESTS[0][1])), long(written("Luc", GUESTS[10][1])))
    print(f"{len(looks)} hands, and no two alike")


if __name__ == "__main__":
    check()
