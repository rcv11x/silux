// The S of Silux on the fountain: solid amber glass with its edges cut, and a wire alight in
// the middle of it. Its corners only say where one looks into it: from there the way of the
// light is followed inside, bent as glass bends it, sent back by its faces as many times as
// it is, and a little more amber with each step, until it gets out. After `common.glsl`, that
// brings `logo.glsl`: its shape.

// How glass bends light.
const float BENDS = 1.52;

// How far a place is from the edge of the glass, under nought inside, and from the wire that
// goes along its middle.
vec2 amber_at(vec3 p) {
    vec2 flat_one = logo_at(p.xy);
    float side = flat_one.x, face = abs(p.z) - GLASS_THICK * 0.5;
    return vec2(max(max(side, face), (side + face + GLASS_CUT) * 0.7071068), length(vec2(flat_one.y, p.z)));
}

// Which way its nearest face looks.
vec3 amber_faces(vec3 p) {
    const vec2 E = vec2(0.02, -0.02);
    return normalize(E.xyy * amber_at(p + E.xyy).x + E.yyx * amber_at(p + E.yyx).x + E.yxy * amber_at(p + E.yxy).x
                     + E.xxx * amber_at(p + E.xxx).x);
}

// How much of the light that gets to a face of the glass from inside it sends back, all of
// it past where none gets out. `straight`, how straight it comes, and `leaves`, how straight
// it would leave.
float amber_sends_back(float straight, float leaves) {
    float across = (BENDS * straight - leaves) / (BENDS * straight + leaves);
    float along = (straight - BENDS * leaves) / (straight + BENDS * leaves);
    return 0.5 * (across * across + along * along);
}

// What is behind it, that way.
vec3 past_the_amber(vec3 at, vec3 way, vec3 n) {
#ifdef RAYS
    return traced(at, way, n);
#else
    return capped(around(at, way, n, 0.03), 8.0);
#endif
}

// What comes out of it to whoever looks from `v`. `rest`, from the museum to how it was when
// it was taken out of Blender; `burns`, how bright its wire is.
vec3 of_the_amber(vec3 at, vec3 v, mat3 rest_way, vec3 rest_at, vec3 burns, vec3 of_torch) {
    // Its own three ways, and how many of its units there are to a metre.
    float units = length(shape.turn[1]);
    mat3 own = mat3(shape.turn[1] / units, shape.turn[2] / units, cross(shape.turn[1], shape.turn[2]) / (units * units));
    mat3 into = transpose(own) * rest_way, back = transpose(into);
    vec3 p = (transpose(own) * (rest_at - shape.turn[0])) * units, d = into * -v;
    vec3 n = amber_faces(p);
    if (dot(n, d) > 0.0) n = normalize(n - 1.02 * dot(n, d) * d);
    // What its face shows, as any glass does.
    float seen = max(dot(n, -d), 0.0), faces = 0.043 + 0.957 * pow(1.0 - seen, 5.0);
    vec3 found = past_the_amber(at, back * reflect(d, n), back * n) * faces + of_torch;

    // At the end it goes white, and then its glass is so full of light that it has no colour.
    float white = frame.heart[1].w;
    vec3 tone = mix(vec3(1.0, 0.44, 0.060), vec3(1.0, 0.84, 0.62), white), takes = AMBER * (1.0 - 0.82 * white);

    vec3 way = refract(d, n, 1.0 / BENDS), left = vec3(1.0 - faces);
    p -= n * 0.03;
    [[dont_unroll]] for (int k = 0; k < 5; k++) {
        float gone = 0.0;
        [[dont_unroll]] for (int step = 0; step < 40; step++) {
            vec2 here = amber_at(p);
            if (here.x > -0.012 && gone > 0.06) break;
            // No step is so long that the wire would be missed.
            float on = clamp(-here.x, 0.05, max(0.45 * here.y, 0.35));
            float close = amber_at(p + way * on * 0.5).y;
            // The wire, white with heat, and the glass round it that has taken its light.
            float wire = exp(-close * close * 7.0), glows = 0.0085 * exp(-close * 0.50);
            found += left * on * (wire * burns + glows * burns.r * tone);
            left *= exp(-takes * on);
            p += way * on;
            gone += on;
        }
        n = amber_faces(p);
        float straight = clamp(dot(way, n), 0.0, 1.0), leaves = 1.0 - BENDS * BENDS * (1.0 - straight * straight);
        float again = leaves > 0.0 ? amber_sends_back(max(straight, 0.02), sqrt(leaves)) : 1.0;
        vec3 goes = left * (1.0 - again);
        // Only what can be seen is worth looking for.
        if (max(goes.r, goes.g) > 0.03) {
            vec3 there = at + back * (p / units - (transpose(own) * (rest_at - shape.turn[0])));
            found += goes * past_the_amber(there, back * refract(way, -n, BENDS), back * n);
        }
        left *= again;
        if (max(left.r, left.g) < 0.02) break;
        way = reflect(way, n);
        p -= n * 0.03;
    }
    // What is still inside ends up as amber as all of it.
    return found + left * burns.r * 0.025 * mix(vec3(1.0, 0.40, 0.05), tone, white);
}
