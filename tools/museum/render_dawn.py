"""A sketch of how the round could end: it dawns. The lanterns are out, the sun
comes in by the skylight over the case of the S, and the night is over.

    tools/museum/blender.sh tools/museum/render_dawn.py --out dawn.png --device HIP
"""

import argparse
import math
import pathlib
import sys
import warnings

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
warnings.filterwarnings("ignore", category=DeprecationWarning)

import bpy  # noqa: E402
import stage  # noqa: E402
from grey_museum import Museum  # noqa: E402
from plan import at  # noqa: E402
from shapes import aim, box, haze  # noqa: E402

# Before the machine is switched on, and with the last case whole.
MOMENT = 20.0
SUN, SKY = (1.0, 0.66, 0.38), (0.36, 0.46, 0.66)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    stage.add_arguments(parser, width=1600, samples=128)
    args = parser.parse_args(argv)
    stage.new_scene(args)
    museum = Museum(finished=True)
    museum.show(MOMENT, at(20.3, 25.0, 1.6))
    for each in museum.labels:
        each.hide_render = True
    for face, light, _chance in museum.lanterns:
        face.color, light.data.energy = (0.02, 0, 0, 1), 0.0
    # From the other side than the moon, low, and as wide as mist makes it.
    down, side = math.radians(43), math.radians(200)
    museum.moon.data.energy, museum.moon.data.color, museum.moon.data.angle = 16.0, SUN, 0.02
    way = (math.cos(down) * math.cos(side), math.cos(down) * math.sin(side), -math.sin(down))
    aim(museum.moon, way)
    world = bpy.data.worlds.new("dawn")
    world.use_nodes = True
    back = world.node_tree.nodes["Background"]
    back.inputs[0].default_value, back.inputs[1].default_value = (*SKY, 1), 0.60
    bpy.context.scene.world = world
    # The sky is the engine's: here, the one that is behind the panes goes.
    for obj in bpy.data.objects:
        if obj.material_slots and obj.material_slots[0].material.name.startswith("night sky"):
            obj.hide_render = True
    box("air", (15.6, 15.6, 7.7), at(20.0, 18.0, 0.05), haze("air", 0.030, 0.35), 0.0)
    stage.camera(at(22.9, 24.9, 1.62), at(19.6, 17.0, 2.35), 23, at(20.0, 18.0, 1.5), 11.0)
    stage.render(args, 0.55)


if __name__ == "__main__":
    main()
