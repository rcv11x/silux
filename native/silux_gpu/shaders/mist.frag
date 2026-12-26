#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "chance.glsl"
#include "smoke.glsl"

// The haze over the picture. Its light comes from `air.frag`, at half the size:
// out of the ones round each point, those that looked as far as it is. How
// much it hides is worked out here, point by point.

layout(location = 0) out vec4 light;

void main() {
    ivec2 last = textureSize(halved, 0) - 1;
    vec2 uv = gl_FragCoord.xy / vec2(textureSize(depths, 0));
    vec3 end = scene_at(uv, texelFetch(depths, ivec2(gl_FragCoord.xy), 0).r);
    float far = min(distance(end, frame.eye.xyz), 9.0);
    // Each of them looked through the first of its four points.
    vec2 on = (gl_FragCoord.xy - 0.5) * 0.5, base = floor(on), part = on - base;
    vec4 sum = vec4(0.0);
    // Sixteen and not the four beside it: each took its steps from another place.
    for (int k = 0; k < 16; k++) {
        vec2 step = vec2(k & 3, k >> 2) - 1.0;
        vec4 found = texelFetch(halved, clamp(ivec2(base + step), ivec2(0), last), 0);
        vec2 near = max(1.0 - abs(step - part) * 0.5, 0.0);
        sum += vec4(found.rgb, 1.0) * (near.x * near.y + 1e-3) / (0.02 + abs(found.a - far) / far);
    }
    // And what the smoke hides, with as few looks as it takes: the pictures after this
    // one even them out.
    float hides = frame.look.w * far, whole = distance(end, frame.eye.xyz);
    vec3 way = (end - frame.eye.xyz) / whole;
    float first = noise_at(gl_FragCoord.xy);
    for (int k = 0; k < 4; k++) {
        vec2 both = through_smoke(k, way, whole);
        if (both.y <= both.x) continue;
        for (int n = 0; n < 5; n++)
            hides += smoke_at(k, frame.eye.xyz + way * mix(both.x, both.y, (float(n) + first) / 5.0)) * (both.y - both.x) / 5.0;
    }
    light = vec4(sum.rgb / sum.a, 1.0 - exp(-hides));
}
