// The guard, as anything that reflects him shows him: what each part of him is made of and the
// light he is in. After `common.glsl`. His mesh is `guard.rs`'s, bent by `skin.comp`; rays
// meet it, and where there are none `guard.frag` draws it as the mirror would see it. Both come
// here for what colour he is.

// A corner of him as he is made: where, which way it faces, its place in his skin, what it is
// made of with how open it is to what is round it, and the bones it goes with.
struct Sewn {
    vec3 at;
    uint faces, on, made, which, much;
};
// And as he is in this picture.
struct Bent {
    vec3 at;
    uint faces;
};
layout(set = 0, binding = 47, scalar) readonly buffer GuardMade { Sewn sewn[]; };
#ifdef BENDS
layout(set = 0, binding = 48, scalar) writeonly buffer GuardBent { Bent bent[]; };
#else
layout(set = 0, binding = 48, scalar) readonly buffer GuardBent { Bent bent[]; };
#endif
layout(set = 0, binding = 49, scalar) readonly buffer GuardOrder { uint guard_order[]; };
layout(set = 0, binding = 50, scalar) readonly buffer GuardTold {
    mat4 bones[25];
    vec4 eyes[2];   // where they are, as he is made, and how many corners he has
    vec4 stands[2]; // about his chest and about his knees: where to look round from
} him_told;
layout(set = 0, binding = 51) uniform texture2D guard_maps[9];

// The same as `MADE` in `guard_dress.py`.
const uint HIS_SKIN = 0u, HIS_HAND = 1u, HIS_EYE = 2u, HIS_WOOL = 3u, HIS_LINING = 4u, HIS_SHIRT = 5u, HIS_TIE = 6u, HIS_LEATHER = 7u,
           HIS_PATENT = 8u, HIS_BRASS = 9u, HIS_STEEL = 10u, HIS_GLASS = 11u, HIS_SOLE = 12u, HIS_HORN = 13u, HIS_BULB = 14u;

vec3 faces_so(uint two) {
    vec2 p = unpackSnorm2x16(two);
    vec3 n = vec3(p, 1.0 - abs(p.x) - abs(p.y));
    if (n.z < 0.0) n.xy = (1.0 - abs(n.yx)) * mix(vec2(-1.0), vec2(1.0), greaterThanEqual(n.xy, vec2(0.0)));
    return normalize(n);
}
uint folded_so(vec3 n) {
    n /= abs(n.x) + abs(n.y) + abs(n.z);
    vec2 turned = (1.0 - abs(n.yx)) * mix(vec2(-1.0), vec2(1.0), greaterThanEqual(n.xy, vec2(0.0)));
    return packSnorm2x16(n.z >= 0.0 ? n.xy : turned);
}

#ifndef BENDS

// The light there is round him, as much as falls on something that faces each of the six ways,
// over pi: about his chest and about his knees. `round_him.comp` finds it with rays.
#ifdef LOOKS_ROUND
layout(set = 0, binding = 53, scalar) buffer RoundHim { vec4 round_him[]; };
#else
layout(set = 0, binding = 53, scalar) readonly buffer RoundHim { vec4 round_him[12]; };
#endif
// The two tubes over the basins, from their middle to an end, and what each metre of them
// gives. They are too thin for the rays that look round him to find them.
const vec3 TUBES = vec3(17.68, -8.08, 2.554);
const float TUBE_HALF = 0.60;
const vec3 OF_A_TUBE = vec3(0.86, 1.00, 0.90);

// Some place of him that is seen.
struct Seen {
    vec3 at, rest;  // where it is, and where when he stands as he was made
    vec3 n, smooth_n, along;  // which way it faces, with its pores and without, and where its map goes right
    vec2 on;
    uint made;
    float open, fine;  // how much gets to it of what is round it, and how big a point of the picture is there
};

// How wide a point of the picture is a metre away.
float a_point() {
    return 2.0 / (length(vec3(frame.now[0][0], frame.now[1][0], frame.now[2][0])) * float(textureSize(depths, 0).x));
}

float tuft(vec3 p) {
    vec3 cell = floor(p), part = fract(p);
    part = part * part * (3.0 - 2.0 * part);
    float found = 0.0;
    for (int k = 0; k < 8; k++) {
        vec3 aside = vec3(k & 1, k >> 1 & 1, k >> 2 & 1), at = cell + aside;
        // Mixed as whole numbers (Jarzynski and Olano, 2020): no two cards tell a sine alike.
        uvec3 u = uvec3(ivec3(at) + 32768);
        u = u * 1664525u + 1013904223u;
        u.x += u.y * u.z;
        u.y += u.z * u.x;
        u.z += u.x * u.y;
        u ^= u >> 16u;
        u.x += u.y * u.z;
        vec3 near = mix(1.0 - part, part, aside);
        found += float(u.x >> 8u) / 16777215.0 * near.x * near.y * near.z;
    }
    return found;
}

// What is round him, for what faces that way there.
vec3 light_round(vec3 at, vec3 n) {
    vec3 square = n * n;
    ivec3 which = ivec3(n.x < 0.0 ? 1 : 0, n.y < 0.0 ? 3 : 2, n.z < 0.0 ? 5 : 4);
#ifdef RAYS
    float low = smoothstep(him_told.stands[0].z, him_told.stands[1].z, at.z);
    vec3 above = square.x * round_him[which.x].rgb + square.y * round_him[which.y].rgb + square.z * round_him[which.z].rgb;
    vec3 under = square.x * round_him[which.x + 6].rgb + square.y * round_him[which.y + 6].rgb + square.z * round_him[which.z + 6].rgb;
    return mix(above, under, low);
#else
    // Only the bathroom's mirrors show him: white tiles, a floor of two colours and a ceiling,
    // under its tubes.
    float on = 0.12 + 0.88 * frame.apart.y;
    vec3 tiles = vec3(0.90, 1.00, 0.95) * 0.050 * on;
    float up = n.z < 0.0 ? 0.45 : 0.80;
    return tiles * (square.x + square.y + square.z * up) * mix(0.55, 1.0, smoothstep(0.0, 1.4, at.z)) + vec3(0.0016, 0.0017, 0.0018);
#endif
}

// How much of a light that comes that way a thing sends to whoever looks from `v`, but for its
// colour (GGX). `big`, how wide it is seen.
float shone(vec3 n, vec3 v, vec3 l, float rough, float big) {
    vec3 h = normalize(l + v);
    float nh = max(dot(n, h), 0.0), nl = max(dot(n, l), 0.0), nv = max(dot(n, v), 0.02);
    float a = clamp(rough * rough, 0.002, 1.0), wide = min(a + 0.5 * big, 1.0), d = nh * nh * (wide * wide - 1.0) + 1.0;
    float k = 0.5 * a;
    return min(a * a / (PI * d * d) * 0.25 * nl / max((nl * (1.0 - k) + k) * (nv * (1.0 - k) + k), 1e-3), 60.0);
}

// Whether anything of him is between a place of him and a light that way: the peak over his eyes,
// his chin over his neck, an arm over his side.
float past_himself(vec3 at, vec3 n, vec3 l, float far) {
#ifdef RAYS
    rayQueryEXT ray;
    rayQueryInitializeEXT(ray, all_of_it, gl_RayFlagsOpaqueEXT | gl_RayFlagsTerminateOnFirstHitEXT, HIM, at + n * 0.0025 + l * 0.0015, 0.0, l, far);
    while (rayQueryProceedEXT(ray)) {}
    return rayQueryGetIntersectionTypeEXT(ray, true) == gl_RayQueryCommittedIntersectionNoneEXT ? 1.0 : 0.0;
#else
    return 1.0;
#endif
}

// What he is made of, there.
struct Cloth {
    vec3 colour, shine;
    float rough, thin, nap;  // how much light goes through it, and how much of a nap it has
};

// A wide cylinder's worth of threads, over and under: what wool is woven of, seen from near.
float woven(vec3 p, float fine) {
    const float THREAD = 0.00115;
    float seen = 1.0 - smoothstep(0.35, 1.1, fine / THREAD);
    if (seen <= 0.0) return 0.5;
    // Aslant, as twill goes.
    vec2 on = vec2(p.x + p.y * 0.8, p.z) / THREAD;
    float line = abs(fract(0.5 * (on.x + on.y)) - 0.5) * 2.0;
    return mix(0.5, 0.25 + 0.5 * line + 0.35 * (tuft(p / 0.0007) - 0.5), seen);
}

Cloth made_of(inout Seen seen) {
    Cloth cloth = Cloth(vec3(0.02), vec3(0.04), 0.8, 0.0, 0.0);
    vec3 p = seen.rest;
    if (seen.made <= HIS_HAND) {
        // His skin has its own maps: four thousand points round his head.
        uint which = seen.made == HIS_SKIN ? 0u : seen.on.x >= 1.0 ? 6u : 3u;
        float size = log2(max(seen.fine * (which == 0u ? 6800.0 : 8200.0), 1.0));
        vec2 on = which == 6u ? seen.on - vec2(1.0, 0.0) : seen.on;
        vec4 told = textureLod(sampler2D(guard_maps[nonuniformEXT(which + 2u)], again_sampler), on, size);
        vec3 leans = textureLod(sampler2D(guard_maps[nonuniformEXT(which + 1u)], again_sampler), on, size).xyz * 2.0 - 1.0;
        cloth.colour = textureLod(sampler2D(guard_maps[nonuniformEXT(which)], again_sampler), on, size).rgb;
        // The torch is as yellow as a flame, and in its light a skin that is as red as by day
        // comes out orange: his is that of whoever is awake at this time.
        cloth.colour = mix(cloth.colour, dot(cloth.colour, vec3(0.30, 0.59, 0.11)) * vec3(1.06, 0.99, 0.95), 0.34);
        seen.n = normalize(seen.along * leans.x + cross(seen.smooth_n, seen.along) * leans.y + seen.smooth_n * leans.z);
        cloth.rough = told.r;
        cloth.thin = told.g;
        cloth.shine = vec3(0.028) * (1.0 - 0.6 * told.b);
        cloth.nap = -told.a;
        return cloth;
    }
    float big = tuft(p / 0.045), small = tuft(p / 0.0065);
    if (seen.made == HIS_EYE) {
        // From its middle: the hole, its colour in threads, a dark rim, and the white, that isn't.
        vec3 middle = him_told.eyes[p.x < 0.0 ? 0 : 1].xyz, way = normalize(p - middle);
        float off = degrees(acos(clamp(way.y, -1.0, 1.0))), turn = atan(way.z, way.x);
        vec3 iris = mix(vec3(0.060, 0.075, 0.080), vec3(0.17, 0.19, 0.17), tuft(vec3(turn * 9.0, off * 0.35, 1.0)) * smoothstep(23.0, 12.0, off));
        iris = mix(iris, vec3(0.13, 0.085, 0.040), smoothstep(14.0, 10.0, off) * 0.6);
        iris *= 1.0 - 0.75 * smoothstep(19.5, 23.0, off);
        vec3 white = vec3(0.50, 0.44, 0.40) * (1.0 - 0.10 * tuft(p / 0.003));
        // Redder towards its corners.
        white = mix(white, vec3(0.42, 0.20, 0.16), smoothstep(0.55, 1.0, abs(way.x)) * 0.55);
        cloth.colour = mix(iris, white, smoothstep(22.0, 24.5, off));
        cloth.colour *= smoothstep(8.6, 9.8, off);
        // The lid over it keeps most of the light from its upper half.
        cloth.colour *= 1.0 - 0.72 * smoothstep(-0.10, 0.42, way.z);
        // What shines in it is a lamp as small as a pinhead: from afar it takes a whole point of
        // the picture, or it would come and go as he moves.
        cloth.shine = vec3(0.034);
        cloth.rough = clamp(0.05 + 90.0 * seen.fine, 0.05, 0.24);
        return cloth;
    }
    if (seen.made == HIS_LINING && p.y > 0.170 && p.z > 1.56 && p.z < 1.65) {
        // His lashes: there is nothing else of that there.
        cloth.colour = vec3(0.012, 0.009, 0.007);
        cloth.shine = vec3(0.02);
        return cloth;
    }
    if (seen.made == HIS_WOOL || seen.made == HIS_LINING) {
        float thread = woven(p, seen.fine);
        cloth.colour = vec3(0.0165, 0.0215, 0.0385) * (0.55 + 0.9 * thread) * (0.80 + 0.40 * big);
        // Lighter where it has been brushed against for years: its edges, the elbows, the cuffs.
        cloth.colour = mix(cloth.colour, vec3(0.040, 0.044, 0.055), 0.30 * smoothstep(0.55, 0.80, big * 0.6 + small * 0.4));
        if (seen.made == HIS_LINING) cloth.colour *= 0.55;
        cloth.shine = vec3(0.020);
        cloth.rough = 0.82;
        cloth.nap = seen.made == HIS_WOOL ? 1.0 : 0.3;
        // Cloth is never as smooth as its mesh.
        float bumps = 1.0 - smoothstep(0.4, 1.6, seen.fine / 0.0022);
        vec3 lean = vec3(tuft(p / 0.0022), tuft(p / 0.0022 + 17.0), tuft(p / 0.0022 + 43.0)) - 0.5;
        seen.n = normalize(seen.n + lean * 0.34 * bumps);
    } else if (seen.made == HIS_SHIRT) {
        cloth.colour = vec3(0.50, 0.52, 0.55) * (0.94 + 0.08 * big);
        cloth.rough = 0.70;
        cloth.thin = 0.12;
    } else if (seen.made == HIS_TIE) {
        float line = smoothstep(0.25, 0.75, abs(fract((p.x + p.z) / 0.0016) - 0.5) * 2.0);
        cloth.colour = vec3(0.010, 0.012, 0.018) * mix(1.0, 0.7 + 0.6 * line, 1.0 - smoothstep(0.3, 1.0, seen.fine / 0.0016));
        cloth.shine = vec3(0.045);
        cloth.rough = 0.46;
    } else if (seen.made == HIS_LEATHER || seen.made == HIS_PATENT) {
        float scuffs = smoothstep(0.62, 0.86, tuft(p * vec3(40.0, 260.0, 260.0)));
        bool belt = seen.made == HIS_LEATHER;
        cloth.colour = belt ? vec3(0.030, 0.0155, 0.0085) * (0.7 + 0.6 * big) : vec3(0.0050);
        cloth.colour = mix(cloth.colour, belt ? vec3(0.070, 0.040, 0.022) : vec3(0.016), scuffs * 0.35);
        cloth.shine = vec3(0.045);
        // His shoes have walked a lot since they were polished; the peak of his cap, less.
        float worn = p.z < 0.3 ? 0.16 : 0.0;
        cloth.rough = (belt ? 0.40 : 0.16 + worn) + 0.16 * small * (belt ? 1.0 : 0.6) + 0.14 * scuffs;
    } else if (seen.made == HIS_BRASS || seen.made == HIS_STEEL) {
        float dull = smoothstep(0.35, 0.80, small * 0.55 + big * 0.45) * (1.0 - 0.5 * seen.open);
        bool brass = seen.made == HIS_BRASS;
        cloth.colour = vec3(0.004);
        cloth.shine = brass ? mix(vec3(0.86, 0.60, 0.25), vec3(0.34, 0.20, 0.075), dull) : mix(vec3(0.56, 0.56, 0.54), vec3(0.30, 0.29, 0.27), dull);
        cloth.rough = (brass ? 0.17 : 0.24) + 0.24 * dull + 0.05 * tuft(p / 0.0009);
    } else if (seen.made == HIS_GLASS) {
        cloth.colour = vec3(0.02);
        cloth.shine = vec3(0.05);
        cloth.rough = 0.05;
    } else if (seen.made == HIS_BULB) {
        cloth.colour = vec3(0.6);
    } else {
        // Rubber, and the horn of the switch.
        cloth.colour = vec3(0.012, 0.011, 0.010) * (0.7 + 0.6 * small);
        cloth.rough = seen.made == HIS_HORN ? 0.35 : 0.65;
    }
    return cloth;
}

// What falls on him from one place, and what he sends of it. In skin light gets in, goes a
// little way and comes out red, so its shadows have a soft and red edge.
vec3 of_a_light(Seen seen, Cloth cloth, vec3 v, vec3 l, vec3 light, float big) {
    float lit = dot(seen.n, l), smooth_lit = dot(seen.smooth_n, l);
    vec3 falls;
    if (seen.made <= HIS_HAND) {
        // Without rays nothing says that his head is before the lamp, and as much red as that
        // would be all over his face and his ears.
#ifdef RAYS
        const vec3 IN = vec3(0.24, 0.14, 0.09);
        const float THROUGH = 0.14;
#else
        const vec3 IN = vec3(0.17, 0.11, 0.08);
        const float THROUGH = 0.08;
#endif
        falls = clamp((mix(vec3(lit), vec3(smooth_lit), vec3(0.65, 0.35, 0.20)) + IN) / (1.0 + IN), 0.0, 1.0);
        falls *= mix(vec3(1.0), falls, 0.35);
        // Through an ear, or the side of a nose.
        falls += vec3(0.85, 0.16, 0.06) * cloth.thin * THROUGH * smoothstep(0.25, -0.75, smooth_lit);
    } else falls = vec3(max(lit, 0.0) + cloth.thin * 0.4 * max(-lit, 0.0));
    vec3 h = normalize(l + v);
    vec3 sends = cloth.shine + (1.0 - cloth.shine) * pow(1.0 - max(dot(v, h), 0.0), 5.0) * (1.0 - cloth.rough);
    vec3 found = cloth.colour * falls / PI + sends * shone(seen.n, v, l, cloth.rough, big);
    // The nap of the wool catches what comes from behind it.
    if (cloth.nap > 0.0) found += vec3(0.030, 0.033, 0.042) * cloth.nap * pow(1.0 - max(dot(seen.smooth_n, v), 0.0), 3.0) * clamp(lit * 0.7 + 0.3, 0.0, 1.0) / PI;
    return found * light;
}

// All he sends that way. `mirror`, the plane of the one he is before, if he is seen in one: the
// torch's light comes back to him off it. `sends`, how much of what comes to him off somewhere
// else he sends on as it is: his buttons, his eyes and the peak of his cap.
vec3 of_him(Seen seen, vec3 v, vec4 mirror, out vec3 sends, out vec3 faces) {
    Cloth cloth = made_of(seen);
    faces = seen.n;
    if (seen.made == HIS_PATENT) {
        // It has been wiped every night: as flat as a mirror, a lamp in it was a line drawn on it.
        // And it is only a little off flat: more, and the lamp was a scrawl.
        vec3 on = seen.rest * 55.0;
        faces = normalize(faces + 0.030 * (vec3(tuft(on), tuft(on + 7.3), tuft(on + 13.9)) - 0.5));
    }
    bool skin = seen.made <= HIS_HAND;
    float open = seen.open * (skin ? mix(0.55, 1.0, -cloth.nap) : 1.0);
    if (skin) cloth.nap = 0.0;
    float across = max(dot(seen.n, v), 0.0), edge = pow(1.0 - across, 5.0);
    sends = (cloth.shine + (1.0 - cloth.shine) * edge * (1.0 - cloth.rough)) * mix(0.35, 1.0, open);

    // What there is all round, and what the torch's own light does once it has fallen on a wall.
    // Off a metal it comes back in its shine.
    vec3 from = seen.at + seen.smooth_n * 0.004, soft_n = normalize(mix(seen.n, seen.smooth_n, skin ? 0.6 : 0.0));
    vec3 round_it = light_round(seen.at, soft_n) * open, thrown = bounced(from, soft_n) * mix(0.35, 1.0, open) / PI;
    if (skin) {
        // Into a hollow of his face light also gets through what is round it.
        round_it *= mix(vec3(1.12, 0.98, 0.94), vec3(1.0), open);
        thrown += bounced(from, -soft_n) / PI * vec3(0.30, 0.05, 0.02) * cloth.thin;
    }
    vec3 found = cloth.colour * (round_it + thrown);
    if (cloth.nap > 0.0) found += vec3(0.10, 0.11, 0.14) * cloth.nap * pow(1.0 - across, 3.2) * (light_round(seen.at, -v) * 0.8 + round_it * 0.4) * open;
    // What is too dull to show anything in it still shines.
    float dull = smoothstep(0.18, 0.40, cloth.rough);
    vec3 back = reflect(-v, seen.n);
    found += sends * dull * (light_round(seen.at, back) + bounced(from, back) / PI) * open;
    sends *= 1.0 - dull;

    // The tubes, that are as long as he is wide.
    vec3 to_tubes = TUBES - seen.at;
    if (dot(to_tubes.xy, to_tubes.xy) < 16.0) {
        float strong = 0.50 + 0.50 * frame.apart.y;
        const int PARTS = 4;
        for (int k = 0; k < PARTS; k++) {
            vec3 way = to_tubes + vec3(TUBE_HALF * ((float(k) + 0.5) * 2.0 / float(PARTS) - 1.0), 0.0, 0.0);
            float far = length(way);
            vec3 l = way / far;
            float along = sqrt(max(1.0 - l.x * l.x, 0.0));
            if (dot(seen.smooth_n, l) < -0.5) continue;
            float free = past_himself(seen.at, seen.smooth_n, l, far - 0.1);
#ifndef RAYS
            // The peak of his cap, over his eyes.
            if (skin && seen.made == HIS_SKIN || seen.made == HIS_EYE) free *= mix(1.0, smoothstep(1.648, 1.560, seen.rest.z), smoothstep(0.15, 0.19, seen.rest.y));
            free *= mix(open, 1.0, 0.5);
#endif
            if (free > 0.0)
                found += of_a_light(seen, cloth, v, l, OF_A_TUBE * strong * 1.35 * along / (float(PARTS) * far * far) * free, 0.6 / far);
        }
    }
    // The lamps that change by themselves.
    for (int k = 0; k < 4; k++) {
        vec3 to_lamp, falls = of_the_lamp(k, seen.at, seen.smooth_n, -1.0, to_lamp);
        if (falls.r + falls.g + falls.b > 0.0) found += of_a_light(seen, cloth, v, to_lamp, falls / max(dot(seen.smooth_n, to_lamp), 0.1), 0.05);
    }
    // His own torch, that comes back off the mirror.
    if (dot(mirror.xyz, mirror.xyz) > 0.5) {
        vec3 there = seen.at - 2.0 * (dot(seen.at, mirror.xyz) - mirror.w) * mirror.xyz, l;
        float far, shown;
        vec3 got = torch_open(there, l, far, shown);
        if (got.r + got.g + got.b > 0.0) {
            l = reflect(l, mirror.xyz);
            float to_glass = abs(dot(seen.at, mirror.xyz) - mirror.w) / max(abs(dot(l, mirror.xyz)), 0.05);
            got *= 0.80 * past_himself(seen.at, seen.smooth_n, l, to_glass);
            found += of_a_light(seen, cloth, v, l, got, 2.0 * BULB / far);
        }
    }
    // Not all of it: the lens would hide his coat behind it.
    if (seen.made == HIS_BULB) found += vec3(1.0, 0.80, 0.54) * frame.torch_at.w * 0.30;
    return found;
}

#ifdef RAYS
// Where a ray has met him: which of his triangles, and where in it.
Seen seen_of_him(uint which, vec2 share, vec3 there, float fine) {
    vec3 parts = vec3(1.0 - share.x - share.y, share);
    uvec3 corner = uvec3(guard_order[which * 3u], guard_order[which * 3u + 1u], guard_order[which * 3u + 2u]);
    vec3 n = vec3(0.0), rest = vec3(0.0);
    vec2 on = vec2(0.0), places[3];
    float open = 0.0;
    for (int k = 0; k < 3; k++) {
        Sewn made = sewn[corner[k]];
        n += parts[k] * faces_so(bent[corner[k]].faces);
        rest += parts[k] * made.at;
        places[k] = unpackUnorm2x16(made.on) * 2.0;
        on += parts[k] * places[k];
        open += parts[k] * float(made.made >> 8u & 255u) / 255.0;
    }
    n = normalize(n);
    vec3 one = bent[corner.y].at - bent[corner.x].at, two = bent[corner.z].at - bent[corner.x].at;
    vec2 first = places[1] - places[0], second = places[2] - places[0];
    vec3 along = (one * second.y - two * first.y) * (first.x * second.y - second.x * first.y < 0.0 ? -1.0 : 1.0);
    along -= n * dot(along, n);
    along = dot(along, along) > 1e-16 ? normalize(along) : normalize(cross(n, vec3(0.31, 0.17, 0.94)));
    return Seen(there, rest, n, n, along, on, sewn[corner.x].made & 255u, open, fine);
}
#endif
#endif
