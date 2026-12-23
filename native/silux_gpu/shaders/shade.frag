#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "chance.glsl"

// The mirrors of the valves and their leaves of mica shade what is behind them;
// the rest of the glass doesn't. For the depth, see `shadow.frag`.

layout(location = 0) in vec3 at;

layout(depth_less) out float gl_FragDepth;

void main() {
    if ((shape.flags & 8u) == 0u) {
        float thin, thick;
        silvered(at, thin, thick);
        if (thin < 0.5) discard;
    }
    gl_FragDepth = gl_FragCoord.z * 0.999999;
}
