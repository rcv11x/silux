#version 460
#extension GL_GOOGLE_include_directive : require
#extension GL_EXT_scalar_block_layout : require
#include "common.glsl"

// Glass over what is already drawn: what it reflects is added, and only what
// it covers is taken away.

layout(location = 0) in vec3 at;
layout(location = 1) in vec3 facing;

layout(location = 0) out vec4 light;

void main() {
    vec3 n = normalize(facing), v = normalize(frame.eye.xyz - at);
    if (dot(n, v) < 0.0) n = -n;
    float seen = clamp(dot(n, v), 0.0, 1.0);
    vec3 l;
    float far;
    vec3 got = torch_light(at, 1, l, far);
    vec3 h = normalize(l + v);
    // Only on what is round: on a flat pane it would be the lens itself, which
    // the torch is held so as not to show.
    bool round_one = (shape.flags & 2u) != 0u;
    float glint = round_one ? pow(max(dot(n, h), 0.0), 2200.0) * 60.0 : 0.0;
    vec3 reflected = around(at, reflect(-v, n), 0.02) + got * glint;
    float fresnel = 0.04 + 0.96 * pow(1.0 - seen, 5.0);
    // The two faces of a pane.
    float back = min(fresnel * 1.85, 1.0);
    vec3 film = got * 0.0070 / PI;
    float covered = back;
    if ((shape.flags & 8u) != 0u) {
        film = got * vec3(0.60, 0.54, 0.44) * 0.30 / PI + vec3(0.020, 0.007, 0.002);
        covered = 0.32;
    } else if ((shape.flags & 16u) != 0u) {
        covered = 0.45;
    } else if ((shape.flags & 2u) != 0u) {
        // The mirror inside its top: brown where it is thin, then silver.
        float thin = smoothstep(shape.silver.x, mix(shape.silver.x, shape.silver.y, 0.6), at.z);
        float thick = smoothstep(mix(shape.silver.x, shape.silver.y, 0.4), shape.silver.y, at.z);
        vec3 tone = mix(vec3(0.24, 0.14, 0.075), vec3(0.80, 0.775, 0.74), thick);
        vec3 mirror = around(at, reflect(-v, n), 0.14) * tone + got * tone * pow(max(dot(n, h), 0.0), 90.0) * 2.0;
        reflected = mix(reflected * back, mirror, thin);
        covered = mix(back, mix(0.75, 1.0, thick), thin);
        light = vec4(reflected + film, covered);
        return;
    }
    light = vec4(reflected * back + film, covered);
}
