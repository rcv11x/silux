// Stains, dust and all that has no two places alike, worked out from where it
// is, as `surfaces.py` does.

// Chance out of whole numbers (PCG in three dimensions: Jarzynski and Olano,
// 2020): with fractions, neighbours come out alike and the dust falls in rows.
vec3 hash(vec3 p) {
    uvec3 v = uvec3(ivec3(floor(p))) * 1664525u + 1013904223u;
    v.x += v.y * v.z;
    v.y += v.z * v.x;
    v.z += v.x * v.y;
    v ^= v >> 16u;
    v.x += v.y * v.z;
    v.y += v.z * v.x;
    v.z += v.x * v.y;
    return vec3(v) / 4294967295.0;
}

// A single draw for a place, at a third of the cost (PCG: O'Neill, 2014). The
// place comes in whole numbers, each already times its own in `APART`.
const uvec3 APART = uvec3(747796405u, 2891336453u, 1664525u);
uint drawn(uvec3 spread) {
    uint v = spread.x + spread.y + spread.z;
    v = ((v >> ((v >> 28u) + 4u)) ^ v) * 277803737u;
    return v ^ (v >> 22u);
}

// Soft lumps from 0 to 1, about one to each unit.
float lumps(vec3 p) {
    vec3 cell = floor(p), f = p - cell;
    f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float found = 0.0;
    for (int k = 0; k < 8; k++) {
        vec3 c = vec3(k & 1, (k >> 1) & 1, (k >> 2) & 1);
        vec3 w = mix(1.0 - f, f, c);
        vec3 slope = hash(cell + c) * 2.0 - 1.0;
        found += w.x * w.y * w.z * dot(slope, p - cell - c);
    }
    return found * 0.95 + 0.5;
}

float cloud(vec3 p, int detail) {
    float found = 0.0, share = 1.0, total = 0.0;
    for (int k = 0; k < detail; k++) {
        found += share * lumps(p);
        total += share;
        share *= 0.55;
        p *= 2.0;
    }
    return found / total;
}

// How far one is, in metres, from the nearest of some lines about that far `apart` that go more
// or less across `way`, as the veins of a stone and the cracks of a wall do: they bend and are
// ragged, and none comes back on itself. And a number of its own to each of them.
vec2 strand(vec3 p, vec3 way, float apart) {
    float slow = cloud(p / (apart * 1.9) + 17.0, 2) - 0.5, ragged = cloud(p / (apart * 0.23) + 5.0, 2) - 0.5;
    float on = dot(p, way) / apart + 1.3 * slow + 0.13 * ragged;
    return vec2(abs(fract(on) - 0.5) * apart, fract(sin(floor(on) * 78.233 + 2.1) * 43758.5453));
}

#ifndef NO_SHAPES
// The mirror inside a valve's top: how much of the glass it covers, brown where
// it is `thin`, and how much of it is silver already.
void silvered(vec3 at, out float thin, out float thick) {
    float tall = shape.silver.y - shape.silver.x;
    float ragged = at.z + (cloud(at / 0.009, 4) - 0.5) * tall * 0.80;
    thin = smoothstep(0.0, 0.6, (ragged - shape.silver.x) / tall);
    thick = smoothstep(0.4, 1.0, (ragged - shape.silver.x) / tall);
}
#endif
