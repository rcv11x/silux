#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// What any lens spills round what shines: the picture, half as big each time,
// and back up again, each size over the one it came from. It is made out of what
// has already settled, so it doesn't boil, and `show.frag` puts a little of it
// over everything.

layout(push_constant, scalar) uniform Glare {
    int from;     // which of the sizes it reads; under nought, the picture itself
    float over;   // going up, how much of what is under it covers; nought, down
} glare;

layout(location = 0) out vec4 light;

vec3 at_size(vec2 uv) {
    if (glare.from < 0) return textureLod(sampler2D(picture, smooth_sampler), uv, 0.0).rgb;
    return textureLod(sampler2D(glares[nonuniformEXT(glare.from)], smooth_sampler), uv, 0.0).rgb;
}

vec2 step_of() {
    return 1.0 / vec2(glare.from < 0 ? textureSize(picture, 0) : textureSize(glares[nonuniformEXT(glare.from)], 0));
}

// The first time, each four count less the brighter they are: one point that
// shines a thousand times more than the rest would be a square that comes and
// goes.
float counts(vec3 c) {
    return glare.from < 0 ? 1.0 / (1.0 + max(c.r, max(c.g, c.b)) * frame.look.x * 0.25) : 1.0;
}

void main() {
    vec2 step = step_of();
    if (glare.over > 0.0) {
        // Up: a tent as wide as three of its points.
        vec2 uv = gl_FragCoord.xy * 0.5 * step;
        vec3 sum = vec3(0.0);
        for (int x = -1; x <= 1; x++)
            for (int y = -1; y <= 1; y++)
                sum += at_size(uv + vec2(x, y) * step) * float((2 - abs(x)) * (2 - abs(y)));
        light = vec4(sum / 16.0 * glare.over, glare.over);
        return;
    }
    // Down: thirteen looks that make five overlapping squares (Jimenez, 2014).
    vec2 uv = gl_FragCoord.xy * 2.0 * step;
    vec3 a = at_size(uv + step * vec2(-2, -2)), b = at_size(uv + step * vec2(0, -2)), c = at_size(uv + step * vec2(2, -2));
    vec3 d = at_size(uv + step * vec2(-2, 0)), e = at_size(uv), f = at_size(uv + step * vec2(2, 0));
    vec3 g = at_size(uv + step * vec2(-2, 2)), h = at_size(uv + step * vec2(0, 2)), i = at_size(uv + step * vec2(2, 2));
    vec3 j = at_size(uv + step * vec2(-1, -1)), k = at_size(uv + step * vec2(1, -1));
    vec3 l = at_size(uv + step * vec2(-1, 1)), m = at_size(uv + step * vec2(1, 1));
    vec3 squares[5] = vec3[]((j + k + l + m) * 0.25, (a + b + d + e) * 0.25, (b + c + e + f) * 0.25,
                             (d + e + g + h) * 0.25, (e + f + h + i) * 0.25);
    vec3 sum = vec3(0.0);
    float weight = 0.0;
    for (int n = 0; n < 5; n++) {
        float w = (n == 0 ? 0.5 : 0.125) * counts(squares[n]);
        sum += squares[n] * w;
        weight += w;
    }
    light = vec4(max(sum / weight, vec3(0.0)), 1.0);
}
