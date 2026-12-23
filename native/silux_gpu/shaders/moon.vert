#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"

// The museum from the moon, once: what it doesn't reach is in the shade.

layout(location = 0) in vec3 point;

void main() {
    gl_Position = frame.moon * vec4(point, 1.0);
}
