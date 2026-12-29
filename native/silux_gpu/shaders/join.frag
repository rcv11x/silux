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
// How far a sample is, and which way it faces.
vec4 face_of(ivec2 here, int k) {
    return vec4(unfolded(texelFetch(facing_samples, here, k).xy), texelFetch(depth_samples, here, k).r);
}

// How little two of them are of the same surface: under one, they may well be.
float unlike(vec4 one, vec4 other) {
    return abs(one.w - other.w) / (0.03 * max(one.w, other.w) + 1e-9) + 8.0 * (1.0 - dot(one.xyz, other.xyz));
}

// The point beside this one whose rays were cast from the surface a sample is
// of: at an edge, the point's own are only from one of the two. The two sides of an edge
// are as far, and only face another way: by how far they are alone, the edge of a thin plate had
// the shade of its side here and there, as beads that ran along it.
ivec2 cast_for(ivec2 here, int k, vec4 first) {
    if (k == 0) return here;
    vec4 mine = face_of(here, k);
    float least = unlike(mine, first);
    if (least <= 1.0) return here;
    ivec2 best = here, last = textureSize(depth_samples) - 1;
    const ivec2 BESIDE[8] = ivec2[](ivec2(1, 0), ivec2(-1, 0), ivec2(0, 1), ivec2(0, -1),
                                    ivec2(1, 1), ivec2(-1, 1), ivec2(1, -1), ivec2(-1, -1));
    for (int n = 0; n < 8; n++) {
        ivec2 there = clamp(here + BESIDE[n], ivec2(0), last);
        float off = unlike(mine, face_of(there, 0));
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
    // Within a shape all of them are the same one, that was worked out once, and so is all else
    // there is of it: nearly everywhere the first will do.
    vec4 one = texelFetch(samples, here, 0);
    bool alike = true;
    for (int k = 1; k < many && alike; k++) alike = texelFetch(samples, here, k) == one;
    if (alike && texelFetch(torch_samples, here, many - 1).rgb == texelFetch(torch_samples, here, 0).rgb) many = 1;
    vec4 first = many > 1 ? face_of(here, 0) : vec4(0.0);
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
