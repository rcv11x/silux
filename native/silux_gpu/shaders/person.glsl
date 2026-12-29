// Whoever carries the torch, as a mirror shows them: a cap with its peak, a long coat with its
// shoulders, its lapels and two rows of buttons, and the arm that holds the light, that dazzles
// whoever looks. They are nowhere else, so there are no triangles of them: it is all one
// surface, told by how far from it each place is, and a ray goes along until it touches it.
// After `common.glsl`. With rays or without, it is worked out here: no ray would find them.

// What of them a ray has touched.
const int NOBODY = -1, A_FACE = 0, A_COAT = 1, A_CAP = 2, A_PEAK = 3, A_GLOVE = 4, A_BRASS = 5, A_TORCH = 6;

float ball(vec3 p, vec3 wide) {
    // Not quite how far, but about.
    float k = length(p / wide);
    return k * (k - 1.0) / max(length(p / (wide * wide)), 1e-6);
}
float bar(vec3 p, vec3 a, vec3 b, float from, float to) {
    vec3 along = b - a;
    float share = clamp(dot(p - a, along) / dot(along, along), 0.0, 1.0);
    return length(p - a - along * share) - mix(from, to, share);
}
// One thing and the other, with the seam between them as soft as `k`.
float joined(float a, float b, float k) {
    float h = max(k - abs(a - b), 0.0) / k;
    return min(a, b) - h * h * k * 0.25;
}

// How they stand, told from their eyes by their right, ahead and up: where the hand that holds
// the torch is, which way it points, and how low the ground is.
struct Stands {
    vec3 hand, points;
    float ground;
};

// How far from them a place is, and what of them is the nearest.
float to_them(vec3 p, Stands s, out int what) {
    float beside = abs(p.x);
    // The head, that the collar hides up to the chin.
    float found = joined(ball(p - vec3(0.0, -0.085, 0.004), vec3(0.074, 0.094, 0.112)), ball(p - vec3(0.0, -0.052, -0.066), vec3(0.050, 0.060, 0.054)), 0.03);
    found = joined(found, ball(p - vec3(0.0, 0.010, -0.030), vec3(0.014, 0.022, 0.024)), 0.012);
    found = min(found, bar(p, vec3(0.0, -0.095, -0.08), vec3(0.0, -0.10, -0.20), 0.056, 0.060));
    what = A_FACE;

    // The coat. Shoulders that fall a little, a chest, a waist where its belt is, and from
    // there down its skirt, that opens in folds.
    float coat = joined(bar(vec3(beside, p.yz), vec3(0.0, -0.10, -0.232), vec3(0.168, -0.10, -0.282), 0.074, 0.066),
                        ball(p - vec3(0.0, -0.088, -0.42), vec3(0.182, 0.132, 0.26)), 0.10);
    float down = clamp((-0.60 - p.z) / 0.62, 0.0, 1.0), turn = atan(p.y + 0.09, p.x);
    float folds = (sin(turn * 7.0 + 1.3 * sin(turn * 3.0 + 0.5)) * 0.5 + 0.5) * 0.020 * down;
    vec2 skirt = mix(vec2(0.158, 0.118), vec2(0.215, 0.168), down) + folds;
    float round_it = (length((p.xy + vec2(0.0, 0.09)) / skirt) - 1.0) * min(skirt.x, skirt.y);
    coat = joined(coat, max(round_it * 0.82, max(p.z + 0.56, -1.22 - p.z)), 0.06);
    // Its front laps over, and opens in two lapels with a notch between each and the collar.
    float front = smoothstep(0.02, 0.06, p.y + 0.09);
    float opens = clamp((-0.195 - p.z) / 0.275, 0.0, 1.0), edge = mix(0.116, 0.016, opens);
    float notch = max(0.022 - abs(p.z + 0.272 + 0.30 * (beside - 0.08)), 0.0) * step(0.072, beside);
    float lapel = smoothstep(0.004, -0.004, beside - edge + notch * 1.6) * smoothstep(-0.488, -0.476, p.z) * smoothstep(-0.186, -0.200, p.z);
    lapel *= smoothstep(-0.004, 0.004, beside - mix(0.044, -0.01, opens));
    float lap = smoothstep(-0.004, 0.004, p.x + 0.082) * smoothstep(-0.470, -0.482, p.z);
    coat -= front * (0.0085 * lapel + 0.0060 * lap);
    // The belt, and the pockets with their flaps.
    coat -= 0.0075 * smoothstep(0.026, 0.022, abs(p.z + 0.600));
    coat -= front * 0.0060 * smoothstep(0.004, -0.004, max(abs(beside - 0.115) - 0.052, abs(p.z + 0.760) - 0.020));
    // Creases, under the arms.
    coat += 0.0040 * sin(p.z * 95.0 + 9.0 * p.x + 3.0 * sin(p.y * 40.0)) * smoothstep(0.10, 0.17, beside) * smoothstep(-0.50, -0.42, p.z) * smoothstep(-0.28, -0.36, p.z);
    // The collar, up: it is cold in there at night.
    vec3 neck = p - vec3(0.0, -0.092, -0.182);
    float collar = max(abs(length(neck.xy / vec2(1.0, 1.06)) - 0.083 - 0.12 * neck.z) - 0.007, abs(neck.z) - 0.048 + 0.5 * max(neck.y - 0.045, 0.0));
    coat = min(coat, max(collar, neck.y - 0.074 + beside * 0.25));
    // The arm that hangs, a little bent; and the one that holds the torch.
    const vec3 SHOULDER = vec3(0.196, -0.10, -0.296), ELBOW = vec3(-0.246, -0.125, -0.555);
    float left_arm = joined(bar(p, SHOULDER * vec3(-1.0, 1.0, 1.0), ELBOW, 0.064, 0.052), bar(p, ELBOW, vec3(-0.236, -0.030, -0.780), 0.052, 0.045), 0.03);
    vec3 wrist = s.hand - s.points * 0.105, elbow = mix(SHOULDER, wrist, 0.44) + vec3(0.034, -0.085, -0.185);
    float right_arm = joined(bar(p, SHOULDER, elbow, 0.062, 0.053), bar(p, elbow, wrist, 0.053, 0.046), 0.03);
    coat = joined(coat, min(left_arm, right_arm), 0.030);
    if (coat < found) (found = coat, what = A_COAT);
    // Under it, their trousers.
    float legs = bar(vec3(beside, p.yz), vec3(0.082, -0.10, -1.05), vec3(0.092, -0.10, s.ground + 0.05), 0.076, 0.062);
    if (legs < found) (found = legs, what = A_CAP);

    // Gloves: a hand closed round the torch, with its fingers, and one that hangs open.
    vec3 grip = p - (s.hand - s.points * 0.062);
    float along = dot(grip, s.points), glove = length(vec2(length(grip - s.points * along) - 0.030, along * 0.50)) - 0.019 + 0.0035 * cos(along * 290.0);
    glove = min(glove, joined(ball(p - vec3(-0.232, -0.020, -0.828), vec3(0.026, 0.044, 0.052)), bar(p, vec3(-0.224, 0.004, -0.835), vec3(-0.224, 0.010, -0.905), 0.021, 0.014), 0.02));
    if (glove < found) (found = glove, what = A_GLOVE);
    float torch = min(bar(p, s.hand - s.points * 0.215, s.hand - s.points * 0.030, 0.0185, 0.0185), bar(p, s.hand - s.points * 0.030, s.hand - s.points * 0.004, 0.022, 0.033));
    if (torch < found) (found = torch, what = A_TORCH);

    // The cap: its band, its crown, wider and tilted back, and a peak that comes down over the
    // eyes and leaves the face in the dark.
    vec3 on = p - vec3(0.0, -0.083, 0.083);
    float band = max(abs(length(on.xy * vec2(1.0, 0.86)) - 0.078) - 0.010, abs(on.z - 0.004) - 0.027);
    vec3 up = vec3(on.x, on.y * 0.985 + on.z * 0.17, on.z * 0.985 - on.y * 0.17) - vec3(0.0, 0.010, 0.050);
    float crown = joined(ball(up, vec3(0.128, 0.140, 0.034)), max(length(on.xy * vec2(1.0, 0.88)) - 0.086, abs(on.z - 0.010) - 0.026), 0.028);
    float cap = joined(band, crown, 0.008);
    if (cap < found) (found = cap, what = A_CAP);
    vec3 peak = on - vec3(0.0, 0.074, -0.022);
    // It slopes, and bends down at both sides.
    float leans = peak.z + 0.50 * peak.y + 4.2 * peak.x * peak.x;
    float visor = max(abs(leans) - 0.0030, max(length(vec2(peak.x, (peak.y + 0.010) * 1.12)) - 0.082, -peak.y - 0.012)) * 0.80;
    if (visor < found) (found = visor, what = A_PEAK);

    // Brass: two rows of buttons, the buckle and the badge on the band.
    float row = mod(-p.z - 0.4525, 0.105) - 0.0525, brass = 1e3;
    if (p.y > -0.02 && p.z < -0.50 && p.z > -0.93) brass = max(length(vec2(beside - 0.062, row)) - 0.0105, coat - 0.0045);
    brass = min(brass, max(max(abs(p.x) - 0.024, abs(p.z + 0.600) - 0.019), max(coat - 0.0030, -p.y)));
    brass = min(brass, max(length(vec2(on.x, on.z - 0.008)) - 0.0135, max(band - 0.0035, -on.y)));
    if (brass < found) (found = brass, what = A_BRASS);
    return found;
}

// Over what there is, the lens of their torch: right before them, there is little else one can
// see. `wide`, how big its glass is, and `glares`, how much of its glare there is.
vec4 with_its_lens(vec4 found, vec3 from, vec3 way, float wide, float glares) {
    vec3 lens = frame.torch_at.xyz - from;
    float along = dot(lens, way), aside = length(lens - way * along), straight = max(dot(frame.torch_way.xyz, -way), 0.0);
    if (along > 0.0) {
        float strong = frame.torch_at.w * 0.55 * pow(straight, 24.0) + 0.02 * frame.torch_at.w * straight;
        vec3 light = vec3(1.0, 0.80, 0.54) * strong;
        float disc = 1.0 - smoothstep(wide - 0.002, wide + 0.003, aside);
        // Round it the eye gets nothing but its glare, that thins out little by little.
        found.rgb = mix(found.rgb, light * 3.0 * glares, disc) + light * glares * (0.13 * exp(-aside * 27.0) + 0.018 * exp(-aside * 8.0) + 0.0040 * exp(-aside * 2.2));
        found.a = max(found.a, disc);
    }
    return found;
}

// What the mirror sends of them, that way from there, and how much of what is behind they
// hide. The torch's light gets to them by the mirror too: as much as would get to the place
// they seem to be at.
vec4 whoever_looks(vec3 from, vec3 way) {
    vec3 eye = frame.eye.xyz, ahead = normalize(vec3(frame.torch_way.xy, 0.0) + vec3(1e-5, 0.0, 0.0));
    mat3 told = mat3(vec3(ahead.y, -ahead.x, 0.0), ahead, vec3(0.0, 0.0, 1.0));
    Stands s = Stands((frame.torch_at.xyz - eye) * told, normalize(frame.torch_way.xyz * told), -max(eye.z, 0.6));
    vec3 start = (from - eye) * told, goes = way * told;
    // They are told as if it were in their right hand: in the other, all of them is turned round.
    if (s.hand.x < 0.0) {
        s.hand.x = -s.hand.x;
        s.points.x = -s.points.x;
        start.x = -start.x;
        goes.x = -goes.x;
    }
    vec4 found = vec4(0.0);

    // Only near where they are: a post as wide as they are.
    vec2 off = start.xy + vec2(0.0, 0.03);
    float flat_way = max(dot(goes.xy, goes.xy), 1e-6), nearest = -dot(off, goes.xy) / flat_way;
    vec2 by = off + goes.xy * nearest;
    float half_wide = 0.50 * 0.50 - dot(by, by), gone = 0.0;
    int what = NOBODY;
    if (half_wide > 0.0) {
        float reach = sqrt(half_wide / flat_way), last = nearest + reach;
        gone = max(nearest - reach, 0.0);
        for (int k = 0; k < 72 && gone < last; k++) {
            int touched;
            float free = to_them(start + goes * gone, s, touched);
            if (free < 0.0006 + 0.0004 * gone) {
                what = touched;
                break;
            }
            gone += free * 0.85;
        }
    }
    if (what >= 0) {
        vec3 p = start + goes * gone;
        int unused;
        const vec2 STEP = vec2(1.0, -1.0) * 0.0009;
        vec3 n = normalize(STEP.xyy * to_them(p + STEP.xyy, s, unused) + STEP.yyx * to_them(p + STEP.yyx, s, unused)
                           + STEP.yxy * to_them(p + STEP.yxy, s, unused) + STEP.xxx * to_them(p + STEP.xxx, s, unused));
        // How much of what is round them gets there: hardly any, under an arm.
        float open = clamp(0.25 + 0.75 * to_them(p + n * 0.055, s, unused) / 0.055, 0.0, 1.0);
        vec3 cloth = what == A_FACE ? vec3(0.300, 0.175, 0.115) : what == A_GLOVE ? vec3(0.030, 0.019, 0.012)
            : what == A_CAP ? vec3(0.012, 0.016, 0.027) : vec3(0.016, 0.021, 0.034);
        float shines = what == A_PEAK ? 0.05 : what == A_BRASS || what == A_TORCH ? 0.62 : what == A_GLOVE ? 0.035 : 0.0;
        if (what == A_PEAK || what == A_TORCH) cloth = vec3(0.006);
        if (what == A_BRASS) cloth = vec3(0.10, 0.065, 0.020);
        // Wool, thick and a little worn.
        if (what == A_COAT || what == A_CAP) cloth *= 0.72 + 0.28 * lumps(p / 0.0032) + 0.28 * lumps(p / 0.0011);
        // Where they seem to be, behind the glass: what of the torch comes back to them.
        vec3 seems = eye + normalize(from - eye) * (distance(eye, from) + gone), l;
        float far, shown;
        vec3 got = torch_open(seems, l, far, shown);
        // It comes from ahead and from under the chin, and the peak keeps it from the eyes.
        vec3 to_us = -goes, comes = normalize(to_us + vec3(0.0, 0.0, -0.35));
        float lit = max(dot(n, comes), 0.0) * (what == A_FACE ? 0.30 * smoothstep(0.045, -0.075, p.z) + 0.04 : 0.55);
        // The tube over the basins, over their heads; and the room at their back, that draws
        // them an edge.
        float tube = 0.35 + 0.65 * frame.apart.y, seen = clamp(dot(n, to_us), 0.0, 1.0);
        vec3 of_the_tube = vec3(0.86, 1.00, 0.90) * tube * 0.115 * open;
        vec3 falls = got * lit / PI + of_the_tube * (0.10 + 0.90 * smoothstep(-0.10, 1.0, n.z)) + vec3(0.012, 0.011, 0.010) * open;
        if (what == A_FACE) falls *= mix(0.30, 1.0, smoothstep(0.0, -0.09, p.z));
        found = vec4(cloth * falls, 1.0);
        // Wool has a nap, that catches what comes from behind; and there the tiles are white,
        // and the torch fills the room.
        float edge = pow(1.0 - seen, 2.4);
        vec3 at_their_back = of_the_tube * 0.75 + vec3(0.052, 0.050, 0.042) * open;
        found.rgb += at_their_back * edge * (what == A_FACE ? 0.16 : 0.62) * (0.30 + 0.70 * smoothstep(-0.4, 0.8, n.z + abs(n.x) * 0.6));
        if (shines > 0.0) {
            vec3 back = reflect(goes, n);
            float glint = pow(max(dot(back, normalize(vec3(0.0, 0.55, 0.83))), 0.0), 24.0);
            vec3 tone = what == A_BRASS ? vec3(1.0, 0.72, 0.34) : vec3(1.0);
            found.rgb += shines * tone * (of_the_tube * (0.35 + 7.0 * glint) + got * 0.10 * pow(max(dot(back, to_us), 0.0), 10.0));
        }
        // Where they turn away, some of what is behind: no edge of them ends in steps.
        found.a = smoothstep(0.0, 0.10, seen);
        found.rgb *= found.a;
    }

    return with_its_lens(found, from, way, 0.028, 1.0);
}

// The same, once `guard.rs` has the guard himself: rays find him as they find anything else, and
// without them `guard.frag` has drawn what a mirror shows of him.
layout(constant_id = 1) const bool HIMSELF = true;
layout(set = 0, binding = 52) uniform texture2D guard_seen;
vec4 the_guard(vec3 from, vec3 way) {
    vec4 found = vec4(0.0);
#ifndef RAYS
    found = texelFetch(guard_seen, ivec2(gl_FragCoord.xy), 0);
#endif
    // Less than a camera would get, for his coat to be seen beside it.
    return with_its_lens(found, from, way, 0.0215, 0.08);
}
