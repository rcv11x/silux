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
from shapes import box, lathe, material, rod, text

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
        "telephone relays, and it was the first working programmable computer.",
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
        "A portable like a suitcase",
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
        "batteries and no cables. It held 8 MB: fewer than six floppy disks.",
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
    1: (
        "La radio de la mesa",
        "The radio on the desk",
        "c. 1955",
        "El 16 de abril de 1975, Steve Dompier hizo que su ordenador tocara una canción de los "
        "Beatles. Puso una radio al lado: la música eran las interferencias.",
        "On April 16, 1975, Steve Dompier made his computer play a Beatles song. He put a radio "
        "next to it: the music was the interference.",
    ),
    3: (
        "La máquina grande",
        "The great machine",
        "c. 1950",
        "El ENIAC se presentó en febrero de 1946, con casi 18 000 válvulas. Se fundía una cada "
        "uno o dos días, y el equipo aprendió a encontrarla y cambiarla en quince minutos.",
        "ENIAC was unveiled in February 1946, with almost 18,000 vacuum tubes. One failed every "
        "day or two, and the team learned to find and replace it in fifteen minutes.",
    ),
    4: (
        "Osciloscopio",
        "Oscilloscope",
        "c. 1958",
        "El 18 de octubre de 1958, los visitantes de un laboratorio de Nueva York hicieron cola "
        "para jugar al tenis en un osciloscopio. Lo había montado un físico, William "
        "Higinbotham, para el día de visitas.",
        "On October 18, 1958, visitors to a New York laboratory waited in line to play tennis on "
        "an oscilloscope. A physicist, William Higinbotham, had set it up for visitors' day.",
    ),
    5: (
        "Memoria de núcleos",
        "Core memory",
        "c. 1955",
        "Cada anillo guarda un solo dato: un uno o un cero. Los cosían a mano, con microscopio, "
        "casi siempre mujeres. El Whirlwind, del MIT, la estrenó en agosto de 1953.",
        "Each ring holds a single bit: a one or a zero. They were threaded by hand, under a "
        "microscope, mostly by women. MIT's Whirlwind was the first to use it, in August 1953.",
    ),
    6: (
        "Teléfono de pared",
        "Wall telephone",
        "c. 1950",
        "Almon Strowger, que llevaba una funeraria, inventó la central automática. Se cuenta que "
        "las operadoras desviaban las llamadas de sus clientes. La primera se instaló en 1892.",
        "Almon Strowger, an undertaker, invented the automatic telephone exchange. The story goes "
        "that operators kept misdirecting his customers' calls. The first one was installed in "
        "1892.",
    ),
    8: (
        "Armarios de cintas",
        "Tape drives",
        "c. 1960",
        "La cinta tenía que arrancar y parar de golpe sin romperse. IBM lo logró con una "
        "aspiradora: tiraba de ella y dejaba siempre un bucle suelto, de reserva. En la primera "
        "prueba, la membrana que retenía el vacío fueron unas braguitas de bebé.",
        "Tape had to start and stop in an instant without breaking. IBM managed it with a vacuum "
        "cleaner, which pulled on the tape and always kept a loose loop in reserve. In the first "
        "trial, the membrane that held the vacuum was a pair of baby pants.",
    ),
    9: (
        "Perforadora de tarjetas",
        "Card punch",
        "c. 1955",
        "Para el censo de 1890, Estados Unidos puso a competir tres métodos. Con las tarjetas "
        "perforadas de Herman Hollerith, los datos se prepararon en cinco horas y media. Los "
        "otros dos pasaron de cuarenta.",
        "For the 1890 census, the United States held a contest between three methods. With Herman "
        "Hollerith's punched cards, the data was ready to count in five and a half hours. The "
        "other two took over forty.",
    ),
    11: (
        "Consola",
        "Console",
        "c. 1965",
        "El 9 de septiembre de 1947, en el ordenador Mark II de Harvard apareció una polilla "
        "atrapada en un relé. La pegaron en el cuaderno y anotaron: «Primer caso real de un "
        "bug». En inglés, «bug» es «bicho».",
        "On September 9, 1947, a moth was found caught in a relay of Harvard's Mark II computer. "
        "The team taped it into the logbook and wrote: “First actual case of bug being found.”",
    ),
    12: (
        "Teletipo",
        "Teletype",
        "c. 1970",
        "A principios de los setenta, Ray Tomlinson llevó el correo de un solo ordenador a toda "
        "la red. Para separar a la persona de su ordenador, eligió la arroba.",
        "In the early 1970s, Ray Tomlinson took email from a single computer to the whole "
        "network. To separate the person from their computer, he chose the @ sign.",
    ),
    13: (
        "Discos apilados",
        "Disk pack",
        "c. 1965",
        "En octubre de 1962, IBM anunció un disco que se cambiaba con la mano: seis platos y un "
        "asa. Pesaba unos cuatro kilos y medio, y cabían dos millones de letras.",
        "In October 1962, IBM announced a disk you could change by hand: six platters and a "
        "handle. It weighed about ten pounds and held two million characters.",
    ),
    16: (
        "Ordenador de los 80",
        "Home computer",
        "c. 1983",
        "El Commodore 64 salió en 1982, por 595 dólares y con 64 KB de memoria. Se vendió en "
        "muchas tiendas que nunca habían tenido un ordenador.",
        "The Commodore 64 came out in 1982, for $595 and with 64 KB of memory. It was sold in "
        "many stores that had never carried a computer.",
    ),
}
# Those of what stands in no case: where each is, on a post, and which way it
# faces, in degrees: nought, down the plan, and ninety, to its right. None nearer
# than a metre to the guard's way.
POSTS = {
    1: ((3.05, 4.02), 180),
    3: ((1.95, 19.95), 78),
    4: ((9.35, 17.60), -72),
    5: ((1.85, 23.45), 84),
    8: ((15.00, 36.04), 0),
    9: ((2.35, 32.85), 66),
    11: ((13.85, 29.40), 164),
    12: ((21.28, 29.22), -100),
    13: ((25.22, 35.72), -40),
    16: ((25.72, 29.32), -100),
}
# And on a wall, how high its middle is.
WALL_CARD, UP = {6: ((9.866, 24.22), -90)}, 1.52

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
        "post": material("card iron", (0.022, 0.021, 0.020), 0.42, 0.5),
    }


def stand(mats, number, where, facing):
    """The card of a case, sloping before it for whoever stands there to read.
    `facing`, which way the case looks, in radians."""
    turn = Matrix.Rotation(facing, 3, "Z")
    front = Vector(at(*where, 0.805)) + turn @ Vector((0, -(CASE[1] / 2 + 0.085), 0))
    _card(mats, number, front, turn @ Matrix.Rotation(LEAN, 3, "X"))
    for side in (-1, 1):
        # Two arms hold it to the cabinet.
        arm = front + turn @ Vector((side * 0.17, 0.050, -0.030))
        made = rod("card arm", 0.0065, 0.100, arm, mats["edge"], "Y", 0.001, 20)
        made.rotation_euler = (turn @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()


def others(mats):
    """The cards of what stands in no case."""
    for number, (where, facing) in POSTS.items():
        turn = Matrix.Rotation(math.radians(facing), 3, "Z")
        foot, top = Vector(at(*where, 0.0)), 0.925
        _card(mats, number, foot + Vector((0, 0, top)), turn @ Matrix.Rotation(LEAN, 3, "X"))
        base = [(0.140, 0.0), (0.140, 0.006), (0.132, 0.010), (0.030, 0.014), (0.022, 0.022), (0.0, 0.022)]  # fmt: skip
        lathe("card foot", base, mats["post"], foot, steps=72)
        rod("card post", 0.0125, top - 0.024, foot + Vector((0, 0, top / 2)), mats["post"], "Z", 0.001, 28)  # fmt: skip
        collar = [(0.0125, 0), (0.0190, 0.002), (0.0190, 0.020), (0.0125, 0.024)]
        lathe("card collar", collar, mats["edge"], foot + Vector((0, 0, top - 0.050)), steps=40)
    for number, (where, facing) in WALL_CARD.items():
        turn = Matrix.Rotation(math.radians(facing), 3, "Z")
        _card(mats, number, Vector(at(*where, UP)), turn @ Matrix.Rotation(math.pi / 2, 3, "X"))


def letters(size):
    """How many letters of that size a column takes across."""
    return int(LETTERS * SIZE / size)


def fitting(*bodies):
    """As big as there is room for, and the same in both languages."""
    size = 0.0172
    while size > SIZE:
        if max(len(textwrap.wrap(body, letters(size))) for body in bodies) * 1.18 * size <= 0.104:
            break
        size -= 0.0002
    return size


def _card(mats, number, front, slope):
    """The card itself: `front`, its middle, and `slope`, how it lies."""
    es, en, date, spanish, english = CARDS[number]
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
    ink, size = [], fitting(spanish, english)
    for left, name, body in ((-WIDE / 2 + 0.018, es, spanish), (0.014, en, english)):
        top = DEEP / 2 - 0.0215
        ink.append(
            text("card line", name, SIZE * 1.40, mats["print"], on(left, top, 0.0003), rot, 0.0003)
        )
        lines = "\n".join(textwrap.wrap(body, letters(size)))
        # As thick as it takes for it to be black from a step away, and not grey.
        ink.append(
            text(
                "card line", lines, size, mats["print"], on(left, top - 0.0225, 0.0003), rot, 0.0002
            )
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
