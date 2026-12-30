"""What the museum is finished with: its floors, its walls, its ceilings and its
wood. Only numbers, no Blender: `building.py` puts them on, `sheets_to_engine.py`
makes the sheets they repeat and `pack_museum.py` tells the engine.
"""

import pathlib
from typing import NamedTuple


class Finish(NamedTuple):
    # Which of `SHEETS` it repeats, and how many metres one of them takes up.
    sheet: str
    metres: float
    # The middle of its colour, linear. The sheet only says how it changes.
    colour: tuple
    rough: float
    # How deep its bumps are, and how dirty it gets: 0, not at all.
    bump: float = 1.0
    dirt: float = 0.5
    # Its grain goes up and not along, on what stands.
    upright: bool = False


# A scan, by its name in `materials.json`, or one of the ones made there.
SHEETS = (
    "painted_plaster_wall",
    "concrete_wall_008",
    "herringbone_parquet",
    "terrazzo",
    "black_walnut_veneer_02",
    "slabs",
    "computer floor",
    "acoustic tiles",
    # And one that isn't a finish: the processor the wafer repeats, its own
    # colours and how far apart its lines are.
    "wafer",
    # Nor is this: what hands, a cloth and the dust leave on every piece.
    "handled",
    "linen",
    # And the moon as it is in the sky. `sky.frag` counts on it being here, and
    # the engine has no room for more.
    "moon",
)
# What the boards of the cases are covered with, and what else has the same
# cloth. Each has its own colour.
LINEN = Finish("linen", 0.27, (1.0, 1.0, 1.0), 0.95, 0.8, 0.0)
# And their stands, whose grain is finer than their corners are apart. As rough
# as the varnish and not as the wood under it, which is what Blender tells.
WALNUT = Finish("black_walnut_veneer_02", 1.0, (1.0, 1.0, 1.0), 0.24, 0.3, 0.0)
OF_WALNUT = tuple(
    f"{piece} wood"
    for piece in (
        "calculator",
        "calculator dark",
        "chair",
        "chip",
        "desk",
        "floppy",
        "modem",
        "radio",
        "relay",
        "transistor",
        "wafer",
    )
)
OF_LINEN = (
    *(f"board {n}" for n in range(20, 40)),
    "floppy cloth",
    "velvet",
    "chip velvet",
    "radio cloth",
)

FINISHES = {
    # What is of plain wood: the benches, a crate and the guards' cupboard.
    "bench wood": Finish("black_walnut_veneer_02", 0.8, (0.150, 0.082, 0.040), 0.42, 0.5, 0.5),
    "crate wood": Finish("black_walnut_veneer_02", 0.7, (0.330, 0.215, 0.110), 0.75, 1.0, 0.6),
    "kitchen wood": Finish("black_walnut_veneer_02", 0.9, (0.165, 0.085, 0.040), 0.42, 0.4, 0.4),
    # The walls, over the paint and under the moulding.
    "guard plaster": Finish("painted_plaster_wall", 2.0, (0.42, 0.36, 0.27), 0.80),
    "valves plaster": Finish("painted_plaster_wall", 2.0, (0.38, 0.35, 0.30), 0.80),
    "tapes plaster": Finish("painted_plaster_wall", 2.0, (0.40, 0.41, 0.40), 0.78),
    "courtyard plaster": Finish("painted_plaster_wall", 2.0, (0.44, 0.42, 0.38), 0.80),
    "other plaster": Finish("painted_plaster_wall", 2.0, (0.30, 0.29, 0.27), 0.85),
    # Enamel up to where a hand or a trolley gets, as in any old public building.
    "green enamel": Finish("painted_plaster_wall", 2.0, (0.034, 0.066, 0.053), 0.40, 0.55, 0.8),
    "blue enamel": Finish("painted_plaster_wall", 2.0, (0.080, 0.112, 0.128), 0.42, 0.55, 0.8),
    "ceiling": Finish("painted_plaster_wall", 2.9, (0.50, 0.49, 0.46), 0.90, 0.7, 0.2),
    "acoustic ceiling": Finish("acoustic tiles", 2.4, (0.52, 0.52, 0.49), 0.90, 1.0, 0.2),
    "concrete": Finish("concrete_wall_008", 2.71, (0.27, 0.26, 0.24), 0.75),
    # The floors.
    "parquet": Finish("herringbone_parquet", 3.4, (0.120, 0.062, 0.030), 0.36, 0.8, 0.7),
    "terrazzo": Finish("terrazzo", 2.0, (0.175, 0.158, 0.132), 0.24, 1.0, 0.6),
    "computer floor": Finish("computer floor", 2.4, (0.230, 0.232, 0.215), 0.30, 1.0, 0.8),
    "marble": Finish("slabs", 2.4, (0.36, 0.34, 0.31), 0.17, 0.6, 0.6),
    # What goes along the walls and round the doors.
    "black marble": Finish("slabs", 1.7, (0.030, 0.028, 0.027), 0.38, 0.4, 0.8),
    "sill": Finish("slabs", 2.4, (0.30, 0.29, 0.27), 0.46, 0.6, 0.6),
    "walnut": Finish("black_walnut_veneer_02", 1.0, (0.068, 0.034, 0.018), 0.38, 0.7, 0.5),
    "door": Finish("black_walnut_veneer_02", 1.0, (0.068, 0.034, 0.018), 0.36, 0.7, 0.5, True),
    # What is still a box: enamel over sheet steel, as old as the walls.
    "grey thing": Finish("painted_plaster_wall", 1.1, (0.072, 0.086, 0.082), 0.38, 0.28, 0.8),
    "dark grey": Finish("painted_plaster_wall", 1.1, (0.026, 0.027, 0.029), 0.42, 0.22, 0.7),
    # And of cardboard, stained: paler, the moon and the torch leave it white.
    "grey card": Finish("painted_plaster_wall", 0.8, (0.270, 0.205, 0.125), 0.85, 0.45, 1.0),
}

# What the rooms apart and the street are finished with. Each brings its own colours, that
# `room_to_engine.py` takes out of Blender, and here is only the sheet that goes over them:
# without it, their walls are the only flat ones there are.
PLASTER, ENAMELLED = FINISHES["guard plaster"], FINISHES["green enamel"]
STEEL, CARDBOARD = FINISHES["grey thing"], FINISHES["grey card"]
ELSEWHERE = {
    "stairs plaster": PLASTER,
    "stairs paint": ENAMELLED,
    "stairs concrete": FINISHES["concrete"],
    "stairs door": STEEL,
    "stairs carton": CARDBOARD,
    "stairs wood": FINISHES["crate wood"],
    "bath plaster": PLASTER,
    "bath mortar": FINISHES["concrete"],
    "bath wood": FINISHES["door"],
    "hall plaster": PLASTER,
    "hall pale wood": FINISHES["crate wood"],
    "hall shop back": FINISHES["walnut"],
    "yard plaster": PLASTER,
    # Not of the sheet of concrete: the same bubbles were seen on every column.
    "yard stone": PLASTER._replace(metres=1.3, bump=0.6, dirt=0.35),
    "front lime": PLASTER,
    "front paint": ENAMELLED,
    "server wall": PLASTER,
    "server ceiling": FINISHES["ceiling"],
    # Rain and years on what is out of doors: deeper, and dirtier at the foot.
    **{
        f"street {name}": PLASTER._replace(metres=2.6, bump=1.3, dirt=0.9)
        for name in ("ochre", "white", "rose", "grey")
    },
    "street stone": FINISHES["concrete"]._replace(bump=1.4, dirt=0.8),
}

# For each room: its walls, the enamel under them, what runs along the floor,
# and its ceiling. As high as the enamel gets, in metres.
ENAMEL = 1.24
ROOMS = {
    "guard": ("guard plaster", "green enamel", "walnut", "ceiling", "parquet"),
    "valves": ("valves plaster", "green enamel", "black marble", "ceiling", "terrazzo"),
    "tapes": ("tapes plaster", "blue enamel", "rubber", "acoustic ceiling", "computer floor"),
    "courtyard": ("courtyard plaster", None, "black marble", "ceiling", "marble"),
}


def check():
    """What is said of a room apart goes by the name its own file gives to that: with another
    one it would be left flat, and nobody would be told."""
    here = pathlib.Path(__file__).resolve().parent
    files = {"bath": "baths", "server": "servers"}
    for whole in ELSEWHERE:
        room, name = whole.split(" ", 1)
        told = (here / f"{files.get(room, room)}_room.py").read_text(encoding="utf-8")
        assert f'("{name}", (' in told, f"no {whole}"
    assert not ELSEWHERE.keys() & FINISHES.keys()
    assert all(finish.sheet in SHEETS for finish in (FINISHES | ELSEWHERE).values())
    print(f"{len(FINISHES)} finishes, and {len(ELSEWHERE)} more for what is apart")


if __name__ == "__main__":
    check()
