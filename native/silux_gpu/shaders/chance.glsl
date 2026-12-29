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

// From nought to one, how much of what is that big is seen from here.
float told_from(float point, float size) {
    return 1.0 - smoothstep(0.35, 0.95, point / size);
}

// Where a finger has been: an oval with its ridges, one here and there. `on`, along the surface,
// in metres; and how big a point of the picture is there.
float fingers(vec2 on, float point) {
    vec2 cell = floor(on / 0.042);
    float one = fract(sin(dot(cell, vec2(12.9898, 78.233))) * 43758.5453), other = fract(one * 57.31), third = fract(one * 131.7);
    if (one > 0.20) return 0.0;
    vec2 off = on - (cell + 0.32 + 0.36 * vec2(other, third)) * 0.042;
    float turn = 6.2832 * third;
    off = mat2(cos(turn), sin(turn), -sin(turn), cos(turn)) * off;
    // Pressed more in its middle than at its edge; and some slid as they were taken away.
    float slid = one > 0.13 ? 1.0 + 1.1 * smoothstep(-0.002, 0.010, off.y) : 1.0;
    float inside = 1.0 - smoothstep(0.45, 1.0, length(off / vec2(0.0064, 0.0090 * slid)));
    if (inside <= 0.0) return 0.0;
    // They go round a point that isn't its middle, and none is a perfect ring.
    float round_it = length((off + vec2(0.0, 0.0021)) * vec2(1.0, 0.74)) + 0.0007 * lumps(vec3(off / 0.0031, one));
    float ridges = 0.5 + 0.5 * sin(6.2832 * round_it / 0.00052);
    float uneven = mix(0.45, 1.0, smoothstep(0.25, 0.70, lumps(vec3(off / 0.0052, other * 9.0))));
    return inside * mix(0.5, ridges, told_from(point, 0.00052)) * uneven;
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
