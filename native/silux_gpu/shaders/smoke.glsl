// The smoke of what has burnt, in columns that go up from their foot: see `mishaps.rs`.
// `air.frag` works out what light comes from it, and `mist.frag`, what it hides.

// As `lumps` in `chance.glsl`, with one draw of chance to each corner shared out
// among its three ways: it is looked up forty times to each point, and nobody
// sees which wisp is where.
float puffs(vec3 p) {
    vec3 cell = floor(p), f = p - cell;
    f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    uvec3 first = uvec3(ivec3(cell)) * APART;
    float found = 0.0;
    for (int k = 0; k < 8; k++) {
        uvec3 which = uvec3(k & 1, (k >> 1) & 1, (k >> 2) & 1);
        uint got = drawn(first + which * APART);
        vec3 slope = vec3(uvec3(got, got >> 10u, got >> 20u) & 1023u) / 511.5 - 1.0;
        vec3 c = vec3(which), w = mix(1.0 - f, f, c);
        found += w.x * w.y * w.z * dot(slope, p - cell - c);
    }
    return found * 0.95 + 0.5;
}

// How thick one of the columns is there: wider the higher it is, leaning one way and the
// other, and in rolls that come apart.
float smoke_at(int k, vec3 at) {
    vec4 foot = frame.smoke[k], told = frame.risen[k];
    vec3 from = at - foot.xyz;
    // It slows down as it cools, and spreads under where it stops.
    float top = told.y * (1.0 - exp(-told.x * 0.75)), high = max(from.z, 0.0);
    // What doesn't get a metre high, as the steam of a cup, is the same and smaller.
    float small_one = min(told.y, 1.0);
    // It leaves what burns as a thread, and a hand over it begins to roll.
    float rolls = smoothstep(0.04, 0.45, high / small_one);
    float wide = 0.014 + told.z * high * mix(0.45, 1.0, rolls) + 0.10 * small_one * smoothstep(top - 0.6 * small_one, top, high) * min(told.x * 0.25, 1.0);
    vec2 leans = 0.09 * high * vec2(sin(high * 2.3 - told.x * 0.7), cos(high * 1.9 - told.x * 0.6));
    float off = length(from.xy - leans) / wide;
    if (off > 2.2) return 0.0;
    // Its rolls are longer than wide, as what goes up is. The small ones are looked up aside by
    // what the big ones say, and so they curl round them, and it is threads and not a cloud.
    vec3 there = vec3(from.xy - leans, (from.z - told.x * 0.34 * small_one) * 0.55) * 6.0 / small_one;
    float big = puffs(there), small = puffs(there * 2.7 + (big - 0.5) * vec3(3.4, -2.6, 2.2) + 5.0);
    // The longer ago it left, the more of it has gone: at last there are only its threads.
    float gone = clamp(high / max(top, 0.10), 0.0, 1.0), least = mix(0.30, 0.53, gone);
    float torn = mix(1.0, smoothstep(least, least + 0.26, 0.52 * big + 0.48 * small), rolls);
    float body = exp(-1.2 * off * off) * (1.0 - smoothstep(top - 0.35 * small_one, top + 0.10 * small_one, high));
    return foot.w * body * torn * 1.1 / (wide + 0.06);
}

// From where to where that way goes through one of the columns, before `far`: nothing of
// it if the second isn't further than the first.
vec2 through_smoke(int k, vec3 way, float far) {
    vec4 foot = frame.smoke[k], told = frame.risen[k];
    if (foot.w <= 0.0) return vec2(0.0);
    vec3 eye = frame.eye.xyz;
    float level = max(dot(way.xy, way.xy), 1e-4);
    float widest = 0.30 + (2.2 * told.z + 0.13) * told.y;
    float middle = dot(foot.xy - eye.xy, way.xy) / level;
    vec2 aside = eye.xy + way.xy * middle - foot.xy;
    float room = widest * widest - dot(aside, aside);
    if (room <= 0.0) return vec2(0.0);
    vec2 both = middle + vec2(-1.0, 1.0) * sqrt(room / level);
    // And between its foot and its top.
    if (abs(way.z) > 1e-4) {
        vec2 ends = (vec2(foot.z - 0.03, foot.z + told.y + 0.10) - eye.z) / way.z;
        both.x = max(both.x, min(ends.x, ends.y));
        both.y = min(both.y, max(ends.x, ends.y));
    }
    return vec2(max(both.x, 0.10), min(both.y, far));
}
