#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "chance.glsl"
#include "smoke.glsl"

// The torch's beam in the haze, at half the picture's size: a few steps along
// what is seen, each at a different place in every picture, which the ones after
// it even out. With it, how far it was looked for, for `mist.frag`.

layout(location = 0) out vec4 light;

const int STEPS = 20;

// The haze isn't even: it hangs in wisps that hardly move.
float wisps(vec3 at) {
    vec3 drift = frame.moon_light.w * vec3(0.021, 0.013, -0.008);
    return 0.35 + 1.30 * smoothstep(0.22, 0.80, 0.68 * puffs(at * 1.6 + drift) + 0.32 * puffs(at * 4.3 - drift * 1.7));
}

// What comes from the smoke there is that way until `far`. Each column is walked by
// itself, and only where it is: the steps of the haze would go past it.
vec3 off_the_smoke(vec3 way, float far, float first, vec3 moon) {
    const int THROUGH = 10;
    vec3 found = vec3(0.0);
    for (int k = 0; k < 4; k++) {
        vec2 both = through_smoke(k, way, far);
        if (both.y <= both.x) continue;
        float step = (both.y - both.x) / float(THROUGH), left = 1.0;
        for (int n = 0; n < THROUGH && left > 0.05; n++) {
            vec3 at = frame.eye.xyz + way * (both.x + (float(n) + first) * step), l;
            float thick = smoke_at(k, at) * step, away, shown;
            if (thick < 1e-4) continue;
            // It sends light everywhere, a little more on than back, and so much of it that
            // it is whiter than any wall.
            vec3 got = torch_light(at, -1.0, l, away, shown);
            float round_it = frame.risen[k].w;
            vec3 lit = got * 0.21 * (1.0 + 0.25 * dot(l, way)) * (1.0 + min(round_it, 0.0)) + vec3(1.0, 0.46, 0.17) * max(round_it, 0.0);
            if (frame.moon_way.w > 0.0) lit += moon * in_the_moon(at, -1.0) + NIGHT_SKY * 0.10;
            for (int m = 0; m < 4; m++) {
                vec4 lamp = frame.lamps[m].at;
                float off = distance(lamp.xyz, at), share = min(off / max(lamp.w, 0.01), 1.0);
                lit += frame.lamps[m].light.rgb * 0.045 * (1.0 - share * share) / (0.12 + off * off);
            }
            float kept = exp(-thick);
            found += lit * left * (1.0 - kept);
            left *= kept;
        }
    }
    return found;
}

void main() {
    ivec2 there = min(ivec2(gl_FragCoord.xy) * 2, textureSize(depths, 0) - 1);
    vec2 uv = (vec2(there) + 0.5) / vec2(textureSize(depths, 0));
    vec3 end = scene_at(uv, texelFetch(depths, there, 0).r);
    vec3 way = end - frame.eye.xyz;
    float whole = length(way), far = min(whole, 9.0), step = far / float(STEPS);
    way = normalize(way);
    float dense = frame.look.w, first = noise_at(gl_FragCoord.xy);
    // Two more draws that have nothing to do with that one, or all of them together would
    // be seen as slanting lines.
    uint draw = drawn(uvec3(uvec2(gl_FragCoord.xy), uint(frame.lens.z)) * APART);
    vec2 other = vec2(draw & 0xffffu, draw >> 16) / 65536.0;
    vec3 found = vec3(0.0);
    // The same for the moon's, which comes from one side everywhere.
    vec3 moon = frame.moon_light.rgb * 0.91 / (4.0 * PI * pow(1.09 - 0.6 * dot(frame.moon_way.xyz, way), 1.5));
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
        if (frame.moon_way.w > 0.0) {
            // Each step a little aside: what comes in by a window would end in a line as
            // straight as its frame, and seen along it looks like a pane of glass.
            float turn = 2.0 * PI * fract(other.x + float(k) * 0.6180340);
            float out_to = 0.24 * sqrt(fract(other.y + float(k) * 0.7548777));
            lit += moon * dense * in_the_moon(at + out_to * vec3(cos(turn), sin(turn), 0.0), -1.0);
        }
        lit *= step;
        // Its wisps are the dear part, and with no light they aren't seen: all
        // the steps together would be a tenth of the least a screen can show.
        found += max(lit.r, max(lit.g, lit.b)) < 2e-6 ? lit : lit * wisps(at);
    }
    light = vec4(found + off_the_smoke(way, whole, first, moon * 0.7), far);
}
