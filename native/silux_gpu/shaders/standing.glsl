// Where each corner is now, for what moves: by itself, round and round or along a
// track, or in little pieces, each along its own. After `common.glsl`.

// Where everything that moves is and where it was in the picture before, by rows:
// `moves.rs` fills it.
layout(set = 0, binding = 42, scalar) readonly buffer Moved { vec4 moved[]; };

vec3 by_rows(uint first, vec4 point) {
    return vec3(dot(moved[first], point), dot(moved[first + 1u], point), dot(moved[first + 2u], point));
}

// Which piece of a flock a corner is of. They have as many corners each, one
// after another: `turn` says which is the first and how many.
uint piece() { return shape.sheet + uint((gl_VertexIndex - int(shape.turn[0].x)) / int(shape.turn[0].y)); }

vec3 standing(vec3 point) {
    if ((shape.flags & 524288u) != 0u) return by_rows(piece() * 6u, vec4(point, 1.0));
    return (shape.flags & 2048u) != 0u ? (shape.through * vec4(point, 1.0)).xyz : point;
}

// And which way it looks.
vec3 looking(vec3 way) {
    if ((shape.flags & 524288u) != 0u) return by_rows(piece() * 6u, vec4(way, 0.0));
    return (shape.flags & 2048u) != 0u ? mat3(shape.through) * way : way;
}
