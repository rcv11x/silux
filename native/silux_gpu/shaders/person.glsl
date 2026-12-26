// Whoever carries the torch, as a mirror shows them: only a shape behind its light. They are
// nowhere else, so a few rounded bars will do: a cap, a head, a uniform and the arm that holds
// it. After `common.glsl`. With rays or without, it is worked out here: no ray would find them.

// How far along a ray a bar with round ends is, or under nought (Quilez).
float meets_a_bar(vec3 from, vec3 way, vec3 a, vec3 b, float r) {
    vec3 along = b - a, off = from - a;
    float aa = dot(along, along), ad = dot(along, way), ao = dot(along, off), dof = dot(way, off), oo = dot(off, off);
    float p = aa - ad * ad, q = aa * dof - ao * ad, c = aa * oo - ao * ao - r * r * aa, h = q * q - p * c;
    if (h < 0.0) return -1.0;
    float gone = (-q - sqrt(h)) / p, up = ao + gone * ad;
    if (up > 0.0 && up < aa) return gone;
    // One of its ends.
    vec3 end = up <= 0.0 ? off : from - b;
    float s = dot(way, end);
    h = s * s - dot(end, end) + r * r;
    return h > 0.0 ? -s - sqrt(h) : -1.0;
}

// What the mirror sends of them, that way from there, and how much of what is behind they
// hide. The torch's light gets to them by the mirror too: as much as would get to the place
// they seem to be at.
vec4 whoever_looks(vec3 from, vec3 way) {
    vec3 eye = frame.eye.xyz, ahead = normalize(vec3(frame.torch_way.xy, 0.0) + vec3(1e-5, 0.0, 0.0));
    vec3 right = vec3(ahead.y, -ahead.x, 0.0), up = vec3(0.0, 0.0, 1.0), body = eye - ahead * 0.09;
    float hips = max(body.z - 0.84, 0.30);
    vec3 parts[20] = vec3[](
        body + up * 0.010, body - up * 0.030, body - up * 0.10, body - up * 0.19,
        body - up * 0.30 - right * 0.145, body - up * 0.30 + right * 0.145,
        body - up * 0.36 - right * 0.050, vec3(body.xy - right.xy * 0.045, hips),
        body - up * 0.36 + right * 0.050, vec3(body.xy + right.xy * 0.045, hips),
        vec3(body.xy - right.xy * 0.085, hips), vec3(body.xy - right.xy * 0.105, 0.05),
        vec3(body.xy + right.xy * 0.085, hips), vec3(body.xy + right.xy * 0.105, 0.05),
        body - up * 0.32 - right * 0.205, body - up * 0.80 - right * 0.250,
        body - up * 0.32 + right * 0.205, body - up * 0.58 + right * 0.265 + ahead * 0.04,
        body - up * 0.58 + right * 0.265 + ahead * 0.04, frame.torch_at.xyz - frame.torch_way.xyz * 0.10);
    const float ROUND[10] = float[](0.092, 0.050, 0.082, 0.120, 0.120, 0.074, 0.074, 0.046, 0.052, 0.040);
    float nearest = 1e9;
    vec3 n = -way;
    int which = -1;
    for (int k = 0; k < 10; k++) {
        float gone = meets_a_bar(from, way, parts[2 * k], parts[2 * k + 1], ROUND[k]);
        if (gone <= 0.0 || gone >= nearest) continue;
        vec3 there = from + way * gone, along = parts[2 * k + 1] - parts[2 * k];
        float share = clamp(dot(there - parts[2 * k], along) / dot(along, along), 0.0, 1.0);
        nearest = gone;
        n = normalize(there - parts[2 * k] - along * share);
        which = k;
    }
    // The cap: flat, with its peak ahead.
    vec3 top = body + up * 0.100, squash = vec3(1.0, 1.0, 2.6), a = (from - top - ahead * 0.02) * squash, b = way * squash;
    float bb = dot(b, b), ab = dot(a, b), h = ab * ab - bb * (dot(a, a) - 0.0186);
    if (h > 0.0) {
        float gone = (-ab - sqrt(h)) / bb;
        if (gone > 0.0 && gone < nearest) (nearest = gone, n = normalize((a + b * gone) * squash), which = 10);
    }
    vec4 found = vec4(0.0);
    if (which >= 0) {
        // Where they seem to be, behind the glass.
        vec3 seems = eye + normalize(from - eye) * (distance(eye, from) + nearest), l;
        float far, shown;
        vec3 got = torch_open(seems, l, far, shown);
        vec3 cloth = which == 0 ? vec3(0.260, 0.150, 0.095) : which == 8 || which == 9 ? vec3(0.010, 0.014, 0.022) : vec3(0.008, 0.012, 0.020);
        // Its light comes from about where the eyes are, so what faces them is lit.
        float lit = max(dot(n, -way), 0.0);
        found = vec4(cloth * (got * lit / PI + vec3(0.012, 0.011, 0.010) * (0.4 + 0.6 * n.z)), 1.0);
    }
    // And, over all of it, its lens: right before them, there is little else one can see.
    vec3 lens = frame.torch_at.xyz - from;
    float along = dot(lens, way), aside = length(lens - way * along), straight = max(dot(frame.torch_way.xyz, -way), 0.0);
    if (along > 0.0) {
        float strong = frame.torch_at.w * 0.55 * pow(straight, 24.0) + 0.02 * frame.torch_at.w * straight;
        vec3 light = vec3(1.0, 0.80, 0.54) * strong;
        float disc = 1.0 - smoothstep(0.026, 0.031, aside);
        found.rgb = mix(found.rgb, light * 3.0, disc) + light * (0.10 * exp(-aside * 26.0) + 0.016 * exp(-aside * 6.0));
        found.a = max(found.a, disc);
    }
    return found;
}
