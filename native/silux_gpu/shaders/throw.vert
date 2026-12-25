#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "standing.glsl"

// The scene from the torch: what its light falls on, for `gather.frag`.

layout(location = 0) in vec3 point;
layout(location = 1) in vec4 normal;
layout(location = 2) in vec2 place;
layout(location = 3) in vec4 diffuse;
layout(location = 4) in vec4 shine;
layout(location = 5) in vec4 still;

layout(location = 0) out vec2 on_sheet;
layout(location = 1) out vec3 of_corner;

void main() {
    on_sheet = place;
    // Metals send light on too, though not every way: about half of it.
    of_corner = pow(diffuse.rgb, vec3(2.2)) + 0.5 * pow(shine.rgb, vec3(2.2));
    gl_Position = frame.lit * vec4(standing(point), 1.0);
}
