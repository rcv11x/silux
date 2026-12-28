#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// What the panes that are in focus reflect of the room, put over the picture. Rays are dear, a
// pane fills the whole of it and it sends back a twelfth of what it gets: they are cast from one
// point of every four (`glass.frag`, with `GLINTS`), and in the next pictures from the others:
// `settle.frag` joins them all.

layout(location = 0) out vec4 light;

layout(set = 0, binding = 56) uniform texture2D glints;

vec3 glint(vec2 at) {
    return textureLod(sampler2D(glints, smooth_sampler), at / vec2(textureSize(glints, 0)), 0.0).rgb;
}

void main() {
    // Every point has as much of those that are round it, also the ones a ray was cast from: with
    // what was found in one and what there is between two in the next, an edge would go in steps.
    // A smooth curve over sixteen of them (a cubic B-spline), in four readings.
    vec2 on = 0.5 * (gl_FragCoord.xy - 0.5 - vec2(turn_of_the_glints())), base = floor(on), f = on - base, g = 1.0 - f;
    vec2 w0 = g * g * g / 6.0, w1 = (4.0 - 6.0 * f * f + 3.0 * f * f * f) / 6.0, w3 = f * f * f / 6.0;
    vec2 low = w0 + w1, high = 1.0 - low;
    vec2 first = base - 0.5 + w1 / low, last = base + 1.5 + w3 / high;
    vec3 found = low.y * (low.x * glint(first) + high.x * glint(vec2(last.x, first.y)))
        + high.y * (low.x * glint(vec2(first.x, last.y)) + high.x * glint(last));
    // It takes nothing away of what is behind: the pane itself has done it.
    light = vec4(as_light(found), 0.0);
}
