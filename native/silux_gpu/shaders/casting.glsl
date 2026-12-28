// What is asked of the rays at a point of the picture, by the two programs that do it:
// `cast.frag`, at all of them, and `blurred.comp`, at one of every two.

// What is duller than this shows what it reflects so blurred that it is looked for from one
// point of every two, and in the next picture from the others: `steady.frag` puts together those
// beside each and those of before.
const float BLURRED = 0.30;

// Four numbers for each point that fill it evenly with those round it, and never
// come back from one picture to the next (Jimenez, 2014; Roberts, 2018).
vec4 chances(ivec2 here) {
    vec2 p = vec2(here) + 0.5;
    vec4 first = fract(52.9829189 * fract(vec4(dot(p, vec2(0.06711056, 0.00583715)),
                                               dot(p.yx + 23.0, vec2(0.06711056, 0.00583715)),
                                               dot(p + 71.0, vec2(0.06711056, 0.00583715)),
                                               dot(p.yx + 137.0, vec2(0.06711056, 0.00583715)))));
    return fract(first + mod(frame.lens.z, 4096.0) * vec4(0.7548776662, 0.5698402910, 0.8191725134, 0.6710436067));
}

// The first sample of a point; nought in how far it is, with nothing there.
Spot spot_of(ivec2 here) {
    float depth = texelFetch(depth_samples, here, 0).r;
    vec4 facing = texelFetch(facing_samples, here, 0);
    if (depth <= 0.0) return Spot(vec3(0.0), 0.0, vec3(0.0, 0.0, 1.0), facing.z);
    return Spot(scene_at((vec2(here) + 0.5) / vec2(textureSize(depth_samples)), depth), frame.lens.w / depth,
                unfolded(facing.xy), facing.z);
}

// From a hair over it: how far it is comes with an error that grows with it.
vec3 over(Spot spot) {
    return spot.at + spot.n * (0.0004 + 0.0004 * spot.far);
}

// Whether there is anything to look for: of what it reflects, and of what bounces.
float sent_of(vec3 shine) {
    return max(shine.r, max(shine.g, shine.b));
}
const float LEAST_SENT = 0.0015;
bool gets_some(vec3 bounces) {
    return max(bounces.r, max(bounces.g, bounces.b)) * frame.look.x > 0.0008;
}

// Whether enough of the torch's light would get there to look for what is in its way.
bool gets_torch(vec3 torch) {
    return max(torch.r, max(torch.g, torch.b)) * frame.look.x > 0.0003;
}

// How much of its bulb is seen from there, and how far what hides it is.
vec2 bulb_from(vec3 from, vec4 chance) {
    vec3 way = normalize(frame.torch_at.xyz - from);
    vec3 side = normalize(cross(way, abs(way.z) < 0.9 ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0)));
    vec2 on = sqrt(chance.x) * BULB * vec2(cos(2.0 * PI * chance.y), sin(2.0 * PI * chance.y));
    vec3 to = frame.torch_at.xyz + side * on.x + cross(way, side) * on.y - from;
    float away = length(to);
    // The torch itself is about as deep as that.
    float hidden = hidden_at(from, to / away, away - 0.03);
    return hidden > 0.0 ? vec2(0.0, hidden) : vec2(1.0, 0.0);
}

// Whether a place was all in the light or all in the dark in the picture before, and so was all
// there was round it: no edge of a shadow is near, and one point of every four will tell of the
// rest. `steady.frag` leaves a whole one or a nought only where those beside it agree.
bool is_calm(Spot spot) {
    if (frame.look.y < 4.0) return false;
    vec4 was = frame.before * vec4(spot.at, 1.0);
    if (was.w <= 0.0) return false;
    vec2 size = vec2(textureSize(cast_before[1], 0)), on = (was.xy / was.w * 0.5 + 0.5) * size;
    const float FAR = 14.0;
    if (any(lessThan(on, vec2(FAR + 3.0))) || any(greaterThan(on, size - FAR - 3.0))) return false;
    if (abs(texelFetch(cast_before[0], ivec2(on), 0).a - was.w) > 0.06 * was.w + 0.004) return false;
    float least = 1.0, most = 0.0;
    // And a good deal further too: the shade of what is by the torch itself, as a handrail, takes
    // a hand to go from one to the other, and by its two ends hardly any ray is stopped.
    for (int k = 0; k < 9; k++) {
        vec2 aside = k == 8 ? vec2(0.0) : k < 4 ? vec2((k & 1) * 2 - 1, (k >> 1) * 2 - 1) * 3.0
            : (k & 1) == 0 ? vec2(k - 5, 0.0) * FAR : vec2(0.0, k - 6) * FAR;
        vec4 four = textureGather(sampler2D(cast_before[1], exact_sampler), (floor(on) + aside) / size, 0);
        least = min(least, min(min(four.x, four.y), min(four.z, four.w)));
        most = max(most, max(max(four.x, four.y), max(four.z, four.w)));
    }
    return least > 0.999 || most < 0.001;
}

// How much of a place is seen from another of the little lamps `gather.frag` makes: one of
// them, chosen by how much it gives there. What they give is already known, so all that is left
// to chance is what hides them, and what is joined later is only that.
float around_it(Spot spot, vec3 from, vec4 chance) {
    // Going by all of them once: each takes the place of the one there was by its share of all
    // there is so far, and what is left of the chance is as good as another one.
    vec2 chances = fract(chance.zw + chance.yx * 0.5 + vec2(0.31, 0.77));
    float all = 0.0, left = chances.x;
    int which = -1;
    [[dont_unroll]] for (int k = 0; k < LAMPS; k++) {
        // As `bounced` adds them up.
        vec4 where = lamps[k];
        vec3 way = where.xyz - spot.at;
        float far = max(dot(way, way), 1e-8), in_front = max(dot(spot.n, way), 0.0) * max(-dot(lamps[LAMPS + k].xyz, way), 0.0);
        float much = dot(lamps[2 * LAMPS + k].rgb, vec3(0.3, 0.6, 0.1)) * in_front / (far * (PI * far + where.w));
        if (much <= 0.0) continue;
        all += much;
        float share = much / all;
        if (left < share) {
            which = k;
            left /= share;
        } else left = (left - share) / (1.0 - share);
    }
    if (which < 0) return 1.0;
    // Some place of the disc it is.
    vec4 where = lamps[which];
    vec3 faces = lamps[LAMPS + which].xyz;
    vec3 side = normalize(cross(faces, abs(faces.z) < 0.9 ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0)));
    float wide = sqrt(where.w / PI) * sqrt(clamp(left, 0.0, 1.0)), angle = 2.0 * PI * chances.y;
    vec3 to = where.xyz + (side * cos(angle) + cross(faces, side) * sin(angle)) * wide + faces * 0.02 - from;
    float away = length(to);
    // The lamp is in the middle of what it stands for, that may go round a corner.
    float reach = away * 0.94 - 0.02 - 0.25 * sqrt(where.w / PI);
    return reach > 0.01 && is_hidden(from, to / away, reach) ? 0.0 : 1.0;
}

// What it reflects, and how far that is.
vec4 reflected(Spot spot, vec3 from, vec3 shine, vec4 chance) {
    vec3 way = reflect(normalize(spot.at - frame.eye.xyz), spot.n);
    float a = spot.rough * spot.rough, far;
    if (a > 0.0005) {
        // One of the many ways its tiny faces send it. The few that go
        // furthest aside are left out: they are the ones that leave sparks.
        float share = chance.z * 0.90, lean = a * sqrt(share / (1.0 - share)), angle = 2.0 * PI * chance.w;
        vec3 side = normalize(cross(way, abs(way.z) < 0.9 ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0)));
        way = normalize(way + 2.0 * lean * (cos(angle) * side + sin(angle) * cross(way, side)));
    }
    way = normalize(way + spot.n * max(0.02 - dot(way, spot.n), 0.0) * 1.02);
    gone_before = spot.far;
    // In what is dull nobody tells a sharp shade, nor what is seen in what is seen in it.
    carries = sent_of(shine) * mix(1.0, 0.25, smoothstep(0.20, 0.30, spot.rough));
    // A real mirror sends his own torch back to whoever is before it.
    if (spot.rough < 0.02 && shine.g > 0.6) off_mirror = vec4(spot.n, dot(spot.n, spot.at));
    vec3 found = seen_along(from, way, SOLID | CARD | HIM, far);
    // In a mirror he goes with whoever looks, and the rest stays: `settle.frag` has to know.
    if (spot.rough <= 0.0 && met_him) far += OF_HIS_OWN;
    return vec4(capped(found, mix(40.0, 8.0, smoothstep(0.02, 0.12, a))), far);
}
