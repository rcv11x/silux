#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "standing.glsl"

// Only how far everything is, before painting it: what is hidden isn't painted.

layout(location = 0) in vec3 point;

// It has to give the very same place as `case.vert`.
invariant gl_Position;

void main() {
    gl_Position = frame.seen * vec4(standing(point), 1.0);
}
