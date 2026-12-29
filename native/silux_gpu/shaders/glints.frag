#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// What the panes reflect of the room, put over the picture. Rays are dear, a pane fills the whole
// of it and it sends back a twelfth of what it gets: they are cast from one point of every four
// (`glass.frag`, with `GLINTS`), and in the next pictures from the others, and `kept.frag` puts
// together those of each point.

layout(location = 0) out vec4 light;

layout(set = 0, binding = 63) uniform texture2D kept_now;

void main() {
    vec4 found = texelFetch(kept_now, ivec2(gl_FragCoord.xy), 0);
    if (found.a <= 0.0) discard;
    // It takes nothing away of what is behind: the pane itself has done it.
    light = vec4(as_light(found.rgb), 0.0);
}
