#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "chance.glsl"

// Only how far a valve's mirror is: where the glass is one, nothing behind it
// is seen, and the lens has to know. It ends as raggedly as it is painted.

layout(location = 0) in vec3 at;

void main() {
    float thin, thick;
    silvered(at, thin, thick);
    if (thin < 0.6) discard;
}
