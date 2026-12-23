#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// The samples of each point made one. Each counts less the brighter it is, by
// how it will be seen: joined as light, one that shines a hundred times more
// than the rest takes the whole point, and its edge comes out in steps.

layout(location = 0) out vec4 light;

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy);
    vec3 sum = vec3(0.0);
    float weight = 0.0;
    for (int k = 0; k < 4; k++) {
        vec3 c = texelFetch(samples, here, k).rgb;
        float w = 1.0 / (1.0 + max(c.r, max(c.g, c.b)) * frame.look.x);
        sum += c * w;
        weight += w;
    }
    light = vec4(sum / weight, 1.0);
}
