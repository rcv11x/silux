#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"

// The scene from one of the places `mirrors.rs` looks from.

layout(location = 0) in vec3 point;
layout(location = 1) in vec4 normal;
layout(location = 2) in vec2 place;
layout(location = 3) in vec4 diffuse;
layout(location = 4) in vec4 shine;
layout(location = 5) in vec4 still;

layout(location = 0) out vec3 facing;
layout(location = 1) out vec2 on_sheet;
layout(location = 2) out vec3 of_corner_shine;
layout(location = 3) out vec3 of_corner_still;
layout(location = 4) out vec3 of_corner_diffuse;

void main() {
    facing = normal.xyz;
    on_sheet = place;
    // Near enough to linear for what is only seen in a reflection.
    of_corner_diffuse = pow(diffuse.rgb, vec3(2.2));
    of_corner_shine = pow(shine.rgb, vec3(2.2));
    of_corner_still = still.rgb;
    gl_Position = shape.through * vec4(point, 1.0);
}
