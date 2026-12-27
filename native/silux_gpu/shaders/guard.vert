#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "guard.glsl"

// The guard where a mirror shows him, behind it: see `guard.rs`. Of the mirror, `through` has
// the plane it is on and two of its corners.

layout(location = 0) out vec3 at;
layout(location = 1) out vec3 rest;
layout(location = 2) out vec3 facing;
layout(location = 3) out vec2 on;
layout(location = 4) out float open;
layout(location = 5) flat out uint made;

void main() {
    Sewn one = sewn[gl_VertexIndex];
    at = bent[gl_VertexIndex].at;
    rest = one.at;
    facing = faces_so(bent[gl_VertexIndex].faces);
    on = unpackUnorm2x16(one.on) * 2.0;
    open = float(one.made >> 8u & 255u) / 255.0;
    made = one.made & 255u;
    vec4 plane = shape.through[0];
    gl_Position = frame.seen * vec4(at - 2.0 * (dot(at, plane.xyz) - plane.w) * plane.xyz, 1.0);
}
