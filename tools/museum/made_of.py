"""What each thing is made of, by the name of its material: the engine draws from near what
its corners are too far apart to carry, a paint's chips or a card's fibres. The numbers are
those of `grain.glsl`.

    python3 tools/museum/made_of.py [FOLDER]    checks it, and says what is left out of a museum
"""

import json
import pathlib
import sys

from baths import RUSTY
from finishes import OF_WALNUT

PAINT, PAPER, CARTON, PLASTIC, METAL, RUBBER = 10, 11, 12, 13, 14, 15
CRUST, CRUMB, HAM, KRAFT, PINE, HIDE, CLOTH = 16, 17, 18, 19, 20, 21, 22
STONE, GLAZE, VARNISH, PLASTER, VINYL = 23, 24, 25, 26, 27
# That has no grain: whoever looks at it is seen in it. And pine again, in boards that lie.
MIRROR, BOARD = 28, 29
# Cotton that has been folded and washed many times, and that dust falls on; and wool, thick,
# with its hairs.
COTTON, WOOL = 30, 31
# And the enamel of a wall up to where a hand gets, that isn't sprayed on steel but laid with a
# brush over plaster.
ENAMELLED = 32
# The walnut of the plinths, that has its sheet too: only what a sheet can't have.
VENEER = 33
# And a plaster that is looked after, where the air is as clean and as dry as machines want it.
KEPT = 34
# And a bar of varnished wood that goes along x or along y, with its grain along it.
RAIL = 35
# What a machine that is at work is made of: painted in an oven, that neither chips nor rusts;
# and steel dipped in zinc, that sets in crystals.
COATED, ZINC = 36, 37

# By its whole name, that comes first.
EXACTLY = {
    "bread crust": CRUST,
    "bread crumb": CRUMB,
    "ham": HAM,
    "brown paper": KRAFT,
    "machine pine": PINE,
    "machine board": BOARD,
    "stand brass accent": METAL,
    "machine tread": PINE,
    "office wood": VARNISH,
    "tool grip": PINE,
    "machine leather": HIDE,
    "clock hide": HIDE,
    "chair hide": HIDE,
    # Turned and bent, and not laid in leaves.
    "chair wood": 0,
    "radio wood": 0,
    "banner cloth": CLOTH,
    "banner night": CLOTH,
    "dust sheet": COTTON,
    "balcony sheet": COTTON,
    "covered wood": VARNISH,
    "dressed oak": VARNISH,
    "dressed slate": STONE,
    "dressed china": GLAZE,
    "dressed iron": PAINT,
    "dressed pipe": PAINT,
    "jacket navy": WOOL,
    "jacket elbow": HIDE,
    "relay cloth": CLOTH,
    "relay cloth 2": CLOTH,
    "disc cloth": CLOTH,
    "drum cloth": CLOTH,
    "lanyard": CLOTH,
    "machine cable": CLOTH,
    "machine red cable": CLOTH,
    "machine pale cable": CLOTH,
    "fire flex": CLOTH,
    # The rooms that go apart. The hall, and what its shop sells.
    "hall black marble": STONE,
    "hall cream marble": STONE,
    "hall walnut": VARNISH,
    "hall burr": VARNISH,
    "hall pale wood": PINE,
    "hall shop back": VENEER,
    "hall plaster": PLASTER,
    "hall felt": CLOTH,
    "hall mat": CLOTH,
    "hall coat": CLOTH,
    "hall rope": CLOTH,
    "hall umbrella": CLOTH,
    "hall gilt": METAL,
    "hall shutter": METAL,
    "hall ivory": PLASTIC,
    # The way in of the great museum, and the office of its guard.
    "front enamel": COATED,
    "front steel": PAINT,
    "front green": PAINT,
    "front rubber": RUBBER,
    "front leather": HIDE,
    "front felt": CLOTH,
    "front lime": PLASTER,
    "front paint": ENAMELLED,
    "front skirting": VARNISH,
    **{f"front board {n}": BOARD for n in range(3)},
    "front blind": COATED,
    "front manila": CARTON,
    "front raincoat": CLOTH,
    # The room in Helsinki.
    "hki birch": PINE,
    "hki steel": METAL,
    "hki copper": METAL,
    "hki rubber": RUBBER,
    "hki wire": RUBBER,
    "hki sheet": COATED,
    "hki enamel": COATED,
    "hki white": COATED,
    "hki plastic": PLASTIC,
    "hki drive": PLASTIC,
    "hki key": PLASTIC,
    "hki red": PLASTIC,
    "hki disk": PLASTIC,
    "hki paper": PAPER,
    "hki china": GLAZE,
    # The courtyard of the great museum.
    "yard marble": STONE,
    "yard grey marble": STONE,
    "yard black marble": STONE,
    "yard plaster": PLASTER,
    "yard cream tile": GLAZE,
    "yard green tile": GLAZE,
    "yard blue tile": GLAZE,
    "yard iron": PAINT,
    "yard brass": METAL,
    "yard wood": RAIL,
    "yard walnut": VARNISH,
    "yard cream paint": PAINT,
    "yard zinc": ZINC,
    "yard wet marble": 0,
    "yard yellow": PLASTIC,
    # The lavatories.
    "bath tile": GLAZE,
    "bath other tile": GLAZE,
    "bath green tile": GLAZE,
    "bath floor tile": GLAZE,
    "bath dark tile": GLAZE,
    "bath porcelain": GLAZE,
    **{f"bath rust {n}": GLAZE for n in range(RUSTY)},
    "bath cistern": GLAZE,
    "bath tray": GLAZE,
    "bath enamel": GLAZE,
    "bath mirror": MIRROR,
    "bath marble": STONE,
    "bath plaster": PLASTER,
    "bath mortar": PLASTER,
    "bath wood": VARNISH,
    "bath stall": PAINT,
    "bath pipe": PAINT,
    "bath towel": CLOTH,
    "bath mop": CLOTH,
    # The servers'.
    "server frame": COATED,
    "server panel": COATED,
    "server door": COATED,
    "server plate": COATED,
    "server silver": COATED,
    "server slate": COATED,
    # The one that is open (`open_server.py`).
    "server zinc": ZINC,
    "server aluminium": METAL,
    "server shroud": COATED,
    # Out of a mould, but what lies flat in a machine that blows air has dust, as its steel does.
    "server black resin": COATED,
    "server white resin": PLASTIC,
    "server blue touch": PLASTIC,
    "server ribbon": COATED,
    "server grip": RUBBER,
    "server sleeve": CLOTH,
    "server label": PAPER,
    "server blue tab": PLASTIC,
    "server orange tab": PLASTIC,
    "server yellow tab": PLASTIC,
    "server foot": RUBBER,
    "server caddy": PLASTIC,
    "server lever": PLASTIC,
    "server key": PLASTIC,
    "server blade": PLASTIC,
    "server rail": METAL,
    "server handle": METAL,
    "server badge": METAL,
    "server tray": METAL,
    # Drawn through a die, and not brushed: with lines along it, it would be wood.
    "server copper": 0,
    "server floor": VINYL,
    "server wall": KEPT,
    "server blue cord": RUBBER,
    "server grey cord": RUBBER,
    "server yellow cord": RUBBER,
    "server red cord": RUBBER,
    "server blue pipe": PAINT,
    "server red pipe": PAINT,
    # The service stairs.
    "stairs plaster": PLASTER,
    "stairs concrete": PLASTER,
    "stairs door": PAINT,
    "stairs red": PAINT,
    "stairs carton": CARTON,
    "stairs wood": PINE,
    "stairs hose": CLOTH,
    # The stairs of the courtyard and what is under the sheets of its balcony.
    "stair iron": PAINT,
    "stair rail": VARNISH,
    "balcony iron": PAINT,
    "balcony rail": RAIL,
    "cover sheet": COTTON,
    "cover velvet": CLOTH,
    "cover linen": CLOTH,
    "cover lining": CLOTH,
    "cover walnut": VARNISH,
    "cover plank": VENEER,
    "cover leather": HIDE,
    "cover porcelain": GLAZE,
    "cover grey": PAINT,
    "cover cream": PAINT,
    "cover blue": PAINT,
    "cover yellow": PAINT,
    "cover panel": PAINT,
    "cover dark": PLASTIC,
    "cover red": PLASTIC,
    "office china": GLAZE,
    "work china": GLAZE,
    "fountain porcelain": GLAZE,
    "machine carton": CARTON,
    "office carton": CARTON,
    "grey card": CARTON,
    "file box": CARTON,
    # Enamel on sheet steel or on iron, sprayed or with a brush.
    "machine black": PAINT,
    "machine deck": PAINT,
    "machine lino": RUBBER,
    "office grey": PAINT,
    "office green": PAINT,
    "office ivory": PAINT,
    "office black": PAINT,
    "office scope": PAINT,
    "tape cream": PAINT,
    "tape green": PAINT,
    "tape dark": PAINT,
    "grey metal": PAINT,
    "grey thing": PAINT,
    "dark grey": PAINT,
    "lamp enamel": PAINT,
    "fire enamel": PAINT,
    "fire dark": PAINT,
    "kitchen enamel": PAINT,
    "reader enamel": PAINT,
    "disc enamel": PAINT,
    "sign enamel": PAINT,
    "extinguisher red": PAINT,
    "red tin": PAINT,
    "iron": PAINT,
    "cast iron": PAINT,
    "conduit": PAINT,
    "frame": PAINT,
    "drum frame": PAINT,
    "modem paint": PAINT,
    "suitcase panel": PAINT,
    "suitcase key panel": PAINT,
    "computer paint": PAINT,
    "lamp paint": PAINT,
    "lamp white": PAINT,
    "rail": PAINT,
    "sign board": PAINT,
    "machine inside": PAINT,
    "machine plate": PAINT,
    # Out of an oven, and new: a chip on it would take a letter with it.
    "card enamel": COATED,
    "kitchen stripe": CLOTH,
    # What there is round the relay, the transistor and the paper tape.
    "relay drawing paper": PAPER,
    "relay cell paper": PAPER,
    "relay tray": CARTON,
    "transistor drawing paper": PAPER,
    "transistor card": CARTON,
    "reader card": CARTON,
    "reader label": PAPER,
    # And round the wooden mouse, that isn't as polished as it is.
    "mouse drawing paper": PAPER,
    "mouse dial": PAPER,
    "mouse tag": CARTON,
    "mouse tin": METAL,
    "card iron": PAINT,
    "banner pole": PAINT,
    "clock black": PAINT,
    "clock white": PAINT,
    "flask paint": PAINT,
    "server dark": PAINT,
    "server back": PAINT,
    "stairs iron": PAINT,
    "stairs dark": PAINT,
    "street iron": PAINT,
    # What goes along the foot of the walls and round the doors, and what is over one's head.
    "door": VARNISH,
    "walnut": VENEER,
    "rubber": RUBBER,
    "loose tile": VINYL,
    "ceiling": PLASTER,
    "server ceiling": KEPT,
    "bench wood": VARNISH,
    "kitchen wood": VARNISH,
    # Its boards lie, but for its corners.
    "crate wood": BOARD,
    "museum rope": CLOTH,
    "brass": METAL,
    "rope post": METAL,
    "steel": METAL,
    "banner gold": METAL,
    "machine silver": METAL,
    "stairs nose": METAL,
    "plant rim": PLASTIC,
    "pot clay": GLAZE,
    "office disc": PLASTIC,
    "tape slot": PLASTIC,
    "kitchen red": PLASTIC,
    "radio dark": PLASTIC,
    "desk dark": PLASTIC,
    "suitcase hide": HIDE,
    "suitcase leather": HIDE,
    "street green": PLASTER,
    "street rose": PLASTER,
    "street ochre": PLASTER,
    "street white": PLASTER,
    "street grey": PLASTER,
    # The walls and the floor of the courtyard: over the sheet their finish repeats, what is
    # in one place and no other. And the enamel under them, that has enough with its own.
    "guard plaster": PLASTER,
    "valves plaster": PLASTER,
    "tapes plaster": PLASTER,
    "courtyard plaster": PLASTER,
    "other plaster": PLASTER,
    "marble": STONE,
    "black marble": STONE,
    "sill": STONE,
    "green enamel": ENAMELLED,
    "blue enamel": ENAMELLED,
    "stairs paint": ENAMELLED,
    # What there is on them: see `corners.py`.
    "small disc": PLASTIC,
    "grey small disc": PLASTIC,
    "ladder pine": PINE,
    "clipping paper": PAPER,
    "poster back": PAPER,
    "cloth drill": CLOTH,
    "umbrella cloth": CLOTH,
    "cap cloth": CLOTH,
    # Out of a mould.
    "office bakelite": PLASTIC,
    "office key": PLASTIC,
    "office pale": PLASTIC,
    "office red": PLASTIC,
    "office blue": PLASTIC,
    "office yellow": PLASTIC,
    "machine red": PLASTIC,
    "kitchen black": PLASTIC,
    "telephone red": PLASTIC,
    "flask stopper": PLASTIC,
    "fan plastic": PLASTIC,
    "radio knob": PLASTIC,
    "radio ivory": PLASTIC,
    "computer shell": PLASTIC,
    "computer grey key": PLASTIC,
    "computer key": PLASTIC,
    "eighties cabinet": PLASTIC,
    "tape red": PLASTIC,
    # Printed or written on.
    "office paper": PAPER,
    "office card": PAPER,
    "tape card": PAPER,
    "machine card": PAPER,
    "kitchen paper": PAPER,
    "booklet": PAPER,
    "yellow note": PAPER,
    "blueprint": PAPER,
    "computer note": PAPER,
    "card label": PAPER,
    "floppy label": PAPER,
    "relay label": PAPER,
    "written side": PAPER,
    "extinguisher tag": PAPER,
}
# And by how it ends, in this order.
ENDING = (
    (" bakelite", PLASTIC),
    (" shell", PLASTIC),
    (" plastic", PLASTIC),
    (" enamel", PAINT),
    (" rubber", RUBBER),
    (" cable", RUBBER),
    (" chrome", METAL),
    (" aluminium", METAL),
    (" steel", METAL),
    (" brass", METAL),
    (" bronze", METAL),
    (" zinc", METAL),
    (" flange", METAL),
    (" carton", CARTON),
    (" paper", PAPER),
    (" glaze", GLAZE),
    (" cloth", CLOTH),
)
# What has finer things painted on it already, or is as polished as a mirror; and what is so
# small that nobody would see any of it.
AS_IT_IS = (
    "tin ",
    "penguin ",
    "polished ",
    "chip ",
    "stick ",
    "card ",
    "mouse ",
    "cd ",
    "news",
    "board ",
)


def made_of(name):
    """The number of what that is made of, or nought."""
    if name in EXACTLY:
        return EXACTLY[name]
    if name in OF_WALNUT:
        return VENEER
    if name.startswith(AS_IT_IS):
        return 0
    return next((what for end, what in ENDING if name.endswith(end)), 0)


def check(folder=None):
    assert made_of("bread crust") == CRUST and made_of("ham") == HAM
    assert made_of("street chrome") == METAL and made_of("relay steel") == METAL
    # Its own paint has its chips already, and what has no name here is left as it was.
    assert made_of("tin navy") == made_of("the S") == made_of("office ink") == 0
    assert made_of("chip wood") == VENEER and made_of("office wood") == VARNISH
    assert all(what == 0 or 10 <= what <= ZINC for what in EXACTLY.values())
    if folder:
        told = json.loads((pathlib.Path(folder) / "museum.json").read_text())
        names = sorted({shape["name"] for shape in told["shapes"]})
        left = [name for name in names if not made_of(name)]
        print(f"{len(names) - len(left)} of {len(names)}; as they were: {', '.join(left)}")
        gone = sorted(set(EXACTLY) - set(names))
        print(f"not in it: {', '.join(gone)}")
    print("every material has its own")


if __name__ == "__main__":
    check(*sys.argv[1:2])
