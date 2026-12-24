"""What the card of each display case says, in Spanish and in English at once,
never in the one Silux is set to: the picture has to be the same for everybody.

The objects are made up; the history isn't. Every fact comes from a museum, the
company that was there or a university, and where two of them don't agree, the
figure isn't given.
"""

import math
import textwrap

from mathutils import Matrix, Vector
from plan import CASE, at
from shapes import box, material, rod, text

# number: its name in Spanish and in English, its date, and the two texts.
CARDS = {
    20: (
        "Calculadora de manivela",
        "Crank calculator",
        "c. 1890",
        "Thomas de Colmar patentó el aritmómetro en Francia en 1820. Fue la primera calculadora "
        "que se fabricó para venderla a cualquiera, y seguía haciéndose en el siglo XX.",
        "Thomas de Colmar patented the arithmometer in France in 1820. It was the first "
        "calculator made for general sale, and it was still in production in the 20th century.",
    ),
    21: (
        "Relé gigante",
        "Giant relay",
        "c. 1941",
        "El 12 de mayo de 1941, Konrad Zuse enseñó el Z3 a un pequeño grupo en Berlín. Calculaba "
        "con relés de teléfono, y fue el primer ordenador programable que funcionó.",
        "On May 12, 1941, Konrad Zuse showed the Z3 to a small group in Berlin. It worked with "
        "telephone relays, and it was the first programmable computer that ran.",
    ),
    22: (
        "Cinta de papel",
        "Paper tape",
        "c. 1944",
        "Colossus empezó a trabajar en Bletchley Park en febrero de 1944. Leía cinta perforada a "
        "5000 caracteres por segundo, para descifrar mensajes alemanes. Fue secreto hasta los "
        "años setenta.",
        "Colossus went to work at Bletchley Park in February 1944. It read punched tape at 5,000 "
        "characters per second to break German messages. It stayed secret until the 1970s.",
    ),
    23: (
        "Tambor magnético",
        "Magnetic drum",
        "c. 1955",
        "El IBM 650 guardaba el programa y los números en un tambor que daba 12 500 vueltas por "
        "minuto. Fue el primer ordenador fabricado en serie; el primero se entregó en diciembre "
        "de 1954.",
        "The IBM 650 kept its program and its numbers on a drum that spun at 12,500 rpm. It was "
        "the first mass-produced computer; the first one was delivered in December 1954.",
    ),
    24: (
        "Transistor",
        "Transistor",
        "c. 1948",
        "El 16 de diciembre de 1947, en los laboratorios Bell, dos puntas de oro sobre una pieza "
        "de germanio amplificaron una señal. Hacía el trabajo de una válvula, sin filamento que "
        "calentar.",
        "On December 16, 1947, at Bell Labs, two gold contacts on a slab of germanium amplified a "
        "signal. It did the job of a vacuum tube, with no filament to heat.",
    ),
    25: (
        "Disco enorme abierto",
        "Giant disk, open",
        "c. 1957",
        "El primer disco duro que se vendió salió en junio de 1956. Tenía cincuenta platos de "
        "61 cm, y en todos juntos cabían 3,75 MB: más o menos, una foto de móvil.",
        "The first hard disk drive ever sold shipped in June 1956. It had fifty 24-inch disks, "
        "and all of them together held 3.75 MB: about one phone photo.",
    ),
    26: (
        "Ratón de madera",
        "Wooden mouse",
        "c. 1965",
        "Bill English construyó el primer ratón en 1964, para Doug Engelbart: un taco de madera "
        "con dos ruedas y sitio para un solo botón.",
        "Bill English built the first mouse in 1964, for Doug Engelbart: a block of wood with two "
        "wheels and room for only one button.",
    ),
    27: (
        "Primer microprocesador",
        "First microprocessor",
        "c. 1972",
        "En 1971, Intel metió en una sola pastilla los 2300 transistores del 4004. Nació de un "
        "encargo para una calculadora japonesa.",
        "In 1971 Intel fit the 2,300 transistors of the 4004 on a single chip. It began as an "
        "order for a Japanese calculator.",
    ),
    28: (
        "Disquetes",
        "Floppy disks",
        "1971 – 1995",
        "El primer disquete, de 1971, medía 20 cm y guardaba lo que 3000 tarjetas perforadas. El "
        "último que usó todo el mundo cabía en un bolsillo, y en él cabían 1,44 MB.",
        "The first floppy disk, from 1971, was 8 inches wide and held as much as 3,000 punched "
        "cards. The last one everybody used fit in a pocket and held 1.44 MB.",
    ),
    29: (
        "Un portátil como una maleta",
        "A laptop like a suitcase",
        "c. 1982",
        "El Osborne 1, de 1981, se cerraba como una maleta. Tenía una pantalla de 5 pulgadas y "
        "dos disqueteras, y había que enchufarlo: no llevaba batería.",
        "The Osborne 1, from 1981, closed up like a suitcase. It had a 5-inch screen and two disk "
        "drives, and it had to be plugged in: there was no battery.",
    ),
    30: (
        "Disco compacto",
        "Compact disc",
        "c. 1985",
        "Philips y Sony crearon el CD para la música, y salió a la venta en Japón en 1982. Dos "
        "años después ya había un lector para ordenadores.",
        "Philips and Sony created the CD for music, and it went on sale in Japan in 1982. Two "
        "years later there was already a drive for computers.",
    ),
    31: (
        "Módem",
        "Modem",
        "c. 1975",
        "Convertía los datos en pitidos para mandarlos por teléfono. El Bell 103 llegaba a 300 "
        "bits por segundo: a ese paso, un mega tarda más de siete horas.",
        "It turned data into sounds to send them over the telephone. The Bell 103 reached 300 "
        "bits per second: at that pace, one megabyte takes over seven hours.",
    ),
    32: (
        "Gráfica vieja",
        "Old graphics card",
        "c. 1997",
        "La Voodoo, de 1996, solo sabía dibujar en 3D. Para el escritorio hacía falta otra "
        "tarjeta, y un cable que pasaba la imagen de una a otra.",
        "The Voodoo, from 1996, could only draw in 3D. The desktop needed a second card, and a "
        "cable that passed the picture from one to the other.",
    ),
    33: (
        "Memoria USB",
        "USB memory stick",
        "c. 2001",
        "En el año 2000, una empresa de Singapur presentó una memoria del tamaño de un paquete de "
        "chicles, sin pilas ni cables. Cabían 8 MB: menos de seis disquetes.",
        "In 2000 a company from Singapore showed a memory the size of a pack of gum, with no "
        "batteries and no cables. It held 8 MB: less than six floppy disks.",
    ),
    34: (
        "El primer mensaje de Linux",
        "The first message of Linux",
        "1991",
        "El 25 de agosto de 1991, desde la Universidad de Helsinki, Linus Torvalds escribió: "
        "«Estoy haciendo un sistema operativo […] (solo es una afición, no será nada grande y "
        "profesional como gnu)». En 2026 lo usaban los 500 ordenadores más rápidos del mundo.",
        "On August 25, 1991, from the University of Helsinki, Linus Torvalds wrote: “I'm doing a "
        "[…] operating system (just a hobby, won't be big and professional like gnu)”. In 2026 it "
        "ran on all 500 of the world's fastest computers.",
    ),
    35: (
        "Oblea",
        "Wafer",
        "c. 2020",
        "Los procesadores nacen en discos de silicio como este: 30 cm de ancho y menos de un "
        "milímetro de grueso. Se hacen muchos a la vez, y luego se cortan.",
        "Processors are born on disks of silicon like this one: 12 inches wide and less than a "
        "millimeter thick. Many are made at once, and then cut apart.",
    ),
}

# The desk each card lies on, in front of its case: how wide and how deep.
WIDE, DEEP, LEAN = 0.560, 0.176, math.radians(36)
SIZE, LETTERS = 0.0124, 41


def materials():
    return {
        # Matt: whoever reads has the torch in their hand, and its shine would
        # wipe the letters out right where it points.
        "enamel": material("card enamel", (0.560, 0.520, 0.430), 0.85),
        "print": material("card print", (0.016, 0.014, 0.013), 0.95),
        "accent": material("card accent", (0.300, 0.040, 0.026), 0.55),
        "edge": material("card edge", (0.420, 0.300, 0.140), 0.34, 0.8),
    }


def stand(mats, number, where, facing):
    """The card of a case, sloping before it for whoever stands there to read.
    `facing`, which way the case looks, in radians."""
    es, en, date, spanish, english = CARDS[number]
    turn = Matrix.Rotation(facing, 3, "Z")
    slope = turn @ Matrix.Rotation(LEAN, 3, "X")
    front = Vector(at(*where, 0.805)) + turn @ Vector((0, -(CASE[1] / 2 + 0.085), 0))
    rot = slope.to_euler()

    def on(px, py, out=0.0):
        return front + slope @ Vector((px, py, out))

    box(
        "card edge",
        (WIDE + 0.012, DEEP + 0.012, 0.010),
        on(0, 0, -0.0104),
        mats["edge"],
        0.003,
        rot,
    )
    box("card", (WIDE, DEEP, 0.0012), on(0, 0, -0.0010), mats["enamel"], 0.0004, rot)
    for side in (-1, 1):
        # Two arms hold it to the cabinet.
        arm = front + turn @ Vector((side * 0.17, 0.050, -0.030))
        made = rod("card arm", 0.0065, 0.100, arm, mats["edge"], "Y", 0.001, 20)
        made.rotation_euler = (turn @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
    ink = []
    for left, name, body in ((-WIDE / 2 + 0.018, es, spanish), (0.014, en, english)):
        top = DEEP / 2 - 0.0215
        ink.append(
            text("card line", name, SIZE * 1.40, mats["print"], on(left, top, 0.0003), rot, 0.0002)
        )
        lines = "\n".join(textwrap.wrap(body, LETTERS))
        ink.append(
            text("card line", lines, SIZE, mats["print"], on(left, top - 0.0215, 0.0003), rot)
        )
    ink.append(
        text(
            "card line",
            date,
            SIZE * 1.1,
            mats["accent"],
            on(-WIDE / 2 + 0.018, -DEEP / 2 + 0.013, 0.0003),
            rot,
            0.0001,
        )
    )
    ink.append(
        text(
            "card line",
            f"Nº {number:04d}",
            SIZE * 1.1,
            mats["accent"],
            on(WIDE / 2 - 0.074, -DEEP / 2 + 0.013, 0.0003),
            rot,
            0.0001,
        )
    )
    for each in ink:
        # Read from a metre away: fewer sides to each curve will do.
        each.data.resolution_u, each.data.extrude = 3, 0.0
        each.data.align_x, each.data.align_y = "LEFT", "TOP_BASELINE"
        each.data.space_line = 1.18
