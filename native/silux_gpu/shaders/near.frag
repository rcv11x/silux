#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"

// What a polished thing sees of the others: the light they send back of those
// that never change and, for the torch's to be worked out where it is seen,
// what colour they are and which way they face.

layout(location = 0) in vec3 facing;
layout(location = 1) in vec2 on_sheet;
layout(location = 2) in vec3 of_corner_shine;
layout(location = 3) in vec3 of_corner_still;
layout(location = 4) in vec3 of_corner_diffuse;

layout(location = 0) out vec4 light;
layout(location = 1) out vec4 colour;
layout(location = 2) out vec4 way;

vec3 map(uint which) {
    return texture(sampler2D(sheets[shape.sheet * 4 + which], smooth_sampler), on_sheet).rgb;
}

void main() {
    vec3 still = of_corner_still, diffuse = of_corner_diffuse, shine = of_corner_shine;
    if (shape.kind == 0u) {
        if ((shape.maps & 1u) != 0u) still = map(0u);
        if ((shape.maps & 2u) != 0u) diffuse = map(1u);
        if ((shape.maps & 4u) != 0u) shine = map(2u);
    }
    // Metals send back what is round them, which isn't in their still light:
    // about what the walls of the room have.
    light = vec4(still + shine * 0.006, 1.0);
    // And about half of the torch's, though not every way.
    colour = vec4(diffuse + 0.5 * shine, 1.0);
    way = vec4(way_of(facing, vec3(0.0, 0.0, 1.0)) * 0.5 + 0.5, 1.0);
}
