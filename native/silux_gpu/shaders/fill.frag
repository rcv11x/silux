#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// The discs of the step before are made of points with gaps between them. A
// little tent over what is blurred closes them, and what is sharp stays as is.

layout(location = 0) out vec4 light;

float blurred(ivec2 at) {
    float far = frame.lens.w / max(texelFetch(depths, at, 0).r, 1e-5);
    return abs(far - frame.lens.x) / max(far, 0.02) * frame.lens.y;
}

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy), last = textureSize(blurry, 0) - 1;
    vec3 mine = texelFetch(blurry, here, 0).rgb;
    float wide = smoothstep(1.0, 4.0, blurred(here));
    if (wide <= 0.0) { light = vec4(mine, 1.0); return; }
    vec3 sum = vec3(0.0);
    float weight = 0.0;
    for (int x = -2; x <= 2; x++)
        for (int y = -2; y <= 2; y++) {
            ivec2 there = clamp(here + ivec2(x, y), ivec2(0), last);
            float w = (3.0 - abs(float(x))) * (3.0 - abs(float(y))) * smoothstep(0.5, 3.0, blurred(there));
            sum += texelFetch(blurry, there, 0).rgb * w;
            weight += w;
        }
    light = vec4(mix(mine, sum / max(weight, 1e-4), wide * step(1e-3, weight)), 1.0);
}
