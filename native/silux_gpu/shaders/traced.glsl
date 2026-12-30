// What a ray sees where it ends: the shape it met, with the light worked out in
// Blender for its corners, the moon and the torch. `common.glsl` includes it.

#include "pilots.glsl"

// What is known of each shape, as `rays.rs` has it.
struct Met {
    uint first;
    uint kind;
    uint flags;
    uint sheet;
    uint maps;
    uint which;
    mat3 turn;
    vec2 silver;
};
// A corner, but for where it is, as `pipeline.rs` reads it.
struct Corner {
    uint normal, normal_up, place, diffuse, shine, still, still_blue;
};

layout(set = 0, binding = 30, scalar) readonly buffer Known { Met known[]; };
layout(set = 0, binding = 31, scalar) readonly buffer Points { vec3 points[]; };
layout(set = 0, binding = 32, scalar) readonly buffer Corners { Corner corners[]; };
layout(set = 0, binding = 33, scalar) readonly buffer Order { uint order[]; };

vec3 straight(vec3 curved) {
    return mix(curved / 12.92, pow((curved + 0.055) / 1.055, vec3(2.4)), greaterThan(curved, vec3(0.04045)));
}

// As `OF_MIRROR` in `grain.glsl`.
const uint A_MIRROR = 28u;

// How big a point of a sheet looks from `far` metres away, as one of its sizes.
float size_from(float far, float per_metre, float side) {
    return log2(max(far * 0.0016 * per_metre * side, 1.0));
}

// As `rays.rs` has him in the list of what there is.
const uint THE_GUARD = 99u;
// The plane of the mirror the ray comes off, if it is one, and how far from the eye that is: the
// guard's own torch comes back to him off it, and his skin has a map for each size.
vec4 off_mirror = vec4(0.0);
float gone_before = 0.0;
bool met_him = false;
// Whether the last thing that was met is a mirror.
bool met_a_mirror = false;
// The most of the torch that brass or steel sends back, seen in something else. What gleams there
// is as thin as the edge of a case, and brighter it would come out in steps and dots.
const float GLEAM = 4.0;
// How much of what the ray finds gets to the eye: in what hardly reflects, neither a second
// reflection nor how sharp a shade is can be told.
float carries = 1.0;

// How far the nearest thing that hides one place from another is, or nought. Of the glass, only
// what no light goes through: the mica in a valve and its mirror. Any of them would do to know
// that it is hidden, but which one is met first isn't always the same one, and how soft its
// shade is comes out of how far it is.
float hidden_at(vec3 from, vec3 way, float most) {
    rayQueryEXT ray;
    rayQueryInitializeEXT(ray, all_of_it, 0u, SOLID | DIM | CARD, from, 0.0, way, most);
    while (rayQueryProceedEXT(ray)) {
        Met met = known[rayQueryGetIntersectionInstanceCustomIndexEXT(ray, false) + rayQueryGetIntersectionGeometryIndexEXT(ray, false)];
        float high = from.z + way.z * rayQueryGetIntersectionTEXT(ray, false);
        // A little up its ragged edge, as `silver.frag` has it.
        if ((met.flags & 8u) != 0u || high > mix(met.silver.x, met.silver.y, 0.36)) rayQueryConfirmIntersectionEXT(ray);
    }
    if (rayQueryGetIntersectionTypeEXT(ray, true) == gl_RayQueryCommittedIntersectionNoneEXT) return 0.0;
    return max(rayQueryGetIntersectionTEXT(ray, true), 1e-4);
}

// Whether something solid hides one place from another: any of what there is will do, and the
// first one that is found ends it.
bool is_hidden(vec3 from, vec3 way, float most) {
    rayQueryEXT ray;
    rayQueryInitializeEXT(ray, all_of_it, gl_RayFlagsOpaqueEXT | gl_RayFlagsTerminateOnFirstHitEXT, SOLID | CARD, from, 0.0, way, most);
    while (rayQueryProceedEXT(ray)) {}
    return rayQueryGetIntersectionTypeEXT(ray, true) != gl_RayQueryCommittedIntersectionNoneEXT;
}

// How much of the light that falls on it the first thing that way sends on, and its colour:
// as `throw.vert` and `throw.frag` have it.
vec3 sent_on(vec3 from, vec3 way) {
    rayQueryEXT ray;
    rayQueryInitializeEXT(ray, all_of_it, gl_RayFlagsOpaqueEXT, SOLID | CARD, from, 0.0, way, 60.0);
    while (rayQueryProceedEXT(ray)) {}
    if (rayQueryGetIntersectionTypeEXT(ray, true) == gl_RayQueryCommittedIntersectionNoneEXT) return vec3(0.0);
    Met met = known[rayQueryGetIntersectionInstanceCustomIndexEXT(ray, true) + rayQueryGetIntersectionGeometryIndexEXT(ray, true)];
    uint at_order = met.first + uint(rayQueryGetIntersectionPrimitiveIndexEXT(ray, true)) * 3u;
    vec2 share = rayQueryGetIntersectionBarycentricsEXT(ray, true), place = vec2(0.0);
    vec3 parts = vec3(1.0 - share.x - share.y, share), found = vec3(0.0);
    for (int k = 0; k < 3; k++) {
        Corner corner = corners[order[at_order + uint(k)]];
        place += parts[k] * unpackUnorm2x16(corner.place);
        found += parts[k] * (pow(unpackUnorm4x8(corner.diffuse).rgb, vec3(2.2)) + 0.5 * pow(unpackUnorm4x8(corner.shine).rgb, vec3(2.2)));
    }
    if (met.kind == 0u && (met.maps & 2u) != 0u) {
        // Each point of this picture is as big as a finger: no need to look any closer.
        found = textureLod(sampler2D(sheets[nonuniformEXT(met.sheet * 4u + 1u)], smooth_sampler), place, 2.0).rgb;
        if ((met.maps & 4u) != 0u)
            found += 0.5 * textureLod(sampler2D(sheets[nonuniformEXT(met.sheet * 4u + 2u)], smooth_sampler), place, 2.0).rgb;
    }
    return found;
}

// What a ray meets. If it is a mirror, `sends` is how much of what comes to it goes on, from
// where and which way; if not, nought. What of the guard shines sends some too.
vec3 met_along(vec3 from, vec3 way, uint what, out float far, out vec3 sends, out vec3 next, out vec3 turned) {
    sends = next = turned = vec3(0.0);
    met_a_mirror = false;
    rayQueryEXT ray;
    rayQueryInitializeEXT(ray, all_of_it, gl_RayFlagsOpaqueEXT, what | LETS_BY, from, 0.0, way, 60.0);
    while (rayQueryProceedEXT(ray)) {}
    far = 60.0;
    if (rayQueryGetIntersectionTypeEXT(ray, true) == gl_RayQueryCommittedIntersectionNoneEXT) {
        // Out of a window there is the sky, with more light low down.
        return NIGHT_SKY * (way.z > 0.0 ? 2.6 : 1.0);
    }
    far = rayQueryGetIntersectionTEXT(ray, true);
    // Many shapes go together in each thing there is: its first one, and which of them.
    Met met = known[rayQueryGetIntersectionInstanceCustomIndexEXT(ray, true) + rayQueryGetIntersectionGeometryIndexEXT(ray, true)];
    uint triangle = uint(rayQueryGetIntersectionPrimitiveIndexEXT(ray, true)), at_order = met.first + triangle * 3u;
    vec2 share = rayQueryGetIntersectionBarycentricsEXT(ray, true);
    if (met.kind == THE_GUARD) {
        met_him = true;
        vec3 there = from + way * far, faces;
        Seen seen = seen_of_him(triangle, share, there, (gone_before + far) * a_point());
        if (dot(seen.n, way) > 0.0) seen.n = seen.smooth_n = -seen.n;
        vec3 found = of_him(seen, -way, off_mirror, sends, faces);
        next = there + seen.smooth_n * 0.003;
        turned = reflect(way, faces);
        return found;
    }
    vec3 parts = vec3(1.0 - share.x - share.y, share), n = vec3(0.0), diffuse = vec3(0.0), still = vec3(0.0), later = vec3(0.0);
    vec4 shine = vec4(0.0);
    vec2 place = vec2(0.0);
    for (int k = 0; k < 3; k++) {
        Corner corner = corners[order[at_order + uint(k)]];
        float part = parts[k];
        n += part * vec3(unpackSnorm2x16(corner.normal), unpackSnorm2x16(corner.normal_up).x);
        vec2 on = unpackUnorm2x16(corner.place);
        place += part * on;
        if ((met.flags & 1024u) != 0u) later += part * shared_light(on);
        diffuse += part * straight(unpackUnorm4x8(corner.diffuse).rgb);
        vec4 polish = unpackUnorm4x8(corner.shine);
        shine += part * vec4(straight(polish.rgb), polish.a);
        vec2 blue = unpackHalf2x16(corner.still_blue);
        float left = (met.flags & 1024u) != 0u ? clouded(blue.y) : 1.0;
        still += part * left * vec3(unpackHalf2x16(corner.still), blue.x);
    }
    n = mat3(rayQueryGetIntersectionObjectToWorldEXT(ray, true)) * n;
    n = normalize(dot(n, n) > 1e-6 ? n : -way);
    if (dot(n, way) > 0.0) n = -n;
    vec3 there = from + way * far;
    if (met.kind == 1u && uint(max(met.turn[2].x, 0.0)) == A_MIRROR) {
        met_a_mirror = true;
        off_mirror = vec4(n, dot(n, there));
        gone_before += far;
        sends = shine.rgb;
        next = there + n * 0.002;
        turned = reflect(way, n);
        return vec3(0.0);
    }
    float level = met.which == 0u ? 1.0 : met.which >= 40u ? frame.apart[met.which & 3u] : frame.levels[met.which & 3u];
    // What gives light looks the same whatever falls on it; the S, as it is at the end.
    if (met.which == 18u) return frame.heart[1].rgb;
    if ((met.flags & 2147483648u) != 0u) return still * of_a_pilot(later, there);
    if ((met.flags & 4096u) != 0u) return still * level * fed(from + way * far) * shelved(there) * drawn_in_the_s(there);
    bool sheet = met.kind == 0u;
    if (sheet && (met.maps & 2u) != 0u)
        diffuse = textureLod(sampler2D(sheets[nonuniformEXT(met.sheet * 4u + 1u)], smooth_sampler), place, 1.0).rgb;
    if ((met.flags & 16384u) != 0u) {
        // Its finish, laid as `case.frag` lays it.
        vec3 across = abs(n), one = vec3(1.0, 0.0, 0.0), other = vec3(0.0, 0.0, 1.0);
        bool flat_one = across.z > max(across.x, across.y);
        if (flat_one) other = vec3(0.0, 1.0, 0.0);
        else if (across.x > across.y) one = vec3(0.0, 1.0, 0.0);
        if (flat_one ? met.turn[1].y > 1.5 : met.turn[1].y == 1.0) {
            vec3 along = one;
            one = other;
            other = along;
        }
        uint which = met.sheet * 2u;
        float side = float(textureSize(finishes[nonuniformEXT(which)], 0).x), per_metre = met.turn[0].x;
        diffuse *= textureLod(sampler2D(finishes[nonuniformEXT(which)], again_sampler),
                              vec2(dot(there, one), dot(there, other)) * per_metre, size_from(far, per_metre, side)).rgb
            * met.turn[1].x;
    }
    vec3 fell = vec3(0.0);
    if ((met.flags & 1024u) != 0u) {
        // On water, what it reflects is most of what is seen: about the sky's.
        fell = still + later * level * shelved(there);
        float lit = dot(n, frame.moon_way.xyz);
        if (lit > 0.0) fell += frame.moon_light.rgb * lit / PI * in_the_moon(there + n * 0.012, -1.0);
        fell *= beside_the_s();
        // And at the end, what the S gives to all there is round it, and the day.
        if (frame.heart[2].r > 0.0) {
            vec3 to_the_s = frame.heart[0].xyz - there;
            float away = dot(to_the_s, to_the_s);
            fell += frame.heart[2].rgb * max(dot(n, to_the_s) / sqrt(away), 0.0) / (PI * (away + 0.3));
        }
        fell += frame.sky.rgb * 0.25;
#ifndef LOOKS_ROUND
        // The lamps that change by themselves.
        if (traces(SHADES_WITHIN))
            for (int k = 0; k < 4; k++) {
                vec3 to_lamp;
                if (frame.lamps[k].light.w >= 0.0) fell += (of_the_lamp(k, there, n, -1.0, to_lamp) / PI + off_the_room(k, there)) * open_to_the_s(there);
            }
#endif
        still = diffuse * fell + shine.rgb * fell * (0.10 + 0.55 * shine.a);
    } else if (sheet && (met.maps & 1u) != 0u) {
        still = textureLod(sampler2D(sheets[nonuniformEXT(met.sheet * 4u)], smooth_sampler), place, 0.0).rgb;
    }
#ifdef LOOKS_ROUND
    return still * fed(there);
#endif
    vec3 l;
    float away, shown, lit;
    vec3 got;
    if (traces(SHADES_WITHIN) && carries > 0.25) {
        // As sharp as what throws them, and not as the map has them.
        got = torch_open(there + n * 0.002, l, away, shown);
        lit = max(dot(n, l), 0.0);
        if (got.r * lit > 0.0 && is_hidden(there + n * (0.0006 + 0.0004 * far), l, away - 0.03)) got = vec3(0.0);
    } else {
        got = torch_light(there + n * 0.002, -1.0, l, away, shown);
        lit = max(dot(n, l), 0.0);
    }
    float rough = max(shine.a, 0.12);
    vec3 gleams = capped(torch_shine(n, -way, l, away, rough) * shine.rgb * shown * got, GLEAM);
    gleams *= held_back(gleams, rough);
    return still * fed(from + way * far) + diffuse / PI * lit * got + gleams;
}

// What is seen that way, and how far the first thing it meets that isn't a mirror is. In a
// mirror there is what it has before it; and with another before that one, each inside the
// other as many times as the level follows a ray.
vec3 seen_along(vec3 from, vec3 way, uint what, out float far) {
    vec3 sends, next, turned, left = vec3(1.0), found = vec3(0.0);
    int most = int(frame.panes.x) >> 8 & 7;
    bool goes_on = true;
    far = 0.0;
    // All that is done with what a ray meets is long: it is asked for from one place only.
    [[dont_unroll]] for (int k = 0; k < most; k++) {
        float gone;
        found += left * met_along(from, way, what, gone, sends, next, turned);
        if (goes_on) far = min(far + gone, 60.0);
        goes_on = goes_on && met_a_mirror;
        left *= sends;
        if (max(left.r, left.g) * carries <= 0.030) break;
        // Off him, he isn't looked for again: he is in his own way.
        if (met_him) what &= ~HIM;
        from = next;
        way = turned;
    }
    return found;
}

// The same for clean glass: always the one way, that has no noise. And how far what it sees is.
float met_far = 0.0;
vec3 traced(vec3 at, vec3 way, vec3 n) {
    gone_before = distance(at, frame.eye.xyz);
    // But in the glass of the S: there one looks at it, and he would be a stain over it.
    return capped(seen_along(at + n * 0.0015, way, of_the_s(at) ? SOLID : SOLID | HIM, met_far), 40.0);
}
