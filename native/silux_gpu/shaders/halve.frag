#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// The picture at half its size, for the lens: light, and how far it is. Where
// the four points of one are of different things it takes the ones there are
// more of, never a mix: half a sheet of paper as far as the wall behind it
// would spread over it like the wall does.

layout(location = 0) out vec4 light;

void main() {
    ivec2 at = ivec2(gl_FragCoord.xy) * 2, last = textureSize(picture, 0) - 1;
    vec3 colour[4];
    float far[4], nearest = 1e9;
    for (int k = 0; k < 4; k++) {
        ivec2 there = min(at + ivec2(k & 1, k >> 1), last);
        colour[k] = texelFetch(picture, there, 0).rgb;
        far[k] = away_at(there);
        nearest = min(nearest, far[k]);
    }
    vec4 near = vec4(0.0), rest = vec4(0.0);
    float near_count = 0.0, rest_count = 0.0;
    for (int k = 0; k < 4; k++) {
        if (far[k] < nearest * 1.06) {
            near += vec4(colour[k], far[k]);
            near_count += 1.0;
        } else {
            rest += vec4(colour[k], far[k]);
            rest_count += 1.0;
        }
    }
    light = near_count >= 2.0 ? near / near_count : rest / rest_count;
}
