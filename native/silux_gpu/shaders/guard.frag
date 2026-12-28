#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "guard.glsl"

// What of the guard a mirror shows, where there are no rays to find him: `case.frag` puts it in
// the mirror.

layout(location = 0) in vec3 at;
layout(location = 1) in vec3 rest;
layout(location = 2) in vec3 facing;
layout(location = 3) in vec2 on;
layout(location = 4) in float open;
layout(location = 5) flat in uint made;

layout(location = 0) out vec4 light;

void main() {
    vec4 plane = shape.through[0];
    // Seen from where the mirror has the eye, behind it.
    float off = dot(frame.eye.xyz, plane.xyz) - plane.w, his = dot(at, plane.xyz) - plane.w;
    vec3 eye = frame.eye.xyz, looks = at - eye;
    // Only through the mirror, and not beside it.
    if (off * his >= 0.0) discard;
    vec3 glass = eye + looks * (off / (off - his));
    vec3 past = max(shape.through[1].xyz - glass, glass - shape.through[2].xyz) * (1.0 - abs(plane.xyz));
    if (max(past.x, max(past.y, past.z)) > 0.004) discard;
    float far = length(looks);
    vec3 v = -looks / far, n = normalize(facing);
    if (dot(n, v) < 0.0) n = -n;
    vec3 dx = dFdx(at), dy = dFdy(at);
    vec2 over = dFdx(on), under = dFdy(on);
    vec3 along = (dx * under.y - dy * over.y) * (over.x * under.y - under.x * over.y < 0.0 ? -1.0 : 1.0);
    along -= n * dot(along, n);
    along = dot(along, along) > 1e-16 ? normalize(along) : normalize(cross(n, vec3(0.31, 0.17, 0.94)));
    vec3 sends, faces;
    Seen seen = Seen(at, rest, n, n, along, on, made, open, far * a_point());
    vec3 found = of_him(seen, v, plane, sends, faces);
    // What shines shows about what there is round it.
    found += sends * light_round(at, reflect(-v, faces));
    // A hair under one says that it is him: see `settle.frag`.
    light = vec4(found, 0.99);
}
