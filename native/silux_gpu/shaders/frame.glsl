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
    vec4 mirrors[12]; // where each was drawn from; with the first, how many there are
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

// Where in the scene a point of the picture is.
vec3 scene_at(vec2 uv, float depth) {
    vec4 at = frame.back * vec4(uv * 2.0 - 1.0, max(depth, 1e-6), 1.0);
    return at.xyz / at.w;
}

// Even noise that a few pictures in a row average out (Jimenez, 2014).
float noise_at(vec2 point) {
    point += 5.588238 * mod(frame.lens.z, 64.0);
    return fract(52.9829189 * fract(dot(point, vec2(0.06711056, 0.00583715))));
}

float in_the_torch(vec3 at, int wide) {
    vec4 where = frame.lit * vec4(at, 1.0);
    if (where.w <= 0.0) return 0.0;
    vec3 on = where.xyz / where.w;
    vec2 uv = on.xy * 0.5 + 0.5;
    if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) return 0.0;
    // A bulb of two centimetres leaves a soft edge.
    float total = 0.0, step = 1.6 / frame.look.z;
    for (int x = -wide; x <= wide; x++)
        for (int y = -wide; y <= wide; y++)
            total += textureLod(sampler2DShadow(shadow_map, shadow_sampler),
                                vec3(uv + vec2(x, y) * step, on.z), 0.0);
    return total / float((2 * wide + 1) * (2 * wide + 1));
}

// The torch's light that gets to a point, before it falls on anything.
vec3 torch_light(vec3 at, int wide, out vec3 to_torch, out float far) {
    vec3 way = frame.torch_at.xyz - at;
    far = length(way);
    to_torch = way / far;
    float turned = dot(-to_torch, frame.torch_way.xyz);
    float spot = smoothstep(0.0, 1.0, (turned - frame.torch_cone.x) * frame.torch_cone.y);
    float spill = smoothstep(0.0, 1.0, (turned - frame.torch_cone.z) * frame.torch_cone.w);
    float share = spot + spill * frame.torch_way.w;
    if (share <= 0.0) return vec3(0.0);
    return vec3(1.0, 0.80, 0.56) * frame.torch_at.w * share / (far * far) * in_the_torch(at, wide);
}
