// What the rays are cast from and what comes back, shared by the steps that do it:
// `cast.frag` casts them, `steady.frag` joins them with the ones before and
// `clean.frag` with the ones beside. `case.frag` leaves what they need.

// Of each sample of a point: what the torch would give it with nothing in the
// way, how much of what it reflects it sends on, and which way it faces with how
// rough it is. And how far it is.
layout(set = 0, binding = 34) uniform texture2DMS torch_samples;
layout(set = 0, binding = 35) uniform texture2DMS shine_samples;
layout(set = 0, binding = 36) uniform texture2DMS facing_samples;
layout(set = 0, binding = 37) uniform texture2DMS depth_samples;
// Two of each: what is reflected with how far it is, and how much of the torch's
// bulb is seen. As they are cast; those of the picture before this one, joined
// with the ones before it; the same with this one's; and clean.
layout(set = 0, binding = 38) uniform texture2D cast_now[2];
layout(set = 0, binding = 39) uniform texture2D cast_before[2];
layout(set = 0, binding = 40) uniform texture2D cast_steady[2];
layout(set = 0, binding = 41) uniform texture2D cast_clean[2];

// A way in two numbers, and back (Meyer and others, 2010).
vec2 folded(vec3 n) {
    n /= abs(n.x) + abs(n.y) + abs(n.z);
    vec2 turned = (1.0 - abs(n.yx)) * mix(vec2(-1.0), vec2(1.0), greaterThanEqual(n.xy, vec2(0.0)));
    return n.z >= 0.0 ? n.xy : turned;
}
vec3 unfolded(vec2 p) {
    vec3 n = vec3(p, 1.0 - abs(p.x) - abs(p.y));
    if (n.z < 0.0) n.xy = (1.0 - abs(n.yx)) * mix(vec2(-1.0), vec2(1.0), greaterThanEqual(n.xy, vec2(0.0)));
    return normalize(n);
}

// The first sample of a point, which is the one the rays are cast from.
struct Spot {
    vec3 at;
    float far;   // along the way one looks; nought, where there is nothing
    vec3 n;
    float rough;
};

Spot spot_at(ivec2 here) {
    Spot found;
    ivec2 size = textureSize(depth_samples);
    float depth = texelFetch(depth_samples, here, 0).r;
    vec4 facing = texelFetch(facing_samples, here, 0);
    found.at = scene_at((vec2(here) + 0.5) / vec2(size), depth);
    found.far = depth > 0.0 ? frame.lens.w / depth : 0.0;
    found.n = unfolded(facing.xy);
    found.rough = facing.z;
    return found;
}

// How much two of them are of the same thing: on the same plane, and facing the
// same way.
float alike(Spot one, Spot other) {
    if (other.far <= 0.0) return 0.0;
    float apart = abs(dot(other.at - one.at, one.n)) / (0.004 * one.far + 0.0006);
    return exp(-apart * apart) * smoothstep(0.80, 0.97, dot(one.n, other.n));
}

// Joined as light, one that shines a hundred times more than the rest would take
// it all: each counts by how it will be seen.
vec3 held(vec3 light) {
    light *= frame.look.x;
    return light / (1.0 + max(light.r, max(light.g, light.b)));
}
vec3 let_go(vec3 light) {
    return light / max(1.0 - max(light.r, max(light.g, light.b)), 0.004) / frame.look.x;
}
