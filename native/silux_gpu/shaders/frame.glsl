// What every program is told of the picture, and where everything is.

#extension GL_EXT_scalar_block_layout : require
#extension GL_EXT_nonuniform_qualifier : require
#extension GL_EXT_samplerless_texture_functions : require

const float PI = 3.14159265;

layout(set = 0, binding = 0, scalar) uniform Frame {
    mat4 seen;        // from the scene to the picture, moved less than a point
    mat4 back;        // and from the picture to the scene
    mat4 now;         // the same as `seen`, without being moved
    mat4 before;      // that of the picture before this one
    mat4 lit;         // from the scene to the torch's shadow map
    vec4 eye;
    vec4 torch_at;    // and its strength, in watts per steradian
    vec4 torch_way;   // and what share of it spills round the spot
    vec4 torch_cone;  // spot: cosine of its half, softness; spill: the same
    vec4 look;        // exposure, pictures since the last cut, shadow map's side, air
    vec4 lens;        // how far it is focused, points of blur, the picture's number, the nearest seen
    vec4 mirrors[16]; // where each was drawn from; with the first, how many see it all, and with
                      // the second, how many come after them and only see the room
} frame;

layout(set = 0, binding = 1) uniform sampler smooth_sampler;
layout(set = 0, binding = 2) uniform samplerShadow shadow_sampler;
layout(set = 0, binding = 3) uniform texture2D shadow_map;
layout(set = 0, binding = 4) uniform texture3D tones;
layout(set = 0, binding = 5) uniform texture2D picture;   // this one's light
// Four to a sheet: still, diffuse, shine and normal.
layout(set = 0, binding = 6) uniform texture2D sheets[16];
layout(set = 0, binding = 7) uniform texture2D depths;
layout(set = 0, binding = 8) uniform texture2D past;      // the one before, settled
layout(set = 0, binding = 9) uniform texture2D settled;   // this one, settled
layout(set = 0, binding = 10) uniform texture2D focused;  // through the lens, with the panes over it
layout(set = 0, binding = 11) uniform texture2D blurry;   // half way there
// What is seen all round from each of `mirrors`, and how far it is.
layout(set = 0, binding = 12) uniform textureCubeArray mirrored;
layout(set = 0, binding = 13) uniform textureCubeArray mirrored_depth;
layout(set = 0, binding = 14) uniform sampler exact_sampler;
// What the torch falls on sends on: what of it, and the lamps made out of it.
layout(set = 0, binding = 15) uniform texture2D thrown;
layout(set = 0, binding = 16) uniform texture2D lamps;
// This picture's light, before `join.frag` makes one of the samples of a point.
layout(set = 0, binding = 17) uniform texture2DMS samples;

// Where in the scene a point of the picture is.
vec3 scene_at(vec2 uv, float depth) {
    vec4 at = frame.back * vec4(uv * 2.0 - 1.0, max(depth, 1e-6), 1.0);
    return at.xyz / at.w;
}

// How far a point of the picture is along the way one looks, which is how a
// lens counts it.
float away_at(ivec2 at) {
    return frame.lens.w / max(texelFetch(depths, clamp(at, ivec2(0), textureSize(depths, 0) - 1), 0).r, 1e-5);
}

// The same for a point of the picture at half its size: the nearest of four.
float half_away(ivec2 at) {
    at *= 2;
    return min(min(away_at(at), away_at(at + ivec2(1, 0))), min(away_at(at + ivec2(0, 1)), away_at(at + 1)));
}

// Half as wide as the disc something that far spreads into, in points.
const float MOST_BLUR = 34.0;
float disc_of(float far) {
    return min(abs(far - frame.lens.x) / max(far, 0.02) * frame.lens.y, MOST_BLUR);
}

// Even noise that a few pictures in a row average out (Jimenez, 2014).
float noise_at(vec2 point) {
    point += 5.588238 * mod(frame.lens.z, 64.0);
    return fract(52.9829189 * fract(dot(point, vec2(0.06711056, 0.00583715))));
}

// The torch's bulb and its mirror, from their middle to their edge, in metres.
const float BULB = 0.020;

// A place in a disc, evenly spread: `k` of `count`, all turned by `chance`.
vec2 in_disc(int k, int count, float chance) {
    float angle = (float(k) + chance * 7.0) * 2.39996323 + chance * 2.0 * PI;
    return sqrt((float(k) + 0.5) / float(count)) * vec2(cos(angle), sin(angle));
}

// How much of the bulb is seen from a point. With `chance` under nought, only
// whether its middle is; if not, it is what turns the places looked at.
float in_the_torch(vec3 at, float chance) {
    vec4 where = frame.lit * vec4(at, 1.0);
    if (where.w <= 0.0) return 0.0;
    vec3 on = where.xyz / where.w;
    vec2 uv = on.xy * 0.5 + 0.5;
    if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) return 0.0;
    if (chance < 0.0) return textureLod(sampler2DShadow(shadow_map, shadow_sampler), vec3(uv, on.z), 0.0);
    // Of the map, how much a metre takes up a metre away from the torch.
    float metre = 0.5 * length(vec3(frame.lit[0][0], frame.lit[1][0], frame.lit[2][0]));
    float here = where.w, near = frame.lit[3][2];
    // What is in the way: only what is in the cone from here to the bulb.
    const int LOOKS = 10;
    float sum = 0.0, count = 0.0;
    for (int k = 0; k < LOOKS; k++) {
        vec2 aside = in_disc(k, LOOKS, chance) * BULB * metre / here;
        float ahead = near / max(textureLod(sampler2D(shadow_map, exact_sampler), uv + aside, 0.0).r, 1e-5);
        float gap = here - ahead;
        if (gap > 0.0015 && length(aside) * ahead / metre < BULB * gap / here + 0.0004) {
            sum += ahead;
            count += 1.0;
        }
    }
    // Never finer than the map can tell: its points would show as teeth.
    float least = 2.2 / frame.look.z, wide = least;
    if (count > 0.0) {
        float ahead = sum / count;
        wide = max(BULB * (here - ahead) / (here * ahead) * metre, least);
    }
    const int TRIES = 12;
    float total = 0.0;
    for (int k = 0; k < TRIES; k++)
        total += textureLod(sampler2DShadow(shadow_map, shadow_sampler),
                            vec3(uv + in_disc(k, TRIES, chance) * wide, on.z), 0.0);
    return total / float(TRIES);
}

// How much of a cone of light gets `aside` from its middle, `ahead` of it. Its
// edge is as soft as the lamp has it, and the bulb's size on top of that.
float in_cone(float ahead, float aside, vec2 cone) {
    float inner = cone.x + 1.0 / cone.y;
    float far = ahead * sqrt(1.0 / (cone.x * cone.x) - 1.0);
    float full = ahead * sqrt(1.0 / (inner * inner) - 1.0);
    float half_wide = 0.5 * length(vec2(far - full, 2.236 * BULB)), middle = 0.5 * (far + full);
    return 1.0 - smoothstep(middle - half_wide, middle + half_wide, aside);
}

// The torch's light that gets to a point, before it falls on anything. `shown`,
// how much of it a polished thing reflects: its spot does; of what spills round
// it, only the little its lens shows, as `room.torch` has it.
vec3 torch_light(vec3 at, float chance, out vec3 to_torch, out float far, out float shown) {
    vec3 way = frame.torch_at.xyz - at;
    far = length(way);
    to_torch = way / far;
    shown = 0.0;
    float ahead = dot(-way, frame.torch_way.xyz);
    if (ahead <= 0.0) return vec3(0.0);
    float aside = sqrt(max(far * far - ahead * ahead, 0.0));
    float spot = in_cone(ahead, aside, frame.torch_cone.xy);
    float share = spot + in_cone(ahead, aside, frame.torch_cone.zw) * frame.torch_way.w;
    if (share <= 0.0) return vec3(0.0);
    shown = min((spot + 0.0011) / share, 1.0);
    return vec3(1.0, 0.80, 0.56) * frame.torch_at.w * share / (far * far) * in_the_torch(at, chance);
}
