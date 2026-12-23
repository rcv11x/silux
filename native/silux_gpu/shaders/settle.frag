#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// Smooth edges and shines out of many pictures in a row. Each one is moved
// less than a point; here it joins the ones before it, followed to where they
// were, and what no longer looks like its surroundings is let go.

layout(location = 0) out vec4 light;

vec3 squeezed(vec3 c) { return c / (1.0 + max(c.r, max(c.g, c.b))); }
vec3 spread(vec3 c) {
    // Held a little under the most there is: beyond it a point would explode.
    c = max(c, vec3(0.0));
    float most = max(c.r, max(c.g, c.b));
    c *= min(1.0, 0.985 / max(most, 1e-6));
    return c / (1.0 - min(most, 0.985));
}
vec3 apart(vec3 c) {
    return vec3(dot(c, vec3(0.25, 0.5, 0.25)), dot(c, vec3(0.5, 0.0, -0.5)), dot(c, vec3(-0.25, 0.5, -0.25)));
}
vec3 together(vec3 c) { return vec3(c.x + c.y - c.z, c.x + c.z, c.x - c.y - c.z); }

// The past, read with a sharp filter: read plainly, it would blur a little
// more every time the camera moves (Catmull-Rom in nine readings).
vec3 of_past(vec2 uv, vec2 size) {
    vec2 at = uv * size, middle = floor(at - 0.5) + 0.5, f = at - middle;
    vec2 w0 = f * (-0.5 + f * (1.0 - 0.5 * f)), w1 = 1.0 + f * f * (-2.5 + 1.5 * f);
    vec2 w2 = f * (0.5 + f * (2.0 - 1.5 * f)), w3 = f * f * (-0.5 + 0.5 * f);
    vec2 w12 = w1 + w2, near = (middle - 1.0) / size, far = (middle + 2.0) / size;
    vec2 inner = (middle + w2 / w12) / size;
    vec2 places[3] = vec2[](near, inner, far), weights[3] = vec2[](w0, w12, w3);
    vec3 total = vec3(0.0);
    for (int x = 0; x < 3; x++)
        for (int y = 0; y < 3; y++)
            total += textureLod(sampler2D(past, smooth_sampler), vec2(places[x].x, places[y].y), 0.0).rgb
                * weights[x].x * weights[y].y;
    return max(total, vec3(0.0));
}

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy), last = textureSize(focused, 0) - 1;
    vec2 size = vec2(last + 1), uv = gl_FragCoord.xy / size;

    // Follows whatever is nearest of what touches this point: an edge takes
    // its smoothness with it.
    float depth = 0.0;
    ivec2 at = here;
    vec3 mean = vec3(0.0), square = vec3(0.0), least = vec3(1e9), most = vec3(-1e9), sum = vec3(0.0);
    float weight = 0.0;
    for (int x = -1; x <= 1; x++)
        for (int y = -1; y <= 1; y++) {
            ivec2 there = clamp(here + ivec2(x, y), ivec2(0), last);
            float d = texelFetch(depths, there, 0).r;
            if (d > depth) { depth = d; at = there; }
            vec3 c = apart(squeezed(texelFetch(focused, there, 0).rgb));
            mean += c;
            square += c * c;
            least = min(least, c);
            most = max(most, c);
            float near = exp(-2.29 * float(x * x + y * y));
            sum += c * near;
            weight += near;
        }
    mean /= 9.0;
    vec3 wide = sqrt(max(square / 9.0 - mean * mean, vec3(0.0)));
    vec3 fresh = apart(squeezed(texelFetch(focused, here, 0).rgb));

    vec3 place = scene_at((vec2(at) + 0.5) / size, depth);
    vec4 a = frame.now * vec4(place, 1.0), b = frame.before * vec4(place, 1.0);
    vec2 old = uv - (a.xy / a.w - b.xy / b.w) * 0.5;
    bool lost = any(lessThan(old, vec2(0.0))) || any(greaterThan(old, vec2(1.0))) || frame.look.y < 0.5;
    if (lost) {
        light = vec4(max(spread(together(sum / weight)), vec3(0.0)), 1.0);
        return;
    }
    vec3 before = apart(squeezed(of_past(old, size)));
    // Standing still there is nothing to let go of: every picture counts.
    float still = 1.0 - smoothstep(0.02, 0.6, length((uv - old) * size));
    vec3 low = max(mean - wide * mix(1.15, 2.6, still), least - 0.12 * still * (most - least));
    vec3 high = min(mean + wide * mix(1.15, 2.6, still), most + 0.12 * still * (most - least));
    vec3 middle = 0.5 * (low + high), half_way = 0.5 * (high - low) + 1e-5, off = before - middle;
    vec3 share = abs(off / half_way);
    float beyond = max(share.x, max(share.y, share.z));
    if (beyond > 1.0) before = middle + off / beyond;

    float part = max(1.0 / (frame.look.y + 1.0), mix(0.085, 0.030, still));
    light = vec4(max(spread(together(mix(before, fresh, part))), vec3(0.0)), 1.0);
}
