#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"

// What a polished thing sees of the others: the light they send back of those
// that never change. The torch's own isn't in it.

layout(location = 1) in vec2 on_sheet;
layout(location = 2) in vec3 of_corner_shine;
layout(location = 3) in vec3 of_corner_still;

layout(location = 0) out vec4 light;

void main() {
    vec3 still = of_corner_still;
    if (shape.kind == 0u && (shape.maps & 1u) != 0u)
        still = texture(sampler2D(sheets[shape.sheet * 4], smooth_sampler), on_sheet).rgb;
    // Metals send back what is round them, which isn't in their still light:
    // about what the walls of the room have.
    light = vec4(still + of_corner_shine * 0.006, 1.0);
}
