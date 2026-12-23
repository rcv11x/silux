#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// What isn't at the distance the lens is focused spreads into a disc, as big
// as `lens.y` says at infinity. In a widening spiral, each point is counted if
// its own disc reaches here (Gustafson, 2018).

layout(location = 0) out vec4 light;

const float GOLDEN = 2.39996323;

float away(vec2 uv) {
    ivec2 size = textureSize(depths, 0);
    float depth = texelFetch(depths, clamp(ivec2(uv * vec2(size)), ivec2(0), size - 1), 0).r;
    // Along the way one looks, which is how a lens counts it.
    return frame.lens.w / max(depth, 1e-5);
}

float disc(float far) {
    return clamp(abs(far - frame.lens.x) / max(far, 0.02) * frame.lens.y, 0.0, 34.0);
}

void main() {
    vec2 step = 1.0 / vec2(textureSize(picture, 0)), uv = gl_FragCoord.xy * step;
    float far = away(uv), size = disc(far);
    vec3 sum = textureLod(sampler2D(picture, smooth_sampler), uv, 0.0).rgb;
    // Turned another way at each point and picture: joined, no gap is left.
    float count = 1.0, angle = noise_at(gl_FragCoord.xy) * 2.0 * PI, widest = max(frame.lens.y, 1.0);
    // The disc of something nearer can reach here though this point is sharp.
    float reach = min(widest * 1.05, 34.0);
    if (frame.lens.y < 0.35) { light = vec4(sum, 1.0); return; }
    float grain = reach > 14.0 ? 1.35 : 0.75;
    for (float radius = grain; radius < reach; radius += grain / radius) {
        angle += GOLDEN;
        vec2 there = uv + vec2(cos(angle), sin(angle)) * radius * step;
        vec3 c = textureLod(sampler2D(picture, smooth_sampler), there, 0.0).rgb;
        float f = away(there), s = disc(f);
        if (f > far) s = min(s, size * 2.0);
        sum += mix(sum / count, c, smoothstep(radius - 0.5, radius + 0.5, s));
        count += 1.0;
    }
    light = vec4(sum / count, 1.0);
}
