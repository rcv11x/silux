"""The letters the engine writes with, out of a font's own outlines: only the ones it
needs, so that they are sharp at any size and take up nothing.

    python3 tools/museum/letters.py                 native/silux_gpu/letters/letters.bin
    python3 tools/museum/letters.py --check         whether it is up to date

They are DejaVu's 2.37 (Bitstream Vera's licence, beside the file), the same Silux's
pictures are painted with.
"""

import argparse
import pathlib
import struct
import sys

HERE = pathlib.Path(__file__).resolve().parent
INTO = HERE.parents[1] / "native" / "silux_gpu" / "letters" / "letters.bin"
FONTS = pathlib.Path("/usr/share/fonts/TTF")
# In the order `ink.rs` names them.
FACES = ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSansMono.ttf", "DejaVuSansMono-Bold.ttf")
LETTERS = "".join(map(chr, range(32, 127))) + "áéíóúüñÁÉÍÓÚÜÑ¿¡·—–°ºª×±«»…"
MAGIC = b"SILUX INK 1\0"


class Font:
    """What is needed of a TrueType file: its outlines and how wide each letter is."""

    def __init__(self, path):
        self.raw = path.read_bytes()
        many = self._read(">H", 4)[0]
        self.at = {}
        for k in range(many):
            name, _sum, start, _size = self._read(">4sIII", 12 + k * 16)
            self.at[name.decode()] = start
        self.unit = self._read(">H", self.at["head"] + 18)[0]
        self.long = self._read(">h", self.at["head"] + 50)[0]
        self.wide = self._read(">H", self.at["hhea"] + 34)[0]
        self.glyphs = self._letters()

    def _read(self, how, start):
        return struct.unpack_from(how, self.raw, start)

    def _letters(self):
        """Which glyph each letter is, out of the table with segments (format 4)."""
        base = self.at["cmap"]
        for k in range(self._read(">H", base + 2)[0]):
            maker, kind, off = self._read(">HHI", base + 4 + k * 8)
            start = base + off
            if (maker, kind) == (3, 1) and self._read(">H", start)[0] == 4:
                break
        else:
            raise SystemExit("this font has no letters this knows how to read")
        many = self._read(">H", start + 6)[0] // 2
        found = {}
        for k in range(many):
            last = self._read(">H", start + 14 + k * 2)[0]
            first = self._read(">H", start + 16 + many * 2 + k * 2)[0]
            step = self._read(">h", start + 16 + many * 4 + k * 2)[0]
            place = start + 16 + many * 6 + k * 2
            off = self._read(">H", place)[0]
            for code in range(first, min(last, 0xFFFE) + 1):
                if off == 0:
                    found[code] = (code + step) & 0xFFFF
                else:
                    glyph = self._read(">H", place + off + (code - first) * 2)[0]
                    found[code] = (glyph + step) & 0xFFFF if glyph else 0
        return found

    def advance(self, glyph):
        which = min(glyph, self.wide - 1)
        return self._read(">H", self.at["hmtx"] + which * 4)[0]

    def outline(self, glyph):
        """Its contours: each, a list of (x, y, whether it is on the line)."""
        size, how = (4, ">II") if self.long else (2, ">HH")
        start, end = self._read(how, self.at["loca"] + glyph * size)
        if not self.long:
            start, end = start * 2, end * 2
        if start == end:
            return []
        base = self.at["glyf"] + start
        many = self._read(">h", base)[0]
        return self._made_of(base + 10) if many < 0 else self._simple(base + 10, many)

    def _made_of(self, at):
        """A letter with its accent: one glyph and another, moved."""
        found, more = [], True
        while more:
            flags, glyph = self._read(">HH", at)
            at += 4
            if not flags & 2:
                raise SystemExit("a letter is put together in a way this doesn't know")
            dx, dy = self._read(">hh" if flags & 1 else ">bb", at)
            at += 4 if flags & 1 else 2
            turn = (1.0, 0.0, 0.0, 1.0)
            if flags & 8:
                one = self._read(">h", at)[0] / 16384
                turn, at = (one, 0.0, 0.0, one), at + 2
            elif flags & 64:
                x, y = (v / 16384 for v in self._read(">hh", at))
                turn, at = (x, 0.0, 0.0, y), at + 4
            elif flags & 128:
                turn, at = tuple(v / 16384 for v in self._read(">hhhh", at)), at + 8
            a, b, c, d = turn
            for contour in self.outline(glyph):
                found.append(
                    [
                        (round(a * x + c * y) + dx, round(b * x + d * y) + dy, on)
                        for x, y, on in contour
                    ]
                )
            more = flags & 32
        return found

    def _simple(self, at, many):
        ends = self._read(f">{many}H", at)
        at += many * 2
        at += 2 + self._read(">H", at)[0]
        flags = []
        while len(flags) <= ends[-1]:
            flag = self.raw[at]
            at += 1
            again = 1
            if flag & 8:
                again += self.raw[at]
                at += 1
            flags += [flag] * again
        lines = []
        for short, same in ((2, 16), (4, 32)):
            values, now = [], 0
            for flag in flags:
                if flag & short:
                    now += self.raw[at] if flag & same else -self.raw[at]
                    at += 1
                elif not flag & same:
                    now += self._read(">h", at)[0]
                    at += 2
                values.append(now)
            lines.append(values)
        points = [(x, y, flag & 1) for x, y, flag in zip(*lines, flags, strict=False)]
        starts = [0, *(end + 1 for end in ends[:-1])]
        return [points[a : b + 1] for a, b in zip(starts, ends, strict=True)]


def made():
    """All of it: how many faces and letters, and of each letter how far the next one
    is and its contours."""
    out = [MAGIC, struct.pack("<HH", len(FACES), len(LETTERS))]
    for name in FACES:
        font = Font(FONTS / name)
        out.append(struct.pack("<H", font.unit))
        for letter in LETTERS:
            glyph = font.glyphs.get(ord(letter), 0)
            if not glyph:
                raise SystemExit(f"{name} has no «{letter}»")
            contours = font.outline(glyph)
            out.append(struct.pack("<IHH", ord(letter), font.advance(glyph), len(contours)))
            for contour in contours:
                out.append(struct.pack("<H", len(contour)))
                out += [struct.pack("<hhB", *point) for point in contour]
    return b"".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only says whether it is up to date")
    args = parser.parse_args()
    data = made()
    if args.check:
        if not INTO.exists() or INTO.read_bytes() != data:
            sys.exit(f"{INTO.name} isn't what this font gives")
        print("the letters are up to date")
        return
    INTO.parent.mkdir(parents=True, exist_ok=True)
    INTO.write_bytes(data)
    print(f"{len(LETTERS)} letters in {len(FACES)} faces: {len(data) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
