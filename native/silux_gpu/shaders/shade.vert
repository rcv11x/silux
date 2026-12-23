#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"

// What of a valve's glass the torch doesn't go through.

layout(location = 0) in vec3 point;

layout(location = 0) out vec3 at;

void main() {
    at = point;
    gl_Position = frame.lit * vec4(point, 1.0);
}
