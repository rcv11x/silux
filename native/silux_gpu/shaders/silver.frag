#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"

// Only how far a valve's mirror is: where the glass is one, nothing behind it
// is seen, and the lens has to know.

layout(location = 0) in vec3 at;

void main() {
    if (at.z < mix(shape.silver.x, shape.silver.y, 0.55)) discard;
}
