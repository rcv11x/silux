// What the programs that draw shapes share.

#include "frame.glsl"

layout(push_constant, scalar) uniform Shape {
    uint sheet;
    uint maps;      // which of the four are there
    uint kind;      // 0 has a sheet, 1 carries it in its corners, 2 is glass
    uint flags;     // 2 a valve, 4 its inside, 8 mica, 16 smoked, 32 a pane, 64 a lit pilot
    vec2 silver;    // between which heights a valve's mirror starts
    mat3 turn;      // from the way its normals are painted to the scene
    mat4 through;   // only for `near.vert`: what it is seen through
} shape;

const vec3 NIGHT = vec3(0.50, 0.66, 1.0);

float over(float value, float low, float high, float soft) {
    return smoothstep(low - soft, low + soft, value) * (1.0 - smoothstep(high - soft, high + soft, value));
}

// The torch's light that gets to a surface off the things it falls on, out of
// the lamps `gather.frag` makes. Each is a little disc, so that it doesn't
// burn what it touches. What is in the way isn't looked at.
vec3 bounced(vec3 at, vec3 n) {
    vec3 found = vec3(0.0);
    for (int k = 0; k < 32; k++) {
        vec4 where = texelFetch(lamps, ivec2(k, 0), 0);
        if (where.w <= 0.0) continue;
        vec3 way = where.xyz - at;
        float far = max(length(way), 1e-4);
        way /= far;
        float in_front = max(dot(n, way), 0.0) * max(dot(texelFetch(lamps, ivec2(k, 1), 0).xyz, -way), 0.0);
        found += texelFetch(lamps, ivec2(k, 2), 0).rgb * in_front / (PI * far * far + where.w);
    }
    return found;
}

// The dark that is left where nothing is.
vec3 dim(vec3 way) {
    return mix(vec3(0.004, 0.005, 0.008), vec3(0.010, 0.011, 0.015), 0.5 + 0.5 * way.z);
}

// The panes in the roof and the high windows behind whoever looks, as
// `room.py` has them, and how far they are. They are in no mirror: Blender
// only shows them to what shines.
vec4 high_windows(vec3 at, vec3 way, float rough) {
    vec4 found = vec4(0.0, 0.0, 0.0, 1e9);
    if (way.z > 0.02) {
        float far = (3.54 - at.z) / way.z;
        vec2 hit = at.xy + way.xy * far;
        float soft = 0.01 + rough * far * 0.55;
        float panes = over(hit.x, -1.53, -0.67, soft) + over(hit.x, -0.43, 0.43, soft)
            + over(hit.x, 0.67, 1.53, soft);
        found = vec4(NIGHT * 0.55 * panes * over(hit.y, -0.30, 1.40, soft), far);
    }
    if (way.y < -0.02) {
        float far = (-3.94 - at.y) / way.y;
        vec2 hit = at.xz + way.xz * far;
        float soft = 0.01 + rough * far * 0.55;
        float panes = over(hit.x, -4.375, -3.625, soft) + over(hit.x, -2.975, -2.225, soft)
            + over(hit.x, -1.575, -0.825, soft) + over(hit.x, -0.175, 0.575, soft);
        found.rgb += NIGHT * 1.5 * panes * over(hit.y, 2.0, 3.15, soft);
        found.a = min(found.a, far);
    }
    return found;
}

// All the windows there are, the ones at the left too, with nothing before them.
vec3 windows(vec3 at, vec3 way, float rough) {
    vec3 found = dim(way) + high_windows(at, way, rough).rgb;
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

// How far from the `n`th mirror's place what it sees that way is, as
// `mirrors.rs` draws it.
float mirror_reach(float n, vec3 way) {
    vec3 across = abs(way);
    float depth = textureLod(samplerCubeArray(mirrored_depth, exact_sampler), vec4(way, n), 0.0).r;
    float ahead = 0.004 / max(depth, 0.0001);
    return ahead * length(way) / max(across.x, max(across.y, across.z));
}

// What the `n`th mirror has where a line from `at` ends. The mirror was drawn
// from somewhere else, so the end is looked for: each try goes as far as the
// thing the one before it found. `gone` is how far it was.
vec4 mirror_seen(float n, vec3 at, vec3 way, float rough, out float gone) {
    vec3 from = at - frame.mirrors[int(n)].xyz;
    float along = dot(from, way), away = dot(from, from);
    float reach = mirror_reach(n, way);
    for (int k = 0; k < 4; k++) {
        gone = max(sqrt(max(along * along - away + reach * reach, 0.0)) - along, 0.0005);
        reach = mirror_reach(n, from + way * gone);
    }
    // As wide as the shine spreads by the time it gets there.
    float wide = max(rough * rough * gone / max(reach, 0.01), 0.004);
    float level = log2(wide * 256.0 * 1.3);
    return textureLod(samplerCubeArray(mirrored, smooth_sampler), vec4(from + way * gone, n), level);
}

// What a polished thing sees round it, out of the mirrors nearest to it.
vec3 around(vec3 at, vec3 way, float rough) {
    int count = int(frame.mirrors[0].w);
    if (count == 0) return windows(at, way, rough);
    vec4 high = high_windows(at, way, rough);
    vec3 dark = dim(way);
    float nearest = 1e9;
    for (int k = 0; k < count; k++) nearest = min(nearest, distance(at, frame.mirrors[k].xyz));
    vec3 found = vec3(0.0);
    float total = 0.0;
    for (int k = 0; k < count; k++) {
        float share = max(1.0 - distance(at, frame.mirrors[k].xyz) / (nearest * 1.6 + 0.01), 0.0);
        if (share <= 0.0) continue;
        share *= share;
        float gone;
        vec4 seen = mirror_seen(float(k), at, way, rough, gone);
        // With another program working on the card, RADV 26.3 now and then
        // leaves part of a mirror spoiled: a point that isn't a number would
        // spread over the picture.
        if (any(isnan(seen)) || any(isinf(seen))) seen = vec4(0.0);
        float empty = 1.0 - min(seen.a, 1.0);
        // A window is seen when the mirror found nothing before it.
        float open = max(smoothstep(high.a - 0.6, high.a - 0.2, gone), empty);
        found += share * (seen.rgb + high.rgb * open + dark * empty);
        total += share;
    }
    return found / total;
}
