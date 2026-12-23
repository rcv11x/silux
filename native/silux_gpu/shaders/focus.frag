#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// What isn't at the distance the lens is focused spreads into a disc, as big
// as `lens.y` says at infinity. In a widening spiral, each point is counted if
// its own disc reaches here (Gustafson, 2018). It is done at half the
// picture's size, which is plenty for what is blurred; `fill.frag` puts it
// back over what is sharp.

layout(location = 0) out vec4 light;

const float GOLDEN = 2.39996323;

void main() {
    ivec2 size = textureSize(depths, 0);
    vec2 here = gl_FragCoord.xy, step = 2.0 / vec2(size);
    float far = half_away(ivec2(here)), mine = disc_of(far) * 0.5;
    vec3 sum = textureLod(sampler2D(picture, smooth_sampler), here * step, 0.0).rgb;
    // The disc of something nearer can reach here though this point is sharp:
    // how much of what comes does it that way.
    float reach = min(frame.lens.y * 1.05, MOST_BLUR) * 0.5, count = 1.0, nearer = 0.0;
    // Turned another way at each point and picture: joined, no gap is left.
    float angle = noise_at(here) * 2.0 * PI, grain = reach > 7.0 ? 1.2 : 0.7;
    for (float radius = grain; radius < reach; radius += grain / radius) {
        angle += GOLDEN;
        vec2 there = here + vec2(cos(angle), sin(angle)) * radius;
        vec3 c = textureLod(sampler2D(picture, smooth_sampler), there * step, 0.0).rgb;
        float f = away_at(ivec2(there * 2.0)), s = disc_of(f) * 0.5;
        if (f > far) s = min(s, mine * 2.0);
        float arrives = smoothstep(radius - 0.5, radius + 0.5, s);
        sum += mix(sum / count, c, arrives);
        if (f < far * 0.97 && s > mine + 0.5) nearer += arrives;
        count += 1.0;
    }
    light = vec4(sum / count, nearer / count);
}
