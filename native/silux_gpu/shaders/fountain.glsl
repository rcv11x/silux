// The water of the fountain: its waves, what is seen at the bottom of it and what its lamps
// send through it to the walls. After `common.glsl` and `chance.glsl`; where it is comes in
// `frame.pool` and `frame.falls` (`plan.py`, `museum.rs`).

// How deep it is, and how high its bowl is over it.
const float DEEP = 0.46, BOWL = 0.30;
// The lamps at its bottom: how many, how far from the middle, how high over the bottom and
// what each gives, in watts per steradian (`courtyard.py`).
const float LAMPS_ROUND = 8.0, LAMPS_FAR = 2.62, LAMPS_HIGH = 0.12;
const vec3 LAMPS_GIVE = vec3(1.0, 0.74, 0.48) * 0.40;
// What is left of what crosses that much water, there and back.
const vec3 OF_WATER = vec3(0.60, 0.83, 0.80);

// How it slopes: slow and barely, as with no wind.
vec2 slope(vec2 on, float now) {
    const vec4 WAVES[5] = vec4[](vec4(2.1, 0.9, 1.1, 0.0026), vec4(-1.3, 2.7, 1.4, 0.0024), vec4(4.9, -3.1, 2.0, 0.0022),
                                 vec4(9.7, 8.4, 3.3, 0.0016), vec4(-17.0, 11.0, 4.4, 0.0015));
    vec2 found = vec2(0.0);
    for (int k = 0; k < 5; k++)
        found += WAVES[k].xy / length(WAVES[k].xy) * WAVES[k].w * cos(dot(WAVES[k].xy, on) + WAVES[k].z * now);
    // The rings of the drop that falls from the skylight: those of the last one and what is
    // left of the one before.
    if (frame.drip.w > 0.0) {
        vec2 off = on - frame.drip.xy;
        float away = max(length(off), 1e-3), since = mod(now - frame.drip.z, frame.drip.w);
        for (int k = 0; k < 2; k++, since += frame.drip.w) {
            float behind = 0.52 * since - away, wide = 0.055 + 0.075 * since;
            float high = 0.085 * exp(-0.62 * since) / (1.0 + 2.2 * away) * smoothstep(0.0, 0.05, since);
            found += off / away * high * exp(-behind * behind / (wide * wide)) * sin(behind * (52.0 / (1.0 + 0.5 * since)));
        }
    }
    vec2 off = on - frame.pool.xy;
    // The blow of the case that breaks over it, at the end: a ring that opens from under it
    // as fast as the glass flies, and behind it the water all in ripples.
    if (frame.typing.y > 0.0) {
        float away = max(length(off), 1e-3), behind = 0.9 + 6.5 * frame.typing.y - away;
        float high = 0.30 * exp(-behind * behind / 0.030) + 0.055 * smoothstep(0.0, 0.25, behind) * exp(-0.8 * max(behind, 0.0));
        float round_it = atan(off.y, off.x);
        found += off / away * high * sin(behind * 34.0 + 0.9 * sin(round_it * 7.0 + 1.0) + 0.5 * sin(round_it * 17.0));
    }
    // Where threads of water fall, rings that never stop: those of the two nearest.
    float turn = 2.0 * PI / max(frame.falls.z, 1.0), place = atan(off.y, off.x) / turn - frame.falls.w;
    if (frame.falls.z > 0.0 && abs(length(off) - frame.falls.y) < 1.3)
        for (int k = 0; k < 2; k++) {
            float angle = (floor(place) + float(k) + frame.falls.w) * turn;
            vec2 from = off - frame.falls.y * vec2(cos(angle), sin(angle));
            float away = max(length(from), 1e-3);
            float high = 0.050 * exp(-2.6 * away) * smoothstep(0.0, 0.03, away) * smoothstep(1.2, 0.8, away);
            found += from / away * high * cos(away * 46.0 - now * 17.0 + angle * 5.0);
        }
    return found;
}

// The same in the bowl, that all the threads of the drum keep moving.
vec2 slope_in_the_bowl(vec2 on, float now) {
    vec2 off = on - frame.pool.xy;
    float far = max(length(off), 1e-3), round_it = atan(off.y, off.x);
    vec2 out_way = off / far, aside = vec2(-out_way.y, out_way.x);
    return out_way * 0.020 * cos(far * 41.0 - now * 15.0 + 1.3 * sin(round_it * 10.0))
        + aside * 0.012 * cos(round_it * 20.0 + far * 17.0 - now * 9.0);
}

// What falls on a place of the bottom, or on the wall of the pool, of its two nearest lamps.
vec3 from_its_lamps(vec2 off, float high) {
    float turn = 2.0 * PI / LAMPS_ROUND, place = atan(off.y, off.x) / turn - 0.5;
    vec3 found = vec3(0.0);
    for (int k = 0; k < 2; k++) {
        float angle = (floor(place) + float(k) + 0.5) * turn, up = LAMPS_HIGH - high;
        vec2 aside = off - LAMPS_FAR * vec2(cos(angle), sin(angle));
        float away = dot(aside, aside) + up * up + 0.004;
        found += LAMPS_GIVE * max(up, 0.03) / (away * sqrt(away));
    }
    return found;
}

// What is seen through the water, that slopes like `n`: little tiles with coins on them,
// lit by the lamps there are down there and by what falls on the water, `fell`.
vec3 under_the_water(vec3 at, vec3 v, vec3 n, vec3 fell) {
    vec3 way = refract(-v, n, 1.0 / 1.333);
    float gone = DEEP / max(-way.z, 0.25);
    vec3 there = at + way * gone;
    vec2 off = there.xy - frame.pool.xy;
    float far = length(off), high = 0.0;
    // Past where it ends there is its wall.
    if (far > frame.pool.z) {
        off *= frame.pool.z / far;
        high = min((far - frame.pool.z) * max(-way.z, 0.25) / max(length(way.xy), 0.05), DEEP);
    }
    vec2 cell = off / 0.052, inside = abs(fract(cell) - 0.5);
    float point = max(length(fwidth(there.xy)), 1e-5);
    vec3 chance = hash(vec3(floor(cell), 5.0));
    float told_apart = 1.0 - smoothstep(0.010, 0.030, point);
    float joint = smoothstep(0.44, 0.48, max(inside.x, inside.y)) * told_apart;
    vec3 tile = vec3(0.030, 0.092, 0.098) * mix(1.0, 0.65 + 0.70 * chance.x, told_apart);
    tile = mix(tile, vec3(0.055, 0.062, 0.058), joint);
    // A coin to a hand's breadth, more or less: as big as a point, if it would be smaller.
    vec2 hand = floor(off / 0.13);
    vec3 coin = hash(vec3(hand, 31.0));
    if (coin.z > 0.45 && high <= 0.0) {
        vec2 aside = off - (hand + 0.15 + 0.70 * coin.xy) * 0.13;
        float wide = max(0.0125, point * 0.7), share = min(0.0125 * 0.0125 / (wide * wide), 1.0);
        vec3 metal = coin.z > 0.85 ? vec3(0.52, 0.51, 0.48) : vec3(0.60, 0.33, 0.13);
        tile = mix(tile, metal, share * (1.0 - smoothstep(wide * 0.8, wide * 1.15, length(aside))));
    }
    vec3 lit = from_its_lamps(off, high) / PI + fell * 0.55;
    // What the S gives when it goes white gets to the bottom too.
    vec3 to_the_s = frame.heart[0].xyz - there;
    lit += frame.heart[2].rgb * 0.8 / (PI * dot(to_the_s, to_the_s) + 0.01);
    vec3 found = tile * lit;
    // The lamps themselves, a little blurred by what moves over them.
    float up = gone * (1.0 - LAMPS_HIGH / DEEP), turn = 2.0 * PI / LAMPS_ROUND;
    vec2 at_lamp = (at + way * up).xy - frame.pool.xy;
    float angle = (floor(atan(at_lamp.y, at_lamp.x) / turn) + 0.5) * turn;
    vec2 aside = at_lamp - LAMPS_FAR * vec2(cos(angle), sin(angle));
    found += LAMPS_GIVE * 9.0 * exp(-dot(aside, aside) / 0.0022);
    return found * pow(OF_WATER, vec3(gone / DEEP));
}

// What its lamps send up through the water, on what is over it: its waves gather it here and
// spread it there, and it dances on the walls and under the balcony.
vec3 danced(vec3 at, vec3 n) {
    // Only its slow waves: with the smallest ones too, what is up there would seem to have
    // veins.
    const float STEP = 0.12;
    vec2 off = at.xy - frame.pool.xy;
    float away = length(off);
    if (frame.pool.z <= 0.0 || at.z < frame.pool.w + 0.6 || away < frame.pool.z || away > 12.0) return vec3(0.0);
    // The nearest of the water, or what is seen of it from up there.
    vec3 from = vec3(frame.pool.xy + off / away * (frame.pool.z - 0.55), frame.pool.w) - at;
    float far = length(from), lit = dot(n, from) / far, rises = -from.z / far;
    float sent = smoothstep(0.10, 0.45, rises);
    if (lit <= 0.0 || sent <= 0.0) return vec3(0.0);
    // Each point up there, by its height and its place round it, looks at one of the water.
    vec2 on = frame.pool.xy + off / away * (1.2 + 0.42 * at.z) + vec2(-off.y, off.x) / away * 0.2;
    float now = frame.moon_light.w;
    vec2 here = slope(on, now) * 1.6;
    vec2 aside = (slope(on + vec2(STEP, 0.0), now) * 1.6 - here) / STEP, up = (slope(on + vec2(0.0, STEP), now) * 1.6 - here) / STEP;
    float spread = determinant(mat2(1.0) + 1.1 * far * mat2(aside, up));
    vec3 light = LAMPS_GIVE + frame.heart[2].rgb * 0.05;
    // Lamps a hand wide have no sharp image: where it gathers it is twice as bright, not ten.
    float gathered = 0.30 / sqrt(spread * spread + 0.30);
    return light * (0.95 * lit * sent * gathered / (PI * far * far * 0.35 + 1.0));
}
