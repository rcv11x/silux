#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// One of the specks of `mote.vert`, added to what there is behind it.

layout(location = 0) in vec2 on;
layout(location = 1) flat in vec3 sends;
layout(location = 2) flat in float along;

layout(location = 0) out vec4 light;

void main() {
    float behind = away_at(ivec2(gl_FragCoord.xy)) - along;
    light = vec4(sends * exp(-dot(on, on)) * smoothstep(0.0, 0.10, behind), 0.0);
}
