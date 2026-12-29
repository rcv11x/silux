#version 460
#extension GL_GOOGLE_include_directive : require
// What is flat and what is blown have a program each (`FLAT`, `BLOWN`): in one, the card would
// carry both to every point of a pane. In the pictures of `panes.rs`, that are small, both go
// together.
#ifdef ONLY_FLAT
#define FLAT
#endif
#include "common.glsl"
#include "chance.glsl"
#ifdef BLOWN
#include "amber.glsl"
#endif

// Glass over what is already drawn: what it reflects is added, and only what
// it covers is taken away. What is on it (dust, fingers, the even film every
// pane has) is worked out from where it is, as `surfaces.py` does.

#ifdef GLINTS
// Only what a pane reflects, in half as many points to a side: each stands for one of four of
// the picture, now one and then another. See `glints.frag`, that puts them back.
layout(location = 0) in vec3 middle;
vec3 at;
#else
layout(location = 0) in vec3 at;
#endif
layout(location = 1) centroid in vec3 facing;
// Of a crack, when it gets there and which edge of its strip it is.
layout(location = 2) in vec2 on_sheet;
#ifdef BLOWN
// And how much it leans, to one side or the other.
layout(location = 4) in vec4 lean;
#endif
// What it sends of the lights that never change, worked out in Blender.
layout(location = 5) centroid in vec3 still;

layout(location = 0) out vec4 light;
#ifdef GLINTS
// How far what it reflects is, as an image behind the glass, by how much of it is seen; and that.
layout(location = 1) out vec4 behind;
#endif
#ifdef OVER_RAYS
// It covers as much of what the rays have still to finish: see `cast.glsl`.
layout(location = 1) out vec4 by_torch;
layout(location = 2) out vec4 of_shine;
layout(location = 3) out vec4 of_bounce;
#endif

// Dust that has settled: specks of every size, most of them tiny.
float specks(vec2 on, float cell, float biggest, float blur) {
    // From so far the biggest of them is a sixtieth of a point.
    if (biggest < 0.13 * blur) return 0.0;
    vec2 p = on / cell, base = floor(p);
    float found = 0.0;
    uvec3 here = uvec3(ivec3(ivec2(base), int(cell * 9000.0))) * APART;
    // From near, none gets further than half a cell: the four nearest will do.
    bool near = max(blur, biggest) < 0.38;
    ivec2 first = near ? ivec2(floor(p - base - 0.5)) : ivec2(-1), last = near ? first + 1 : ivec2(1);
    for (int x = first.x; x <= last.x; x++)
        for (int y = first.y; y <= last.y; y++) {
            // One draw for how big it is, how deep and how bright: hardly any is seen, and it
            // is asked for every point of every pane.
            uint one = drawn(here + uvec3(ivec3(x, y, 0)) * APART);
            vec3 chance = vec3(one & 4095u, one >> 24u, one >> 12u & 4095u) / vec3(4095.0, 255.0, 4095.0);
            // They are little balls, and the glass cuts through a few.
            float twice = chance.x * chance.x, radius = twice * twice * chance.x * biggest, deep = chance.z - 0.5;
            if (abs(deep) >= radius) continue;
            vec2 c = base + vec2(x, y);
            radius = sqrt(radius * radius - deep * deep);
            float away = length(p - c - hash(vec3(c, 7.0 + cell * 5000.0)).xy);
            // Smaller than a point of the screen it still sends its share.
            float share = min(1.0, radius * radius / (blur * blur));
            float wide = max(radius, blur);
            found = max(found, share * (0.35 + 0.65 * chance.y) * (1.0 - smoothstep(wide * 0.5, wide * 1.5, away)));
        }
    return found;
}

// Who has touched the front pane, as `room.py` has them: where, half its width
// and its length, turn, how greasy and how far it was dragged down.
const float RIDGE = 0.00115;
const int FINGERS = 3;
const vec4 FINGER[FINGERS] = vec4[](
    vec4(-0.232, 1.186, 0.0105, 0.0185), vec4(-0.292, 1.112, 0.0135, 0.0205), vec4(-0.262, 1.258, 0.0095, 0.0145));
const vec3 TOUCH[FINGERS] = vec3[](vec3(-0.24, 1.0, 0.0), vec3(0.52, 0.50, 0.0), vec3(0.10, 0.50, 0.046));

float prints(vec3 p, float point) {
    float total = 0.0;
    for (int k = 0; k < FINGERS; k++) {
        vec4 finger = FINGER[k];
        vec3 touch = TOUCH[k];
        vec2 d = p.xz - finger.xy;
        if (abs(d.x) > 0.05 || abs(d.y) > 0.08) continue;
        float fade = 1.0;
        if (touch.z > 0.0) {
            // Dragged down and a little aside: its ridges run on as streaks.
            float past = min(d.y + 0.0050, 0.0);
            d.x += past * 0.30;
            d.y = max(d.y, -0.0050);
            fade = smoothstep(-touch.z, 0.0, past);
        }
        float c = cos(touch.x), s = sin(touch.x);
        float across = d.x * c + d.y * s, along = d.y * c - d.x * s;
        float far = length(vec2(across / finger.z, along / finger.w));
        far += (cloud(p / 0.0045, 4) - 0.5) * 0.45;
        float inside = 1.0 - smoothstep(0.72, 1.0, far);
        if (inside <= 0.0) continue;
        float bent = (lumps(p / 0.0085) - 0.5) * 0.0075;
        float loop = length(vec2(across * 1.30, (along + finger.w * 0.22) * 0.78));
        float wave = sin((loop + bent) * 2.0 * PI / RIDGE);
        // Too far to tell the ridges apart, they are an even smudge.
        float seen = 1.0 - smoothstep(0.20, 0.44, point / RIDGE);
        float ridges = mix(0.42, smoothstep(-0.25, 0.55, wave), seen);
        float pressed = mix(0.25, 1.0, smoothstep(0.34, 0.62, cloud(p / 0.013, 2)));
        float spots = mix(0.8, smoothstep(0.34, 0.46, cloud(p / 0.0016, 2)), seen);
        total = max(total, ridges * inside * pressed * spots * touch.y * fade * 0.26);
    }
    return total;
}

// Which of the case's panes this is, seen from inside, in the order `panes.rs`
// has them; under nought, if what it reflects isn't drawn.
int pane_of_the_case(vec3 n) {
    if (abs(at.x) > 0.47 || abs(at.y) > 0.34 || at.z < 0.83 || at.z > 1.36) return -1;
    int which = n.y < -0.5 && at.y > 0.0 ? 0 : n.x > 0.5 && at.x < 0.0 ? 1 : n.x < -0.5 && at.x > 0.0 ? 2
        : n.z < -0.5 ? 3 : n.y > 0.5 && at.y < 0.0 ? 4 : -1;
    return which >= 0 && (int(frame.panes.x) >> which & 1) == 1 ? which : -1;
}

// Whoever holds a torch before a pane sees it in the glass: its hot bulb, the
// rings of its mirror and its rim. Much less bright than it is, or it would be
// a flash; the lens does the rest (see `glare.frag`).
vec3 the_torch_itself(vec3 way, vec3 l, float far, vec3 got) {
    if (got.r <= 0.0) return vec3(0.0);
    const float RIM = 0.027;
    float off = acos(clamp(dot(way, l), -1.0, 1.0)) * far / RIM;
    // It crosses the glass as one walks by. Before what one stands to look at it
    // would be a white dot stuck on it, so there it isn't seen.
    vec4 on = frame.now * vec4(at, 1.0);
    float aside = smoothstep(0.25, 0.65, length(on.xy / on.w * vec2(1.0, 0.8)));
    if (off > 2.4 || aside <= 0.0) return vec3(0.0);
    // Its mirror fades from the bulb outwards, with no edge: cut at its rim, it
    // would pass for a knob stuck on the glass.
    float hot = exp(-off * off * 14.0), mirror = (0.80 + 0.20 * sin(off * 13.0 + 0.8)) * exp(-off * off * 2.6);
    mirror *= 1.0 - smoothstep(1.6, 2.4, off);
    // From aside, less of it is lit.
    float share = min(got.r * far * far / max(frame.torch_at.w, 1e-3), 1.6) * aside;
    // Bright enough for the lens to spread it: a lamp in the glass, and not a disc.
    return (vec3(1.0, 0.88, 0.70) * 90.0 * hot + vec3(1.0, 0.76, 0.48) * 9.0 * mirror) * share;
}

#ifndef BLOWN
// A pane of a case or, of one face and dark, the door of a cabinet (`surfaces.smoked_glass`).
vec4 pane(vec3 v, vec3 n, float blur, float back, bool is_door) {
#ifdef GLINTS
    // Only what it sends back of the room: what there is on it, and the torch in it, are of the
    // other program.
    float part = is_door ? 0.11 + 0.8 * back / (2.0 - back) : back;
    carries = part;
    vec3 sent = around(at, reflect(-v, n), n, is_door ? 0.06 : 0.0228);
    return is_door ? vec4(sent * part, 1.0 - 0.62 * (1.0 - part)) : vec4(sent * part * 0.986, 1.0 - (1.0 - part) * 0.96135);
#else
    vec3 l;
    float far, shown;
    // On so thin a film the edge of a shadow doesn't show how soft it is.
    vec3 got = is_door ? vec3(0.0) : torch_light(at, -1.0, l, far, shown);
    // Dust takes light from either side and sends it to both.
    float point = max(length(dFdx(at)), length(dFdy(at)));
    vec2 on = abs(n.y) > 0.5 ? at.xz : abs(n.x) > 0.5 ? at.yz : at.xy;
    float sharp = 1.0 - smoothstep(2.5, 5.0, blur);
    float amount = 0.0140;
    // Where the torch doesn't get, there is nothing to be seen of it.
    if (sharp > 0.0 && !is_door && got.r > 0.004) {
        // Each face of a pane has its own.
        on += dot(facing, vec3(1.0, 2.0, 3.0)) * 17.0;
        // As wide as a point and a half, for none to fall between two of them.
        amount += sharp * 0.17 * max(specks(on, 0.0016, 0.20, point / 0.0016),
                                     specks(on, 0.0050, 0.13, point / 0.0050));
        // Blender has the prints on both faces: here, on one and twice as thick.
        if (abs(at.y + 0.318) < 0.002) amount += sharp * 0.60 * prints(at, point);
        else if (point < 0.0045) {
            // Who has pointed at what is in the others, or leaned on them to look: some fingers
            // together, here and there. And the arcs of the cloth it is wiped with, that only
            // show when a lamp falls on them aslant.
            float touched = fingers(on, point);
            if (touched > 0.0) touched *= smoothstep(0.50, 0.66, lumps(vec3(on / 0.19, 3.0)));
            vec2 arc = vec2(length(on - vec2(0.21, 0.37)) / 0.0085, atan(on.y - 0.37, on.x - 0.21) * 2.4);
            float wiped = lumps(vec3(arc, 5.0)) * smoothstep(0.42, 0.62, lumps(vec3(on / 0.14, 9.0)));
            amount += sharp * (0.10 * touched + 0.016 * wiped * told_from(point, 0.0085));
        }
    }
    vec3 fell = got * abs(dot(n, l)) + NIGHT * 0.030;
    vec3 film = fell * vec3(0.62, 0.60, 0.57) * 0.5 / PI;
    float of_door = 0.11 + 0.8 * back / (2.0 - back);
#ifdef RAYS
    carries = is_door ? of_door : back;
#endif
#if defined(FILM) || defined(OVER_RAYS)
    // The rest goes apart, in focus or not: see `kept.frag`.
    vec3 reflected = vec3(0.0);
#else
    vec3 reflected = around(at, reflect(-v, n), n, is_door ? 0.06 : 0.02 + 0.2 * amount);
#endif
    if (is_door) return vec4(reflected * of_door, 1.0 - 0.62 * (1.0 - of_door));
#if !defined(RAYS) && !defined(FILM)
    // Out of the few places the mirrors look from, what is alight in the room comes
    // out drawn aslant, in flames: fainter, they are only something over there.
    if ((shape.flags & 1024u) != 0u) reflected = capped(reflected, 1.1);
#endif
    reflected += the_torch_itself(reflect(-v, n), l, far, got);
#if !defined(TURNED) && !defined(RAYS) && !defined(FILM)
    // Not while drawing just that: there are no panes in it.
    int which = pane_of_the_case(n);
    if (which >= 0) {
        // What is inside, over the room that would be seen past it.
        vec4 found = textureLod(sampler2D(in_pane[nonuniformEXT(which)], smooth_sampler),
                                gl_FragCoord.xy / vec2(textureSize(depths, 0)), 0.0);
        // As one comes nearer it is there little by little: see `panes.rs`.
        found *= 1.0 - smoothstep(6.0, 9.0, distance(frame.eye.xyz, vec3(0.0, 0.0, 1.0)));
        // A glint there is one point, drawn or not by chance: any brighter, and
        // the lens would make a disc of it that comes and goes.
        reflected = capped(found.rgb, 3.0) + reflected * (1.0 - min(found.a, 1.0));
    }
#endif
    return vec4(reflected * back * (1.0 - amount) + film * amount, 1.0 - (1.0 - back) * (1.0 - amount) * 0.975);
#endif
}

#endif

#ifndef FLAT
// What the glass of a valve sees looking down inside it: its two upper leaves of
// mica, that its heater lights. Its top is round, as `valve.glass_outline` has
// it, so the way it looks tells how far its middle is. With it, how much of what
// it sees they are.
vec4 inside(vec3 way, vec3 out_way) {
    mat3 told = transpose(shape.turn);
    float wide = told[0].x, bottom = told[0].y, tall = told[0].z;
    float across = length(out_way.xy), up = max(out_way.z, 0.0) * tall * 0.28;
    vec2 middle = at.xy - out_way.xy / max(across, 1e-4) * wide * across * wide / max(length(vec2(across * wide, up)), 1e-6);
    vec4 found = vec4(0.0);
    if (wide <= 0.0 || way.z >= -1e-3) return found;
    const vec2 LEAVES[2] = vec2[](vec2(0.7075, 0.52), vec2(0.6670, 0.95));
    for (int k = 0; k < 2; k++) {
        float gone = (bottom + tall * LEAVES[k].x - at.z) / way.z;
        vec3 place = at + way * gone;
        float off = length(place.xy - middle) / wide;
        float share = gone > 0.0 ? (1.0 - found.a) * (1.0 - smoothstep(0.75, 1.20, off / LEAVES[k].y)) : 0.0;
        if (share <= 0.0) continue;
        vec3 l;
        float far, shown;
        vec3 got = torch_light(place + vec3(0.0, 0.0, 0.0015), -1.0, l, far, shown);
        found.rgb += share * (mix(told[1], told[2], smoothstep(0.10, 0.85, off))
            + got * vec3(0.61, 0.555, 0.465) * 0.38 / PI * max(l.z, 0.0));
        found.a += share;
    }
    return found;
}

// A valve, or anything else that is blown.
vec4 blown(vec3 v, vec3 n, float seen, float back, vec3 bent) {
    vec3 l;
    float far, shown;
#ifdef TURNED
    const float chance = -1.0;
#else
    // The lens will blur the edges of the shadows on what is out of focus.
    float chance = (shape.flags & 256u) != 0u ? noise_at(gl_FragCoord.xy) : -1.0;
#endif
    vec3 got = torch_light(at + n * 0.0009, chance, l, far, shown);
    // In the museum's round glass, as in its panes: the torch, seen straight in
    // it, would be right before what one is looking at. The hand that holds it is a little to
    // one side, and an arm away from the glass that is a good deal.
    if ((shape.flags & 1024u) != 0u) shown *= 1.0 - 0.94 * smoothstep(0.910, 0.965, dot(v, l));
    float edge = pow(1.0 - seen, 5.0) * 0.45, passed = (1.0 - back) * (1.0 - edge);
    float thin = 0.0, thick = 0.0;
    bool valve = (shape.flags & 2u) != 0u;
    if (valve) silvered(at, thin, thick);
    // Its far side is seen from inside, and what it sees is the valve's own.
    vec3 way = reflect(-v, n), out_way = way_of(facing, v);
    vec4 within = valve && dot(out_way, v) < 0.0 ? inside(way, out_way) : vec4(0.0);
    // Of something flat, both faces are counted in the near one: the far one would show again what
    // that one does, out of the mirrors, and a lamp in them is a stain of squares.
    bool sheet = !valve && max(bent.x, max(bent.y, bent.z)) < 1e-5;
    // And the far side of the bell round the S would show the S itself: as it was when the mirror
    // was drawn, and pulled into strips with their edges torn.
    bool bell = !valve && (shape.flags & 1024u) != 0u && of_the_s(at);
    if ((sheet || bell) && dot(out_way, v) < 0.0) within.a = 1.0;
#ifdef RAYS
    // And what the near one does goes with that of the panes: see `kept.frag`.
    if (sheet) within.a = 1.0;
#endif
    vec3 clear = vec3(0.0), mirror = vec3(0.0);
    // Its far side is seen through the near one: what the mirrors have will do, and
    // it takes no ray of its own.
    float even = max(rough_here(0.02, bent), dot(out_way, v) < 0.0 ? 0.09 : 0.0), dull = 0.0;
#ifdef RAYS
    // From afar what is round looks rougher than it is, and some of what it shows would come out
    // of the mirrors: on the bell of the S, the S again. The ray it has already says it all. Only
    // there: a ray for each point of all the round glass of a room is dear, and shows no better.
    if (bell && dot(out_way, v) >= 0.0) even = min(even, 0.045);
#endif
    if (thin > 0.0) dull = rough_here(0.10 + 0.16 * (0.5 + 0.7 * (cloud(at / 0.004, 3) - 0.5)), bent);
    // One look for both: where one becomes the other, it is as blurred as both.
    vec3 seen_in_it = within.rgb;
#ifdef RAYS
    carries = mix(back, 0.8, thin) * (1.0 - within.a);
#endif
    if (within.a < 1.0) seen_in_it += around(at, way, n, mix(even, max(dull, even), thin)) * (1.0 - within.a);
    // As in a pane, and it is looked at from nearer: see there. In what is round, the S comes out
    // of the mirrors pulled into a strip; and by a ray, a lamp is a point that comes and goes.
#ifdef RAYS
    const float MOST_IN_IT = 1.0;
#else
    const float MOST_IN_IT = 0.25;
#endif
    if (bell) seen_in_it = capped(seen_in_it, MOST_IN_IT);
#ifndef RAYS
    else if (sheet && (shape.flags & 1024u) != 0u) seen_in_it = capped(seen_in_it, MOST_IN_IT);
#endif
    // Of the torch, no more than what is plainly a lamp: the lens would spread any more all over
    // what is behind.
    if (thin < 1.0) clear = seen_in_it * back + capped(got * shown * torch_shine(n, v, l, far, even) * back, (shape.flags & 1024u) != 0u ? 0.70 : 1e4);
    if (thin > 0.0) {
        // Brown where it is thin, and only half a mirror; then silver.
        vec3 tone = mix(vec3(0.24, 0.14, 0.075) * 0.45, vec3(0.80, 0.775, 0.74), thick);
        mirror = (seen_in_it + got * shown * torch_shine(n, v, l, far, dull)) * tone;
    }
    // The dust on it, more the more it looks up, or how cloudy it was made.
    // What the other lights do to it comes in `still`.
    float film = valve ? 0.020 * mix(0.45, 1.0, smoothstep(0.05, 0.90, out_way.z)) : shape.silver.x;
    vec3 dust = got * abs(dot(n, l)) * vec3(0.60, 0.57, 0.53) * 0.28 / PI * film;
    // An arm away from a torch, the film on a door would be a white veil over what is behind.
    if ((shape.flags & 1024u) != 0u) dust = capped(dust, 0.10);
    float covered = mix(1.0 - passed * (1.0 - film), mix(0.86, 1.0, thick), thin);
    return vec4(mix(clear + dust, mirror, thin) + still, covered);
}

#endif

#ifdef BLOWN
// Whether this is the end, where the last case breaks (`Plan::ends`). In the round, the
// little glass there is on the floor is drawn as any other.
layout(constant_id = 0) const bool ENDS = true;

// The S as a splinter reflects it when there are no rays: how much of the ray that goes
// that way meets its glass and the wire in it. It looks at whoever stands before it
// (`last_valve.py`, that says how many of its units there are to a metre).
float meets_the_s(vec3 from, vec3 way) {
    vec3 heart = frame.heart[0].xyz;
    vec3 out_way = normalize(vec3(frame.eye.xy - heart.xy, 0.0)), across = vec3(-out_way.y, out_way.x, 0.0);
    float goes = dot(way, out_way);
    if (abs(goes) < 0.05) return 0.0;
    float gone = dot(heart - from, out_way) / goes;
    if (gone <= 0.0) return 0.0;
    vec3 on = (from + way * gone - heart) * 80.56;
    vec2 p = vec2(dot(on, across), on.z);
    if (abs(p.x) > 26.0 || abs(p.y) > 30.0) return 0.0;
    vec2 there = amber_at(vec3(p, 0.0));
    return (1.0 - smoothstep(-0.6, 0.3, there.x)) * (0.05 + 0.95 * exp(-there.y * there.y * 0.9));
}

// What glass takes of the light that goes along inside it, as at its edge: it leaves it green.
const vec3 ALONG_IT = vec3(0.30, 0.74, 0.56);

// What is behind the glass, seen through it: bent aside by so much, in metres where it is.
// It is what there was before any glass was drawn: only for what is in focus, that goes over
// the finished picture. Before that there is no picture yet, nor how deep it is.
vec3 behind_it(vec3 v, vec3 aside, out float there) {
    there = 0.0;
#ifndef IN_FOCUS
    return vec3(0.0);
#else
    vec4 plain = frame.now * vec4(at - v * 0.5, 1.0), bent = frame.now * vec4(at - v * 0.5 + aside, 1.0);
    vec2 size = vec2(textureSize(picture, 0)), uv = gl_FragCoord.xy / size + (bent.xy / bent.w - plain.xy / plain.w) * 0.5;
    there = all(greaterThan(uv, vec2(0.002))) && all(lessThan(uv, vec2(0.998))) ? 1.0 : 0.0;
    uv = clamp(uv, 0.002, 0.998);
    vec3 now = capped(textureLod(sampler2D(picture, smooth_sampler), uv, 0.0).rgb, 8.0);
    if (frame.look.y < 1.0) return now;
    // This picture has still to be joined with the ones before it, and read as it is, a point
    // here and there would be alight. The last one is already joined: where what is there was,
    // and no brighter nor darker than what there is round it now.
    float depth = texelFetch(depths, ivec2(uv * size), 0).r;
    vec4 was = frame.before * vec4(scene_at(uv, max(depth, 1e-5)), 1.0);
    vec2 old = was.xy / max(was.w, 1e-4) * 0.5 + 0.5;
    if (was.w <= 0.0 || any(lessThan(old, vec2(0.0))) || any(greaterThan(old, vec2(1.0)))) return now;
    vec3 least = now, most = now;
    for (int k = 0; k < 4; k++) {
        vec2 aside = vec2((k & 1) * 2 - 1, (k >> 1) * 2 - 1) * 1.5 / size;
        vec3 one = capped(textureLod(sampler2D(picture, smooth_sampler), uv + aside, 0.0).rgb, 8.0);
        least = min(least, one);
        most = max(most, one);
    }
    vec3 room = 0.25 * (most - least) + 0.002;
    vec3 before = clamp(textureLod(sampler2D(past, smooth_sampler), old, 0.0).rgb, least - room, most + room);
    return mix(now, before, 0.88);
#endif
}

// A crack: a face of air inside the glass, from one side of it to the other, that leans a
// little (`shatter.face_of`, that has the same three). What is drawn is a strip of the glass
// over it. From each point of it the way one looks goes on inside, less aslant than out here,
// and may meet that face or not: straight on it is a hair, and from aside as wide as the glass
// is thick. Air sends back all that comes that aslant, so it is a mirror of whatever is to the
// other side of it: bright where that is the S, and dark where there is nothing.
const float THICK = 0.0045, BESIDE = 0.012, LEANS = 0.55, OF_GLASS = 1.52;

vec4 crack(vec3 v, vec3 n) {
    float gone = frame.heart[0].w, ahead = gone - on_sheet.x;
    if (gone <= 0.0 || ahead <= 0.0) discard;
    // How open it is there: towards its tip it doesn't go all the way through yet.
    float open = min(ahead / 0.09, 1.0), off = (on_sheet.y * 2.0 - 1.0) * BESIDE;
    // Nothing smooths it afterwards: its edges are a point and a half wide.
    float point = max(fwidth(off) * 1.5, 1e-6);
    // Where the bell turns away, the strip is a line and what is beside it is not its glass.
    float faces = smoothstep(0.05, 0.22, dot(n, v));
    vec3 aside = still * 2.0 - 1.0, into = refract(-v, n, 1.0 / OF_GLASS);
    aside = normalize(aside - n * dot(aside, n));
    // It leans more here and less there.
    float leans = (lean.a * 2.0 - 1.0) * LEANS + (lumps(at * 13.0) - 0.5) * 0.45;
    float goes = dot(into, aside) / max(-dot(into, n), 0.2), wide = THICK * (leans - goes) * mix(0.30, 1.0, open);
    // And its mouth, that is there however one looks.
    const float MOUTH = 0.00016;
    vec2 ends = vec2(min(wide, 0.0) - MOUTH, max(wide, 0.0) + MOUTH);
    float there = clamp((min(off + point * 0.5, ends.y) - max(off - point * 0.5, ends.x)) / point, 0.0, 1.0) * smoothstep(0.0, 0.25, open) * faces;
    vec3 shines = vec3(0.0);
    float takes = 0.0;
    if (there > 0.0) {
        // It broke in waves that run across it, and now and then it twists.
        float deep = clamp(off / (abs(wide) > 1e-5 ? wide : 1e-5), 0.0, 1.0);
        vec3 along = cross(n, aside);
        // From afar the waves would be a dotted line.
        float twists = lumps(at * 21.0 + 7.3) - 0.5, waves = sin(dot(at, along) * 900.0 + deep * 5.0 + twists * 9.0);
        waves *= 1.0 - smoothstep(0.0006, 0.0018, point);
        vec3 face = normalize(aside + n * leans + along * (twists * 0.9 + waves * 0.10) + n * (lumps(at * 34.0) - 0.5) * 0.5);
        float aslant = abs(dot(into, face));
        // Past what glass lets out, all of it comes back.
        float sends = mix(0.05 + 0.4 * pow(1.0 - aslant, 4.0), 1.0, 1.0 - smoothstep(0.68, 0.78, aslant));
        vec3 back = reflect(into, face), to_us = dot(back, n) < 0.0 ? n : -n, out_there = refract(back, to_us, OF_GLASS);
        // What can't get out goes on along the glass: green, and next to nothing. There one sees
        // through it more than not, but for a stretch here and there that is dark.
        float turns = dot(back, to_us), lets = smoothstep(0.0, 0.30, 1.0 - OF_GLASS * OF_GLASS * (1.0 - turns * turns));
        sends *= mix(mix(0.07, 0.42, smoothstep(0.52, 0.78, lumps(at * 5.0 + 2.1))), 0.80, lets);
        // It is clearest at its mouth, and gets lost on its way in.
        sends *= mix(1.0, 0.22, smoothstep(0.0, 0.9, deep));
        shines = (frame.heart[2].rgb * 0.0010 + frame.sky.rgb * 0.05) * ALONG_IT;
        if (lets > 0.0) {
            // It gets out by the face it was sent to, that may be the far one.
            vec3 found = around(at, out_there, -to_us, 0.04);
#ifndef RAYS
            found += frame.heart[1].rgb * meets_the_s(at, out_there);
#endif
            shines += capped(found, 5.0) * vec3(0.90, 0.985, 0.95) * lets;
        }
        // Its edge is rough: some of what the S gives stays on it, all along. With no more than
        // what shines, a crack was a few strokes with nothing between them.
        vec3 to_the_s = frame.heart[0].xyz - at;
        float away = dot(to_the_s, to_the_s);
        vec3 half_way = normalize(v + to_the_s / sqrt(away));
        float gleams = pow(max(abs(dot(face, half_way)), 0.0), 40.0), thread = 0.35 + lumps(at * 60.0);
        shines += frame.heart[2].rgb / (away + 0.30) * (0.10 * gleams + 0.012 * thread);
        takes = there * max(sends, 0.30);
    }
    // The two sides have parted a hair and lean apart: what is behind doesn't quite match
    // from one to the other.
    float beside = 1.0 - off * off / (BESIDE * BESIDE), found = 0.0;
    beside *= beside * open * faces;
    vec3 behind = behind_it(v, aside * sign(off) * beside * 0.0070, found);
    beside *= found * 0.95;
    return vec4(mix(behind * beside, shines, takes), mix(beside, 1.0, takes));
}

// Further than this, nobody tells how the edge of a splinter was broken.
const float NEAR = 3.4;

// A splinter of a pane. `still` says where on it one looks: how far from its edge, from
// nought to one, and whether it is the edge itself. Its face is a mirror that sees little
// but the S and the moon; by the edge it bends what is behind, as a lens would; and the
// edge, ground and green, only shines with what falls on it: above all, what the S gives.
vec4 splinter(vec3 v, vec3 n, float seen) {
    vec3 l;
    float far, shown;
    bool near = distance(at, frame.eye.xyz) < NEAR;
    vec3 got = torch_light(at + n * 0.0009, -1.0, l, far, shown);
    // As it turns over, the moon runs along it: wide enough not to be a flash.
    vec3 half_way = normalize(v + frame.moon_way.xyz);
    float moon = in_the_moon(at, -1.0), aligned = max(dot(n, half_way), 0.0);
    // And, in the middle, the beam that falls on the fountain: cold, against the S.
    float up = clamp((8.4 - at.z) / 7.45, 0.0, 1.0);
    vec2 off = at.xy - frame.pool.xy - vec2(-1.02, 0.76) * (1.0 - up);
    // Wider than it is seen: what flies past it still catches some.
    float beam = (1.0 - smoothstep(0.6, 3.0, length(off))) * frame.moon_way.w * (1.0 - frame.sky.a);
    vec3 of_moon = frame.moon_light.rgb * moon + vec3(0.56, 0.72, 1.0) * 3.2 * beam;
    float through = 1.0 / (1.0 + 90.0 * (1.0 - aligned) / 0.02);
    // What the S gives there, and which way it comes; and what the room sends back of it.
    vec3 to_the_s = frame.heart[0].xyz - at;
    float away = dot(to_the_s, to_the_s);
    vec3 flood = frame.heart[2].rgb / (away + 0.25), room = frame.heart[2].rgb * 0.0007 + frame.sky.rgb * 0.10;
    to_the_s /= sqrt(away);
    // Of whatever colour the light that gets in is, what comes out by the edge is green.
    float flooded = dot(flood, vec3(0.30, 0.59, 0.11)) * 0.5;
    if (still.y > 0.5) {
        // Broken, and not cut: it goes in waves, as the inside of a shell, and some of them
        // are rough.
        float white = 0.30, ribs = 0.0;
        vec3 rough = n;
        if (near) {
            float chips = cloud(at * vec3(95.0, 95.0, 70.0), 2), waves = lumps(at * 31.0 + 4.7);
            ribs = sin(dot(at, vec3(310.0, 270.0, 350.0)) + 9.0 * waves);
            rough = normalize(n + (vec3(chips, waves, lumps(at * 60.0 + 9.1)) - 0.5) * 0.9 + ribs * 0.10);
            white = smoothstep(0.62, 0.92, 0.5 * chips + 0.6 * waves);
        }
        // What comes along inside it, that has gone through more glass than air.
        float there;
        vec3 inside = room * ALONG_IT + behind_it(v, -rough * 0.12, there) * ALONG_IT * 0.62;
        vec3 lit = (got * max(dot(rough, l), 0.0) + of_moon * max(dot(rough, frame.moon_way.xyz), 0.0)) * ALONG_IT * mix(0.04, 0.30, white) / PI;
        lit += flooded * ALONG_IT * mix(0.018, 0.075, white) * (0.45 + 0.55 * abs(dot(rough, to_the_s)));
        float sends = 0.045 + 0.955 * pow(1.0 - clamp(dot(rough, v), 0.0, 1.0), 5.0);
        vec3 shines = room * sends;
        if (near) shines += around(at, reflect(-v, rough), n, 0.10) * sends * 0.8;
        // A point of light here and there, where a wave of it looks at the S.
        vec3 half_s = normalize(v + to_the_s);
        shines += flooded * vec3(0.95, 1.0, 0.96) * 0.30 * pow(max(dot(rough, half_s), 0.0), 60.0);
        shines += got * shown * torch_shine(rough, v, l, far, 0.16) * 0.08 + of_moon * through * 0.5;
        return vec4(inside + capped(lit, 1.2) + capped(shines, 4.0), 0.92);
    }
    // Which way its edge is, out of how what is said of it changes from point to point.
    vec3 x = dFdx(at), y = dFdy(at);
    vec2 less = vec2(dFdx(still.x), dFdy(still.x));
    // Seen aslant, what is beside a point and what is over it aren't at a right angle on the
    // glass: it is worked out for whichever they are at.
    float turned = dot(n, cross(x, y));
    vec3 outwards = abs(turned) > 1e-14 ? -(less.x * cross(y, n) + less.y * cross(n, x)) / turned : vec3(0.0);
    float steep = length(outwards), ground = 1.0 - smoothstep(0.0, 0.16, still.x);
    vec3 leans = steep > 1e-5 ? outwards / steep * ground : vec3(0.0);
    // No pane is as flat as a mirror's.
    vec3 wavy = near ? (vec3(lumps(at * 9.0), lumps(at * 9.0 + 7.3), lumps(at * 9.0 + 3.1)) - 0.5) * 0.045 : vec3(0.0);
    vec3 even = normalize(n + leans * 0.55 + wavy - n * dot(wavy, n));
    float sends = 0.045 + 0.955 * pow(1.0 - clamp(dot(even, v), 0.0, 1.0), 5.0);
    // Both faces send some back.
    sends = 2.0 * sends / (1.0 + sends);
    vec3 way = reflect(-v, even), shines = room;
    // Of the ones far away, only what of the S there is in them: the rest is the room.
    if (near) shines += around(at, way, even, 0.02);
#ifdef RAYS
    if (!near) shines += frame.heart[1].rgb * meets_the_s(at, way);
#else
    shines += frame.heart[1].rgb * meets_the_s(at, way);
#endif
    // The moon's is what tells the ones that are far from the S: cold, against its amber.
    shines = capped(shines * sends, 5.0) + of_moon * through * 2.4 + got * shown * torch_shine(even, v, l, far, 0.05) * 0.05;
    // Some of what goes through it stays on it: dust, and what the edge sends inside.
    shines += flooded * vec3(0.80, 1.0, 0.92) * (0.0012 + 0.006 * ground);
    // What is behind it comes from a little aside, more by its edge, that is as a lens. Of the
    // ones far away nobody would tell, but for that edge.
    float close = 1.0 - smoothstep(2.4, NEAR, distance(at, frame.eye.xyz));
    float bends = max(close, ground * (1.0 - smoothstep(0.80, 1.0, ground))), there = 0.0;
    vec3 behind = vec3(0.0);
    if (bends > 0.01) {
        vec3 aslant = v - n * dot(v, n);
        behind = behind_it(v, -leans * 0.15 + wavy * 1.3 - aslant * 0.030, there) * vec3(0.93, 0.975, 0.955);
        bends *= there;
    }
    // Clean: it takes hardly anything away, or a hundred of them would be a brown fog.
    float takes = 1.0 - (1.0 - sends) * 0.988;
    return vec4(shines + behind * bends * (1.0 - sends), mix(takes, 1.0, bends));
}
#endif

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy);
    float depth = gl_FragCoord.z;
#ifdef GLINTS
    // From between the four it stands for to the middle of the one whose turn it is.
    ivec2 which = turn_of_the_glints();
    vec2 aside = 0.5 * vec2(which) - 0.25;
    at = middle + dFdx(middle) * aside.x + dFdy(middle) * aside.y;
    depth += dFdx(depth) * aside.x + dFdy(depth) * aside.y;
    here = 2 * here + which;
#endif
    vec3 v = normalize(frame.eye.xyz - at), n = way_of(facing, v), bent = fwidth(n);
    bool flat_pane = (shape.flags & 32u) != 0u;
    // Its far face is counted in the near one. A splinter's and a crack's too.
    if ((flat_pane || (shape.flags & 150994944u) != 0u) && dot(n, v) < 0.0) discard;
#ifdef ONLY_FLAT
    // Drawn over the finished picture, what is before it is looked at by hand.
    if (depth < texelFetch(depths, here, 0).r) discard;
#endif
    // Out of focus it is drawn before the lens blurs the picture; in focus,
    // after it (see `Drawing::panes`), and in between, some of each.
    float away = frame.lens.w / depth;
    float blur = abs(away - frame.lens.x) / away * frame.lens.y;
#ifdef GLINTS
    // What it reflects is as far as it is, whether the glass is in focus or not: all of it goes here.
    const float sharp = 1.0;
    const bool after = true;
    // Of what is blown, what is flat, as the glass of a door, and on its near side; and nothing of
    // a pane that is broken.
    if ((shape.flags & 48u) == 0u
        && ((shape.flags & 150994944u) != 0u || max(bent.x, max(bent.y, bent.z)) >= 1e-5 || dot(n, v) < 0.0)) discard;
#else
    float sharp = 1.0 - smoothstep(2.0, 6.0, blur);
    bool after = (shape.flags & 256u) != 0u;
    if (after ? sharp <= 0.0 : sharp >= 1.0) discard;
#endif

    if (dot(n, v) < 0.0) n = -n;
    float seen = clamp(dot(n, v), 0.0, 1.0);
    float back = two_faces(seen);
#ifdef FLAT
    light = pane(v, n, blur, back, (shape.flags & 48u) == 16u);
#else
#ifdef BLOWN
    if (ENDS && (shape.flags & 16777216u) != 0u) light = splinter(v, n, seen);
    else if (ENDS && (shape.flags & 134217728u) != 0u) light = crack(v, n);
#else
    if ((shape.flags & 48u) != 0u) light = pane(v, n, blur, back, !flat_pane);
#endif
    else {
        light = blown(v, n, seen, back, bent);
        // At the end, the S lights the water and the glass there is round it.
        if ((shape.flags & 1024u) != 0u && frame.heart[2].r > 0.0) {
            vec3 to_the_s = frame.heart[0].xyz - at;
            // Little of it, that the bulb round the S has to stay clear.
            light.rgb += capped(frame.heart[2].rgb * (0.0012 + 0.05 * pow(1.0 - seen, 4.0)) / (dot(to_the_s, to_the_s) + 0.55), 0.5);
        }
    }
#endif
    // So that one over the other covers as much as the whole of it would.
    light *= after ? sharp : (1.0 - sharp) / max(1.0 - sharp * light.a, 1.0 - sharp);
#ifdef GLINTS
    light.rgb = as_seen(light.rgb);
    // Of several panes one behind another, the one that is most seen says how far.
    float counts = dot(light.rgb, vec3(0.3, 0.6, 0.1)) + 0.0005;
    behind = vec4((distance(at, frame.eye.xyz) + met_far) * counts, counts, 0.0, 0.0);
#endif
#ifdef OVER_RAYS
    by_torch = of_shine = of_bounce = vec4(vec3(0.0), light.a);
#endif
}
