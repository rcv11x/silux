// What every program shares: the picture's data and the maps.

#extension GL_EXT_nonuniform_qualifier : require

const float PI = 3.14159265;

layout(set = 0, binding = 0, scalar) uniform Frame {
    mat4 seen;        // from the scene to the picture
    mat4 lit;         // from the scene to the torch's shadow map
    vec4 eye;
    vec4 torch_at;    // and its strength, in watts per steradian
    vec4 torch_way;   // and what share of it spills round the spot
    vec4 torch_cone;  // spot: cosine of its half, softness; spill: the same
    vec4 look;        // exposure, seconds, the shadow map's side
} frame;

layout(set = 0, binding = 1) uniform sampler smooth_sampler;
layout(set = 0, binding = 2) uniform samplerShadow shadow_sampler;
layout(set = 0, binding = 3) uniform texture2D shadow_map;
layout(set = 0, binding = 4) uniform texture3D tones;
layout(set = 0, binding = 5) uniform texture2D picture;
// Four to a sheet: still, diffuse, shine and normal.
layout(set = 0, binding = 6) uniform texture2D sheets[];

layout(push_constant, scalar) uniform Shape {
    uint sheet;
    uint maps;      // which of the four are there
    uint kind;      // 0 has a sheet, 1 carries it in its corners, 2 is glass
    uint flags;     // 1 its own normals, 2 a valve, 4 its inside, 8 mica, 16 smoked
    vec2 silver;    // between which heights a valve's mirror starts
} shape;

const vec3 NIGHT = vec3(0.50, 0.66, 1.0);

float over(float value, float low, float high, float soft) {
    return smoothstep(low - soft, low + soft, value) * (1.0 - smoothstep(high - soft, high + soft, value));
}

// What a polished thing sees round it: the panes in the roof, the high windows
// behind whoever looks and the ones at the left, as `room.py` has them.
vec3 around(vec3 at, vec3 way, float rough) {
    vec3 found = mix(vec3(0.004, 0.005, 0.008), vec3(0.010, 0.011, 0.015), 0.5 + 0.5 * way.z);
    if (way.z > 0.02) {
        float far = (3.54 - at.z) / way.z;
        vec2 hit = at.xy + way.xy * far;
        float soft = 0.01 + rough * far * 0.55;
        float panes = over(hit.x, -1.53, -0.67, soft) + over(hit.x, -0.43, 0.43, soft)
            + over(hit.x, 0.67, 1.53, soft);
        found += NIGHT * 0.55 * panes * over(hit.y, -0.30, 1.40, soft);
    }
    if (way.y < -0.02) {
        float far = (-3.94 - at.y) / way.y;
        vec2 hit = at.xz + way.xz * far;
        float soft = 0.01 + rough * far * 0.55;
        float panes = over(hit.x, -4.375, -3.625, soft) + over(hit.x, -2.975, -2.225, soft)
            + over(hit.x, -1.575, -0.825, soft) + over(hit.x, -0.175, 0.575, soft);
        found += NIGHT * 1.5 * panes * over(hit.y, 2.0, 3.15, soft);
    }
    if (way.x < -0.02) {
        float far = (-4.6 - at.x) / way.x;
        vec2 hit = at.yz + way.yz * far;
        float soft = 0.01 + rough * far * 0.55;
        float panes = 0.0;
        for (int k = 0; k < 6; k++) {
            float middle = -2.2 + 1.8 * float(k);
            panes += over(hit.x, middle - 0.5, middle + 0.5, soft);
        }
        found += NIGHT * 0.16 * panes * over(hit.y, 0.8, 3.0, soft);
    }
    return found;
}

float in_the_torch(vec3 at) {
    vec4 where = frame.lit * vec4(at, 1.0);
    if (where.w <= 0.0) return 0.0;
    vec3 on = where.xyz / where.w;
    vec2 uv = on.xy * 0.5 + 0.5;
    if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) return 0.0;
    // A bulb of two centimetres leaves a soft edge: wider with the distance.
    float total = 0.0, step = 1.6 / frame.look.z;
    for (int x = -1; x <= 1; x++)
        for (int y = -1; y <= 1; y++)
            total += textureLod(sampler2DShadow(shadow_map, shadow_sampler),
                                vec3(uv + vec2(x, y) * step, on.z), 0.0);
    return total / 9.0;
}

// The torch's light that gets to a point, before it falls on anything.
vec3 torch_light(vec3 at, out vec3 to_torch, out float far) {
    vec3 way = frame.torch_at.xyz - at;
    far = length(way);
    to_torch = way / far;
    float turned = dot(-to_torch, frame.torch_way.xyz);
    float spot = smoothstep(0.0, 1.0, (turned - frame.torch_cone.x) * frame.torch_cone.y);
    float spill = smoothstep(0.0, 1.0, (turned - frame.torch_cone.z) * frame.torch_cone.w);
    float share = spot + spill * frame.torch_way.w;
    if (share <= 0.0) return vec3(0.0);
    return vec3(1.0, 0.80, 0.56) * frame.torch_at.w * share / (far * far) * in_the_torch(at);
}
