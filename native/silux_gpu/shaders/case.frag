#version 460
#extension GL_GOOGLE_include_directive : require
#extension GL_EXT_scalar_block_layout : require
#include "common.glsl"

layout(location = 0) in vec3 at;
layout(location = 1) in vec3 facing;
layout(location = 2) in vec2 on_sheet;
layout(location = 3) in vec3 of_corner_diffuse;
layout(location = 4) in vec4 of_corner_shine;
layout(location = 5) in vec3 of_corner_still;

layout(location = 0) out vec4 light;

vec4 map(uint which) {
    return texture(sampler2D(sheets[shape.sheet * 4 + which], smooth_sampler), on_sheet);
}

// How much a surface sends back of what is all round it (Karis, 2014).
vec3 of_around(vec3 shine, float rough, float seen) {
    vec4 r = rough * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04);
    float a = min(r.x * r.x, exp2(-9.28 * seen)) * r.x + r.y;
    vec2 both = vec2(-1.04, 1.04) * a + r.zw;
    return shine * both.x + both.y;
}

void main() {
    vec3 diffuse = of_corner_diffuse, still = of_corner_still;
    vec4 shine = of_corner_shine;
    vec3 v = normalize(frame.eye.xyz - at), n = way_of(facing, v);
    bool sheet = shape.kind == 0u;
    if (sheet && (shape.maps & 2u) != 0u) diffuse = map(1u).rgb;
    if (sheet && (shape.maps & 4u) != 0u) shine = map(2u);
    float bumpy = 0.0;
    if (sheet && (shape.maps & 8u) != 0u) {
        vec4 painted = map(3u);
        vec3 way = painted.xyz * 2.0 - 1.0;
        float whole = length(way);
        if (painted.a > 0.5 && whole > 0.3) {
            n = normalize(shape.turn * way);
            // Bumps too small to be seen one by one: joined, their ways come
            // out shorter, and what they do is spread the shine (Toksvig).
            bumpy = max(1.0 / whole - 1.0, 0.0);
        }
    }
    // Without its light worked out yet, a little of the night's from above.
    if (sheet && (shape.maps & 1u) != 0u) still = map(0u).rgb;
    else if ((shape.flags & 1u) == 0u)
        still += diffuse * mix(vec3(0.004, 0.005, 0.008), vec3(0.022, 0.030, 0.050), 0.5 + 0.5 * n.z);

    if (dot(n, v) < 0.0) n = reflect(n, v);
    float seen = max(dot(n, v), 1e-3), rough = clamp(shine.a, 0.045, 1.0);
    rough = min(sqrt(sqrt(pow(rough, 4.0) + min(bumpy, 0.25))), 1.0);
    if ((shape.flags & 64u) != 0u) {
        // The lamp behind a pilot's glass is hot in the middle and dies away
        // towards the rim, as `surfaces.pilot_lens` has it. Its sheet was
        // worked out looking straight at every point of it.
        const vec3 HOT = vec3(1.0, 0.34, 0.045) * 1.15;
        float rim = smoothstep(0.02, 0.62, 1.0 - seen);
        still = max(still - HOT, 0.0)
            + mix(vec3(1.0, 0.34, 0.045), vec3(0.75, 0.075, 0.004), rim) * mix(1.15, 0.20, rim);
    }

    vec3 l;
    float far, shown;
    vec3 got = torch_light(at + n * 0.0006, noise_at(gl_FragCoord.xy), l, far, shown);
    float lit = max(dot(n, l), 0.0);
    vec3 of_torch = vec3(0.0);
    if (lit > 0.0 && got.r > 0.0) {
        vec3 h = normalize(l + v);
        float nh = max(dot(n, h), 0.0), vh = max(dot(v, h), 0.0);
        // A bulb and its mirror have a size: the shine is never a point.
        float a = rough * rough, wide = clamp(a + 0.021 / (3.0 * far), 0.0, 1.0);
        float d = nh * nh * (wide * wide - 1.0) + 1.0;
        float spread = wide * wide / (PI * d * d) * pow(a / wide, 2.0);
        float k = a * 0.5;
        float hidden = 0.25 / ((seen * (1.0 - k) + k) * (lit * (1.0 - k) + k));
        vec3 fresnel = shine.rgb + (max(vec3(1.0 - rough), shine.rgb) - shine.rgb) * pow(1.0 - vh, 5.0);
        of_torch = (diffuse / PI + spread * hidden * fresnel * shown) * lit * got;
    }
    vec3 reflected = around(at, reflect(-v, n), n, rough) * of_around(shine.rgb, rough, seen);
    // Off a metal it comes back too, the more evenly the rougher it is.
    vec3 again = bounced(at, n) * (diffuse + shine.rgb * rough) / PI;
    light = vec4(still + of_torch + again + reflected, 1.0);
}
