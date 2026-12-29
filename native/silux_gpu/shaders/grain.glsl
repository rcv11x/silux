// What things are made of, seen from near: the chips of a paint, the fibres of a card, the
// hairlines of a steel. The corners of a shape carry its colour, and are too far apart for
// any of it. Worked out from where each point is, so that it has no seams nor repeats; and
// only where a point of the screen is small enough to tell, for the rest not to pay for it.
// After `common.glsl` and `chance.glsl`. `pack_museum.py` says which each is, by its name.

const uint OF_PAINT = 10u, OF_PAPER = 11u, OF_CARTON = 12u, OF_PLASTIC = 13u, OF_METAL = 14u, OF_RUBBER = 15u;
const uint OF_CRUST = 16u, OF_CRUMB = 17u, OF_HAM = 18u, OF_KRAFT = 19u, OF_PINE = 20u, OF_HIDE = 21u, OF_CLOTH = 22u;
const uint OF_STONE = 23u, OF_GLAZE = 24u, OF_VARNISH = 25u, OF_PLASTER = 26u, OF_VINYL = 27u;
// And a mirror, that has no grain: `person.glsl` puts whoever looks in it.
const uint OF_MIRROR = 28u;
// Pine too, in boards that lie: its grain goes along them, and not up.
const uint OF_BOARD = 29u;
// Cotton that has been folded and washed many times; and wool, thick, with its hairs.
const uint OF_COTTON = 30u, OF_WOOL = 31u;
// And the enamel of a wall, laid with a brush over its plaster.
const uint OF_ENAMEL = 32u;
// The plinths of the cases: walnut in leaves, over the grain its sheet has.
const uint OF_VENEER = 33u;
// And a wall somebody still paints: no damp, no cracks and all of its paint.
const uint OF_KEPT = 34u;
// Varnish over a bar of wood that goes along x or along y: its grain goes with it.
const uint OF_RAIL = 35u;
// What a machine that is at work is made of: painted in an oven, that neither chips nor rusts;
// and steel dipped in zinc, that sets in crystals.
const uint OF_COATED = 36u, OF_ZINC = 37u;

// The way a surface looks once it goes up and down by `high`, in metres (Mikkelsen, 2010).
vec3 raised(vec3 n, float high) {
    vec3 dx = dFdx(at), dy = dFdy(at), one = cross(dy, n), other = cross(n, dx);
    float size = dot(dx, one);
    if (abs(size) < 1e-12) return n;
    vec3 climbs = sign(size) * (dFdx(high) * one + dFdy(high) * other);
    // Aslant, two points side by side are far apart, and there the sum means nothing.
    vec3 way = abs(size) * n - climbs * smoothstep(0.02, 0.20, abs(size) / max(dot(dx, dx), dot(dy, dy)));
    return normalize(way);
}

// From nought to one, how much of what is that big is seen from here.
float told_from(float point, float size) {
    return 1.0 - smoothstep(0.35, 0.95, point / size);
}

// Lines a hair apart along `way`, each of its own: what a brush leaves on a metal.
float brushed(vec3 p, vec3 way, float apart) {
    vec3 along = way * dot(p, way);
    return lumps((p - along) / apart + along * 9.0);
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
    float inside = 1.0 - smoothstep(0.70, 1.0, length(off / vec2(0.0062, 0.0088)));
    if (inside <= 0.0) return 0.0;
    // They go round a point that isn't its middle, and none is a perfect ring.
    float round_it = length((off + vec2(0.0, 0.0021)) * vec2(1.0, 0.74)) + 0.0007 * lumps(vec3(off / 0.0031, one));
    float ridges = 0.5 + 0.5 * sin(6.2832 * round_it / 0.00052);
    return inside * mix(0.5, ridges, told_from(point, 0.00052)) * smoothstep(0.30, 0.60, lumps(vec3(off / 0.0040, other * 9.0)));
}

void made_of(vec3 face, inout vec3 diffuse, inout vec4 shine, inout vec3 n) {
    if (shape.kind != 1u || shape.turn[2].x < 10.0) return;
    uint what = uint(shape.turn[2].x);
    // After a bit for each of the panes, the one to find out what all of this costs.
    if (what == OF_MIRROR || (int(frame.panes.x) >> 7 & 1) == 1) return;
    // The same for the four points that are worked out together: with one of them gone below and
    // the rest not, `raised` would read of it whatever was left there.
    vec3 dx = dFdxCoarse(at), dy = dFdyCoarse(at);
    // What is as big as a room has bigger things on it, and they are told from further.
    float point = max(length(dx), length(dy)), reach = (what >= OF_STONE && what < OF_MIRROR) || what == OF_COTTON || (shape.flags & 16384u) != 0u ? 4.0 : what == OF_WOOL ? 2.0 : 1.0;
    float near = 1.0 - smoothstep(0.0022 * reach, 0.0045 * reach, point);
    if (near <= 0.0) return;
    vec3 was = diffuse, p = at;
    vec4 shone = shine;
    float high = 0.0;
    // How much it bends there, for a metre: an edge, over nought, and a corner under it.
    vec3 bent_x = dFdx(face), bent_y = dFdy(face);
    float bends = dot(bent_x, dx) / max(dot(dx, dx), 1e-9) + dot(bent_y, dy) / max(dot(dy, dy), 1e-9);
    float worn = smoothstep(40.0, 260.0, bends), grime = smoothstep(-15.0, -120.0, bends);
    vec3 side = abs(face.z) > 0.7 ? vec3(1.0, 0.0, 0.0) : normalize(vec3(-face.y, face.x, 0.0) + vec3(1e-5, 0.0, 0.0));

    if (what == OF_PAINT) {
        // Sprayed on: it dries as the peel of an orange. In clouds a hand wide it has gone
        // paler, and it has had knocks: down to the primer, and in the middle to the steel.
        float peel = lumps(p / 0.0019), clouds = cloud(p / 0.060, 3), ragged = cloud(p / 0.0052 + 7.0, 3);
        high += peel * 0.000016 * told_from(point, 0.0019);
        diffuse *= 0.90 + 0.22 * clouds;
        shine.a = clamp(shine.a + 0.16 * (clouds - 0.5) + 0.05 * (peel - 0.5), 0.10, 0.9);
        // On its edges, most of them; on what is flat, one here and there.
        float knock = smoothstep(0.80, 0.90, lumps(p / 0.110 + 19.0)) * smoothstep(0.66, 0.78, lumps(p / 0.021 + 5.0)) * 0.34;
        float gone = ragged + 0.27 * worn + knock, bare = smoothstep(0.940, 0.955, gone), primer = smoothstep(0.910, 0.925, gone);
        diffuse = mix(diffuse, vec3(0.105, 0.046, 0.030), primer);
        // Steel, and what has rusted of it.
        float rust = smoothstep(0.45, 0.62, cloud(p / 0.0021 + 3.0, 2));
        diffuse = mix(diffuse, mix(vec3(0.030), vec3(0.120, 0.042, 0.014), rust), bare);
        shine = mix(shine, mix(vec4(vec3(0.22, 0.21, 0.20), 0.48), vec4(vec3(0.03), 0.85), rust), bare);
        shine.a = mix(shine.a, 0.62, primer * (1.0 - bare));
        high -= (primer + bare) * 0.000045;
        diffuse = mix(diffuse, vec3(0.022, 0.018, 0.013), 0.60 * grime * (0.5 + 0.5 * clouds));
        shine.a += 0.20 * grime;
    } else if (what == OF_PAPER || what == OF_KRAFT) {
        // Fibres pressed together, a few of them darker, and paler or yellower by the hand.
        float fine = told_from(point, 0.0009);
        vec3 on = p + side * lumps(p / 0.004) * 0.002;
        float fibres = lumps(vec3(dot(on, side) / 0.00045, dot(on, cross(face, side)) / 0.0022, dot(on, face) / 0.002));
        float others = lumps(vec3(dot(on, side) / 0.0026, dot(on, cross(face, side)) / 0.00050, 9.0));
        float clouds = cloud(p / 0.030 + 4.0, 3), specks = smoothstep(0.80, 0.86, lumps(p / 0.0011 + 50.0));
        diffuse *= 1.0 + 0.20 * fine * (0.5 * (fibres + others) - 0.5) + 0.12 * (clouds - 0.5);
        diffuse *= mix(vec3(1.0), vec3(0.62, 0.52, 0.42), 0.55 * specks * fine);
        diffuse *= mix(vec3(1.0), vec3(0.98, 0.93, 0.80), smoothstep(0.45, 0.75, clouds));
        high += (fibres + others) * 0.000011 * fine;
        if (what == OF_KRAFT) {
            // It was a ball once: creases gone pale; and ribs, as it comes off its roll.
            float folds = abs(cloud(p / 0.024 + 11.0, 2) - 0.5), crease = 1.0 - smoothstep(0.0, 0.012 + point * 4.0, folds);
            // No crease goes all round: each fades where another begins.
            crease *= smoothstep(0.50, 0.72, lumps(p / 0.017 + 3.0));
            float ribs = sin(dot(p, side) * 2.0 * PI / 0.0021) * told_from(point, 0.0021);
            diffuse = mix(diffuse * (1.0 + 0.06 * ribs), vec3(0.420, 0.270, 0.140), 0.30 * crease);
            high += 0.00005 * crease;
            // And grease, where the bread was, that leaves it dark.
            float grease = smoothstep(0.62, 0.68, cloud(p / 0.022 + 2.0, 2));
            diffuse *= mix(vec3(1.0), vec3(0.62, 0.54, 0.44), 0.70 * grease);
            shine.a = mix(shine.a, 0.45, grease);
        }
    } else if (what == OF_CARTON) {
        // Its waves show through, up and down; its edges have gone soft and pale, and its
        // skin has come off here and there.
        float across = abs(face.z) > 0.7 ? p.x : dot(p, side), waves = sin(across * 2.0 * PI / 0.0068) * told_from(point, 0.0068);
        float fibres = lumps(vec3(across / 0.0006, p.z / 0.0030, 3.0)), clouds = cloud(p / 0.070, 3), ragged = cloud(p / 0.0060 + 5.0, 3);
        diffuse *= 1.0 + 0.045 * waves + 0.16 * (clouds - 0.5) + 0.16 * (fibres - 0.5) * told_from(point, 0.0010);
        high += waves * 0.000030;
        float torn = smoothstep(0.86, 0.89, ragged + 0.27 * worn + 0.26 * smoothstep(0.78, 0.86, lumps(p / 0.090 + 23.0)));
        diffuse = mix(diffuse, diffuse * vec3(1.35, 1.29, 1.20), torn);
        high -= 0.00012 * torn;
        // Damp that came up from the floor.
        float damp = 1.0 - smoothstep(0.02, 0.09, p.z + 0.09 * (ragged - 0.5));
        diffuse *= mix(vec3(1.0), vec3(0.58, 0.52, 0.45), damp);
        diffuse *= 1.0 - 0.45 * grime;
    } else if (what == OF_PLASTIC) {
        // Out of a mould, that wasn't as smooth as glass; the edges, polished by hands, and
        // in the corners the dust no cloth got to.
        float grain = lumps(p / 0.0011), swirl = cloud(p / 0.026 + 0.6 * lumps(p / 0.05), 3), fine = told_from(point, 0.0011);
        high += grain * 0.000012 * fine;
        diffuse *= 0.78 + 0.44 * swirl;
        shine.a = clamp(shine.a + 0.10 * (swirl - 0.5) + 0.08 * (grain - 0.5) * fine - 0.10 * worn, 0.07, 0.9);
        // Hands rub what stands out of it: on what is flat there is hardly any of that, or it
        // looks as if somebody had left stains on it.
        float rubbed = smoothstep(0.62, 0.80, cloud(p / 0.0070 + 13.0, 2) + 0.12 * worn) * mix(0.18, 1.0, worn);
        // There, a dark one goes paler; one that is pale already, only duller, or it would have
        // the spots of a cow.
        float dark = 1.0 - smoothstep(0.04, 0.16, max(diffuse.r, max(diffuse.g, diffuse.b)));
        diffuse = mix(diffuse, diffuse * 1.6 + 0.006, 0.45 * rubbed * mix(0.06, 1.0, dark));
        shine.a += 0.10 * rubbed;
        diffuse = mix(diffuse, vec3(0.105, 0.095, 0.080), 0.40 * grime * (0.4 + 0.6 * swirl));
        shine.a = mix(shine.a, 0.85, 0.7 * grime);
    } else if (what == OF_METAL) {
        // What a brush leaves, spots where it has tarnished, and brighter where it is rubbed.
        vec3 along = abs(face.z) > 0.7 ? vec3(1.0, 0.0, 0.0) : side;
        float lines = brushed(p, along, 0.00042), fine = told_from(point, 0.0010), clouds = cloud(p / 0.018, 3);
        // Here and there, and never all over: in the dark, what isn't tarnished shines so much
        // more that it would look like a cow.
        float spots = smoothstep(0.64, 0.84, cloud(p / 0.0045 + 17.0, 3)) * smoothstep(0.52, 0.74, lumps(p / 0.075 + 3.0));
        shine.rgb *= 1.0 + 0.24 * fine * (lines - 0.5) + 0.20 * (clouds - 0.5);
        shine.a = clamp(shine.a + 0.18 * fine * (lines - 0.5) + 0.20 * (clouds - 0.5) - 0.06 * worn, 0.06, 0.9);
        high += lines * 0.000004 * fine;
        shine = mix(shine, vec4(shine.rgb * vec3(0.58, 0.50, 0.40), 0.52), 0.65 * spots);
        shine.rgb *= 1.0 + 0.25 * worn - 0.55 * grime;
        shine.a += 0.25 * grime;
    } else if (what == OF_RUBBER) {
        float grain = cloud(p / 0.0016, 2), bloom = cloud(p / 0.030, 3), fine = told_from(point, 0.0016);
        diffuse = mix(diffuse, vec3(0.052, 0.051, 0.048), 0.42 * smoothstep(0.42, 0.72, bloom));
        diffuse *= 1.0 + 0.5 * (grain - 0.5) * fine;
        high += grain * 0.000020 * fine;
        shine.a = clamp(shine.a + 0.18 * (bloom - 0.4), 0.2, 0.95);
        diffuse = mix(diffuse, vec3(0.085, 0.078, 0.066), 0.45 * grime);
    } else if (what == OF_CRUST) {
        // Blistered by the oven: dark on each blister, pale between them, a thin shine, and
        // flour where the baker's hands were.
        float blisters = cloud(p / 0.0046, 3), fine = lumps(p / 0.00095), baked = cloud(p / 0.020 + 3.0, 2);
        float up = smoothstep(-0.2, 0.6, face.z);
        vec3 tone = mix(vec3(0.440, 0.225, 0.075), mix(vec3(0.300, 0.105, 0.024), vec3(0.092, 0.026, 0.008), smoothstep(0.42, 0.66, blisters * 0.6 + baked * 0.4)), 0.35 + 0.65 * up);
        // Cracks, where the crumb shows.
        float crack = (1.0 - smoothstep(0.0, 0.016 + 3.0 * point, abs(cloud(p / 0.0085 + 21.0, 2) - 0.5))) * smoothstep(0.45, 0.60, baked);
        crack *= smoothstep(0.45, 0.70, lumps(p / 0.012 + 40.0));
        tone = mix(tone, vec3(0.480, 0.300, 0.125), 0.60 * crack);
        float flour = smoothstep(0.56, 0.72, cloud(p / 0.013 + 9.0, 2)) * smoothstep(0.35, 0.70, fine) * up;
        diffuse = mix(tone * (0.80 + 0.40 * fine), vec3(0.560, 0.470, 0.350), 0.32 * flour);
        shine = vec4(vec3(0.045), mix(0.34, 0.90, max(flour, crack)));
        high += 0.00030 * blisters + 0.000050 * fine - 0.00025 * crack;
    } else if (what == OF_CRUMB) {
        // Holes in holes, with walls so thin that light goes through them.
        float big = cloud(p / 0.0034, 2), small = lumps(p / 0.00090 + 5.0), hole = smoothstep(0.56, 0.40, big) * 0.8 + 0.4 * smoothstep(0.52, 0.34, small);
        diffuse = mix(vec3(0.660, 0.520, 0.320), vec3(0.300, 0.170, 0.066), clamp(hole, 0.0, 1.0));
        high -= 0.00055 * smoothstep(0.56, 0.40, big) + 0.00010 * small;
        shine = vec4(vec3(0.02), 0.95);
    } else if (what == OF_HAM) {
        // Cured: grain along it, fat in streaks, and wet.
        vec3 on = p * vec3(1.0, 0.30, 1.0);
        float streaks = cloud(on / 0.0038 + 0.8 * lumps(p / 0.012), 3), grain = lumps(p * vec3(1.0, 0.12, 1.0) / 0.00070);
        float fat = smoothstep(0.57, 0.63, streaks);
        vec3 meat = mix(vec3(0.150, 0.014, 0.010), vec3(0.330, 0.052, 0.034), grain * 0.6 + 0.4 * cloud(p / 0.009, 2));
        diffuse = mix(meat, vec3(0.610, 0.400, 0.300), 0.85 * fat);
        shine = vec4(vec3(0.045), mix(0.20, 0.34, streaks));
        high += 0.000040 * grain + 0.00010 * fat;
    } else if (what == OF_PINE || what == OF_BOARD) {
        // The rings of the tree, cut lengthwise: they run along the board, bow round where a
        // branch was, and no two years were alike, so some are wide and some a hair.
        vec3 on = abs(face.z) > 0.7 ? vec3(p.y, p.z, p.x) : vec3(dot(p, side), dot(p, face), p.z);
        if (what == OF_BOARD && abs(face.z) <= 0.7) on = on.zyx;
        float bow = lumps(vec3(on.xy / 0.075, on.z / 0.26)), years = cloud(vec3(on.xy / 0.024, on.z / 1.10) + 3.0, 3);
        float place = on.x / 0.0125 + 7.0 * (bow - 0.5) + 5.0 * (years - 0.5), rings = fract(place);
        float year = fract(sin(floor(place) * 43.17 + 0.7) * 4375.85), late = smoothstep(0.20, 0.88, rings) * (1.0 - smoothstep(0.93, 1.0, rings));
        late *= 0.25 + 0.75 * year;
        float pores = lumps(vec3(on.xy / 0.00050, on.z / 0.012));
        diffuse *= mix(vec3(1.10), vec3(0.62, 0.52, 0.42), 0.70 * late * told_from(point, 0.0090));
        diffuse *= 1.0 + 0.24 * (pores - 0.5) * told_from(point, 0.0011);
        diffuse = mix(diffuse, diffuse * 0.45, 0.7 * grime) * (1.0 + 0.20 * worn);
        shine.a = clamp(shine.a + 0.12 * (0.5 - late), 0.1, 0.95);
        high += 0.000030 * late + 0.000010 * pores;
    } else if (what == OF_HIDE) {
        // Leather on what is round: pebbles with a crease between them, that go longer where
        // it is pulled; and worn pale and smooth where one sits.
        float creases = abs(cloud(p / 0.0034, 2) - 0.5), crease = 1.0 - smoothstep(0.0, 0.10, creases), clouds = cloud(p / 0.045, 3), fine = told_from(point, 0.0030);
        float long_one = 1.0 - smoothstep(0.0, 0.018 + point * 3.0, abs(cloud(p * vec3(1.0, 1.0, 0.4) / 0.030 + 8.0, 3) - 0.5));
        diffuse *= 1.0 - 0.45 * crease * fine;
        diffuse = mix(diffuse, diffuse * 1.7 + 0.006, 0.6 * smoothstep(0.50, 0.75, clouds + 0.25 * worn));
        diffuse *= 1.0 - 0.40 * long_one;
        shine.a = clamp(shine.a - 0.12 * smoothstep(0.50, 0.75, clouds) + 0.15 * crease * fine, 0.12, 0.9);
        high -= 0.000060 * crease * fine + 0.000110 * long_one;
    } else if (what == OF_CLOTH) {
        // A plain weave, a thread over and a thread under.
        float a = abs(face.z) > 0.7 ? p.x : dot(p, side), b = abs(face.z) > 0.7 ? p.y : p.z;
        // Sooner than with what has no pattern: two threads to a point would draw rings.
        float fine = told_from(point, 0.0006);
        float over = sin(a * 2.0 * PI / 0.0011) * sin(b * 2.0 * PI / 0.0011), clouds = cloud(p / 0.050, 3);
        diffuse *= 1.0 + 0.34 * over * fine + 0.22 * (clouds - 0.5);
        high += 0.000040 * over * fine;
    } else if (what == OF_COTTON) {
        // Creased all over by how it was put away: ridges that go nowhere, some as long as a
        // hand and most as a finger, each sharp on one side. Under them, its threads; and what
        // the years have left on what looks up, that is grey, with the yellow of old damp.
        vec3 q = p + 0.012 * vec3(lumps(p / 0.050), lumps(p / 0.050 + 5.0), lumps(p / 0.050 + 9.0));
        float big = abs(lumps(q / 0.085 + 3.0) - 0.5), small = abs(lumps(q / 0.027 + 11.0) - 0.5), some = smoothstep(0.35, 0.65, lumps(p / 0.16 + 2.0));
        float creases = exp(-big * 26.0) * 0.7 + exp(-small * 15.0) * (0.25 + 0.50 * some);
        float a = abs(face.z) > 0.7 ? p.x : dot(p, side), b = abs(face.z) > 0.7 ? p.y : p.z, fine = told_from(point, 0.0005);
        float over = sin(a * 2.0 * PI / 0.00090) * sin(b * 2.0 * PI / 0.00090), slubs = lumps(vec3(a / 0.0011, b / 0.022, 1.0)) + lumps(vec3(a / 0.022, b / 0.0011, 7.0)) - 1.0;
        high += 0.00042 * creases + 0.000022 * over * fine + 0.000030 * slubs * told_from(point, 0.0016);
        diffuse *= 1.0 + 0.20 * over * fine + 0.10 * slubs * told_from(point, 0.0016) - 0.07 * creases;
        float dust = smoothstep(0.30, 0.95, face.z) * (0.55 + 0.45 * cloud(p / 0.090, 3)), damp = smoothstep(0.56, 0.60, cloud(p / 0.19 + 21.0, 3));
        // Damp dries from the middle out, and leaves its edge darker than what it wet.
        damp = damp * (1.0 - 0.6 * smoothstep(0.60, 0.70, cloud(p / 0.19 + 21.0, 3)));
        diffuse *= mix(vec3(1.0), vec3(0.86, 0.76, 0.56), 0.45 * damp);
        diffuse = mix(diffuse, vec3(0.185, 0.172, 0.150), 0.42 * dust);
        diffuse *= 1.0 - 0.30 * grime;
        shine.a = 0.96;
    } else if (what == OF_ENAMEL) {
        // Brush strokes up and down, each coat over the hairs of the last one, and the runs of
        // who put on too much. It shines more where shoulders and hands have rubbed it, and it is
        // scored along as high as a trolley.
        float a = dot(p, side), fine = told_from(point, 0.0024), clouds = cloud(p / 0.31 + 5.0, 3);
        float strokes = lumps(vec3(a / 0.0021, p.z / 0.16, 3.0)) + 0.6 * lumps(vec3(a / 0.0060, p.z / 0.30, 9.0));
        float run = smoothstep(0.70, 0.80, lumps(vec3(a / 0.016, p.z / 0.42, 21.0)));
        high += 0.000030 * strokes * fine + 0.00016 * run + 0.00016 * cloud(p / 0.060, 2);
        diffuse *= 0.88 + 0.24 * clouds;
        float rubbed = exp(-pow((p.z - 0.98) / 0.16, 2.0)) * smoothstep(0.40, 0.65, lumps(p / 0.55 + 13.0));
        shine.a = clamp(shine.a + 0.14 * (clouds - 0.4) - 0.12 * rubbed, 0.12, 0.9);
        vec3 on = vec3(a / 0.21, p.z / 0.0030 + 1.2 * lumps(p / 0.12), 7.0);
        float scored = smoothstep(0.735, 0.775, lumps(on)) * smoothstep(0.10, 0.22, p.z) * (1.0 - smoothstep(0.55, 0.80, p.z)) * smoothstep(0.50, 0.66, lumps(p / 0.27 + 33.0));
        // Knocked off to its plaster: at the corners, along the skirting and, in a whole wall, in
        // a place or two where something was moved.
        float knocked = 0.16 * smoothstep(0.66, 0.78, lumps(p / 0.95 + 61.0));
        // It comes off in flakes, each in one piece: with an edge as ragged as a plaster's it was
        // a cloud of specks.
        float ragged = cloud(p / 0.030 + 51.0, 3), where = cloud(p / 0.23 + 91.0, 2) + 0.36 * worn + 0.10 * (1.0 - smoothstep(0.12, 0.40, p.z)) + knocked;
        float gone = where + 0.15 * (ragged - 0.5) - 0.135, off = 0.0040 + 0.9 * point / 0.23;
        float coat = smoothstep(0.715 - off, 0.715 + off, gone), under = smoothstep(0.752 - off, 0.752 + off, gone);
        vec3 older = vec3(dot(diffuse, vec3(0.33))) * vec3(1.9, 1.7, 1.3) + 0.012;
        diffuse = mix(diffuse, older, max(coat, 0.75 * scored));
        diffuse = mix(diffuse, vec3(0.300, 0.280, 0.240) * (0.80 + 0.40 * lumps(p / 0.0024)), under);
        shine.a = mix(shine.a, 0.92, max(under, 0.5 * scored));
        high -= (0.00022 * coat + 0.00045 * under + 0.00008 * scored) * told_from(point, 0.0050);
        diffuse *= 1.0 - 0.55 * grime;
    } else if (what == OF_WOOL) {
        // A twill, that goes aslant, under a nap of hairs that the light catches at its edges;
        // rubbed thin and shiny by the elbows and the pockets.
        float a = abs(face.z) > 0.7 ? p.x : dot(p, side), b = abs(face.z) > 0.7 ? p.y : p.z, fine = told_from(point, 0.0010);
        float twill = sin((a + b) * 2.0 * PI / 0.0019 + 2.0 * lumps(p / 0.006)) * 0.5 + 0.5, nap = lumps(p / 0.00070) + lumps(p / 0.0021 + 3.0) - 1.0, clouds = cloud(p / 0.040, 3);
        high += 0.000045 * twill * fine + 0.000050 * nap * fine;
        diffuse *= 0.80 + 0.30 * twill * fine + 0.45 * nap * fine + 0.40 * (clouds - 0.5);
        // Lint: a few pale hairs, for a coat brushed by nobody.
        float lint = smoothstep(0.780, 0.800, lumps(vec3(a / 0.0085 + 3.0 * lumps(p / 0.010), b / 0.00075, 4.0))) * fine;
        diffuse = mix(diffuse, vec3(0.140, 0.135, 0.125), 0.45 * lint);
        diffuse *= 1.0 - 0.45 * grime;
        shine.a = clamp(0.88 - 0.16 * smoothstep(0.55, 0.75, clouds), 0.5, 1.0);
    } else if (what == OF_STONE) {
        // Polished marble: clouds in it, veins that go pale on the black one and dark on the
        // cream one, and dull where most people walk.
        vec3 q = p;
        float clouds = cloud(q / 0.11, 3), dark = 1.0 - smoothstep(0.03, 0.12, dot(diffuse, vec3(0.33)));
        vec3 vein = mix(diffuse * vec3(0.34, 0.31, 0.27), vec3(0.300, 0.280, 0.240), dark);
        float veins = 0.0;
        for (int k = 0; k < (point < 0.004 ? 2 : 1); k++) {
            float apart = k == 0 ? 0.21 : 0.060;
            vec2 line = strand(q, k == 0 ? vec3(0.62, 0.62, 0.48) : vec3(-0.68, 0.54, 0.50), apart);
            float some = smoothstep(0.25, 0.85, line.y) * smoothstep(0.36, 0.60, lumps(q / (2.0 * apart) + 21.0));
            float thin = (k == 0 ? 0.0030 : 0.0010) * (0.30 + some), wide = thin + 0.6 * point;
            veins = max(veins, (1.0 - smoothstep(0.30 * wide, wide, line.x)) * some * (k == 0 ? 0.85 : 0.55) * thin / wide);
        }
        diffuse = mix(diffuse * (0.84 + 0.32 * clouds), vein, veins);
        float trodden = smoothstep(0.45, 0.70, cloud(p / 0.60, 2)) * step(0.7, face.z);
        shine.a = clamp(shine.a + 0.05 * trodden + 0.05 * (clouds - 0.5) + 0.05 * veins, 0.05, 0.9);
    } else if (what == OF_GLAZE) {
        // Fired: it isn't flat, and with the years it cracks as fine as a spider's web; brown,
        // where there has been water. And in its corners, what a cloth never gets.
        float uneven = lumps(p / 0.026), clouds = cloud(p / 0.055, 2), fine = told_from(point, 0.0032);
        high += 0.000085 * uneven;
        vec3 on = p / 0.0062 + 0.5 * vec3(lumps(p / 0.007), lumps(p / 0.007 + 7.0), lumps(p / 0.007 + 13.0));
        float web = 1.0 - smoothstep(0.0, 0.030 + 0.35 * point / 0.0062, abs(lumps(on) - 0.5));
        web *= smoothstep(0.52, 0.68, clouds) * fine;
        diffuse = mix(diffuse * (0.95 + 0.10 * clouds), diffuse * vec3(0.52, 0.42, 0.29), 0.45 * web);
        float drops = smoothstep(0.70, 0.76, lumps(p / 0.0090 + 31.0)) * smoothstep(0.50, 0.62, clouds);
        shine.a = clamp(shine.a + 0.10 * drops + 0.10 * web, 0.045, 0.9);
        diffuse = mix(diffuse, vec3(0.110, 0.088, 0.058), 0.45 * grime * (0.5 + 0.5 * uneven));
        shine.a += 0.3 * grime;
    } else if (what == OF_VARNISH || what == OF_RAIL) {
        // Walnut under many coats: its grain, long and dark, with a figure as wide as a hand;
        // and rings and hairlines on the varnish, that only its shine shows.
        vec3 on = abs(face.z) > 0.7 ? vec3(p.y, p.z, p.x) : vec3(dot(p, side), dot(p, face), p.z);
        if (what == OF_RAIL) {
            // It never faces the way it goes.
            bool by_y = abs(face.x) > abs(face.y);
            on = by_y ? p.xzy : p.yzx;
            side = by_y ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
        }
        float bow = lumps(vec3(on.xy / 0.070, on.z / 0.50)), rings = lumps(vec3((on.x + 0.05 * bow) / 0.0060, on.y / 0.006, on.z / 0.22));
        float pores = smoothstep(0.62, 0.74, lumps(vec3(on.xy / 0.00042, on.z / 0.0085))) * told_from(point, 0.0010);
        // No two hands of it are as dark.
        float figure = smoothstep(0.30, 0.70, rings * 0.7 + bow * 0.3) * (0.45 + 0.55 * smoothstep(0.35, 0.65, lumps(p / 0.21 + 14.0)));
        diffuse *= mix(vec3(1.16, 1.12, 1.07), vec3(0.62, 0.55, 0.48), figure);
        diffuse *= 1.0 - 0.55 * pores;
        float handled_by = cloud(p / 0.040 + 6.0, 3), hairs = brushed(p, side, 0.00060) * told_from(point, 0.0014);
        shine.a = clamp(shine.a + 0.16 * (handled_by - 0.5) + 0.06 * (hairs - 0.5) - 0.04 * worn, 0.06, 0.9);
        diffuse = mix(diffuse, diffuse * 1.8 + 0.006, 0.35 * worn);
        diffuse *= 1.0 - 0.55 * grime;
        high += 0.0000040 * hairs - 0.000010 * pores;
    } else if (what == OF_VENEER) {
        // Its grain goes along: leaves one over another, no two cut from as near the heart, and
        // a hair between them. Its pores are open, the varnish has gone in rings and lines where
        // it has been wiped, and shoes have kicked it along its foot.
        bool lies = abs(face.z) > 0.7;
        float along = lies ? p.x : dot(p, side), over = lies ? p.y : p.z, deep = dot(p, face);
        float tall = 0.235, leaf = floor(over / tall + 0.37), edge = abs(fract(over / tall + 0.37) - 0.5) * tall;
        vec3 cut = hash(vec3(leaf, floor(deep / 0.05), floor(dot(p, side) / 3.1)) + 5.0);
        float bow = lumps(vec3(along / 0.62, over / 0.050, leaf * 3.7)), figure = lumps(vec3(along / 0.34, (over + 0.030 * bow) / 0.0052, leaf * 5.1 + deep));
        float pores = smoothstep(0.60, 0.72, lumps(vec3(along / 0.0095, over / 0.00045, leaf))) * told_from(point, 0.0012);
        diffuse *= mix(vec3(0.80, 0.77, 0.74), vec3(1.20, 1.17, 1.10), cut.x);
        diffuse *= mix(vec3(1.0), vec3(0.66, 0.59, 0.52), 0.75 * smoothstep(0.42, 0.74, figure));
        diffuse *= (1.0 - 0.50 * pores) * (1.0 - 0.35 * smoothstep(0.5 * tall - 0.0004 - 0.5 * point, 0.5 * tall, edge) * min(0.0008 / point, 1.0));
        float wiped = cloud(p / 0.055 + 6.0, 3), hairs = brushed(p, side, 0.00060) * told_from(point, 0.0014);
        shine.a = clamp(shine.a + 0.17 * (wiped - 0.5) + 0.07 * (hairs - 0.5) + 0.10 * pores - 0.05 * worn, 0.08, 0.9);
        // Its edges, down to the pale wood; and the foot, scuffed and black.
        diffuse = mix(diffuse, diffuse * 1.9 + 0.010, 0.40 * worn);
        float foot = lies ? 0.0 : (1.0 - smoothstep(0.03, 0.26, p.z + 0.12 * (lumps(p / 0.06) - 0.5)));
        float kicks = foot * smoothstep(0.66, 0.74, lumps(vec3(along / 0.045, p.z / 0.0045, 17.0) + 2.0 * lumps(p / 0.05)));
        diffuse = mix(diffuse, diffuse * 1.7 + 0.012, 0.55 * kicks);
        diffuse *= 1.0 - 0.22 * foot * wiped;
        shine.a = mix(shine.a, 0.72, 0.6 * kicks);
        diffuse *= 1.0 - 0.50 * grime;
        high += 0.0000040 * hairs - 0.000012 * pores - 0.000020 * kicks;
    } else if (what == OF_PLASTER) {
        // Put on with a trowel and painted over and over: what the hand did, a crack here and
        // there, and what the damp has done from below and the smoke from above.
        float hand = cloud(p / 0.075, 3), fine = lumps(p / 0.0026), clouds = cloud(p / 0.42 + 9.0, 3);
        high += 0.00022 * hand + 0.000022 * fine * told_from(point, 0.0026);
        diffuse *= 0.90 + 0.20 * clouds + 0.05 * (fine - 0.5) * told_from(point, 0.0026);
        // Few of them, as thin as a hair, aslant from where the wall has given way; and by some,
        // the smaller ones that leave them.
        vec2 line = strand(p, normalize(0.80 * side + vec3(0.0, 0.0, 0.55)), 1.70);
        float some = step(0.45, line.y) * smoothstep(0.56, 0.68, lumps(p / 0.80 + 2.0)), wide = 0.00050 + 0.6 * point;
        float crack = (1.0 - smoothstep(0.3 * wide, wide, line.x)) * some;
        if (some > 0.0 && line.x < 0.16) {
            vec2 twig = strand(p, normalize(0.70 * side - vec3(0.0, 0.0, 0.60)), 0.31);
            crack = max(crack, (1.0 - smoothstep(0.3 * wide, wide, twig.x)) * step(0.62, twig.y) * some * (1.0 - smoothstep(0.05, 0.16, line.x)));
        }
        diffuse *= 1.0 - 0.55 * crack * 0.00050 / wide * 1.6;
        high -= 0.00012 * crack * told_from(point, 0.0010);
        float low = (1.0 - smoothstep(0.05, 0.55, p.z + 0.5 * (clouds - 0.5))) * step(abs(face.z), 0.5);
        diffuse *= mix(vec3(1.0), vec3(0.72, 0.68, 0.58), 0.7 * low);
        diffuse *= 1.0 - 0.45 * grime;
        shine.a = clamp(shine.a + 0.10 * (hand - 0.5), 0.2, 1.0);
        // Damp: it comes down from the roof here and there, and leaves a ring for every winter
        // it dried. Where it has been for longest the paint has let go of the wall.
        float roof = smoothstep(2.3, 3.5, p.z + 1.1 * (lumps(p / 0.90 + 41.0) - 0.5)), wet = cloud(p / 0.75 + 57.0, 3) + 0.17 * roof - 0.17;
        float damp = smoothstep(0.565, 0.620, wet), rings = 0.0;
        for (int k = 0; k < 3; k++) rings = max(rings, exp(-abs(wet - 0.568 - 0.021 * float(k)) * 420.0) * (1.0 - 0.28 * float(k)));
        diffuse *= mix(vec3(1.0), vec3(0.80, 0.70, 0.53), 0.55 * damp + 0.40 * rings);
        // And what has come off: at the corners, that everybody knocks, over the skirting and
        // where it was damp. Its edges are ragged, and stand out as thick as so many coats.
        float ragged = cloud(p / 0.026 + 31.0, 4), where = cloud(p / 0.34 + 77.0, 2) + 0.25 * damp + 0.24 * worn + 0.10 * low;
        // Of itself it doesn't come off: the walls of a museum are looked after.
        float gone = where + 0.42 * (ragged - 0.5) - 0.095, off = 0.0040 + 0.9 * point / 0.34;
        float bare = smoothstep(0.700 - off, 0.700 + off, gone), under = smoothstep(0.745 - off, 0.745 + off, gone);
        // Under the last coat there is another, of when the walls were another colour; and under
        // it, mortar with its sand.
        float sand = lumps(p / 0.0021) - 0.5;
        diffuse = mix(diffuse, dot(diffuse, vec3(0.33)) * vec3(0.89, 0.93, 0.83), bare);
        diffuse = mix(diffuse, vec3(0.290, 0.268, 0.230) * (1.0 + 0.55 * sand * told_from(point, 0.0021)), under);
        shine.a = mix(shine.a, 0.95, under);
        high += (0.00040 * (1.0 - bare) + 0.00055 * (1.0 - under)) * told_from(point, 0.0050) + 0.00016 * sand * under * told_from(point, 0.0021);
    } else if (what == OF_KEPT) {
        // Rolled on not long ago: the skin of a fine orange, and here and there a hand's breadth
        // that took a little more of it.
        float hand = cloud(p / 0.11, 2), roller = lumps(p / 0.0034);
        high += 0.00010 * hand + 0.000030 * roller * told_from(point, 0.0034);
        diffuse *= 0.94 + 0.12 * cloud(p / 0.50 + 9.0, 2) + 0.05 * (roller - 0.5) * told_from(point, 0.0034);
        shine.a = clamp(shine.a + 0.08 * (hand - 0.5), 0.2, 1.0);
        diffuse *= 1.0 - 0.45 * grime;
    } else if (what == OF_VINYL) {
        // Tiles of a floor one can lift, all specks, with the black marks of so many wheels.
        // Chips of paler and darker vinyl, rolled flat: each long and thin its own way.
        float specks = told_from(point, 0.0030), clouds = cloud(p / 0.13, 3);
        for (int k = 0; k < 2; k++) {
            vec2 on = p.xy / (k == 0 ? 0.0052 : 0.0031) + 17.0 * float(k);
            vec3 chance = hash(vec3(floor(on), 7.0 + float(k)));
            vec2 off = fract(on) - 0.5 - 0.40 * (chance.xy - 0.5);
            float turn = 6.2832 * chance.z, wide = 0.10 + 0.22 * fract(chance.x * 57.3);
            off = mat2(cos(turn), sin(turn), -sin(turn), cos(turn)) * off * vec2(1.0, 1.4 + 1.2 * fract(chance.y * 31.7));
            float chip = specks * (1.0 - smoothstep(0.75 * wide, wide, length(off) + 0.12 * (lumps(p / 0.0009) - 0.5)));
            diffuse *= 1.0 + chip * (chance.y > 0.55 ? 0.42 : -0.34);
        }
        diffuse *= 1.0 + 0.16 * (clouds - 0.5);
        // A wheel or a heel that slid, here and there: a few strokes, that bend.
        float bend = 2.6 * lumps(vec3(p.xy / 0.8, 2.0));
        vec2 slid = mat2(cos(bend), sin(bend), -sin(bend), cos(bend)) * p.xy;
        float marks = smoothstep(0.68, 0.76, lumps(vec3(slid.x / 0.010, slid.y / 0.26, 1.0))) * smoothstep(0.66, 0.78, lumps(p / 0.34 + 12.0));
        diffuse *= 1.0 - 0.38 * marks;
        // It is waxed, and shoes and wheels take that off in patches, as long as they go.
        float kept = 0.45 + 0.40 * smoothstep(0.42, 0.66, cloud(p / vec3(0.90, 0.24, 1.0) + 4.0, 2));
        shine.a = clamp(shine.a * kept + 0.10 * (clouds - 0.5) + 0.20 * marks, 0.10, 0.9);
        diffuse *= 1.0 - 0.6 * grime;
    } else if (what == OF_COATED || what == OF_ZINC) {
        vec3 up = cross(face, side);
        vec2 on = vec2(dot(p, side), dot(p, up));
        float clouds = cloud(p / 0.055, 3), touched = fingers(on, point);
        if (what == OF_ZINC) {
            // Each crystal is a plate that looks its own way: with the torch, some light up and
            // the one beside them doesn't.
            const float WIDE = 0.0046;
            vec2 at_it = on / WIDE + 0.9 * vec2(lumps(p / 0.004), lumps(p / 0.004 + 31.0)), base = floor(at_it), found = vec2(0.0);
            float nearest = 9.0;
            for (int k = 0; k < 9; k++) {
                vec2 cell = base + vec2(k % 3 - 1, k / 3 - 1);
                vec2 chance = fract(sin(vec2(dot(cell, vec2(127.1, 311.7)), dot(cell, vec2(269.5, 183.3)))) * 43758.5453);
                float far = distance(at_it, cell + chance);
                if (far < nearest) (nearest = far, found = fract(chance * 91.7));
            }
            float seen = told_from(point, WIDE), feathers = lumps(vec3(on / 0.0011, found.x * 40.0)) - 0.5;
            // On a thin sheet they are hardly told by their colour: only by how they shine.
            shine.rgb *= 1.0 + seen * (0.060 * (found.x - 0.5) + 0.050 * feathers) + 0.10 * (clouds - 0.5);
            shine.a = clamp(shine.a + seen * 0.060 * (found.y - 0.5) + 0.12 * (clouds - 0.5), 0.10, 0.9);
            n = normalize(n + 0.016 * seen * (side * (found.x - 0.5) + up * (found.y - 0.5)));
        } else {
            float peel = lumps(p / 0.0013);
            high += peel * 0.000012 * told_from(point, 0.0013);
            diffuse *= 0.94 + 0.12 * clouds;
            shine.a = clamp(shine.a + 0.06 * (clouds - 0.5) + 0.05 * (peel - 0.5) - 0.05 * worn, 0.08, 0.9);
        }
        // Whoever opens it leaves his fingers on it, and on what lies flat there is dust.
        shine.a = mix(shine.a, shine.a + (what == OF_ZINC ? 0.20 : 0.16), touched);
        shine.rgb *= 1.0 - 0.30 * touched;
        diffuse += 0.010 * touched;
        float dust = smoothstep(0.6, 0.95, face.z) * (0.10 + 0.32 * smoothstep(0.40, 0.75, clouds)) * (1.0 - 0.8 * touched);
        dust = max(dust, 0.45 * grime) * (0.75 + 0.5 * lumps(p / 0.0008) * told_from(point, 0.0008));
        diffuse = mix(diffuse, vec3(0.120, 0.112, 0.100), 0.5 * dust);
        shine.rgb *= 1.0 - 0.6 * dust;
        shine.a = mix(shine.a, 0.85, 0.5 * dust);
    }
    diffuse = mix(was, diffuse, near);
    shine = mix(shone, shine, near);
    shine.a = clamp(shine.a, 0.045, 1.0);
    n = raised(n, high * near);
}
