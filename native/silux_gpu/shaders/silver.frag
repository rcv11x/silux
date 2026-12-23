#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "chance.glsl"

// Only how far a valve's mirror is: where the glass is one, nothing behind it
// is seen, and the lens has to know. It ends as raggedly as it is painted.

layout(location = 0) in vec3 at;

void main() {
    // In focus it is all drawn after the lens (see `glass.frag`): until then
    // what is behind has its own haze and its own blur, up to the very edge.
    float away = frame.lens.w / gl_FragCoord.z;
    if ((shape.flags & 256u) == 0u && abs(away - frame.lens.x) / away * frame.lens.y <= 2.0) discard;
    float thin, thick;
    silvered(at, thin, thick);
    if (thin < 0.6) discard;
}
