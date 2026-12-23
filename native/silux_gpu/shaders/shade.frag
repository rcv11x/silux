#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "chance.glsl"
#include "behind.glsl"

// The mirrors of the valves and their leaves of mica shade what is behind them;
// the rest of the glass doesn't.

layout(location = 0) in vec3 at;

void main() {
    float depth = behind();
    if ((shape.flags & 8u) == 0u) {
        float thin, thick;
        silvered(at, thin, thick);
        if (thin < 0.5) discard;
    }
    gl_FragDepth = depth;
}
