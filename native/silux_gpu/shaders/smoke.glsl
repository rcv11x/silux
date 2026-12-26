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
    float wide = 0.025 + told.z * high + 0.10 * smoothstep(top - 0.6, top, high) * min(told.x * 0.25, 1.0);
    vec2 leans = 0.09 * high * vec2(sin(high * 2.3 - told.x * 0.7), cos(high * 1.9 - told.x * 0.6));
    float off = length(from.xy - leans) / wide;
    if (off > 2.2) return 0.0;
    vec3 rolls = vec3(from.xy, from.z - told.x * 0.34) * 6.5;
    float torn = smoothstep(0.20, 0.90, 0.6 * puffs(rolls) + 0.4 * puffs(rolls * 2.3 + 5.0));
    float body = exp(-off * off) * (1.0 - smoothstep(top - 0.35, top + 0.10, high));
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
