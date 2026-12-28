#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"
#ifdef RAYS
#include "cast.glsl"
#endif

// The samples of each point made one. Each counts less the brighter it is, by
// how it will be seen: joined as light, one that shines a hundred times more
// than the rest takes the whole point, and its edge comes out in steps.

layout(location = 0) out vec4 light;

#ifdef RAYS
// The point beside this one whose rays were cast from the surface a sample is
// of: at an edge, the point's own are only from one of the two.
ivec2 cast_for(ivec2 here, int k, float first) {
    float far = texelFetch(depth_samples, here, k).r;
    if (k == 0 || abs(far - first) <= 0.03 * max(far, first)) return here;
    ivec2 best = here, last = textureSize(depth_samples) - 1;
    float least = abs(far - first);
    const ivec2 BESIDE[8] = ivec2[](ivec2(1, 0), ivec2(-1, 0), ivec2(0, 1), ivec2(0, -1),
                                    ivec2(1, 1), ivec2(-1, 1), ivec2(1, -1), ivec2(-1, -1));
    for (int n = 0; n < 8; n++) {
        ivec2 there = clamp(here + BESIDE[n], ivec2(0), last);
        float off = abs(far - texelFetch(depth_samples, there, 0).r);
        if (off < least) {
            least = off;
            best = there;
        }
    }
    return best;
}
#endif

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy);
    vec4 sum = vec4(0.0);
    float weight = 0.0;
    int many = textureSamples(samples);
#ifdef RAYS
    float first = texelFetch(depth_samples, here, 0).r;
    // Within a shape all of them are the same one, that was worked out once, and so is all else
    // there is of it: nearly everywhere the first will do.
    vec4 one = texelFetch(samples, here, 0);
    bool alike = true;
    for (int k = 1; k < many && alike; k++) alike = texelFetch(samples, here, k) == one;
    if (alike && texelFetch(torch_samples, here, many - 1).rgb == texelFetch(torch_samples, here, 0).rgb) many = 1;
#endif
    for (int k = 0; k < many; k++) {
        vec4 c = texelFetch(samples, here, k);
#ifdef RAYS
        vec3 torch = texelFetch(torch_samples, here, k).rgb, shine = texelFetch(shine_samples, here, k).rgb;
        vec3 bounces = texelFetch(bounced_samples, here, k).rgb;
        if (torch.r + torch.g + torch.b + shine.r + shine.g + shine.b + bounces.r + bounces.g + bounces.b > 0.0) {
            ivec2 there = cast_for(here, k, first);
            c.rgb += torch * texelFetch(cast_clean[1], there, 0).r + shine * texelFetch(cast_clean[0], there, 0).rgb
                + bounces * texelFetch(cast_clean[2], there, 0).r;
        }
#endif
        float w = 1.0 / (1.0 + max(c.r, max(c.g, c.b)) * frame.look.x);
        sum += c * w;
        weight += w;
    }
    // How much of the point it covers is only looked at when it goes over
    // something: the glass that is in focus.
    light = sum / weight;
}
