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
// And the light that would come to it off what the torch falls on, with nothing in the way.
layout(set = 0, binding = 55) uniform texture2DMS bounced_samples;
// Three of each: what is reflected with how far it is, how much of the torch's
// bulb is seen, and how much of what bounces. As they are cast, and before the last, from
// where; those of the picture before this one, joined with the ones before it; the same
// with this one's; and clean.
layout(set = 0, binding = 38) uniform texture2D cast_now[4];
layout(set = 0, binding = 39) uniform texture2D cast_before[3];
layout(set = 0, binding = 40) uniform texture2D cast_steady[3];
layout(set = 0, binding = 41) uniform texture2D cast_clean[3];

// What is added to how far the guard is when a mirror shows him: no ray goes as far.
const float OF_HIS_OWN = 64.0;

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

// What the rays are cast from: the first sample of a point.
struct Spot {
    vec3 at;
    float far;   // along the way one looks; nought, where there is nothing
    vec3 n;
    float rough;
};

// From the eye to each corner of the picture, a metre ahead: what is anywhere in it
// comes out of these, that `look_out` works out once.
vec3 to_first, across_it, down_it;
void look_out() {
    vec2 size = vec2(textureSize(cast_now[2], 0));
    to_first = scene_at(vec2(0.0), frame.lens.w) - frame.eye.xyz;
    across_it = (scene_at(vec2(1.0, 0.0), frame.lens.w) - frame.eye.xyz - to_first) / size.x;
    down_it = (scene_at(vec2(0.0, 1.0), frame.lens.w) - frame.eye.xyz - to_first) / size.y;
}

// As `cast.frag` leaves it.
Spot spot_at(ivec2 here) {
    vec4 told = texelFetch(cast_now[2], here, 0);
    vec2 on = vec2(here) + 0.5;
    return Spot(frame.eye.xyz + (to_first + across_it * on.x + down_it * on.y) * told.x, told.x, unfolded(told.yz), told.w);
}

// How much two of them are of the same thing: on the same plane, and facing the
// same way.
float alike(Spot one, Spot other) {
    if (other.far <= 0.0) return 0.0;
    float apart = abs(dot(other.at - one.at, one.n)) / (0.004 * one.far + 0.0006);
    return exp(-apart * apart) * smoothstep(0.80, 0.97, dot(one.n, other.n));
}

// Joined as light, one that shines a hundred times more than the rest would take
// it all: each counts by how it will be seen, but up to `ROOM` times what is white. With
// less, a bank of valves in a dull brass counted as any other wall, and went out.
const float ROOM = 10.0;
vec3 held(vec3 light) {
    light *= frame.look.x;
    return light / (1.0 + max(light.r, max(light.g, light.b)) / ROOM);
}
vec3 let_go(vec3 light) {
    return light / max(1.0 - max(light.r, max(light.g, light.b)) / ROOM, 0.004) / frame.look.x;
}
