#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "standing.glsl"

// What moves by itself, for each of its points to say where it was in the picture
// before. Here `sheet` is always where its places are.

layout(location = 0) in vec3 point;

layout(location = 0) out vec4 is_at;
layout(location = 1) out vec4 was_at;

// The very same place as in `first.vert`.
invariant gl_Position;

void main() {
    vec3 there = standing(point);
    uint slot = (shape.flags & 524288u) != 0u ? piece() : shape.sheet;
    is_at = frame.now * vec4(there, 1.0);
    was_at = frame.before * vec4(by_rows(slot * 6u + 3u, vec4(point, 1.0)), 1.0);
    gl_Position = frame.seen * vec4(there, 1.0);
}
