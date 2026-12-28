"""What is only numbers, in Blender: each heap of faces where its room is in the museum."""

import math

import numpy as np
from mathutils import Matrix, Vector
from plan import at
from shapes import _mesh, add, smooth


class Placed:
    """Of a room whose own nought is at `where` of the plan, turned so many degrees."""

    def __init__(self, where=(0.0, 0.0), turn=0.0, up=0.0):
        self.foot = Vector(at(*where, up))
        self.turn = Matrix.Rotation(math.radians(turn), 3, "Z")

    def __call__(self, x, y, z=0.0):
        """Where a place of the room is, in the scene."""
        return self.foot + self.turn @ Vector((x, y, z))

    def put(self, heap, mats, sharp=38):
        """All of it, and what it is now. Two faces that meet at more than `sharp` degrees have
        an edge."""
        turn, foot, found = np.array(self.turn), np.array(self.foot), []
        for (name, stretch), (verts, faces) in heap.parts.items():
            points = np.concatenate(verts) @ turn.T + foot
            made = add(name, smooth(_mesh(name, points.tolist(), faces), sharp), mats[name])
            made["stretch"] = stretch + 1
            found.append(made)
        return found
