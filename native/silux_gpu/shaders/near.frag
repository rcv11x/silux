#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"

// What a polished thing sees of the others: the light they send back of those
// that never change. The torch's own isn't in it.

layout(location = 0) in vec3 facing;
layout(location = 1) in vec2 on_sheet;
layout(location = 2) in vec3 of_corner_diffuse;
layout(location = 3) in vec3 of_corner_still;

layout(location = 0) out vec4 light;

void main() {
    vec3 still = of_corner_still;
    if (shape.kind == 0u && (shape.maps & 1u) != 0u)
        still = texture(sampler2D(sheets[shape.sheet * 4], smooth_sampler), on_sheet).rgb;
    // Metals send back what is round them, which isn't in their still light.
    // Between corners that face opposite ways there is no way at all.
    float up = facing.z / max(length(facing), 1e-3);
    still += of_corner_diffuse * mix(vec3(0.004, 0.005, 0.008), vec3(0.022, 0.030, 0.050), 0.5 + 0.5 * up) * 0.5;
    light = vec4(still, 1.0);
}
