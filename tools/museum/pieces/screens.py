"""Tubes with something written on them, dot by dot, as their time had it."""

from shapes import _mesh, add, smooth

# Letters of five dots by seven, by columns, the lowest bit on top.
DOTS = {
    "-": "0808080808", ".": "0060600000", ",": "0050300000", "/": "2010080402", ">": "4122140800",
    ":": "0036360000", "'": "0005030000", "(": "001C224100", ")": "0041221C00", "?": "0201510906",
    "0": "3E5149453E", "1": "00427F4000", "2": "4261514946", "3": "2141454B31", "4": "1814127F10",
    "5": "2745454539", "6": "3C4A494930", "7": "0171090503", "8": "3649494936", "9": "064949291E",
    "A": "7E1111117E", "B": "7F49494936", "C": "3E41414122", "D": "7F4141221C", "E": "7F49494941",
    "F": "7F09090901", "G": "3E4149497A", "H": "7F0808087F", "I": "00417F4100", "J": "2040413F01",
    "K": "7F08142241", "L": "7F40404040", "M": "7F020C027F", "N": "7F0408107F", "O": "3E4141413E",
    "P": "7F09090906", "Q": "3E4151215E", "R": "7F09192946", "S": "4649494931", "T": "01017F0101",
    "U": "3F4040403F", "V": "1F2040201F", "W": "3F4038403F", "X": "6314081463", "Y": "0708700807",
    "Z": "6151494543", "Á": "7815161578", "a": "2054545478", "b": "7F48444438", "c": "3844444420",
    "d": "384444487F", "e": "3854545418", "f": "087E090102", "g": "0C5252523E", "h": "7F08040478",
    "i": "00447D4000", "j": "2040443D00", "k": "7F10284400", "l": "00417F4000", "m": "7C04180478",
    "n": "7C08040478", "o": "3844444438", "p": "7C14141408", "q": "081414187C", "r": "7C08040408",
    "s": "4854545420", "t": "043F444020", "u": "3C4040207C", "v": "1C2040201C", "w": "3C4030403C",
    "x": "4428102844", "y": "0C5050503C", "z": "4464544C44",
    # A whole block: the cursor.
    "#": "7F7F7F7F7F",
}  # fmt: skip


def bulging(wide, high, middle, less):
    """How far out a tube's glass is: `middle`, in its middle, and `less` in its
    corners."""

    def out(px, py):
        return middle - less * ((px / (wide / 2)) ** 2 + (py / (high / 2)) ** 2) / 2

    return out


def tube_face(wide, high, out, mat, place, rot):
    across, up = 40, 30
    verts, faces = [], []
    for j in range(up + 1):
        for i in range(across + 1):
            px, py = (i / across - 0.5) * wide, (j / up - 0.5) * high
            verts.append((px, py, out(px, py)))
    for j in range(up):
        for i in range(across):
            a = j * (across + 1) + i
            faces.append((a, a + 1, a + across + 2, a + across + 1))
    add("tube face", smooth(_mesh("tube face", verts, faces), 60), mat, place, rot)


def lettering(name, lines, cell, start, out, mat, place, rot, each=0):
    """`lines`, as light on the glass: `cell`, how much room a letter takes up,
    and `start`, where the first one's corner is. With `each`, every letter has
    that many dots, however many show: the engine writes them one by one."""
    dot, step = (cell[0] * 0.148, cell[1] * 0.103), (cell[0] * 0.170, cell[1] * 0.115)
    verts, faces = [], []

    def square(px, py, w, h):
        n, high = len(verts), out(px, py) + 0.00010
        verts.extend(
            [
                (px - w, py - h, high),
                (px + w, py - h, high),
                (px + w, py + h, high),
                (px - w, py + h, high),
            ]
        )
        faces.append((n, n + 1, n + 2, n + 3))

    for row, line in enumerate(lines):
        for column, letter in enumerate(line):
            if letter == " " and not each:
                continue
            before = len(faces)
            left, top = start[0] + column * cell[0], start[1] - row * cell[1]
            code = DOTS.get(letter, "0" * 10)
            for i in range(5):
                bits = int(code[2 * i : 2 * i + 2], 16)
                for j in range(7):
                    if bits >> j & 1:
                        square(
                            left + (i + 0.5) * step[0],
                            top - (j + 0.5) * step[1],
                            dot[0] / 2,
                            dot[1] / 2,
                        )
            while len(faces) - before < each:
                # Too small for anybody to see.
                square(left, top, 1e-7, 1e-7)
    return add(name, _mesh(name, verts, faces), mat, place, rot)
