#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "standing.glsl"

// The museum from one of the lamps that change: which one, the last bits of the
// flags say.

layout(location = 0) in vec3 point;

void main() {
    gl_Position = frame.lamps[shape.flags >> 28u].through * vec4(standing(point), 1.0);
}
