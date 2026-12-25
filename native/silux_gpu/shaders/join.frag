#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// The samples of each point made one. Each counts less the brighter it is, by
// how it will be seen: joined as light, one that shines a hundred times more
// than the rest takes the whole point, and its edge comes out in steps.

layout(location = 0) out vec4 light;

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy);
    vec4 sum = vec4(0.0);
    float weight = 0.0;
    int many = textureSamples(samples);
    for (int k = 0; k < many; k++) {
        vec4 c = texelFetch(samples, here, k);
        float w = 1.0 / (1.0 + max(c.r, max(c.g, c.b)) * frame.look.x);
        sum += c * w;
        weight += w;
    }
    // How much of the point it covers is only looked at when it goes over
    // something: the glass that is in focus.
    light = sum / weight;
}
