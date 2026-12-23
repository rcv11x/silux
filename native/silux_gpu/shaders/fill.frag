#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// What the lens has blurred, at half the size, put back in the picture where
// it isn't sharp. Of the points round each one, those as far away as it is
// count the most: nothing sharp gets a halo of what is behind it.

layout(location = 0) out vec4 light;

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy), last = textureSize(blurry, 0) - 1;
    vec3 mine = texelFetch(picture, here, 0).rgb;
    if (frame.lens.y < 0.35) { light = vec4(mine, 1.0); return; }
    float far = away_at(here), mine_wide = disc_of(far), weight = 0.0;
    // A little tent, wider the more blurred this is: it closes the gaps between
    // the points the discs are made of.
    float wide = mix(1.0, 2.0, smoothstep(3.0, 10.0, mine_wide));
    vec2 at = gl_FragCoord.xy * 0.5;
    vec4 sum = vec4(0.0);
    for (int x = -2; x <= 2; x++)
        for (int y = -2; y <= 2; y++) {
            ivec2 there = ivec2(at) + ivec2(x, y);
            vec2 near = max(1.0 - abs(vec2(there) + 0.5 - at) / wide, 0.0);
            if (near.x * near.y <= 0.0) continue;
            there = clamp(there, ivec2(0), last);
            float w = near.x * near.y * exp(-8.0 * abs(log2(texelFetch(halved, there, 0).a / far))) + 1e-5;
            sum += texelFetch(blurry, there, 0) * w;
            weight += w;
        }
    sum /= weight;
    float share = max(smoothstep(0.6, 2.4, mine_wide), smoothstep(0.0, 0.25, sum.a));
    light = vec4(mix(mine, sum.rgb, share), 1.0);
}
