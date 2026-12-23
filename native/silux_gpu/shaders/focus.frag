#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// What isn't at the distance the lens is focused spreads into a disc, as big
// as `lens.y` says at infinity. Each point round this one is counted if its own
// disc reaches here, and by how thin its light is spread in it. What is nearer
// goes apart, over the rest: it covers as much of this point as it reaches,
// and what is behind it never gets a share of its light. It is done at half
// the picture's size, which is plenty for what is blurred; `fill.frag` puts it
// back over what is sharp.

layout(location = 0) out vec4 light;

const float GOLDEN = 2.39996323;

void main() {
    ivec2 last = textureSize(halved, 0) - 1;
    vec2 here = gl_FragCoord.xy;
    vec4 middle = texelFetch(halved, ivec2(here), 0);
    float far = middle.a, mine = disc_of(far) * 0.5;
    float reach = min(frame.lens.y * 1.05, MOST_BLUR) * 0.5;
    // Each point of the spiral stands for this much of the picture: less near the
    // middle, which is all that a small disc has.
    float grain = 0.45, patch_size = 2.0 * PI * grain, least = sqrt(patch_size / PI);

    float weight = patch_size / (PI * max(mine * mine, least * least));
    vec3 behind = middle.rgb * weight;
    vec4 before = vec4(0.0);
    // The same places at every point and in every picture. Turned by chance they
    // leave no pattern, but they boil as soon as the camera moves; the tent in
    // `fill.frag` closes what is left between them.
    float angle = 0.0;
    for (float radius = 2.0 * grain; radius < reach; radius += grain / radius) {
        angle += GOLDEN;
        grain = mix(0.45, 1.3, smoothstep(2.5, 9.0, radius));
        patch_size = 2.0 * PI * grain;
        ivec2 there = ivec2(here + vec2(cos(angle), sin(angle)) * radius);
        vec4 c = texelFetch(halved, clamp(there, ivec2(0), last), 0);
        float s = disc_of(c.a) * 0.5;
        // Something sharp isn't covered by the blur of what is behind it.
        float nearer = 1.0 - smoothstep(0.93, 0.98, c.a / far), wide = mix(min(s, mine), s, nearer);
        float w = smoothstep(radius - 0.7, radius + 0.7, wide);
        if (w <= 0.0) continue;
        w *= patch_size / (PI * max(wide * wide, least * least));
        before += vec4(c.rgb, 1.0) * w * nearer;
        behind += c.rgb * w * (1.0 - nearer);
        weight += w * (1.0 - nearer);
    }
    float covered = min(before.a, 1.0);
    light = vec4(mix(behind / weight, before.rgb / max(before.a, 1e-4), covered), covered);
}
