"""Checks that the corners of the pieces get to the engine as they were. It
needs Blender, so it isn't in the suite:

    tools/museum/blender.sh tools/museum/check_corners.py

It ends with 1 if the long edges of a board, rounded as those of the pieces
are, look anywhere along themselves once it is cut up, or if a metal with some
dust on it stops being one.
"""

import pathlib
import sys
import warnings

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
warnings.filterwarnings("ignore", category=DeprecationWarning)

import bpy  # noqa: E402
import museum_to_engine  # noqa: E402
import numpy as np  # noqa: E402
import pack_museum  # noqa: E402
from mathutils import Matrix  # noqa: E402
from shapes import add  # noqa: E402

# As the numbers of a corner are kept in 16 bits, one never comes out as zero.
ENOUGH = 0.002
# What Blender says the pieces send back, and how much of it straight on.
KINDS = {
    "clean brass": (0.78, 0.78),
    "dusty brass": (0.54, 0.54),
    "ground silicon": (0.25, 0.25),
    "varnished wood": (0.07, 0.05),
    "bakelite": (0.04, 0.04),
}


def board():
    """One like the relay's, as `museum_to_engine.collect` takes it."""
    bpy.ops.mesh.primitive_cube_add(size=1)
    cube = bpy.context.object.data
    cube.transform(Matrix.Diagonal((0.26, 0.20, 0.014, 1)))
    obj = add("board", cube, bevel=0.003)
    graph = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(obj.evaluated_get(graph), depsgraph=graph)


def along(mesh):
    """How much the corners of the faces that run along X look along it."""
    normals = np.empty(len(mesh.loops) * 3, dtype=np.float32)
    mesh.corner_normals.foreach_get("vector", normals)
    runs = np.zeros(len(mesh.loops), dtype=bool)
    for face in mesh.polygons:
        if abs(face.normal.x) < 0.001:
            runs[list(face.loop_indices)] = True
    return float(np.abs(normals.reshape(-1, 3)[runs, 0]).max())


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = board()
    whole, before = len(mesh.loops), along(mesh)
    museum_to_engine._cut_up(mesh, 0.004, "relay wood")
    after = along(mesh)
    print(f"{whole} corners: {before:.4f}; cut up in {len(mesh.loops)}: {after:.4f}")
    wrong = len(mesh.loops) <= whole or max(before, after) > ENOUGH
    for name, (shine, seen) in KINDS.items():
        found = float(pack_museum.straight(np.array([[shine] * 3])).max())
        print(f"{name}: {shine:.2f} is {found:.2f}, and should be {seen:.2f}")
        wrong |= abs(found - seen) > ENOUGH
    if wrong:
        sys.exit(1)


if __name__ == "__main__":
    main()
