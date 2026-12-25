#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "chance.glsl"

// The torch's beam in the haze, at half the picture's size: a few steps along
// what is seen, each at a different place in every picture, which the ones after
// it even out. With it, how far it was looked for, for `mist.frag`.

layout(location = 0) out vec4 light;

const int STEPS = 20;

// As `lumps` in `chance.glsl`, with one draw of chance to each corner shared out
// among its three ways: it is looked up forty times to each point, and nobody
// sees which wisp is where.
float puffs(vec3 p) {
    vec3 cell = floor(p), f = p - cell;
    f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    uvec3 first = uvec3(ivec3(cell)) * APART;
    float found = 0.0;
    for (int k = 0; k < 8; k++) {
        uvec3 which = uvec3(k & 1, (k >> 1) & 1, (k >> 2) & 1);
        uint got = drawn(first + which * APART);
        vec3 slope = vec3(uvec3(got, got >> 10u, got >> 20u) & 1023u) / 511.5 - 1.0;
        vec3 c = vec3(which), w = mix(1.0 - f, f, c);
        found += w.x * w.y * w.z * dot(slope, p - cell - c);
    }
    return found * 0.95 + 0.5;
}

// The haze isn't even: it hangs in wisps that hardly move.
float wisps(vec3 at) {
    vec3 drift = frame.moon_light.w * vec3(0.021, 0.013, -0.008);
    return 0.35 + 1.30 * smoothstep(0.22, 0.80, 0.68 * puffs(at * 1.6 + drift) + 0.32 * puffs(at * 4.3 - drift * 1.7));
}

void main() {
    ivec2 there = min(ivec2(gl_FragCoord.xy) * 2, textureSize(depths, 0) - 1);
    vec2 uv = (vec2(there) + 0.5) / vec2(textureSize(depths, 0));
    vec3 end = scene_at(uv, texelFetch(depths, there, 0).r);
    vec3 way = end - frame.eye.xyz;
    float far = min(length(way), 9.0), step = far / float(STEPS);
    way = normalize(way);
    float dense = frame.look.w, first = noise_at(gl_FragCoord.xy);
    vec3 found = vec3(0.0);
    // The same for the moon's, which comes from one side everywhere.
    vec3 moon = frame.moon_light.rgb * dense * 0.91 / (4.0 * PI * pow(1.09 - 0.6 * dot(frame.moon_way.xyz, way), 1.5));
    for (int k = 0; k < STEPS; k++) {
        vec3 at = frame.eye.xyz + way * (float(k) + first) * step, l;
        float away, shown;
        vec3 got = torch_light(at, -1.0, l, away, shown);
        // Haze sends more light on than back (Henyey and Greenstein, 0.3).
        float turned = dot(-l, -way), g = 0.3;
        float sent = (1.0 - g * g) / (4.0 * PI * pow(1.0 + g * g - 2.0 * g * turned, 1.5));
        // Whoever carries it doesn't see the haze by their own hand: all of its
        // light together there would veil half of what they look at.
        vec3 lit = got * sent * dense * mix(0.12, 1.0, smoothstep(0.3, 2.2, away));
        if (frame.moon_way.w > 0.0) lit += moon * in_the_moon(at, -1.0);
        lit *= step;
        // Its wisps are the dear part, and with no light they aren't seen: all
        // the steps together would be a tenth of the least a screen can show.
        found += max(lit.r, max(lit.g, lit.b)) < 2e-6 ? lit : lit * wisps(at);
    }
    light = vec4(found, far);
}
