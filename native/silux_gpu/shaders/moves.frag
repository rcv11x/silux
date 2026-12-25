#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// How far each point of what moves by itself was in the picture before, of the
// picture's size. Only where it is what is seen: see `way_gone`.

layout(location = 0) in vec4 is_at;
layout(location = 1) in vec4 was_at;

layout(location = 0) out vec4 gone;

void main() {
    float there = texelFetch(depths, ivec2(gl_FragCoord.xy), 0).r;
    if (gl_FragCoord.z < there * 0.997 || is_at.w <= 0.0 || was_at.w <= 0.0) discard;
    gone = vec4((was_at.xy / was_at.w - is_at.xy / is_at.w) * 0.5, 0.0, 0.0);
}
