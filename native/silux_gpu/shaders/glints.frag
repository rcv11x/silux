#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// What the panes that are in focus reflect of the room, put over the picture. Rays are dear, a
// pane fills the whole of it and it sends back a twelfth of what it gets: they are cast from one
// point of every four (`glass.frag`, with `GLINTS`), and in the next pictures from the others.
// The rest have what is between those that are round them, until their turn comes: `settle.frag`
// joins them all.

layout(location = 0) out vec4 light;

layout(set = 0, binding = 56) uniform texture2D glints;

void main() {
    ivec2 from = ivec2(gl_FragCoord.xy) - turn_of_the_glints(), cell = from >> 1, last = textureSize(glints, 0) - 1;
    vec2 part = 0.5 * vec2(from & 1);
    vec3 found = vec3(0.0);
    for (int k = 0; k < 4; k++) {
        ivec2 aside = ivec2(k & 1, k >> 1);
        vec2 near = mix(1.0 - part, part, vec2(aside));
        float share = near.x * near.y;
        if (share > 0.0) found += texelFetch(glints, clamp(cell + aside, ivec2(0), last), 0).rgb * share;
    }
    // It takes nothing away of what is behind: the pane itself has done it.
    light = vec4(found, 0.0);
}
