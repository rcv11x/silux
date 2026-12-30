// What every program is told of the picture, and where everything is.

#extension GL_EXT_scalar_block_layout : require
#extension GL_EXT_nonuniform_qualifier : require
#extension GL_EXT_samplerless_texture_functions : require

const float PI = 3.14159265;

// One of the lamps that change: `lamps.rs` says how.
struct Lamp {
    mat4 through;     // from the scene to its map
    vec4 at;          // where it is and how far it gets
    vec4 way;         // which way it looks, and the cosine of half of what it opens
    vec4 light;       // what it gives now, and how soft its edge is: under nought, only its shine
                      // is wanted
};

layout(set = 0, binding = 0, scalar) uniform Frame {
    mat4 seen;        // from the scene to the picture, moved less than a point
    mat4 back;        // and from the picture to the scene
    mat4 now;         // the same as `seen`, without being moved
    mat4 before;      // that of the picture before this one
    mat4 lit;         // from the scene to the torch's shadow map
    vec4 eye;
    vec4 torch_at;    // and its strength, in watts per steradian
    vec4 torch_way;   // and what share of it spills round the spot
    vec4 torch_cone;  // spot: cosine of its half, softness; spill: the same
    vec4 look;        // exposure, pictures since the last cut, shadow map's side, air; under nought,
                      // the second is how many of a truth there are with this one: see `flicker.rs`
    vec4 lens;        // how far it is focused, points of blur, the picture's number, the nearest seen
    vec4 panes;       // which of `panes.rs` have what they reflect drawn, one bit each, then one for things to go
                      // without what they are made of, and from the ninth how many times a ray is followed; drawing that, under
                      // which height there is nothing to be seen; what to show: the picture, that without
                      // its grain, or how it moves; and for how much of a picture the shutter is open
    mat4 moon;        // from the museum to the moon's shadow map
    vec4 moon_way;    // towards it, and whether there is a museum
    vec4 moon_light;  // in watts per square metre, and the seconds of the round
    vec4 rooms[4];    // the museum's: two corners of each
    vec4 mirrors[32]; // where each was drawn from; with the first, how many see it all, and with
                      // the second, how many come after them and only see the room: with
                      // those, which room of the museum they are in
    vec4 levels;      // how much each of the museum's switched lights is on, by its number; and the first,
                      // how many seconds ago the great machine came on
    Lamp lamps[4];    // the ones that change: see `lamps.rs`
    vec4 strong;      // and how much of all it has each gives now
    vec4 drip;        // where a drop falls on the water, how long after the round begins, and how often
    vec4 pool;        // the fountain: its middle, how far its water goes and how high it is
    vec4 falls;       // from how far, how far from the middle threads of water fall on it, how many, and how far
                      // round the first one is, as a share of what there is between two
    vec4 smoke[4];    // where there is smoke, its foot, and how thick
    vec4 risen[4];    // for how long, how high it gets, how wide it opens, and how much warm light there is
                      // round it: under nought, how dark it is itself
    vec4 dark;        // what is left in the dark for a while: from which `x` to which, past which `y`, and
                      // how much light there is left
    vec4 shelf[2];    // two corners of a shelf of the great machine and, with the first, how much is left of its light
    vec4 heart[3];    // the S at the end (`ending.rs`): where it is and how far its case has cracked; how it shows and
                      // how white it is; and what it gives round it, in watts per steradian
    vec4 sky;         // what comes in by the skylight as the day breaks, and how much of the day there is
    uvec4 typed[11];  // what the teletype has on its paper, four letters to a number (`teletype.rs`)
    vec4 typing;      // and how many lines have gone up; and how long ago the case of the end broke, or nought
    vec4 apart;       // in the rooms that go apart, how much is on of what has a switch, by its number from 40; and
                      // the last, for how many seconds somebody has been among the servers: see `pilots.rs`
    vec4 amber[2];    // the S of amber glass that is nearest to the torch: its middle and how many of its units there
                      // are to a metre, nought if there is none; and which way its right goes
    vec4 went;        // how far the eye has gone since the picture before
    vec4 mirror;      // the one that is drawn without rays (`panes.rs`): which way it faces and how far along it is
    mat4 mirror_back; // and from what is drawn of it to where that is, before it
} frame;

#include "logo.glsl"

layout(set = 0, binding = 1) uniform sampler smooth_sampler;
layout(set = 0, binding = 2) uniform samplerShadow shadow_sampler;
layout(set = 0, binding = 3) uniform texture2D shadow_map;
layout(set = 0, binding = 4) uniform texture3D tones;
layout(set = 0, binding = 5) uniform texture2D picture;   // this one's light and, after `smear.frag`, as it is shown
// Four to a sheet: still, diffuse, shine and normal. The last one is the strip of paper
// a test ends with: see `slip.rs`.
layout(set = 0, binding = 6) uniform texture2D sheets[20];
layout(set = 0, binding = 7) uniform texture2D depths;
layout(set = 0, binding = 8) uniform texture2D past;      // the one before, settled
layout(set = 0, binding = 9) uniform texture2D settled;   // this one, settled
layout(set = 0, binding = 10) uniform texture2D focused;  // through the lens, with the panes over it
layout(set = 0, binding = 11) uniform texture2D blurry;   // half way there
// What is seen all round from each of `mirrors`, and how far it is.
layout(set = 0, binding = 12) uniform textureCubeArray mirrored;
layout(set = 0, binding = 13) uniform textureCubeArray mirrored_depth;
layout(set = 0, binding = 14) uniform sampler exact_sampler;
// Light by how it will be seen, from nought to one, and back. Evened out as light, the edge of
// something twenty times brighter than white is as white as all of it, and goes in steps.
vec3 as_seen(vec3 light) {
    light *= frame.look.x;
    return light / (1.0 + max(light.r, max(light.g, light.b)));
}
vec3 as_light(vec3 seen) {
    float most = max(seen.r, max(seen.g, seen.b));
    seen *= min(1.0, 0.97 / max(most, 1e-6));
    return seen / (1.0 - min(most, 0.97)) / frame.look.x;
}

// Which of the four points of the picture that each one of `glints.frag` stands for has its turn
// in this one: from one corner to the other, and then the other two.
ivec2 turn_of_the_glints() {
    int n = int(mod(frame.lens.z, 4.0));
    return ivec2(n == 1 || n == 2, n == 1 || n == 3);
}

// What the torch falls on sends on: what of it, and the lamps made out of it.
layout(set = 0, binding = 15) uniform texture2D thrown;
// Of those there are thirty-two: where each is and how big, then which way it faces, then its
// light. They are the same for the whole picture, so they are told and not looked up.
const int LAMPS = 32;
layout(set = 0, binding = 16, std140) uniform Thrown { vec4 lamps[3 * LAMPS]; };
// This picture's light, before `join.frag` makes one of the samples of a point.
layout(set = 0, binding = 17) uniform texture2DMS samples;
// At half the size, light and how far it is: see `halve.frag`.
layout(set = 0, binding = 18) uniform texture2D halved;
// What the things in `mirrored` are like: their colour and which way they face.
layout(set = 0, binding = 19) uniform textureCubeArray mirrored_colour;
layout(set = 0, binding = 20) uniform textureCubeArray mirrored_way;
// And what they send back of the torch's light, half as fine: see `relight.comp`.
layout(set = 0, binding = 22) uniform textureCubeArray relit;
// What each pane of the case reflects of what is inside: see `panes.rs`.
layout(set = 0, binding = 23) uniform texture2D in_pane[7];
// What the moon reaches of the museum, drawn once: it doesn't move.
layout(set = 0, binding = 24) uniform texture2D moon_map;
// How far what the floor reflects is, from the eye's other self.
layout(set = 0, binding = 25) uniform texture2D in_floor_depth;
// What the museum's floors, walls and ceilings repeat, two to each: its colour,
// and how it leans with how rough it is.
layout(set = 0, binding = 26) uniform sampler again_sampler;
layout(set = 0, binding = 27) uniform texture2D finishes[24];
// What the lens spills round what shines, from half the picture's size down:
// see `glare.frag`.
layout(set = 0, binding = 28) uniform texture2D glares[6];
// How far what moves by itself was in the picture before, and what each of the
// lamps that change reaches. From 29 to 41 they are for the rays.
layout(set = 0, binding = 43) uniform texture2D moves;
layout(set = 0, binding = 44) uniform texture2D lamp_maps[4];
// What is written over the picture, as a screen has it: see `ink.rs`.
layout(set = 0, binding = 45) uniform texture2D written;

// What rays do in this level besides the torch's shadow and what shines: see `Traced` in
// `levels.rs`.
const int AROUND_BY_RAYS = 0, LAMPS_BY_RAYS = 1, SHADES_WITHIN = 2, DULLER_TOO = 3;
bool traces(int what) { return (int(frame.panes.x) >> (12 + what) & 1) == 1; }

// Nothing nearer than this to a mirror's place is seen from it: `mirrors.rs`.
const float MIRROR_NEAREST = 0.004;

// Where in the scene a point of the picture is.
vec3 scene_at(vec2 uv, float depth) {
    vec4 at = frame.back * vec4(uv * 2.0 - 1.0, max(depth, 1e-6), 1.0);
    return at.xyz / at.w;
}

// From where a point of the picture is to where it was in the one before.
vec2 way_gone(ivec2 there, vec2 uv) {
    // What moves by itself says so; the rest only goes with whoever looks.
    vec2 by_itself = texelFetch(moves, there, 0).rg;
    if (by_itself.x < 9.0) return by_itself;
    vec4 at = vec4(scene_at(uv, texelFetch(depths, there, 0).r), 1.0);
    vec4 now = frame.now * at, before = frame.before * at;
    return before.w > 0.0 ? (before.xy / before.w - now.xy / now.w) * 0.5 : vec2(0.0);
}

// How far a point of the picture is along the way one looks, which is how a
// lens counts it.
float away_at(ivec2 at) {
    return frame.lens.w / max(texelFetch(depths, clamp(at, ivec2(0), textureSize(depths, 0) - 1), 0).r, 1e-5);
}

// Half as wide as the disc something that far spreads into, in points.
const float MOST_BLUR = 34.0;
float disc_of(float far) {
    return min(abs(far - frame.lens.x) / max(far, 0.02) * frame.lens.y, MOST_BLUR);
}

// Even noise (Jimenez, 2014), that pictures in a row average out: each goes on by
// the golden section, so that however many there are, they are never alike.
float noise_at(vec2 point) {
    return fract(52.9829189 * fract(dot(point, vec2(0.06711056, 0.00583715))) + 0.61803399 * mod(frame.lens.z, 1024.0));
}

// The torch's bulb and its mirror, from their middle to their edge, in metres:
// how soft its shadows get, the further they fall from what throws them.
const float BULB = 0.025;

// A place in a disc, evenly spread: `k` of `count`, all turned by `chance`.
vec2 in_disc(int k, int count, float chance) {
    float angle = (float(k) + chance * 7.0) * 2.39996323 + chance * 2.0 * PI;
    return sqrt((float(k) + 0.5) / float(count)) * vec2(cos(angle), sin(angle));
}


// How much of the bulb is seen from a point. With `chance` under nought, only
// whether its middle is; if not, it is what turns the places looked at.
float in_the_torch(vec3 at, float chance) {
    vec4 where = frame.lit * vec4(at, 1.0);
    if (where.w <= 0.0) return 0.0;
    vec3 on = where.xyz / where.w;
    vec2 uv = on.xy * 0.5 + 0.5;
    if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) return 0.0;
    if (chance < 0.0) return textureLod(sampler2DShadow(shadow_map, shadow_sampler), vec3(uv, on.z), 0.0);
    // Of the map, how much a metre takes up a metre away from the torch.
    float metre = 0.5 * length(vec3(frame.lit[0][0], frame.lit[1][0], frame.lit[2][0]));
    float here = where.w, near = frame.lit[3][2];
    // What is in the way: only what is in the cone from here to the bulb. Near
    // here the cone is as thin as a needle, so most of what is looked at has to
    // be close to its middle: each look is a little further out than the last.
    const int LOOKS = 14;
    float sum = 0.0, count = 0.0, most = BULB * metre / here;
    for (int k = 0; k < LOOKS; k++) {
        float angle = (float(k) + chance * 7.0) * 2.39996323 + chance * 2.0 * PI;
        float out_to = pow(1.2 / (frame.look.z * most), 1.0 - (float(k) + 0.5) / float(LOOKS));
        vec2 aside = vec2(cos(angle), sin(angle)) * most * min(out_to, 1.0);
        float ahead = near / max(textureLod(sampler2D(shadow_map, exact_sampler), uv + aside, 0.0).r, 1e-5);
        float gap = here - ahead;
        if (gap > 0.003 * max(here, 0.5) && length(aside) * ahead / metre < BULB * gap / here + 0.0004) {
            sum += ahead;
            count += 1.0;
        }
    }
    // Never finer than the map can tell: its points would show as teeth.
    float least = 3.0 / frame.look.z, wide = least;
    if (count > 0.0) {
        float ahead = sum / count;
        wide = max(BULB * (here - ahead) / (here * ahead) * metre, least);
    }
    const int TRIES = 16;
    float total = 0.0;
    for (int k = 0; k < TRIES; k++)
        total += textureLod(sampler2DShadow(shadow_map, shadow_sampler),
                            vec3(uv + in_disc(k, TRIES, chance) * wide, on.z), 0.0);
    return total / float(TRIES);
}

// How much of the moon is seen from a point of the museum: it is half a degree
// wide, so the bars of a window have a soft edge on the floor. With `chance`
// under nought, only whether its middle is; with `NO_MOON`, none.
const float NO_MOON = -2.0;
float in_the_moon(vec3 at, float chance) {
    if (chance <= NO_MOON) return 0.0;
    vec3 on = (frame.moon * vec4(at, 1.0)).xyz;
    vec2 uv = on.xy * 0.5 + 0.5;
    if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) return 0.0;
    // Five millimetres nearer than it is, of the fifty metres there are.
    float here = on.z + 1e-4;
    if (chance < 0.0) return textureLod(sampler2DShadow(moon_map, shadow_sampler), vec3(uv, here), 0.0);
    // How far off is what stands before it: by something near, its shade has an edge one could
    // cut with, and by the bars of the skylight, one as wide as a hand (Fernando, 2005).
    const int TRIES = 8, LOOKS = 6;
    const float FURTHEST = 0.045, HALF_OF_IT = 0.0046;
    float side = float(textureSize(moon_map, 0).x), metre = 0.5 * length(vec3(frame.moon[0][0], frame.moon[1][0], frame.moon[2][0]));
    float deep = length(vec3(frame.moon[0][2], frame.moon[1][2], frame.moon[2][2])), off = 0.0, many = 0.0;
    for (int k = 0; k < LOOKS; k++) {
        vec2 there = uv + in_disc(k, LOOKS, chance + 0.37) * FURTHEST * metre;
        float met = texelFetch(moon_map, ivec2(clamp(there, vec2(0.0), vec2(0.9999)) * side), 0).r;
        if (met > here) {
            off += met - here;
            many += 1.0;
        }
    }
    float total = 0.0, wide = max(clamp(HALF_OF_IT * off / max(many, 1.0) / deep, 0.0, FURTHEST) * metre, 1.6 / side);
    for (int k = 0; k < TRIES; k++)
        total += textureLod(sampler2DShadow(moon_map, shadow_sampler), vec3(uv + in_disc(k, TRIES, chance) * wide, here), 0.0);
    return total / float(TRIES);
}

// The light of one of the lamps that change where it falls on something that looks
// along `n`, and which way it comes. With `chance` under nought, one look at its
// map; if not, several, as wide apart as the lamp is big.
vec3 of_the_lamp(int k, vec3 at, vec3 n, float chance, out vec3 to_lamp) {
    Lamp lamp = frame.lamps[k];
    to_lamp = vec3(0.0, 0.0, 1.0);
    if (lamp.light.r <= 0.0) return vec3(0.0);
    vec3 way = lamp.at.xyz - at;
    float far = length(way), share = far / lamp.at.w;
    if (share >= 1.0) return vec3(0.0);
    to_lamp = way / max(far, 1e-4);
    float lit = dot(n, to_lamp), round_it = dot(-to_lamp, lamp.way.xyz);
    float edge = smoothstep(lamp.way.w, mix(lamp.way.w, 1.0, abs(lamp.light.w)), round_it);
    if (lit <= 0.0 || edge <= 0.0) return vec3(0.0);
    // It gets no further than that, and not all of a sudden.
    float fades = 1.0 - share * share * share * share, over = 0.004 + 0.006 * far * (1.0 - lit);
    if (lamp.at.w > 20.0 && lamp.at.w < 100.0) {
        // The S of the end sees the whole courtyard in three maps, and far from it a point of
        // them is as big as a hand: a wall that is aslant would shade itself, in stripes.
        float metre = 0.5 * length(vec3(lamp.through[0][0], lamp.through[1][0], lamp.through[2][0]));
        float point = dot(-way, lamp.way.xyz) / (metre * float(textureSize(lamp_maps[k], 0).x));
        over += 2.7 * point * sqrt(max(1.0 - lit * lit, 0.0));
        // And it is what is by it that it lights: the walls and the corners stay in the dark,
        // or there would be only white and grey.
        fades /= 1.0 + 0.034 * far * far;
    }
    vec4 on = lamp.through * vec4(at + n * over, 1.0);
    vec2 uv = on.xy / on.w * 0.5 + 0.5;
    float here = on.z / on.w * 1.002, seen = 0.0;
    if (chance < 0.0) seen = textureLod(sampler2DShadow(lamp_maps[k], shadow_sampler), vec3(uv, here), 0.0);
    else {
        const int TRIES = 8;
        float wide = 2.2 / float(textureSize(lamp_maps[k], 0).x);
        for (int n = 0; n < TRIES; n++)
            seen += textureLod(sampler2DShadow(lamp_maps[k], shadow_sampler),
                               vec3(uv + in_disc(n, TRIES, chance) * wide, here), 0.0);
        seen /= float(TRIES);
    }
    // The S of the end, that lights a whole room, is as big as an arm (`ending.rs`).
    float big = lamp.at.w > 20.0 ? 0.35 : 0.004;
    return lamp.light.rgb * edge * fades * fades * lit * seen / (far * far + big);
}

// And what the room sends back of it, that has no shadows: about that.
vec3 off_the_room(int k, vec3 at) {
    Lamp lamp = frame.lamps[k];
    if (lamp.light.r <= 0.0) return vec3(0.0);
    float far = distance(lamp.at.xyz, at), share = min(far / lamp.at.w, 1.0);
    // The sun is as far from everything.
    if (lamp.at.w > 100.0) return lamp.light.rgb * 0.06 / (far * far);
    // Of the S of the end, much less: what it doesn't reach is left dark, or there would be no
    // shape to anything.
    float sent = lamp.at.w > 20.0 ? 0.010 : 0.035;
    return lamp.light.rgb * sent * (1.0 - share * share) / (1.0 + 0.25 * far * far);
}

// What a torch's reflector makes of its bulb, `on` the way from it: across and
// down, for each metre ahead. A hot middle, a body that dies away slowly with
// the faint rings of any pressed mirror, a skirt round it and, as far as the rim
// lets it out, the light that never touched the mirror. None of it is quite
// round: a filament is longer one way than the other, and a mirror has its dents.
// They go with the torch, so they turn with it. The last, without what spills.
vec4 of_the_reflector(vec2 on) {
    float edge = sqrt(1.0 / (frame.torch_cone.x * frame.torch_cone.x) - 1.0);
    float rim = sqrt(1.0 / (frame.torch_cone.z * frame.torch_cone.z) - 1.0), away = length(on);
    if (away > rim * 1.06) return vec4(0.0);
    vec2 p = on / edge;
    float q = length(p), two = (p.x * p.x - p.y * p.y) / (q * q + 0.15), other = 2.0 * p.x * p.y / (q * q + 0.15);
    q *= 1.0 + 0.060 * two + 0.040 * other;
    float hot = 1.75 * exp(-q * q * 8.5), body = 0.98 * exp(-pow(q * 1.15, 2.5)), skirt = 0.15 * exp(-q * q * 0.45);
    float rings = 1.0 + 0.085 * sin(q * 16.0 + 1.4 * two) * smoothstep(0.2, 0.6, q) * (1.0 - smoothstep(1.1, 1.9, q));
    float dents = 1.0 + 0.075 * sin(p.x * 5.1 + 1.7 * sin(p.y * 3.1)) * sin(p.y * 4.7 + 0.6 + 1.3 * sin(p.x * 2.7));
    float core = (hot + body) * rings * dents + skirt;
    float all = core + frame.torch_way.w * 0.62 * (1.0 - smoothstep(rim * 0.72, rim * 1.06, away));
    // Whiter where it is hottest, and browner towards its edge.
    vec3 tone = mix(vec3(1.0, 0.755, 0.49), vec3(1.0, 0.845, 0.645), clamp(core / 1.6, 0.0, 1.0));
    return vec4(tone * all, core);
}

// Which way the torch's right and its down go.
void torch_sides(out vec3 right, out vec3 down) {
    right = normalize(vec3(frame.lit[0][0], frame.lit[1][0], frame.lit[2][0]));
    down = normalize(vec3(frame.lit[0][1], frame.lit[1][1], frame.lit[2][1]));
}

// What the two faces of a pane send back between them, for glass.
float two_faces(float seen) {
    float inside = sqrt(1.0 - (1.0 - seen * seen) / 2.25);
    float across = (seen - 1.5 * inside) / (seen + 1.5 * inside), along = (inside - 1.5 * seen) / (inside + 1.5 * seen);
    float one = 0.5 * (across * across + along * along);
    return 2.0 * one / (1.0 + one);
}

// How much of the torch's light gets through the glass of the case, which
// stands from CASE_LOW to CASE_HIGH as `room.case` has it: from in front, nine
// tenths, and much less the more it comes aslant. `way` goes to the torch.
const vec3 CASE_LOW = vec3(-0.4485, -0.318, 0.84), CASE_HIGH = vec3(0.4485, 0.318, 1.343);

float through_glass(vec3 at, vec3 way) {
    vec3 l = normalize(way);
    way = mix(way, vec3(1e-6), lessThan(abs(way), vec3(1e-6)));
    vec3 one = (CASE_LOW - at) / way, other = (CASE_HIGH - at) / way;
    vec3 near = min(one, other), far = max(one, other);
    float enter = max(near.x, max(near.y, near.z)), leave = min(far.x, min(far.y, far.z));
    if (enter >= leave) return 1.0;
    float passed = 1.0;
    // A pane right at the point is the one the light falls on.
    if (enter > 0.02 && enter < 1.0) {
        float along = near.x == enter ? l.x : near.y == enter ? l.y : l.z;
        passed *= (1.0 - two_faces(abs(along))) * 0.96;
    }
    if (leave > 0.02 && leave < 1.0) {
        float along = far.x == leave ? l.x : far.y == leave ? l.y : l.z;
        passed *= (1.0 - two_faces(abs(along))) * 0.96;
    }
    return passed;
}

// How the S of amber glass is where a ray meets it, of what it gives as a whole: its wire alight,
// and round it the glass, with its cut edges a little brighter. As one colour, what it was seen in
// had a white stain with its outline. One, for whatever else gives light.
vec3 drawn_in_the_s(vec3 there) {
    float units = frame.amber[0].w;
    vec3 off = (there - frame.amber[0].xyz) * units;
    if (units <= 0.0 || dot(off, off) > 35.0 * 35.0) return vec3(1.0);
    vec3 across = frame.amber[1].xyz, ahead = vec3(-across.y, across.x, 0.0);
    if (abs(dot(off, ahead)) > GLASS_THICK) return vec3(1.0);
    vec2 is = logo_at(vec2(dot(off, across), off.z));
    if (is.x > 0.6) return vec3(1.0);
    vec3 glass = vec3(1.0, 0.44, 0.060) * mix(0.14, 0.30, smoothstep(-GLASS_CUT, -0.3, is.x));
    return mix(glass, vec3(1.1), exp(-is.y * is.y * 1.1));
}

// And of each colour, how much gets through the S: it is solid glass, so what it throws on the
// wall isn't a shade but its own amber, with a dark rim where its edges are cut, that send the
// light aside, and a line inside it where they gather it.
vec3 through_the_s(vec3 at, vec3 way) {
    float units = frame.amber[0].w;
    if (units <= 0.0) return vec3(1.0);
    vec3 off = frame.amber[0].xyz - at;
    float long2 = dot(way, way), along = dot(off, way) / long2;
    vec3 past = off - way * along;
    // Nothing of it gets further than this from its middle.
    if (along < -0.1 || along > 1.1 || dot(past, past) * units * units > 35.0 * 35.0) return vec3(1.0);
    vec3 across = frame.amber[1].xyz, ahead = vec3(-across.y, across.x, 0.0);
    float goes = dot(way, ahead), straight = abs(goes) / sqrt(long2);
    if (straight < 0.05) return vec3(1.0);
    float share = dot(off, ahead) / goes;
    // Its own faces have their light from `amber.glsl`.
    if (share < 0.02 || share > 0.98) return vec3(1.0);
    vec3 on = way * share - off;
    float side = logo_at(vec2(dot(on, across), on.z) * units).x, soft = 0.35 + BULB * share * units;
    vec3 takes = exp(-AMBER * GLASS_THICK / max(straight, 0.35));
    float body = mix(0.14, 0.86, smoothstep(-soft, GLASS_CUT + soft, -side));
    float line = exp(-pow((side + GLASS_CUT + 0.6) / (0.55 + soft), 2.0)) * 0.55 / (1.0 + soft);
    return mix(takes * (body + line), vec3(1.0), smoothstep(-soft, soft, side));
}

// The torch's light that would get to a point with nothing in the way, before it
// falls on anything. `shown`, how much of it a polished thing reflects: its spot
// does; of what spills round it, only the little its lens shows, as `room.torch`
// has it.
vec3 torch_open(vec3 at, out vec3 to_torch, out float far, out float shown) {
    vec3 way = frame.torch_at.xyz - at;
    far = length(way);
    to_torch = way / far;
    shown = 0.0;
    float ahead = dot(-way, frame.torch_way.xyz);
    if (ahead <= 0.0) return vec3(0.0);
    vec3 right, down;
    torch_sides(right, down);
    vec4 sent = of_the_reflector(vec2(dot(-way, right), dot(-way, down)) / ahead);
    if (sent.r <= 0.0) return vec3(0.0);
    shown = min((sent.a + 0.0011) / sent.r, 1.0);
    return sent.rgb * frame.torch_at.w / (far * far) * through_glass(at, way) * through_the_s(at, way);
}

// And what does get to it.
vec3 torch_light(vec3 at, float chance, out vec3 to_torch, out float far, out float shown) {
    vec3 open = torch_open(at, to_torch, far, shown);
    return open.r > 0.0 ? open * in_the_torch(at, chance) : open;
}
