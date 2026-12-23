#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"

// How much of the light that falls on it each thing sends on, and its colour.

layout(location = 0) in vec2 on_sheet;
layout(location = 1) in vec3 of_corner;

layout(location = 0) out vec4 sent;

void main() {
    vec3 found = of_corner;
    if (shape.kind == 0u && (shape.maps & 2u) != 0u) {
        found = texture(sampler2D(sheets[shape.sheet * 4 + 1], smooth_sampler), on_sheet).rgb;
        if ((shape.maps & 4u) != 0u)
            found += 0.5 * texture(sampler2D(sheets[shape.sheet * 4 + 2], smooth_sampler), on_sheet).rgb;
    }
    sent = vec4(found, 1.0);
}
