#version 460
#extension GL_GOOGLE_include_directive : require
#extension GL_EXT_scalar_block_layout : require
// Whatever a program can do, the card carries all of it to each point it paints. The S of
// amber, that follows many rays, goes in one of its own (`ONLY_THE_S`): with it in this one,
// that paints all the rest, it was ten times as long.
#ifndef ONLY_THE_S
#define NO_GLASS
#endif
#include "common.glsl"
#ifdef RAYS
#include "cast.glsl"
#endif
#include "waves.glsl"
#include "chance.glsl"
#include "fountain.glsl"
#ifdef ONLY_THE_S
#include "amber.glsl"
#endif

layout(location = 0) in vec3 at;
// Read where the triangle does cover the point: on its edge the middle can be out
// of it, and beyond the corners of a wire less than no light would come out.
layout(location = 1) centroid in vec3 facing;
layout(location = 2) in vec2 on_sheet;
layout(location = 3) centroid in vec3 of_corner_diffuse;
layout(location = 4) centroid in vec4 of_corner_shine;
layout(location = 5) centroid in vec3 of_corner_still;
layout(location = 6) centroid in vec3 of_corner_later;

layout(location = 0) out vec4 light;
#ifdef RAYS
// What is left for the rays to finish: see `cast.glsl`.
layout(location = 1) out vec4 by_torch;
layout(location = 2) out vec4 of_shine;
layout(location = 3) out vec4 of_bounce;
layout(location = 4) out vec4 faces;

// How much of something that gives light is seen: a ray to some place of it, and what is joined
// later puts them together. `wide`, half as wide as it is there.
float seen_by_ray(vec3 from, vec3 to, float wide, float short_of, float chance) {
    float away = length(to), angle = chance * 2.0 * PI * 5.0, out_to = sqrt(fract(chance * 7.3137)) * wide;
    vec3 way = to / away, side = normalize(cross(way, abs(way.z) < 0.9 ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0)));
    way = normalize(to + (side * cos(angle) + cross(way, side) * sin(angle)) * out_to);
    return is_hidden(from, way, away - short_of) ? 0.0 : 1.0;
}
#endif

// Every point is looked at from several places, in this picture and in those before it
// (`settle.frag`), so a sheet can be read finer than for one look: this much of a size.
const float FINER = -0.6;
// The same, for when it is told how far a point gets on the sheet.
const float SHARPER = 0.66;
// The sheets before this one, in the order of `finishes.py`, have no joints: plaster and
// concrete, that can be laid from anywhere.
const uint LOOSE = 2u;
// What a mirror is made of: `OF_MIRROR` in `grain.glsl`, that isn't here for what is reflected.
const uint IS_A_MIRROR = 28u;

#ifndef TURNED
#include "grain.glsl"
#include "person.glsl"
#endif

vec4 map(uint which) {
    return texture(sampler2D(sheets[shape.sheet * 4 + which], smooth_sampler), on_sheet, FINER);
}

// How much a surface sends back of what is all round it (Karis, 2014).
vec3 of_around(vec3 shine, float rough, float seen) {
    vec4 r = rough * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04);
    float a = min(r.x * r.x, exp2(-9.28 * seen)) * r.x + r.y;
    vec2 both = vec2(-1.04, 1.04) * a + r.zw;
    return shine * both.x + both.y;
}

// The museum's floors, walls and ceilings: a sheet that repeats, laid by where
// each point is and which way it faces. Its middle is one, so that each finish
// has its own colour and roughness, as `finishes.py` has them.
void finished(vec3 face, inout vec3 diffuse, inout vec4 shine, inout vec3 n) {
    float per_metre = shape.turn[0].x, bump = shape.turn[0].y, dirt = shape.turn[0].z, even = shape.turn[1].x;
    vec3 across = abs(face), one = vec3(1.0, 0.0, 0.0), other = vec3(0.0, 0.0, 1.0);
    bool flat_one = across.z > max(across.x, across.y);
    if (flat_one) other = vec3(0.0, 1.0, 0.0);
    else if (across.x > across.y) one = vec3(0.0, 1.0, 0.0);
    // Its grain goes up what stands, or along Y on what lies.
    if (flat_one ? shape.turn[1].y > 1.5 : shape.turn[1].y == 1.0) {
        vec3 along = one;
        one = other;
        other = along;
    }
    vec2 on = vec2(dot(at, one), dot(at, other)) * per_metre;
    uint which = shape.sheet * 2u;
#ifdef TURNED
    diffuse *= texture(sampler2D(finishes[which], again_sampler), on, FINER).rgb * even;
#else
    vec3 tint, touch;
    if (shape.sheet < LOOSE) {
        // Each place has the sheet from another corner of it, and slowly goes from one to the
        // next: or its stains would come again every two metres, all along the wall.
        float from = lumps(at / 1.7) * 9.0, part = smoothstep(0.36, 0.64, fract(from));
        vec2 dx = dFdx(on) * SHARPER, dy = dFdy(on) * SHARPER;
        vec2 here = on + hash(vec3(floor(from), 3.0, 7.0)).xy, next = on + hash(vec3(floor(from) + 1.0, 3.0, 7.0)).xy;
        if (part < 1.0) {
            tint = textureGrad(sampler2D(finishes[which], again_sampler), here, dx, dy).rgb;
            touch = textureGrad(sampler2D(finishes[which + 1u], again_sampler), here, dx, dy).rgb;
        }
        if (part > 0.0) {
            vec3 its = textureGrad(sampler2D(finishes[which], again_sampler), next, dx, dy).rgb;
            vec3 feel = textureGrad(sampler2D(finishes[which + 1u], again_sampler), next, dx, dy).rgb;
            tint = part < 1.0 ? mix(tint, its, part) : its;
            touch = part < 1.0 ? mix(touch, feel, part) : feel;
        }
    } else {
        tint = texture(sampler2D(finishes[which], again_sampler), on, FINER).rgb;
        touch = texture(sampler2D(finishes[which + 1u], again_sampler), on, FINER).rgb;
    }
    diffuse *= tint * even;
    // The same sheet, seven times as big, for no two metres to be alike.
    float broad = texture(sampler2D(finishes[which], again_sampler), on * 0.137 + 0.37).g * even;
    diffuse *= mix(1.0, broad, 0.6 * dirt);
    // What mops and shoes leave at the foot of a wall.
    float low = flat_one ? 0.0 : 1.0 - smoothstep(0.02, 0.45, at.z + (broad - 1.0) * 0.6);
    diffuse *= 1.0 - 0.30 * dirt * low;
    // And as high as a shoe gets, where shoes have hit it: short strokes, pale and dull.
    float from_the_floor = flat_one ? 0.0 : smoothstep(0.012, 0.045, at.z) * (1.0 - smoothstep(0.10, 0.22, at.z));
    if (from_the_floor > 0.0 && max(length(dFdx(at)), length(dFdy(at))) < 0.006) {
        float stroke = smoothstep(0.68, 0.76, lumps(vec3((at.x + at.y) / 0.045, at.z / 0.0042 + 2.0 * lumps(at / 0.09), 5.0)));
        stroke *= from_the_floor * smoothstep(0.48, 0.62, lumps(at / 0.16 + 9.0));
        diffuse = mix(diffuse, diffuse * 1.9 + 0.012, 0.75 * stroke);
        shine.a += 0.20 * stroke;
    }
    shine.a = clamp(shine.a * touch.b * 2.0 * mix(1.0, 1.9 - 0.9 * broad, 0.6 * dirt) + 0.12 * dirt * low, 0.06, 1.0);
    vec2 lean = (touch.rg * 2.0 - 1.0) * bump;
    n = normalize(n + one * lean.x + other * lean.y);
#endif
}

#ifndef TURNED
// What is too fine for a piece's corners: the hairlines and the grease of fingers
// that only its shine shows, and the dust on what looks up. Laid from the three
// axes, as `sheets_to_engine.handled` made it and as much as `surfaces.py` does.
void handled(vec3 face, inout vec3 diffuse, inout vec4 shine) {
    const float PER_METRE = 1.0 / 0.24;
    uint which = ((shape.flags & 16384u) != 0u ? uint(shape.turn[1].z) : shape.sheet) * 2u + 1u;
    vec3 share = pow(abs(face), vec3(8.0));
    share /= share.x + share.y + share.z;
    vec3 found = share.x * texture(sampler2D(finishes[which], again_sampler), at.yz * PER_METRE).rgb
        + share.y * texture(sampler2D(finishes[which], again_sampler), at.xz * PER_METRE + 0.31).rgb
        + share.z * texture(sampler2D(finishes[which], again_sampler), at.xy * PER_METRE + 0.62).rgb;
    float polished = 1.0 - smoothstep(0.42, 0.70, shine.a);
    vec2 more = found.rg * 2.0 - 1.0;
    shine.a = clamp(shine.a + (more.x * 0.16 + more.y * 0.16) * polished, 0.05, 1.0);
    // Hardly there: any more, and it would look as if it had snowed in the case.
    float dust = found.b * found.b * smoothstep(0.45, 0.98, face.z) * mix(0.10, 0.24, polished);
    diffuse = mix(diffuse, vec3(0.30, 0.27, 0.23), dust);
    shine = mix(shine, vec4(0.03, 0.03, 0.03, 0.95), dust);
}

#ifndef TURNED
vec2 chance_at(vec2 cell) {
    return fract(sin(vec2(dot(cell, vec2(127.1, 311.7)), dot(cell, vec2(269.5, 183.3)))) * 43758.5453);
}

// Leather on something flat: pebbles of two or three millimetres with a crease
// between each and the next, worn smooth in clouds. As `desk._leather` has it,
// whose grain is finer than its corners are apart. `relief`, how much more or less
// light falls on each side of a pebble than on what is flat.
void grained(vec3 face, vec3 v, inout vec3 diffuse, inout vec4 shine, inout vec3 n, inout float bumpy, out float relief) {
    const float PEBBLE = 0.0027;
    relief = 1.0;
    vec2 on = at.xy / PEBBLE, cell = floor(on);
    // Where a pebble is smaller than a point or two there is nothing to see.
    float fades = 1.0 - smoothstep(0.28, 0.75, max(length(dFdx(on)), length(dFdy(on))));
    // Each a dome round its middle: how far the two nearest ones are.
    float one = 9.0, other = 9.0;
    vec2 to_one = vec2(0.0), to_other = vec2(0.0);
    for (int x = -1; x <= 1; x++)
        for (int y = -1; y <= 1; y++) {
            vec2 near = cell + vec2(x, y);
            vec2 off = near + 0.15 + 0.7 * chance_at(near) - on;
            float far = dot(off, off);
            if (far < one) { other = one; to_other = to_one; one = far; to_one = off; }
            else if (far < other) { other = far; to_other = off; }
        }
    float edge = dot(0.5 * (to_one + to_other), normalize(to_other - to_one + 1e-5));
    float crease = 1.0 - smoothstep(0.02, 0.24, edge);
    vec2 lean = -to_one * 0.34 + normalize(to_other - to_one + 1e-5) * crease * 0.42;
    float worn = 0.5 + 0.5 * sin(at.x * 23.0 + 1.7 * sin(at.y * 31.0)) * sin(at.y * 19.0 + 1.3 * sin(at.x * 27.0));
    lean *= fades * mix(1.0, 0.45, worn);
    diffuse *= mix(1.0, 1.10 - 0.55 * crease, fades);
    n = normalize(n + vec3(lean, 0.0) * step(0.7, face.z));
    shine.a = mix(0.46, 0.33, worn) + 0.10 * (1.0 - fades);
    // Most of its light comes from the lamp of the desk.
    vec3 to_lamp = normalize(frame.lamps[3].at.xyz - at);
    if (frame.lamps[3].light.r > 0.0)
        relief = clamp(max(dot(n, to_lamp), 0.0) / max(dot(face, to_lamp), 0.15), 0.35, 1.7);
}
#endif

#ifndef TURNED
// Wool as a uniform is made of: a twill, whose ridges go up aslant, two to a millimetre and a
// half; between them it is darker, and the nap on them is what light catches from the side.
void woven(vec3 face, vec3 v, inout vec3 diffuse, inout vec4 shine, inout vec3 n) {
    const float RIDGE = 0.00075;
    vec3 share = abs(face);
    vec2 on = share.z > max(share.x, share.y) ? at.xy : vec2(share.x > share.y ? at.y : at.x, at.z);
    float across = (on.x * 0.55 + on.y * 0.835) / RIDGE, along = (on.x * 0.835 - on.y * 0.55) / RIDGE;
    // Where a ridge is smaller than a point or two there is nothing to see but their mean.
    float fades = 1.0 - smoothstep(0.25, 0.70, max(fwidth(across), fwidth(along) * 0.5));
    float ridge = 0.5 + 0.5 * sin(6.2831853 * across + 0.7 * sin(3.14159265 * along));
    // Some threads took more of the dye, a hand's breadth of them or a few.
    vec2 cell = floor(vec2(along * 0.5, across));
    float thread = chance_at(cell).x - 0.5;
    float cloud = sin(at.x * 41.0 + 2.1 * sin(at.z * 33.0)) * sin(at.z * 37.0 + 1.7 * sin(at.y * 29.0));
    diffuse *= mix(1.0, 0.62 + 0.76 * ridge + 0.34 * thread, fades) * (1.0 + 0.09 * cloud);
    // The nap: looked at from the side, wool is paler.
    float aslant = pow(1.0 - clamp(abs(dot(face, v)), 0.0, 1.0), 3.0);
    diffuse += diffuse * 1.6 * aslant + vec3(0.010, 0.011, 0.013) * aslant;
    vec3 side = normalize(cross(face, vec3(0.31, 0.22, 0.93)));
    n = normalize(n + side * (0.30 * fades * cos(6.2831853 * across)));
    shine = vec4(vec3(0.020), 0.95);
}
#endif

#ifndef TURNED
// How near one is to where one of so many threads leaves, all round, in metres along the edge
// that far from the middle.
float by_a_thread(vec2 p, float many, float first) {
    float turn = fract(atan(p.y, p.x) / (2.0 * PI) * many - first + 0.5) - 0.5;
    return abs(turn) * 2.0 * PI / many * length(p);
}

// The stone of the fountain: veined all through and not only on its face, for no sheet to show
// where it ends on what is round, and with veins thinner than its corners are apart. Each block
// of the parapet comes from another place of the quarry (`fountain.py` has as many). Its edges
// are pale with use and its corners dark; and where there is always water there is lime, and it
// is wet.
void veined(vec3 face, inout vec3 diffuse, inout vec4 shine, inout vec3 n) {
    // From its middle, for the numbers to be small; and how big a point of the screen is there.
    vec3 p = vec3(at.xy - frame.pool.xy, at.z), dx = dFdx(at), dy = dFdy(at);
    float point = max(length(dx), length(dy)), far = length(p.xy), water = frame.pool.w;
    // How much it bends there, for a metre: an edge, over nought, and a corner under it.
    vec3 bent_x = dFdx(face), bent_y = dFdy(face);
    float bends = dot(bent_x, dx) / max(dot(dx, dx), 1e-9) + dot(bent_y, dy) / max(dot(dy, dy), 1e-9);
    float block = far > frame.pool.z - 0.03 && at.z > water ? floor(atan(p.y, p.x) / (2.0 * PI) * 16.0 + 0.0001) : 20.0;
    vec2 chance = fract(sin(vec2(block * 12.9898, block * 78.233)) * 43758.5453);
    vec3 q = p + vec3(chance * 7.0, chance.x * 3.0);
    // Hardly any clouds: soft and as big as they are, anybody would take them for a picture
    // out of focus. What says it is stone is what has an edge: its veins and its crystals.
    float mottled = cloud(q * 3.1, 2);
    vec3 stone = mix(vec3(0.318, 0.303, 0.278), vec3(0.356, 0.340, 0.311), smoothstep(0.30, 0.68, mottled));
    stone *= 0.92 + 0.16 * chance.y;
    // Which way each kind goes and how far apart they are; and how wide, and how dark. A few
    // are thick and most are as hairs, that are only seen from near.
    const vec4 WAYS[4] = vec4[](vec4(0.62, 0.38, 0.69, 0.56), vec4(-0.44, 0.71, 0.55, 0.190), vec4(0.80, -0.36, 0.48, 0.066), vec4(-0.31, -0.80, 0.51, 0.027));
    const vec2 LOOKS[4] = vec2[](vec2(0.0030, 0.60), vec2(0.0018, 0.72), vec2(0.00085, 0.66), vec2(0.00040, 0.50));
    // Stone gives way in splinters: their edges are ragged, as small as one looks.
    float ragged_by = point < 0.003 ? (lumps(q / 0.0070) - 0.5) * 0.0020 + (lumps(q / 0.0021) - 0.5) * 0.0007 : 0.0;
    float veins = 0.0, by_a_thick_one = 0.0;
    int kinds = point < 0.0014 ? 4 : point < 0.004 ? 3 : 2;
    for (int k = 0; k < kinds; k++) {
        vec2 line = strand(q, WAYS[k].xyz, WAYS[k].w);
        // Some are hardly there, and none is from end to end. The small ones leave the thick
        // ones: there are more of them round each.
        float some = mix(0.20, 1.0, smoothstep(0.10, 0.70, line.y)) * smoothstep(0.34, 0.46, lumps(q / (2.2 * WAYS[k].w) + 31.0) + 0.16 * by_a_thick_one);
        // Each swells and thins out along its way.
        float thin = LOOKS[k].x * (0.12 + some) * (0.45 + 1.1 * lumps(q / (0.30 * WAYS[k].w) + 13.0));
        float off = abs(line.x + ragged_by * min(LOOKS[k].x / 0.0021, 1.0)), wide = max(thin, 0.55 * point);
        // With an edge, a point of the screen wide and no more. Thinner than one, as dark as
        // what there is of it in it.
        float there = clamp((wide - off) / max(point, 0.00012) + 0.5, 0.0, 1.0) * thin / wide * some;
        // The thick ones have closed again inside, paler and yellow with iron.
        float inside = k < 2 ? smoothstep(0.55, 0.15, off / wide) * step(3.0 * point, wide) : 0.0;
        veins = max(veins, there * LOOKS[k].y * (1.0 - 0.45 * inside));
        if (k == 0) by_a_thick_one = exp(-off / 0.07) * some;
    }
    // Crystals of a millimetre or two that shine each on its own, and pits where one is missing.
    float grain = point < 0.0022 ? 1.0 - smoothstep(0.0009, 0.0022, point) : 0.0, pits = 0.0;
    if (grain > 0.0) {
        vec3 crystal = hash(floor(q / 0.0013 + 0.7 * vec3(lumps(q / 0.0016), lumps(q / 0.0016 + 5.0), lumps(q / 0.0016 + 9.0))) + 11.0);
        stone *= 1.0 + 0.13 * (crystal.x - 0.5) * grain;
        pits = smoothstep(0.80, 0.86, lumps(q / 0.0042 + 23.0)) * grain;
        stone *= 1.0 - 0.45 * pits;
    }
    stone = mix(stone, vec3(0.050, 0.047, 0.046), veins);
    // It was polished by hand, a long time ago: duller in sweeps, along the veins, that are
    // softer, and in whatever is missing.
    float sweeps = cloud(vec3(p.xy * 2.6, p.z * 9.0) + 5.0, 3);
    float rough = 0.085 + 0.15 * smoothstep(0.40, 0.72, sweeps) + 0.12 * veins + 0.30 * pits;
    float high = 0.00011 * lumps(p / 0.034) - 0.00005 * veins - 0.00012 * pits;
    // What hands, clothes and a cloth have done to its edges, and what they never got out of
    // its corners. An edge has lost chips, and shines in bits.
    float worn = smoothstep(14.0, 60.0, bends), grime = smoothstep(-8.0, -60.0, bends);
    float chipped = worn * smoothstep(0.50, 0.62, cloud(q / 0.0065 + 3.0, 2)) * smoothstep(0.0045, 0.0018, point);
    stone = mix(stone, vec3(0.500, 0.480, 0.440), 0.34 * worn + 0.30 * chipped);
    rough += 0.10 * worn + 0.42 * chipped;
    high -= 0.00022 * chipped;
    stone = mix(stone, vec3(0.050, 0.045, 0.034), 0.70 * grime);
    rough += 0.30 * grime;

    // Where water goes. By its level, on all that is in the pool; under each thread that leaves
    // the bowl, and down its outside; and round each mouth of the drum.
    float ragged = cloud(p * 13.0 + 3.0, 2) - 0.5, inside = 1.0 - smoothstep(frame.pool.z + 0.04, frame.pool.z + 0.07, far);
    float over = at.z - water + 0.05 * ragged, by_it = inside * (1.0 - smoothstep(0.015, 0.075, over));
    float lip = step(1.2, far) * (1.0 - smoothstep(1.62, 1.70, far)) * step(0.45, at.z), runs = 0.0;
    if (lip > 0.0) runs = lip * exp(-pow(by_a_thread(p.xy, frame.falls.z, frame.falls.w) / 0.045, 2.0)) * smoothstep(0.35, 0.62, 0.5 + 2.2 * ragged + 0.25 * at.z);
    float drum = step(at.z, 1.32) * (1.0 - smoothstep(0.60, 0.68, far)) * step(0.60, at.z);
    if (drum > 0.0) runs = drum * exp(-pow(by_a_thread(p.xy, 10.0, 0.0) / 0.055, 2.0)) * (1.0 - smoothstep(1.10, 1.16, at.z));
    // Lime: a crust a hand over the water, on what stands, and in the edges of what runs. It is
    // a bloom that thickens little by little, with grains in it.
    float crust = inside * smoothstep(-0.010, 0.020, over) * (1.0 - smoothstep(0.030, 0.110, over)) * step(at.z, 0.70) * (1.0 - 0.85 * abs(face.z));
    crust = max(crust, runs * (1.0 - runs) * 2.2) * (0.30 + 0.70 * smoothstep(0.30, 0.74, cloud(p * 21.0 + 11.0, 2)));
    crust *= 0.72 + 0.56 * (lumps(p / 0.0030) - 0.2) * smoothstep(0.0040, 0.0012, point);
    float wet = max(by_it, runs);
    stone = mix(stone, stone * vec3(0.52, 0.55, 0.46), 0.85 * wet);
    stone = mix(stone, vec3(0.034, 0.044, 0.026), 0.65 * inside * (1.0 - smoothstep(-0.03, 0.02, over)));
    crust = clamp(crust, 0.0, 1.0);
    stone = mix(stone, vec3(0.440, 0.424, 0.376), 0.62 * crust);
    // And where it splashes, on top of the parapet and of the lip of the bowl: drops that are
    // still there, as clear as glass, and the pale ring that others left, that ate the polish.
    float splashed = smoothstep(0.55, 0.95, face.z) * (lip > 0.0 ? 0.8 : smoothstep(frame.pool.z + 0.42, frame.pool.z + 0.05, far) * step(frame.pool.z - 0.05, far) * step(water, at.z));
    if (splashed > 0.0 && point < 0.004) {
        vec2 cell = p.xy / 0.021, middle = floor(cell);
        for (int k = 0; k < 4; k++) {
            vec2 one = middle + vec2(k & 1, k >> 1) - 1.0 + step(0.5, cell - middle);
            vec3 drop = hash(vec3(one, 47.0));
            if (drop.z > 0.62 * splashed) continue;
            float wide = 0.0016 + 0.0052 * drop.x * drop.x, off = length((cell - one - 0.30 - 0.40 * drop.xy) * 0.021);
            off += (lumps(p / 0.0035) - 0.5) * 0.0010;
            float inside_it = clamp((wide - off) / max(point, 0.0002) + 0.5, 0.0, 1.0);
            if (drop.y > 0.45) {
                wet = max(wet, inside_it);
                high += 0.00090 * sqrt(max(1.0 - off * off / (wide * wide), 0.0)) * (wide / 0.0068);
            } else {
                float ring = inside_it * smoothstep(0.55, 0.90, off / wide);
                rough += 0.22 * inside_it + 0.18 * ring;
                stone = mix(stone, vec3(0.430, 0.415, 0.370), 0.30 * ring);
            }
        }
    }
    diffuse = stone;
    shine.a = clamp(mix(rough, 0.055, 0.92 * wet) + 0.45 * crust, 0.05, 0.85);
    n = raised(n, high * (1.0 - smoothstep(0.0025, 0.0070, point)));
}
#endif

#ifndef TURNED
// The letters of the teletype, five dots by seven: the first six rows of each, five bits to a
// row from the top, and the last one. In the order `teletype.rs` has them.
const uvec2 TYPES[42] = uvec2[](
    uvec2(0u, 0u), uvec2(597347886u, 14u), uvec2(138547588u, 14u), uvec2(545457710u, 31u), uvec2(571672110u, 14u), uvec2(100214978u, 2u),
    uvec2(571537951u, 14u), uvec2(589250822u, 14u), uvec2(276957247u, 8u), uvec2(588727854u, 14u), uvec2(68666926u, 12u), uvec2(589284910u, 17u),
    uvec2(589252158u, 30u), uvec2(587743790u, 14u), uvec2(588826174u, 30u), uvec2(554648095u, 31u), uvec2(554648095u, 16u), uvec2(589021742u, 15u),
    uvec2(589284913u, 17u), uvec2(138547342u, 14u), uvec2(606144583u, 12u), uvec2(625758801u, 17u), uvec2(554189328u, 31u), uvec2(588961649u, 17u),
    uvec2(588896049u, 17u), uvec2(588826158u, 14u), uvec2(554649150u, 16u), uvec2(626574894u, 13u), uvec2(625952318u, 17u), uvec2(35078671u, 30u),
    uvec2(138547359u, 4u), uvec2(588826161u, 14u), uvec2(353945137u, 4u), uvec2(928695857u, 17u), uvec2(581052977u, 17u), uvec2(138553905u, 4u),
    uvec2(545392703u, 31u), uvec2(603502722u, 17u), uvec2(402653184u, 12u), uvec2(458752u, 0u), uvec2(415248768u, 0u), uvec2(146800640u, 8u));

// Whether there is ink on that place of its paper, in metres from its lower left corner.
float inked(vec2 on) {
    // How wide and tall a letter is with what goes before the next, how far from the side they
    // begin and how high the one being typed is.
    const vec2 CELL = vec2(0.00905, 0.0190), FROM = vec2(0.0085, 0.0235);
    vec2 cell = (on - FROM) / CELL + vec2(0.0, 1.0 - frame.typing.x);
    // From the line being typed up, each older than the one under it.
    int line = int(floor(-cell.y)) + 1, column = int(floor(cell.x));
    if (line < 0 || line > 7 || column < 0 || column > 21) return 0.0;
    int n = line * 22 + column;
    uint which = frame.typed[n / 16][(n % 16) / 4] >> uint(n % 4 * 8) & 0xffu;
    // Six dots by nine, with the last ones empty.
    vec2 dot_at = vec2(fract(cell.x) * 6.0, 9.0 - fract(cell.y) * 9.0 - 1.0);
    ivec2 dots = ivec2(floor(dot_at));
    if (which == 0u || dots.x > 4 || dots.y < 0 || dots.y > 6) return 0.0;
    uvec2 type = TYPES[min(which, 41u)];
    uint row = dots.y < 6 ? type.x >> uint(dots.y * 5) & 31u : type.y;
    // A little more than a dot each, for them to touch.
    vec2 off = abs(fract(dot_at) - 0.5);
    return (row >> uint(4 - dots.x) & 1u) == 1u && length(off) < 0.62 ? 1.0 : 0.0;
}

// The paper of the teletype, with what it has typed. As dark as how much of each point of the
// screen is ink: a dot is hardly as big as one of them.
void typed(inout vec3 diffuse) {
    vec3 from = at - shape.turn[0];
    vec2 on = vec2(dot(from, shape.turn[1]), dot(from, shape.turn[2]));
    vec2 x = dFdx(on), y = dFdy(on);
    float ink = 0.0;
    for (int j = 0; j < 3; j++)
        for (int k = 0; k < 3; k++) ink += inked(on + x * (float(j) - 1.0) / 3.0 + y * (float(k) - 1.0) / 3.0) / 9.0;
    diffuse = mix(diffuse, vec3(0.022, 0.020, 0.030), 0.92 * ink);
}
#endif

// Which way the water looks there: that of the bowl moves in its own way.
vec3 of_the_waves(vec3 at) {
    float now = frame.moon_light.w;
    vec2 lean = at.z > frame.pool.w + BOWL ? slope_in_the_bowl(at.xy, now) : slope(at.xy, now);
    return normalize(vec3(-lean, 1.0));
}

#ifndef TURNED
// The first light of the day, at the end: what the sky sends in by the skylight, as something
// white would send it back. Under the balcony, only from where some of the sky is seen.
vec3 dawned(vec3 at, vec3 n) {
    // Two corners of the skylight and of the hole the balcony goes round (`plan.py`).
    const vec4 SKYLIGHT = vec4(7.2, 2.6, 18.0, 13.4), HOLE = vec4(5.8, 1.2, 19.4, 14.8);
    const float ROOF = 8.0, BALCONY = 4.3, WIDE = 90.0;
    if (frame.sky.a <= 0.0 || at.x < 4.5 || at.y < -0.2 || at.y > 16.2) return vec3(0.0);
    vec3 to = vec3(clamp(at.xy, SKYLIGHT.xy + 3.0, SKYLIGHT.zw - 3.0), ROOF) - at;
    float open = 1.0;
    if (at.z < BALCONY) {
        vec2 past = at.xy + to.xy * ((BALCONY - at.z) / to.z), in_it = min(past - HOLE.xy, HOLE.zw - past);
        open = smoothstep(-0.8, 0.8, min(in_it.x, in_it.y));
    }
    float away = dot(to, to), up = to.z / sqrt(away), lit = max(dot(n, to) / sqrt(away), 0.0);
    // And what the room makes of it, that has no side.
    return frame.sky.rgb * (open * lit * up * WIDE / (PI * away + WIDE) + 0.10 + 0.05 * n.z);
}
#endif

// What a polished floor shows: the museum as it is seen from under it, looked at
// where each of the tiny faces it has turns what is seen. The further from the
// floor what is reflected is, the more blurred.
vec3 in_the_floor(vec3 v, vec3 n, float rough) {
    const int LOOKS = 12;
    // How far aside and how much round, each by its own chance, and never the
    // same from one picture to the next (Roberts, 2018).
    vec2 point = gl_FragCoord.xy;
    vec2 chance = fract(52.9829189 * fract(vec2(dot(point, vec2(0.06711056, 0.00583715)),
                                                dot(point.yx + 23.0, vec2(0.06711056, 0.00583715))))
                        + mod(frame.lens.z, 1024.0) * vec2(0.7548776662, 0.5698402910));
    vec2 size = vec2(textureSize(depths, 0));
    float eye_far = distance(at, frame.eye.xyz), here = frame.lens.w / gl_FragCoord.z, aslant = eye_far / here;
    float a = rough * rough;
    // Each look stands for all that falls between it and the next: it sees the
    // reflection in the size where that is a point. With the sharp one, a strip
    // of light two points thick ends in the teeth of a saw.
    float a_radian = length(vec3(frame.now[0].x, frame.now[1].x, frame.now[2].x)) * 0.5
        * float(textureSize(sampler2D(in_pane[6], smooth_sampler), 0).x);
    float apart = 4.0 * a * sqrt(0.92 / float(LOOKS)) * sqrt(max(dot(n, v), 0.05)) * a_radian;
    vec3 side = normalize(cross(n, vec3(0.0, 1.0, 0.0))), other = cross(n, side), found = vec3(0.0);
    vec2 uv = gl_FragCoord.xy / size;
    float gone = 0.0, smallest = float(textureQueryLevels(sampler2D(in_pane[6], smooth_sampler)) - 1);
    for (int k = 0; k < LOOKS; k++) {
        // How far it is where the last look ended: the first, straight down.
        float depth = textureLod(sampler2D(in_floor_depth, exact_sampler), uv, 0.0).r;
        float away = min((frame.lens.w / max(depth, 1e-4) - here) * aslant, 25.0);
        gone = k == 0 ? max(away, 0.0) : mix(gone, max(away, 0.0), 0.3);
        float share = (float(k) + chance.x) / float(LOOKS) * 0.92;
        float angle = float(k) * 2.39996323 + chance.y * 2.0 * PI;
        float lean = a * sqrt(share / (1.0 - share));
        vec3 h = normalize(n + (side * cos(angle) + other * sin(angle)) * lean);
        vec3 way = reflect(-v, h);
        way.z = max(way.z, 0.01);
        // The other self of where it ends is where the picture has it.
        vec3 there = at + way * gone;
        vec4 on = frame.now * vec4(there.xy, 2.0 * at.z - there.z, 1.0);
        uv = clamp(on.xy / max(on.w, 1e-3) * 0.5 + 0.5, vec2(0.002), vec2(0.998));
        float wide = apart / (1.0 - share) * gone / (eye_far + gone);
        float which = clamp(log2(max(wide, 1.0)) - 0.4, 0.0, smallest);
        // Each look somewhere else inside its point: made smaller, these are wide,
        // and the edge of a lamp would go from one to the next in steps.
        vec2 aside = fract(chance.yx + float(k) * vec2(0.7548776662, 0.5698402910)) - 0.5;
        aside *= exp2(which) / vec2(textureSize(sampler2D(in_pane[6], smooth_sampler), 0));
        found += capped(textureLod(sampler2D(in_pane[6], smooth_sampler), uv + aside, which).rgb, 4.0);
    }
    return found / float(LOOKS);
}
#endif

void main() {
#ifdef TURNED
    // Neither the floor nor what is under it is seen in it.
    if (at.z < frame.panes.y + 0.002) discard;
#endif
    vec3 diffuse = of_corner_diffuse, still = of_corner_still;
    vec4 shine = of_corner_shine;
    vec3 v = normalize(frame.eye.xyz - at), n = way_of(facing, v);
    vec3 smooth_way = dot(n, v) < 0.0 ? reflect(n, v) : n, bent = fwidth(n);
#ifdef ONLY_THE_S
    {
        // The S: all that is seen of it is what comes out of its glass.
        bool turns = (shape.flags & 2048u) != 0u;
        mat3 rest_way = turns ? transpose(mat3(shape.through)) : mat3(1.0);
        vec3 rest_at = turns ? rest_way * (at - shape.through[3].xyz) : at, l;
        float far, shown;
        vec3 got = torch_light(at + smooth_way * 0.0006, noise_at(gl_FragCoord.xy), l, far, shown);
        vec3 of_torch = got.r > 0.0 ? torch_shine(smooth_way, v, l, far, 0.05) * 0.043 * shown * got : vec3(0.0);
        // Hotter, it is whiter: at the end it hardly has any colour left.
        float hot = smoothstep(0.08, 0.75, still.b / max(still.r, 1e-3));
        vec3 burns = still.r * mix(vec3(1.0, 0.74, 0.40), vec3(1.0, 0.96, 0.90), hot);
        light = vec4(of_the_amber(at, v, rest_way, rest_at, burns, of_torch), 1.0);
#ifdef RAYS
        by_torch = vec4(0.0, 0.0, 0.0, 1.0);
        of_shine = of_bounce = vec4(0.0, 0.0, 0.0, 1.0);
        faces = vec4(folded(smooth_way), 1.0, 1.0);
#endif
        return;
    }
#endif
    bool sheet = shape.kind == 0u;
    // Of what is worn, how much is left: all the rest comes with it taken out.
    float left = 1.0;
    if (sheet && (shape.maps & 2u) != 0u) {
        vec4 found = map(1u);
        diffuse = found.rgb;
        if ((shape.flags & 512u) != 0u) left = found.a;
    }
    if (sheet && (shape.maps & 4u) != 0u) shine = map(2u);
    if ((shape.flags & 16384u) != 0u) finished(smooth_way, diffuse, shine, n);
#ifndef TURNED
    made_of(smooth_way, diffuse, shine, n);
    if ((shape.flags & 131072u) != 0u) handled(smooth_way, diffuse, shine);
#endif
    if ((shape.flags & 262144u) != 0u) {
        // Velvet: its threads stand up, so it is dark looked at straight, and
        // light where it turns away and one sees them from the side.
        diffuse *= 0.45 + 2.4 * pow(1.0 - clamp(dot(smooth_way, v), 0.0, 1.0), 2.2);
        shine = vec4(vec3(0.012), 1.0);
    }
    float bumpy = 0.0, relief = 1.0;
#ifndef TURNED
    if ((shape.flags & 1048576u) != 0u) grained(smooth_way, v, diffuse, shine, n, bumpy, relief);
    if ((shape.flags & 268435456u) != 0u) woven(smooth_way, v, diffuse, shine, n);
    if ((shape.flags & 536870912u) != 0u) veined(smooth_way, diffuse, shine, n);
    if ((shape.flags & 1073741824u) != 0u) typed(diffuse);
#endif
#ifndef TURNED
    if (sheet && (shape.maps & 8u) != 0u) {
        vec4 painted = map(3u);
        vec3 way = painted.xyz * 2.0 - 1.0;
        float whole = length(way);
        if (painted.a > 0.5 && whole > 0.3) {
            n = normalize(shape.turn * way);
            // Bumps too small to be seen one by one: joined, their ways come
            // out shorter, and what they do is spread the shine (Toksvig).
            bumpy = max(1.0 / whole - 1.0, 0.0);
        }
    }
#endif
#ifndef TURNED
    // From behind, what a sheet has printed hardly shows through.
    if ((shape.flags & 33554432u) != 0u && dot(n, v) < 0.0) diffuse = mix(diffuse, vec3(0.60, 0.55, 0.42), 0.82);
#endif
    if (dot(n, v) < 0.0) n = reflect(n, v);
#ifdef TURNED
    // Seen in a pane, a tenth of it at most: the edge of a shadow can be hard.
    const float chance = -1.0;
#else
    float chance = noise_at(gl_FragCoord.xy);
#endif
    // What the wafer has where this is: how far apart its lines are.
    vec3 fell = vec3(0.0), lines = vec3(1600.0, 0.0, 1.0);
    if ((shape.flags & 32768u) != 0u && shape.maps >= 2u) {
        // One processor beside another, or one by itself, as `pieces/wafer.py`
        // has them; the street between them is bare.
        const vec2 DIE = vec2(0.02310, 0.01760);
        vec3 from = at - shape.turn[0];
        vec2 on = vec2(dot(from, shape.turn[1]), dot(from, shape.turn[2]));
        vec2 share = on / DIE + 0.5, dx = dFdx(share), dy = dFdy(share);
        if (shape.maps == 2u) share = fract(share);
        uint which = shape.sheet * 2u;
        shine.rgb = textureGrad(sampler2D(finishes[which], again_sampler), share, dx, dy).rgb;
        lines = textureGrad(sampler2D(finishes[which + 1u], again_sampler), share, dx, dy).rgb * vec3(3000.0, 3000.0, 1.0);
        vec2 to_street = (0.5 - abs(share - 0.5)) * DIE;
        float bare = 1.0 - smoothstep(0.00006, 0.00006 + length(fwidth(on)), min(to_street.x, to_street.y));
        if (shape.maps == 2u) bare = max(bare, smoothstep(0.1468, 0.1472, length(on)));
        shine = vec4(mix(shine.rgb, vec3(0.34), bare), 0.085);
        lines.z *= 1.0 - bare;
        diffuse = vec3(0.0);
    }
    // What gives light comes from `case.vert` as bright as it is now.
    if ((shape.flags & 4096u) == 0u && (shape.flags & 1024u) != 0u) {
#ifdef RAYS
        // The map of the moon has a point to each centimetre: what is thinner than that has no
        // shade in it, and what touches something is a little apart from its own. It says what
        // comes from far, and a short ray, what is near.
        bool by_ray = traces(LAMPS_BY_RAYS);
        fell = of_the_museum(at, n, still, of_corner_later, shape.silver.x, by_ray ? NO_MOON : chance);
        float moonlit = dot(n, frame.moon_way.xyz);
        if (by_ray && moonlit > 0.0 && frame.moon_light.g > 0.0) {
            const float NEAR = 1.2;
            float there = in_the_moon(at + n * 0.012, chance);
            if (there > 0.0)
                fell += frame.moon_light.rgb * moonlit / PI * beside_the_s() * there
                    * seen_by_ray(at + smooth_way * (0.0010 + 0.0006 * distance(at, frame.eye.xyz)), frame.moon_way.xyz * NEAR, 0.0045 * NEAR, 0.0, chance);
        }
        fell *= relief;
#else
        fell = of_the_museum(at, n, still, of_corner_later, shape.silver.x, chance) * relief;
#endif
#ifndef TURNED
        fell += danced(at, n) + dawned(at, n);
#endif
        still = diffuse * fell;
#ifndef TURNED
        if ((shape.flags & 8192u) != 0u) {
            // Through the water: the bottom of the pool, or the stone of the bowl.
            vec3 wave = of_the_waves(at);
            float through = 1.0 - pow(1.0 - clamp(dot(v, wave), 0.0, 1.0), 5.0);
            still = through * (at.z > frame.pool.w + BOWL ? vec3(0.16, 0.17, 0.15) * fell : under_the_water(at, v, wave, fell));
        }
#endif
        // The lamps aren't in any mirror: of a metal, about what it would send
        // of a light that came from all over. The rest hardly shines but where a
        // lamp is seen in it: with more, what is printed goes grey.
        float metal = clamp((max(shine.r, max(shine.g, shine.b)) - 0.06) / 0.12, 0.0, 1.0);
        vec3 all_over = shine.rgb * fell * mix(0.10, 0.10 + 0.55 * shine.a, metal);
#ifndef TURNED
        // And a mirror sends none of it: it would be a veil over all that is in it.
        if (shape.kind == 1u && uint(max(shape.turn[2].x, 0.0)) == OF_MIRROR) all_over = vec3(0.0);
#endif
        still += all_over;
    }
    else if ((shape.flags & 4096u) != 0u) {}
    else if (sheet && (shape.maps & 1u) != 0u) still = map(0u).rgb;
    // Without its light worked out yet, a little of the night's from above.
    else if ((shape.flags & 1u) == 0u)
        still += diffuse * mix(vec3(0.004, 0.005, 0.008), vec3(0.022, 0.030, 0.050), 0.5 + 0.5 * n.z);

    float seen = max(dot(n, v), 1e-3), rough = clamp(shine.a, 0.045, 1.0);
    rough = min(rough_here(sqrt(sqrt(pow(rough, 4.0) + min(bumpy, 0.25))), bent), 1.0);
    if ((shape.flags & 64u) != 0u) {
        // The lamp behind a pilot's glass is hot in the middle and dies away
        // towards the rim, as `surfaces.pilot_lens` has it. Its sheet was
        // worked out looking straight at every point of it.
        const vec3 HOT = vec3(1.0, 0.34, 0.045) * 1.15;
        float rim = smoothstep(0.02, 0.62, 1.0 - seen);
        still = max(still - HOT, 0.0)
            + mix(vec3(1.0, 0.34, 0.045), vec3(0.75, 0.075, 0.004), rim) * mix(1.15, 0.20, rim);
    }

    vec3 l;
    float far, shown;
    // From a hair over it, more the more aslant the light comes, or it would
    // shade itself; any more, and the edge of a paper comes out of its shadow.
    vec3 to_torch = normalize(frame.torch_at.xyz - at);
    float aslant = 1.0 - clamp(dot(smooth_way, to_torch), 0.0, 1.0), lit = dot(n, to_torch);
    vec3 of_torch = vec3(0.0), got = vec3(0.0);
    // The further it is, the coarser its shadows are.
    float hair = mix(0.0001, 0.0006, aslant) * max(distance(frame.torch_at.xyz, at) / 0.6, 1.0);
    // Shadows are dear: not for what faces away.
#ifdef RAYS
    // A ray will tell. But for what splits the light, which the map does.
    if (lit > 0.0) got = torch_open(at + smooth_way * hair, l, far, shown);
#else
    if (lit > 0.0) got = torch_light(at + smooth_way * hair, chance, l, far, shown);
#endif
    if (got.r > 0.0) {
        // By a wall or over a card, the torch would leave them white, and what they say
        // with them: an eye shuts for that part. As a white paper that faced it would be seen
        // there, whichever way this one does: counted as it falls on each side of a thing, they
        // would all end up as bright, and it would be flat.
        float falls = max(got.r, max(got.g, got.b)) * frame.look.x / PI, over = max(falls - 0.9, 0.0);
        got *= (falls - over + over / (1.0 + 0.9 * over)) / max(falls, 1e-6);
        float vh = max(dot(v, normalize(l + v)), 0.0);
        vec3 fresnel = shine.rgb + (max(vec3(1.0 - rough), shine.rgb) - shine.rgb) * pow(1.0 - vh, 5.0);
        // A mirror doesn't shine with it: it shows it, in the hand of whoever has it. Both at once
        // would be twice the light, and the lens would hide him behind it.
        float shines = shape.kind == 1u && uint(max(shape.turn[2].x, 0.0)) == IS_A_MIRROR ? 0.05 : 1.0;
        vec3 shone = torch_shine(n, v, l, far, rough) * fresnel * shown * shines * got;
        of_torch = diffuse / PI * lit * got + shone * held_back(shone, rough);
    }
#ifdef RAYS
    by_torch = vec4(of_torch, left);
    of_torch = vec3(0.0);
    if ((shape.flags & 32768u) != 0u && got.r > 0.0) got *= in_the_torch(at + smooth_way * hair, chance);
#endif
#ifndef TURNED
    if ((shape.flags & 32768u) != 0u) {
        if (shape.maps == 1u) {
            // Tracks round the middle, from 22,5 to 58,3 mm; past what is
            // written, only the groove.
            vec3 out_way = at - shape.turn[0];
            float away = length(out_way);
            float much = away > 0.0535 ? 0.45 : 1.0;
            still += split_all(v, n, out_way / max(away, 1e-4), 1600.0, got, to_torch, fell) * much;
        } else if (lines.z > 0.01) {
            still += (split_all(v, n, shape.turn[1], lines.x, got, to_torch, fell)
                      + split_all(v, n, shape.turn[2], lines.y, got, to_torch, fell)) * lines.z * 1.4;
        }
    }
#endif
    light_here = max(fell, vec3(0.0)) + got * max(lit, 0.0) * 0.15;
    // Off something rough no bump can be told apart, and where one point's
    // reflection ends in the light and the next one's in a shadow, it would show.
    vec3 even = normalize(mix(n, smooth_way, smoothstep(0.12, 0.30, rough)));
    vec3 reflected;
#ifdef RAYS
    // Rougher than this, what is reflected has no edges, and the mirrors are as
    // good without the noise: some of each on the way there. Where there are none, a ray.
    float alone = beyond(at.xy);
    vec2 dull = traces(DULLER_TOO) ? vec2(0.52, 0.68) : vec2(0.28, 0.38);
    dull = mix(dull, max(dull, vec2(0.55, 0.72)), alone);
    float cast_share = frame.moon_way.w > 0.0 ? 1.0 - smoothstep(dull.x, dull.y, rough) : 0.0;
    vec3 sends = of_around(shine.rgb, rough, seen);
    // Of all there is, only a mirror sends light back exactly as it came.
    float how_rough = shape.kind == 1u && uint(max(shape.turn[2].x, 0.0)) == OF_MIRROR ? 0.0 : rough;
    if ((shape.flags & 8192u) != 0u) {
        // Each point of the water sends its own ray where its wave turns it.
        even = of_the_waves(at);
        sends = vec3(mix(0.02, 1.0, pow(1.0 - clamp(dot(v, even), 0.0, 1.0), 5.0)));
        // With one ray to each, what it reflects would end in teeth: a hair to each side.
        (cast_share = 1.0, how_rough = 0.045);
    }
    if ((shape.flags & 1024u) != 0u && abs(at.z) < 0.002 && smooth_way.z > 0.99 && (int(frame.panes.x) >> 6 & 1) == 1)
        cast_share = 0.0;
    of_shine = vec4(sends * cast_share * left * open_to_the_s(at), left);
    faces = vec4(folded(even), how_rough, 1.0);
    if (cast_share >= 1.0) reflected = vec3(0.0);
    else
#endif
#ifndef TURNED
    if ((shape.flags & 8192u) != 0u && (int(frame.panes.x) >> 5 & 1) == 1) {
        // The museum seen from under it, moved as its waves turn what it
        // reflects: what is far, more. Up and down moves more than aside. The bowl is a
        // little higher, and what it reflects, about there.
        vec2 size = vec2(textureSize(depths, 0));
        vec4 moved = frame.now * vec4(at + reflect(-v, of_the_waves(at)) * 3.0, 1.0);
        vec4 flat_way = frame.now * vec4(at + reflect(-v, vec3(0.0, 0.0, 1.0)) * 3.0, 1.0);
        vec2 aside = (moved.xy / moved.w - flat_way.xy / flat_way.w) * 0.5;
        vec2 uv = gl_FragCoord.xy / size + clamp(aside, -0.05, 0.05);
        reflected = capped(textureLod(sampler2D(in_pane[5], smooth_sampler), uv, 0.0).rgb, 4.0)
            * mix(0.02, 1.0, pow(1.0 - seen, 5.0));
    } else if ((shape.flags & 1024u) != 0u && abs(at.z) < 0.002 && smooth_way.z > 0.99
               && (int(frame.panes.x) >> 6 & 1) == 1) {
        reflected = in_the_floor(v, n, rough) * of_around(shine.rgb, rough, seen);
    } else
#endif
    reflected = around(at, reflect(-v, even), even, rough) * of_around(shine.rgb, rough, seen) * open_to_the_s(at);
#ifdef TURNED
    // A mirror that is seen in the one that is being drawn: `draw.rs` has left what it shows
    // where the first pane of the case keeps its own.
    if (shape.kind == 1u && uint(max(shape.turn[2].x, 0.0)) == IS_A_MIRROR && dot(frame.mirror.xyz, frame.mirror.xyz) > 0.5
        && abs(dot(at, frame.mirror.xyz) - frame.mirror.w) < 0.02) {
        vec2 uv = gl_FragCoord.xy / vec2(textureSize(sampler2D(depths, smooth_sampler), 0));
        reflected = capped(textureLod(sampler2D(in_pane[0], smooth_sampler), uv, 0.0).rgb, 8.0) * of_around(shine.rgb, rough, seen);
    }
#endif
#ifdef RAYS
    reflected *= 1.0 - cast_share;
#endif
#ifndef TURNED
    if (shape.kind == 1u && uint(max(shape.turn[2].x, 0.0)) == OF_MIRROR) {
        // Before all that is in it, whoever looks.
        vec4 who = HIMSELF ? the_guard(at, reflect(-v, even)) : whoever_looks(at, reflect(-v, even));
        reflected = reflected * (1.0 - who.a) + who.rgb * of_around(shine.rgb, rough, seen);
#ifdef RAYS
        of_shine.rgb *= 1.0 - who.a;
#endif
    }
#endif
#ifdef RAYS
    // The high windows of the room the case was lit in, that no ray finds.
    if (cast_share > 0.0 && (shape.flags & 1024u) == 0u) {
        High high = high_windows(at, reflect(-v, even), even, rough);
        reflected += (high.straight + high.aside) * sends * cast_share;
    }
#endif
    if ((shape.flags & 1024u) != 0u) {
        for (int k = 0; k < 4; k++) {
#ifdef RAYS
            // The S of the end and the sun light a whole room: their maps will do. So does that
            // of a lamp of which only the shine is missing. Of the rest, the map says what comes
            // from far, and a short ray, what touches what it falls on.
            bool by_ray = traces(LAMPS_BY_RAYS) && frame.lamps[k].at.w <= 20.0 && frame.lamps[k].light.w >= 0.0;
            vec3 to_lamp, falls = of_the_lamp(k, at, n, chance, to_lamp);
            if (by_ray && falls.r + falls.g + falls.b > 0.0) {
                vec3 over = at + smooth_way * (0.0010 + 0.0006 * distance(at, frame.eye.xyz)), whole = frame.lamps[k].at.xyz - over;
                float share = min(0.35 / max(length(whole) - 0.055, 1e-3), 1.0);
                falls *= seen_by_ray(over, whole * share, 0.022 * share, share < 1.0 ? 0.0 : 0.055, fract(chance + 0.37 * float(k)));
            }
#else
            vec3 to_lamp, falls = of_the_lamp(k, at, n, chance, to_lamp);
#endif
            // Of one that never changes only its shine is missing: what it lights
            // was worked out in Blender.
            bool only_shine = frame.lamps[k].light.w < 0.0;
            if (!only_shine) still += (diffuse / PI + shine.rgb * rough * 0.3) * off_the_room(k, at) * PI * open_to_the_s(at);
            if (falls.r <= 0.0) continue;
            // As a ball of light a hand wide would shine on it (GGX).
            vec3 half_way = normalize(v + to_lamp);
            float nh = max(dot(n, half_way), 0.0), a = max(rough * rough, 0.012), d = nh * nh * (a * a - 1.0) + 1.0;
            float shone = min(a * a / (PI * d * d) * 0.25 / max(seen * max(dot(n, to_lamp), 0.05), 0.02), 40.0);
            still += ((only_shine ? vec3(0.0) : diffuse / PI) + shine.rgb * shone) * falls;
        }
    }
    // Off a metal it comes back too, the more evenly the rougher it is.
    vec3 again = bounced(at, n) * (diffuse + shine.rgb * rough) / PI;
#ifdef RAYS
    // What is in its way is for a ray to say: see `around_it` in `cast.frag`.
    of_bounce = vec4(vec3(0.0), left);
    if (traces(AROUND_BY_RAYS)) {
        of_bounce.rgb = again;
        again = vec3(0.0);
    }
#endif
#ifndef TURNED
    if ((shape.flags & 33554432u) != 0u) {
        // Held up to a lamp, a sheet of paper lights up: what falls on its back.
        vec3 passes = vec3(0.0), aside, from = at - smooth_way * 0.0006;
        for (int k = 0; k < 4; k++)
            if (frame.lamps[k].light.w >= 0.0) passes += of_the_lamp(k, from, -n, chance, aside);
        if (lit < 0.0) passes += torch_open(from, l, far, shown) * -lit * in_the_torch(from, chance);
        again += passes * diffuse * vec3(0.62, 0.50, 0.36) / PI;
    }
#endif
    light = vec4(still + of_torch + again + reflected * left, left);
#ifdef TURNED
    // The floor looks at this made smaller, the more the further what it reflects is.
    // Held only there, a point that a lamp just touches would be as bright as one it
    // fills, and its reflection would go in steps.
    light.rgb = capped(light.rgb, 4.0);
#endif
}
