#version 460
#extension GL_GOOGLE_include_directive : require
#extension GL_EXT_scalar_block_layout : require
#include "common.glsl"

layout(location = 0) in vec3 point;
layout(location = 1) in vec4 normal;
layout(location = 2) in vec2 place;
layout(location = 3) in vec4 diffuse;
layout(location = 4) in vec4 shine;
layout(location = 5) in vec4 still;

// The very same place as in `first.vert`.
invariant gl_Position;

layout(location = 0) out vec3 at;
layout(location = 1) out vec3 facing;
layout(location = 2) out vec2 on_sheet;
layout(location = 3) out vec3 of_corner_diffuse;
layout(location = 4) out vec4 of_corner_shine;
layout(location = 5) out vec3 of_corner_still;
layout(location = 6) out vec3 of_corner_later;

vec3 linear(vec3 curved) {
    return mix(curved / 12.92, pow((curved + 0.055) / 1.055, vec3(2.4)), greaterThan(curved, vec3(0.04045)));
}

void main() {
    at = standing(point);
    facing = (shape.flags & 2048u) != 0u ? mat3(shape.through) * normal.xyz : normal.xyz;
    of_corner_later = (shape.flags & 1024u) != 0u ? shared_light(place) : vec3(0.0);
    on_sheet = place;
    of_corner_diffuse = linear(diffuse.rgb);
    of_corner_shine = vec4(linear(shine.rgb), shine.a);
    of_corner_still = still.rgb;
    gl_Position = frame.seen * vec4(standing(point), 1.0);
}
